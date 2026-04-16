import streamlit as st
import copy
import math
import random

BUS_STOPS = [
    {"id": "BS001", "name": "Vadasery Bus Stand",   "lat": 8.1950, "lon": 77.4317, "order": 0},
    {"id": "BS002", "name": "Anna Bus Stand",       "lat": 8.1817, "lon": 77.4342, "order": 1},
    {"id": "BS007", "name": "Suchindram Temple",    "lat": 8.1550, "lon": 77.4830, "order": 2},
    {"id": "BS003", "name": "Kanyakumari Beach",    "lat": 8.0823, "lon": 77.5432, "order": 3},
    {"id": "BS004", "name": "Marthandam Junction",  "lat": 8.3039, "lon": 77.2233, "order": 4},
    {"id": "BS006", "name": "Thuckalay Depot",      "lat": 8.2458, "lon": 77.3156, "order": 5},
    {"id": "BS005", "name": "Colachel Port",        "lat": 8.1794, "lon": 77.2582, "order": 6},
]

def calculate_distance(lat1, lon1, lat2, lon2):
    """Haversine distance in km."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a1 = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a1), math.sqrt(1 - a1))
    return R * c

def simulate_live_movement():
    """Jitter and progress drivers slightly to simulate live GPS tracking."""
    if "drivers" in st.session_state:
        for d in st.session_state.drivers:
            if d.get("online"):
                d["lat"] += random.uniform(-0.0003, 0.0003)
                d["lon"] += random.uniform(-0.0003, 0.0003)

COMMON_DESTINATIONS = [
    "Vadasery", "Anna Stand", "Kanyakumari Beach",
    "Marthandam", "Colachel", "Thuckalay", "Suchindram",
    "Kottar", "Chunkankadai", "Kaliyakavilai",
]

DRIVERS = [
    {"id": "D001", "name": "Rajan Kumar",    "vehicle": "Van",  "seats": 7, "rating": 4.8, "tier": "Gold",   "phone": "98765-43210", "lat": 8.1960, "lon": 77.4330, "online": True,  "aadhaar": True},
    {"id": "D002", "name": "Murugan S",      "vehicle": "Van",  "seats": 6, "rating": 4.6, "tier": "Silver", "phone": "87654-32109", "lat": 8.1850, "lon": 77.4360, "online": True,  "aadhaar": True},
    {"id": "D003", "name": "Priya Lakshmi", "vehicle": "Auto", "seats": 3, "rating": 4.9, "tier": "Gold",   "phone": "76543-21098", "lat": 8.0850, "lon": 77.5450, "online": True,  "aadhaar": True},
    {"id": "D004", "name": "Selvam P",       "vehicle": "Van",  "seats": 8, "rating": 4.3, "tier": "Bronze", "phone": "65432-10987", "lat": 8.3050, "lon": 77.2250, "online": False, "aadhaar": True},
    {"id": "D005", "name": "Kavitha R",      "vehicle": "Car",  "seats": 4, "rating": 4.7, "tier": "Silver", "phone": "54321-09876", "lat": 8.2470, "lon": 77.3170, "online": True,  "aadhaar": True},
    {"id": "D006", "name": "Anand M",        "vehicle": "Bike", "seats": 1, "rating": 4.5, "tier": "Bronze", "phone": "43210-98765", "lat": 8.1800, "lon": 77.4320, "online": True,  "aadhaar": False},
]

SPIKE_STOPS = [
    {"stop": "Vadasery Bus Stand", "reports": 8, "time_ago": 3, "status": "ACTIVE",     "full_prob": 0.91},
    {"stop": "Anna Bus Stand",     "reports": 6, "time_ago": 7, "status": "DISPATCHED", "full_prob": 0.87},
]

VIRTUAL_SHUTTLES = [
    {"id": "SH001", "driver": "Rajan Kumar",   "vehicle": "Van KL09",   "destination": "IT Park",          "seats_total": 7, "seats_filled": 3, "males_count": 2, "females_count": 1, "fare": 18, "eta": 4, "status": "BOARDING"},
    {"id": "SH002", "driver": "Murugan S",     "vehicle": "Van TN45",   "destination": "Central Terminal", "seats_total": 6, "seats_filled": 6, "males_count": 5, "females_count": 1, "fare": 12, "eta": 2, "status": "FULL"},
    {"id": "SH003", "driver": "Priya Lakshmi","vehicle": "Auto TN67",  "destination": "Thillai Nagar",    "seats_total": 3, "seats_filled": 1, "males_count": 1, "females_count": 0, "fare": 15, "eta": 6, "status": "BOARDING"},
]


def init_session():
    simulate_live_movement()
    defaults = {
        "reports":         [],
        "spikes":          copy.deepcopy(SPIKE_STOPS),
        "shuttles":        copy.deepcopy(VIRTUAL_SHUTTLES),
        "drivers":         copy.deepcopy(DRIVERS),
        "user_token":      None,
        "user_boarded":    False,
        "ai_chat_history": [],
        "total_rides":     1247,
        "total_saved":     89430,
        "uptime_days":     14,
        "anthropic_api_key": "",
        "auth_screen": "login",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
