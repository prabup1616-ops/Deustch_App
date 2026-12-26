"""
Reusable Flag / Report Question Component.
Allows students to flag awkward or incorrect AI-generated questions so tutors
and admins can review and resolve them from the Tutor Dashboard.
"""

import streamlit as st

from src.db import db_add_flagged_question, init_db, is_db_connected

_FLAG_TABLE_READY = False


def _ensure_flag_table() -> None:
    global _FLAG_TABLE_READY
    if _FLAG_TABLE_READY:
        return
    if is_db_connected():
        try:
            init_db()
            _FLAG_TABLE_READY = True
        except Exception:
            pass


def render_flag_question_button(
    module: str,
    topic: str,
    question_preview: str,
    key_suffix: str,
) -> None:
    """Renders a compact, unobtrusive 'Report issue' expander."""
    with st.expander("🚩 Report an issue with this question", expanded=False):
        with st.form(f"flag_form_{key_suffix}", clear_on_submit=True):
            note = st.text_input(
                "What looks wrong? (optional)",
                placeholder="e.g. Wrong answer key, unclear wording, typo...",
                key=f"flag_note_{key_suffix}",
            )
            if st.form_submit_button("🚩 Submit Report", use_container_width=True):
                auth_u = st.session_state.get("authenticated_user") or {}
                pid = str(auth_u.get("player_id") or st.session_state.get("player_name", "guest")).strip().lower().replace(" ", "_")
                _ensure_flag_table()
                ok = db_add_flagged_question(
                    player_id=pid,
                    module=module,
                    topic=topic or "",
                    question_preview=question_preview or "",
                    note=note or "",
                )
                if ok:
                    st.success("Thank you! Flagged for your tutor to review.")
                else:
                    st.warning("Could not save report right now. Please try again.")
