import streamlit as st
from datetime import datetime
from utils.state import init_session, BUS_STOPS, COMMON_DESTINATIONS
from utils.ai_utils import predict_demand, cluster_destinations, chat_with_ai


def show():
    init_session()
    st.markdown('<div class="section-title">🧠 AI Demand Predictor & Assistant</div>', unsafe_allow_html=True)

    if not st.session_state.get("anthropic_api_key"):
        st.warning("⚠️ **AI features require an Anthropic API key.** Enter your key in the sidebar under ⚙️ API Settings.")
        st.info("Once you add your API key, all AI tabs will work — demand prediction, cluster optimization, and the ReliefAI chat.")
        return

    tabs = st.tabs(["📊 Spike Predictor", "🗺️ Cluster Optimizer", "💬 ReliefAI Chat"])

    # ── TAB 1: PREDICTOR ────────────────────────────────────────────────────
    with tabs[0]:
        st.markdown("### Predict Demand Before It Peaks")
        st.caption("The AI pre-warms the fleet when full-bus probability > 75%")

        col1, col2 = st.columns(2)
        with col1:
            stop_name   = st.selectbox("Bus Stop:", [s["name"] for s in BUS_STOPS], key="pred_stop")
            weather     = st.selectbox("Weather:", ["Clear", "Light Rain", "Heavy Rain", "Overcast", "Hot & Humid"], key="pred_weather")
        with col2:
            time_input  = st.time_input("Time to Predict:", value=datetime.now().time(), key="pred_time")
            day_type    = st.selectbox("Day Type:", ["Weekday", "Saturday", "Sunday", "Holiday", "Exam/Event Day"], key="pred_day")

        current_reports = st.slider("Current crowd reports (last 10 min):", 0, 15, 3, key="pred_reports")

        if st.button("🔮 Run AI Demand Prediction", use_container_width=True):
            with st.spinner("Running prediction model..."):
                result = predict_demand(stop_name, str(time_input), weather, day_type, current_reports)
            st.markdown("---")
            st.markdown("### 🤖 AI Prediction Report")
            st.markdown(result)
            st.markdown("---")
            st.markdown("### Quick Actions")
            c1, c2, c3 = st.columns(3)
            with c1: st.button("🔔 Pre-warm Fleet Now", use_container_width=True)
            with c2: st.button("📢 Alert Nearby Drivers", use_container_width=True)
            with c3: st.button("📤 Send SMS to Commuters", use_container_width=True)

    # ── TAB 2: CLUSTER OPTIMIZER ────────────────────────────────────────────
    with tabs[1]:
        st.markdown("### Smart Destination Clustering")
        st.caption("Groups stranded passengers by destination to maximize vehicle fill rate")

        st.markdown("**Enter stranded passenger destinations:**")
        col1, col2 = st.columns(2)
        destinations = []
        all_dests = COMMON_DESTINATIONS
        default_counts = [8, 12, 3, 5, 7, 0, 0, 0, 0, 0]

        with col1:
            for i in range(len(all_dests) // 2):
                count = st.number_input(f"{all_dests[i]}:", 0, 30, default_counts[i], key=f"dest_{i}")
                if count > 0:
                    destinations.append({"destination": all_dests[i], "count": count})
        with col2:
            for i in range(len(all_dests) // 2, len(all_dests)):
                count = st.number_input(f"{all_dests[i]}:", 0, 30, default_counts[i] if i < len(default_counts) else 0, key=f"dest_{i}")
                if count > 0:
                    destinations.append({"destination": all_dests[i], "count": count})

        st.markdown("**Available Vehicles:**")
        c1, c2, c3 = st.columns(3)
        with c1: vans  = st.number_input("Vans (7 seats):", 0, 10, 3, key="cl_vans")
        with c2: autos = st.number_input("Autos (3 seats):", 0, 10, 2, key="cl_autos")
        with c3: cars  = st.number_input("Cars (4 seats):", 0, 10, 1, key="cl_cars")

        vehicles = (
            [{"type": "Van",  "seats": 7}] * int(vans) +
            [{"type": "Auto", "seats": 3}] * int(autos) +
            [{"type": "Car",  "seats": 4}] * int(cars)
        )

        total_pax = sum(d["count"] for d in destinations)
        total_cap = sum(v["seats"] for v in vehicles)
        c1, c2 = st.columns(2)
        with c1: st.metric("Total Passengers", total_pax)
        with c2: st.metric("Fleet Capacity", total_cap, delta=total_cap - total_pax)

        if st.button("🧠 Optimize Clusters with AI", use_container_width=True):
            if not destinations:
                st.warning("Enter at least one destination count.")
            elif not vehicles:
                st.warning("Add at least one vehicle.")
            else:
                with st.spinner("Running clustering algorithm..."):
                    result = cluster_destinations(destinations, vehicles)
                st.markdown("---")
                st.markdown("### 🤖 AI Cluster Assignment")
                st.markdown(result)

    # ── TAB 3: CHAT ─────────────────────────────────────────────────────────
    with tabs[2]:
        st.markdown("### 💬 Chat with ReliefAI")
        st.caption("Ask anything about the platform, demand forecasting, driver earnings, or transit policy")

        for msg in st.session_state.ai_chat_history:
            with st.chat_message(msg["role"], avatar="🤖" if msg["role"] == "assistant" else "👤"):
                st.markdown(msg["content"])

        if not st.session_state.ai_chat_history:
            st.markdown("**💡 Try asking:**")
            suggestions = [
                "Will Central Bus Terminal spike during Monday 9 AM in rain?",
                "How much can a Gold-tier van driver earn in a month?",
                "Explain the fare cap logic and why it prevents exploitation",
                "What safety features protect solo women commuters?",
            ]
            cols = st.columns(2)
            for i, s in enumerate(suggestions):
                with cols[i % 2]:
                    if st.button(s, key=f"sug_{i}", use_container_width=True):
                        st.session_state.ai_chat_history.append({"role": "user", "content": s})
                        with st.spinner("ReliefAI thinking..."):
                            response = chat_with_ai(s, [])
                        st.session_state.ai_chat_history.append({"role": "assistant", "content": response})
                        st.rerun()

        if prompt := st.chat_input("Ask ReliefAI anything..."):
            st.session_state.ai_chat_history.append({"role": "user", "content": prompt})
            with st.chat_message("user", avatar="👤"):
                st.markdown(prompt)
            with st.chat_message("assistant", avatar="🤖"):
                with st.spinner("Thinking..."):
                    history_so_far = [
                        {"role": m["role"], "content": m["content"]}
                        for m in st.session_state.ai_chat_history[:-1]
                    ]
                    response = chat_with_ai(prompt, history_so_far)
                st.markdown(response)
            st.session_state.ai_chat_history.append({"role": "assistant", "content": response})

        if st.session_state.ai_chat_history:
            if st.button("🗑️ Clear Chat"):
                st.session_state.ai_chat_history = []
                st.rerun()
