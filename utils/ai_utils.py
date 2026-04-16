import requests
import json
import streamlit as st

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-sonnet-4-5"

SYSTEM_PROMPT = """You are ReliefAI, the intelligent core of the Relief Valve transit system — a real-time public transit relief platform for Tier 2/3 Indian cities (currently deployed in Tiruchirappalli, Tamil Nadu).

Your roles:
1. **Demand Predictor**: Analyze bus stop data, weather, time, historical patterns to predict demand spikes.
2. **Fleet Optimizer**: Suggest optimal vehicle-passenger cluster assignments.
3. **City Transit Advisor**: Answer questions about the platform, transit planning, driver earnings, safety protocols.
4. **Data Analyst**: Interpret usage patterns and give PPP insights for government reporting.

Key platform rules:
- Fare cap = 1.2x of government bus rate (base ₹15, max ₹18)
- Demand spike = 5+ reports within 3 min at same GPS zone
- Driver tiers: Bronze (<20 spike rides), Silver (20-50), Gold (50+)
- Safety: Aadhaar verification mandatory; panic SOS available
- No surge pricing allowed

Respond concisely. For predictions, include a confidence score (0-100%) and reasoning. Use ₹ for fares."""


def get_api_key() -> str:
    return st.session_state.get("anthropic_api_key", "")


def call_claude(messages: list, system: str = SYSTEM_PROMPT, max_tokens: int = 1000) -> str:
    api_key = get_api_key()
    if not api_key:
        return "⚠️ No API key set. Please enter your Anthropic API key in the sidebar under ⚙️ API Settings."

    try:
        response = requests.post(
            ANTHROPIC_API_URL,
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": MODEL,
                "max_tokens": max_tokens,
                "system": system,
                "messages": messages,
            },
            timeout=45,
        )
        data = response.json()
        if "content" in data and data["content"]:
            return data["content"][0].get("text", "No response from AI.")
        elif "error" in data:
            err = data["error"]
            if err.get("type") == "authentication_error":
                return "⚠️ Invalid API key. Please check your Anthropic API key in the sidebar."
            return f"⚠️ API Error: {err.get('message', 'Unknown error')}"
        return "⚠️ Unexpected response format."
    except requests.exceptions.Timeout:
        return "⚠️ Request timed out. Please try again."
    except Exception as e:
        return f"⚠️ Error: {str(e)}"


def predict_demand(stop_name, time_str, weather, day_type, current_reports) -> str:
    prompt = f"""Analyze this bus stop situation and predict demand:

Bus Stop: {stop_name}
Current Time: {time_str}
Weather: {weather}
Day Type: {day_type}
Current Crowd Reports (last 10 min): {current_reports}

Provide:
1. Spike Probability (0-100%)
2. Expected demand in next 30 min (number of stranded commuters)
3. Recommended fleet deployment (how many vehicles, what type)
4. Pre-warming recommendation
5. Confidence level and key reasoning

Keep response under 250 words. Use ₹ for cost references."""
    return call_claude([{"role": "user", "content": prompt}])


def cluster_destinations(destinations: list, available_vehicles: list) -> str:
    dest_summary = ", ".join([f"{d['destination']} ({d['count']} pax)" for d in destinations])
    vehicles_summary = ", ".join([f"{v['type']} ({v['seats']} seats)" for v in available_vehicles])
    prompt = f"""Optimize shuttle assignment for a demand spike:

Stranded passengers by destination:
{dest_summary}

Available vehicles:
{vehicles_summary}

Rules: 
1. Minimize detours.
2. Maximize fill rate (80%+).
3. Fare <= ₹18/head.
4. **Safety & Comfort**: Prioritize grouping female passengers together. Avoid solo female seating with 4+ males if another vehicle has female passengers.
5. If 1 Female + 4 Males is the only option for a 5-seat vehicle, recommend 'Front Seat Allocation' for the female passenger.

Output: 1) Shuttle groups, 2) Fare per head, 3) Fill efficiency %, 4) Safety & Seating recommendations."""
    return call_claude([{"role": "user", "content": prompt}])


def analyze_ppp_data(stop_data: dict) -> str:
    prompt = f"""Generate a PPP advisory report for city transit authorities:

{json.dumps(stop_data, indent=2)}

Provide: top overcrowded stops, peak hour analysis, underserved commuters count, recommended bus frequency improvements, economic impact.
Write as a formal advisory memo to the City Transport Department using ₹."""
    return call_claude([{"role": "user", "content": prompt}])


def chat_with_ai(user_message: str, history: list) -> str:
    messages = history + [{"role": "user", "content": user_message}]
    return call_claude(messages, max_tokens=1200)


def verify_driver_safety(driver_info: dict) -> str:
    prompt = f"""Evaluate this driver's safety profile for Relief Valve platform:

{json.dumps(driver_info, indent=2)}

Rate on: 1) Verification completeness, 2) Behavioral reliability, 3) Community trust score, 4) Recommended tier, 5) Any flags.
Output a safety card under 200 words."""
    return call_claude([{"role": "user", "content": prompt}])
