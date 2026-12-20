"""
Live German Friend View.
Real-time, hands-free voice conversation studio where learners put on headphones
and chat naturally in German with an AI friend.
"""

import json
import time
import streamlit as st
import streamlit.components.v1 as components

import storage
from src.config import load_template
from src.components.api_key_manager import render_api_key_banner, render_api_key_prompt
from src.services.live_friend_service import (
    FRIEND_LEVELS,
    FRIEND_PERSONAS,
    FRIEND_SCENARIOS,
    create_live_friend_session_token,
)


def _get_active_learner() -> tuple[str, str]:
    name = st.session_state.get("player_name", "")
    if not name or name.lower() in ("gast", "guest"):
        last_p = storage.get_last_active_player()
        name = last_p.get("name", "Prabu") if last_p else "Prabu"
        st.session_state.player_name = name
    return name.lower().replace(" ", "_"), name


def _start_new_call(
    api_key: str,
    persona_id: str,
    level: str,
    scenario_id: str,
    learner_id: str,
    learner_name: str,
    gentle_corrections: bool,
    custom_topic: str,
) -> bool:
    learned_rows = storage.get_learned_topics(learner_id)
    learned_topics = [t.get("topic", "") for t in learned_rows if t.get("topic")]

    with st.spinner("Calling your German friend..."):
        try:
            session_cfg = create_live_friend_session_token(
                api_key=api_key,
                persona_id=persona_id,
                level=level,
                scenario_id=scenario_id,
                learner_name=learner_name,
                learned_topics=learned_topics,
                gentle_corrections=gentle_corrections,
                custom_topic=custom_topic,
            )
            st.session_state["live_friend_session"] = session_cfg
            st.session_state["live_friend_token_ts"] = time.time()
            st.session_state["live_friend_call_seq"] = st.session_state.get("live_friend_call_seq", 0) + 1
            return True
        except Exception as err:
            err_msg = str(err)
            if "api_key" in err_msg.lower() or "unauthenticated" in err_msg.lower() or "invalid" in err_msg.lower():
                st.error("Your AI key could not be verified. Please check your key in the settings above and try again.")
            elif "429" in err_msg or "quota" in err_msg.lower() or "resource_exhausted" in err_msg.lower():
                st.error("Too many learners are talking right now (rate limit reached). Please wait a moment or switch to your own personal key.")
            else:
                st.error(f"Could not start the voice call right now: {err_msg}")
            return False


def render_live_friend_view():
    """Renders the Live German Friend voice conversation module."""
    st.markdown("""
    <div style="background: linear-gradient(135deg, #312e81 0%, #6d28d9 55%, #0f766e 100%);
                border-radius: 18px; padding: 22px 26px; color: white; margin-bottom: 18px;
                box-shadow: 0 10px 30px rgba(49, 46, 129, 0.25);">
        <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;">
            <div>
                <h2 style="margin: 0 0 6px 0; color: #ffffff;">🎙️ Live German Friend</h2>
                <p style="margin: 0; font-size: 0.96rem; color: #e0e7ff;">
                    Put on your headphones and talk naturally in German — your friend listens, answers out loud, and keeps the conversation going.
                </p>
            </div>
            <span style="background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.28);
                         padding: 6px 14px; border-radius: 999px; font-size: 0.82rem; font-weight: 700;">
                🎧 Headphones Recommended
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    render_api_key_banner()
    api_key = storage.get_gemini_api_key()
    if not api_key:
        render_api_key_prompt("Live German Friend")
        return

    learner_id, learner_name = _get_active_learner()
    active_session = st.session_state.get("live_friend_session")

    # Saved setup selections
    selected_persona = st.session_state.get("live_friend_persona", "lukas")
    selected_level = st.session_state.get("live_friend_level", "B1")
    selected_scenario = st.session_state.get("live_friend_scenario", "free_talk")
    gentle_corr = st.session_state.get("live_friend_gentle", True)
    custom_topic = st.session_state.get("live_friend_custom_topic", "")

    # ------------------------------------------------------------------
    # ACTIVE CALL VIEW
    # ------------------------------------------------------------------
    if active_session:
        token_age = time.time() - st.session_state.get("live_friend_token_ts", 0)
        if token_age > 95:
            # Ephemeral start tokens expire after 2 minutes; refresh automatically on reload
            if _start_new_call(
                api_key, selected_persona, selected_level, selected_scenario,
                learner_id, learner_name, gentle_corr, custom_topic
            ):
                active_session = st.session_state.get("live_friend_session")
            else:
                st.session_state.pop("live_friend_session", None)
                return

        col_a, col_b, col_c = st.columns([2, 1, 1])
        with col_a:
            p = active_session.get("persona", {})
            st.markdown(
                f"**{p.get('avatar', '🎧')} Talking with {p.get('name', 'Lukas')} ({p.get('city', 'Berlin')})** "
                f"— `{active_session.get('level', 'B1')}` • {active_session.get('scenario_label', 'Free Talk')}"
            )
        with col_b:
            if st.button("🔄 Start New Call", use_container_width=True, key="btn_lf_new_call"):
                if _start_new_call(
                    api_key, selected_persona, selected_level, selected_scenario,
                    learner_id, learner_name, gentle_corr, custom_topic
                ):
                    st.rerun()
        with col_c:
            if st.button("⚙️ Change Friend / Topic", use_container_width=True, key="btn_lf_change"):
                st.session_state.pop("live_friend_session", None)
                st.rerun()

        template = load_template("live_friend.html")
        if not template:
            st.error("Voice call interface template is missing.")
            return

        # Escape </ so JSON can never terminate the enclosing <script> tag
        safe_cfg_json = json.dumps(active_session, ensure_ascii=False).replace("</", "<\\/")
        html_doc = template.replace("{{SESSION_CONFIG_JSON}}", safe_cfg_json)
        components.html(html_doc, height=665, scrolling=False)

        st.caption(
            "💡 Tip: When you click **Start Talking**, allow microphone access if your browser asks. "
            "If you leave the call paused in silence for a couple of minutes, click **Start New Call** above to reconnect."
        )
        return

    # ------------------------------------------------------------------
    # SETUP VIEW: Pick Friend, Level, Scenario & Start Call
    # ------------------------------------------------------------------
    st.markdown("### 1. Choose Your German Friend")
    persona_ids = list(FRIEND_PERSONAS.keys())
    with st.container(key="lf_persona_grid"):
        cols = st.columns(len(persona_ids), gap="medium")
        for idx, pid_key in enumerate(persona_ids):
            p = FRIEND_PERSONAS[pid_key]
            is_sel = selected_persona == pid_key
            border = f"3px solid {p['accent']}" if is_sel else "1px solid #cbd5e1"
            bg = "#f8fafc" if is_sel else "#ffffff"
            with cols[idx]:
                st.markdown(f"""
                <div style="background: {bg}; border: {border}; border-radius: 14px; padding: 14px 12px;
                            text-align: center; min-height: 152px; margin-bottom: 8px;">
                    <div style="font-size: 2.3rem; margin-bottom: 4px;">{p['avatar']}</div>
                    <div style="font-size: 1.05rem; font-weight: 800; color: #0f172a;">{p['name']}</div>
                    <div style="font-size: 0.78rem; font-weight: 700; color: {p['accent']}; margin-bottom: 6px;">{p['city']}</div>
                    <div style="font-size: 0.78rem; color: #475569; line-height: 1.35;">{p['tagline']}</div>
                </div>
                """, unsafe_allow_html=True)
                btn_label = f"✅ {p['name']}" if is_sel else f"Select {p['name']}"
                if st.button(btn_label, key=f"btn_pick_friend_{pid_key}", use_container_width=True,
                             type=("primary" if is_sel else "secondary")):
                    st.session_state["live_friend_persona"] = pid_key
                    st.rerun()

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.markdown("### 2. Set Level & Conversation Topic")

    col_lvl, col_scn = st.columns([1, 2], gap="medium")
    with col_lvl:
        level_keys = list(FRIEND_LEVELS.keys())
        level_idx = level_keys.index(selected_level) if selected_level in level_keys else 1
        chosen_level = st.selectbox(
            "Speaking Level:",
            options=level_keys,
            index=level_idx,
            format_func=lambda k: FRIEND_LEVELS[k]["label"],
            key="lf_level_select",
        )
        st.session_state["live_friend_level"] = chosen_level

    with col_scn:
        scn_keys = list(FRIEND_SCENARIOS.keys())
        scn_idx = scn_keys.index(selected_scenario) if selected_scenario in scn_keys else 0
        chosen_scenario = st.selectbox(
            "What do you want to talk about?",
            options=scn_keys,
            index=scn_idx,
            format_func=lambda k: FRIEND_SCENARIOS[k]["label"],
            key="lf_scenario_select",
        )
        st.session_state["live_friend_scenario"] = chosen_scenario

    if chosen_scenario == "custom":
        custom_input = st.text_input(
            "Your custom conversation topic:",
            value=custom_topic,
            placeholder="e.g. Planning a trip to Munich, Football weekend, Preparing for a job interview...",
            key="lf_custom_topic_input",
        )
        st.session_state["live_friend_custom_topic"] = custom_input
    else:
        custom_input = ""

    gentle_val = st.toggle(
        "Gentle grammar tips during conversation (friendly correction at the end of a reply)",
        value=gentle_corr,
        key="lf_gentle_toggle",
    )
    st.session_state["live_friend_gentle"] = gentle_val

    st.markdown("""
    <div style="background: #f0fdfa; border: 1px solid #99f6e4; border-radius: 12px; padding: 12px 16px;
                margin: 12px 0 18px 0; font-size: 0.88rem; color: #115e59;">
        🎧 <strong>Before you start:</strong> Put on your headphones, speak naturally in German whenever you're ready,
        and feel free to interrupt mid-sentence just like a real phone call!
    </div>
    """, unsafe_allow_html=True)

    active_p = FRIEND_PERSONAS.get(selected_persona, FRIEND_PERSONAS["lukas"])
    if st.button(
        f"🎧 Start Live Conversation with {active_p['name']}",
        type="primary",
        use_container_width=True,
        key="btn_start_live_friend",
    ):
        if chosen_scenario == "custom" and not custom_input.strip():
            st.warning("Please enter a custom topic before starting the call.")
        else:
            if _start_new_call(
                api_key, selected_persona, chosen_level, chosen_scenario,
                learner_id, learner_name, gentle_val, custom_input
            ):
                st.rerun()
