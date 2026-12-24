import streamlit as st


def render_home_view():
    """Renders the main Exam Portal Dashboard with Practice Arenas, Speaking & Modules."""
    st.markdown("""
    <div class="home-hero">
        <h1>🇩🇪 Goethe-Zertifikat B1 Hub</h1>
        <p>Your Complete Exam Preparation & Competition Platform with Telugu & Kannada Support</p>
    </div>
    """, unsafe_allow_html=True)

    # On non-desktop (<= 1024px), keep Live German Friend, Practice for Exam (LSRW), and Progress on Home
    with st.container(key="home_core_cards"):
        # 1. Live German Friend (Real-Time Voice Conversation)
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #7c3aed; background: linear-gradient(135deg, #eef2ff 0%, #f5f3ff 100%);">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
<span style="font-size: 2.5rem;">🎙️🎧💬</span>
<span style="background: #ede9fe; color: #6d28d9; font-weight: 700; font-size: 0.82rem; padding: 4px 10px; border-radius: 999px;">
● LIVE VOICE
</span>
</div>
<h3 style="margin: 0; color: #4c1d95;">Live German Friend (Hands-Free Conversation)</h3>
<p style="font-size: 0.9rem; color: #3730a3; margin: 8px 0 16px 0;">
Put on your headphones and talk live in German with <strong>Lukas, Anna, Jonas, or Lea</strong>. They listen to your voice, answer right back out loud, show live transcripts, and gently help you sound natural!
</p>
</div>
</div>""", unsafe_allow_html=True)
        if st.button("🎙️ Talk to Your German Friend ➔", type="primary", use_container_width=True, key="btn_home_live_friend"):
            st.session_state.app_view = "live_friend"
            st.query_params["view"] = "live_friend"
            st.rerun()

        st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)

        # 2. Practice for Exam (LSRW)
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #3b82f6;">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
<span style="font-size: 2.5rem;">🎓📖✍️🎧</span>
<span style="background: #eff6ff; color: #1d4ed8; font-weight: 700; font-size: 0.82rem; padding: 4px 10px; border-radius: 999px;">
● PRACTICE FOR EXAM (LSRW)
</span>
</div>
<h3 style="margin: 0; color: #1e40af;">Practice for Exam (LSRW)</h3>
<p style="font-size: 0.9rem; color: #475569; margin: 8px 0 16px 0;">
Practice only the topics you like — pick a <strong>single topic</strong> or combine multiple topics across <strong>Lesen</strong> (Reading), <strong>Schreiben</strong> (Writing), <strong>Hören</strong> (Listening), and <strong>Sprechen</strong> (Speaking).
</p>
</div>
</div>""", unsafe_allow_html=True)
        if st.button("🎯 Practice for Exam (LSRW) ➔", type="primary", use_container_width=True, key="btn_home_lsrw"):
            st.session_state.app_view = "lsrw"
            st.session_state.lsrw_module = "hub"
            st.query_params["view"] = "lsrw"
            st.query_params["mod"] = "hub"
            st.rerun()

        st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)

        # 3. Learning Progress & Exam Readiness
        st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #10b981; background: linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%);">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
<span style="font-size: 2.5rem;">📊🎯📈</span>
<span style="background: #dcfce7; color: #15803d; font-weight: 700; font-size: 0.82rem; padding: 4px 10px; border-radius: 999px;">
● PROGRESS
</span>
</div>
<h3 style="margin: 0; color: #166534;">Progress & Exam Readiness</h3>
<p style="font-size: 0.9rem; color: #14532d; margin: 8px 0 16px 0;">
Track your progress across Reading, Writing, Listening, and Speaking with readiness scoring, retention forecasts, and grammar strengths.
</p>
</div>
</div>""", unsafe_allow_html=True)
        if st.button("📊 View Progress & Exam Readiness ➔", type="primary", use_container_width=True, key="btn_home_analytics"):
            st.session_state.app_view = "analytics"
            st.query_params["view"] = "analytics"
            st.rerun()

    st.markdown("<p class='mobile-menu-hint'>Tap <strong>☰ Menu</strong> above for Topics Checklist & Grammar Chart.</p>", unsafe_allow_html=True)

    # Desktop-only full dashboard sections
    with st.container(key="home_desktop_only"):
        st.markdown("### 🏆 Active Quizzes")
        with st.container(key="home_arenas_grid"):
            col1, col2 = st.columns(2, gap="medium")

            # 1. Pronoun Quiz (Possessivartikel)
            with col1:
                st.markdown("""<div class="module-card unlocked">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
<span style="font-size: 2.5rem;">🎯</span>
<span style="background: #dcfce7; color: #15803d; font-weight: 700; font-size: 0.82rem; padding: 4px 10px; border-radius: 999px;">
● ACTIVE / OPEN
</span>
</div>
<h3 style="margin: 0; color: #1e3a8a;">Pronoun Quiz</h3>
<p style="font-size: 0.9rem; color: #475569; margin: 8px 0 16px 0;">
162 Goethe B1 Questions covering <strong>Possessivartikel</strong> (mein/dein/sein/ihr/unser). 50s timer per question & dedicated pronoun scoreboard.
</p>
</div>
</div>""", unsafe_allow_html=True)
                if st.button("🚀 Start Pronoun Quiz ➔", type="primary", use_container_width=True, key="btn_home_duel"):
                    st.session_state.app_view = "quiz"
                    st.rerun()

            # 2. Gender Quiz (Der / Die / Das)
            with col2:
                st.markdown("""<div class="module-card unlocked" style="border-top: 4px solid #059669;">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
<span style="font-size: 2.5rem;">🏷️</span>
<span style="background: #ecfdf5; color: #047857; font-weight: 700; font-size: 0.82rem; padding: 4px 10px; border-radius: 999px;">
● NEW / ACTIVE
</span>
</div>
<h3 style="margin: 0; color: #065f46;">Gender Quiz (Artikel)</h3>
<p style="font-size: 0.9rem; color: #475569; margin: 8px 0 16px 0;">
522 Nouns from official Goethe B1 Wortliste! Plural forms & English meanings included. Type <strong>der/die/das</strong> with 50s timer & dedicated gender scoreboard.
</p>
</div>
</div>""", unsafe_allow_html=True)
                if st.button("🏷️ Start Gender Quiz ➔", type="primary", use_container_width=True, key="btn_home_gender"):
                    st.session_state.app_view = "gender"
                    st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("### 📚 Reference & Exam Preparation Modules")
        with st.container(key="home_ref_grid"):
            col_ref1, col_ref2, col_ref3, col_ref4 = st.columns(4, gap="medium")

            # Grammar Reference Chart
            with col_ref1:
                st.markdown("""<div class="module-card unlocked">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 4px;">
<span style="font-size: 2.2rem;">📖</span>
<span style="background: #e0f2fe; color: #0284c7; font-weight: 700; font-size: 0.72rem; padding: 3px 8px; border-radius: 999px;">
REF
</span>
</div>
<h4 style="margin: 0; color: #1e3a8a;">Grammar Chart</h4>
<p style="font-size: 0.85rem; color: #475569; margin: 6px 0 12px 0;">
Complete color-coded Possessivartikel table covering Nom, Akk, Dat & Gen.
</p>
</div>
</div>""", unsafe_allow_html=True)
                if st.button("📖 Chart ➔", use_container_width=True, key="btn_home_chart"):
                    st.session_state.app_view = "chart"
                    st.rerun()

            # Reading (Lesen)
            with col_ref2:
                st.markdown("""<div class="module-card unlocked">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 4px;">
<span style="font-size: 2.2rem;">📑</span>
<span style="background: #dbeafe; color: #1d4ed8; font-weight: 700; font-size: 0.72rem; padding: 3px 8px; border-radius: 999px;">
LSRW
</span>
</div>
<h4 style="margin: 0; color: #1e40af;">Reading (Lesen)</h4>
<p style="font-size: 0.85rem; color: #475569; margin: 6px 0 12px 0;">
Goethe B1 Reading parts 1 to 5: Blog posts and news articles with questions.
</p>
</div>
</div>""", unsafe_allow_html=True)
                if st.button("📑 Lesen ➔", use_container_width=True, key="btn_home_lesen"):
                    st.session_state.app_view = "lsrw"
                    st.session_state.lsrw_module = "reading"
                    st.query_params["view"] = "lsrw"
                    st.query_params["mod"] = "reading"
                    st.rerun()

            # Writing (Schreiben)
            with col_ref3:
                st.markdown("""<div class="module-card unlocked">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 4px;">
<span style="font-size: 2.2rem;">✍️</span>
<span style="background: #dbeafe; color: #1d4ed8; font-weight: 700; font-size: 0.72rem; padding: 3px 8px; border-radius: 999px;">
LSRW
</span>
</div>
<h4 style="margin: 0; color: #1e40af;">Writing (Schreiben)</h4>
<p style="font-size: 0.85rem; color: #475569; margin: 6px 0 12px 0;">
Formal letters, opinion essays, and apologies evaluated with AI grammar feedback.
</p>
</div>
</div>""", unsafe_allow_html=True)
                if st.button("✍️ Schreiben ➔", use_container_width=True, key="btn_home_schreiben"):
                    st.session_state.app_view = "lsrw"
                    st.session_state.lsrw_module = "writing"
                    st.query_params["view"] = "lsrw"
                    st.query_params["mod"] = "writing"
                    st.rerun()

            # Listening (Hören)
            with col_ref4:
                st.markdown("""<div class="module-card unlocked">
<div>
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 4px;">
<span style="font-size: 2.2rem;">🎧</span>
<span style="background: #dbeafe; color: #1d4ed8; font-weight: 700; font-size: 0.72rem; padding: 3px 8px; border-radius: 999px;">
LSRW
</span>
</div>
<h4 style="margin: 0; color: #1e40af;">Listening (Hören)</h4>
<p style="font-size: 0.85rem; color: #475569; margin: 6px 0 12px 0;">
Public announcements, radio discussions, and audio comprehension tests.
</p>
</div>
</div>""", unsafe_allow_html=True)
                if st.button("🎧 Hören ➔", use_container_width=True, key="btn_home_hoeren"):
                    st.session_state.app_view = "lsrw"
                    st.session_state.lsrw_module = "listening"
                    st.query_params["view"] = "lsrw"
                    st.query_params["mod"] = "listening"
                    st.rerun()
