"""
Background LSRW Prefetch Service.
When a learner adds a topic or opens any LSRW module (e.g. Reading),
the remaining modules (Writing, Listening, Speaking) are silently generated
in background worker threads and persisted into PostgreSQL `exercise_bank`
(and local cache). Opening those modules later — in the same session or days later —
loads instantaneously from SQL with zero blocking or rerun loops.
"""

from concurrent.futures import ThreadPoolExecutor
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Set

from src.db import db_get_cached_modules_for_topic, is_db_connected
from src.lsrw_cache import _get_cache_key, load_cache
from src.ai_service import (
    generate_listening_exercise,
    generate_reading_exercise,
    generate_real_listening_exam,
    generate_speaking_cards,
    generate_writing_prompt,
)

logger = logging.getLogger(__name__)

# Order prioritized for the natural LSRW progression flow
ALL_PREFETCH_MODULES = (
    "reading",
    "writing",
    "listening_easy",
    "listening_real",
    "speaking",
)

# Module-level singleton pool & lock-protected state (survives Streamlit reruns!)
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="lsrw_prefetch")
_LOCK = threading.Lock()
_JOB_STATUS: Dict[str, Dict[str, str]] = {}      # topic_key -> {mod: "pending"|"generating"|"ready"|"error"}
_LAST_ERROR: Dict[str, Dict[str, str]] = {}      # topic_key -> {mod: error_msg}
_RETRY_AFTER: Dict[str, Dict[str, float]] = {}   # topic_key -> {mod: unix_ts}
_READY_CACHE: Dict[str, tuple] = {}              # topic_key -> (timestamp, set_of_ready_mods)
_READY_CACHE_TTL_SEC = 15.0
_RETRY_COOLDOWN_SEC = 180.0


def normalize_topic_key(topics: List[str]) -> str:
    """Produces a canonical lowercase sorted topic key matching lsrw_cache & SQL."""
    unique = {t.strip().lower(): t.strip() for t in (topics or []) if str(t).strip()}
    return ", ".join(sorted(unique.keys()))


def _canonical_topic_list(topics: List[str]) -> List[str]:
    unique = {t.strip().lower(): t.strip() for t in (topics or []) if str(t).strip()}
    return [unique[k] for k in sorted(unique.keys())]


def _detect_ready_modules(topics: List[str], force_refresh: bool = False) -> Set[str]:
    """Single-query SQL check + local JSON cache check, cached for 15s to eliminate lag."""
    ready: Set[str] = set()
    clean_list = _canonical_topic_list(topics)
    if not clean_list:
        return ready
    topic_key = normalize_topic_key(clean_list)
    now = time.time()
    if not force_refresh:
        with _LOCK:
            cached_entry = _READY_CACHE.get(topic_key)
            if cached_entry and (now - cached_entry[0]) < _READY_CACHE_TTL_SEC:
                return set(cached_entry[1])

    topic_str = ", ".join(sorted(clean_list))
    if is_db_connected():
        try:
            ready.update(db_get_cached_modules_for_topic(topic_str))
        except Exception:
            pass

    # Check ONLY local JSON cache (no extra SQL round-trips!)
    try:
        local_data = load_cache()
        for mod in ALL_PREFETCH_MODULES:
            if mod not in ready:
                key = _get_cache_key(mod, clean_list)
                if local_data.get(mod, {}).get(key):
                    ready.add(mod)
    except Exception:
        pass

    with _LOCK:
        _READY_CACHE[topic_key] = (now, set(ready))
    return ready


def _run_prefetch_job(
    topic_key: str,
    mod: str,
    api_key: str,
    topics: List[str],
    prior_topics: Optional[List[str]] = None,
) -> None:
    """Worker thread: generates a single LSRW module and saves it straight to SQL + cache."""
    try:
        from src.lsrw_cache import get_cached_exercise as _bg_get_cached
        # Double-check cache right before spending an AI call
        if _bg_get_cached(mod, topics):
            with _LOCK:
                _JOB_STATUS.setdefault(topic_key, {})[mod] = "ready"
                _READY_CACHE.pop(topic_key, None)
            return

        if mod == "reading":
            generate_reading_exercise(api_key, topics, lang="de", force_refresh=False, prior_topics=prior_topics)
        elif mod == "writing":
            generate_writing_prompt(api_key, topics, lang="de", force_refresh=False, prior_topics=prior_topics)
        elif mod == "listening_easy":
            generate_listening_exercise(api_key, topics, lang="de", force_refresh=False, prior_topics=prior_topics)
        elif mod == "listening_real":
            generate_real_listening_exam(api_key, topics, force_refresh=False, prior_topics=prior_topics)
        elif mod == "speaking":
            generate_speaking_cards(api_key, topics, force_refresh=False, prior_topics=prior_topics)

        with _LOCK:
            _JOB_STATUS.setdefault(topic_key, {})[mod] = "ready"
            _READY_CACHE.pop(topic_key, None)
            _LAST_ERROR.get(topic_key, {}).pop(mod, None)
    except Exception as err:
        logger.warning(f"Background prefetch failed for ({topic_key}, {mod}): {err}")
        with _LOCK:
            _JOB_STATUS.setdefault(topic_key, {})[mod] = "error"
            _LAST_ERROR.setdefault(topic_key, {})[mod] = str(err)[:160]
            _RETRY_AFTER.setdefault(topic_key, {})[mod] = time.time() + _RETRY_COOLDOWN_SEC


def trigger_prefetch(
    api_key: str,
    topics: List[str],
    exclude_module: Optional[str] = None,
    prior_topics: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    Non-blocking: checks SQL for every LSRW module for `topics`,
    and queues background threads only for missing modules (never duplicates or loops).
    """
    if not api_key or not api_key.strip():
        return {}
    clean_list = _canonical_topic_list(topics)
    if not clean_list:
        return {}

    topic_key = normalize_topic_key(clean_list)
    ready_in_store = _detect_ready_modules(clean_list)
    now = time.time()
    to_launch: List[str] = []

    with _LOCK:
        state_map = _JOB_STATUS.setdefault(topic_key, {})
        retry_map = _RETRY_AFTER.setdefault(topic_key, {})

        for mod in ALL_PREFETCH_MODULES:
            if mod in ready_in_store:
                state_map[mod] = "ready"
                continue
            if exclude_module and mod == exclude_module:
                continue
            curr = state_map.get(mod)
            if curr == "generating":
                continue
            if curr == "error" and now < retry_map.get(mod, 0.0):
                continue
            state_map[mod] = "generating"
            to_launch.append(mod)

        snapshot = dict(state_map)

    for mod in to_launch:
        _EXECUTOR.submit(
            _run_prefetch_job,
            topic_key,
            mod,
            api_key.strip(),
            clean_list,
            list(prior_topics) if prior_topics else None,
        )

    return snapshot


def get_prefetch_status(topics: List[str]) -> Dict[str, str]:
    """
    Returns instant status map per module for UI display:
    'ready' (saved in SQL / cache), 'generating' (running in background),
    'error' (will retry later), or 'pending'.
    """
    clean_list = _canonical_topic_list(topics)
    if not clean_list:
        return {}
    topic_key = normalize_topic_key(clean_list)
    ready_in_store = _detect_ready_modules(clean_list)

    with _LOCK:
        state_map = _JOB_STATUS.setdefault(topic_key, {})
        result: Dict[str, str] = {}
        for mod in ALL_PREFETCH_MODULES:
            if mod in ready_in_store:
                state_map[mod] = "ready"
                result[mod] = "ready"
            else:
                result[mod] = state_map.get(mod, "pending")
        return result


def get_ui_module_badges(topics: List[str], status_map: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Returns compact icon badges for the 4 main LSRW modules ('reading','writing','listening','speaking')."""
    st_map = status_map if status_map is not None else get_prefetch_status(topics)
    def _icon(val: str) -> str:
        if val == "ready":
            return "⚡"
        if val == "generating":
            return "⏳"
        return ""
    listen_status = (
        "ready"
        if (st_map.get("listening_easy") == "ready" or st_map.get("listening_real") == "ready")
        else ("generating" if ("generating" in (st_map.get("listening_easy"), st_map.get("listening_real"))) else "pending")
    )
    return {
        "reading": _icon(st_map.get("reading", "pending")),
        "writing": _icon(st_map.get("writing", "pending")),
        "listening": _icon(listen_status),
        "speaking": _icon(st_map.get("speaking", "pending")),
    }
