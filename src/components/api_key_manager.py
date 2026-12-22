"""
API Key Manager Component for German Goethe B1 Prep Hub.
Implements Bring-Your-Own-Key (BYOK) with a shared fallback demo mode and rate-limit disclaimer.
All user-facing text in clear English.
"""
import streamlit as st
import storage
from src.services.auth_service import (
    DAILY_CREATOR_KEY_LIMIT_SECONDS,
    format_seconds_mmss,
    get_ip_daily_status,
    is_master_user,
    tick_ip_creator_key_usage,
)


def _sync_shared_key_ip_quota() -> dict:
    """Updates and caches the caller IP's 15-min daily allowance for Shared Creator Key."""
    if is_master_user():
        st.session_state["creator_ip_remaining"] = 999999
        st.session_state["creator_ip_limit_exceeded"] = False
        return {"seconds_remaining": 999999, "limit_exceeded": False, "unlimited": True}
    last_ts = st.session_state.get("creator_ip_last_ts")
    status = tick_ip_creator_key_usage(session_last_ts=last_ts)
    st.session_state["creator_ip_last_ts"] = status["now_ts"]
    st.session_state["creator_ip_remaining"] = status["seconds_remaining"]
    st.session_state["creator_ip_limit_exceeded"] = status["limit_exceeded"]
    return status


def render_api_key_banner():
    """
    Renders a compact top banner indicating whether a custom or shared key is in use,
    enforces the 15-min/day per-IP allowance on Shared Creator Key,
    and shows a button to change or switch keys.
    """
    is_shared = storage.is_using_shared_key()
    custom_key = st.session_state.get("user_gemini_api_key", "").strip()
    is_master = is_master_user()

    if is_shared and not custom_key and not is_master:
        quota = _sync_shared_key_ip_quota()
        rem_str = format_seconds_mmss(quota["seconds_remaining"])
        if quota["limit_exceeded"]:
            st.error(
                "⏱️ **Daily 15-minute Shared Creator Key limit reached for your IP.** "
                "Please enter your own free Gemini API key below for unlimited private access!"
            )
            st.session_state["show_api_key_dialog"] = True
            with st.expander("🔑 Activate Your Own Free API Key", expanded=True):
                render_api_key_prompt(is_dialog=True)
            return
    else:
        rem_str = None

    active_key = storage.get_gemini_api_key()
    if not active_key:
        return

    col_info, col_action = st.columns([4, 1])
    with col_info:
        if is_master and not custom_key:
            st.markdown("""
            <div style="background: #fef9c3; border: 1.5px solid #ca8a04; border-radius: 10px; padding: 7px 12px; font-size: 0.85rem; color: #713f12; display: flex; align-items: center; flex-wrap: wrap; gap: 8px;">
                <span>👑</span>
                <span><strong>Master Access Active:</strong> Unlimited Creator Key enabled — no daily time limit.</span>
            </div>
            """, unsafe_allow_html=True)
        elif is_shared:
            st.markdown(f"""
            <div style="background: #fefce8; border: 1.5px solid #f59e0b; border-radius: 10px; padding: 7px 12px; font-size: 0.85rem; color: #854d0e; display: flex; align-items: center; flex-wrap: wrap; gap: 8px;">
                <span>⚠️</span>
                <span><strong>Creator Key Active (Shared Demo Mode):</strong> Shared rate limits apply. Daily IP allowance left: <strong>{rem_str} / 15:00</strong>.</span>
            </div>
            """, unsafe_allow_html=True)
        else:
            masked = active_key[:6] + "••••••••" if len(active_key) > 6 else "••••••"
            st.markdown(f"""
            <div style="background: #f0fdf4; border: 1.5px solid #22c55e; border-radius: 10px; padding: 7px 12px; font-size: 0.85rem; color: #166534; display: flex; align-items: center; gap: 8px;">
                <span>🟢</span>
                <span><strong>Personal API Key Active:</strong> <code>{masked}</code> (Unlimited private quota)</span>
            </div>
            """, unsafe_allow_html=True)

    with col_action:
        label = "🔑 Change Key" if not is_shared else "🔑 Use Your Own Key"
        if st.button(label, key="btn_toggle_api_key_settings", use_container_width=True):
            st.session_state["show_api_key_dialog"] = not st.session_state.get("show_api_key_dialog", False)
            st.rerun()

    if st.session_state.get("show_api_key_dialog", False):
        with st.expander("⚙️ Manage AI API Key Settings", expanded=True):
            render_api_key_prompt(is_dialog=True)


def render_api_key_prompt(context_title: str = "This AI Module", is_dialog: bool = False):
    """
    Renders the full API Key selection card:
    1. Custom Key input (Recommended) with free key generation guide for Gemini and other AIs.
    2. Shared Creator Key (Demo Mode) with explicit choking/throttling disclaimer.
    All in clear English.
    """
    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
                border-radius: 16px; padding: 22px 24px; color: white; margin-bottom: 20px; box-shadow: 0 8px 24px rgba(59,130,246,0.2);">
        <h3 style="margin: 0 0 6px 0; color: #ffffff;">🔑 AI Activation & API Key Setup</h3>
        <p style="margin: 0; font-size: 0.92rem; color: #bfdbfe;">
            To power <strong>{context_title}</strong> (bilingual Telugu/Kannada grammar explanations, writing evaluations, and audio exams), an AI key is required.
        </p>
    </div>
    """, unsafe_allow_html=True)

    with st.container(key="api_key_cards_grid"):
        col_user, col_shared = st.columns([1, 1], gap="medium")

        # ======================================================================
        # OPTION 1: USER'S OWN KEY (RECOMMENDED)
        # ======================================================================
        with col_user:
            st.markdown("""
            <div style="border: 2px solid #22c55e; border-radius: 14px; padding: 15px 16px; background: #f0fdf4; margin-bottom: 12px;">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; margin-bottom: 8px;">
                    <span style="font-size: 1.04rem; font-weight: 800; color: #15803d;">Option 1: Your Own API Key</span>
                    <span style="background: #dcfce7; color: #166534; font-size: 0.7rem; font-weight: 700; padding: 2px 8px; border-radius: 999px;">RECOMMENDED</span>
                </div>
                <p style="font-size: 0.85rem; color: #1e293b; margin: 0;">
                    Enjoy your own private, unthrottled quota. Your key is stored only temporarily in your current browser session and is never saved or visible to anyone else.
                </p>
            </div>
            """, unsafe_allow_html=True)

            user_input_key = st.text_input(
                "Paste your Gemini API Key here:",
                type="password",
                placeholder="AIzaSy...",
                key="input_user_custom_gemini_key"
            )

            if st.button("🚀 Activate My Own Key (Save & Continue)", type="primary", use_container_width=True, key="btn_save_user_key"):
                clean_k = user_input_key.strip()
                if not clean_k:
                    st.warning("Please paste a valid API key!")
                else:
                    st.session_state["user_gemini_api_key"] = clean_k
                    st.session_state["use_shared_creator_key"] = False
                    st.session_state["show_api_key_dialog"] = False
                    st.success("✅ Personal API key activated successfully!")
                    st.rerun()

            # Step-by-step help guide for different AIs
            with st.expander("❓ How to get a 100% Free Gemini API Key in 30 seconds"):
                st.markdown("""
                ### 🌐 1. Google Gemini (100% Free — Required for this App)
                * **Direct Link:** [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
                * **Steps:**
                  1. Sign in with any regular Google account.
                  2. Click the blue **"Create API key"** button.
                  3. Copy the generated key (`AIzaSy...`) and paste it in the box above.
                * *Free Quota: 15 requests per minute permanently free — no credit card or billing required.*

                ---

                ### 🔗 Other AI Providers (Reference):
                * **OpenAI (ChatGPT API):** [platform.openai.com/api-keys](https://platform.openai.com/api-keys) *(Requires paid balance)*
                * **Anthropic (Claude API):** [console.anthropic.com](https://console.anthropic.com/) *(Requires paid balance)*
                * **Groq Cloud (Llama 3):** [console.groq.com/keys](https://console.groq.com/keys) *(Free with rate limits)*

                > 💡 **Why Google Gemini?** This application specifically uses the Google Gemini engine because it is the only model that natively provides flawless bilingual **Telugu (తెలుగు)** and **Kannada (ಕನ್ನಡ)** grammar translations alongside official Goethe B1 German exam training for free.
                """)

        # ======================================================================
        # OPTION 2: SHARED CREATOR KEY (FALLBACK DEMO)
        # ======================================================================
        with col_shared:
            st.markdown("""
            <div style="border: 2px solid #f59e0b; border-radius: 14px; padding: 15px 16px; background: #fffbeb; margin-bottom: 10px;">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; margin-bottom: 8px;">
                    <span style="font-size: 1.04rem; font-weight: 800; color: #b45309;">Option 2: Creator Key</span>
                    <span style="background: #fef3c7; color: #92400e; font-size: 0.7rem; font-weight: 700; padding: 2px 8px; border-radius: 999px;">DEMO MODE</span>
                </div>
                <p style="font-size: 0.85rem; color: #1e293b; margin: 0;">
                    Try out the app immediately using the creator's shared key without creating an account.
                </p>
            </div>
            """, unsafe_allow_html=True)

            is_master = is_master_user()
            ip_status = get_ip_daily_status()
            if is_master:
                st.markdown("""
                <div style="background: #fef9c3; border: 2px solid #ca8a04; border-radius: 12px; padding: 12px 14px; margin: 8px 0 12px 0; font-size: 0.86rem; color: #713f12; line-height: 1.5;">
                    👑 <strong>MASTER ACCESS:</strong> Your account has unlimited Creator Key access with <strong>no daily time limit</strong>.
                </div>
                """, unsafe_allow_html=True)
                btn_lbl = "👑 Use Creator Key (Unlimited)"
                btn_disabled = False
            else:
                rem_mmss = format_seconds_mmss(ip_status["seconds_remaining"])
                st.markdown(f"""
                <div style="background: #fef2f2; border: 2px solid #ef4444; border-radius: 12px; padding: 12px 14px; margin: 8px 0 12px 0; font-size: 0.84rem; color: #991b1b; line-height: 1.5;">
                    ⚠️ <strong>WARNING — 15-MIN DAILY IP LIMIT & RATE-LIMIT NOTICE:</strong><br>
                    Each network IP can use the Creator Key for <strong>15 minutes per day</strong> (remaining today: <strong>{rem_mmss} / 15:00</strong>).<br>
                    This key is shared across visitors, so requests <strong>may be throttled or delayed (HTTP 429)</strong>.<br>
                    <em>For unlimited private access, use Option 1 with your own free personal key.</em>
                </div>
                """, unsafe_allow_html=True)
                btn_lbl = "⚡ Use Creator Key (15 min/day Shared Demo)" if not ip_status["limit_exceeded"] else "⏱️ Daily 15-min IP Limit Reached"
                btn_disabled = ip_status["limit_exceeded"]

            if st.button(
                btn_lbl,
                use_container_width=True,
                key="btn_use_shared_creator_key",
                disabled=btn_disabled,
            ):
                fresh = get_ip_daily_status()
                if not is_master and fresh["limit_exceeded"]:
                    st.session_state["creator_ip_limit_exceeded"] = True
                    st.error("⏱️ Your IP has already used its 15-minute daily allowance. Please use Option 1 (your own free API key).")
                else:
                    st.session_state["user_gemini_api_key"] = ""
                    st.session_state["use_shared_creator_key"] = True
                    st.session_state["creator_ip_limit_exceeded"] = False
                    st.session_state["creator_ip_last_ts"] = __import__("time").time()
                    st.session_state["show_api_key_dialog"] = False
                    if is_master:
                        st.success("👑 Unlimited Creator Key activated for Master account.")
                    else:
                        st.warning(
                            f"⚠️ Creator Key activated with warning: shared rate limits apply. "
                            f"Your IP has **{format_seconds_mmss(fresh['seconds_remaining'])}** remaining today."
                        )
                    st.rerun()

    st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)
