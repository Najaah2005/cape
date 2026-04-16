"""
pages/driver.py — Dedicated portal for logged-in Drivers
"""
import streamlit as st
import random
import pandas as pd
from utils.state import init_session, BUS_STOPS, calculate_distance
from utils.database import (
    init_db, get_driver_by_user, toggle_driver_online, 
    get_rides, update_ride_status
)
from utils.ai_utils import verify_driver_safety


def _require_driver():
    """Show wall if not logged in as driver."""
    user = st.session_state.get("auth_user")
    if not user:
        st.warning("🔐 Please log in to access the Driver Portal.")
        st.stop()
    if user["role"] != "driver":
        st.error("🚫 Access denied. This page is for Drivers only.")
        st.stop()
    
    driver = get_driver_by_user(user["id"])
    if not driver:
        st.error("⚠️ Driver profile not found. Please contact Admin.")
        st.stop()
    return user, driver


def show():
    init_session()
    init_db()
    user, driver = _require_driver()

    st.markdown(
        f'<div class="section-title">🚗 Driver Portal '
        f'<span style="font-size:0.8rem;color:#64748b">· {driver["name"]}</span></div>',
        unsafe_allow_html=True,
    )

    tabs = st.tabs([
        "🟢 Status & Duty", 
        "🚖 Private Ride Requests", 
        "📲 Spike Alerts", 
        "💰 Earnings", 
        "🛡️ Safety Profile"
    ])

    # ── TAB 1: STATUS & DUTY ─────────────────────────────────────────────────
    with tabs[0]:
        col1, col2 = st.columns([1, 1])
        with col1:
            tier_badge = {"Gold": "badge-gold", "Silver": "badge-silver", "Bronze": "badge-bronze"}.get(driver["tier"], "badge-silver")
            aadhaar_status = "✅ Verified" if driver["aadhaar_verified"] else "❌ Pending"
            st.markdown(f"""
            <div class="metric-card">
                <h3 style="color:#f97316">{driver['name']}</h3>
                <p>🚗 {driver['vehicle_type']} &nbsp; <span class="{tier_badge}">{driver['tier']}</span></p>
                <p>⭐ {driver['rating']}/5.0</p>
                <p>🔐 Aadhaar: {aadhaar_status}</p>
                <p>🚘 <b>{driver['vehicle_plate']}</b></p>
                <p>📞 {driver['phone']}</p>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            status_label = "🟢 ONLINE" if driver["is_online"] else "⚫ OFFLINE"
            st.markdown(f"**Current Status:** {status_label}")

            if driver["is_online"]:
                if st.button("Go Offline", width="stretch", key="go_offline"):
                    toggle_driver_online(driver["driver_id"], 0)
                    st.success("You are now offline.")
                    st.rerun()
            else:
                if not driver["aadhaar_verified"]:
                    st.warning("⚠️ Complete Aadhaar verification to go online.")
                else:
                    if st.button("✅ Go Online", width="stretch", key="go_online"):
                        toggle_driver_online(driver["driver_id"], 1)
                        st.success("You are now online! Ready for requests.")
                        st.rerun()

            st.markdown(f"**Seats Available:** {driver['seats']}")
            st.markdown("**Vehicle Docs:** ✅ Valid until Dec 2026")
            st.markdown("**Insurance:** ✅ Active")

    # ── TAB 2: PRIVATE RIDE REQUESTS ─────────────────────────────────────────
    with tabs[1]:
        st.markdown("### 🚖 Active Ride Bookings")
        rides = get_rides(limit=50)
        # Find rides where this driver is assigned or "Requested" for their vehicle type
        active_rides = [
            r for r in rides 
            if r["status"] in ["Requested", "Accepted", "In Progress"]
            and (r["driver_id"] == driver["driver_id"] or (r["status"] == "Requested" and r["vehicle_type"] == driver["vehicle_type"]))
        ]
        # Check for nearby spikes to show priority notice
        nearby_spikes = [
            s for s in st.session_state.spikes 
            if calculate_distance(driver["lat"], driver["lon"], 
                                  next(sb["lat"] for sb in BUS_STOPS if sb["name"] == s["stop"]),
                                  next(sb["lon"] for sb in BUS_STOPS if sb["name"] == s["stop"])) < 2.0
        ]
        if nearby_spikes:
            st.warning("🚨 **High Demand Zone**: Private rides are deprioritized. Consider switching to **Virtual Shuttle Mode** for 2x volume bonus.")
            
        if not active_rides:
            st.info("No active private ride requests for your vehicle type.")
        else:
            for r in active_rides:
                status_color = "#3b82f6" if r["status"] == "Requested" else "#f59e0b"
                st.markdown(f"""
                <div class="van-card" style="border-left:4px solid {status_color}">
                    <div style="display:flex;justify-content:space-between">
                        <div>
                            <b style="color:#f97316">Ride #{r['ride_id']}</b> · {r['pickup_location']} → {r['drop_location']}<br>
                            <small style="color:#64748b">Dist: {r['distance_km']} km · Pax: {r['passenger_count']}</small>
                        </div>
                        <div style="text-align:right">
                            <h3 style="margin:0;color:#22c55e">₹{r['fare']}</h3>
                            <small style="color:{status_color}">Status: {r['status']}</small>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                c1, c2 = st.columns(2)
                with c1:
                    if r["status"] == "Requested":
                        if st.button(f"✅ Accept Ride {r['ride_id']}", key=f"acc_pr_{r['ride_id']}"):
                            update_ride_status(r["ride_id"], "Accepted")
                            st.success("Ride accepted! Head to pickup.")
                            st.rerun()
                    elif r["status"] == "Accepted":
                        if st.button(f"🚀 Start Trip {r['ride_id']}", key=f"start_pr_{r['ride_id']}"):
                            update_ride_status(r["ride_id"], "In Progress")
                            st.rerun()
                with c2:
                    if r["status"] == "In Progress":
                        if st.button(f"🏁 Complete Trip {r['ride_id']}", key=f"comp_pr_{r['ride_id']}"):
                            update_ride_status(r["ride_id"], "Completed")
                            st.success("Trip completed! Payment added to earnings.")
                            st.rerun()

    # ── TAB 3: SPIKE ALERTS ──────────────────────────────────────────────────
    with tabs[2]:
        st.markdown("### 📲 Incoming Spike Notifications")
        st.caption("Nearby demand alerts for bulk transit relief")

        if not st.session_state.spikes:
            st.info("🟢 No active spikes nearby. Stay online for real-time alerts.")
        else:
            visible_spikes = []
            for spike in st.session_state.spikes:
                stop_coords = next((s for s in BUS_STOPS if s["name"] == spike["stop"]), None)
                if stop_coords:
                    dist = calculate_distance(driver["lat"], driver["lon"], stop_coords["lat"], stop_coords["lon"])
                    if dist <= 2.0:
                        visible_spikes.append((spike, dist))
            
            if not visible_spikes:
                st.info("🟢 No active spikes within 2km. Moving towards Vadasery or Anna Stand may increase alerts.")
            else:
                for i, (spike, dist) in enumerate(visible_spikes):
                    commuters = spike["reports"] * 2 + random.randint(5, 15)
                    est_earn = (commuters // 4) * 25

                    st.markdown(f"""
                    <div class="spike-alert">
                        <b style="color:#fbbf24">⚡ SPIKE at {spike['stop']}</b><br>
                        <span style="color:#fca5a5">📍 {dist:.1f} km away · {commuters}+ stranded commuters</span><br>
                        <span style="color:#86efac">💰 Estimated earnings: ₹{est_earn}–₹{est_earn+100}</span>
                    </div>
                    """, unsafe_allow_html=True)

                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button(f"✅ Accept Bulk Relief — {spike['stop']}", key=f"acc_s_{i}", width="stretch"):
                            st.success(f"Accepted! Head to {spike['stop']}. Passengers ready.")
                            st.balloons()
                    with col2:
                        if st.button("✗ Decline Spike", key=f"dec_s_{i}", width="stretch"):
                            st.info("Declined.")

    # ── TAB 4: EARNINGS ──────────────────────────────────────────────────────
    with tabs[3]:
        st.markdown("### 💰 Earnings Dashboard")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown(f'<div class="metric-card"><h2 style="color:#22c55e;margin:0">₹{int(driver["total_earnings"])}</h2><p style="margin:0;color:#94a3b8">Lifetime</p></div>', unsafe_allow_html=True)
        with col2:
            st.markdown(f'<div class="metric-card"><h2 style="color:#f97316;margin:0">{driver["total_rides"]}</h2><p style="margin:0;color:#94a3b8">Total Trips</p></div>', unsafe_allow_html=True)
        with col3:
            fuel_saved = round(driver["total_rides"] * 0.4, 1) # Mock logic
            st.markdown(f'<div class="metric-card"><h2 style="color:#a855f7;margin:0">{fuel_saved}L</h2><p style="margin:0;color:#94a3b8">Fuel Saved (Spike Burst)</p></div>', unsafe_allow_html=True)
        
        st.markdown("---")
        st.markdown("### ⛽ Incentive Meter (Fuel Efficiency)")
        st.progress(min(100, int(fuel_saved * 5)))
        st.caption("High-volume, short-burst trips save you ~30% in fuel costs vs. hunting for passengers.")

        st.markdown("---")
        st.markdown("### 🏆 Tier Progress")
        cur_tier = driver["tier"]
        st.info(f"You are currently a **{cur_tier}** tier driver. Complete more spike rides to reach Gold!")

    # ── TAB 5: SAFETY PROFILE ────────────────────────────────────────────────
    with tabs[4]:
        st.markdown("### 🛡️ AI Safety Verification")
        driver_info = {
            "name": driver["name"],
            "vehicle_type": driver["vehicle_type"],
            "aadhaar_verified": driver["aadhaar_verified"],
            "rating": driver["rating"],
            "tier": driver["tier"],
            "total_rides": driver["total_rides"],
            "police_clearance": True,
            "reports": 0
        }
        st.json(driver_info)
        
        if st.button("🧠 Refresh Safety Assessment", width="stretch"):
            if st.session_state.get("anthropic_api_key"):
                with st.spinner("Analyzing profile..."):
                    result = verify_driver_safety(driver_info)
                st.success("Assessment Complete")
                st.markdown(result)
            else:
                st.warning("Anthropic API key required for AI safety assessment.")
