import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import random
import time
from datetime import datetime, timedelta
from utils.state import init_session

# ── Vehicle fleet config ────────────────────────────────────────────────────
FLEET = [
    {"id": "BUS101",  "type": "Bus",  "route": "Nagercoil–Marthandam",    "capacity": 50, "emoji": "🚌"},
    {"id": "BUS202",  "type": "Bus",  "route": "Marthandam–Kuzhithurai",  "capacity": 50, "emoji": "🚌"},
    {"id": "BUS303",  "type": "Bus",  "route": "Nagercoil–Colachel",      "capacity": 50, "emoji": "🚌"},
    {"id": "BUS404",  "type": "Bus",  "route": "Kanyakumari–Nagercoil",   "capacity": 50, "emoji": "🚌"},
    {"id": "VAN001",  "type": "Van",  "route": "Nagercoil–Central",       "capacity": 7,  "emoji": "🚐"},
    {"id": "VAN002",  "type": "Van",  "route": "Colachel–Marthandam",     "capacity": 8,  "emoji": "🚐"},
    {"id": "CAR001",  "type": "Car",  "route": "Kanyakumari–Nagercoil",   "capacity": 4,  "emoji": "🚗"},
    {"id": "CAR002",  "type": "Car",  "route": "Nagercoil–Thuckalay",     "capacity": 4,  "emoji": "🚗"},
    {"id": "BIKE001", "type": "Bike", "route": "Suchindram–Marthandam",   "capacity": 1,  "emoji": "🛵"},
    {"id": "BIKE002", "type": "Bike", "route": "Colachel–Kanyakumari",    "capacity": 1,  "emoji": "🛵"},
    {"id": "AUTO001", "type": "Auto", "route": "Nagercoil–Vadasery",      "capacity": 3,  "emoji": "🛺"},
    {"id": "AUTO002", "type": "Auto", "route": "Marthandam–Kaliyakkavilai","capacity": 3, "emoji": "🛺"},
]

VEHICLE_COLORS = {
    "Bus":  "#f97316",
    "Van":  "#3b82f6",
    "Car":  "#a855f7",
    "Bike": "#22c55e",
    "Auto": "#f59e0b",
}

VEHICLE_BASE_RATES = {
    "Bus":  (20, 45),  # min/max passenger range
    "Van":  (2, 7),
    "Car":  (1, 4),
    "Bike": (0, 1),
    "Auto": (1, 3),
}


def _init_sim():
    """Initialise or reset the simulation state."""
    if "sim_fleet" not in st.session_state:
        now = datetime.now()
        fleet = []
        for v in FLEET:
            lo, hi = VEHICLE_BASE_RATES[v["type"]]
            occ = random.randint(lo, hi)
            fleet.append({
                **v,
                "occupancy":  occ,
                "ticket_log": [],
                "last_update": now,
                "status":     "Running",
                "tickets_today": random.randint(10, 80),
            })
        st.session_state.sim_fleet    = fleet
        st.session_state.sim_tick     = 0
        st.session_state.sim_history  = []   # [ {tick, vehicle_id, occupancy} ]
        st.session_state.ticker_events= []   # live event log


def _simulate_tick():
    """Advance one simulation tick — update occupancies, log events."""
    now = datetime.now()
    st.session_state.sim_tick += 1
    tick = st.session_state.sim_tick

    for v in st.session_state.sim_fleet:
        lo, hi = VEHICLE_BASE_RATES[v["type"]]
        old = v["occupancy"]
        # Random walk ±2, clamped to [0, capacity]
        delta = random.randint(-3, 4)
        new_occ = max(0, min(v["capacity"], old + delta))
        v["occupancy"]    = new_occ
        v["last_update"]  = now
        v["tickets_today"] += max(0, delta)

        # Assign status
        fill_rate = new_occ / max(v["capacity"], 1)
        if fill_rate >= 0.9:
            v["status"] = "Full"
        elif fill_rate >= 0.6:
            v["status"] = "High"
        elif fill_rate >= 0.3:
            v["status"] = "Medium"
        else:
            v["status"] = "Low"

        # Append to history
        st.session_state.sim_history.append({
            "tick":       tick,
            "vehicle_id": v["id"],
            "type":       v["type"],
            "occupancy":  new_occ,
            "capacity":   v["capacity"],
            "time":       now.strftime("%H:%M:%S"),
        })

        # Create event log entries for significant changes
        if abs(new_occ - old) >= 2:
            action = "🔺 Boarded" if new_occ > old else "🔻 Alighted"
            count  = abs(new_occ - old)
            st.session_state.ticker_events.insert(0, {
                "time":    now.strftime("%H:%M:%S"),
                "vehicle": v["id"],
                "type":    v["type"],
                "emoji":   v["emoji"],
                "action":  action,
                "count":   count,
                "total":   new_occ,
            })

    # Keep event log to 50 rows
    st.session_state.ticker_events = st.session_state.ticker_events[:50]
    # Keep history to 500 rows
    st.session_state.sim_history   = st.session_state.sim_history[-500:]


def _occupancy_color(fill_rate):
    if fill_rate >= 0.9:
        return "#ef4444"
    elif fill_rate >= 0.6:
        return "#f97316"
    elif fill_rate >= 0.3:
        return "#f59e0b"
    return "#22c55e"


def show():
    init_session()
    _init_sim()

    st.markdown(
        '<div class="section-title">📡 Live Ticket Count Simulation</div>',
        unsafe_allow_html=True,
    )
    st.caption("Real-time passenger & ticket tracking across Bus, Van, Car, Bike, and Auto fleet")

    # ── Control Bar ─────────────────────────────────────────────────────────
    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1, 1, 1, 2])
    with ctrl1:
        auto_refresh = st.toggle("⚡ Live Mode", value=True, key="sim_live")
    with ctrl2:
        interval = st.selectbox("Refresh (s)", [2, 3, 5], index=0, key="sim_interval")
    with ctrl3:
        if st.button("🔄 Reset Simulation"):
            for key in ["sim_fleet", "sim_tick", "sim_history", "ticker_events"]:
                if key in st.session_state:
                    del st.session_state[key]
            st.rerun()
    with ctrl4:
        filter_type = st.multiselect(
            "Filter vehicle types",
            ["Bus", "Van", "Car", "Bike", "Auto"],
            default=["Bus", "Van", "Car", "Bike", "Auto"],
            key="sim_filter",
        )

    # ── Advance simulation one tick ──────────────────────────────────────────
    _simulate_tick()

    # ── Filter fleet ────────────────────────────────────────────────────────
    fleet = [v for v in st.session_state.sim_fleet if v["type"] in filter_type]

    # ── Summary KPIs ────────────────────────────────────────────────────────
    st.markdown("---")
    total_pax   = sum(v["occupancy"] for v in fleet)
    total_cap   = sum(v["capacity"] for v in fleet)
    full_count  = sum(1 for v in fleet if v["status"] == "Full")
    total_tickets = sum(v["tickets_today"] for v in fleet)

    k1, k2, k3, k4 = st.columns(4)
    kpis = [
        (total_pax,      "Passengers Now",    "#f97316"),
        (total_cap,      "Total Capacity",    "#3b82f6"),
        (full_count,     "Full Vehicles 🔴",  "#ef4444"),
        (total_tickets,  "Tickets Today",     "#22c55e"),
    ]
    for col, (val, label, color) in zip([k1, k2, k3, k4], kpis):
        with col:
            st.markdown(
                f'<div class="metric-card">'
                f'<h2 style="color:{color};margin:0">{val}</h2>'
                f'<p style="margin:0;color:#94a3b8">{label}</p></div>',
                unsafe_allow_html=True,
            )

    st.markdown("---")
    tab_live, tab_chart, tab_matrix, tab_history = st.tabs(
        ["🚦 Live Status", "📈 Trend Chart", "📊 Vehicle Matrix", "📋 Event Log"]
    )

    # ── TAB 1: Live Status Cards ─────────────────────────────────────────────
    with tab_live:
        st.markdown("### 🚦 Real-Time Occupancy per Vehicle")
        cols = st.columns(3)
        for i, v in enumerate(fleet):
            fill_rate  = v["occupancy"] / max(v["capacity"], 1)
            bar_color  = _occupancy_color(fill_rate)
            bar_pct    = int(fill_rate * 100)
            status_icon = "🔴" if v["status"] == "Full" else (
                "🟠" if v["status"] == "High" else (
                "🟡" if v["status"] == "Medium" else "🟢"))

            with cols[i % 3]:
                st.markdown(f"""
                <div class="metric-card" style="text-align:left;padding:16px;margin-bottom:12px">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                        <span style="font-size:1.5rem">{v['emoji']}</span>
                        <span style="font-size:0.7rem;background:{VEHICLE_COLORS[v['type']]};
                              color:white;border-radius:4px;padding:2px 6px">{v['type']}</span>
                    </div>
                    <b style="color:#f97316">{v['id']}</b><br>
                    <small style="color:#64748b">{v['route']}</small><br><br>
                    <div style="display:flex;justify-content:space-between">
                        <span style="color:#e2e8f0;font-size:1.4rem;font-weight:700">
                            {v['occupancy']}<span style="color:#64748b;font-size:0.9rem">/{v['capacity']}</span>
                        </span>
                        <span>{status_icon} {v['status']}</span>
                    </div>
                    <div style="background:#334155;border-radius:6px;height:10px;margin:8px 0">
                        <div style="background:{bar_color};width:{bar_pct}%;height:10px;
                             border-radius:6px;transition:width 0.5s"></div>
                    </div>
                    <small style="color:#64748b">🎫 Tickets today: {v['tickets_today']}</small>
                </div>
                """, unsafe_allow_html=True)

    # ── TAB 2: Trend Chart ───────────────────────────────────────────────────
    with tab_chart:
        st.markdown("### 📈 Occupancy Trend (Last 10 Ticks)")
        hist_df = pd.DataFrame(st.session_state.sim_history)
        if not hist_df.empty and len(hist_df) > 5:
            # Pivot: rows = tick, columns = vehicle_id
            last_ticks = hist_df[hist_df["vehicle_id"].isin([v["id"] for v in fleet])]
            # We'll show percentage occupancy
            last_ticks = last_ticks.copy()
            last_ticks["fill_pct"] = (last_ticks["occupancy"] / last_ticks["capacity"] * 100).round(1)

            fig = go.Figure()
            for v in fleet:
                vdf = last_ticks[last_ticks["vehicle_id"] == v["id"]].tail(15)
                if len(vdf) < 2:
                    continue
                fig.add_trace(go.Scatter(
                    x=vdf["tick"], y=vdf["fill_pct"],
                    name=f"{v['emoji']} {v['id']}",
                    mode="lines+markers",
                    line=dict(color=VEHICLE_COLORS[v["type"]], width=2),
                    marker=dict(size=5),
                ))
            fig.update_layout(
                paper_bgcolor="#1e293b", plot_bgcolor="#1e293b", font_color="#e2e8f0",
                height=380,
                xaxis=dict(title="Simulation Tick", gridcolor="#334155"),
                yaxis=dict(title="Occupancy %", gridcolor="#334155", range=[0, 110]),
                legend=dict(bgcolor="#0f172a", bordercolor="#334155"),
                margin=dict(l=0, r=0, t=20, b=0),
            )
            fig.add_hline(y=90, line_dash="dash", line_color="#ef4444",
                          annotation_text="Full Threshold (90%)")
            st.plotly_chart(fig, use_container_width=True)

        # Passenger count by vehicle type (pie)
        st.markdown("### 🥧 Current Passengers by Vehicle Type")
        type_totals = {}
        for v in fleet:
            type_totals[v["type"]] = type_totals.get(v["type"], 0) + v["occupancy"]
        if type_totals:
            fig2 = go.Figure(go.Pie(
                labels=list(type_totals.keys()),
                values=list(type_totals.values()),
                hole=0.55,
                marker_colors=[VEHICLE_COLORS[t] for t in type_totals.keys()],
            ))
            fig2.update_layout(
                paper_bgcolor="#1e293b", font_color="#e2e8f0",
                height=280, margin=dict(l=0, r=0, t=10, b=0),
                annotations=[dict(text=f"{sum(type_totals.values())}<br>Total", x=0.5, y=0.5,
                                  font_size=20, showarrow=False, font_color="#f97316")],
            )
            st.plotly_chart(fig2, use_container_width=True)

    # ── TAB 3: Vehicle Matrix ────────────────────────────────────────────────
    with tab_matrix:
        st.markdown("### 📊 Full Vehicle Metrics Matrix")
        rows = []
        for v in fleet:
            fill_rate = v["occupancy"] / max(v["capacity"], 1)
            rows.append({
                "Vehicle":     f"{v['emoji']} {v['id']}",
                "Type":        v["type"],
                "Route":       v["route"],
                "Passengers":  v["occupancy"],
                "Capacity":    v["capacity"],
                "Fill %":      f"{fill_rate*100:.0f}%",
                "Status":      v["status"],
                "Tickets Today": v["tickets_today"],
                "Updated":     v["last_update"].strftime("%H:%M:%S"),
            })
        df = pd.DataFrame(rows)

        def color_status(val):
            colors = {
                "Full":   "background-color:#7f1d1d;color:#fca5a5",
                "High":   "background-color:#7c2d12;color:#fdba74",
                "Medium": "background-color:#78350f;color:#fde68a",
                "Low":    "background-color:#14532d;color:#86efac",
            }
            return colors.get(val, "")

        styled = df.style.applymap(color_status, subset=["Status"])
        st.dataframe(styled, use_container_width=True, hide_index=True)

        # Summary by type
        st.markdown("### 📌 Summary by Vehicle Type")
        type_rows = []
        for vtype in ["Bus", "Van", "Car", "Auto", "Bike"]:
            matching = [v for v in fleet if v["type"] == vtype]
            if not matching:
                continue
            total_occ = sum(v["occupancy"] for v in matching)
            total_cap = sum(v["capacity"] for v in matching)
            total_tix = sum(v["tickets_today"] for v in matching)
            full_n    = sum(1 for v in matching if v["status"] == "Full")
            emoji     = matching[0]["emoji"]
            type_rows.append({
                "Type":           f"{emoji} {vtype}",
                "Vehicles":       len(matching),
                "Total Passengers": total_occ,
                "Total Capacity":  total_cap,
                "Avg Fill":        f"{total_occ/max(total_cap,1)*100:.0f}%",
                "Full Vehicles":   full_n,
                "Tickets Today":   total_tix,
            })
        if type_rows:
            st.dataframe(pd.DataFrame(type_rows), use_container_width=True, hide_index=True)

    # ── TAB 4: Event Log ─────────────────────────────────────────────────────
    with tab_history:
        st.markdown("### 📋 Live Ticket Event Stream")
        st.caption("Passengers boarding and alighting — updated every tick")

        if st.session_state.ticker_events:
            for ev in st.session_state.ticker_events[:30]:
                badge_color = VEHICLE_COLORS.get(ev["type"], "#64748b")
                icon = "🔺" if "Boarded" in ev["action"] else "🔻"
                st.markdown(f"""
                <div style="display:flex;align-items:center;gap:10px;
                     padding:8px 12px;margin:4px 0;background:#1e293b;
                     border-radius:8px;border-left:3px solid {badge_color}">
                    <span style="font-family:monospace;color:#64748b;font-size:0.8rem">
                        {ev['time']}
                    </span>
                    <span>{ev['emoji']}</span>
                    <b style="color:{badge_color};min-width:80px">{ev['vehicle']}</b>
                    <span style="color:#e2e8f0">{icon} {ev['count']} pax</span>
                    <span style="color:#94a3b8">→ Now: <b style="color:#f97316">{ev['total']}</b> onboard</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("Event log will populate as the simulation runs…")

    # ── Auto-refresh ─────────────────────────────────────────────────────────
    if auto_refresh:
        st.caption(f"🔄 Auto-refreshing every {interval}s · Tick #{st.session_state.sim_tick}")
        time.sleep(interval)
        st.rerun()
