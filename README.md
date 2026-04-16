# 🚌 Relief Valve — Dynamic Commuter Load-Balancing System

> **Hackathon Prototype** | AI-Powered Transit Relief Platform for Tier 2/3 Indian Cities

---

## 🚀 Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your Anthropic API Key
The app calls Claude AI for demand prediction, cluster optimization, and the chat assistant.

**Option A — Environment variable (recommended):**
```bash
export ANTHROPIC_API_KEY=your_key_here
streamlit run app.py
```

**Option B — Streamlit secrets:**
Create `.streamlit/secrets.toml`:
```toml
ANTHROPIC_API_KEY = "your_key_here"
```

> ⚠️ The app works without a key, but AI features will show an error message. All UI, mock data, and non-AI features work fully without it.

### 3. Run the app
```bash
streamlit run app.py
```

---

## 📁 Project Structure

```
relief_valve/
├── app.py                  # Main entry + navigation
├── requirements.txt
├── pages/
│   ├── dashboard.py        # Live ops dashboard (map, KPIs, spikes)
│   ├── commuter.py         # Report bus status, book shuttle, QR token
│   ├── driver.py           # Driver portal, spike alerts, earnings, safety
│   ├── ai_predictor.py     # AI demand predictor, cluster optimizer, chat
│   ├── analytics.py        # Charts, PPP report generator
│   └── admin.py            # Admin panel (drivers, spikes, config)
└── utils/
    ├── state.py            # Session state, mock data
    └── ai_utils.py         # All Claude API calls
```

---

## 🧠 AI Features (Claude Sonnet)

| Feature | Description |
|---|---|
| **Demand Predictor** | Predicts spike probability using stop, time, weather, day type |
| **Cluster Optimizer** | Assigns passengers to vehicles by destination clustering |
| **PPP Report Generator** | Creates government advisory memos from platform data |
| **Driver Safety AI** | Assesses driver profile and recommends tier |
| **ReliefAI Chat** | Multi-turn assistant for all platform questions |

---

## ✅ Hackathon Features Implemented

- [x] Crowdsourced bus-full / delayed reporting with 5-report spike trigger
- [x] Virtual shuttle display with real-time seat availability
- [x] QR-code based boarding token generation
- [x] Driver portal with tier system (Bronze → Silver → Gold)
- [x] AI demand prediction (pre-warming fleet before spike)
- [x] Smart destination clustering algorithm (via Claude)
- [x] Family live tracking link
- [x] SOS emergency button
- [x] PPP data analytics + AI government memo
- [x] Admin panel with manual spike triggering
- [x] Fare cap enforcement (1.2x bus rate = ₹18 max)
- [x] No surge pricing rule enforced in UI
- [x] Aadhaar verification gate for drivers

---

## 🏙️ Demo Data
Pre-loaded with Tiruchirappalli bus stops, 6 registered drivers, 2 active spikes, and 3 virtual shuttles.
