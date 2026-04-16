import streamlit as st
import random
import string
import qrcode
from io import BytesIO
from datetime import datetime
from utils.state import init_session, BUS_STOPS, COMMON_DESTINATIONS, calculate_distance
from utils.database import (
    add_ticket, get_tickets_by_user, init_db, 
    get_previous_stop_occupancy, get_market_price_est
)
import plotly.graph_objects as go


def generate_qr(data: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#f97316", back_color="#0f172a")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def show():
    init_session()
    init_db()
    st.markdown('<div class="section-title">🚨 Commuter Reporting Portal</div>', unsafe_allow_html=True)
    st.caption("Report overcrowding and book a relief shuttle in under 30 seconds")

    tabs = st.tabs(["📢 Report Bus Status", "🎟️ Book Shuttle", "📱 My Token", "🎫 My Tickets"])

    # ── TAB 1: REPORT ───────────────────────────────────────────────────────
    with tabs[0]:
        st.markdown("### Step 1 — Where are you?")
        stop_names   = [s["name"] for s in BUS_STOPS]
        selected_stop = st.selectbox("Select your bus stop:", stop_names, key="comm_stop")
        stop_obj      = next(s for s in BUS_STOPS if s["name"] == selected_stop)

        st.markdown("### Step 2 — What's happening?")
        col1, col2 = st.columns(2)
        with col1:
            bus_full    = st.button("🔴  BUS FULL",    use_container_width=True)
        with col2:
            bus_delayed = st.button("⏰  BUS DELAYED", use_container_width=True)

        if bus_full or bus_delayed:
            report_type = "BUS FULL" if bus_full else "BUS DELAYED"
            now = datetime.now()
            recent = [
                r for r in st.session_state.reports
                if r["stop"] == selected_stop and (now - r["time"]).total_seconds() < 180
            ]
            st.session_state.reports.append({
                "stop": selected_stop, "type": report_type,
                "time": now, "lat": stop_obj["lat"], "lon": stop_obj["lon"],
            })
            recent_count = len(recent) + 1
            st.success(f"✅ Report submitted! ({report_type} at {selected_stop})")

            if recent_count >= 5:
                st.markdown(f"""
                <div class="spike-alert">
                    <h3 style="color:#fbbf24;margin:0">⚡ DEMAND SPIKE TRIGGERED!</h3>
                    <p style="color:#fca5a5;margin:4px 0">
                        {recent_count} reports in under 3 minutes at <b>{selected_stop}</b>
                    </p>
                    <p style="color:#86efac;margin:0">🚗 Alerting nearby drivers… Relief fleet dispatched!</p>
                </div>
                """, unsafe_allow_html=True)
                existing = [s for s in st.session_state.spikes if s["stop"] == selected_stop]
                if not existing:
                    st.session_state.spikes.append({
                        "stop": selected_stop, "reports": recent_count,
                        "time_ago": 0, "status": "ACTIVE", "full_prob": 0.88,
                    })
            else:
                remaining = 5 - recent_count
                st.info(f"📊 {recent_count}/5 reports collected. {remaining} more to trigger a spike.")
                st.progress(recent_count / 5)

        st.markdown("---")
        st.markdown("### 📋 Recent Reports at This Stop")
        stop_reports = [r for r in st.session_state.reports if r["stop"] == selected_stop]
        if stop_reports:
            for r in reversed(stop_reports[-5:]):
                t     = r["time"].strftime("%I:%M %p")
                badge = "🔴" if r["type"] == "BUS FULL" else "⏰"
                st.markdown(f"{badge} `{t}` — **{r['type']}**")
        else:
            st.caption("No reports yet. Be the first to report!")

    # ── TAB 2: BOOK SHUTTLE ─────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("### Available Relief Shuttles")
        spikes_active = {s["stop"] for s in st.session_state.spikes if s["status"] in ("ACTIVE", "DISPATCHED")}

        if not spikes_active:
            st.info("🟢 No active demand spikes right now. Public buses are running normally.")
        else:
            st.markdown(f"**Active spike zones:** {', '.join(spikes_active)}")

        destination = st.selectbox("My destination:", COMMON_DESTINATIONS, key="comm_dest")
        # Use session state to get the stop selected in Tab 1 (falls back gracefully)
        selected_stop_tab2 = st.session_state.get("comm_stop", BUS_STOPS[0]["name"])

        available = [sh for sh in st.session_state.shuttles if sh["status"] != "FULL"]
        if not available:
            st.warning("All shuttles are currently full. New vehicles are being dispatched.")
        else:
            for sh in available:
                fill_pct = int(sh["seats_filled"] / sh["seats_total"] * 100)
                
                # Crowd intelligence
                prev_occ, prev_lvl = get_previous_stop_occupancy(selected_stop_tab2, sh["id"])
                market_price = get_market_price_est(selected_stop_tab2, destination)
                savings = market_price - sh['fare']
                
                st.markdown(f"""
                <div class="van-card highlight">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                        <b style="color:#f97316">{sh['vehicle']}</b>
                        <span style="color:#22c55e;font-size:0.8rem">● BOARDING</span>
                    </div>
                    <p style="margin:4px 0;color:#94a3b8">
                        🧑 {sh['driver']} &nbsp;|&nbsp; 📍 To {sh['destination']} &nbsp;|&nbsp; ⏱ ETA {sh['eta']} min
                    </p>
                    <div style="background:rgba(249,115,22,0.1); border-radius:6px; padding:8px; margin:8px 0; border:1px dashed #f97316">
                        <small style="color:#fca5a5">🏘️ Crowd Intelligence</small><br>
                        <b style="color:#fbbf24">{prev_occ} pax</b> boarded at previous stop ({prev_lvl})
                    </div>
                    <p style="margin:4px 0">
                        <b style="color:#fbbf24; font-size:1.2rem">₹{sh['fare']}</b> 
                        <span style="color:#22c55e; font-size:0.85rem"> (Save ₹{savings} vs Market)</span>
                    </p>
                    <p style="margin:4px 0; font-size: 0.85rem">
                        👥 Mix: <span style="color:#3b82f6">🚹 {sh.get('males_count',0)}</span> &nbsp;
                        <span style="color:#ec4899">🚺 {sh.get('females_count',0)}</span>
                    </p>
                    <div style="background:#334155;border-radius:4px;height:6px;margin:8px 0">
                        <div style="background:#f97316;width:{fill_pct}%;height:6px;border-radius:4px"></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                col_book, col_share = st.columns([2, 1])
                with col_book:
                    if st.button(f"Book seat on {sh['vehicle']}", key=f"book_{sh['id']}"):
                        token = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
                        boarding_stop_now = st.session_state.get("comm_stop", "Unknown")
                        st.session_state.user_token = {
                            "token":         token,
                            "shuttle":       sh,
                            "destination":   destination,
                            "timestamp":     datetime.now().strftime("%I:%M %p"),
                            "fare":          sh["fare"],
                            "queue":         random.randint(1, max(1, sh["seats_total"] - sh["seats_filled"])),
                            "boarding_stop": boarding_stop_now,
                        }
                        auth_user = st.session_state.get("auth_user")
                        user_id   = auth_user["id"] if auth_user else None
                        user_gender = auth_user.get("gender", "Unspecified") if auth_user else "Unspecified"

                        # ── SSA: Smart Seating Algorithm ─────────────────────
                        is_solo_female = (user_gender == "Female")
                        male_heavy = (sh.get('males_count', 0) >= 3 and sh.get('females_count', 0) == 0)
                        
                        sh["seats_filled"] = min(sh["seats_filled"] + 1, sh["seats_total"])
                        if user_gender == "Female":
                            sh["females_count"] = sh.get("females_count", 0) + 1
                        else:
                            sh["males_count"] = sh.get("males_count", 0) + 1

                        if sh["seats_filled"] == sh["seats_total"]:
                            sh["status"] = "FULL"

                        # Handle the specific 1F + 4M scenario alert
                        if is_solo_female and male_heavy:
                            st.session_state.safety_alert = {
                                "type": "gender_mix",
                                "message": "🛡️ Solo Female Safety Protocol: We've allocated the <b>Front Seat</b> for your comfort. Driver has been notified.",
                                "shuttle_id": sh["id"]
                            }

                        # ── Save ticket to database ──────────────────────────
                        auth_user = st.session_state.get("auth_user")
                        user_id   = auth_user["id"] if auth_user else None
                        boarding_stop = boarding_stop_now
                        add_ticket(
                            ticket_id=token,
                            user_id=user_id,
                            bus_id=sh["id"],
                            route=f"{boarding_stop}–{destination}",
                            boarding=boarding_stop,
                            drop=destination,
                            pax_count=1,
                            ticket_type="Adult",
                            fare=sh["fare"],
                            payment="UPI",
                            occupancy=sh["seats_filled"],
                            occ_level="High" if sh["seats_filled"]/sh["seats_total"] > 0.8 else "Medium",
                        )
                        if "safety_alert" in st.session_state:
                            st.markdown(f"""
                            <div style="background:#1e1b4b; border-left: 4px solid #818cf8; padding: 12px; border-radius: 4px; margin-bottom: 12px">
                                <span style="color:#c7d2fe">{st.session_state.safety_alert['message']}</span>
                            </div>
                            """, unsafe_allow_html=True)
                            # Auto-enable Family Sharing
                            st.info("🔒 Auto-Secure: Family Link Sharing has been activated for this trip.")
                            del st.session_state.safety_alert

                        st.success(f"✅ Seat reserved! Token: **{token}** — Go to 'My Token' tab")
                        st.rerun()
                with col_share:
                    st.link_button("🔗 Share ETA", f"https://reliefvalve.app/track/{sh['id']}")

    # ── TAB 3: TOKEN / QR ───────────────────────────────────────────────────
    with tabs[2]:
        if not st.session_state.user_token:
            st.info("🎟️ No active booking. Book a shuttle from the previous tab.")
        else:
            tok = st.session_state.user_token
            sh  = tok["shuttle"]

            st.markdown(f"""
            <div style="text-align:center;padding:20px">
                <h2 style="color:#f97316">🎟️ Your Boarding Token</h2>
                <div style="background:#1e293b;border:2px solid #f97316;border-radius:16px;padding:24px;display:inline-block">
                    <h1 style="font-family:'JetBrains Mono',monospace;color:#fbbf24;font-size:2.5rem;margin:0">{tok['token']}</h1>
                    <p style="color:#94a3b8;margin:8px 0">Queue position: <b style="color:#22c55e">#{tok['queue']}</b></p>
                </div>
            </div>
            """, unsafe_allow_html=True)

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Booking Details**")
                st.markdown(f"🚗 **Vehicle:** {sh['vehicle']}")
                st.markdown(f"🧑 **Driver:** {sh['driver']}")
                st.markdown(f"📍 **Destination:** {tok['destination']}")
                st.markdown(f"💰 **Fare:** ₹{tok['fare']}")
                st.markdown(f"⏱ **Booked at:** {tok['timestamp']}")
            with col2:
                st.markdown("**Scan to Pay & Board**")
                qr_data  = f"RELIEF|{tok['token']}|{sh['id']}|{sh['driver']}|₹{tok['fare']}"
                qr_bytes = generate_qr(qr_data)
                st.image(qr_bytes, width=200)
                st.caption("Show this QR to driver for instant boarding")

            st.markdown("### 📡 Live Tracking Map")
            
            # Find the driver for this shuttle to get live coords
            sh_driver = next((d for d in st.session_state.drivers if d["name"] == sh["driver"]), None)
            
            fig = go.Figure()
            # Stop markers
            fig.add_trace(go.Scattermapbox(
                lat=[s["lat"] for s in BUS_STOPS], lon=[s["lon"] for s in BUS_STOPS],
                mode="markers", marker=dict(size=8, color="#64748b"),
                text=[s["name"] for s in BUS_STOPS], name="Bus Stops"
            ))
            # Current Stop marker
            curr_stop_coords = next((s for s in BUS_STOPS if s["name"] == tok["boarding_stop"]), None)
            if curr_stop_coords:
                fig.add_trace(go.Scattermapbox(
                    lat=[curr_stop_coords["lat"]], lon=[curr_stop_coords["lon"]],
                    mode="markers+text", marker=dict(size=12, color="#ef4444"),
                    text=["You are here"], name="Your Pickup"
                ))
            # Bus marker
            if sh_driver:
                fig.add_trace(go.Scattermapbox(
                    lat=[sh_driver["lat"]], lon=[sh_driver["lon"]],
                    mode="markers+text", marker=dict(size=18, color="#3b82f6", symbol="car"),
                    text=["Live Bus"], name="Relief Shuttle"
                ))
                
            fig.update_layout(
                mapbox=dict(style="carto-darkmatter", center=dict(lat=8.18, lon=77.43), zoom=11),
                margin=dict(l=0, r=0, t=0, b=0), height=300, showlegend=False,
                paper_bgcolor="#0f172a", plot_bgcolor="#0f172a"
            )
            st.plotly_chart(fig, use_container_width=True)
            
            st.markdown(f"**🔗 Family Tracking Link**")
            family_link = f"https://reliefvalve.app/track/{tok['token']}"
            st.code(family_link)
            st.caption("Auto-Secure Enabled: Trip shared with home.")

            col_sos, col_cancel = st.columns(2)
            with col_sos:
                if st.button("🚨 SOS — Emergency", use_container_width=True):
                    st.error("🚨 SOS sent! Police + emergency contacts notified. Stay calm.")
            with col_cancel:
                if st.button("❌ Cancel Booking", use_container_width=True):
                    st.session_state.user_token = None
                    st.rerun()

    # ── TAB 4: MY TICKETS ────────────────────────────────────────────────────
    with tabs[3]:
        auth_user = st.session_state.get("auth_user")
        if not auth_user:
            st.info("🔑 Please **Login** to view your ticket history.")
            st.caption("Go to → 🔑 Login / Register in the sidebar.")
        else:
            st.markdown(f"### 🎫 Tickets for **{auth_user['full_name']}**")
            tickets = get_tickets_by_user(auth_user["id"])
            if not tickets:
                st.info("No tickets found. Book a shuttle to get started!")
            else:
                # Summary metrics
                total_fare = sum(t["fare"] for t in tickets)
                total_pax  = sum(t["passenger_count"] for t in tickets)
                m1, m2, m3 = st.columns(3)
                for col, (val, label, color) in zip(
                    [m1, m2, m3],
                    [
                        (len(tickets), "Total Tickets", "#f97316"),
                        (f"₹{total_fare:.0f}", "Total Spent", "#22c55e"),
                        (total_pax, "Passengers", "#3b82f6"),
                    ]
                ):
                    with col:
                        st.markdown(
                            f'<div class="metric-card">'
                            f'<h2 style="color:{color};margin:0">{val}</h2>'
                            f'<p style="margin:0;color:#94a3b8">{label}</p></div>',
                            unsafe_allow_html=True,
                        )
                st.markdown("---")
                for t in tickets:
                    lvl_color = {"High": "#ef4444", "Medium": "#f59e0b", "Low": "#22c55e"}.get(
                        t.get("occupancy_level", ""), "#64748b"
                    )
                    st.markdown(f"""
                    <div class="van-card" style="border-left:4px solid {lvl_color}">
                        <div style="display:flex;justify-content:space-between;align-items:center">
                            <div>
                                <b style="color:#f97316">🎫 {t['ticket_id']}</b>
                                &nbsp;<small style="color:#64748b">{t.get('timestamp','')[:16]}</small><br>
                                <span style="color:#e2e8f0">
                                    📍 {t['boarding_stop']} → 🏁 {t['drop_stop']}
                                </span><br>
                                <small style="color:#64748b">
                                    🚌 {t.get('bus_id','—')} &nbsp;|&nbsp;
                                    {t['ticket_type']} &nbsp;|&nbsp;
                                    👥 {t['passenger_count']} pax &nbsp;|&nbsp;
                                    💳 {t['payment_mode']}
                                </small>
                            </div>
                            <div style="text-align:right">
                                <h3 style="margin:0;color:#fbbf24">₹{t['fare']:.0f}</h3>
                                <small style="color:{lvl_color}">{t.get('occupancy_level','—')}</small>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
