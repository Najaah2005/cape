"""
pages/admin.py  — Database-connected Admin Control Panel
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from utils.state import init_session, BUS_STOPS
from utils.database import (
    init_db, get_all_users, get_tickets, get_rides, get_drivers,
    get_dashboard_stats, add_driver, deactivate_user,
    get_config, set_config, toggle_driver_online,
)


def _require_admin():
    """Show wall if not logged in as admin."""
    user = st.session_state.get("auth_user")
    if not user:
        st.warning("🔐 Please log in to access the Admin Panel.")
        st.info("Use the sidebar → **🔑 Login / Register** page.")
        st.stop()
    if user["role"] != "admin":
        st.error("🚫 Access denied. This page is for Admins only.")
        st.stop()
    return user


def show():
    init_session()
    init_db()
    admin = _require_admin()

    st.markdown(
        f'<div class="section-title">📋 Admin Panel '
        f'<span style="font-size:0.8rem;color:#64748b">· {admin["full_name"]}</span></div>',
        unsafe_allow_html=True,
    )

    tabs = st.tabs([
        "📊 DB Overview",
        "🎫 Tickets",
        "🚖 Rides",
        "👥 Users & Customers",
        "🚗 Drivers",
        "⚙️ System Config",
        "🚨 Spike Control",
    ])

    # ── TAB 0: DB OVERVIEW ───────────────────────────────────────────────────
    with tabs[0]:
        st.markdown("### 📊 Live Database Statistics")
        stats = get_dashboard_stats()

        k1, k2, k3, k4, k5, k6 = st.columns(6)
        for col, (val, label, color) in zip(
            [k1, k2, k3, k4, k5, k6],
            [
                (stats["total_users"],    "Customers",      "#3b82f6"),
                (stats["total_tickets"],  "Total Tickets",  "#f97316"),
                (stats["total_rides"],    "Rides",          "#a855f7"),
                (f"₹{stats['total_fare']:.0f}", "Revenue", "#22c55e"),
                (stats["total_drivers"],  "Drivers",        "#f59e0b"),
                (stats["online_drivers"], "Online Now",     "#06b6d4"),
            ]
        ):
            with col:
                st.markdown(
                    f'<div class="metric-card">'
                    f'<h2 style="color:{color};margin:0">{val}</h2>'
                    f'<p style="margin:0;color:#94a3b8;font-size:0.8rem">{label}</p></div>',
                    unsafe_allow_html=True,
                )

        st.markdown("---")
        col_l, col_r = st.columns(2)

        with col_l:
            st.markdown("### 🏆 Top Routes by Ticket Count")
            if stats["top_routes"]:
                df_routes = pd.DataFrame(stats["top_routes"])
                fig = px.bar(
                    df_routes, x="cnt", y="route", orientation="h",
                    labels={"cnt": "Tickets", "route": "Route"},
                    color="revenue",
                    color_continuous_scale=["#1e293b", "#f97316"],
                )
                fig.update_layout(
                    paper_bgcolor="#1e293b", plot_bgcolor="#1e293b",
                    font_color="#e2e8f0", height=260,
                    margin=dict(l=0, r=0, t=10, b=0),
                    coloraxis_showscale=False,
                )
                st.plotly_chart(fig, use_container_width=True)

        with col_r:
            st.markdown("### 💳 Payment Mode Split")
            if stats["payment_split"]:
                df_pay = pd.DataFrame(stats["payment_split"])
                fig2 = go.Figure(go.Pie(
                    labels=df_pay["payment_mode"],
                    values=df_pay["cnt"],
                    hole=0.5,
                    marker_colors=["#f97316", "#3b82f6", "#22c55e"],
                ))
                fig2.update_layout(
                    paper_bgcolor="#1e293b", font_color="#e2e8f0",
                    height=260, margin=dict(l=0, r=0, t=10, b=0),
                    showlegend=True,
                    legend=dict(bgcolor="#0f172a"),
                )
                st.plotly_chart(fig2, use_container_width=True)

        st.markdown("### 📍 Boarding & Drop-off Frequency")
        col_b, col_d = st.columns(2)
        with col_b:
            if stats["boarding_freq"]:
                df_b = pd.DataFrame(stats["boarding_freq"])
                fig3 = px.bar(df_b, x="boarding_stop", y="cnt",
                              labels={"cnt": "Boardings", "boarding_stop": "Stop"},
                              color_discrete_sequence=["#22c55e"])
                fig3.update_layout(
                    paper_bgcolor="#1e293b", plot_bgcolor="#1e293b",
                    font_color="#e2e8f0", height=220,
                    margin=dict(l=0, r=0, t=10, b=0),
                    xaxis_tickangle=-30,
                )
                st.plotly_chart(fig3, use_container_width=True)
        with col_d:
            if stats["drop_freq"]:
                df_d = pd.DataFrame(stats["drop_freq"])
                fig4 = px.bar(df_d, x="drop_stop", y="cnt",
                              labels={"cnt": "Drop-offs", "drop_stop": "Stop"},
                              color_discrete_sequence=["#ef4444"])
                fig4.update_layout(
                    paper_bgcolor="#1e293b", plot_bgcolor="#1e293b",
                    font_color="#e2e8f0", height=220,
                    margin=dict(l=0, r=0, t=10, b=0),
                    xaxis_tickangle=-30,
                )
                st.plotly_chart(fig4, use_container_width=True)

    # ── TAB 1: TICKETS ───────────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("### 🎫 All Tickets in Database")
        tickets = get_tickets(limit=300)
        if tickets:
            df_t = pd.DataFrame(tickets)
            show_cols = ["ticket_id", "username", "bus_id", "route",
                         "boarding_stop", "drop_stop", "passenger_count",
                         "ticket_type", "fare", "payment_mode",
                         "current_occupancy", "occupancy_level", "status", "timestamp"]
            show_cols = [c for c in show_cols if c in df_t.columns]
            df_t_display = df_t[show_cols].rename(columns={
                "ticket_id": "Ticket ID", "username": "User",
                "bus_id": "Bus", "route": "Route",
                "boarding_stop": "Boarding", "drop_stop": "Drop",
                "passenger_count": "Pax", "ticket_type": "Type",
                "fare": "Fare (₹)", "payment_mode": "Payment",
                "current_occupancy": "Occupancy", "occupancy_level": "Level",
                "status": "Status", "timestamp": "Time",
            })

            # Search/filter
            search = st.text_input("🔍 Search tickets (route, stop, user…)", key="tkt_search")
            if search:
                mask = df_t_display.apply(
                    lambda row: row.astype(str).str.contains(search, case=False).any(), axis=1
                )
                df_t_display = df_t_display[mask]

            st.dataframe(df_t_display, use_container_width=True, hide_index=True)
            st.caption(f"Showing {len(df_t_display)} of {len(tickets)} tickets")

            csv = df_t_display.to_csv(index=False).encode()
            st.download_button("⬇️ Export Tickets CSV", csv, "tickets_export.csv", "text/csv")
        else:
            st.info("No tickets in database yet.")

    # ── TAB 2: RIDES ─────────────────────────────────────────────────────────
    with tabs[2]:
        st.markdown("### 🚖 All Private Rides in Database")
        rides = get_rides(limit=200)
        if rides:
            df_r = pd.DataFrame(rides)
            show_r = ["ride_id", "username", "vehicle_type", "pickup_location",
                      "drop_location", "distance_km", "fare", "payment_mode",
                      "status", "passenger_count", "rating", "booked_at"]
            show_r = [c for c in show_r if c in df_r.columns]
            df_r_display = df_r[show_r].rename(columns={
                "ride_id": "Ride ID", "username": "User",
                "vehicle_type": "Vehicle", "pickup_location": "Pickup",
                "drop_location": "Drop", "distance_km": "Dist (km)",
                "fare": "Fare (₹)", "payment_mode": "Payment",
                "status": "Status", "passenger_count": "Pax",
                "rating": "Rating", "booked_at": "Booked At",
            })
            st.dataframe(df_r_display, use_container_width=True, hide_index=True)
            csv_r = df_r_display.to_csv(index=False).encode()
            st.download_button("⬇️ Export Rides CSV", csv_r, "rides_export.csv", "text/csv")
        else:
            st.info("No rides in database yet.")

    # ── TAB 3: USERS & CUSTOMERS ─────────────────────────────────────────────
    with tabs[3]:
        st.markdown("### 👥 Registered Users & Customer Profiles")
        users = get_all_users()
        if users:
            df_u = pd.DataFrame(users)
            show_u = ["id", "username", "full_name", "role", "phone", "email",
                      "preferred_pickup", "preferred_drop",
                      "total_trips", "total_spent", "loyalty_points",
                      "is_active", "created_at"]
            show_u = [c for c in show_u if c in df_u.columns]
            df_u_display = df_u[show_u].rename(columns={
                "id": "ID", "username": "Username", "full_name": "Name",
                "role": "Role", "phone": "Phone", "email": "Email",
                "preferred_pickup": "Pref. Pickup",
                "preferred_drop": "Pref. Drop",
                "total_trips": "Trips",
                "total_spent": "Spent (₹)",
                "loyalty_points": "Points",
                "is_active": "Active",
                "created_at": "Joined",
            })
            df_u_display["Active"] = df_u_display["Active"].map({1: "✅", 0: "❌"})
            st.dataframe(df_u_display, use_container_width=True, hide_index=True)

            st.markdown("---")
            st.markdown("### ⚙️ User Management")
            uid_to_deactivate = st.number_input(
                "Deactivate User ID:", min_value=1, step=1, key="deact_uid"
            )
            if st.button("🚫 Deactivate User", key="do_deact"):
                deactivate_user(int(uid_to_deactivate))
                st.success(f"User ID {uid_to_deactivate} deactivated.")
                st.rerun()

    # ── TAB 4: DRIVERS ───────────────────────────────────────────────────────
    with tabs[4]:
        st.markdown("### 🚗 Registered Driver Fleet")
        drivers = get_drivers()
        if drivers:
            df_d = pd.DataFrame(drivers)
            show_d = ["driver_id", "name", "phone", "vehicle_type", "vehicle_plate",
                      "seats", "rating", "tier", "aadhaar_verified",
                      "is_online", "total_rides", "total_earnings"]
            df_d_display = df_d[[c for c in show_d if c in df_d.columns]].rename(columns={
                "driver_id": "ID", "name": "Name", "phone": "Phone",
                "vehicle_type": "Vehicle", "vehicle_plate": "Plate",
                "seats": "Seats", "rating": "Rating", "tier": "Tier",
                "aadhaar_verified": "Aadhaar",
                "is_online": "Online",
                "total_rides": "Rides", "total_earnings": "Earnings (₹)",
            })
            df_d_display["Aadhaar"] = df_d_display["Aadhaar"].map({1: "✅", 0: "❌"})
            df_d_display["Online"]  = df_d_display["Online"].map({1: "🟢", 0: "⚫"})
            st.dataframe(df_d_display, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("### ➕ Register New Driver")
        c1, c2 = st.columns(2)
        with c1:
            nd_name    = st.text_input("Full Name",      key="nd_name")
            nd_phone   = st.text_input("Phone",          key="nd_phone")
            nd_vehicle = st.selectbox("Vehicle Type",    ["Van", "Auto", "Car", "Bike"], key="nd_veh")
        with c2:
            nd_plate   = st.text_input("Vehicle Plate",  key="nd_plate", placeholder="TN74 XX0000")
            nd_seats   = st.number_input("Seats", 1, 12, 4, key="nd_seats")
            nd_aadhaar = st.checkbox("Aadhaar Verified", key="nd_aadh")

        if st.button("➕ Register Driver", use_container_width=True, key="do_nd"):
            if nd_name and nd_phone:
                existing = get_drivers()
                new_id   = f"D{len(existing)+1:03d}"
                add_driver(new_id, nd_name, nd_phone, nd_vehicle,
                           nd_plate or "—", nd_seats, int(nd_aadhaar))
                st.success(f"✅ Driver **{nd_name}** registered as `{new_id}`!")
                st.rerun()
            else:
                st.warning("Enter at least name and phone.")

    # ── TAB 5: SYSTEM CONFIG ─────────────────────────────────────────────────
    with tabs[5]:
        st.markdown("### ⚙️ System Configuration (stored in DB)")
        cfg = get_config()
        cfg_desc = {
            "spike_threshold":       ("Spike trigger threshold (reports)", 1, 20, int),
            "spike_window_min":      ("Spike window (minutes)", 1, 10, int),
            "dispatch_radius_km":    ("Dispatch radius (km)", 0.5, 10.0, float),
            "base_bus_fare":         ("Base bus fare (₹)", 5, 50, int),
            "premium_multiplier":    ("Premium multiplier", 1.0, 2.5, float),
            "max_alert_latency_sec": ("Max alert latency (sec)", 1, 60, int),
            "prewarm_threshold_pct": ("Pre-warm threshold (%)", 50, 100, int),
        }
        c1, c2 = st.columns(2)
        new_vals = {}
        for i, (key, (label, mn, mx, typ)) in enumerate(cfg_desc.items()):
            col = c1 if i % 2 == 0 else c2
            with col:
                current = typ(cfg.get(key, mn))
                step    = 0.05 if typ == float else 1
                new_vals[key] = st.number_input(
                    label, min_value=typ(mn), max_value=typ(mx),
                    value=current, step=typ(step), key=f"cfg_{key}"
                )

        # Alert method dropdown
        alert_options = ["Push Notification", "SMS", "Both"]
        current_alert = cfg.get("alert_method", "Both")
        alert_idx     = alert_options.index(current_alert) if current_alert in alert_options else 2
        new_vals["alert_method"] = st.selectbox("Alert Method", alert_options,
                                                 index=alert_idx, key="cfg_alert")

        if st.button("💾 Save All Config to Database", use_container_width=True):
            for k, v in new_vals.items():
                set_config(k, str(v))
            st.success("✅ Configuration saved to database!")
            st.rerun()

        st.markdown("---")
        st.markdown("### 📄 Raw Config Table")
        raw = get_config()
        st.dataframe(
            pd.DataFrame([(k, v) for k, v in raw.items()], columns=["Key", "Value"]),
            use_container_width=True, hide_index=True,
        )

    # ── TAB 6: SPIKE CONTROL ─────────────────────────────────────────────────
    with tabs[6]:
        st.markdown("### 🚨 Active Spikes in Session")
        if st.session_state.spikes:
            to_remove = None
            for i, spike in enumerate(st.session_state.spikes):
                col1, col2, col3 = st.columns([2, 1, 1])
                with col1:
                    st.markdown(
                        f"⚡ **{spike['stop']}** — {spike['reports']} reports — "
                        f"`{spike['status']}` · Prob: {int(spike['full_prob']*100)}%"
                    )
                with col2:
                    if st.button("✅ Resolve", key=f"res_{i}"):
                        to_remove = i
                with col3:
                    if st.button("🚗 Dispatch", key=f"dis_{i}"):
                        st.session_state.spikes[i]["status"] = "DISPATCHED"
                        st.success("Fleet dispatched!")
                        st.rerun()
            if to_remove is not None:
                st.session_state.spikes.pop(to_remove)
                st.rerun()
        else:
            st.info("🟢 No active spikes.")

        st.markdown("---")
        st.markdown("### ⚡ Manually Trigger Spike")
        manual_stop    = st.selectbox("Stop:", [s["name"] for s in BUS_STOPS], key="manual_stop")
        manual_reports = st.slider("Simulated Reports:", 5, 20, 7)
        manual_prob    = st.slider("Full-Bus Probability:", 0.5, 1.0, 0.85, step=0.05)
        if st.button("⚡ Trigger Spike", use_container_width=True, key="trig_spike"):
            existing = [s for s in st.session_state.spikes if s["stop"] == manual_stop]
            if not existing:
                st.session_state.spikes.append({
                    "stop": manual_stop, "reports": manual_reports,
                    "time_ago": 0, "status": "ACTIVE", "full_prob": manual_prob,
                })
                st.success(f"⚡ Spike triggered at **{manual_stop}**!")
                st.rerun()
            else:
                st.warning(f"Spike at {manual_stop} already exists.")
