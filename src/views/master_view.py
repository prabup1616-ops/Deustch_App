"""
Master Control Panel View.
Accessible strictly to accounts with role='master' (e.g. master1).
Provides account management, password resets, IP daily quota controls,
score/data management, and unlimited Creator Key access.
"""

import streamlit as st

import storage
from src.components.api_key_manager import render_api_key_prompt
from src.services.auth_service import (
    DAILY_CREATOR_KEY_LIMIT_SECONDS,
    clear_cached_exercises,
    delete_user_account,
    format_seconds_mmss,
    is_master_user,
    list_all_accounts,
    list_today_ip_usage,
    reset_ip_quota,
    reset_player_scores,
    reset_user_password,
    set_user_role,
)


def render_master_view() -> None:
    """Renders the Master Control Panel strictly for master accounts."""
    if not is_master_user():
        st.error("🚫 Access denied. Master privileges are required to view this page.")
        return

    st.markdown("""
    <div class="home-hero">
        <h1>👑 Master Control Panel</h1>
        <p>Full administrative control — unlimited access, user management, IP usage limits & data controls</p>
    </div>
    """, unsafe_allow_html=True)

    tab_users, tab_ips, tab_data, tab_key = st.tabs([
        "👥 User Accounts",
        "⏱️ Daily IP Limits",
        "🏆 Scores & Cache",
        "🔑 AI Key Access",
    ])

    # ==========================================================================
    # TAB 1: USER ACCOUNTS
    # ==========================================================================
    with tab_users:
        st.subheader("Registered Accounts")
        accounts = list_all_accounts()
        if not accounts:
            st.info("No registered accounts found.")
        else:
            table_rows = []
            for acc in accounts:
                created = str(acc.get("created_at", ""))[:19]
                table_rows.append({
                    "Avatar": acc.get("avatar", "🦁"),
                    "Username": acc.get("username", acc.get("player_id", "")),
                    "Display Name": acc.get("display_name", ""),
                    "Email": acc.get("email", "") or "—",
                    "Role": (
                        "👑 master"
                        if str(acc.get("role", "user")).lower() == "master"
                        else ("🏫 tutor" if str(acc.get("role", "user")).lower() == "tutor" else "user")
                    ),
                    "Created": created or "—",
                })
            st.table(table_rows)

            st.markdown("---")
            st.markdown("#### Manage Account")
            pid_options = [acc["player_id"] for acc in accounts]
            target_pid = st.selectbox("Select account to manage:", options=pid_options, key="master_target_user")
            target_acc = next((a for a in accounts if a["player_id"] == target_pid), {})
            current_role = str(target_acc.get("role", "user")).lower()

            c_pw, c_role = st.columns([1.4, 1], gap="medium")
            with c_pw:
                with st.form("master_reset_pw_form"):
                    new_pw = st.text_input("New Password (min. 6 characters)", type="password", key="master_new_pw")
                    if st.form_submit_button("🔒 Reset Password", type="primary", use_container_width=True):
                        ok, msg = reset_user_password(target_pid, new_pw)
                        if ok:
                            st.success(f"{msg} ({target_pid})")
                        else:
                            st.error(msg)

            with c_role:
                st.write("**Role & Removal**")
                _role_opts = ["user", "tutor", "master"]
                _role_idx = _role_opts.index(current_role) if current_role in _role_opts else 0
                new_role_pick = st.selectbox("Account Role:", options=_role_opts, index=_role_idx, key=f"master_role_sel_{target_pid}")
                if st.button("🛡️ Save Role", key="master_toggle_role", use_container_width=True):
                    if target_pid == st.session_state.get("authenticated_user", {}).get("player_id") and new_role_pick != "master":
                        st.warning("You cannot demote your own currently active master session.")
                    else:
                        ok, msg = set_user_role(target_pid, new_role_pick)
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

                if st.button(
                    "🗑️ Delete Account",
                    key="master_delete_user",
                    use_container_width=True,
                    disabled=(current_role == "master"),
                ):
                    ok, msg = delete_user_account(target_pid)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    # ==========================================================================
    # TAB 2: DAILY IP LIMITS
    # ==========================================================================
    with tab_ips:
        st.subheader("Today's Shared Creator Key Usage by IP")
        st.caption(
            f"Standard visitors are capped at {DAILY_CREATOR_KEY_LIMIT_SECONDS // 60} minutes per day per IP. "
            "Master accounts always bypass this limit."
        )

        rows = list_today_ip_usage()
        if not rows:
            st.info("No IP usage recorded yet today.")
        else:
            display_rows = []
            for r in rows:
                used = int(r.get("seconds_used", 0))
                rem = max(0, DAILY_CREATOR_KEY_LIMIT_SECONDS - used)
                display_rows.append({
                    "IP Address": r["ip_address"],
                    "Used Today": format_seconds_mmss(used),
                    "Remaining": format_seconds_mmss(rem),
                    "Status": "⛔ Limit Reached" if rem <= 0 else "✅ Active",
                })
            st.table(display_rows)

            c_ip_sel, c_ip_btn = st.columns([2, 1])
            with c_ip_sel:
                ip_pick = st.selectbox("Select IP to reset:", options=[r["ip_address"] for r in rows], key="master_ip_pick")
            with c_ip_btn:
                st.write("")
                if st.button("🔄 Reset Selected IP", key="master_reset_one_ip", use_container_width=True):
                    ok, msg = reset_ip_quota(ip_pick)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        if st.button("♻️ Reset ALL IP Limits for Today", key="master_reset_all_ips", use_container_width=True):
            ok, msg = reset_ip_quota(None)
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    # ==========================================================================
    # TAB 3: SCORES & CACHE
    # ==========================================================================
    with tab_data:
        st.subheader("Scoreboard & Content Maintenance")
        players = storage.get_all_saved_players()
        if players:
            p_names = [f"{p['name']} ({p['id']})" for p in players]
            pick_idx = st.selectbox(
                "Select player for cleanup:",
                options=list(range(len(players))),
                format_func=lambda i: p_names[i],
                key="master_player_pick",
            )
            chosen_pid = players[pick_idx]["id"]

            c_d1, c_d2 = st.columns(2)
            with c_d1:
                if st.button("🧹 Clear Player Duel Scores", key="master_clear_scores", use_container_width=True):
                    ok, msg = reset_player_scores(chosen_pid)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
            with c_d2:
                if st.button("🗑️ Clear Player LSRW History", key="master_clear_lsrw", use_container_width=True):
                    storage.clear_lsrw_submissions(chosen_pid)
                    st.success(f"Cleared LSRW submissions for '{chosen_pid}'.")
        else:
            st.info("No player profiles found yet.")

        st.markdown("---")
        st.markdown("#### Cached Exercise Bank")
        if st.button("♻️ Clear Cached LSRW Exercise Bank", key="master_clear_cache", use_container_width=True):
            ok, msg = clear_cached_exercises()
            if ok:
                st.success(msg)
            else:
                st.error(msg)

    # ==========================================================================
    # TAB 4: AI KEY ACCESS
    # ==========================================================================
    with tab_key:
        st.success("👑 **Unlimited Master Access Active** — your Creator Key usage has no daily cap.")
        render_api_key_prompt(context_title="All Modules (Master Access)", is_dialog=True)
