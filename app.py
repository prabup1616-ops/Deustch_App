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
import src.views.home_view as _mod_home_v
import src.views.checklist_view as _mod_check_v
import src.views.tutor_view as _mod_tutor_v
if (
    not hasattr(_mod_db, "db_create_batch")
    or not hasattr(_mod_auth, "is_tutor_user")
    or not hasattr(_mod_key_mgr, "_sync_shared_key_ip_quota")
    or not hasattr(_mod_views, "render_tutor_view")
    or getattr(_mod_home_v, "HOME_VIEW_REV", 0) < 4
    or getattr(_mod_check_v, "CHECKLIST_REV", 0) < 2
    or getattr(_mod_tutor_v, "TUTOR_VIEW_REV", 0) < 2
):
    importlib.reload(_mod_db)
    importlib.reload(storage)
    importlib.reload(_mod_auth)
    importlib.reload(_mod_key_mgr)
    importlib.reload(_mod_duel_engine)
    import src.views.login_view as _mod_login_v
    import src.views.master_view as _mod_master_v
    import src.views.quiz_view as _mod_quiz_v
    import src.views.gender_view as _mod_gender_v
    import src.views.lsrw_view as _mod_lsrw_v
    importlib.reload(_mod_home_v)
    importlib.reload(_mod_login_v)
    importlib.reload(_mod_master_v)
    importlib.reload(_mod_tutor_v)
    importlib.reload(_mod_check_v)
    importlib.reload(_mod_quiz_v)
    importlib.reload(_mod_gender_v)
    importlib.reload(_mod_lsrw_v)
    importlib.reload(_mod_views)

_sync_shared_key_ip_quota = _mod_key_mgr._sync_shared_key_ip_quota
is_master_user = _mod_auth.is_master_user
is_tutor_user = _mod_auth.is_tutor_user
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
render_tutor_view = _mod_views.render_tutor_view

# 1. Page Configuration
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="collapsed"
)

# 2. Inject mtime-keyed Cached External Modular CSS (fast + auto-updates on deploy!)
@st.cache_data(show_spinner=False)
def _cached_load_css(_mtime: float) -> str:
    return load_css()


_css_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "css", "main.css")
_css_mtime = os.path.getmtime(_css_path) if os.path.exists(_css_path) else 0.0
css_content = _cached_load_css(_css_mtime)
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
        setInterval(purgeCloudBadge, 2500);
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

# Keep Shared Creator Key 30-min/day demo allowance ticking across all views (master bypasses)
_is_master = is_master_user()
_is_tutor = is_tutor_user()
if not _is_master and st.session_state.get("lang_choice") in ("te", "kn"):
    st.session_state.lang_choice = "en"
if storage.is_using_shared_key() and not _is_master:
    _sync_shared_key_ip_quota()

# Apply any checklist delta or direct topic launch sent by the React Topics Checklist
if st.query_params.get("chk_sync"):
    _auth_pid = str(_auth_user.get("player_id", st.session_state.player_name)).strip().lower().replace(" ", "_")
    _synced_n = _mod_check_v.apply_checklist_sync_from_params(_auth_pid)
    if _synced_n:
        st.toast(f"Saved {_synced_n} topic update(s) to your account!", icon="✅")

if st.query_params.get("topic"):
    _q_topic = str(st.query_params.get("topic")).strip()
    del st.query_params["topic"]
    if _q_topic:
        _auth_pid = str(_auth_user.get("player_id", st.session_state.player_name)).strip().lower().replace(" ", "_")
        storage.add_learned_topic(_auth_pid, _q_topic)
        st.session_state["lsrw_last_custom_topic"] = _q_topic
        st.session_state["lsrw_custom_topic"] = _q_topic
        st.session_state["lsrw_current_reading_topic"] = _q_topic
        st.session_state["lsrw_loop_topic"] = _q_topic
        st.session_state.pop("lsrw_reading_data", None)
        st.session_state.pop("lsrw_reading_submitted", None)

def _go_to(view: str, mod: str = None):
    st.session_state["menu_open"] = False
    st.session_state.app_view = view
    st.query_params["view"] = view
    if mod:
        st.session_state.lsrw_module = mod
        st.query_params["mod"] = mod
    elif "mod" in st.query_params:
        del st.query_params["mod"]
    st.rerun()


if "menu_open" not in st.session_state:
    st.session_state["menu_open"] = False

# 4. Single-Line Header Bar: [ ☰ Menu ]   [ German B1 Master Hub ]   [ (Avatar) (Logout) ]
with st.container(key="top_header_row"):
    col_hdr_menu, col_hdr_brand, col_hdr_actions = st.columns([0.9, 3.0, 1.0])

    with col_hdr_menu:
        with st.container(key="hdr_menu_btn"):
            menu_label = "✕" if st.session_state["menu_open"] else "☰ Menu"
            if st.button(menu_label, key="btn_hdr_menu_toggle"):
                st.session_state["menu_open"] = not st.session_state["menu_open"]
                st.rerun()

    with col_hdr_brand:
        with st.container(key="hdr_brand_btn"):
            if st.button("🇩🇪 German B1 Master Hub", key="btn_hdr_brand_home"):
                _go_to("home")

    with col_hdr_actions:
        with st.container(key="hdr_icon_pair"):
            c_ic_prof, c_ic_out = st.columns(2)
            with c_ic_prof:
                prof_icon = "👑" if _is_master else st.session_state.player_avatar
                if st.button(prof_icon, key="btn_hdr_profile", help=f"{st.session_state.player_name}"):
                    if _is_master:
                        _go_to("master")
                    else:
                        _go_to("analytics")
            with c_ic_out:
                if st.button("⎋", key="btn_hdr_logout", help="Logout"):
                    for k in (
                        "authenticated_user",
                        "user_gemini_api_key",
                        "use_shared_creator_key",
                        "creator_ip_last_ts",
                        "creator_ip_limit_exceeded",
                        "creator_ip_remaining",
                        "live_friend_session",
                        "menu_open",
                    ):
                        st.session_state.pop(k, None)
                    st.session_state.lang_choice = "en"
                    st.session_state.app_view = "home"
                    st.rerun()

# 4a. Left-Side Slide-Out Menu Drawer (simple flat vertical list, no 3D)
if st.session_state["menu_open"]:
    with st.container(key="left_menu_drawer"):
        st.markdown("<div class='drawer-header-title'>Modules</div>", unsafe_allow_html=True)
        if st.button("✕ Close Menu", key="drawer_btn_close", use_container_width=True):
            st.session_state["menu_open"] = False
            st.rerun()
        st.markdown("<hr class='drawer-divider'>", unsafe_allow_html=True)

        _menu_items = [
            ("🎙️  Live German Friend", "live_friend", None),
            ("🎯  Practice for Exam (LSRW)", "lsrw", "hub"),
            ("📋  Topics Checklist", "topics", None),
            ("🎯  Pronoun Quiz", "quiz", None),
            ("🏷️  Gender Quiz", "gender", None),
            ("📊  Progress", "analytics", None),
            ("📚  Grammar Chart", "chart", None),
        ]
        if _is_tutor:
            _menu_items.append(("🏫  Tutor Dashboard", "tutor", None))
        if _is_master:
            _menu_items.append(("⚙️  Admin", "master", None))

        _active_view = st.session_state.app_view
        # Hide the current page, and on Home hide the 3 modules already shown as Home cards
        _hidden_in_menu = {_active_view}
        if _active_view == "home":
            _hidden_in_menu.update({"live_friend", "lsrw", "analytics"})

        for _lbl, _vw, _md in _menu_items:
            if _vw in _hidden_in_menu:
                continue
            if st.button(
                _lbl,
                key=f"drawer_nav_{_vw}",
                use_container_width=True,
            ):
                _go_to(_vw, _md)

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
    "quiz:": ("🎯", "Pronoun Quiz"),
    "gender:": ("🏷️", "Gender Quiz"),
    "lsrw:hub": ("🎓", "Practice for Exam (LSRW)"),
    "lsrw:reading": ("📖", "Lesen (Reading)"),
    "lsrw:writing": ("✍️", "Schreiben (Writing)"),
    "lsrw:listening": ("🎧", "Hören (Listening)"),
    "lsrw:speaking": ("🗣️", "Sprechen (Speaking)"),
    "live_friend:": ("🎙️", "Live German Friend"),
    "analytics:": ("📊", "Progress & Readiness"),
    "chart:": ("📚", "Grammar Chart"),
    "master:": ("👑", "Master Control Panel"),
    "tutor:": ("🏫", "Tutor Dashboard"),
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
elif st.session_state.app_view == "tutor":
    render_tutor_view()
elif st.session_state.app_view == "master":
    render_master_view()
else:
    render_home_view()
