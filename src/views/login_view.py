"""
Login & Create Account View.
Provides secure Sign In and Account Creation (stored with salted password hashes in SQL).
Scoreboards are displayed exclusively inside their respective duel modules.
"""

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


def render_login_view() -> None:
    """Renders a clean centered Login / Create Account gate."""
    st.markdown("""
    <div class="home-hero">
        <h1>🇩🇪 German B1 Master Hub</h1>
        <p>Sign in or create your free account to track progress, practice LSRW, and talk with your Live German Friend</p>
    </div>
    """, unsafe_allow_html=True)

    _, col_auth, _ = st.columns([1, 2.2, 1])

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
