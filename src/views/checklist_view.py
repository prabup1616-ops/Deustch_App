"""
B1 Topics Checklist View.
Gives every user a persistent, SQL-backed checklist covering:
- Part 1: A2 Revision (check for gaps)
- Part 2: B1 Grammar
- Part 3: Vocabulary Themes (~2,400 words)
Tracks three states per topic: Not Started ('todo'), Preparing ('preparing'), Prepared ('done').
"""

import json
import os
from typing import Dict

import streamlit as st

import storage
from src.config import BASE_DIR
from src.db import (
    db_get_topic_checklist,
    db_set_topic_checklist_status,
    init_db,
    is_db_connected,
)

SYLLABUS_FILE = os.path.join(BASE_DIR, "data", "b1_syllabus.json")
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
def _load_syllabus() -> dict:
    if not os.path.exists(SYLLABUS_FILE):
        return {"parts": [], "sources": []}
    with open(SYLLABUS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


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


def _set_topic_status(player_id: str, topic_id: str, status: str) -> None:
    """Persists topic status to SQL (or local JSON) and updates session cache immediately."""
    clean_status = status if status in ("todo", "preparing", "done") else "todo"
    _ensure_checklist_table()
    if is_db_connected():
        db_set_topic_checklist_status(player_id, topic_id, clean_status)
    else:
        data = storage.load_data()
        user_map = data.setdefault("topic_checklist", {}).setdefault(player_id, {})
        if clean_status == "todo":
            user_map.pop(topic_id, None)
        else:
            user_map[topic_id] = clean_status
        storage.save_data(data)

    cache_key = f"_checklist_map_{player_id}"
    cached = st.session_state.setdefault(cache_key, {})
    if clean_status == "todo":
        cached.pop(topic_id, None)
    else:
        cached[topic_id] = clean_status


def _jump_to_lsrw(player_id: str, lsrw_topic: str) -> None:
    """Marks topic as preparing, adds it to LSRW topics, and opens Reading."""
    storage.add_learned_topic(player_id, lsrw_topic)
    st.session_state["lsrw_last_custom_topic"] = lsrw_topic
    st.session_state["lsrw_custom_topic"] = lsrw_topic
    st.session_state["lsrw_current_reading_topic"] = lsrw_topic
    st.session_state["lsrw_loop_topic"] = lsrw_topic
    st.session_state.pop("lsrw_reading_data", None)
    st.session_state.pop("lsrw_reading_submitted", None)
    st.session_state["lsrw_module"] = "reading"
    st.session_state["app_view"] = "lsrw"
    st.query_params["view"] = "lsrw"
    st.query_params["mod"] = "reading"
    st.rerun()


def render_checklist_view() -> None:
    """Renders the personal Goethe B1 Topics Checklist tab for the active user."""
    pid = _get_active_player_id()
    display_name = st.session_state.get("player_name", "Learner")
    syllabus = _load_syllabus()
    parts = syllabus.get("parts", [])
    sources = syllabus.get("sources", [])

    if not parts:
        st.error("B1 syllabus data could not be loaded.")
        return

    status_map = _load_user_checklist(pid)

    # Calculate overall & per-part progress
    all_topic_ids = [
        t["id"]
        for p in parts
        for c in p.get("categories", [])
        for t in c.get("topics", [])
    ]
    total_count = len(all_topic_ids)
    done_count = sum(1 for tid in all_topic_ids if status_map.get(tid) == "done")
    prep_count = sum(1 for tid in all_topic_ids if status_map.get(tid) == "preparing")
    left_count = total_count - done_count - prep_count
    pct_done = (done_count / total_count) if total_count else 0.0

    # Hero Banner
    st.markdown(f"""
    <div class="home-hero" style="padding: 24px 28px;">
        <h1 style="font-size: 2rem;">📋 B1 Learning Topics Checklist</h1>
        <p>Personal preparation tracker for <strong>{display_name}</strong> — know what you've prepared, what you're studying, and what's left.</p>
    </div>
    """, unsafe_allow_html=True)

    # Summary KPI Row
    with st.container(key="analytics_kpi_grid"):
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric("Total Topics", f"{total_count}")
        with m2:
            st.metric("✅ Prepared", f"{done_count}", delta=f"{int(round(pct_done * 100))}% done")
        with m3:
            st.metric("🔄 Preparing", f"{prep_count}")
        with m4:
            st.metric("⬜ Left to Prepare", f"{left_count}")

    st.progress(pct_done, text=f"Overall B1 Readiness: {done_count} / {total_count} topics prepared ({int(round(pct_done * 100))}%)")

    # Part-by-Part Compact Progress
    part_cols = st.columns(len(parts))
    for i, part in enumerate(parts):
        p_tids = [t["id"] for c in part.get("categories", []) for t in c.get("topics", [])]
        p_done = sum(1 for tid in p_tids if status_map.get(tid) == "done")
        p_prep = sum(1 for tid in p_tids if status_map.get(tid) == "preparing")
        p_pct = (p_done / len(p_tids)) if p_tids else 0.0
        short_title = part["title"].split(" (")[0]
        with part_cols[i]:
            st.caption(f"**{short_title}** — {p_done}/{len(p_tids)} done ({p_prep} preparing)")
            st.progress(p_pct)

    st.markdown("---")

    # Filters
    f1, f2, f3 = st.columns([1.4, 1.4, 1.6])
    with f1:
        part_options = ["All Parts"] + [p["title"] for p in parts]
        selected_part = st.selectbox("Filter by Section:", options=part_options, key="chk_filter_part")
    with f2:
        status_options = ["All Statuses", "⬜ Left to Prepare", "🔄 Preparing", "✅ Prepared"]
        selected_status = st.selectbox("Filter by Status:", options=status_options, key="chk_filter_status")
    with f3:
        search_q = st.text_input("Search topics:", placeholder="e.g. Passive, Genitive, Travel...", key="chk_search_q").strip().lower()

    st.caption("Tip: Check the box when a topic is **Prepared**, tap **🔄** to mark it as **Currently Preparing**, or click **🎯 Practice** to open it in LSRW Reading.")

    # Render Parts & Categories
    shown_any = False
    for part in parts:
        if selected_part != "All Parts" and part["title"] != selected_part:
            continue

        # Pre-filter categories/topics inside this part
        filtered_cats = []
        for cat in part.get("categories", []):
            cat_topics = []
            for t in cat.get("topics", []):
                cur_st = status_map.get(t["id"], "todo")
                if selected_status == "⬜ Left to Prepare" and cur_st != "todo":
                    continue
                if selected_status == "🔄 Preparing" and cur_st != "preparing":
                    continue
                if selected_status == "✅ Prepared" and cur_st != "done":
                    continue
                if search_q and search_q not in t["label"].lower() and search_q not in cat["title"].lower() and search_q not in t.get("lsrw_topic", "").lower():
                    continue
                cat_topics.append(t)
            if cat_topics:
                filtered_cats.append((cat, cat_topics))

        if not filtered_cats:
            continue

        shown_any = True
        st.markdown(f"### {part['title']}")

        for cat, cat_topics in filtered_cats:
            all_cat_tids = [t["id"] for t in cat.get("topics", [])]
            cat_done = sum(1 for tid in all_cat_tids if status_map.get(tid) == "done")
            cat_prep = sum(1 for tid in all_cat_tids if status_map.get(tid) == "preparing")
            exp_label = f"{cat['title']} — {cat_done}/{len(all_cat_tids)} prepared"
            if cat_prep:
                exp_label += f" • {cat_prep} preparing"

            with st.expander(exp_label, expanded=bool(search_q or selected_status != "All Statuses")):
                for t in cat_topics:
                    tid = t["id"]
                    cur_st = status_map.get(tid, "todo")
                    is_done = (cur_st == "done")
                    is_prep = (cur_st == "preparing")

                    with st.container(key=f"chk_row_{tid}"):
                        c_chk, c_lbl, c_prep, c_go = st.columns([0.5, 4.3, 1.3, 1.2])
                        with c_chk:
                            def _on_chk_change(_pid=pid, _tid=tid, _key=f"chk_box_{tid}"):
                                _set_topic_status(_pid, _tid, "done" if st.session_state.get(_key) else "todo")

                            st.checkbox(
                                f"Mark {t['label']} prepared",
                                value=is_done,
                                key=f"chk_box_{tid}",
                                label_visibility="collapsed",
                                on_change=_on_chk_change,
                            )
                        with c_lbl:
                            if is_done:
                                st.markdown(f"~~{t['label']}~~  ✅")
                            elif is_prep:
                                st.markdown(f"**{t['label']}**  `Preparing`")
                            else:
                                st.markdown(t["label"])
                        with c_prep:
                            prep_btn_label = "🔄 Studying" if is_prep else "Mark Studying"
                            if st.button(
                                prep_btn_label,
                                key=f"chk_prep_{tid}",
                                use_container_width=True,
                                disabled=is_done,
                            ):
                                _set_topic_status(pid, tid, "todo" if is_prep else "preparing")
                                st.rerun()
                        with c_go:
                            if st.button("🎯 Practice", key=f"chk_go_{tid}", use_container_width=True):
                                if cur_st == "todo":
                                    _set_topic_status(pid, tid, "preparing")
                                _jump_to_lsrw(pid, t.get("lsrw_topic") or t["label"])

    if not shown_any:
        st.info("No topics match your current filter. Try changing the status filter or clearing the search box.")

    # Official Reference Sources
    if sources:
        st.markdown("---")
        with st.expander("📚 Official & Publisher Reference Sources", expanded=False):
            st.caption(
                "Merged from publisher and exam-provider B1 curricula (borderline B1/B2 topics kept in). "
                "Use the official Goethe word list for numbers, dates, time, countries, and colours."
            )
            for src in sources:
                st.markdown(f"- [{src['label']}]({src['url']})")
