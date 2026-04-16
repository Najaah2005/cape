"""
pages/auth.py — Enhanced Login & Registration portal with Glassmorphism
"""
import streamlit as st
import time
from utils.database import authenticate, register_user, init_db


def show():
    init_db()

    # ── Premium Auth UI CSS ──────────────────────────────────────────────────
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    .stApp {
        background: radial-gradient(circle at top right, #1e293b, #0f172a);
    }

    .auth-container {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        padding-top: 2rem;
    }

    .glass-card {
        background: rgba(30, 41, 59, 0.7);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 24px;
        padding: 3rem;
        width: 100%;
        max-width: 480px;
        box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
    }

    .auth-header {
        text-align: center;
        margin-bottom: 2rem;
    }

    .auth-logo {
        font-size: 3.5rem;
        margin-bottom: 1rem;
        display: inline-block;
        filter: drop-shadow(0 0 10px rgba(249, 115, 22, 0.3));
    }

    .auth-title {
        font-family: 'Outfit', sans-serif;
        font-size: 2rem;
        font-weight: 700;
        background: linear-gradient(to right, #f97316, #fbbf24);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }

    .auth-subtitle {
        color: #94a3b8;
        font-size: 0.9rem;
        margin-bottom: 0;
    }

    .social-btn {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 10px;
        color: #e2e8f0;
        font-weight: 600;
        font-size: 0.9rem;
        width: 100%;
        cursor: pointer;
        transition: all 0.2s ease;
        margin-bottom: 12px;
    }

    .social-btn:hover {
        background: rgba(255, 255, 255, 0.1);
        border-color: rgba(255, 255, 255, 0.2);
    }

    .divider {
        display: flex;
        align-items: center;
        text-align: center;
        margin: 1.5rem 0;
        color: #475569;
    }

    .divider::before, .divider::after {
        content: '';
        flex: 1;
        border-bottom: 1px solid #334155;
    }

    .divider span {
        padding: 0 10px;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }

    .toggle-link {
        color: #fbbf24;
        text-decoration: none;
        font-weight: 600;
        cursor: pointer;
        transition: color 0.2s;
    }

    .toggle-link:hover {
        color: #f97316;
    }

    /* Streamlit overrides */
    .stTextInput div div input {
        background: rgba(15, 23, 42, 0.6) !important;
        border: 1px solid #334155 !important;
        border-radius: 12px !important;
        color: white !important;
        padding: 12px !important;
    }
    
    .stTextInput label {
        color: #94a3b8 !important;
        font-weight: 500 !important;
    }
    </style>
    """, unsafe_allow_html=True)

    # ── UI Container ─────────────────────────────────────────────────────────
    st.markdown('<div class="auth-container">', unsafe_allow_html=True)
    
    with st.container():
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        
        # Header
        st.markdown(f"""
        <div class="auth-header">
            <div class="auth-logo">🚌</div>
            <div class="auth-title">Relief Valve</div>
            <p class="auth-subtitle">
                {"Welcome Back! Please enter your details." if st.session_state.auth_screen == "login" else "Join the future of transit relief."}
            </p>
        </div>
        """, unsafe_allow_html=True)

        if st.session_state.auth_screen == "login":
            _show_login()
        else:
            _show_register()
            
        st.markdown('</div>', unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def _show_login():
    # Social Login Mockups
    st.markdown("""
    <div class="social-btn"><img src="https://www.google.com/favicon.ico" width="18"> Continue with Google</div>
    <div class="social-btn"> Continue with Apple</div>
    <div class="divider"><span>OR CONTINUE WITH USERNAME</span></div>
    """, unsafe_allow_html=True)

    username = st.text_input("Username", key="login_user", placeholder="e.g. priya_k")
    password = st.text_input("Password", type="password", key="login_pw", placeholder="••••••••")

    if st.button("🔑 Sign In", use_container_width=True, key="do_login"):
        if not username or not password:
            st.warning("Please fill in all fields.")
        else:
            user = authenticate(username, password)
            if user:
                _handle_success(user)
            else:
                st.error("Invalid credentials. Please try again.")

    st.markdown("---")
    st.markdown("🔒 **Quick Access for Demo**")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🛡️ Admin Portal", use_container_width=True):
            _handle_success(authenticate("admin", "admin123"))
    with c2:
        if st.button("🚗 Driver Portal", use_container_width=True):
            _handle_success(authenticate("driver_d001", "pass123"))

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(f"""
    <div style="text-align:center; color:#94a3b8; font-size:0.9rem">
        Don't have an account? 
    </div>
    """, unsafe_allow_html=True)
    if st.button("✨ Create an account", use_container_width=True, key="to_reg"):
        st.session_state.auth_screen = "register"
        st.rerun()


def _show_register():
    st.markdown("### Create Account")
    
    reg_fname   = st.text_input("Full Name",       key="reg_name",  placeholder="Jane Doe")
    reg_user    = st.text_input("Username",        key="reg_user",  placeholder="jane_doe")
    
    col1, col2 = st.columns(2)
    with col1:
        reg_phone   = st.text_input("Phone Number",    key="reg_phone", placeholder="98765-43210")
        reg_gender  = st.selectbox("Gender", ["Male", "Female", "Other", "Unspecified"], key="reg_gender")
    with col2:
        reg_email   = st.text_input("Email",           key="reg_email", placeholder="jane@example.com")
        reg_role    = st.selectbox("I am a:", ["Customer", "Driver"], key="reg_role_sel")

    col1, col2 = st.columns(2)
    with col1:
        reg_pw      = st.text_input("Password",        type="password", key="reg_pw")
    with col2:
        reg_pw2     = st.text_input("Confirm",         type="password", key="reg_pw2")

    # Initialize defaults to prevent UnboundLocalError across branches
    reg_pickup, reg_drop = "Nagercoil", "Kanyakumari"
    v_type, v_plate, v_seats = "Van", "", 4

    if reg_role == "Customer":
        st.markdown("---")
        st.caption("Default Travel Preferences")
        reg_pickup = st.selectbox("Preferred Pickup", ["Nagercoil", "Kanyakumari", "Marthandam", "Colachel"], key="reg_pickup")
        reg_drop   = st.selectbox("Preferred Drop-off", ["Nagercoil", "Kanyakumari", "Marthandam", "Colachel"], index=1, key="reg_drop")
    else:
        st.markdown("---")
        st.caption("Vehicle Details")
        c1, c2 = st.columns(2)
        with c1:
            v_type  = st.selectbox("Vehicle Type", ["Van", "Car", "Auto", "Bike"], key="reg_vtype")
            v_seats = st.number_input("Seats", 1, 12, 4, key="reg_vseats")
        with c2:
            v_plate = st.text_input("Plate Number", placeholder="TN74 XX 0000", key="reg_vplate")

    if st.button("🚀 Create Account", use_container_width=True, key="do_register"):
        if not all([reg_fname, reg_user, reg_pw, reg_phone]):
            st.warning("Please fill in all required fields.")
        elif reg_pw != reg_pw2:
            st.error("Passwords do not match.")
        else:
            if reg_role == "Customer":
                ok, result = register_user(reg_user, reg_pw, reg_fname, reg_phone, reg_email, reg_pickup, reg_drop, role="customer", gender=reg_gender)
            else:
                ok, result = register_user(reg_user, reg_pw, reg_fname, reg_phone, reg_email, role="driver", gender=reg_gender, vehicle_type=v_type, vehicle_plate=v_plate, seats=v_seats)

            if ok:
                st.success("🎉 Account created! Redirecting to login...")
                time.sleep(1.5)
                st.session_state.auth_screen = "login"
                st.rerun()
            else:
                st.error(f"❌ {result}")

    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🔙 Back to Login", use_container_width=True, key="to_login"):
        st.session_state.auth_screen = "login"
        st.rerun()


def _handle_success(user):
    if not user:
        return
    st.session_state["auth_user"] = user
    st.markdown(f"""
    <div style="background:rgba(34, 197, 94, 0.1); border: 1px solid #22c55e; border-radius:12px; padding:15px; text-align:center; margin-top:10px">
        <b style="color:#22c55e">✅ Verification Successful</b><br>
        <span style="color:#94a3b8; font-size:0.8rem">Redirecting to project dashboard...</span>
    </div>
    """, unsafe_allow_html=True)
    with st.spinner("Preparing your workspace..."):
        time.sleep(1.2)
    st.rerun()
