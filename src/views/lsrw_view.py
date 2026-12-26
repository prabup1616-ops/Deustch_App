"""
LSRW Module — Goethe-Zertifikat B1 Meisterstudio.
Reihenfolge: Lesen (Reading) → Schreiben (Writing) → Hören (Listening) → Sprechen (Speaking)
100% DEUTSCH (Ausschließlich deutsche Sprache, keine anderen Sprachen).
"""
import time
import json
import re
import streamlit as st
import streamlit.components.v1 as components
import storage
from src.lsrw_cache import get_bank_count, get_bank_previous_exercise, get_cached_exercise
from src.services.lsrw_prefetch import trigger_prefetch, get_ui_module_badges
from src.components import (
    render_phrase_loader,
    dismiss_phrase_loader,
    render_api_key_banner,
    render_api_key_prompt
)
from src.ai_service import (
    generate_reading_exercise,
    generate_writing_prompt,
    evaluate_writing_submission,
    generate_listening_exercise,
    generate_real_listening_exam,
    generate_speaking_cards,
    evaluate_speaking_response,
    generate_topic_explanation,
)

PRESET_TOPICS = [
    "Präpositionen (Wechselpräpositionen)",
    "Relativsatz",
    "Passiv",
    "Konjunktiv II",
    "Perfekt vs Präteritum",
    "weil / obwohl / damit",
    "Adjektivdeklination",
    "Infinitiv mit zu",
    "wenn vs als",
    "Verben mit Dativ",
    "Verben mit Akkusativ",
    "Nebensatz (dass, ob, weil)",
    "Komparativ und Superlativ",
    "Reflexive Verben",
    "Possessivartikel",
]


def _get_active_player_id():
    name = st.session_state.get("player_name", "")
    if not name or name.lower() in ("gast", "guest"):
        last_p = storage.get_last_active_player()
        name = last_p.get("name", "Prabu") if last_p else "Prabu"
        st.session_state.player_name = name
    return name.lower().replace(" ", "_")


# ==============================================================================
# HAUPTEINSTIEG (MAIN ROUTER)
# ==============================================================================

def render_lsrw_view():
    """LSRW Hauptnavigation: Übersicht (Hub) oder aktives Modul."""
    qp_mod = st.query_params.get("mod", "hub") or "hub"
    if st.session_state.get("lsrw_module") != qp_mod and qp_mod in ("hub", "reading", "writing", "listening", "speaking"):
        st.session_state.lsrw_module = qp_mod

    # URL-Parameter zur Beibehaltung nach Aktualisierung (F5 Refresh / History)
    st.query_params["view"] = "lsrw"
    st.query_params["mod"] = st.session_state.lsrw_module

    # Header komplett auf Deutsch
    st.markdown("""<div class="home-hero" style="padding: 20px 30px; background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 50%, #0284c7 100%);">
<h1 style="font-size: 2rem; color: #fff; margin-bottom: 4px;">🎧🗣️📖✍️ Practice for Exam (LSRW)</h1>
<p style="font-size: 1rem; color: #bae6fd; margin: 0;">Practice only the topics you like — single topic or cumulative • Lesen • Schreiben • Hören • Sprechen</p>
</div>""", unsafe_allow_html=True)

    # Zurück zur Übersicht
    if st.session_state.lsrw_module != "hub":
        if st.button("⬅️ Zurück zur LSRW-Übersicht", key="btn_back_hub"):
            st.session_state.lsrw_module = "hub"
            st.query_params["mod"] = "hub"
            st.rerun()

    # Active API Key Status / Switcher Banner
    render_api_key_banner()

    module = st.session_state.lsrw_module
    if module == "reading":
        _render_reading_module()
    elif module == "writing":
        _render_writing_module()
    elif module == "listening":
        _render_listening_module()
    elif module == "speaking":
        _render_speaking_module()
    else:
        _render_hub()


# ==============================================================================
# PRÜFUNGSARCHIV & MODUL-VERLAUF (COLLAPSIBLE HISTORY PER MODULE & HUB)
# ==============================================================================

def _render_module_history(module: str, pid: str):
    """
    Renders an expandable History & Previous Attempts archive at the bottom of the module view.
    Collapsible button/expander (default collapsed).
    Displays each attempt with marks and scenario/topic:
      1. Scenario / Topic (e.g. Email for friend about new wohnung and furniture)
         a. Points scored: X / Total
         > Clicking arrow reveals the full text, questions and AI evaluation.
    Includes English 'Clear History' button and clean empty state.
    """
    is_hub = (module == "all" or not module)
    subs = storage.get_lsrw_submissions(pid, module=(None if is_hub else module), limit=30)

    st.markdown("---")
    count_label = f"({len(subs)})" if subs else "(0)"
    title_name = "All Modules" if is_hub else module.title()
    hist_header = f"📜 History & Previous Attempts {count_label}"

    with st.expander(hist_header, expanded=False):
        col_h1, col_h2 = st.columns([3, 1])
        with col_h1:
            st.markdown(f"#### 📁 {title_name} Practice History")
            st.caption("Your saved submissions, scores, and AI evaluations.")
        with col_h2:
            if subs:
                if st.button("🗑️ Clear History", key=f"btn_clear_hist_{module}", help="Delete your history records"):
                    storage.clear_lsrw_submissions(pid)
                    st.rerun()

        if not subs:
            st.info("No saved history yet for this section. Complete a practice task to see your attempts here.")
            return

        for idx, sub in enumerate(subs):
            mod = sub.get("module", module or "lsrw")
            p_data = sub.get("prompt_data") or {}
            user_sub = sub.get("user_submission", "")
            feedback = sub.get("feedback", "")
            score = sub.get("score", 0)
            total = sub.get("total", 10)
            topic = sub.get("topic", "B1 Grammatik")
            date_str = sub.get("date") or str(sub.get("timestamp", ""))[:10] or "Today"

            if mod == "writing":
                scen = p_data.get("scenario_de") or p_data.get("type", "Schreibaufgabe")
                short_scen = (scen[:70] + "...") if len(scen) > 70 else scen
                task_title = f"✍️ {p_data.get('type', 'E-Mail')}: {short_scen}"
            elif mod == "reading":
                p1_title = p_data.get("paragraph1", {}).get("title", "Lesetext")
                task_title = f"📖 Leseverstehen: {p1_title}"
            elif mod == "listening":
                l_title = p_data.get("title") or "Hörverstehen"
                task_title = f"🎧 Hörverstehen: {l_title}"
            elif mod == "speaking":
                c_title = p_data.get("card_title") or p_data.get("topic_de") or "Mündlicher Ausdruck"
                task_title = f"🗣️ Sprechen: {c_title}"
            else:
                task_title = f"{mod.title()}: {topic}"

            st.markdown(f"""<div style="background: #f8fafc; border-left: 4px solid #3b82f6; border-radius: 8px; padding: 10px 14px; margin: 10px 0 4px 0;">
<div style="font-weight: 700; color: #1e293b; font-size: 0.95rem;">
{idx + 1}. {task_title}
</div>
<div style="font-size: 0.85rem; color: #475569; margin-top: 3px;">
🎯 <strong>Thema:</strong> {topic} &nbsp;|&nbsp; 📅 <strong>Datum:</strong> {date_str} &nbsp;|&nbsp; 🏆 <strong>Points scored:</strong> <span style="color: #059669; font-weight: 800;">{score} / {total} Punkte</span>
</div>
</div>""", unsafe_allow_html=True)

            with st.expander(f"▶ Points: {score} / {total} — Click arrow to view full text & evaluation", expanded=False):
                if mod == "writing":
                    if p_data.get("scenario_de"):
                        st.info(f"**Situation:** {p_data.get('scenario_de')}")
                    if p_data.get("leitpunkte"):
                        st.markdown("**Leitpunkte:**")
                        for lp in p_data.get("leitpunkte", []):
                            st.markdown(f"- {lp}")
                    st.markdown("**✍️ Ihr geschriebener Text:**")
                    st.markdown(f"""> {user_sub}""")
                    st.markdown("---")
                    st.markdown("### 📋 Prüfungsbewertung & Korrektur:")
                    st.markdown(feedback)

                elif mod == "reading":
                    if p_data.get("paragraph1"):
                        p1 = p_data.get("paragraph1", {})
                        st.markdown(f"**📖 Lesetext:** *{p1.get('title', '')}*")
                        st.caption(p1.get("text", ""))
                    st.markdown("**📋 Ihre Antworten & Auswertung:**")
                    try:
                        ans_dict = json.loads(user_sub) if isinstance(user_sub, str) and user_sub.startswith("{") else {}
                        for q_key, q_val in ans_dict.items():
                            is_correct = (q_val.get("user_ans", "").strip().lower() == q_val.get("correct", "").strip().lower())
                            icon = "✅" if is_correct else "❌"
                            st.markdown(f"{icon} **{q_val.get('question', '')}**")
                            st.markdown(f"   Ihre Antwort: `{q_val.get('user_ans') or 'Keine'}` | Lösung: `{q_val.get('correct')}`")
                            if q_val.get("exp"):
                                st.caption(f"   💡 {q_val.get('exp')}")
                    except Exception:
                        st.markdown(user_sub)
                    st.markdown(f"**Ergebnis:** {feedback}")

                elif mod == "listening":
                    st.markdown("**🎧 Hörverstehen-Protokoll:**")
                    items = p_data.get("items") or p_data.get("questions") or []
                    for i, itm in enumerate(items):
                        sentence = itm.get("spoken_sentence_de") or p_data.get("passage_de", "") or p_data.get("full_audio_text", "")
                        q_text = itm.get("question_de", f"Frage {i+1}")
                        correct = itm.get("answer", "")
                        st.markdown(f"**{i+1}. {q_text}** (Lösung: `{correct}`)")
                        if sentence:
                            safe_sentence = sentence.replace("'", "\\'").replace('"', '&quot;')
                            components.html(f"""
                            <button onclick="var u=new SpeechSynthesisUtterance('{safe_sentence}'); u.lang='de-DE'; u.rate=0.88; window.speechSynthesis.speak(u);"
                                style="background: #0284c7; color: white; border: none; border-radius: 6px; padding: 4px 10px; cursor: pointer; font-size: 12px; font-weight: 600;">
                                🔊 Satz anhören (Free Speech)
                            </button>
                            """, height=35)
                    st.markdown(f"**Gesamtergebnis:** {feedback}")

                elif mod == "speaking":
                    if p_data.get("card_title"):
                        st.markdown(f"**🗣️ Sprechkarte:** *{p_data.get('card_title')}*")
                    if p_data.get("card_situation"):
                        st.info(f"**Situation:** {p_data.get('card_situation')}")
                    if user_sub:
                        st.markdown(f"**Ihr Beitrag:** {user_sub}")
                    st.markdown("---")
                    st.markdown("### 📋 Prüferbewertung:")
                    st.markdown(feedback)


# ==============================================================================
# LSRW ÜBERSICHT (HUB)
# ==============================================================================

def _render_hub():
    pid = _get_active_player_id()
    api_key = storage.get_gemini_api_key()

    if not api_key:
        render_api_key_prompt("Goethe B1 LSRW Meisterstudio")
        return

    # Kumulative Grammatikthemen & Lerner-Profil
    col_t1, col_t2 = st.columns([3, 1])
    with col_t1:
        st.markdown("### 📚 Ihre gelernten Grammatikthemen (Kumulativ)")
        st.caption("Themen sammeln sich an: Neue Übungen enthalten automatisch ALLE zuvor gelernten Themen.")
    with col_t2:
        active_disp = st.session_state.get("player_name", "Prabu")
        if st.session_state.get("authenticated_user"):
            st.markdown(
                f"""<div style="background: #f8fafc; border: 1.5px solid #cbd5e1; border-radius: 12px; padding: 10px 14px; font-weight: 700; color: #1e293b; text-align: center;">
                👤 Lerner-Profil: {active_disp}
                </div>""",
                unsafe_allow_html=True,
            )
        else:
            saved_all = storage.get_all_saved_players()
            p_names = [p["name"] for p in saved_all] if saved_all else [active_disp]
            if active_disp and active_disp not in p_names:
                p_names = [active_disp] + p_names
            def_idx = p_names.index(active_disp) if active_disp in p_names else 0
            switched = st.selectbox("👤 Lerner-Profil:", options=p_names, index=def_idx, key="lsrw_hub_player_select")
            if switched != active_disp:
                st.session_state.player_name = switched
                storage.set_last_active_player(switched.lower().replace(" ", "_"), switched)
                st.rerun()

    learned = storage.get_learned_topics(pid)
    topic_names = [t["topic"] for t in learned]

    if topic_names:
        cols_per_row = 4
        rows = [topic_names[i:i + cols_per_row] for i in range(0, len(topic_names), cols_per_row)]
        for row_topics in rows:
            cols = st.columns(cols_per_row)
            for i, t in enumerate(row_topics):
                with cols[i]:
                    with st.container(key=f"lsrw_chip_{re.sub(r'[^a-zA-Z0-9]', '_', t)}_{i}"):
                        c_badge, c_del = st.columns([4, 1])
                        with c_badge:
                            st.markdown(f"""<div style="background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 10px; padding: 8px 10px; text-align: center; font-weight: 700; color: #1e40af; font-size: 0.85rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="{t}">
✅ {t}
</div>""", unsafe_allow_html=True)
                        with c_del:
                            if st.button("❌", key=f"del_topic_{t}", help=f"'{t}' entfernen", use_container_width=True):
                                storage.remove_learned_topic(pid, t)
                                for k in list(st.session_state.keys()):
                                    if k.startswith("lsrw_"):
                                        st.session_state.pop(k, None)
                                st.rerun()
    else:
        st.info("🌱 Noch keine Themen aktiv. Wählen Sie unten Ihr erstes Thema aus oder geben Sie ein eigenes Thema ein, um frische LSRW-Übungen zu starten!")

    def _activate_topic(topic_str: str) -> None:
        clean_t = topic_str.strip()
        if not clean_t:
            return
        storage.add_learned_topic(pid, clean_t)
        st.session_state["lsrw_last_custom_topic"] = clean_t
        st.session_state["lsrw_just_added_topic"] = clean_t
        for cache_key in (
            "lsrw_reading_data",
            "lsrw_writing_data",
            "lsrw_listening_data",
            "lsrw_real_data",
            "lsrw_speaking_cards",
        ):
            st.session_state.pop(cache_key, None)
        # Immediately kick off background SQL preloading for the new topic!
        if api_key:
            updated_topics = [t["topic"] for t in storage.get_learned_topics(pid)]
            if updated_topics:
                trigger_prefetch(api_key, updated_topics)
        st.rerun()

    # Keep the last/active topic visible and editable instead of clearing it automatically
    if "lsrw_custom_topic" not in st.session_state:
        st.session_state["lsrw_custom_topic"] = st.session_state.get(
            "lsrw_last_custom_topic",
            topic_names[-1] if topic_names else "",
        )

    col_add1, col_add2 = st.columns([3, 2], gap="medium")
    with col_add1:
        with st.form("lsrw_custom_topic_form", clear_on_submit=False):
            custom = st.text_input(
                "✏️ Neues Thema eingeben (frei wählbar):",
                placeholder="z.B. Time Prepositions, Temporale Präpositionen, Konjunktiv II...",
                key="lsrw_custom_topic",
            )
            if st.form_submit_button("➕ Eigenes Thema hinzufügen", type="primary", use_container_width=True):
                if custom.strip():
                    _activate_topic(custom)
                else:
                    st.warning("Bitte geben Sie ein Grammatikthema ein.")
    with col_add2:
        preset_options = [""] + [t for t in PRESET_TOPICS if t not in topic_names]
        new_topic = st.selectbox(
            "📚 Oder B1-Vorschlag wählen:",
            options=preset_options,
            key="lsrw_add_topic_select",
        )
        if st.button("➕ Vorschlag aktivieren", key="btn_add_preset", use_container_width=True, disabled=(not new_topic)):
            _activate_topic(new_topic)

    if not topic_names:
        st.warning("⚠️ Bitte aktivieren Sie mindestens ein Grammatikthema oben, um zu beginnen.")
        return

    # Default next-step CTA right below the topic box -> Reading module (Lesen)
    _just_added = st.session_state.get("lsrw_just_added_topic")
    _next_topic = _just_added or st.session_state.get("lsrw_last_custom_topic") or topic_names[-1]
    if _just_added:
        st.success(f"✅ Thema **'{_just_added}'** hinzugefügt — bleibt oben im Eingabefeld bearbeitbar.")
    if st.button(
        f"📖 Weiter zu Lesen (Reading Module) — {_next_topic} ➔",
        type="primary",
        use_container_width=True,
        key="btn_next_default_reading",
    ):
        st.session_state.pop("lsrw_just_added_topic", None)
        _switch_to_module("reading", _next_topic)

    # Silently ensure all 4 modules are preloading / saved in SQL for current topics
    _prefetch_status = trigger_prefetch(api_key, topic_names) if (api_key and topic_names) else None
    _hub_badges = get_ui_module_badges(topic_names, status_map=_prefetch_status) if topic_names else {}

    # Die 4 Prüfungsmodule (LSRW) — directly below topics for instant access
    st.markdown("---")
    st.markdown("### 🎯 Die 4 Goethe B1 Prüfungsmodule (LSRW)")
    st.caption(f"Die Übungen testen alle Ihre {len(topic_names)} aktiven Themen: {', '.join(topic_names)}")

    col_r, col_w = st.columns(2, gap="medium")
    with col_r:
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #2563eb;">
<div>
<span style="font-size: 2.2rem;">📖</span>
<h3 style="margin: 8px 0 4px 0; color: #1e40af;">Lesen (Leseverstehen)</h3>
<p style="font-size: 0.88rem; color: #475569; margin: 0;">2 Lesetexte + 10 Lückenaufgaben + 10 Multiple-Choice-Verständnisfragen.</p>
</div>
</div>""", unsafe_allow_html=True)
        _r_lbl = f"📖 Leseverstehen starten {_hub_badges.get('reading', '')} ➔".replace("  ", " ")
        if st.button(_r_lbl, type="primary", use_container_width=True, key="btn_start_reading"):
            st.session_state.lsrw_module = "reading"
            st.query_params["mod"] = "reading"
            st.session_state.pop("lsrw_reading_data", None)
            st.rerun()

    with col_w:
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #059669;">
<div>
<span style="font-size: 2.2rem;">✍️</span>
<h3 style="margin: 8px 0 4px 0; color: #065f46;">Schreiben (Schriftlicher Ausdruck)</h3>
<p style="font-size: 0.88rem; color: #475569; margin: 0;">E-Mail oder Forumsbeitrag nach Goethe-Kriterien mit automatischer KI-Korrektur.</p>
</div>
</div>""", unsafe_allow_html=True)
        _w_lbl = f"✍️ Schriftlichen Ausdruck starten {_hub_badges.get('writing', '')} ➔".replace("  ", " ")
        if st.button(_w_lbl, type="primary", use_container_width=True, key="btn_start_writing"):
            st.session_state.lsrw_module = "writing"
            st.query_params["mod"] = "writing"
            st.session_state.pop("lsrw_writing_data", None)
            st.rerun()

    col_l, col_s = st.columns(2, gap="medium")
    with col_l:
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #d97706;">
<div>
<span style="font-size: 2.2rem;">🎧</span>
<h3 style="margin: 8px 0 4px 0; color: #92400e;">Hören (Hörverstehen)</h3>
<p style="font-size: 0.88rem; color: #475569; margin: 0;">Reines Audio (Blind-Modus). Wählen Sie zwischen Einzelsätzen (Einfach) oder echtem Goethe-Prüfungstext (max. 2x hören, 10 Fragen).</p>
</div>
</div>""", unsafe_allow_html=True)
        _l_lbl = f"🎧 Hörverstehen starten {_hub_badges.get('listening', '')} ➔".replace("  ", " ")
        if st.button(_l_lbl, type="primary", use_container_width=True, key="btn_start_listening"):
            st.session_state.lsrw_module = "listening"
            st.query_params["mod"] = "listening"
            st.session_state.pop("lsrw_listening_data", None)
            st.rerun()

    with col_s:
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #7c3aed;">
<div>
<span style="font-size: 2.2rem;">🗣️</span>
<h3 style="margin: 8px 0 4px 0; color: #5b21b6;">Sprechen (Mündlicher Ausdruck)</h3>
<p style="font-size: 0.88rem; color: #475569; margin: 0;">Solitär-Karten aufdecken und spontan auf Deutsch ins Mikrofon sprechen (kein Text, nur Sprache).</p>
</div>
</div>""", unsafe_allow_html=True)
        _s_lbl = f"🗣️ Mündlichen Ausdruck starten {_hub_badges.get('speaking', '')} ➔".replace("  ", " ")
        if st.button(_s_lbl, type="primary", use_container_width=True, key="btn_start_speaking"):
            st.session_state.lsrw_module = "speaking"
            st.query_params["mod"] = "speaking"
            st.session_state.pop("lsrw_speaking_cards", None)
            st.rerun()

    st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)
    if st.button("📊 View Progress & Exam Readiness ➔", use_container_width=True, key="btn_goto_analytics_from_hub"):
        st.session_state.app_view = "analytics"
        st.query_params["view"] = "analytics"
        st.query_params.pop("mod", None)
        st.rerun()

    # Detailliertes Prüfungsarchiv & Verlauf (Submissions & AI Corrections)
    _render_module_history("all", pid)


# ==============================================================================
# LERNSCHLEIFE CONTROLLER & MODULE SWITCHER
# ==============================================================================

def _switch_to_module(target_mod: str, topic: str = None):
    """
    Seamlessly transitions between LSRW modules while carrying over the active topic.
    Clears obsolete state so the target module immediately initializes with the grammar topic.
    """
    st.session_state.lsrw_module = target_mod
    st.query_params["mod"] = target_mod
    if topic:
        clean_topic = topic
        if "Alle" in str(topic) and "aktiven" in str(topic):
            pid = _get_active_player_id()
            learned = storage.get_learned_topics(pid)
            clean_topic = learned[-1]["topic"] if learned else "Präpositionen (Wechselpräpositionen)"
        st.session_state.lsrw_loop_topic = clean_topic
        if target_mod == "reading":
            st.session_state.lsrw_current_reading_topic = clean_topic
            st.session_state.pop("lsrw_reading_data", None)
            st.session_state.pop("lsrw_reading_submitted", None)
        elif target_mod == "writing":
            st.session_state.lsrw_current_writing_topic = clean_topic
            st.session_state.pop("lsrw_writing_data", None)
            st.session_state.pop("lsrw_writing_evaluated", None)
            st.session_state.pop("lsrw_writing_feedback", None)
        elif target_mod == "listening":
            st.session_state.lsrw_current_listening_topic = clean_topic
            st.session_state.pop("lsrw_listening_data", None)
            st.session_state.pop("lsrw_real_data", None)
            st.session_state.pop("lsrw_listening_submitted", None)
            st.session_state.pop("lsrw_real_submitted", None)
            st.session_state["lsrw_real_play_count"] = 0
        elif target_mod == "speaking":
            st.session_state.lsrw_current_speaking_topic = clean_topic
            st.session_state.pop("lsrw_speaking_cards", None)
            st.session_state.pop("lsrw_speaking_revealed", None)
            st.session_state.pop("lsrw_speaking_evaluated", None)
            st.session_state.pop("lsrw_speaking_feedback", None)
    st.rerun()


def _render_loop_navigation_banner(current_module: str, position: str = "top"):
    """
    Renders an interactive loop navigation banner and quick-jump bar across all LSRW modules.
    Ensures that forward progression (Reading -> Writing -> Listening -> Speaking) is ALWAYS visible.
    Uses position suffix to ensure 100% unique Streamlit widget keys when rendered at top & bottom.
    """
    pid = _get_active_player_id()
    loop_topic = (
        st.session_state.get("lsrw_loop_topic")
        or st.session_state.get(f"lsrw_current_{current_module}_topic")
        or st.session_state.get(f"lsrw_{current_module}_topic_choice")
    )
    if not loop_topic or ("Alle" in str(loop_topic) and "aktiven" in str(loop_topic)):
        learned = storage.get_learned_topics(pid)
        loop_topic = learned[-1]["topic"] if learned else "Präpositionen (Wechselpräpositionen)"
    st.session_state.lsrw_loop_topic = loop_topic

    natural_flows = {
        "reading": ["writing", "listening", "speaking"],
        "writing": ["listening", "speaking", "reading"],
        "listening": ["speaking", "reading", "writing"],
        "speaking": ["reading", "writing", "listening"]
    }
    queue = st.session_state.get("lsrw_loop_queue", [])
    if not queue:
        queue = list(natural_flows.get(current_module, ["reading", "writing", "listening", "speaking"]))
        st.session_state.lsrw_loop_queue = queue

    module_names = {
        "reading": "📖 Lesen (Reading)",
        "writing": "✍️ Schreiben (Writing)",
        "listening": "🎧 Hören (Listening)",
        "speaking": "🗣️ Sprechen (Speaking)"
    }
    curr_label = module_names.get(current_module, current_module.title())
    next_mod = queue[0] if queue else natural_flows.get(current_module, ["reading"])[0]
    next_name = module_names.get(next_mod, next_mod.title())

    st.markdown(f"""<div style="background: linear-gradient(135deg, #fdf4ff 0%, #fae8ff 100%);
border: 2px solid #d946ef; border-radius: 12px; padding: 12px 18px; margin: 10px 0 16px 0;">
<div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
<div>
<div style="font-weight: 800; color: #86198f; font-size: 0.95rem;">
🔄 Aktive LSRW-Lernschleife: <strong>{loop_topic}</strong>
</div>
<div style="font-size: 0.82rem; color: #701a75; margin-top: 2px;">
Aktuelles Modul: <strong>{curr_label}</strong> | Nächster Schritt: <strong>{next_name}</strong>
</div>
</div>
</div>
</div>""", unsafe_allow_html=True)

    col_next, col_new = st.columns([2, 1], gap="small")
    with col_next:
        if st.button(f"➔ Nächstes Modul in der Reihe: {next_name} ➔", type="primary", use_container_width=True, key=f"btn_loop_next_{current_module}_{position}"):
            if queue:
                st.session_state.lsrw_loop_queue.pop(0)
            _switch_to_module(next_mod, loop_topic)

    with col_new:
        if st.button("➕ Neues Thema (LSRW-Übersicht)", use_container_width=True, key=f"btn_loop_new_{current_module}_{position}"):
            st.session_state.lsrw_loop_queue = []
            st.session_state.lsrw_loop_topic = None
            st.session_state.lsrw_module = "hub"
            st.query_params["mod"] = "hub"
            st.rerun()

    # Direktnavigation zwischen den 4 LSRW-Modulen (shows ⚡ when instant from SQL, ⏳ when preloading)
    _nav_badges = get_ui_module_badges([loop_topic]) if loop_topic else {}
    with st.container(key="lsrw_quick_nav"):
        c1, c2, c3, c4 = st.columns(4)
        modules_nav = [
            ("reading", "📖 1. Lesen", c1),
            ("writing", "✍️ 2. Schreiben", c2),
            ("listening", "🎧 3. Hören", c3),
            ("speaking", "🗣️ 4. Sprechen", c4),
        ]
        for mod_id, mod_label, col in modules_nav:
            with col:
                is_active = (current_module == mod_id)
                b_icon = "" if is_active else f" {_nav_badges.get(mod_id, '')}".rstrip()
                btn_txt = f"▶ {mod_label}" if is_active else f"{mod_label}{b_icon}"
                if st.button(btn_txt, key=f"nav_quick_{mod_id}_{position}", use_container_width=True, disabled=is_active):
                    _switch_to_module(mod_id, loop_topic)


# ==============================================================================
# MODUL 1: LESEN (READING) — 2 Texte + 10 Lücken + 10 MCQs (index=None)
# ==============================================================================

def _render_reading_module():
    pid = _get_active_player_id()
    api_key = storage.get_gemini_api_key()

    learned_list = [t["topic"] for t in storage.get_learned_topics(pid)]
    available_topics = []
    for t in learned_list:
        if t not in available_topics:
            available_topics.append(t)
    for t in PRESET_TOPICS:
        if t not in available_topics:
            available_topics.append(t)

    st.markdown("## 📖 Modul 1: Leseverstehen")
    _render_loop_navigation_banner("reading", position="top")

    col_t1, col_t2, col_t3 = st.columns([2, 1, 1])
    with col_t1:
        topic_options = available_topics if len(learned_list) <= 1 else [f"🎯 Alle {len(learned_list)} aktiven Themen (Kumulativ)"] + available_topics
        chosen_topic = st.selectbox(
            "🎯 Grammatikthema für Leseverstehen wählen:",
            options=topic_options,
            key="lsrw_reading_topic_choice"
        )
    active_topics = learned_list if ("Alle" in chosen_topic and "aktiven Themen" in chosen_topic) else [chosen_topic]
    topics = active_topics

    with col_t2:
        if st.button("🔄 Generate New (AI)", key="btn_refresh_reading", use_container_width=True):
            st.session_state.pop("lsrw_reading_data", None)
            st.session_state["lsrw_force_refresh_reading"] = True
            st.rerun()

    with col_t3:
        r_bank_ct = get_bank_count("reading", active_topics)
        btn_prev_label = f"📂 Practice Previous ({r_bank_ct})" if r_bank_ct > 0 else "📂 Practice Previous"
        if st.button(btn_prev_label, key="btn_prev_reading", use_container_width=True, disabled=(r_bank_ct == 0)):
            prev_ex = get_bank_previous_exercise("reading", active_topics)
            if prev_ex:
                st.session_state.lsrw_reading_data = prev_ex
                st.session_state.lsrw_reading_submitted = False
                st.rerun()

    last_r_topic = st.session_state.get("lsrw_current_reading_topic", None)
    if last_r_topic != chosen_topic:
        st.session_state.lsrw_current_reading_topic = chosen_topic
        st.session_state.pop("lsrw_reading_data", None)
        st.session_state.pop("lsrw_reading_submitted", None)

    if "lsrw_reading_data" not in st.session_state:
        if not api_key:
            render_api_key_prompt("Leseverstehen (Reading)")
            return
        force_r = st.session_state.pop("lsrw_force_refresh_reading", False)
        prior_topics = [t for t in learned_list if t not in active_topics]
        # Instant SQL / cache hit check — zero loading overlay & zero rerun loop!
        cached_r = None if force_r else get_cached_exercise("reading", active_topics)
        if cached_r:
            st.session_state.lsrw_reading_data = cached_r
            st.session_state.lsrw_reading_submitted = False
        else:
            past_subs = storage.get_lsrw_submissions(pid, module="reading", limit=25)
            topic_past = [s for s in past_subs if s.get("topic") == chosen_topic or chosen_topic in str(s.get("topic"))]
            past_scenarios = [s.get("prompt_data", {}).get("paragraph1", {}).get("title") for s in topic_past if s.get("prompt_data")]
            render_phrase_loader("📖 Erstelle Lesetexte und Aufgaben zu Ihren Grammatikthemen...")
            try:
                data = generate_reading_exercise(
                    api_key, active_topics, lang="de",
                    force_refresh=force_r,
                    exclude_scenarios=past_scenarios,
                    prior_topics=prior_topics
                )
                st.session_state.lsrw_reading_data = data
                st.session_state.lsrw_reading_submitted = False
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler bei der Aufgabenerstellung: {e}")
                return

    # Silently prefetch Writing, Listening & Speaking into SQL while user reads!
    if api_key and active_topics:
        trigger_prefetch(api_key, active_topics, exclude_module="reading", prior_topics=[t for t in learned_list if t not in active_topics])

    dismiss_phrase_loader()
    data = st.session_state.lsrw_reading_data
    submitted = st.session_state.get("lsrw_reading_submitted", False)

    # Lesetext(e) anzeigen (skip empty paragraph blocks)
    for key in ["paragraph1", "paragraph2"]:
        p = data.get(key) or {}
        text = str(p.get("text", "")).strip()
        if not text:
            continue
        title = p.get("title", "Lesetext")
        st.markdown(f"""<div style="background: #f0fdf4; border: 2px solid #bbf7d0; border-radius: 14px; padding: 16px 20px; margin-bottom: 16px;">
<h4 style="margin: 0 0 8px 0; color: #166534;">📄 {title}</h4>
<p style="font-size: 1rem; color: #1e293b; line-height: 1.7; margin: 0;">{text}</p>
</div>""", unsafe_allow_html=True)

    # Teil 1: 5 Lückenaufgaben (index=None)
    st.markdown("### ✏️ Teil A: Lückentext (5 Aufgaben)")
    st.caption("Wählen Sie das grammatisch passende Wort für die Lücke:")
    blanks = data.get("fill_in_blanks", [])[:5]

    for i, q in enumerate(blanks):
        st.markdown(f"**{i + 1}.** {q.get('sentence', '')}")
        options = q.get("options", [])
        key = f"reading_blank_{i}"
        if not submitted:
            st.radio(
                f"Antwort für Aufgabe {i + 1}:",
                options=options,
                index=None,  # WICHTIG: Keine Vorbelegung!
                key=key,
                label_visibility="collapsed",
                horizontal=True
            )
        else:
            user_ans = st.session_state.get(key, None)
            correct = q.get("answer", "")
            is_right = str(user_ans).strip().lower() == correct.strip().lower()
            icon = "✅" if is_right else "❌"
            st.markdown(f"{icon} Ihre Antwort: **{user_ans or 'Keine Antwort'}** | Richtige Lösung: **{correct}**")
            exp = q.get("explanation_de", "")
            if exp:
                st.caption(f"💡 Erklärung: {exp}")

    # Teil 2: 5 Multiple-Choice-Fragen (index=None)
    st.markdown("### 📋 Teil B: Textverständnis (5 Fragen)")
    st.caption("Beantworten Sie die Fragen zum Inhalt und Satzbau:")
    mcqs = data.get("mcq", [])[:5]

    for i, q in enumerate(mcqs):
        st.markdown(f"**{i + 6}.** {q.get('question', '')}")
        options = q.get("options", [])
        key = f"reading_mcq_{i}"
        if not submitted:
            st.radio(
                f"Antwort für Frage {i + 6}:",
                options=options,
                index=None,  # WICHTIG: Keine Vorbelegung!
                key=key,
                label_visibility="collapsed"
            )
        else:
            user_ans = st.session_state.get(key, None)
            correct = q.get("answer", "")
            is_right = str(user_ans).strip().lower() == correct.strip().lower()
            icon = "✅" if is_right else "❌"
            st.markdown(f"{icon} Ihre Antwort: **{user_ans or 'Keine Antwort'}** | Richtige Lösung: **{correct}**")
            exp = q.get("explanation_de", "")
            if exp:
                st.caption(f"💡 Erklärung: {exp}")

    if not submitted:
        if st.button("🚀 Leseverstehen abgeben & bewerten", type="primary", use_container_width=True, key="btn_submit_reading"):
            render_phrase_loader("📖 Leseverstehen wird ausgewertet und gespeichert...")
            try:
                score = 0
                for i, q in enumerate(blanks):
                    user_ans = st.session_state.get(f"reading_blank_{i}", "")
                    if user_ans and user_ans.strip().lower() == q.get("answer", "").strip().lower():
                        score += 1
                for i, q in enumerate(mcqs):
                    user_ans = st.session_state.get(f"reading_mcq_{i}", "")
                    if user_ans and user_ans.strip().lower() == q.get("answer", "").strip().lower():
                        score += 1
                total = len(blanks) + len(mcqs)
                answers = {}
                for i, q in enumerate(blanks):
                    answers[f"Lücke {i+1}"] = {
                        "question": q.get("sentence"),
                        "user_ans": st.session_state.get(f"reading_blank_{i}", ""),
                        "correct": q.get("answer"),
                        "exp": q.get("explanation_de")
                    }
                for i, q in enumerate(mcqs):
                    answers[f"Frage {i+1}"] = {
                        "question": q.get("question"),
                        "user_ans": st.session_state.get(f"reading_mcq_{i}", ""),
                        "correct": q.get("answer"),
                        "exp": q.get("explanation_de")
                    }
                pct_val = round(score / total * 100) if total > 0 else 0
                active_topic = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else "Lesen")
                storage.save_lsrw_submission(
                    pid,
                    "reading",
                    active_topic,
                    prompt_data={
                        "paragraph1": data.get("paragraph1", {}),
                        "paragraph2": data.get("paragraph2", {}),
                        "blanks": blanks,
                        "mcqs": mcqs
                    },
                    user_submission=json.dumps(answers, ensure_ascii=False),
                    feedback=f"Score: {score} / {total} Punkte ({pct_val}%).",
                    score=score,
                    total=total
                )
                st.session_state.lsrw_reading_score = score
                st.session_state.lsrw_reading_total = total
                st.session_state.lsrw_reading_submitted = True
                st.rerun()
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler beim Speichern der Auswertung: {e}")
    else:
        score = st.session_state.get("lsrw_reading_score", 0)
        total = st.session_state.get("lsrw_reading_total", 10)
        pct = round(score / total * 100) if total > 0 else 0
        badge = "🎉 AUSGEZEICHNET!" if pct >= 90 else "👏 SEHR GUT!" if pct >= 70 else "💪 WEITER SO!"
        st.markdown(f"""<div style="background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%); border-radius: 16px; padding: 24px; text-align: center; color: white; margin: 20px 0;">
<h2 style="margin: 0; color: #fef08a;">{badge}</h2>
<div style="font-size: 3rem; font-weight: 900; margin: 8px 0;">{score} <span style="font-size: 1.5rem; color: #93c5fd;">/ {total}</span></div>
<p style="margin: 0; color: #bfdbfe;">Getestete Grammatikthemen: {', '.join(topics)}</p>
</div>""", unsafe_allow_html=True)

        _render_loop_navigation_banner("reading", position="bottom")

        col_new_r, col_next_r = st.columns([1, 1])
        with col_new_r:
            if st.button("🔄 Neue Leseübung generieren", use_container_width=True, key="btn_new_reading"):
                st.session_state.pop("lsrw_reading_data", None)
                st.session_state.pop("lsrw_reading_submitted", None)
                st.session_state["lsrw_force_refresh_reading"] = True
                st.rerun()
        with col_next_r:
            active_t = topics[0] if topics else None
            if st.button("✍️ Weiter zu Modul 2: Schreiben (Writing) ➔", type="primary", use_container_width=True, key="btn_r_to_writing"):
                _switch_to_module("writing", active_t)

    # Modulspezifischer Verlauf (Unten als aufklappbarer Bereich)
    from src.components.flag_button import render_flag_question_button
    render_flag_question_button(
        module="reading",
        topic=str(chosen_topic),
        question_preview=str((data.get("paragraph1") or {}).get("title", "")),
        key_suffix=f"lsrw_read_{str(chosen_topic)[:20]}",
    )
    _render_module_history("reading", pid)


# ==============================================================================
# MODUL 2: SCHREIBEN (WRITING) — 100% Deutsch
# ==============================================================================

def _render_writing_module():
    pid = _get_active_player_id()
    api_key = storage.get_gemini_api_key()

    learned_list = [t["topic"] for t in storage.get_learned_topics(pid)]
    available_topics = []
    for t in learned_list:
        if t not in available_topics:
            available_topics.append(t)
    for t in PRESET_TOPICS:
        if t not in available_topics:
            available_topics.append(t)

    st.markdown("## ✍️ Modul 2: Schriftlicher Ausdruck")
    _render_loop_navigation_banner("writing", position="top")

    col_t1, col_t2, col_t3 = st.columns([2, 1, 1])
    with col_t1:
        topic_options = available_topics if len(learned_list) <= 1 else [f"🎯 Alle {len(learned_list)} aktiven Themen (Kumulativ)"] + available_topics
        chosen_topic = st.selectbox(
            "🎯 Grammatikthema für Schriftlichen Ausdruck wählen:",
            options=topic_options,
            key="lsrw_writing_topic_choice"
        )
    active_topics = learned_list if ("Alle" in chosen_topic and "aktiven Themen" in chosen_topic) else [chosen_topic]
    topics = active_topics

    with col_t2:
        if st.button("🔄 Generate New (AI)", key="btn_refresh_writing", use_container_width=True):
            st.session_state.pop("lsrw_writing_data", None)
            st.session_state.pop("lsrw_writing_evaluated", None)
            st.session_state.pop("lsrw_writing_feedback", None)
            st.session_state["lsrw_force_refresh_writing"] = True
            st.rerun()

    with col_t3:
        w_bank_ct = get_bank_count("writing", active_topics)
        btn_prev_w = f"📂 Practice Previous ({w_bank_ct})" if w_bank_ct > 0 else "📂 Practice Previous"
        if st.button(btn_prev_w, key="btn_prev_writing", use_container_width=True, disabled=(w_bank_ct == 0)):
            prev_w = get_bank_previous_exercise("writing", active_topics)
            if prev_w:
                st.session_state.lsrw_writing_data = prev_w
                st.session_state.pop("lsrw_writing_evaluated", None)
                st.session_state.pop("lsrw_writing_feedback", None)
                st.rerun()

    last_w_topic = st.session_state.get("lsrw_current_writing_topic", None)
    if last_w_topic != chosen_topic:
        st.session_state.lsrw_current_writing_topic = chosen_topic
        st.session_state.pop("lsrw_writing_data", None)
        st.session_state.pop("lsrw_writing_evaluated", None)
        st.session_state.pop("lsrw_writing_feedback", None)

    if "lsrw_writing_data" not in st.session_state:
        if not api_key:
            render_api_key_prompt("Schriftlicher Ausdruck (Writing)")
            return
        force_r = st.session_state.pop("lsrw_force_refresh_writing", False)
        prior_topics = [t for t in learned_list if t not in active_topics]
        # Instant SQL / cache hit check — zero loading overlay & zero rerun loop!
        cached_w = None if force_r else get_cached_exercise("writing", active_topics)
        if cached_w:
            st.session_state.lsrw_writing_data = cached_w
            st.session_state.lsrw_writing_evaluated = False
        else:
            past_subs = storage.get_lsrw_submissions(pid, module="writing", limit=25)
            topic_past = [s for s in past_subs if s.get("topic") == chosen_topic or chosen_topic in str(s.get("topic"))]
            past_scenarios = []
            for s in topic_past:
                pd = s.get("prompt_data", {})
                sc = pd.get("scenario_de") or pd.get("type") or pd.get("instructions_de")
                if sc and sc not in past_scenarios:
                    past_scenarios.append(sc[:80])
            render_phrase_loader("✍️ Erstelle Prüfungsaufgabe (Schreiben)...")
            try:
                data = generate_writing_prompt(
                    api_key, active_topics, lang="de",
                    force_refresh=force_r,
                    exclude_scenarios=past_scenarios,
                    prior_topics=prior_topics
                )
                st.session_state.lsrw_writing_data = data
                st.session_state.lsrw_writing_evaluated = False
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler bei der Aufgabenerstellung: {e}")
                return

    # Silently prefetch Reading, Listening & Speaking into SQL while user writes!
    if api_key and active_topics:
        trigger_prefetch(api_key, active_topics, exclude_module="writing", prior_topics=[t for t in learned_list if t not in active_topics])

    dismiss_phrase_loader()
    data = st.session_state.lsrw_writing_data
    evaluated = st.session_state.get("lsrw_writing_evaluated", False)

    task_type = data.get("type", "E-Mail")
    register = data.get("register", "informell")
    scenario_de = data.get("scenario_de", "")
    instructions_de = data.get("instructions_de", "")

    st.markdown(f"""<div style="background: #fefce8; border: 2px solid #fde047; border-radius: 14px; padding: 16px 20px; margin-bottom: 16px;">
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
<h4 style="margin: 0; color: #854d0e;">📝 Schreibaufgabe: {task_type}</h4>
<span style="background: #fbbf24; color: #78350f; padding: 3px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 700;">Stil: {register}</span>
</div>
<p style="font-size: 1rem; color: #1e293b; line-height: 1.6; margin-bottom: 6px;"><strong>Situation:</strong> {scenario_de}</p>
{f'<p style="font-size: 0.92rem; color: #713f12; margin: 0;"><strong>Anweisung:</strong> {instructions_de}</p>' if instructions_de else ''}
</div>""", unsafe_allow_html=True)

    st.markdown("**Leitpunkte (Gehen Sie auf alle Punkte ein):**")
    points = data.get("leitpunkte", [])
    for i, p in enumerate(points):
        st.markdown(f"  {i + 1}. {p}")

    word_count = data.get("word_count", 80)
    st.caption(f"Umfang: ca. {word_count} Wörter | Zu verwendende Grammatik: {', '.join(topics)}")

    if not evaluated:
        user_text = st.text_area(
            "Verfassen Sie hier Ihren deutschen Text:",
            height=260,
            placeholder="Sehr geehrte Damen und Herren, ... / Liebe/r ...,",
            key="lsrw_writing_input"
        )
        word_ct = len(user_text.split()) if user_text.strip() else 0
        st.caption(f"Aktuelle Wortanzahl: {word_ct} / ca. {word_count} Wörter")

        if st.button("🚀 Text zur Korrektur einreichen", type="primary", use_container_width=True, key="btn_submit_writing"):
            if not user_text.strip():
                st.warning("Bitte schreiben Sie zuerst einen Text, bevor Sie ihn einreichen!")
            else:
                render_phrase_loader("👩‍🏫 Prüfer analysiert Ihren Text und bewertet die Grammatik...")
                try:
                    feedback = evaluate_writing_submission(api_key, data, user_text, topics, lang="de")
                    st.session_state.lsrw_writing_feedback = feedback
                    st.session_state.lsrw_writing_evaluated = True
                    st.session_state.lsrw_writing_user_text = user_text
                    score = 8
                    match = re.search(r'(\d+[\.,]?\d*)\s*/\s*10', feedback)
                    if match:
                        try:
                            score = int(round(float(match.group(1).replace(",", "."))))
                        except Exception:
                            pass
                    active_topic = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else "Schreiben")
                    storage.save_lsrw_submission(
                        pid,
                        "writing",
                        active_topic,
                        prompt_data=data,
                        user_submission=user_text,
                        feedback=feedback,
                        score=score,
                        total=10
                    )
                    st.rerun()
                except Exception as e:
                    dismiss_phrase_loader()
                    st.error(f"Bewertungsfehler: {e}")
    else:
        st.markdown("**Ihr eingereichter Text:**")
        st.markdown(f"> {st.session_state.get('lsrw_writing_user_text', '')}")
        st.markdown("---")
        st.markdown("### 📋 Prüfungsbewertung & Korrektur")
        st.markdown(st.session_state.get("lsrw_writing_feedback", ""))

        _render_loop_navigation_banner("writing", position="bottom")

        col_new_w, col_next_w = st.columns([1, 1])
        with col_new_w:
            if st.button("🔄 Start New Writing Task", use_container_width=True, key="btn_new_writing"):
                st.session_state.pop("lsrw_writing_data", None)
                st.session_state.pop("lsrw_writing_evaluated", None)
                st.session_state.pop("lsrw_writing_feedback", None)
                st.session_state["lsrw_force_refresh_writing"] = True
                st.rerun()
        with col_next_w:
            active_t = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else None)
            if st.button("🎧 Weiter zu Modul 3: Hören (Listening) ➔", type="primary", use_container_width=True, key="btn_w_to_listening"):
                _switch_to_module("listening", active_t)

    # Modulspezifischer Verlauf (Unten als aufklappbarer Bereich)
    from src.components.flag_button import render_flag_question_button
    render_flag_question_button(
        module="writing",
        topic=str(chosen_topic),
        question_preview=str(data.get("scenario_de", ""))[:240],
        key_suffix=f"lsrw_write_{str(chosen_topic)[:20]}",
    )
    _render_module_history("writing", pid)


# ==============================================================================
# MODUL 3: HÖREN (LISTENING) — Modus: Einfach vs. Prüfung/Real (max. 2x)
# ==============================================================================

def _render_listening_module():
    pid = _get_active_player_id()
    api_key = storage.get_gemini_api_key()

    learned_list = [t["topic"] for t in storage.get_learned_topics(pid)]
    available_topics = []
    for t in learned_list:
        if t not in available_topics:
            available_topics.append(t)
    for t in PRESET_TOPICS:
        if t not in available_topics:
            available_topics.append(t)

    st.markdown("## 🎧 Modul 3: Hörverstehen (Blind-Modus)")
    _render_loop_navigation_banner("listening", position="top")

    col_mode, col_topic = st.columns([1, 1], gap="medium")
    with col_mode:
        selected_mode = st.selectbox(
            "Hörverstehensmodus wählen:",
            options=[
                "Einfach (Easy: 1 Audio pro Frage)",
                "Prüfung / Real (Goethe-Format: 1 Hörtext, max. 2x hören, 5 Fragen)"
            ],
            key="lsrw_hoeren_mode"
        )

    with col_topic:
        topic_options = available_topics if len(learned_list) <= 1 else [f"🎯 Alle {len(learned_list)} aktiven Themen (Kumulativ)"] + available_topics
        chosen_topic = st.selectbox(
            "🎯 Grammatikthema für Hörverstehen wählen:",
            options=topic_options,
            key="lsrw_listening_topic_choice"
        )

    # Bei Themen- oder Moduswechsel Daten gezielt zurücksetzen
    last_mode = st.session_state.get("lsrw_current_listening_mode", None)
    last_topic = st.session_state.get("lsrw_current_listening_topic", None)

    if last_mode != selected_mode or last_topic != chosen_topic:
        st.session_state.lsrw_current_listening_mode = selected_mode
        st.session_state.lsrw_current_listening_topic = chosen_topic
        st.session_state.pop("lsrw_listening_data", None)
        st.session_state.pop("lsrw_real_data", None)
        st.session_state.pop("lsrw_listening_submitted", None)
        st.session_state.pop("lsrw_real_submitted", None)
        st.session_state["lsrw_real_play_count"] = 0

    active_topics = learned_list if ("Alle" in chosen_topic and "aktiven Themen" in chosen_topic) else [chosen_topic]
    topics = active_topics
    is_real_mode = "Prüfung" in selected_mode
    mod_key = "listening_real" if is_real_mode else "listening_easy"

    col_btn_new, col_btn_prev = st.columns([1, 1])
    with col_btn_new:
        if st.button("🔄 Generate New (AI)", key="btn_refresh_listening", use_container_width=True):
            if is_real_mode:
                st.session_state.pop("lsrw_real_data", None)
                st.session_state["lsrw_force_refresh_listening_real"] = True
            else:
                st.session_state.pop("lsrw_listening_data", None)
                st.session_state["lsrw_force_refresh_listening_easy"] = True
            st.rerun()

    with col_btn_prev:
        l_bank_ct = get_bank_count(mod_key, active_topics)
        btn_prev_l = f"📂 Practice Previous ({l_bank_ct})" if l_bank_ct > 0 else "📂 Practice Previous"
        if st.button(btn_prev_l, key="btn_prev_listening", use_container_width=True, disabled=(l_bank_ct == 0)):
            prev_l = get_bank_previous_exercise(mod_key, active_topics)
            if prev_l:
                if is_real_mode:
                    st.session_state.lsrw_real_data = prev_l
                    st.session_state.lsrw_real_submitted = False
                    st.session_state["lsrw_real_play_count"] = 0
                else:
                    st.session_state.lsrw_listening_data = prev_l
                    st.session_state.lsrw_listening_submitted = False
                st.rerun()

    if not api_key:
        render_api_key_prompt("Hörverstehen (Listening)")
        return

    if is_real_mode:
        _render_listening_real_exam(api_key, active_topics, pid, chosen_topic=chosen_topic)
    else:
        _render_listening_easy_mode(api_key, active_topics, pid, chosen_topic=chosen_topic)

    # Modulspezifischer Verlauf (Unten als aufklappbarer Bereich)
    _render_module_history("listening", pid)


def _render_listening_easy_mode(api_key, topics, pid, chosen_topic: str = ""):
    """Einfacher Modus: 10 Sätze, jeweils 1 Audio pro Frage."""
    st.markdown("""<div style="background: #fef3c7; border: 2px solid #fbbf24; border-radius: 12px; padding: 12px 18px; margin: 12px 0 16px 0;">
<strong>🎧 Modus Einfach:</strong> Sie hören für jede Frage einen einzelnen deutschen Satz.
Klicken Sie auf 🔊, um den Satz anzuhören. Der Satztext bleibt verborgen!
</div>""", unsafe_allow_html=True)

    if "lsrw_listening_data" not in st.session_state:
        force_r = st.session_state.pop("lsrw_force_refresh_listening_easy", False)
        learned_list = [t["topic"] for t in storage.get_learned_topics(pid)]
        prior_topics = [t for t in learned_list if t not in topics]
        cached_le = None if force_r else get_cached_exercise("listening_easy", topics)
        if cached_le:
            st.session_state.lsrw_listening_data = cached_le
            st.session_state.lsrw_listening_submitted = False
        else:
            past_subs = storage.get_lsrw_submissions(pid, module="listening", limit=25)
            topic_past = [s for s in past_subs if s.get("topic") in topics or any(t in str(s.get("topic")) for t in topics)]
            past_scenarios = [s.get("prompt_data", {}).get("title") for s in topic_past if s.get("prompt_data")]
            render_phrase_loader("🎧 Erstelle 5 Hörübungen zu Ihren Grammatikthemen...")
            try:
                data = generate_listening_exercise(
                    api_key, topics, lang="de",
                    force_refresh=force_r,
                    exclude_scenarios=past_scenarios,
                    prior_topics=prior_topics
                )
                st.session_state.lsrw_listening_data = data
                st.session_state.lsrw_listening_submitted = False
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler bei der Audioerstellung: {e}")
                return

    if api_key and topics:
        trigger_prefetch(api_key, topics, exclude_module="listening_easy")

    dismiss_phrase_loader()
    data = st.session_state.lsrw_listening_data
    items = data.get("items", [])[:5]
    submitted = st.session_state.get("lsrw_listening_submitted", False)

    if not items:
        st.error("Keine Hörübungen vorhanden. Bitte erneut versuchen.")
        return

    if not submitted:
        for i, item in enumerate(items):
            sentence = item.get("sentence_de", "")
            question = item.get("question_de", "Was ist richtig?")
            options = item.get("options", [])
            safe_text = json.dumps(sentence)

            st.markdown("---")
            st.markdown(f"#### Frage {i + 1} von {len(items)}")

            # Audio-Button (Kein Text sichtbar!)
            components.html(f"""
<div style="display: flex; align-items: center; gap: 12px; margin: 6px 0;">
<button onclick="playEasy{i}()" style="
background: linear-gradient(135deg, #2563eb, #1d4ed8); color: white; border: none;
border-radius: 10px; padding: 10px 20px; font-size: 14px; font-weight: 700;
cursor: pointer; display: flex; align-items: center; gap: 8px;
box-shadow: 0 4px 12px rgba(37,99,235,0.25);
" onmouseover="this.style.transform='scale(1.02)'" onmouseout="this.style.transform='scale(1)'">
🔊 Satz {i + 1} anhören
</button>
<span id="st_easy_{i}" style="font-size: 0.85rem; color: #64748b;">Klicken zum Anhören</span>
</div>
<script>
function playEasy{i}() {{
if ('speechSynthesis' in window) {{
window.speechSynthesis.cancel();
var u = new SpeechSynthesisUtterance({safe_text});
u.lang = 'de-DE'; u.rate = 0.85;
document.getElementById('st_easy_{i}').innerText = '▶️ Audio wird abgespielt...';
u.onend = function() {{ document.getElementById('st_easy_{i}').innerText = '✅ Angehört. Bitte Antwort wählen.'; }};
window.speechSynthesis.speak(u);
}}
}}
</script>""", height=55)

            st.markdown(f"**❓ {question}**")
            st.radio(
                f"Antwort für Frage {i + 1}:",
                options=options,
                index=None,  # WICHTIG: Keine Vorbelegung!
                key=f"listening_q_{i}",
                label_visibility="collapsed"
            )

        if st.button("🚀 Alle 5 Antworten abgeben", type="primary", use_container_width=True, key="btn_submit_easy_hoeren"):
            render_phrase_loader("🎧 Hörverstehen wird ausgewertet und gespeichert...")
            try:
                score = 0
                for i, item in enumerate(items):
                    user_ans = st.session_state.get(f"listening_q_{i}", "")
                    correct = item.get("answer", "")
                    if user_ans and user_ans.strip().lower() == correct.strip().lower():
                        score += 1
                user_answers = {f"Frage {i+1}": {"question": itm.get("question_de"), "spoken": itm.get("spoken_sentence_de"), "user_ans": st.session_state.get(f"listening_q_{i}", ""), "correct": itm.get("answer"), "exp": itm.get("explanation_de")} for i, itm in enumerate(items)}
                active_topic = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else "Hören")
                storage.save_lsrw_submission(
                    pid,
                    "listening",
                    active_topic,
                    prompt_data={"mode": "easy", "items": items},
                    user_submission=json.dumps(user_answers, ensure_ascii=False),
                    feedback=f"Score: {score} / {len(items)} Richtige Antworten.",
                    score=score,
                    total=len(items)
                )
                st.session_state.lsrw_listening_score = score
                st.session_state.lsrw_listening_submitted = True
                st.rerun()
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler beim Speichern der Auswertung: {e}")

    else:
        score = st.session_state.get("lsrw_listening_score", 0)
        total = len(items)
        pct = round(score / total * 100) if total > 0 else 0
        badge = "🎉 AUSGEZEICHNET!" if pct >= 90 else "👏 SEHR GUT!" if pct >= 70 else "💪 WEITER SO!"

        st.markdown(f"""<div style="background: linear-gradient(135deg, #92400e 0%, #d97706 100%); border-radius: 16px; padding: 24px; text-align: center; color: white; margin: 16px 0;">
<h2 style="margin: 0; color: #fef08a;">{badge}</h2>
<div style="font-size: 3rem; font-weight: 900; margin: 8px 0;">{score} <span style="font-size: 1.5rem; color: #fde68a;">/ {total}</span></div>
<p style="margin: 0; color: #fef3c7;">Hörverstehen (Einfach) — Themen: {', '.join(topics)}</p>
</div>""", unsafe_allow_html=True)

        st.markdown("### 📋 Auflösung & Transkripte")
        for i, item in enumerate(items):
            user_ans = st.session_state.get(f"listening_q_{i}", None)
            correct = item.get("answer", "")
            is_right = str(user_ans).strip().lower() == correct.strip().lower()
            icon = "✅" if is_right else "❌"
            sentence = item.get("sentence_de", "")

            st.markdown(f"**{i + 1}.** {icon} {item.get('question_de', '')}")
            st.markdown(f"   🔊 **Gesprochener Satz:** *\"{sentence}\"*")
            st.markdown(f"   Ihre Antwort: **{user_ans or 'Keine Antwort'}** | Richtige Lösung: **{correct}**")
            exp = item.get("explanation_de", "")
            if exp:
                st.caption(f"   💡 {exp}")

        _render_loop_navigation_banner("listening", position="bottom_easy")

        col_new_l1, col_next_l1 = st.columns([1, 1])
        with col_new_l1:
            if st.button("🔄 Neue Hörverstehensrunde starten", use_container_width=True, key="btn_new_listening_easy"):
                st.session_state.pop("lsrw_listening_data", None)
                st.session_state.pop("lsrw_listening_submitted", None)
                st.session_state["lsrw_force_refresh_listening_easy"] = True
                st.rerun()
        with col_next_l1:
            active_t = topics[0] if topics else None
            if st.button("🗣️ Weiter zu Modul 4: Sprechen (Speaking) ➔", type="primary", use_container_width=True, key="btn_l_to_speaking_easy"):
                _switch_to_module("speaking", active_t)


def _render_listening_real_exam(api_key, topics, pid, chosen_topic: str = ""):
    """Echter Prüfungsmodus: 1 zusammenhängender A2/B1 Hörtext, max. 2x abspielen, 10 Fragen."""
    st.markdown("""<div style="background: #eff6ff; border: 2px solid #3b82f6; border-radius: 14px; padding: 14px 20px; margin: 12px 0 16px 0;">
<h4 style="margin: 0 0 6px 0; color: #1e40af;">🎓 Goethe-Zertifikat B1 Prüfungssimulation (Hören)</h4>
<p style="margin: 0; font-size: 0.95rem; color: #1e293b;">
<strong>Prüfungsregel:</strong> Sie hören diesen zusammenhängenden Text <strong>genau zweimal (max. 2x)</strong>.
Nach dem zweiten Mal ist das Abspielen gesperrt. Beantworten Sie anschließend die 10 Prüfungsfragen unten.
</p>
</div>""", unsafe_allow_html=True)

    if "lsrw_real_data" not in st.session_state:
        force_r = st.session_state.pop("lsrw_force_refresh_listening_real", False)
        learned_list = [t["topic"] for t in storage.get_learned_topics(pid)]
        prior_topics = [t for t in learned_list if t not in topics]
        cached_lr = None if force_r else get_cached_exercise("listening_real", topics)
        if cached_lr:
            st.session_state.lsrw_real_data = cached_lr
            st.session_state.lsrw_real_submitted = False
            st.session_state["lsrw_real_play_count"] = 0
        else:
            past_subs = storage.get_lsrw_submissions(pid, module="listening", limit=25)
            topic_past = [s for s in past_subs if s.get("topic") in topics or any(t in str(s.get("topic")) for t in topics)]
            past_scenarios = [s.get("prompt_data", {}).get("title") for s in topic_past if s.get("prompt_data")]
            render_phrase_loader("🎧 Generiere zusammenhängenden Goethe-Prüfungstext und 5 Fragen...")
            try:
                data = generate_real_listening_exam(
                    api_key, topics,
                    force_refresh=force_r,
                    exclude_scenarios=past_scenarios,
                    prior_topics=prior_topics
                )
                st.session_state.lsrw_real_data = data
                st.session_state.lsrw_real_submitted = False
                st.session_state["lsrw_real_play_count"] = 0
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler bei der Prüfungserstellung: {e}")
                return

    if api_key and topics:
        trigger_prefetch(api_key, topics, exclude_module="listening_real")

    dismiss_phrase_loader()
    data = st.session_state.lsrw_real_data
    title = data.get("title", "Prüfungshörtext")
    full_audio = data.get("full_audio_text", "")
    questions = data.get("questions", [])[:5]
    submitted = st.session_state.get("lsrw_real_submitted", False)

    play_count = st.session_state.get("lsrw_real_play_count", 0)
    safe_full_text = json.dumps(full_audio)

    # Audio-Bedienfeld mit 2x-Beschränkung
    st.markdown("### 🎙️ Audio-Wiedergabe (Maximal 2x)")

    col_btn, col_status = st.columns([1, 2])
    with col_btn:
        if play_count < 2 and not submitted:
            btn_label = f"🔊 Hörtext abspielen ({play_count + 1} / 2)"
            if st.button(btn_label, type="primary", use_container_width=True, key=f"btn_real_play_{play_count}"):
                st.session_state["lsrw_real_play_count"] = play_count + 1
                st.session_state["lsrw_real_trigger_audio"] = True
                st.rerun()
        else:
            st.button("⛔ Limit erreicht (2 von 2 Mal)", disabled=True, use_container_width=True, key="btn_real_play_locked")

    with col_status:
        if play_count == 0:
            st.info("Noch nicht abgespielt. Klicken Sie links auf den Button, um den Text zum 1. Mal zu hören.")
        elif play_count == 1:
            st.warning("1 von 2 Mal gehört. Sie können den Text noch **ein einziges Mal** wiederholen.")
        else:
            st.error("⛔ Sie haben den Text bereits 2 Mal gehört (Prüfungslimit erreicht). Beantworten Sie nun die Fragen.")

    # JavaScript Audio-Player, wenn Play geklickt wurde
    if st.session_state.get("lsrw_real_trigger_audio", False):
        st.session_state["lsrw_real_trigger_audio"] = False
        components.html(f"""
<div id="playing_status" style="padding: 10px; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 8px; color: #065f46; font-size: 14px; font-weight: 700;">
▶️ Hörtext wird abgespielt... Bitte aufmerksam zuhören!
</div>
<script>
if ('speechSynthesis' in window) {{
    window.speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance({safe_full_text});
    u.lang = 'de-DE';
    u.rate = 0.88;
    u.onend = function() {{
        var el = document.getElementById('playing_status');
        if (el) {{
            el.innerText = '✅ Wiedergabe beendet.';
            el.style.background = '#eff6ff';
            el.style.color = '#1e40af';
        }}
    }};
    window.speechSynthesis.speak(u);
}} else {{
    alert('Sprachausgabe im Browser nicht unterstützt.');
}}
</script>
""", height=50)

    # 5 Prüfungsfragen
    st.markdown("---")
    st.markdown("### 📋 Prüfungsfragen (5 Aufgaben zum Hörtext - Goethe Teil 1 Standard)")

    if not submitted:
        for i, q in enumerate(questions):
            q_text = q.get("question_de", f"Frage {i + 1}")
            options = q.get("options", [])
            key = f"real_exam_q_{i}"

            st.markdown(f"**{i + 1}. {q_text}**")
            st.radio(
                f"Auswahl zu Frage {i + 1}:",
                options=options,
                index=None,  # WICHTIG: Keine Vorbelegung!
                key=key,
                label_visibility="collapsed"
            )
            st.markdown("<div style='margin-bottom: 8px;'></div>", unsafe_allow_html=True)

        if st.button("🚀 Prüfungsergebnis abgeben & auswerten", type="primary", use_container_width=True, key="btn_submit_real_exam"):
            render_phrase_loader("🎧 Prüfungsergebnis wird ausgewertet und gespeichert...")
            try:
                score = 0
                for i, q in enumerate(questions):
                    user_ans = st.session_state.get(f"real_exam_q_{i}", "")
                    correct = q.get("answer", "")
                    if user_ans and user_ans.strip().lower() == correct.strip().lower():
                        score += 1
                user_answers = {f"Frage {i+1}": {"question": q.get("question_de"), "user_ans": st.session_state.get(f"real_exam_q_{i}", ""), "correct": q.get("answer"), "exp": q.get("explanation_de")} for i, q in enumerate(questions)}
                pct_val = round(score / len(questions) * 100) if questions else 0
                active_topic = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else "Hören")
                storage.save_lsrw_submission(
                    pid,
                    "listening",
                    active_topic,
                    prompt_data={"mode": "real_exam", "passage_de": data.get("passage_de", ""), "questions": questions},
                    user_submission=json.dumps(user_answers, ensure_ascii=False),
                    feedback=f"Score: {score} / {len(questions)} Richtige Antworten ({pct_val}%).",
                    score=score,
                    total=len(questions)
                )
                st.session_state.lsrw_real_score = score
                st.session_state.lsrw_real_submitted = True
                st.rerun()
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler beim Speichern der Auswertung: {e}")

    else:
        score = st.session_state.get("lsrw_real_score", 0)
        total = len(questions)
        pct = round(score / total * 100) if total > 0 else 0
        badge = "🎉 BESTANDEN (AUSGEZEICHNET)!" if pct >= 90 else "👏 BESTANDEN (SEHR GUT)!" if pct >= 60 else "💪 NICHT BESTANDEN (NOCHMAL ÜBEN)!"

        st.markdown(f"""<div style="background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%); border-radius: 16px; padding: 24px; text-align: center; color: white; margin: 16px 0;">
<h2 style="margin: 0; color: #fef08a;">{badge}</h2>
<div style="font-size: 3rem; font-weight: 900; margin: 8px 0;">{score} <span style="font-size: 1.5rem; color: #93c5fd;">/ {total}</span></div>
<p style="margin: 0; color: #bfdbfe;">Goethe B1 Hörverstehen (Echte Prüfung) — Themen: {', '.join(topics)}</p>
</div>""", unsafe_allow_html=True)

        # Transkript offenlegen
        with st.expander("📄 Vollständiges Prüfungs-Transkript anzeigen (Text zum Nachlesen)"):
            st.markdown(f"**Titel:** {title}")
            st.markdown(f"> {full_audio}")

        st.markdown("### 📋 Detailauswertung der 10 Fragen")
        for i, q in enumerate(questions):
            user_ans = st.session_state.get(f"real_exam_q_{i}", None)
            correct = q.get("answer", "")
            is_right = str(user_ans).strip().lower() == correct.strip().lower()
            icon = "✅" if is_right else "❌"

            st.markdown(f"**{i + 1}.** {icon} {q.get('question_de', '')}")
            st.markdown(f"   Ihre Antwort: **{user_ans or 'Keine Antwort'}** | Richtige Lösung: **{correct}**")
            exp = q.get("explanation_de", "")
            if exp:
                st.caption(f"   💡 Erklärung: {exp}")

        _render_loop_navigation_banner("listening", position="bottom_real")

        col_new_l2, col_next_l2 = st.columns([1, 1])
        with col_new_l2:
            if st.button("🔄 Neue Prüfungssimulation starten", use_container_width=True, key="btn_new_real_exam"):
                st.session_state.pop("lsrw_real_data", None)
                st.session_state.pop("lsrw_real_submitted", None)
                st.session_state["lsrw_real_play_count"] = 0
                st.session_state["lsrw_force_refresh_listening_real"] = True
                st.rerun()
        with col_next_l2:
            active_t = topics[0] if topics else None
            if st.button("🗣️ Weiter zu Modul 4: Sprechen (Speaking) ➔", type="primary", use_container_width=True, key="btn_l_to_speaking_real"):
                _switch_to_module("speaking", active_t)


# ==============================================================================
# MODUL 4: SPRECHEN (SPEAKING) — Solitär-Karten & Mikrofon (100% Deutsch)
# ==============================================================================

def _render_speaking_module():
    pid = _get_active_player_id()
    api_key = storage.get_gemini_api_key()

    learned_list = [t["topic"] for t in storage.get_learned_topics(pid)]
    available_topics = []
    for t in learned_list:
        if t not in available_topics:
            available_topics.append(t)
    for t in PRESET_TOPICS:
        if t not in available_topics:
            available_topics.append(t)

    st.markdown("## 🗣️ Modul 4: Mündlicher Ausdruck (Sprechen)")
    _render_loop_navigation_banner("speaking", position="top")

    col_t1, col_t2 = st.columns([3, 1])
    with col_t1:
        topic_options = available_topics if len(learned_list) <= 1 else [f"🎯 Alle {len(learned_list)} aktiven Themen (Kumulativ)"] + available_topics
        chosen_topic = st.selectbox(
            "🎯 Grammatikthema für Mündlichen Ausdruck wählen:",
            options=topic_options,
            key="lsrw_speaking_topic_choice"
        )
    with col_t2:
        if st.button("🔄 Neue Karten", key="btn_refresh_speaking", use_container_width=True):
            st.session_state.pop("lsrw_speaking_cards", None)
            st.session_state["lsrw_force_refresh_speaking"] = True
            st.rerun()

    active_topics = learned_list if ("Alle" in chosen_topic and "aktiven Themen" in chosen_topic) else [chosen_topic]
    topics = active_topics

    last_s_topic = st.session_state.get("lsrw_current_speaking_topic", None)
    if last_s_topic != chosen_topic:
        st.session_state.lsrw_current_speaking_topic = chosen_topic
        st.session_state.pop("lsrw_speaking_cards", None)
        st.session_state.pop("lsrw_speaking_revealed", None)
        st.session_state.pop("lsrw_speaking_evaluated", None)

    st.markdown("""<div style="background: #f5f3ff; border: 2px solid #c4b5fd; border-radius: 12px; padding: 12px 18px; margin-bottom: 16px;">
<strong>🃏 Solitär-Modus:</strong> Decken Sie eine der verdeckten Themenkarten auf.
Sprechen Sie anschließend frei und auf Deutsch über das Thema in Ihr Mikrofon (kein Lesen oder Schreiben!).
</div>""", unsafe_allow_html=True)

    if "lsrw_speaking_cards" not in st.session_state:
        if not api_key:
            render_api_key_prompt("Mündlicher Ausdruck (Sprechen)")
            return
        force_r = st.session_state.pop("lsrw_force_refresh_speaking", False)
        prior_topics = [t for t in learned_list if t not in active_topics]
        cached_sp = None if force_r else get_cached_exercise("speaking", active_topics)
        if cached_sp:
            st.session_state.lsrw_speaking_cards = cached_sp
            st.session_state.lsrw_speaking_revealed = None
            st.session_state.lsrw_speaking_evaluated = False
        else:
            past_subs = storage.get_lsrw_submissions(pid, module="speaking", limit=25)
            topic_past = [s for s in past_subs if s.get("topic") == chosen_topic or chosen_topic in str(s.get("topic"))]
            past_scenarios = [s.get("prompt_data", {}).get("card_title") for s in topic_past if s.get("prompt_data")]
            render_phrase_loader("🃏 Generiere 8 Prüfungskarten...")
            try:
                cards = generate_speaking_cards(
                    api_key, active_topics,
                    force_refresh=force_r,
                    exclude_scenarios=past_scenarios,
                    prior_topics=prior_topics
                )
                st.session_state.lsrw_speaking_cards = cards
                st.session_state.lsrw_speaking_revealed = None
                st.session_state.lsrw_speaking_evaluated = False
            except Exception as e:
                dismiss_phrase_loader()
                st.error(f"Fehler beim Erstellen der Karten: {e}")
                return

    if api_key and active_topics:
        trigger_prefetch(api_key, active_topics, exclude_module="speaking", prior_topics=[t for t in learned_list if t not in active_topics])

    dismiss_phrase_loader()
    cards = st.session_state.lsrw_speaking_cards
    revealed = st.session_state.get("lsrw_speaking_revealed", None)
    evaluated = st.session_state.get("lsrw_speaking_evaluated", False)

    if revealed is None and not evaluated:
        st.markdown("### 🃏 Wählen Sie eine verdeckte Karte:")
        cols_per_row = 4
        rows = [cards[i:i + cols_per_row] for i in range(0, len(cards), cols_per_row)]
        for row_cards in rows:
            cols = st.columns(cols_per_row)
            for j, card in enumerate(row_cards):
                with cols[j]:
                    card_id = card.get("id", j + 1)
                    st.markdown(f"""<div style="background: linear-gradient(135deg, #312e81, #4c1d95); border-radius: 16px;
padding: 26px 10px; text-align: center; min-height: 110px; display: flex; flex-direction: column; align-items: center; justify-content: center;
box-shadow: 0 6px 18px rgba(76,29,149,0.25); border: 2px solid #7c3aed;">
<span style="font-size: 2.3rem;">🂠</span>
<span style="color: #c4b5fd; font-size: 0.85rem; margin-top: 6px; font-weight: 700;">Karte {card_id}</span>
</div>""", unsafe_allow_html=True)
                    if st.button(f"Karte {card_id} aufdecken", use_container_width=True, key=f"flip_{card_id}"):
                        st.session_state.lsrw_speaking_revealed = card
                        st.rerun()

    elif revealed and not evaluated:
        topic_de = revealed.get("topic_de", "Thema")
        hint_de = revealed.get("hint_de", "Sprechen Sie frei über Ihre Erfahrungen.")
        grammar = revealed.get("grammar_focus", ", ".join(topics))

        st.markdown(f"""<div style="background: linear-gradient(135deg, #7c3aed, #a78bfa); border-radius: 20px;
padding: 28px; text-align: center; color: white; margin: 16px 0;
box-shadow: 0 8px 30px rgba(124,58,237,0.3);">
<div style="font-size: 0.9rem; color: #ddd6fe; margin-bottom: 6px;">IHRE THEMENKARTE:</div>
<div style="font-size: 3rem; font-weight: 900; margin: 6px 0;">🎤 {topic_de}</div>
<div style="font-size: 1.05rem; color: #f5f3ff; margin-top: 10px; line-height: 1.5;">{hint_de}</div>
<div style="margin-top: 10px; font-size: 0.85rem; color: #e9d5ff;">Grammatik-Fokus: <strong>{grammar}</strong></div>
</div>""", unsafe_allow_html=True)

        st.markdown("### 🎙️ Sprechen Sie jetzt (Sprechen Sie Deutsch)")
        st.caption("Drücken Sie auf 🔴, um die Aufnahme zu starten. Sprechen Sie mindestens 1-2 Minuten frei auf Deutsch.")

        audio_capture = st.audio_input(
            "Mikrofon-Eingabe (Deutsch):",
            key=f"speaking_audio_{revealed.get('id', 0)}"
        )

        col_voice, col_text = st.columns([2, 1])
        with col_voice:
            if st.button("🚀 Sprachaufnahme zur Bewertung einreichen", type="primary", use_container_width=True,
                         key="btn_submit_speaking", disabled=(audio_capture is None)):
                raw_bytes = audio_capture.getvalue()
                audio_mime = audio_capture.type or "audio/wav"
                render_phrase_loader("🎧 Prüfer hört Ihre Aufnahme an und bewertet Aussprache & Grammatik...")
                try:
                    feedback = evaluate_speaking_response(
                        api_key, topic_de, grammar,
                        lang="de",
                        raw_audio=raw_bytes,
                        audio_mime=audio_mime
                    )
                    st.session_state.lsrw_speaking_feedback = feedback
                    st.session_state.lsrw_speaking_evaluated = True
                    score = 8
                    match = re.search(r'(\d+[\.,]?\d*)\s*/\s*10', feedback)
                    if match:
                        try:
                            score = int(round(float(match.group(1).replace(",", "."))))
                        except Exception:
                            pass
                    active_topic = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else "Sprechen")
                    storage.save_lsrw_submission(
                        pid,
                        "speaking",
                        active_topic,
                        prompt_data=revealed if isinstance(revealed, dict) else {"topic_de": topic_de},
                        user_submission=f"Sprachaufnahme ({audio_mime}) erfolgreich eingereicht.",
                        feedback=feedback,
                        score=score,
                        total=10
                    )
                    st.rerun()
                except Exception as e:
                    dismiss_phrase_loader()
                    st.error(f"Bewertungsfehler: {e}")

        with col_text:
            with st.expander("⌨️ Textuelle Eingabe (falls kein Mikrofon verfügbar)"):
                typed = st.text_input("Geben Sie Ihren gesprochenen Text ein:", key="speaking_typed_fallback")
                if st.button("Text absenden", key="btn_speaking_typed"):
                    if not typed.strip():
                        st.warning("Bitte geben Sie zuerst Ihren gesprochenen Text ein.")
                    else:
                        render_phrase_loader("📝 Prüfer bewertet Ihren mündlichen Text...")
                        try:
                            feedback = evaluate_speaking_response(
                                api_key, topic_de, grammar,
                                lang="de", typed_text=typed.strip()
                            )
                            st.session_state.lsrw_speaking_feedback = feedback
                            st.session_state.lsrw_speaking_evaluated = True
                            score = 8
                            match = re.search(r'(\d+[\.,]?\d*)\s*/\s*10', feedback)
                            if match:
                                try:
                                    score = int(round(float(match.group(1).replace(",", "."))))
                                except Exception:
                                    pass
                            active_topic = chosen_topic if chosen_topic and "Alle" not in chosen_topic else (topics[0] if topics else "Sprechen")
                            storage.save_lsrw_submission(
                                pid,
                                "speaking",
                                active_topic,
                                prompt_data=revealed if isinstance(revealed, dict) else {"topic_de": topic_de},
                                user_submission=typed.strip(),
                                feedback=feedback,
                                score=score,
                                total=10
                            )
                            st.rerun()
                        except Exception as e:
                            dismiss_phrase_loader()
                            st.error(f"Bewertungsfehler: {e}")

    else:
        st.markdown("### 📝 Bewertung des mündlichen Ausdrucks")
        st.markdown(st.session_state.get("lsrw_speaking_feedback", ""))

        _render_loop_navigation_banner("speaking", position="bottom")

        col_new, col_hub, col_next_s = st.columns([1, 1, 1])
        with col_new:
            if st.button("🃏 Andere Karte aufdecken", use_container_width=True, key="btn_new_card"):
                st.session_state.lsrw_speaking_revealed = None
                st.session_state.lsrw_speaking_evaluated = False
                st.session_state.pop("lsrw_speaking_feedback", None)
                st.rerun()
        with col_hub:
            if st.button("🔄 Neue Kartenserie generieren", use_container_width=True, key="btn_new_cards"):
                st.session_state.pop("lsrw_speaking_cards", None)
                st.session_state.pop("lsrw_speaking_revealed", None)
                st.session_state.pop("lsrw_speaking_evaluated", None)
                st.session_state["lsrw_force_refresh_speaking"] = True
                st.rerun()
        with col_next_s:
            active_t = topics[0] if topics else None
            if st.button("📖 Weiter zu Modul 1: Lesen (Reading) ➔", type="primary", use_container_width=True, key="btn_s_to_reading"):
                _switch_to_module("reading", active_t)

    # Modulspezifischer Verlauf (Unten als aufklappbarer Bereich)
    _render_module_history("speaking", pid)
