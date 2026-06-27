# 🌾 FarmSense AI v2 — True Multi-Agent Farming Intelligence

> **A TRUE multi-agent AI system for Tamil Nadu farmers** powered by Google Gemini.  
> Agents reason, debate, vote — and deliver advice in Tamil or English.

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://python.org)
[![Gradio](https://img.shields.io/badge/Gradio-4.44+-orange)](https://gradio.app)
[![Gemini](https://img.shields.io/badge/Powered%20by-Google%20Gemini-green)](https://ai.google.dev)
[![License](https://img.shields.io/badge/License-MIT-purple)](LICENSE)

---

## 🏆 What Makes This a TRUE Multi-Agent System

Most "multi-agent" apps are just sequential pipelines. FarmSense is different:

| Feature | Pipeline Apps | FarmSense AI v2 |
|---------|--------------|-----------------|
| Routing | Fixed sequence | **Gemini ReAct loop decides dynamically** |
| Agent coordination | None | **Pub/Sub AgentBus** |
| Conflict handling | Ignored | **Explicit debate + voting** |
| Transparency | Black box | **Full Thought→Action→Observation trace** |
| Financial impact | Generic | **Rs per acre, every time** |

---

## 🤖 Agent Architecture

### Type A — Reasoning Agents (think, decide, debate)
| Agent | Role |
|-------|------|
| **PlannerAgent** | Brain — uses Gemini ReAct loop to decide which agents to call |
| **DebateAgent** | Surfaces conflicts between agents ("WeatherAgent vs SoilAgent — who wins?") |
| **ImpactAgent** | Calculates Rs financial impact of every recommendation |
| **AlertAgent** | 24/7 background guardian — pushes proactive WhatsApp alerts |

### Type B — Specialist Agents (real data)
| Agent | Data Source |
|-------|-------------|
| **WeatherAgent** | [Open-Meteo](https://open-meteo.com) — free, live, no API key |
| **DiseaseAgent** | Gemini Vision — upload a crop photo → instant diagnosis |
| **MarketAgent** | Gemini Search Grounding → live APMC mandi prices |
| **SoilAgent** | Gemini + Tamil Nadu regional soil database |

---

## 📁 Project Structure

```
farmsense/
├── app.py                    # Main Gradio UI (streaming, multi-tab)
├── agents/
│   ├── planner.py            # ReAct planning agent (brain)
│   ├── debate.py             # Debate + voting agent
│   ├── impact.py             # Financial impact in Rs
│   ├── alert_agent.py        # Proactive background monitor
│   ├── weather_agent.py      # Open-Meteo live weather
│   ├── disease_agent.py      # Gemini Vision disease detection
│   ├── market_agent.py       # Live mandi prices
│   └── soil_agent.py         # Soil + season advisor
├── core/
│   ├── react_loop.py         # ReAct loop engine (Thought→Act→Observe)
│   ├── agent_bus.py          # Pub/Sub message bus
│   └── memory.py             # Session memory store
├── data/
│   ├── districts.json        # 12 Tamil Nadu districts with lat/lng
│   ├── crops.json            # 8 crops with seasons and economics
│   └── demo_data.json        # Fallback data for demo mode
├── utils/
│   ├── stt.py                # Speech-to-text (Gemini audio)
│   ├── tts.py                # Text-to-speech (gTTS Tamil/English)
│   ├── formatter.py          # Markdown report builder
│   └── whatsapp.py           # WhatsApp via Twilio
├── requirements.txt
├── Dockerfile
└── .env.example
```

---

## 🚀 Quick Start

### 1. Clone and set up

```bash
git clone <your-repo>
cd farmsense

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp .env.example .env
# Edit .env and add your GOOGLE_API_KEY
```

Get your free Gemini API key at: https://aistudio.google.com/app/apikey

### 3. Run the app

```bash
python app.py
```

Open **http://localhost:7860** in your browser.

> **No API key?** The app runs in **DEMO MODE** automatically — pre-loaded sample data so you can see the full UI without any API calls.

---

## 🐳 Docker

```bash
# Build
docker build -t farmsense-ai .

# Run (with your API key)
docker run -p 7860:7860 -e GOOGLE_API_KEY=your_key_here farmsense-ai
```

---

## 🎬 Demo Walkthrough (60 seconds for judges)

1. **Open app** — admire the green premium dashboard
2. **Select**: Coimbatore → Rice → 2 acres
3. **Upload** a rice leaf image (showing disease spots)
4. **Click microphone** → say *"Is it safe to apply fertilizer this week?"*
5. **Click "Ask FarmSense AI"**
6. **Watch** the ReAct trace appear live:
   ```
   💭 Thought: User asked about fertilizer. Heavy rain risk — check weather first.
   ⚡ Action: WeatherAgent(district=Coimbatore)
   👁️ Observation: Temp 31°C, rain_48h=45mm...
   💭 Thought: 45mm rain will wash fertilizer. Check soil needs anyway.
   ⚡ Action: SoilAgent(district=Coimbatore, crop=Rice)
   ...
   ⚔️ CONFLICT: WeatherAgent says delay vs SoilAgent says apply now
   🏆 VERDICT: WeatherAgent wins — Rs 2,400 saved by waiting 3 days
   ```
7. **Show** the final report with **Rs 18,400 saving headline**
8. **Click** "Proactive Alerts" tab → see WhatsApp preview
9. **Switch** to Tamil → full Tamil report generated
10. **Done** — pure wow in 60 seconds ✅

---

## 🌐 Supported Districts

Coimbatore, Chennai, Madurai, Salem, Trichy, Tirunelveli, Erode, Thanjavur, Dindigul, Tiruppur, Vellore, Kanchipuram

## 🌿 Supported Crops

Rice, Sugarcane, Cotton, Banana, Turmeric, Groundnut, Maize, Tomato

---

## 📦 Key Dependencies

| Package | Purpose |
|---------|---------|
| `google-generativeai` | Gemini 1.5 Pro — reasoning, vision, search |
| `gradio` | Web UI with streaming |
| `httpx` | Open-Meteo weather API |
| `gTTS` | Tamil + English text-to-speech |
| `Pillow` | Image processing for disease detection |
| `twilio` | WhatsApp alerts (optional) |
| `python-dotenv` | Environment variable management |

---

## 🔧 Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `GOOGLE_API_KEY` | ✅ Yes | Gemini API key |
| `TWILIO_SID` | ❌ Optional | For real WhatsApp alerts |
| `TWILIO_TOKEN` | ❌ Optional | Twilio auth token |
| `TWILIO_FROM` | ❌ Optional | Default: Twilio sandbox number |

---

## 🎓 Course Concepts Demonstrated

This project explicitly implements the following technical concepts from the Kaggle Capstone:

### 1. Multi-Agent System (google-adk)
- The primary **PlannerAgent** is rebuilt from scratch using Google's `google-adk` library (`InMemorySessionService`, `LlmAgent`, `Runner`).
- Specialists are wrapped as proper ADK tool objects (`FunctionTool`).
- **File Location:** [agents/planner.py](file:///c:/Users/pavit/Documents/kaggle_capstone/farmsense/agents/planner.py)

### 2. MCP Server
- Exposes `get_market_price` as an MCP tool over stdio transport using `mcp.server.fastmcp.FastMCP`.
- The ADK agent connects dynamically as an MCP client via `McpToolset`.
- **Command to Run Server Independently:**
  ```bash
  python mcp_server.py
  ```
- **File Location:** [mcp_server.py](file:///c:/Users/pavit/Documents/kaggle_capstone/farmsense/mcp_server.py)

### 3. Security Features
- **Prompt Sanitization:** Escapes injection patterns and caps question lengths to 500 characters.
- **Log Masking:** Never logs phone numbers in plaintext; uses masking (`+91******3210`).
- **Rate Limiting:** Token-bucket limiter (5 requests capacity, refill rate 1 token / 12 seconds per IP) protects the analysis endpoint.
- **Exclusion:** Configured `.env` exclusion in `.gitignore`.
- **File Location:** [utils/security.py](file:///c:/Users/pavit/Documents/kaggle_capstone/farmsense/utils/security.py)

### 4. Agent Skills / CLI
- Exposes all multi-agent reasoning, tool execution, and debate outputs outside the UI via a scriptable CLI.
- **Command to Run CLI:**
  ```bash
  python -m farmsense.cli ask --district Coimbatore --crop Rice --question "Should I apply fertilizer this week?"
  ```
- **File Location:** [cli.py](file:///c:/Users/pavit/Documents/kaggle_capstone/farmsense/cli.py)

## 🤝 Acknowledgements

- **Google Gemini** — multimodal AI backbone
- **Open-Meteo** — free live weather API
- **Tamil Nadu APMC** — market price data
- **gTTS** — Tamil voice synthesis
- **Gradio** — beautiful ML UI framework

---

*Built for Kaggle Capstone | FarmSense AI v2 — Protecting Tamil Nadu farmers with true multi-agent intelligence*
