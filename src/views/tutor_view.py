"""
Tutor Dashboard View.
Accessible to accounts with role='tutor' (and 'master').
Provides:
1. Batch Management & Topic Assignment (join code students use on signup)
2. Student Progress Overview (checklist completion, LSRW attempts, quiz average)
3. Flagged Questions Queue (review & resolve reported AI questions)
"""

import json
import os
import secrets
import string

import streamlit as st

from src.config import BASE_DIR
from src.db import (
    db_assign_batch_topic,
    db_create_batch,
    db_get_batch_progress,
    db_list_batches,
    db_list_flagged_questions,
    db_update_flagged_status,
    init_db,
    is_db_connected,
)
from src.services.auth_service import is_master_user, is_tutor_user

TUTOR_VIEW_REV = 2
SYLLABUS_FILE = os.path.join(BASE_DIR, "data", "b1_syllabus.json")
_TUTOR_TABLES_READY = False


def _ensure_tutor_tables() -> None:
    """Runs init_db() at most once per process instead of on every button click."""
    global _TUTOR_TABLES_READY
    if _TUTOR_TABLES_READY:
        return
    if is_db_connected():
        try:
            init_db()
            _TUTOR_TABLES_READY = True
        except Exception:
            pass


@st.cache_data(show_spinner=False)
def _load_syllabus_topics(_mtime: float) -> list:
    if not os.path.exists(SYLLABUS_FILE):
        return []
    with open(SYLLABUS_FILE, "r", encoding="utf-8") as f:
        syl = json.load(f)
    topics = []
    seen = set()
    for part in syl.get("parts", []):
        for cat in part.get("categories", []):
            for t in cat.get("topics", []):
                val = t.get("lsrw_topic") or t.get("label", "")
                if val and val not in seen:
                    seen.add(val)
                    topics.append(val)
    return topics


def _get_cached_batches(cache_key: str, tutor_id: str, is_master: bool, force: bool = False) -> list:
    if not force and cache_key in st.session_state:
        return st.session_state[cache_key]
    rows = db_list_batches(tutor_id=None if is_master else tutor_id)
    st.session_state[cache_key] = rows
    return rows


def _get_cached_progress(batch_code: str, force: bool = False) -> list:
    ck = f"_tutor_prog_{batch_code}"
    if not force and ck in st.session_state:
        return st.session_state[ck]
    rows = db_get_batch_progress(batch_code)
    st.session_state[ck] = rows
    return rows


def _get_cached_flags(force: bool = False) -> list:
    ck = "_tutor_open_flags"
    if not force and ck in st.session_state:
        return st.session_state[ck]
    rows = db_list_flagged_questions(status="open")
    st.session_state[ck] = rows
    return rows


def _generate_batch_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "B1-" + "".join(secrets.choice(alphabet) for _ in range(4))


def render_tutor_view() -> None:
    """Renders the fast, cached Tutor Dashboard for tutors and masters."""
    if not is_tutor_user():
        st.error("🚫 Access denied. Tutor privileges are required to view this page.")
        return

    _ensure_tutor_tables()

    auth_u = st.session_state.get("authenticated_user") or {}
    tutor_id = str(auth_u.get("player_id", "")).strip().lower()
    is_master = is_master_user()
    batch_cache_key = f"_tutor_batches_{'all' if is_master else tutor_id}"

    st.markdown("""
    <div class="home-hero">
        <h1>🏫 Tutor Dashboard</h1>
        <p>Manage batches, assign today's topic, track student progress, and review flagged questions</p>
    </div>
    """, unsafe_allow_html=True)

    if not is_db_connected():
        st.warning("Database connection is currently unavailable. Please reconnect to manage batches.")
        return

    c_nav, c_ref = st.columns([4.2, 0.8])
    with c_nav:
        section = st.radio(
            "Tutor section",
            options=["📚 Batches & Assigned Topic", "📊 Student Progress", "🚩 Flagged Questions"],
            horizontal=True,
            label_visibility="collapsed",
            key="tutor_active_section",
        )
    with c_ref:
        force_refresh = st.button("🔄 Refresh", key="tutor_force_refresh", use_container_width=True)

    batches = _get_cached_batches(batch_cache_key, tutor_id, is_master, force=force_refresh)

    # ==========================================================================
    # SECTION 1: BATCHES & ASSIGNED TOPIC
    # ==========================================================================
    if section == "📚 Batches & Assigned Topic":
        st.subheader("Create a New Batch")
        with st.form("tutor_create_batch_form", clear_on_submit=True):
            c1, c2 = st.columns([2, 1])
            with c1:
                new_bname = st.text_input("Batch Name", placeholder="e.g. Morning B1 Group — May")
            with c2:
                new_bcode = st.text_input("Join Code (optional)", placeholder="Auto-generated")
            if st.form_submit_button("➕ Create Batch", type="primary", use_container_width=True):
                if not new_bname.strip():
                    st.error("Please enter a batch name.")
                else:
                    code = (new_bcode.strip().upper().replace(" ", "-") if new_bcode.strip() else _generate_batch_code())[:40]
                    if db_create_batch(code, new_bname.strip(), tutor_id):
                        st.session_state.pop(batch_cache_key, None)
                        st.success(f"✅ Batch **{new_bname.strip()}** created! Share join code **`{code}`** with your students.")
                        st.rerun()
                    else:
                        st.error("Could not create batch (join code may already exist).")

        st.markdown("---")
        st.subheader("Assign Today's Topic")
        if not batches:
            st.info("Create your first batch above to assign a topic and invite students.")
        else:
            b_labels = {b["batch_code"]: f"{b['batch_name']} ({b['batch_code']})" for b in batches}
            sel_code = st.selectbox(
                "Select Batch:",
                options=list(b_labels.keys()),
                format_func=lambda c: b_labels[c],
                key="tutor_assign_batch_sel",
            )
            sel_batch = next((b for b in batches if b["batch_code"] == sel_code), {})
            st.info(f"**Join Code to share with students:** `{sel_code}`")

            _syl_mtime = os.path.getmtime(SYLLABUS_FILE) if os.path.exists(SYLLABUS_FILE) else 0.0
            syl_topics = _load_syllabus_topics(_syl_mtime)
            cur_assigned = sel_batch.get("assigned_topic", "")
            opts = [""] + syl_topics
            default_idx = opts.index(cur_assigned) if cur_assigned in opts else 0

            with st.form("tutor_assign_topic_form"):
                pick_topic = st.selectbox(
                    "Pick from B1 Syllabus (110 topics):",
                    options=opts,
                    index=default_idx,
                )
                custom_topic = st.text_input(
                    "Or type a custom topic:",
                    value=cur_assigned if (cur_assigned and cur_assigned not in syl_topics) else "",
                    placeholder="e.g. Bewerbungsgespräch / Relativsätze",
                )
                note = st.text_area(
                    "Short note for students (optional):",
                    value=sel_batch.get("assigned_note", "") or "",
                    placeholder="e.g. Practice Reading + Writing today and mark it Studying in your checklist.",
                    height=80,
                )
                if st.form_submit_button("📌 Assign Topic to Batch", type="primary", use_container_width=True):
                    final_topic = custom_topic.strip() or pick_topic.strip()
                    if db_assign_batch_topic(sel_code, final_topic, note.strip()):
                        st.session_state.pop(batch_cache_key, None)
                        st.success(f"📌 Assigned **{final_topic or '(cleared)'}** to **{sel_batch.get('batch_name', sel_code)}**!")
                        st.rerun()
                    else:
                        st.error("Failed to save assigned topic.")

            st.markdown("#### Your Batches")
            st.table([
                {
                    "Batch": b["batch_name"],
                    "Join Code": b["batch_code"],
                    "Assigned Topic": b.get("assigned_topic") or "—",
                }
                for b in batches
            ])

    # ==========================================================================
    # SECTION 2: STUDENT PROGRESS (lazy — only queried when opened!)
    # ==========================================================================
    elif section == "📊 Student Progress":
        st.subheader("Batch Student Progress")
        if not batches:
            st.info("No batches yet. Create a batch in Batches & Assigned Topic and share the join code with your students.")
        else:
            b_labels = {b["batch_code"]: f"{b['batch_name']} ({b['batch_code']})" for b in batches}
            prog_code = st.selectbox(
                "Select Batch to Inspect:",
                options=list(b_labels.keys()),
                format_func=lambda c: b_labels[c],
                key="tutor_prog_batch_sel",
            )
            rows = _get_cached_progress(prog_code, force=force_refresh)
            if not rows:
                st.info(f"No students have joined **`{prog_code}`** yet. Have them enter `{prog_code}` when creating their account.")
            else:
                st.table([
                    {
                        "Student": f"{r['avatar']} {r['display_name']}",
                        "Topics Done": f"{r['topics_done']} / 110",
                        "Studying": int(r["topics_preparing"]),
                        "LSRW Done": int(r["lsrw_attempts"]),
                        "Quiz Avg": f"{float(r['quiz_avg']):.2f} / 5.0" if int(r["quiz_attempts"]) > 0 else "—",
                    }
                    for r in rows
                ])

    # ==========================================================================
    # SECTION 3: FLAGGED QUESTIONS (lazy — only queried when opened!)
    # ==========================================================================
    else:
        st.subheader("Flagged Questions Review Queue")
        st.caption("Questions students reported as unclear, awkward, or having a wrong answer key.")
        flags = _get_cached_flags(force=force_refresh)
        if not flags:
            st.success("🎉 No open flagged questions right now!")
        else:
            for fl in flags:
                fid = fl["id"]
                header = f"🚩 [{fl['module'].upper()}] {fl.get('topic') or 'General'} — reported by {fl['player_id']}"
                with st.expander(header, expanded=True):
                    if fl.get("question_preview"):
                        st.markdown(f"**Question Preview:** {fl['question_preview']}")
                    if fl.get("note"):
                        st.info(f"**Student Note:** {fl['note']}")
                    c_res, c_dis = st.columns(2)
                    with c_res:
                        if st.button("✅ Mark Resolved", key=f"flag_resolve_{fid}", use_container_width=True):
                            db_update_flagged_status(fid, "resolved")
                            st.session_state.pop("_tutor_open_flags", None)
                            st.rerun()
                    with c_dis:
                        if st.button("🗑️ Dismiss", key=f"flag_dismiss_{fid}", use_container_width=True):
                            db_update_flagged_status(fid, "dismissed")
                            st.session_state.pop("_tutor_open_flags", None)
                            st.rerun()
