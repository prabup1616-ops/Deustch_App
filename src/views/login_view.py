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
    elif str(user.get("role", "user")).lower() == "tutor" or user.get("batch_codes"):
        # Zero API-key setup friction for tutors & batch students (30 min/day demo cap applies)
        st.session_state["use_shared_creator_key"] = True
        st.session_state["creator_ip_limit_exceeded"] = False
    storage.set_last_active_player(user["player_id"], st.session_state["player_name"])


def render_login_view() -> None:
    """Renders a clean, mobile-friendly Sign In / Create Account gate."""
    if "auth_mode" not in st.session_state:
        st.session_state["auth_mode"] = "signin"

    st.markdown("""
    <div class="home-hero login-hero">
        <h1>🇩🇪 German B1 Master Hub</h1>
        <p>Sign in or create your free account to track progress, practice LSRW, and talk with your Live German Friend</p>
    </div>
    """, unsafe_allow_html=True)

    with st.container(key="login_page_shell"):
        _, col_auth, _ = st.columns([1, 2.2, 1])

        with col_auth:
            with st.container(border=True):
                auth_mode = st.session_state["auth_mode"]

                # High-visibility side-by-side mode switcher (stays 2-column on mobile!)
                with st.container(key="auth_mode_switcher"):
                    c_tab_in, c_tab_up = st.columns(2)
                    with c_tab_in:
                        if st.button(
                            "🔐 Sign In",
                            type="primary" if auth_mode == "signin" else "secondary",
                            use_container_width=True,
                            key="btn_mode_signin",
                        ):
                            st.session_state["auth_mode"] = "signin"
                            st.rerun()
                    with c_tab_up:
                        if st.button(
                            "✨ Create Account",
                            type="primary" if auth_mode == "signup" else "secondary",
                            use_container_width=True,
                            key="btn_mode_signup",
                        ):
                            st.session_state["auth_mode"] = "signup"
                            st.rerun()

                if auth_mode == "signin":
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

                    st.markdown("---")
                    st.caption("New to German B1 Master Hub?")
                    if st.button(
                        "✨ Create a Free Account",
                        use_container_width=True,
                        key="btn_goto_signup_below",
                    ):
                        st.session_state["auth_mode"] = "signup"
                        st.rerun()

                else:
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
                        new_batch_code = st.text_input(
                            "Class / Batch Code (optional — from your tutor)",
                            placeholder="e.g. B1-4F2K",
                            key="signup_batch_code",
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
                                b_code = new_batch_code.strip().upper()
                                if b_code:
                                    from src.db import db_get_batch, db_join_batch, is_db_connected
                                    if is_db_connected() and db_get_batch(b_code):
                                        db_join_batch(b_code, user["player_id"])
                                        user["batch_codes"] = [b_code]
                                _apply_authenticated_session(user)
                                st.success("🎉 Account created! Welcome aboard.")
                                st.rerun()
                            else:
                                st.error(msg)

                    st.markdown("---")
                    st.caption("Already have an account?")
                    if st.button(
                        "🔐 Back to Sign In",
                        use_container_width=True,
                        key="btn_goto_signin_below",
                    ):
                        st.session_state["auth_mode"] = "signin"
                        st.rerun()

            st.caption(
                "⏱️ Demo access includes **30 minutes per day per IP**. "
                "Add your own free personal key anytime inside the app for unlimited practice."
            )
