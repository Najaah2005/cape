import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from utils.state import init_session, BUS_STOPS
from utils.database import get_dashboard_stats, init_db


def show():
    init_session()
    init_db()
    stats = get_dashboard_stats()

    st.markdown('<div class="section-title">🏠 Live Operations Dashboard</div>', unsafe_allow_html=True)
    st.caption(f"Updated: {datetime.now().strftime('%I:%M:%S %p')} | Kanyakumari District Transit Network")

    # KPI Row
    col1, col2, col3, col4, col5 = st.columns(5)
    kpis = [
        (len(st.session_state.spikes),                                 "Active Spikes",     "#f97316"),
        (sum(1 for d in st.session_state.drivers if d["online"]),      "Drivers Online",    "#22c55e"),
        (f"{stats['total_tickets']} tickets",                          "DB Tickets",        "#3b82f6"),
        (f"₹{int(stats['total_fare'])}",                               "Total Revenue",     "#a855f7"),
        (f"{stats['total_users']} users",                              "Registered Users",  "#f59e0b"),
    ]
    for col, (val, label, color) in zip([col1, col2, col3, col4, col5], kpis):
        with col:
            st.markdown(
                f'<div class="metric-card">'
                f'<h2 style="color:{color};margin:0">{val}</h2>'
                f'<p style="margin:0;color:#94a3b8">{label}</p></div>',
                unsafe_allow_html=True,
            )

    st.markdown("---")
    col_left, col_right = st.columns([1.6, 1])

    with col_left:
        st.markdown("### 🗺️ Live Bus Stop Network")
        stop_df = pd.DataFrame(BUS_STOPS)
        spike_stops = {s["stop"] for s in st.session_state.spikes}
        stop_df["reports"] = [
            next((s["reports"] for s in st.session_state.spikes if s["stop"] == n), 0)
            for n in stop_df["name"]
        ]
        stop_df["status"] = stop_df["name"].apply(
            lambda n: "SPIKE 🔴" if n in spike_stops else "Normal 🟢"
        )
        stop_df["size"]  = stop_df["reports"].apply(lambda x: max(10, x * 8))
        stop_df["color"] = stop_df["status"].apply(lambda x: "#ef4444" if "SPIKE" in x else "#22c55e")

        fig = go.Figure()
        
        # Base Trace: Bus Stops
        fig.add_trace(go.Scattermapbox(
            lat=stop_df["lat"], lon=stop_df["lon"],
            mode="markers+text",
            marker=dict(
                size=stop_df["size"], 
                color=stop_df["color"], 
                opacity=0.8,
                # Glow effect using multi-layer markers
            ),
            text=stop_df["name"], textposition="top right",
            hovertemplate="<b>%{text}</b><br>Reports: %{customdata}<extra></extra>",
            customdata=stop_df["reports"],
            name="Bus Stops"
        ))

        # Vibrant Accent Trace: Drivers
        driver_lats = [d["lat"] for d in st.session_state.drivers if d["online"]]
        driver_lons = [d["lon"] for d in st.session_state.drivers if d["online"]]
        driver_names = [d["name"] for d in st.session_state.drivers if d["online"]]
        
        if driver_lats:
            fig.add_trace(go.Scattermapbox(
                lat=driver_lats, lon=driver_lons,
                mode="markers",
                marker=dict(size=14, color="#3b82f6", opacity=1, symbol="car"),
                text=driver_names,
                name="Active Drivers",
                hovertemplate="<b>🚗 %{text}</b><br>Status: Online<extra></extra>"
            ))

        fig.update_layout(
            mapbox=dict(
                style="carto-darkmatter", 
                center=dict(lat=8.18, lon=77.43), 
                zoom=10.5
            ),
            paper_bgcolor="#0f172a", plot_bgcolor="#0f172a",
            font_color="#e2e8f0", margin=dict(l=0, r=0, t=0, b=0),
            height=450, showlegend=True,
            legend=dict(
                yanchor="top", y=0.99, xanchor="left", x=0.01,
                bgcolor="rgba(15, 23, 42, 0.7)", bordercolor="#334155"
            )
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.markdown("### 🚨 Active Demand Spikes")
        if st.session_state.spikes:
            for spike in st.session_state.spikes:
                prob_pct = int(spike["full_prob"] * 100)
                st.markdown(f"""
                <div class="spike-alert">
                    <b style="color:#fbbf24">⚡ {spike['stop']}</b><br>
                    <span style="font-size:0.85rem;color:#fca5a5">
                        ● {spike['reports']} reports · {spike['time_ago']} min ago
                    </span><br>
                    <span style="color:#94a3b8;font-size:0.8rem">
                        Full-bus probability: <b style="color:#f97316">{prob_pct}%</b>
                    </span><br>
                    <span style="color:#86efac;font-size:0.8rem">Status: {spike['status']}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("🟢 No active spikes. Network running normally.")

        st.markdown("### 🚌 Virtual Shuttles")
        for sh in st.session_state.shuttles:
            fill = sh["seats_filled"] / sh["seats_total"]
            fill_color = "#22c55e" if fill < 0.9 else "#ef4444"
            st.markdown(f"""
            <div class="van-card {'highlight' if sh['status']=='BOARDING' else ''}">
                <b>{sh['vehicle']}</b> → {sh['destination']}<br>
                <span style="color:#94a3b8;font-size:0.8rem">
                    {sh['driver']} · ETA {sh['eta']} min · ₹{sh['fare']}/head
                </span><br>
                <span style="color:{fill_color}">■</span> {sh['seats_filled']}/{sh['seats_total']} seats ·
                <span style="{'color:#22c55e' if sh['status']=='BOARDING' else 'color:#ef4444'}">{sh['status']}</span>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 📈 Today's Demand Timeline")
    hours  = list(range(5, 23))
    demand = [2, 5, 18, 32, 41, 38, 20, 15, 12, 18, 25, 30, 42, 38, 22, 16, 10, 8]
    fleet  = [1, 2, 8,  12, 14, 13, 8,  6,  5,  7,  10, 11, 14, 12, 9,  6,  4,  3]

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=hours, y=demand, name="Demand Reports", fill="tozeroy",
        line=dict(color="#f97316", width=2), fillcolor="rgba(249,115,22,0.15)"))
    fig2.add_trace(go.Scatter(x=hours, y=fleet, name="Fleet Deployed",
        line=dict(color="#22c55e", width=2, dash="dash")))
    fig2.update_layout(
        paper_bgcolor="#1e293b", plot_bgcolor="#1e293b",
        font_color="#e2e8f0", height=220,
        legend=dict(bgcolor="#0f172a", bordercolor="#334155"),
        xaxis=dict(title="Hour of Day", gridcolor="#334155"),
        yaxis=dict(title="Count", gridcolor="#334155"),
        margin=dict(l=0, r=0, t=10, b=0),
    )
    st.plotly_chart(fig2, use_container_width=True)
