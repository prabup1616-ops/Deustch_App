import time
from datetime import date
import streamlit as st
import storage
from src.services import email_service
from src.questions import get_daily_questions, get_day_pack_questions, QUESTIONS_DATA
from src.config import AVATAR_CHOICES
from src.components import render_50sec_timer, trigger_confetti_and_sound, tts_button
from src.components.duel_engine import (
    get_day_curriculum_questions,
    get_topic_curriculum_questions,
    build_retake_question_set,
    render_player_progress_dashboard,
    render_10day_topic_unlock_card,
    render_topic_selector,
    render_dynamic_player_selector,
    render_all_time_highs_sidebar
)


_LANG_OPTIONS = ["English", "Telugu (తెలుగు)", "Kannada (ಕನ್ನಡ)"]
_LANG_CODE_TO_IDX = {"en": 0, "te": 1, "kn": 2}
_LANG_CODE_TO_LABEL = {"en": "English", "te": "Telugu (తెలుగు)", "kn": "Kannada (ಕನ್ನಡ)"}


def _build_english_prompt(q: dict) -> tuple[str, str]:
    """Builds a clean English quiz prompt & grammar hint without leaking the answer."""
    if q.get("prompt_en"):
        hint_parts = []
        if q.get("topic"):
            hint_parts.append(f"Topic: {q['topic']}")
        if q.get("case"):
            hint_parts.append(f"Case: {q['case']}")
        return q["prompt_en"], " • ".join(hint_parts)

    opts = q.get("options") or []
    if len(opts) >= 2:
        tokenized = [str(o).split() for o in opts]
        min_len = min(len(t) for t in tokenized)
        if min_len >= 2:
            left = 0
            while left < min_len and len({t[left] for t in tokenized}) == 1:
                left += 1
            right = 0
            while right < (min_len - left) and len({t[-1 - right] for t in tokenized}) == 1:
                right += 1
            if left > 0 or right > 0:
                ref = tokenized[0]
                prefix = " ".join(ref[:left])
                suffix = " ".join(ref[len(ref) - right:]) if right > 0 else ""
                blanked = " ".join(p for p in [prefix, "_____", suffix] if p)
                hint_parts = []
                if q.get("topic"):
                    hint_parts.append(f"Topic: {q['topic']}")
                if q.get("b1_verb"):
                    hint_parts.append(f"Key word: {q['b1_verb']}")
                if q.get("case"):
                    hint_parts.append(f"Case: {q['case']}")
                return blanked, " • ".join(hint_parts)

    fallback_hint = f"Case: {q.get('case', 'B1')} • Key word: {q.get('b1_verb', '-')}"
    return f"Select the correct German sentence ({q.get('topic', 'B1 Grammar')})", fallback_hint


def get_app_saved_players():
    """Safely retrieves all saved players even if module cache is stale."""
    if hasattr(storage, "get_all_saved_players"):
        return storage.get_all_saved_players()
    data = storage.load_data()
    players = list(data.get("players", {}).values())
    players.sort(key=lambda p: p.get("name", "").lower())
    return players


def render_quiz_view():
    """Renders the 3 stages of the Pronoun Quiz: Lobby, Arena, and Results."""
    with st.container(key="pronoun_quiz_shell"):
        _render_quiz_view_inner()


def _render_quiz_view_inner():
    
    # ==========================================================================
    # SUB-STAGE 1: LOBBY (Player Selection & Quiz Setup)
    # ==========================================================================
    if st.session_state.quiz_stage == "lobby":
        st.title("🎯 Pronoun Quiz")
        st.caption("162 Goethe B1 Questions • 50s Timer Per Question • Multi-Attempt Normalization")

        col_setup, col_preview = st.columns([3, 2], gap="large")

        with col_setup:
            player_info = render_dynamic_player_selector(category="pronoun", key_prefix="quiz")
            active_player_name = player_info["player_name"]
            is_player_ready = player_info["is_ready"]
            is_new_player = player_info.get("is_new", False)
            force_unique = player_info.get("force_unique", False)
            avatar_input = player_info["avatar"]
            email_input = player_info["email"]
            player_id_input = player_info.get("selected_player_id")

            if is_player_ready and active_player_name:
                clean_pid = player_id_input or active_player_name.strip().lower().replace(" ", "_")
                player_hist = storage.get_player_continuous_history(clean_pid, category="pronoun")
                cur_day = player_hist["current_day_number"]
                is_today_done = player_hist["is_played_today"]

                # Continuous Journey Progress Tracker for Selected Player
                render_player_progress_dashboard(clean_pid, active_player_name, category="pronoun", title_prefix="🎯 Translation Duel")

                # 10-Day Milestone Topic Unlock & Community Suggestions
                render_10day_topic_unlock_card(clean_pid, active_player_name, category="pronoun", key_prefix="quiz")
            else:
                cur_day = 1
                is_today_done = False

            from src.services.auth_service import is_master_user
            _can_regional = is_master_user()
            st.markdown("---")
            if _can_regional:
                with st.container(key="quiz_lang_highlight"):
                    st.markdown("### 2. 🌐 Choose Quiz Language")
                    st.caption("Master access — choose English, Telugu, or Kannada:")
                    curr_lang_code = st.session_state.get("lang_choice", "en")
                    lang_input = st.selectbox(
                        "Quiz Language",
                        options=_LANG_OPTIONS,
                        index=_LANG_CODE_TO_IDX.get(curr_lang_code, 0),
                        key="quiz_lang_selectbox",
                    )
                    if "Telugu" in lang_input:
                        st.session_state.lang_choice = "te"
                    elif "Kannada" in lang_input:
                        st.session_state.lang_choice = "kn"
                    else:
                        st.session_state.lang_choice = "en"
            else:
                st.session_state.lang_choice = "en"
                lang_input = "English"
                st.info("🌐 **Quiz Language:** English & German")

            st.markdown("---")
            st.markdown("### 3. 🎯 Choose Quiz Set")
            
            if is_today_done:
                cont_opt_label = f"🗓️ Continuous Journey: Day - {cur_day} (Played Today — Retake to improve score average)"
            else:
                cont_opt_label = f"🗓️ Continuous Journey: Day - {cur_day} Challenge (Next in Sequence)"

            mode_input = st.radio(
                "Which set do you want to play?",
                options=[cont_opt_label, "📦 Practice Packs (Day 1 - 33 from 162 Bank)"],
                index=0
            )

            if "Continuous Journey" in mode_input:
                pack_tag = date.today().isoformat()
                pack_title = f"Day - {cur_day} Challenge ({date.today().strftime('%B %d, %Y')})"
                chosen_is_continuous = True
            else:
                pack_num = st.slider("Select Pack Number (1 to 33):", min_value=1, max_value=33, value=1)
                pack_tag = f"pack-{pack_num}"
                pack_title = f"Pack #{pack_num} (Questions {(pack_num-1)*5 + 1} to {min(pack_num*5, len(QUESTIONS_DATA))})"
                chosen_is_continuous = False

            # Choose Active Topic (Pre-selected with player's current topic)
            if is_player_ready and active_player_name:
                active_topic = render_topic_selector(clean_pid, category="pronoun", key_prefix="quiz")
            else:
                active_topic = "Possessivartikel (Baseline)"

            st.write("")

            start_btn = st.button("🚀 START PRONOUN QUIZ ➔", type="primary", use_container_width=True)
            if start_btn:
                clean_name = active_player_name.strip()
                if not is_player_ready or not clean_name:
                    st.error("⚠️ Please type or select your name above to start the quiz!")
                else:
                    if is_new_player:
                        saved_prof = storage.create_unique_player(clean_name, avatar_input, email_input.strip())
                    else:
                        saved_prof = storage.get_or_create_player(clean_name, avatar_input, email_input.strip())
                    canonical_name = saved_prof.get("name", clean_name)

                    st.session_state.player_name = canonical_name
                    st.session_state.player_avatar = saved_prof.get("avatar", avatar_input)
                    st.session_state.player_email = saved_prof.get("email", email_input.strip())
                    if "Telugu" in lang_input:
                        st.session_state.lang_choice = "te"
                    elif "Kannada" in lang_input:
                        st.session_state.lang_choice = "kn"
                    else:
                        st.session_state.lang_choice = "en"
                    st.session_state.pack_choice = pack_tag
                    st.session_state.pack_title = pack_title
                    st.session_state.active_topic = active_topic
                    st.session_state.retake_notice = None

                    if chosen_is_continuous:
                        initial_questions = get_topic_curriculum_questions(active_topic, category="pronoun", count=5, day_number=cur_day)
                    else:
                        initial_questions = get_day_pack_questions(pack_num, count=5)

                    st.session_state.active_questions = initial_questions
                    st.session_state.quiz_seen_q_ids = [q["id"] for q in initial_questions]

                    st.session_state.current_q_idx = 0
                    st.session_state.per_q_results = []
                    st.session_state.q_start_time = time.time()
                    st.session_state.quiz_result = None

                    st.session_state.quiz_stage = "arena"
                    st.rerun()

        with col_preview:
            st.markdown("### 🏆 Real-Time Duel Standings")
            today_board = storage.get_daily_leaderboard(date.today().isoformat())
            if today_board:
                st.write(f"**Today's Leaderboard ({len(today_board)} player(s) played):**")
                for rank, p in enumerate(today_board[:5], start=1):
                    medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"#{rank}"
                    with st.container(border=True):
                        c_lb1, c_lb2 = st.columns([3, 1])
                        with c_lb1:
                            st.markdown(f"**{medal} {p['avatar']} {p['name']}** ({p['attempts_count']} attempts)")
                        with c_lb2:
                            st.markdown(f"**{p['average_score']:.2f} / 5.0**")
            else:
                st.info("No one has taken today's challenge yet. Be the first to set the high score!")

            # 🌟 All-Time High Scores Leaderboard on the right hand side
            render_all_time_highs_sidebar(category="pronoun")

    # ==========================================================================
    # SUB-STAGE 2: QUIZ ARENA (Pure Focus - 50s Timer Reset Per Question)
    # ==========================================================================
    elif st.session_state.quiz_stage == "arena":
        p_name = st.session_state.player_name
        p_avatar = st.session_state.player_avatar
        lang = st.session_state.lang_choice
        pack_tag = st.session_state.pack_choice
        pack_title = st.session_state.pack_title
        curr_idx = st.session_state.current_q_idx

        if "active_questions" not in st.session_state or not st.session_state.active_questions:
            if pack_tag.startswith("pack-"):
                pack_idx = int(pack_tag.split("-")[1])
                st.session_state.active_questions = get_day_pack_questions(pack_idx, count=5)
            else:
                st.session_state.active_questions = get_daily_questions(pack_tag, count=5)
            st.session_state.quiz_seen_q_ids = [q["id"] for q in st.session_state.active_questions]

        current_q = st.session_state.active_questions[curr_idx]

        with st.container(border=True):
            c_h1, c_h2 = st.columns([3, 1])
            with c_h1:
                st.markdown(f"**{p_avatar} Player:** {p_name} | 🎯 {pack_title} • 📚 {st.session_state.get('active_topic', 'Possessivartikel')}")
            with c_h2:
                lang_label = _LANG_CODE_TO_LABEL.get(lang, "English")
                st.markdown(f"**Language:** {lang_label}")

        if st.session_state.get("retake_notice"):
            st.info(st.session_state.retake_notice)

        st.progress((curr_idx + 1) / 5.0, text=f"Question {curr_idx + 1} of 5")

        # 50s Countdown Timer strictly per question
        render_50sec_timer(curr_idx, st.session_state.q_start_time)

        # Question Card with Language Selection (native Streamlit components)
        with st.container(border=True):
            c_q1, c_q2 = st.columns([3, 1])
            with c_q1:
                st.markdown(f"**QUESTION {curr_idx + 1} OF 5**")
            with c_q2:
                st.caption("50 Seconds Limit")
            if lang == "te":
                st.subheader(f"నెం. {curr_idx + 1}: {current_q['prompt_te']}")
            elif lang == "kn":
                st.subheader(f"ಸಂ. {curr_idx + 1}: {current_q['prompt_kn']}")
            else:
                en_prompt, en_hint = _build_english_prompt(current_q)
                st.subheader(f"Q{curr_idx + 1}: {en_prompt}")
                if en_hint:
                    st.caption(en_hint)

        choice_key = f"q_step_{curr_idx}_{current_q['id']}"
        with st.container(key="quiz_arena_options"):
            selected_option = st.radio(
                f"Select translation for Question {curr_idx + 1}:",
                options=current_q["options"],
                index=None,
                key=choice_key,
                label_visibility="collapsed"
            )

        with st.container(key="quiz_arena_actions"):
            col_submit, col_exit = st.columns([3, 1])
        with col_submit:
            btn_label = "✅ Lock In Answer & Next Question ➔" if curr_idx < 4 else "🚀 Submit Final Quiz & See Score 🏆"
            lock_clicked = st.button(btn_label, type="primary", use_container_width=True, key=f"btn_lock_{curr_idx}")
        with col_exit:
            exit_clicked = st.button("❌ Quit to Lobby", use_container_width=True)

        if exit_clicked:
            st.session_state.quiz_stage = "lobby"
            st.rerun()

        from src.components.flag_button import render_flag_question_button
        render_flag_question_button(
            module="pronoun_quiz",
            topic=str(current_q.get("topic", "")),
            question_preview=str(current_q.get("target_de", "")),
            key_suffix=f"pq_{curr_idx}_{current_q.get('id', curr_idx)}",
        )

        now = time.time()
        elapsed = now - st.session_state.q_start_time

        # Auto-advance if 50s expired OR if lock button was clicked
        if lock_clicked or elapsed >= 50.0:
            is_timeout = (elapsed >= 50.0)

            if is_timeout:
                is_correct = False
                choice_saved = "⏰ Timed Out (>50s) - 0 Marks (Skipped)"
            else:
                if selected_option is None:
                    is_correct = False
                    choice_saved = "No Option Selected (0 Marks)"
                else:
                    is_correct = (selected_option == current_q["target_de"])
                    choice_saved = selected_option

            st.session_state.per_q_results.append({
                "question": current_q,
                "user_choice": choice_saved,
                "target_de": current_q["target_de"],
                "is_correct": is_correct,
                "is_timeout": is_timeout,
                "elapsed": min(50.0, round(elapsed, 1))
            })

            if curr_idx < 4:
                st.session_state.current_q_idx += 1
                st.session_state.q_start_time = time.time()  # STRICT 50s RESET FOR NEXT QUESTION
                st.rerun()
            else:
                score = sum(1 for r in st.session_state.per_q_results if r["is_correct"])
                player_id = p_name.lower().replace(" ", "_")

                stats = storage.record_attempt(
                    player_id=player_id,
                    date_str=pack_tag,
                    score=score,
                    total=5,
                    details=st.session_state.per_q_results
                )

                data_all = storage.load_data()
                email_service.notify_other_players(
                    active_player_id=player_id,
                    active_player_name=p_name,
                    score=score,
                    total=5,
                    daily_stats=stats,
                    all_players=data_all.get("players", {}),
                    settings=data_all.get("settings", {})
                )

                st.session_state.quiz_result = {
                    "score": score,
                    "stats": stats,
                    "details": st.session_state.per_q_results
                }
                st.session_state.quiz_stage = "results"
                st.rerun()

    # ==========================================================================
    # SUB-STAGE 3: RESULTS & SCOREBOARD
    # ==========================================================================
    elif st.session_state.quiz_stage == "results":
        res = st.session_state.quiz_result
        p_name = st.session_state.player_name
        p_avatar = st.session_state.player_avatar
        lang = st.session_state.lang_choice
        pack_tag = st.session_state.pack_choice
        pack_title = st.session_state.pack_title

        score = res["score"]
        stats = res["stats"]

        trigger_confetti_and_sound(score, 5)

        badge_title = "🎉 AUSGEZEICHNET! (PERFECT SCORE)" if score == 5 else "👏 SEHR GUT! (GREAT JOB)" if score >= 3 else "💪 GUTER VERSUCH! (GOOD EFFORT)"

        with st.container(border=True):
            st.subheader(badge_title)
            st.markdown(f"## {score} / 5")
            st.markdown(f"**{p_avatar} {p_name}**")
            with st.container(key="quiz_results_metrics"):
                c_m1, c_m2, c_m3 = st.columns(3)
            with c_m1:
                st.metric("Normalized Daily Average", f"{stats['average_score']:.2f} / 5.0")
            with c_m2:
                st.metric("Attempts on this Set", f"{stats['attempts_count']}")
            with c_m3:
                st.metric("Best Score", f"{stats['best_score']} / 5")

        col_b1, col_b2, col_b3 = st.columns(3)
        with col_b1:
            if st.button("🔄 Retake Quiz (Improve Average)", type="primary", use_container_width=True):
                prev_results = res.get("details", [])
                seen_ids = set(st.session_state.get("quiz_seen_q_ids", []))
                retake_questions, updated_seen, wrong_cnt = build_retake_question_set(
                    prev_results,
                    QUESTIONS_DATA,
                    seen_ids,
                    target_count=5
                )
                st.session_state.active_questions = retake_questions
                st.session_state.quiz_seen_q_ids = updated_seen
                st.session_state.current_q_idx = 0
                st.session_state.per_q_results = []
                st.session_state.q_start_time = time.time()
                st.session_state.quiz_result = None
                st.session_state.quiz_stage = "arena"
                st.session_state.retake_notice = f"🔄 Smart Retake Active: {wrong_cnt} incorrect question(s) reappeared for a second chance + {5 - wrong_cnt} fresh new question(s) added!"
                st.rerun()
        with col_b2:
            if st.button("👤 Switch Player / New Game", use_container_width=True):
                st.session_state.quiz_stage = "lobby"
                st.rerun()
        with col_b3:
            if st.button("🏠 Back to Portal Home", use_container_width=True):
                st.session_state.app_view = "home"
                st.rerun()

        st.caption("💡 **Smart Retake Engine**: Questions answered correctly disappear; your incorrect questions reappear for a second chance, plus fresh new questions are added to make 5!")

        # Continuous Journey Progress Dashboard in Results
        player_id = p_name.lower().replace(" ", "_")
        render_player_progress_dashboard(player_id, p_name, category="pronoun", title_prefix="🎯 Translation Duel")

        # Scoreboard Reveal
        st.markdown("---")
        st.header(f"🏆 Scoreboard & Competitor Standings ({pack_title})")
        st.caption("Ranked by Normalized Daily Average Score (Total Marks / Total Attempts).")

        board = storage.get_daily_leaderboard(pack_tag)
        if board:
            cols = st.columns(min(len(board), 3))
            medals = ["🥇 1st Place", "🥈 2nd Place", "🥉 3rd Place"]

            for idx in range(min(len(board), 3)):
                entry = board[idx]
                is_active = (entry["name"].lower() == p_name.lower())
                with cols[idx]:
                    with st.container(border=True):
                        st.markdown(f"### {entry['avatar']} {entry['name']} {'(You)' if is_active else ''}")
                        st.caption(medals[idx])
                        st.metric("Normalized Average", f"{entry['average_score']:.2f} / 5.0")
                        st.markdown(
                            f"- 🎯 **Attempts:** {entry['attempts_count']}\n"
                            f"- ⭐ **Best:** {entry['best_score']} / 5\n"
                            f"- 📊 **Log:** {entry['scores']}"
                        )

            st.write("")
            table_rows = []
            for rank, b_entry in enumerate(board, start=1):
                table_rows.append({
                    "Rank": f"#{rank}",
                    "Player": f"{b_entry['avatar']} {b_entry['name']}",
                    "Daily Average (Normalized)": f"{b_entry['average_score']:.2f} / 5.0",
                    "Attempts": b_entry["attempts_count"],
                    "Best Score": f"{b_entry['best_score']} / 5",
                    "Scores Log": str(b_entry["scores"])
                })
            st.table(table_rows)

        # Question Breakdown
        st.markdown("---")
        st.header("🔍 Question-by-Question Review & Grammar Breakdown")

        for i, item in enumerate(res["details"], start=1):
            q = item["question"]
            is_right = item["is_correct"]
            u_ans = item["user_choice"]
            is_timeout = item.get("is_timeout", False)
            elapsed_t = item.get("elapsed", 50.0)

            status_badge = "⏰ TIMEOUT (0 Marks)" if is_timeout else "✅ CORRECT" if is_right else "❌ INCORRECT"

            with st.expander(f"{status_badge} - Question {i}: {q['topic']} (Time: {elapsed_t}s / 50s)", expanded=True):
                if lang == "te":
                    st.markdown(f"**తెలుగు వాక్యం:** *{q['prompt_te']}*")
                elif lang == "kn":
                    st.markdown(f"**ಕನ್ನಡ ವಾಕ್ಯ:** *{q['prompt_kn']}*")
                else:
                    en_p, en_h = _build_english_prompt(q)
                    st.markdown(f"**Prompt (English):** *{en_p}*")
                    if en_h:
                        st.caption(en_h)

                st.markdown(f"**Correct German:** `{q['target_de']}`")

                tts_button(q["target_de"], f"rev_btn_{q['id']}")

                if not is_right:
                    st.error(f"Your Answer: {u_ans}")

                st.markdown(f"""**Grammar Breakdown:**
{q['explanation']}
- **Case:** `{q['case']}`
- **Noun Gender:** `{q['gender']}`
- **Governing B1 Word:** `{q['b1_verb']}`""")
