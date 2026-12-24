import importlib
import os
import sys
import time
from datetime import date

# Ensure src/ is on sys.path for direct module imports (storage, questions, etc.)
SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import streamlit as st
import streamlit.components.v1 as components

import storage
from src.config import APP_ICON, APP_TITLE, load_css
import src.db as _mod_db
import src.components.api_key_manager as _mod_key_mgr
import src.components.duel_engine as _mod_duel_engine
import src.services.auth_service as _mod_auth
import src.views as _mod_views

# Guard against stale sys.modules cache during Streamlit Cloud hot-reloads
if (
    not hasattr(_mod_db, "db_get_topic_checklist")
    or not hasattr(_mod_auth, "is_master_user")
    or not hasattr(_mod_key_mgr, "_sync_shared_key_ip_quota")
    or not hasattr(_mod_views, "render_checklist_view")
):
    importlib.reload(_mod_db)
    importlib.reload(storage)
    importlib.reload(_mod_auth)
    importlib.reload(_mod_key_mgr)
    importlib.reload(_mod_duel_engine)
    import src.views.login_view as _mod_login_v
    import src.views.master_view as _mod_master_v
    import src.views.checklist_view as _mod_check_v
    import src.views.quiz_view as _mod_quiz_v
    import src.views.gender_view as _mod_gender_v
    importlib.reload(_mod_login_v)
    importlib.reload(_mod_master_v)
    importlib.reload(_mod_check_v)
    importlib.reload(_mod_quiz_v)
    importlib.reload(_mod_gender_v)
    importlib.reload(_mod_views)

_sync_shared_key_ip_quota = _mod_key_mgr._sync_shared_key_ip_quota
is_master_user = _mod_auth.is_master_user
render_chart_view = _mod_views.render_chart_view
render_home_view = _mod_views.render_home_view
render_quiz_view = _mod_views.render_quiz_view
render_gender_view = _mod_views.render_gender_view
render_lsrw_view = _mod_views.render_lsrw_view
render_analytics_view = _mod_views.render_analytics_view
render_live_friend_view = _mod_views.render_live_friend_view
render_login_view = _mod_views.render_login_view
render_master_view = _mod_views.render_master_view
render_checklist_view = _mod_views.render_checklist_view

# 1. Page Configuration
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="collapsed"
)

# 2. Inject External Modular CSS & Cloud Badge Suppressor
css_content = load_css()
if css_content:
    st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)

# Cloud Badge Suppressor (Streamlit native popstate handles browser Back/Forward smoothly)
components.html("""
<script>
(function() {
    try {
        const topWin = (window.parent && window.parent.location) ? window.parent : window;
        
        // Suppress Streamlit Cloud bottom-right viewer badge & fork widget across frames
        function purgeCloudBadge() {
            try {
                const docs = [document];
                if (topWin && topWin.document && topWin.document !== document) {
                    docs.push(topWin.document);
                }
                docs.forEach(function(d) {
                    if (!d) return;
                    // Inject hiding stylesheet to parent document if missing
                    if (!d.getElementById('agy-hide-cloud-badge')) {
                        const style = d.createElement('style');
                        style.id = 'agy-hide-cloud-badge';
                        style.innerHTML = `
                            [class*="viewerBadge"],
                            [class*="styles_viewerBadge"],
                            .viewerBadge_container__1QSob,
                            .styles_viewerBadge__1yB5_,
                            .viewerBadge_link__1S137,
                            .viewerBadge_text__1JaDK,
                            [data-testid="manage-app-button"],
                            [data-testid="stToolbarActions"],
                            div[data-testid="stDecoration"],
                            #MainMenu,
                            footer {
                                display: none !important;
                                visibility: hidden !important;
                                opacity: 0 !important;
                                pointer-events: none !important;
                                height: 0 !important;
                                width: 0 !important;
                            }
                        `;
                        d.head && d.head.appendChild(style);
                    }
                    const badges = d.querySelectorAll('[class*="viewerBadge"], [data-testid="manage-app-button"], [class*="styles_viewerBadge"]');
                    badges.forEach(function(el) {
                        el.style.setProperty('display', 'none', 'important');
                        el.style.setProperty('visibility', 'hidden', 'important');
                    });
                });
            } catch(e) {}
        }
        purgeCloudBadge();
        setInterval(purgeCloudBadge, 600);
    } catch(e) {}
})();
</script>
""", height=0)


# 3. Session State Initialization
def init_session_state():
    # Sync view and module from URL query params (supports Browser Back/Forward and Refresh!)
    qp_view = st.query_params.get("view", None) or "home"
    qp_mod = st.query_params.get("mod", None) or "hub"

    last_view = st.session_state.get("_last_synced_view", None)
    last_mod = st.session_state.get("_last_synced_mod", None)

    if qp_view == "learning":
        qp_view = "home"
        st.query_params["view"] = "home"

    if last_view is None:
        # First load from URL
        st.session_state.app_view = qp_view
        st.session_state.lsrw_module = qp_mod
        st.session_state._last_synced_view = qp_view
        st.session_state._last_synced_mod = qp_mod
    elif last_view != qp_view or last_mod != qp_mod:
        # Browser Back or Forward was clicked!
        st.session_state.app_view = qp_view
        st.session_state.lsrw_module = qp_mod
        st.session_state._last_synced_view = qp_view
        st.session_state._last_synced_mod = qp_mod
    else:
        # App-driven interaction: update tracking
        st.session_state._last_synced_view = st.session_state.get("app_view", "home")
        st.session_state._last_synced_mod = st.session_state.get("lsrw_module", "hub")

    # Pronoun Duel state
    if "quiz_stage" not in st.session_state:
        st.session_state.quiz_stage = "lobby"  # 'lobby', 'arena', 'results'

    if "player_name" not in st.session_state or not st.session_state.player_name:
        last_p = storage.get_last_active_player()
        st.session_state.player_name = last_p.get("name", "Prabu")
        st.session_state.player_avatar = last_p.get("avatar", "🦁") if isinstance(last_p, dict) and "avatar" in last_p else "🦁"

    if "player_avatar" not in st.session_state:
        st.session_state.player_avatar = "🦁"

    if "player_email" not in st.session_state:
        st.session_state.player_email = ""

    if "lang_choice" not in st.session_state:
        st.session_state.lang_choice = "en"

    if "pack_choice" not in st.session_state:
        st.session_state.pack_choice = date.today().isoformat()

    if "current_q_idx" not in st.session_state:
        st.session_state.current_q_idx = 0

    if "q_start_time" not in st.session_state:
        st.session_state.q_start_time = time.time()

    if "per_q_results" not in st.session_state:
        st.session_state.per_q_results = []

    # Gender Duel state
    if "gender_stage" not in st.session_state:
        st.session_state.gender_stage = "lobby"

    if "gender_q_idx" not in st.session_state:
        st.session_state.gender_q_idx = 0

    if "gender_per_q_results" not in st.session_state:
        st.session_state.gender_per_q_results = []

    if "gender_q_start_time" not in st.session_state:
        st.session_state.gender_q_start_time = time.time()

    if "gender_result" not in st.session_state:
        st.session_state.gender_result = None

    if "gender_pack_choice" not in st.session_state:
        st.session_state.gender_pack_choice = date.today().isoformat()

    if "gender_pack_title" not in st.session_state:
        st.session_state.gender_pack_title = "Today's Gender Challenge"

    if "gemini_api_key" not in st.session_state:
        st.session_state.gemini_api_key = storage.get_gemini_api_key()


init_session_state()

# 3b. Authentication Gate (Sign In / Create Account + Public Scoreboard)
if not st.session_state.get("authenticated_user"):
    render_login_view()
    st.stop()

_auth_user = st.session_state["authenticated_user"]
st.session_state.player_name = _auth_user.get("name", _auth_user.get("username", "Learner"))
st.session_state.player_avatar = _auth_user.get("avatar", "🦁")
st.session_state.player_email = _auth_user.get("email", "")

# Keep Shared Creator Key 15-min/day IP allowance ticking across all views (master bypasses)
_is_master = is_master_user()
if storage.is_using_shared_key() and not _is_master:
    _sync_shared_key_ip_quota()

def _go_to(view: str, mod: str = None):
    st.session_state.app_view = view
    st.query_params["view"] = view
    if mod:
        st.session_state.lsrw_module = mod
        st.query_params["mod"] = mod
    elif "mod" in st.query_params:
        del st.query_params["mod"]
    st.rerun()


# 4. Top Header Bar (Clean brand + user bar — zero cramming on ANY screen)
with st.container(key="top_header_row"):
    col_nav_title, col_nav_user = st.columns([1.4, 1.0])
    with col_nav_title:
        st.markdown("<div class='nav-brand-3d'>🇩🇪 German B1 Master Hub</div>", unsafe_allow_html=True)

    with col_nav_user:
        with st.container(key="auth_user_bar"):
            c_uinfo, c_ulogout = st.columns([1.25, 1])
            with c_uinfo:
                badge_cls = "nav-user-pill nav-user-master" if _is_master else "nav-user-pill"
                badge_prefix = "👑" if _is_master else st.session_state.player_avatar
                st.markdown(
                    f"<div class='{badge_cls}'>{badge_prefix} {st.session_state.player_name}</div>",
                    unsafe_allow_html=True,
                )
            with c_ulogout:
                if st.button("🚪 Logout", key="btn_header_logout", use_container_width=True):
                    for k in (
                        "authenticated_user",
                        "user_gemini_api_key",
                        "use_shared_creator_key",
                        "creator_ip_last_ts",
                        "creator_ip_limit_exceeded",
                        "creator_ip_remaining",
                        "live_friend_session",
                    ):
                        st.session_state.pop(k, None)
                    st.session_state.lang_choice = "en"
                    st.session_state.app_view = "home"
                    st.rerun()

# 4a. Desktop Navigation Bar (full readable row, hidden on <= 1024px)
with st.container(key="desktop_nav_bar"):
    with st.container(key="top_nav_links"):
        _d_cols = st.columns(6 if _is_master else 5)
        with _d_cols[0]:
            if st.button("🏠 Home", key="dnav_home", use_container_width=True, disabled=(st.session_state.app_view == "home")):
                _go_to("home")
        with _d_cols[1]:
            if st.button("📋 Topics", key="dnav_topics", use_container_width=True, disabled=(st.session_state.app_view == "topics")):
                _go_to("topics")
        with _d_cols[2]:
            if st.button("🎯 LSRW", key="dnav_lsrw", use_container_width=True, disabled=(st.session_state.app_view == "lsrw")):
                _go_to("lsrw", "hub")
        with _d_cols[3]:
            if st.button("🎙️ Friend", key="dnav_friend", use_container_width=True, disabled=(st.session_state.app_view == "live_friend")):
                _go_to("live_friend")
        with _d_cols[4]:
            if st.button("📊 Stats", key="dnav_stats", use_container_width=True, disabled=(st.session_state.app_view == "analytics")):
                _go_to("analytics")
        if _is_master:
            with _d_cols[5]:
                if st.button("⚙️ Admin", key="dnav_admin", use_container_width=True, disabled=(st.session_state.app_view == "master")):
                    _go_to("master")

# 4b. Non-Desktop Menu Panel (clean collapsible menu on <= 1024px, hidden on desktop)
with st.container(key="mobile_menu_panel"):
    with st.expander("☰ Menu — All Modules", expanded=False):
        with st.container(key="mobile_menu_grid"):
            mc1, mc2 = st.columns(2)
            with mc1:
                if st.button("🏠 Home", key="mnav_home", use_container_width=True, disabled=(st.session_state.app_view == "home")):
                    _go_to("home")
                if st.button("🎯 Practice (LSRW)", key="mnav_lsrw", use_container_width=True, disabled=(st.session_state.app_view == "lsrw")):
                    _go_to("lsrw", "hub")
                if st.button("🎯 Pronoun Duel", key="mnav_quiz", use_container_width=True, disabled=(st.session_state.app_view == "quiz")):
                    _go_to("quiz")
                if st.button("📊 Stats", key="mnav_stats", use_container_width=True, disabled=(st.session_state.app_view == "analytics")):
                    _go_to("analytics")
            with mc2:
                if st.button("🎙️ German Friend", key="mnav_friend", use_container_width=True, disabled=(st.session_state.app_view == "live_friend")):
                    _go_to("live_friend")
                if st.button("📋 Topics Checklist", key="mnav_topics", use_container_width=True, disabled=(st.session_state.app_view == "topics")):
                    _go_to("topics")
                if st.button("🏷️ Gender Duel", key="mnav_gender", use_container_width=True, disabled=(st.session_state.app_view == "gender")):
                    _go_to("gender")
                if st.button("📚 Grammar Chart", key="mnav_chart", use_container_width=True, disabled=(st.session_state.app_view == "chart")):
                    _go_to("chart")
            if _is_master:
                if st.button("⚙️ Admin Control Panel", key="mnav_admin", use_container_width=True, disabled=(st.session_state.app_view == "master")):
                    _go_to("master")

# Sync query params with current navigation state (ONLY when view/mod actually changes to prevent history stack pollution)
target_view = st.session_state.app_view
if st.query_params.get("view") != target_view:
    st.query_params["view"] = target_view

if target_view == "lsrw":
    target_mod = st.session_state.get("lsrw_module", "hub")
    if st.query_params.get("mod") != target_mod:
        st.query_params["mod"] = target_mod
else:
    if "mod" in st.query_params:
        del st.query_params["mod"]

# 4b. Smooth 3D Module / View Transition Effect
_curr_view = st.session_state.app_view
_curr_mod = st.session_state.get("lsrw_module", "hub") if _curr_view == "lsrw" else ""
_curr_route = f"{_curr_view}:{_curr_mod}"
_prev_route = st.session_state.get("_transition_prev_route")

_ROUTE_META = {
    "home:": ("🏠", "Home Dashboard"),
    "topics:": ("📋", "B1 Topics Checklist"),
    "quiz:": ("🎯", "Pronoun Duel"),
    "gender:": ("🏷️", "Gender Duel"),
    "lsrw:hub": ("🎓", "LSRW Meisterstudio"),
    "lsrw:reading": ("📖", "Lesen (Reading)"),
    "lsrw:writing": ("✍️", "Schreiben (Writing)"),
    "lsrw:listening": ("🎧", "Hören (Listening)"),
    "lsrw:speaking": ("🗣️", "Sprechen (Speaking)"),
    "live_friend:": ("🎙️", "Live German Friend"),
    "analytics:": ("📊", "Progress & Readiness"),
    "chart:": ("📚", "Grammar Chart"),
    "master:": ("👑", "Master Control Panel"),
}

if _prev_route is not None and _prev_route != _curr_route:
    _seq = st.session_state.get("_transition_seq", 0) + 1
    st.session_state["_transition_seq"] = _seq
    _r_icon, _r_label = _ROUTE_META.get(_curr_route, ("✨", _curr_view.title()))
    st.markdown(f"""
    <div class="route-transition-curtain rtc-{_seq % 2}"></div>
    <div class="route-transition-ribbon rtr-{_seq % 2}"></div>
    <div class="route-transition-toast rtt-{_seq % 2}">
        <span class="rtt-icon">{_r_icon}</span>
        <span>{_r_label}</span>
    </div>
    """, unsafe_allow_html=True)

st.session_state["_transition_prev_route"] = _curr_route
_anim_parity = st.session_state.get("_transition_seq", 0) % 2
st.markdown(f"""<style>
[data-testid='stMainBlockContainer'] {{
    animation: stageEnter3D_{_anim_parity} 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}}
.module-card, .question-card-anim, .podium-card, .avatar-stage {{
    animation: cardPop3D_{_anim_parity} 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
}}
[data-testid="stColumn"]:nth-child(1) .module-card {{ animation-delay: 0.04s; }}
[data-testid="stColumn"]:nth-child(2) .module-card {{ animation-delay: 0.11s; }}
[data-testid="stColumn"]:nth-child(3) .module-card {{ animation-delay: 0.18s; }}
[data-testid="stColumn"]:nth-child(4) .module-card {{ animation-delay: 0.25s; }}
</style>""", unsafe_allow_html=True)

# 5. Route to Views
if st.session_state.app_view == "home":
    render_home_view()
elif st.session_state.app_view == "quiz":
    render_quiz_view()
elif st.session_state.app_view == "gender":
    render_gender_view()
elif st.session_state.app_view == "lsrw":
    render_lsrw_view()
elif st.session_state.app_view == "analytics":
    render_analytics_view()
elif st.session_state.app_view == "live_friend":
    render_live_friend_view()
elif st.session_state.app_view == "chart":
    render_chart_view()
elif st.session_state.app_view == "topics":
    render_checklist_view()
elif st.session_state.app_view == "master":
    render_master_view()
else:
    render_home_view()
