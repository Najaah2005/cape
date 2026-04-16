import streamlit as st

st.set_page_config(
    page_title="Relief Valve – Transit Relief System",
    page_icon="🚌",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Bootstrap DB on every cold start ────────────────────────────────────────
from utils.database import init_db
init_db()

# ── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600;700&family=JetBrains+Mono:wght@400;700&display=swap');
html, body, [class*="css"] { font-family: 'Space Grotesk', sans-serif; }

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
    border-right: 1px solid #334155;
}
[data-testid="stSidebar"] * { color: #e2e8f0 !important; }
.stApp { background: #0f172a; color: #e2e8f0; }

.metric-card {
    background: linear-gradient(135deg, #1e293b, #0f172a);
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    margin-bottom: 10px;
    transition: all 0.3s ease;
}
.metric-card:hover { border-color: #f97316; transform: translateY(-2px); }

.spike-alert {
    background: linear-gradient(135deg, #7c2d12, #9a3412);
    border: 2px solid #f97316;
    border-radius: 12px;
    padding: 20px;
    margin: 15px 0;
    animation: pulse 2s infinite;
}
@keyframes pulse {
    0%, 100% { border-color: #f97316; }
    50%       { border-color: #fbbf24; }
}

.stButton > button {
    background: linear-gradient(135deg, #f97316, #ea580c) !important;
    color: white !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    transition: all 0.2s ease !important;
}
.stButton > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 20px rgba(249,115,22,0.4) !important;
}

.section-title {
    font-size: 1.4rem; font-weight: 700; color: #f97316;
    margin-bottom: 16px; padding-bottom: 8px;
    border-bottom: 2px solid #334155;
}

.badge-gold   { background:#d97706; color:white; border-radius:4px; padding:2px 8px; font-size:0.75rem; font-weight:700; }
.badge-silver { background:#64748b; color:white; border-radius:4px; padding:2px 8px; font-size:0.75rem; font-weight:700; }
.badge-bronze { background:#92400e; color:white; border-radius:4px; padding:2px 8px; font-size:0.75rem; font-weight:700; }

.van-card {
    background:#1e293b; border:1px solid #334155;
    border-radius:10px; padding:16px; margin:8px 0;
}
.van-card.highlight { border-color:#22c55e; }

.user-chip {
    background: linear-gradient(135deg, #1e3a5f, #0f172a);
    border: 1px solid #3b82f6;
    border-radius: 10px;
    padding: 10px 14px;
    margin-bottom: 8px;
}
hr { border-color:#334155 !important; }
</style>
""", unsafe_allow_html=True)

# ── Init session early so sidebar can access it ─────────────────────────────
from utils.state import init_session
init_session()


# ── Role-Based Access Control ──────────────────────────────────────────────
auth_user = st.session_state.get("auth_user")

# Define page sets for each role
GUEST_PAGES    = ["🔑 Login / Register"]
ADMIN_PAGES    = ["🏠 Dashboard", "📋 Admin Panel", "📊 Analytics & PPP Data", "🧠 AI Demand Predictor"]
CUSTOMER_PAGES = ["🏠 Dashboard", "🚨 Commuter Report", "📡 Live Ticket Count", "🚖 Private Rides"]
DRIVER_PAGES   = ["🚗 Driver Portal"]

if not auth_user:
    all_pages = GUEST_PAGES
else:
    role = auth_user.get("role", "customer")
    if role == "admin":
        all_pages = ADMIN_PAGES
    elif role == "driver":
        all_pages = DRIVER_PAGES
    else:
        all_pages = CUSTOMER_PAGES

# ── Sidebar ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🚌 Relief Valve")
    st.markdown("*Dynamic Transit Relief System*")
    st.markdown("---")

    # ── Logged-in user chip ──────────────────────────────────────────────────
    if auth_user:
        role_labels = {"admin": "🛡️ Admin", "driver": "🚗 Driver", "customer": "👤 Customer"}
        role_label = role_labels.get(auth_user['role'], "👤 User")
        st.markdown(f"""
        <div class="user-chip">
            <b style="color:#3b82f6">{role_label}</b><br>
            <span style="color:#e2e8f0;font-weight:600">{auth_user['full_name']}</span><br>
            <small style="color:#64748b">@{auth_user['username']}</small>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🚪 Logout / Switch Portal", use_container_width=True, key="sidebar_logout"):
            st.session_state["auth_user"] = None
            st.rerun()
        st.markdown("---")

    page = st.radio(
        "Navigate",
        all_pages,
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown("**System Status**")
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Active Spikes", len(st.session_state.spikes),
                  f"+{max(0,len(st.session_state.spikes)-1)}")
    with col2:
        online_drivers = sum(1 for d in st.session_state.drivers if d["online"])
        st.metric("Fleet Online", online_drivers)

    # ── API Key settings ─────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("**⚙️ API Settings**")
    api_key_input = st.text_input(
        "Anthropic API Key",
        value=st.session_state.get("anthropic_api_key", ""),
        type="password",
        placeholder="sk-ant-...",
        help="Required for AI features (Predictor, Chat, Safety checks)",
    )
    if api_key_input != st.session_state.get("anthropic_api_key", ""):
        st.session_state["anthropic_api_key"] = api_key_input
        if api_key_input:
            st.success("✅ API key saved!")

    if st.session_state.get("anthropic_api_key"):
        st.caption("🟢 AI features enabled")
    else:
        st.caption("🔴 AI features disabled")

    st.markdown("---")
    st.caption("v3.0 – Multi-Portal Edition")
    st.caption("© 2026 Relief Valve")

# ── Page routing ──────────────────────────────────────────────────────────────
if page == "🏠 Dashboard":
    from pages import dashboard
    dashboard.show()
elif page == "🚨 Commuter Report":
    from pages import commuter
    commuter.show()
elif page == "📡 Live Ticket Count":
    from pages import live_tickets
    live_tickets.show()
elif page == "🚖 Private Rides":
    from pages import private_ride
    private_ride.show()
elif page == "🚗 Driver Portal":
    from pages import driver
    driver.show()
elif page == "🧠 AI Demand Predictor":
    from pages import ai_predictor
    ai_predictor.show()
elif page == "📊 Analytics & PPP Data":
    from pages import analytics
    analytics.show()
elif page == "📋 Admin Panel":
    from pages import admin
    admin.show()
elif page == "🔑 Login / Register":
    from pages import auth
    auth.show()
