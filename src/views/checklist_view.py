"""
B1 Topics Checklist View — Instant React 18 Frontend.
All 110 topics, filters, search, checkboxes, Studying toggles, and progress bars
run 100% locally in React state + localStorage for 0 ms feedback with zero reload lag,
and sync cleanly to Neon PostgreSQL via `chk_sync` (or the FastAPI checklist router).
"""

import base64
import json
import os
from typing import Dict

import streamlit as st
import streamlit.components.v1 as components

import storage
from src.config import BASE_DIR
from src.db import (
    db_get_topic_checklist,
    db_set_topic_checklist_status,
    init_db,
    is_db_connected,
)

CHECKLIST_REV = 2
SYLLABUS_FILE = os.path.join(BASE_DIR, "data", "b1_syllabus.json")
REACT_CHECKLIST_TEMPLATE = os.path.join(BASE_DIR, "static", "templates", "react_checklist.html")
_CHECKLIST_TABLES_READY = False


def _ensure_checklist_table() -> None:
    global _CHECKLIST_TABLES_READY
    if _CHECKLIST_TABLES_READY:
        return
    if is_db_connected():
        try:
            init_db()
            _CHECKLIST_TABLES_READY = True
        except Exception:
            pass


@st.cache_data(show_spinner=False)
def _load_syllabus(_mtime: float) -> dict:
    if not os.path.exists(SYLLABUS_FILE):
        return {"parts": [], "sources": []}
    with open(SYLLABUS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def _load_react_template(_mtime: float) -> str:
    if not os.path.exists(REACT_CHECKLIST_TEMPLATE):
        return ""
    with open(REACT_CHECKLIST_TEMPLATE, "r", encoding="utf-8") as f:
        return f.read()


def _get_active_player_id() -> str:
    auth_u = st.session_state.get("authenticated_user") or {}
    if auth_u.get("player_id"):
        return str(auth_u["player_id"]).strip().lower().replace(" ", "_")
    name = st.session_state.get("player_name", "guest")
    return str(name).strip().lower().replace(" ", "_")


def _load_user_checklist(player_id: str) -> Dict[str, str]:
    """Loads {topic_id: status} from session cache -> SQL -> local JSON fallback."""
    cache_key = f"_checklist_map_{player_id}"
    if cache_key in st.session_state:
        return st.session_state[cache_key]

    _ensure_checklist_table()
    if is_db_connected():
        status_map = db_get_topic_checklist(player_id)
    else:
        data = storage.load_data()
        status_map = dict(data.get("topic_checklist", {}).get(player_id, {}))

    st.session_state[cache_key] = status_map
    return status_map


def apply_checklist_sync_from_params(player_id: str) -> int:
    """Applies any base64-encoded checklist delta sent by the React frontend."""
    raw = st.query_params.get("chk_sync")
    if not raw:
        return 0
    count = 0
    try:
        padded = raw + "=" * (-len(raw) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        updates = json.loads(decoded)
        if isinstance(updates, dict):
            _ensure_checklist_table()
            cached = st.session_state.setdefault(f"_checklist_map_{player_id}", {})
            for tid, st_val in updates.items():
                clean_status = st_val if st_val in ("todo", "preparing", "done") else "todo"
                if is_db_connected():
                    db_set_topic_checklist_status(player_id, tid, clean_status)
                else:
                    data = storage.load_data()
                    user_map = data.setdefault("topic_checklist", {}).setdefault(player_id, {})
                    if clean_status == "todo":
                        user_map.pop(tid, None)
                    else:
                        user_map[tid] = clean_status
                    storage.save_data(data)
                if clean_status == "todo":
                    cached.pop(tid, None)
                else:
                    cached[tid] = clean_status
                count += 1
    except Exception:
        pass
    finally:
        if "chk_sync" in st.query_params:
            del st.query_params["chk_sync"]
    return count


def render_checklist_view() -> None:
    """Renders the instant React 18 B1 Topics Checklist."""
    pid = _get_active_player_id()
    display_name = st.session_state.get("player_name", "Learner")

    synced = apply_checklist_sync_from_params(pid)
    if synced:
        st.toast(f"Saved {synced} topic update(s) to your account!", icon="✅")

    _syl_mtime = os.path.getmtime(SYLLABUS_FILE) if os.path.exists(SYLLABUS_FILE) else 0.0
    _tpl_mtime = os.path.getmtime(REACT_CHECKLIST_TEMPLATE) if os.path.exists(REACT_CHECKLIST_TEMPLATE) else 0.0
    syllabus = _load_syllabus(_syl_mtime)
    template = _load_react_template(_tpl_mtime)
    if not syllabus.get("parts") or not template:
        st.error("B1 Topics Checklist could not be loaded.")
        return

    status_map = _load_user_checklist(pid)

    html = (
        template
        .replace("__SYLLABUS_JSON__", json.dumps(syllabus, ensure_ascii=False))
        .replace("__STATUS_JSON__", json.dumps(status_map, ensure_ascii=False))
        .replace("__PLAYER_ID_JSON__", json.dumps(pid, ensure_ascii=False))
        .replace("__PLAYER_NAME_JSON__", json.dumps(display_name, ensure_ascii=False))
    )

    components.html(html, height=960, scrolling=True)

    sources = syllabus.get("sources", [])
    if sources:
        with st.expander("📚 Official & Publisher Reference Sources", expanded=False):
            st.caption(
                "Merged from publisher and exam-provider B1 curricula (borderline B1/B2 topics kept in). "
                "Use the official Goethe word list for numbers, dates, time, countries, and colours."
            )
            for src in sources:
                st.markdown(f"- [{src['label']}]({src['url']})")
