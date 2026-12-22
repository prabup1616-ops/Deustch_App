"""
Login & Create Account View.
Provides secure Sign In and Account Creation (stored with salted password hashes in SQL)
and displays the global public scoreboard so all learners can view standings.
"""

from datetime import date
import streamlit as st

import storage
from src.config import AVATAR_CHOICES
from src.services.auth_service import authenticate_user, register_user


def _apply_authenticated_session(user: dict) -> None:
    """Initializes session state cleanly after sign-in or sign-up."""
    st.session_state["authenticated_user"] = user
    st.session_state["player_name"] = user.get("name", user.get("username", "Learner"))
    st.session_state["player_avatar"] = user.get("avatar", "🦁")
    st.session_state["player_email"] = user.get("email", "")
    # Default quiz & app language to English on login
    st.session_state["lang_choice"] = "en"
    if str(user.get("role", "user")).lower() == "master" or user.get("is_master"):
        st.session_state["use_shared_creator_key"] = True
        st.session_state["creator_ip_limit_exceeded"] = False
        st.session_state["creator_ip_remaining"] = 999999
    storage.set_last_active_player(user["player_id"], st.session_state["player_name"])


def _render_public_scoreboard() -> None:
    """Renders global leaderboard visible to all visitors and learners."""
    st.markdown("### 🏆 Global Learner Scoreboard")
    st.caption("Visible to all learners — sign in to climb the rankings!")

    tab_p, tab_g = st.tabs(["🎯 Pronoun Duel", "🏷️ Gender Duel"])

    with tab_p:
        today_p = storage.get_daily_leaderboard(date.today().isoformat(), category="pronoun")
        if today_p:
            st.markdown("**Today's Standings:**")
            rows = []
            for rank, p in enumerate(today_p[:10], start=1):
                medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"#{rank}"
                rows.append({
                    "Rank": medal,
                    "Learner": f"{p['avatar']} {p['name']}",
                    "Avg": f"{p['average_score']:.2f} / 5.0",
                    "Best": f"{p['best_score']} / 5",
                    "Tries": p["attempts_count"],
                })
            st.table(rows)
        else:
            st.info("No Pronoun Duel scores yet today — sign in and set the first record!")

        all_p = storage.get_all_time_stats(category="pronoun", include_all_players=False)[:5]
        if all_p:
            st.markdown("**All-Time High Scores:**")
            rows_all = []
            for rank, p in enumerate(all_p, start=1):
                medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"#{rank}"
                rows_all.append({
                    "Rank": medal,
                    "Learner": f"{p.get('avatar', '🦁')} {p.get('name', '')}",
                    "Best": f"{p.get('best_score', 0)} / 5",
                    "Avg": f"{p.get('overall_average', 0.0):.2f} / 5.0",
                    "Tries": p.get("total_attempts", 0),
                })
            st.table(rows_all)

    with tab_g:
        today_g = storage.get_daily_leaderboard(f"gender-{date.today().isoformat()}", category="gender")
        if today_g:
            st.markdown("**Today's Standings:**")
            rows = []
            for rank, p in enumerate(today_g[:10], start=1):
                medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"#{rank}"
                rows.append({
                    "Rank": medal,
                    "Learner": f"{p['avatar']} {p['name']}",
                    "Avg": f"{p['average_score']:.2f} / 5.0",
                    "Best": f"{p['best_score']} / 5",
                    "Tries": p["attempts_count"],
                })
            st.table(rows)
        else:
            st.info("No Gender Duel scores yet today — sign in and take the lead!")

        all_g = storage.get_all_time_stats(category="gender", include_all_players=False)[:5]
        if all_g:
            st.markdown("**All-Time High Scores:**")
            rows_all_g = []
            for rank, p in enumerate(all_g, start=1):
                medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"#{rank}"
                rows_all_g.append({
                    "Rank": medal,
                    "Learner": f"{p.get('avatar', '🦁')} {p.get('name', '')}",
                    "Best": f"{p.get('best_score', 0)} / 5",
                    "Avg": f"{p.get('overall_average', 0.0):.2f} / 5.0",
                    "Tries": p.get("total_attempts", 0),
                })
            st.table(rows_all_g)


def render_login_view() -> None:
    """Renders the Login / Create Account gate alongside the public scoreboard."""
    st.markdown("""
    <div class="home-hero">
        <h1>🇩🇪 German B1 Master Hub</h1>
        <p>Sign in or create your free account to track progress, practice LSRW, and talk with your Live German Friend</p>
    </div>
    """, unsafe_allow_html=True)

    col_auth, col_board = st.columns([1.15, 1], gap="large")

    with col_auth:
        with st.container(border=True):
            tab_login, tab_signup = st.tabs(["🔐 Sign In", "✨ Create Account"])

            with tab_login:
                st.subheader("Welcome Back")
                st.caption("Sign in with your username or email and password.")
                with st.form("form_login_main"):
                    login_id = st.text_input(
                        "Username or Email",
                        placeholder="e.g. prabu or you@example.com",
                        key="login_identifier_input",
                    )
                    login_pw = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password",
                        key="login_password_input",
                    )
                    submitted = st.form_submit_button("🔐 Sign In", type="primary", use_container_width=True)
                    if submitted:
                        ok, msg, user = authenticate_user(login_id, login_pw)
                        if ok and user:
                            _apply_authenticated_session(user)
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

            with tab_signup:
                st.subheader("Create Your Free Account")
                st.caption("Your password is stored securely encrypted in our database.")
                with st.form("form_signup_main"):
                    new_username = st.text_input(
                        "Username (display name)",
                        placeholder="e.g. Anna_B1",
                        key="signup_username_input",
                    )
                    new_email = st.text_input(
                        "Email (optional)",
                        placeholder="you@example.com",
                        key="signup_email_input",
                    )
                    new_avatar = st.selectbox(
                        "Choose Your Avatar",
                        options=AVATAR_CHOICES,
                        index=0,
                        key="signup_avatar_select",
                    )
                    new_pw = st.text_input(
                        "Password (min. 6 characters)",
                        type="password",
                        placeholder="Create a strong password",
                        key="signup_password_input",
                    )
                    new_pw2 = st.text_input(
                        "Confirm Password",
                        type="password",
                        placeholder="Repeat your password",
                        key="signup_password_confirm",
                    )
                    created = st.form_submit_button("✨ Create Account & Start", type="primary", use_container_width=True)
                    if created:
                        ok, msg, user = register_user(
                            username=new_username,
                            password=new_pw,
                            confirm_password=new_pw2,
                            email=new_email,
                            avatar=new_avatar,
                        )
                        if ok and user:
                            _apply_authenticated_session(user)
                            st.success("🎉 Account created! Welcome aboard.")
                            st.rerun()
                        else:
                            st.error(msg)

        st.caption(
            "⏱️ Visitors using the shared **Creator Key** receive **15 minutes per day per IP**. "
            "Add your own free personal key anytime inside the app for unlimited practice."
        )

    with col_board:
        with st.container(border=True):
            _render_public_scoreboard()
