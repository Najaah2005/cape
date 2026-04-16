"""
pages/private_ride.py — Uber-style point-to-point private ride booking
"""
import streamlit as st
import random
import string
import math
import plotly.graph_objects as go
from datetime import datetime
from utils.state import init_session
from utils.database import add_ride, update_ride_status, get_rides, init_db

# ── Kanyakumari-area locations ──────────────────────────────────────────────
LOCATIONS = [
    {"name": "Nagercoil",      "lat": 8.1780, "lon": 77.4320},
    {"name": "Kanyakumari",    "lat": 8.0883, "lon": 77.5385},
    {"name": "Marthandam",     "lat": 8.3080, "lon": 77.2480},
    {"name": "Colachel",       "lat": 8.1765, "lon": 77.2590},
    {"name": "Thuckalay",      "lat": 8.2595, "lon": 77.3120},
    {"name": "Kuzhithurai",    "lat": 8.3020, "lon": 77.2020},
    {"name": "Vadasery",       "lat": 8.1860, "lon": 77.4200},
    {"name": "Chunkankadai",   "lat": 8.2430, "lon": 77.3860},
    {"name": "Suchindram",     "lat": 8.1520, "lon": 77.4650},
    {"name": "Kaliyakkavilai", "lat": 8.3380, "lon": 77.2200},
    {"name": "Kottar",         "lat": 8.1840, "lon": 77.4290},
    {"name": "Palukal",        "lat": 8.2100, "lon": 77.3890},
]

VEHICLE_CONFIG = {
    "🛵 Bike": {"rate_per_km": 8,  "base_fare": 15, "seats": 1, "color": "#22c55e"},
    "🛺 Auto": {"rate_per_km": 12, "base_fare": 25, "seats": 3, "color": "#f59e0b"},
    "🚗 Car":  {"rate_per_km": 18, "base_fare": 50, "seats": 4, "color": "#a855f7"},
    "🚕 Uber": {"rate_per_km": 22, "base_fare": 60, "seats": 4, "color": "#3b82f6"},
}

DRIVERS_POOL = [
    {"name": "Rajan Kumar",   "vehicle": "🚗 Car",  "rating": 4.8, "phone": "98765-43210", "plate": "TN74 AB1234"},
    {"name": "Murugan S",     "vehicle": "🚕 Uber", "rating": 4.6, "phone": "87654-32109", "plate": "TN74 CD5678"},
    {"name": "Selvam P",      "vehicle": "🛺 Auto", "rating": 4.4, "phone": "65432-10987", "plate": "TN74 EF9012"},
    {"name": "Anand M",       "vehicle": "🛵 Bike", "rating": 4.5, "phone": "43210-98765", "plate": "TN74 GH3456"},
    {"name": "Kavitha R",     "vehicle": "🚗 Car",  "rating": 4.7, "phone": "54321-09876", "plate": "TN74 IJ7890"},
    {"name": "Priya Lakshmi", "vehicle": "🛺 Auto", "rating": 4.9, "phone": "76543-21098", "plate": "TN74 KL2345"},
]


def _haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _calc_fare(vehicle_type, distance_km):
    cfg = VEHICLE_CONFIG[vehicle_type]
    return cfg["base_fare"] + round(cfg["rate_per_km"] * distance_km)


def _init_rides():
    if "private_requests" not in st.session_state:
        st.session_state.private_requests = []
    if "trip_history" not in st.session_state:
        # Default demo history
        st.session_state.trip_history = [
            {
                "id": "R0001", "date": "15 Apr 2026", "time": "07:30 AM",
                "pickup": "Nagercoil", "drop": "Kanyakumari",
                "vehicle": "🚗 Car", "driver": "Kavitha R",
                "distance_km": 22.4, "fare": 453, "status": "Completed", "rating": 5,
            },
            {
                "id": "R0002", "date": "14 Apr 2026", "time": "08:15 AM",
                "pickup": "Marthandam", "drop": "Nagercoil",
                "vehicle": "🛺 Auto", "driver": "Priya Lakshmi",
                "distance_km": 14.1, "fare": 194, "status": "Completed", "rating": 4,
            },
        ]
    if "active_ride" not in st.session_state:
        st.session_state.active_ride = None


def _draw_route_map(pickup_loc, drop_loc, driver_progress=0.0):
    driver_lat = pickup_loc["lat"] + (drop_loc["lat"] - pickup_loc["lat"]) * driver_progress
    driver_lon = pickup_loc["lon"] + (drop_loc["lon"] - pickup_loc["lon"]) * driver_progress
    center_lat = (pickup_loc["lat"] + drop_loc["lat"]) / 2
    center_lon = (pickup_loc["lon"] + drop_loc["lon"]) / 2

    fig = go.Figure()
    fig.add_trace(go.Scattermapbox(
        lat=[pickup_loc["lat"], drop_loc["lat"]],
        lon=[pickup_loc["lon"], drop_loc["lon"]],
        mode="lines", line=dict(width=4, color="#f97316"),
        name="Route", hoverinfo="skip",
    ))
    fig.add_trace(go.Scattermapbox(
        lat=[pickup_loc["lat"]], lon=[pickup_loc["lon"]],
        mode="markers+text", marker=dict(size=18, color="#22c55e"),
        text=["📍 Pickup"], textposition="top right",
        name=f"Pickup: {pickup_loc['name']}",
    ))
    fig.add_trace(go.Scattermapbox(
        lat=[drop_loc["lat"]], lon=[drop_loc["lon"]],
        mode="markers+text", marker=dict(size=18, color="#ef4444"),
        text=["🏁 Drop"], textposition="top right",
        name=f"Drop: {drop_loc['name']}",
    ))
    fig.add_trace(go.Scattermapbox(
        lat=[driver_lat], lon=[driver_lon],
        mode="markers+text", marker=dict(size=22, color="#fbbf24"),
        text=["🚗"], textposition="top center", name="Driver",
    ))
    fig.update_layout(
        mapbox=dict(style="carto-darkmatter",
                    center=dict(lat=center_lat, lon=center_lon), zoom=10),
        paper_bgcolor="#0f172a", font_color="#e2e8f0",
        margin=dict(l=0, r=0, t=0, b=0), height=360,
        legend=dict(bgcolor="#1e293b", bordercolor="#334155", x=0, y=1),
        showlegend=True,
    )
    return fig


# ── Main page ────────────────────────────────────────────────────────────────
def show():
    init_session()
    init_db()
    _init_rides()

    st.markdown(
        '<div class="section-title">🚖 Private Rides — Uber · Car · Auto · Bike</div>',
        unsafe_allow_html=True,
    )
    st.caption("Point-to-point rides with automatic fare calculation, live tracking & trip history")

    tabs = st.tabs(["🗺️ Book a Ride", "📍 Track My Ride", "📋 Trip History"])

    # ── TAB 1: BOOK RIDE ─────────────────────────────────────────────────────
    with tabs[0]:
        # Active ride banner
        if st.session_state.active_ride:
            ar = st.session_state.active_ride
            st.markdown(f"""
            <div class="spike-alert">
                <b style="color:#fbbf24">🚖 Active Ride — {ar['ride_id']}</b><br>
                <span style="color:#fca5a5">
                    {ar['vehicle']} &nbsp;|&nbsp; {ar['driver_name']}
                    &nbsp;|&nbsp; {ar['pickup']} → {ar['drop']}
                </span><br>
                <span style="color:#86efac">
                    Status: <b>{ar['status']}</b> &nbsp;·&nbsp; Fare: <b>₹{ar['fare']}</b>
                </span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("### Step 1 — Choose Your Locations")
        loc_names = [l["name"] for l in LOCATIONS]
        col_pick, col_drop = st.columns(2)
        with col_pick:
            pickup_name = st.selectbox("📍 Pickup Location", loc_names, key="pr_pickup")
        with col_drop:
            remaining = [n for n in loc_names if n != pickup_name]
            drop_name = st.selectbox("🏁 Drop-off Location", remaining, key="pr_drop")

        pickup_loc = next(l for l in LOCATIONS if l["name"] == pickup_name)
        drop_loc   = next(l for l in LOCATIONS if l["name"] == drop_name)
        distance   = round(_haversine_km(
            pickup_loc["lat"], pickup_loc["lon"],
            drop_loc["lat"],   drop_loc["lon"],
        ), 2)

        st.markdown("### Step 2 — Choose Vehicle")
        vehicle_choice = st.radio(
            "Vehicle type:", list(VEHICLE_CONFIG.keys()),
            horizontal=True, key="pr_vehicle",
        )
        cfg     = VEHICLE_CONFIG[vehicle_choice]
        fare    = _calc_fare(vehicle_choice, distance)
        eta_min = int(distance / 40 * 60) + random.randint(2, 8)

        # Fare breakdown card
        st.markdown(f"""
        <div class="metric-card" style="margin-top:16px;text-align:left">
            <div style="display:flex;justify-content:space-between">
                <div>
                    <p style="margin:0;color:#94a3b8">Route</p>
                    <h4 style="margin:0;color:#f97316">{pickup_name} → {drop_name}</h4>
                </div>
                <div style="text-align:right">
                    <p style="margin:0;color:#94a3b8">Distance</p>
                    <h4 style="margin:0;color:#e2e8f0">{distance} km</h4>
                </div>
            </div>
            <hr style="border-color:#334155;margin:12px 0">
            <div style="display:flex;justify-content:space-between;align-items:center">
                <div>
                    <p style="margin:0;color:#94a3b8">Fare Breakdown</p>
                    <span style="color:#e2e8f0">
                        Base ₹{cfg['base_fare']} + {distance} km × ₹{cfg['rate_per_km']}/km
                    </span>
                </div>
                <div style="text-align:right">
                    <p style="margin:0;color:#94a3b8">ETA</p>
                    <h3 style="margin:0;color:#22c55e">{eta_min} min</h3>
                </div>
                <div style="text-align:right">
                    <p style="margin:0;color:#94a3b8">Total Fare</p>
                    <h2 style="margin:0;color:#fbbf24">₹{fare}</h2>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Map preview
        st.markdown("### 🗺️ Route Preview")
        st.plotly_chart(_draw_route_map(pickup_loc, drop_loc, 0), use_container_width=True)

        # Book now
        st.markdown("### Step 3 — Confirm & Book")
        col_pm, col_book = st.columns([1, 2])
        with col_pm:
            payment = st.radio("Payment:", ["💵 Cash", "📱 UPI", "💳 Card"], key="pr_pay")
        with col_book:
            st.markdown("<br>", unsafe_allow_html=True)
            book_clicked = st.button("🚖 Book Ride Now", use_container_width=True, key="pr_book_btn")

        if book_clicked:
            if st.session_state.active_ride:
                st.warning("⚠️ You already have an active ride! Complete or cancel it first.")
            else:
                pool    = [d for d in DRIVERS_POOL if d["vehicle"] == vehicle_choice] or DRIVERS_POOL
                driver  = random.choice(pool)
                ride_id = "R" + "".join(random.choices(string.digits, k=4))

                st.session_state.active_ride = {
                    "ride_id":       ride_id,
                    "pickup":        pickup_name,
                    "drop":          drop_name,
                    "pickup_loc":    pickup_loc,
                    "drop_loc":      drop_loc,
                    "vehicle":       vehicle_choice,
                    "driver_name":   driver["name"],
                    "driver_phone":  driver["phone"],
                    "driver_plate":  driver["plate"],
                    "driver_rating": driver["rating"],
                    "fare":          fare,
                    "distance_km":   distance,
                    "eta_min":       eta_min,
                    "payment":       payment,
                    "status":        "Driver En Route",
                    "progress":      0.1,
                    "booked_at":     datetime.now().strftime("%I:%M %p"),
                }

                # ── Persist to SQLite ────────────────────────────────────────
                auth_user = st.session_state.get("auth_user")
                pay_clean = payment.replace("💵 ", "").replace("📱 ", "").replace("💳 ", "")
                add_ride(
                    ride_id=ride_id,
                    user_id=auth_user["id"] if auth_user else None,
                    driver_id=None,
                    vehicle_type=vehicle_choice,
                    pickup=pickup_name,
                    drop=drop_name,
                    pickup_lat=pickup_loc["lat"],
                    pickup_lon=pickup_loc["lon"],
                    drop_lat=drop_loc["lat"],
                    drop_lon=drop_loc["lon"],
                    distance_km=distance,
                    fare=fare,
                    payment=pay_clean,
                    pax_count=1,
                )
                st.success(f"✅ Ride booked! **{driver['name']}** is heading to you — ID: **{ride_id}**")
                st.rerun()

    # ── TAB 2: TRACK MY RIDE ─────────────────────────────────────────────────
    with tabs[1]:
        if not st.session_state.active_ride:
            st.info("🚖 No active ride. Book one from the 'Book a Ride' tab.")
        else:
            ar = st.session_state.active_ride
            steps    = ["Driver En Route", "Arrived at Pickup", "Trip Started", "Completed"]
            step_idx = steps.index(ar["status"]) if ar["status"] in steps else 0

            st.markdown("### 📍 Ride Status")
            step_cols = st.columns(len(steps))
            for ci, (col, step) in enumerate(zip(step_cols, steps)):
                with col:
                    done   = ci < step_idx
                    active = ci == step_idx
                    color  = "#22c55e" if done else ("#f97316" if active else "#334155")
                    icon   = "✅" if done else ("⏳" if active else "⭕")
                    st.markdown(f"""
                    <div style="text-align:center;padding:10px;background:#1e293b;
                         border-radius:8px;border:2px solid {color}">
                        <div style="font-size:1.4rem">{icon}</div>
                        <div style="font-size:0.75rem;color:{color};font-weight:600">{step}</div>
                    </div>
                    """, unsafe_allow_html=True)

            st.markdown("---")
            col_map, col_info = st.columns([2, 1])

            with col_map:
                st.markdown("### 🗺️ Live Navigation")
                st.plotly_chart(
                    _draw_route_map(ar["pickup_loc"], ar["drop_loc"], ar.get("progress", 0.1)),
                    use_container_width=True,
                )

            with col_info:
                st.markdown("### 🧑 Driver Details")
                st.markdown(f"""
                <div class="metric-card" style="text-align:left">
                    <h4 style="color:#f97316;margin:0">{ar['driver_name']}</h4>
                    <p style="color:#94a3b8;margin:4px 0">{ar['vehicle']}</p>
                    <p>⭐ {ar['driver_rating']}/5.0</p>
                    <p>🚘 <b>{ar['driver_plate']}</b></p>
                    <p>📞 {ar['driver_phone']}</p>
                    <p>📍 {ar['pickup']} → 🏁 {ar['drop']}</p>
                    <p>💰 <b style="color:#fbbf24">₹{ar['fare']}</b> · {ar['payment']}</p>
                    <p>⏱ Booked at {ar['booked_at']}</p>
                </div>
                """, unsafe_allow_html=True)

                st.markdown("### 🔄 Update Status")
                status_actions = {
                    "Driver En Route":   ("✅ Mark Arrived at Pickup", "Arrived at Pickup", 0.3),
                    "Arrived at Pickup": ("🚀 Start Trip",             "Trip Started",      0.6),
                    "Trip Started":      ("🏁 Complete Trip",          "Completed",         1.0),
                }
                if ar["status"] in status_actions:
                    btn_lbl, next_status, next_prog = status_actions[ar["status"]]
                    if st.button(btn_lbl, use_container_width=True, key="status_btn"):
                        ar["status"]   = next_status
                        ar["progress"] = next_prog
                        update_ride_status(ar["ride_id"], next_status)

                        if next_status == "Completed":
                            # Save to in-memory history
                            st.session_state.trip_history.insert(0, {
                                "id":          ar["ride_id"],
                                "date":        datetime.now().strftime("%d %b %Y"),
                                "time":        datetime.now().strftime("%I:%M %p"),
                                "pickup":      ar["pickup"],
                                "drop":        ar["drop"],
                                "vehicle":     ar["vehicle"],
                                "driver":      ar["driver_name"],
                                "distance_km": ar["distance_km"],
                                "fare":        ar["fare"],
                                "status":      "Completed",
                                "rating":      None,
                            })
                            st.session_state.active_ride = None
                            st.success("🎉 Trip completed! Check Trip History tab.")
                        st.rerun()

                st.markdown("---")
                if st.button("🚨 SOS Emergency", use_container_width=True, key="sos_btn"):
                    st.error("🚨 SOS sent! Police & emergency contacts notified.")
                if st.button("❌ Cancel Ride", use_container_width=True, key="cancel_ride_btn"):
                    update_ride_status(ar["ride_id"], "Cancelled")
                    st.session_state.active_ride = None
                    st.warning("Ride cancelled.")
                    st.rerun()

    # ── TAB 3: TRIP HISTORY ──────────────────────────────────────────────────
    with tabs[2]:
        st.markdown("### 📋 Your Trip History")

        auth_user = st.session_state.get("auth_user")

        # Pull from DB for logged-in users
        if auth_user:
            db_rides = get_rides(limit=100)
            history  = [
                {
                    "id":          r["ride_id"],
                    "date":        (r["booked_at"] or "")[:10],
                    "time":        (r["booked_at"] or "")[11:16],
                    "pickup":      r["pickup_location"],
                    "drop":        r["drop_location"],
                    "vehicle":     r["vehicle_type"],
                    "driver":      r.get("driver_id") or "—",
                    "distance_km": r["distance_km"] or 0,
                    "fare":        r["fare"] or 0,
                    "status":      r["status"],
                    "rating":      r["rating"],
                }
                for r in db_rides
                if r.get("user_id") == auth_user["id"]
            ]
            if not history:   # fall back to session if no DB records yet
                history = st.session_state.trip_history
            st.caption("🗄️ Loaded from database")
        else:
            history = st.session_state.trip_history
            st.caption("💾 Session only — Login to persist your history across sessions")

        if not history:
            st.info("No trips yet. Book your first ride!")
        else:
            # ── Summary KPIs ────────────────────────────────────────────────
            total_trips    = len(history)
            total_spent    = sum(t["fare"] for t in history)
            total_distance = sum(t["distance_km"] for t in history)
            avg_fare       = total_spent // max(total_trips, 1)

            m1, m2, m3, m4 = st.columns(4)
            for col, (val, label, color) in zip(
                [m1, m2, m3, m4],
                [
                    (total_trips,                  "Total Trips",    "#f97316"),
                    (f"₹{int(total_spent)}",       "Total Spent",    "#ef4444"),
                    (f"{total_distance:.1f} km",   "Distance",       "#3b82f6"),
                    (f"₹{int(avg_fare)}",          "Avg Fare",       "#22c55e"),
                ],
            ):
                with col:
                    st.markdown(
                        f'<div class="metric-card">'
                        f'<h2 style="color:{color};margin:0">{val}</h2>'
                        f'<p style="margin:0;color:#94a3b8">{label}</p></div>',
                        unsafe_allow_html=True,
                    )

            st.markdown("---")

            # ── Ride cards ──────────────────────────────────────────────────
            for trip in history:
                vcfg  = VEHICLE_CONFIG.get(trip["vehicle"], {})
                color = vcfg.get("color", "#64748b")
                stars = "⭐" * (trip.get("rating") or 0) if trip.get("rating") else "—"
                status_color = "#22c55e" if trip["status"] == "Completed" else "#f59e0b"

                st.markdown(f"""
                <div class="van-card" style="border-left:4px solid {color};margin-bottom:10px">
                    <div style="display:flex;justify-content:space-between;align-items:flex-start">
                        <div>
                            <b style="color:{color}">{trip['vehicle']}</b>
                            &nbsp;<code style="color:#64748b;font-size:0.75rem">#{trip['id']}</code><br>
                            <span style="color:#e2e8f0;font-weight:600">
                                📍 {trip['pickup']} → 🏁 {trip['drop']}
                            </span><br>
                            <small style="color:#64748b">
                                🧑 {trip['driver']} &nbsp;|&nbsp;
                                📅 {trip['date']} {trip['time']} &nbsp;|&nbsp;
                                📏 {trip['distance_km']} km
                            </small>
                        </div>
                        <div style="text-align:right">
                            <h3 style="margin:0;color:#fbbf24">₹{int(trip['fare'])}</h3>
                            <small style="color:{status_color}">● {trip['status']}</small><br>
                            <small>{stars}</small>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Rating widget for unrated completed trips
                if trip["status"] == "Completed" and not trip.get("rating"):
                    r_cols = st.columns([1, 3, 2])
                    with r_cols[0]:
                        rating_val = st.selectbox(
                            "⭐", [5, 4, 3, 2, 1],
                            key=f"rate_{trip['id']}",
                            label_visibility="collapsed",
                        )
                    with r_cols[1]:
                        if st.button(f"Submit Rating ★{rating_val}", key=f"rate_btn_{trip['id']}"):
                            trip["rating"] = rating_val
                            update_ride_status(trip["id"], "Completed", rating=rating_val)
                            st.rerun()
