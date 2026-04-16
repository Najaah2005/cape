import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from utils.state import init_session, BUS_STOPS
from utils.ai_utils import analyze_ppp_data


def show():
    init_session()
    st.markdown('<div class="section-title">📊 Analytics & PPP Government Data</div>', unsafe_allow_html=True)
    st.caption("Data-driven insights for City Transport Department & Public-Private Partnership reporting")

    tabs = st.tabs(["📈 Platform Metrics", "🏛️ PPP Report Generator", "🚌 Bus Failure Map"])

    # ── TAB 1: METRICS ──────────────────────────────────────────────────────
    with tabs[0]:
        col1, col2, col3, col4 = st.columns(4)
        metrics = [
            ("Total Rides",              "1,247", "+18%", "#22c55e"),
            ("Commuters Served",         "6,890", "+22%", "#3b82f6"),
            ("Avg Fare Saved vs Surge",  "₹34",   "+8%",  "#f97316"),
            ("Driver Earnings Generated","₹1.2L", "+31%", "#a855f7"),
        ]
        for col, (label, val, delta, color) in zip([col1, col2, col3, col4], metrics):
            with col:
                st.markdown(
                    f'<div class="metric-card">'
                    f'<h2 style="color:{color};margin:0">{val}</h2>'
                    f'<p style="margin:0;color:#94a3b8">{label}</p>'
                    f'<small style="color:#22c55e">{delta} this week</small></div>',
                    unsafe_allow_html=True,
                )

        st.markdown("---")
        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown("### Spike Distribution by Stop")
            spike_data = pd.DataFrame({
                "Stop":     [s["name"] for s in BUS_STOPS],
                "Spikes":   [23, 18, 12, 8, 5, 15, 9],
                "Resolved": [21, 16, 11, 8, 5, 14, 8],
            })
            fig = px.bar(
                spike_data, x="Stop", y=["Spikes", "Resolved"], barmode="group",
                color_discrete_map={"Spikes": "#ef4444", "Resolved": "#22c55e"},
            )
            fig.update_layout(
                paper_bgcolor="#1e293b", plot_bgcolor="#1e293b", font_color="#e2e8f0",
                height=300, xaxis_tickangle=-30, margin=dict(l=0, r=0, t=20, b=0),
            )
            st.plotly_chart(fig, use_container_width=True)

        with col_b:
            st.markdown("### Vehicle Type Distribution")
            fig2 = px.pie(
                values=[45, 25, 20, 10], names=["Van", "Auto", "Car", "Bike"],
                color_discrete_sequence=["#f97316", "#3b82f6", "#a855f7", "#22c55e"], hole=0.5,
            )
            fig2.update_layout(
                paper_bgcolor="#1e293b", font_color="#e2e8f0", height=300,
                margin=dict(l=0, r=0, t=20, b=0),
            )
            st.plotly_chart(fig2, use_container_width=True)

        st.markdown("### Weekly Rides & Driver Earnings Trend")
        weeks    = ["Week 1", "Week 2", "Week 3", "Week 4"]
        rides    = [180, 320, 480, 620]
        earnings = [3600, 6400, 9600, 12400]
        fig3 = go.Figure()
        fig3.add_trace(go.Bar(x=weeks, y=rides, name="Rides", marker_color="#f97316", yaxis="y"))
        fig3.add_trace(go.Scatter(x=weeks, y=earnings, name="Driver Earnings (₹)",
                                  line=dict(color="#22c55e", width=3), yaxis="y2"))
        fig3.update_layout(
            paper_bgcolor="#1e293b", plot_bgcolor="#1e293b", font_color="#e2e8f0",
            yaxis=dict(title="Rides", gridcolor="#334155"),
            yaxis2=dict(title="Earnings (₹)", overlaying="y", side="right"),
            height=280, margin=dict(l=0, r=0, t=10, b=0),
            legend=dict(bgcolor="#0f172a"),
        )
        st.plotly_chart(fig3, use_container_width=True)

    # ── TAB 2: PPP REPORT ───────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("### 🏛️ AI-Generated PPP Advisory Report")
        st.caption("Submit this to City Transport Department as evidence for route improvement")

        st.date_input("Reporting Period:", [], key="ppp_date")

        ppp_payload = {
            "reporting_city": "Tiruchirappalli, Tamil Nadu",
            "total_demand_spikes": 90,
            "top_failure_stops": [
                {"stop": "Central Bus Terminal", "spikes": 23, "avg_wait_min": 38, "avg_stranded": 42},
                {"stop": "IT Park Junction",     "spikes": 18, "avg_wait_min": 31, "avg_stranded": 35},
                {"stop": "Chatram Bus Stand",    "spikes": 15, "avg_wait_min": 27, "avg_stranded": 28},
            ],
            "peak_hours": {"morning": "8:00–9:30 AM", "evening": "5:30–7:00 PM"},
            "total_commuters_underserved_daily": 620,
            "informal_driver_earnings": "₹1,20,000",
            "estimated_surge_pricing_avoided": "₹2,34,000",
            "platform_coverage_days": 14,
        }
        st.json(ppp_payload)

        if not st.session_state.get("anthropic_api_key"):
            st.warning("⚠️ Enter your Anthropic API key in the sidebar to generate the AI memo.")
        elif st.button("🤖 Generate AI PPP Advisory Memo", use_container_width=True):
            with st.spinner("Generating government advisory memo..."):
                result = analyze_ppp_data(ppp_payload)
            st.markdown("---")
            st.markdown("### 📄 AI-Generated Advisory Memo")
            st.markdown(result)
            st.download_button("⬇️ Download Memo as .txt", data=result, file_name="PPP_Advisory_ReliefValve.txt")

    # ── TAB 3: BUS FAILURE MAP ──────────────────────────────────────────────
    with tabs[2]:
        st.markdown("### 🗺️ Bus Service Failure Heatmap")
        st.caption("Darker = more chronic overcrowding / delays reported")

        failure_df = pd.DataFrame({
            "lat":           [s["lat"] for s in BUS_STOPS],
            "lon":           [s["lon"] for s in BUS_STOPS],
            "name":          [s["name"] for s in BUS_STOPS],
            "failure_score": [23, 18, 12, 8, 5, 15, 9],
        })
        fig = px.scatter_mapbox(
            failure_df, lat="lat", lon="lon",
            size="failure_score", color="failure_score",
            color_continuous_scale="YlOrRd",
            hover_name="name",
            hover_data={"failure_score": True, "lat": False, "lon": False},
            mapbox_style="carto-darkmatter", zoom=12,
            center={"lat": 10.805, "lon": 78.697}, height=450,
        )
        fig.update_layout(
            paper_bgcolor="#0f172a", font_color="#e2e8f0",
            margin=dict(l=0, r=0, t=0, b=0),
        )
        st.plotly_chart(fig, use_container_width=True)
