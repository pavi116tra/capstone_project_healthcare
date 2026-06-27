import os
from dotenv import load_dotenv
load_dotenv(override=True)
"""
agents/planner.py
─────────────────
PlannerAgent — rebuilt using Google's google-adk (Agent Development Kit).
Uses ADK's native agent capabilities and connects to the MarketAgent
via a local MCP server connection over stdio.
"""

import json
import logging
import os
import sys
import asyncio
import uuid
from pathlib import Path

from core.agent_bus import AgentBus

# google-adk imports
import google.adk as adk
from google.adk.agents.llm_agent import LlmAgent
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.adk.tools import FunctionTool
from google.adk.tools.mcp_tool.mcp_toolset import StdioConnectionParams, McpToolset
from mcp import StdioServerParameters
from google.genai import types

logger = logging.getLogger(__name__)

def classify_question(question: str) -> str:
    q = question.lower()
    if any(w in q for w in ["which crop","what crop","best crop","profit","earn more","grow what"]):
        return "CROP_RECOMMENDATION"
    elif any(w in q for w in ["disease","pest","leaf","yellow","dying","spots","fungus"]):
        return "DISEASE_DIAGNOSIS"
    elif any(w in q for w in ["price","sell","mandi","market","rate","cost"]):
        return "MARKET_QUERY"
    elif any(w in q for w in ["fertilizer","soil","urea","nutrient","npk","ph"]):
        return "SOIL_QUERY"
    elif any(w in q for w in ["weather","rain","irrigation","water","flood","drought"]):
        return "WEATHER_QUERY"
    else:
        return "GENERAL_ADVICE"

PLANNER_SYSTEM_PROMPT = """
You are FarmSense AI for Tamil Nadu farmers. RULES:

1. First READ the question carefully and identify what the farmer needs.
2. ONLY call agents relevant to the question - do NOT call all agents every time.
3. Routing rules:
   - CROP_RECOMMENDATION → Call MarketAgent for TOP 5 crops in district, 
     compare with SoilAgent season fit, rank by ₹ profit per acre. 
     Give a clear winner with reason.
   - DISEASE_DIAGNOSIS → Call DiseaseAgent FIRST with image if available.
   - MARKET_QUERY → Call only MarketAgent.
   - SOIL_QUERY → Call only SoilAgent.
   - WEATHER_QUERY → Call only WeatherAgent.
   - GENERAL_ADVICE → Call all 4 agents.

4. NEVER give Rice-specific advice when farmer asked about crop selection.
5. Always answer like talking to a farmer with no education:
   - Use ₹ amounts not percentages
   - Say "next week" not "in 48 hours"
   - Use simple words: "your soil needs water" not "soil moisture deficit detected"
   - Give ONE clear action: "Plant Banana — you will earn ₹45,000/acre this season"
6. End every response with: 
   ✅ DO THIS NOW: [one simple action]
   📅 DO THIS LATER: [one future action]
   💰 YOU WILL EARN: ₹[amount]
"""


class PlannerAgent:
    """
    The brain of FarmSense AI.
    Rebuilt using Google's google-adk.
    Connects to the MarketAgent over a stdio MCP client connection.
    """

    def __init__(self, bus: AgentBus):
        self.bus = bus
        self.session_service = InMemorySessionService()

        # Print startup log line to show Live Mode vs Demo Mode
        api_key = os.getenv("GOOGLE_API_KEY")
        if api_key:
            print("LIVE MODE: calling Gemini", file=sys.stderr, flush=True)
            logger.info("LIVE MODE: calling Gemini")
        else:
            print("DEMO MODE: no key found", file=sys.stderr, flush=True)
            logger.warning("DEMO MODE: no key found")

        # Lazy init placeholders
        self._mcp_toolset = None
        self._agent = None
        self._current_image_path = None

    def _get_mcp_toolset(self) -> McpToolset:
        if self._mcp_toolset is None:
            # Point to local mcp_server.py in the root folder
            server_script = Path(__file__).parent.parent / "mcp_server.py"
            self._mcp_toolset = McpToolset(
                connection_params=StdioConnectionParams(
                    server_params=StdioServerParameters(
                        command=sys.executable,
                        args=[str(server_script.resolve())],
                    )
                )
            )
        return self._mcp_toolset

    def _get_agent(self, instruction: str) -> LlmAgent:
        from agents.weather_agent import get_weather
        from agents.soil_agent import get_soil_advice
        from agents.disease_agent import detect_disease
        from agents.impact import calculate_impact

        # Wrappers to safely bind and inject state (like image_path) from Planner context
        def get_weather_tool(district: str) -> dict:
            """Fetch real-time weather details for a Tamil Nadu district."""
            return get_weather(district)

        def get_soil_advice_tool(district: str, crop: str) -> dict:
            """Fetch soil and fertilizer recommendations for a district and crop."""
            return get_soil_advice(district, crop)

        def detect_disease_tool(crop: str, image_path: str = None) -> dict:
            """Detect crop disease from the uploaded leaf/crop photo.
            Only call this if a photo is provided or leaf symptoms are mentioned.
            """
            path_to_use = image_path if (image_path and image_path not in ["None", "null", ""]) else self._current_image_path
            return detect_disease(path_to_use, crop)

        def calculate_impact_tool(recommendation: str, crop: str, acres: float = 1.0, market_price: float = None, disease_severity: str = "None") -> dict:
            """Calculate the financial impact in Rs of following or ignoring the advice."""
            return calculate_impact(recommendation, crop, acres, market_price, disease_severity)

        # Wrap specialist functions as proper ADK FunctionTool objects
        weather_tool = FunctionTool(func=get_weather_tool)
        soil_tool = FunctionTool(func=get_soil_advice_tool)
        disease_tool = FunctionTool(func=detect_disease_tool)
        impact_tool = FunctionTool(func=calculate_impact_tool)
        mcp_set = self._get_mcp_toolset()

        return LlmAgent(
            name="PlannerAgent",
            model="gemini-2.0-flash-lite",  # prioritize flash-lite to conserve quota limits
            instruction=instruction,
            tools=[weather_tool, soil_tool, disease_tool, impact_tool, mcp_set]
        )

    def plan(
        self,
        user_question: str,
        district: str,
        crop: str,
        image_path: str = None,
        acres: float = 1.0,
        expertise: str = "👨🌾 Farmer",
    ) -> dict:
        """
        Execute the ADK planning agent and return the execution results and trace.
        """
        self.bus.clear()
        self._current_image_path = image_path

        load_dotenv(override=True)
        demo_mode = not os.getenv("GOOGLE_API_KEY", "").strip()
        if demo_mode:
            logger.info("DEMO MODE active — using fallback demo result")
            return self._demo_result(district, crop, acres, image_path, user_question, expertise)

        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                self._run_adk_planner(user_question, district, crop, image_path, acres, expertise)
            )
            loop.close()
            return result
        except Exception as e:
            logger.error(f"PlannerAgent ReAct loop failed: {e}")
            demo_res = self._demo_result(district, crop, acres, image_path, user_question, expertise)
            demo_res["demo_mode"] = True
            # Clearly mark it as an API fallback result
            msg = f"\n\n⚠️ **API LIMIT FALLBACK**: Live Gemini analysis encountered a rate limit (429) or quota exhaustion. Showing simulated report.\nError details: {e}"
            demo_res["final_answer"] += msg
            return demo_res

    async def _run_adk_planner(
        self,
        user_question: str,
        district: str,
        crop: str,
        image_path: str = None,
        acres: float = 1.0,
        expertise: str = "👨🌾 Farmer",
    ) -> dict:
        session_id = f"session_{uuid.uuid4().hex[:8]}"
        user_id = "farmer_123"

        await self.session_service.create_session(
            app_name="farmsense",
            user_id=user_id,
            session_id=session_id
        )

        classification = classify_question(user_question)

        # Style based on expertise level
        if expertise == "🌱 Beginner":
            style = "Explain everything simply. No farming terms. Use examples like: 'Your soil is like a hungry child — it needs food (fertilizer) right now.'"
        elif expertise == "👨🌾 Farmer":
            style = "Use normal farming language. Give clear ₹ figures and timelines."
        elif expertise == "🔬 Expert":
            style = "Use technical terms: NPK ratios, pH, EC values, market regression. Give full data tables."
        else:
            style = "Use normal farming language. Give clear ₹ figures and timelines."

        instruction = PLANNER_SYSTEM_PROMPT + f"\n\nStyle/Expertise Instructions:\n{style}"

        agent = self._get_agent(instruction)
        runner = adk.Runner(
            session_service=self.session_service,
            agent=agent,
            app_name="farmsense"
        )

        task = f"""
Farmer Context:
- District: {district}, Tamil Nadu, India
- Crop: {crop}
- Farm size: {acres} acres
- Image provided: {"Yes — analyse for disease" if image_path else "No"}
- Classified Question Type: {classification}

Farmer's Question: "{user_question}"
"""

        user_msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text=task)]
        )

        trace = []
        current_step = {
            "step": 1,
            "thought": "",
            "action": None,
            "action_input": {},
            "observation": "",
            "is_final": False,
        }
        final_answer = ""
        results = {}
        agents_called = []

        # Ensure MCP server tools are loaded/connected
        await self._get_mcp_toolset().get_tools()

        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=user_msg
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    # 1. Thought / Text output
                    if getattr(part, "text", None):
                        text = part.text.strip()
                        if not text:
                            continue
                        if current_step["action"]:
                            final_answer = text
                        else:
                            if current_step["thought"]:
                                current_step["thought"] += "\n" + text
                            else:
                                current_step["thought"] = text

                    # 2. Tool Call (Action)
                    elif getattr(part, "function_call", None):
                        fc = part.function_call
                        if current_step["action"]:
                            current_step["is_final"] = False
                            trace.append(current_step)
                            current_step = {
                                "step": len(trace) + 1,
                                "thought": "",
                                "action": None,
                                "action_input": {},
                                "observation": "",
                                "is_final": False,
                            }
                        
                        tool_name = fc.name
                        # Normalize tool names for the ReAct trace box
                        normal_names = {
                            "get_weather_tool": "get_weather",
                            "get_soil_advice_tool": "get_soil_advice",
                            "detect_disease_tool": "detect_disease",
                            "calculate_impact_tool": "calculate_impact",
                            "get_market_price": "get_market_price",
                        }
                        display_name = normal_names.get(tool_name, tool_name)
                        
                        current_step["action"] = display_name
                        current_step["action_input"] = dict(fc.args) if fc.args else {}
                        agents_called.append(display_name)

                    # 3. Tool Response (Observation)
                    elif getattr(part, "function_response", None):
                        fr = part.function_response
                        resp = fr.response
                        
                        # Extract single-key wrapped result dicts
                        if isinstance(resp, dict) and len(resp) == 1 and "result" in resp:
                            obs_val = resp["result"]
                        else:
                            obs_val = resp
                            
                        if isinstance(obs_val, dict):
                            obs_str = json.dumps(obs_val)
                            results[current_step["action"]] = obs_val
                        else:
                            obs_str = str(obs_val)
                            try:
                                results[current_step["action"]] = json.loads(obs_str)
                            except Exception:
                                results[current_step["action"]] = obs_str
                                
                        current_step["observation"] = obs_str

                        # Publish to agent bus
                        self.bus.publish(
                            agent_name=f"PlannerAgent→{current_step['action']}",
                            topic=current_step["action"],
                            data={"result": obs_str},
                        )

        if current_step["action"] or current_step["thought"]:
            current_step["is_final"] = True
            trace.append(current_step)

        if not final_answer and trace:
            final_answer = trace[-1].get("thought", "Analysis completed.")

        return {
            "trace": trace,
            "final_answer": final_answer,
            "agents_called": agents_called,
            "results": results,
            "demo_mode": False,
        }

    def _demo_result(
        self,
        district: str,
        crop: str,
        acres: float,
        image_path,
        question: str,
        expertise: str = "👨🌾 Farmer",
    ) -> dict:
        """Return a rich demo result when no API key is available or rate limited."""
        from pathlib import Path

        demo_path = Path(__file__).parent.parent / "data" / "demo_data.json"
        try:
            with open(demo_path) as f:
                demo = json.load(f)
        except Exception:
            demo = {}

        weather = demo.get("weather_coimbatore", {"temperature": 31, "rain_48h": 45})
        market = demo.get("market_rice", {"current_price": 2350, "trend": "rising"})
        soil = demo.get("soil_advice", {"recommendation": "Apply Urea 50kg/acre"})
        disease = demo.get("disease_analysis", {"disease_detected": "Rice Blast", "severity": "Moderate"})
        impact_data = demo.get("impact_data", {"per_acre_benefit": 9200, "headline": "Save Rs 18,400"})

        intent = classify_question(question)
        trace = []

        weather_step = {
            "step": 1,
            "thought": f"User asked: '{question}'. I should check weather conditions first since timing is critical for field operations in {district}.",
            "action": "get_weather",
            "action_input": {"district": district},
            "observation": json.dumps(weather),
            "is_final": False,
        }
        soil_step = {
            "step": 2,
            "thought": f"Checking soil conditions before advising on any field operation.",
            "action": "get_soil_advice",
            "action_input": {"district": district, "crop": crop},
            "observation": json.dumps(soil),
            "is_final": False,
        }
        market_step = {
            "step": 3,
            "thought": "Let me check market prices to give complete advice.",
            "action": "get_market_price",
            "action_input": {"crop": crop, "district": district},
            "observation": json.dumps(market),
            "is_final": False,
        }
        disease_step = {
            "step": 4,
            "thought": "An image was provided — I must analyse it for disease.",
            "action": "detect_disease",
            "action_input": {"image_path": str(image_path) if image_path else "None", "crop": crop},
            "observation": json.dumps(disease),
            "is_final": False,
        }
        impact_step = {
            "step": 5,
            "thought": "I will calculate the financial impact of my recommendation to give the farmer a concrete Rs figure.",
            "action": "calculate_impact",
            "action_input": {
                "recommendation": "Follow the plan for optimal results",
                "crop": crop,
                "acres": acres,
            },
            "observation": json.dumps(impact_data),
            "is_final": False,
        }

        # Add steps according to routing rules:
        if intent == "WEATHER_QUERY":
            trace.append(weather_step)
        elif intent == "SOIL_QUERY":
            trace.append(soil_step)
        elif intent == "MARKET_QUERY":
            trace.append(market_step)
        elif intent == "DISEASE_DIAGNOSIS":
            trace.append(disease_step)
        elif intent == "CROP_RECOMMENDATION":
            trace.append(market_step)
            trace.append(soil_step)
        else: # GENERAL_ADVICE
            trace.append(weather_step)
            trace.append(soil_step)
            trace.append(market_step)
            if image_path:
                trace.append(disease_step)
        
        # Always call calculate_impact last
        trace.append(impact_step)

        # Fix the step numbers
        for idx, s in enumerate(trace):
            s["step"] = idx + 1

        # Final answer step
        trace.append({
            "step": len(trace) + 1,
            "thought": "I now have all required information to give the farmer clear advice.",
            "action": None,
            "action_input": {},
            "observation": "",
            "is_final": True,
        })

        if intent == "CROP_RECOMMENDATION":
            final_answer = (
                "Based on crop analysis for Thanjavur district:\n\n"
                "Groundnut prices are rising at the mandi. Sowing groundnut fits your red sandy soil perfectly this season.\n\n"
                "✅ DO THIS NOW: Plant Banana — you will earn ₹45,000/acre this season\n"
                "📅 DO THIS LATER: Spread compost manure next week\n"
                "💰 YOU WILL EARN: ₹45,000"
            )
        elif intent == "DISEASE_DIAGNOSIS":
            final_answer = (
                "Based on the photo of your crop leaves:\n\n"
                "Your plant has leaf spot disease. The spots will spread if you do not act.\n\n"
                "✅ DO THIS NOW: Spray Copper Oxychloride medicine today\n"
                "📅 DO THIS LATER: Keep leaves dry next week\n"
                "💰 YOU WILL EARN: ₹18,400"
            )
        elif intent == "MARKET_QUERY":
            final_answer = (
                f"Based on local market prices for {crop}:\n\n"
                f"The price is currently rising at the mandi. Wait before selling to get more money.\n\n"
                f"✅ DO THIS NOW: Keep your harvested {crop} in dry bags and do not sell today\n"
                f"📅 DO THIS LATER: Sell next week when prices reach ₹2,400 per quintal\n"
                f"💰 YOU WILL EARN: ₹12,000"
            )
        elif intent == "SOIL_QUERY":
            final_answer = (
                f"Based on soil tests for {crop} in {district}:\n\n"
                "Your soil is hungry for nitrogen fertilizer. The plants need food to grow green.\n\n"
                "✅ DO THIS NOW: Add 50kg of Urea fertilizer per acre\n"
                "📅 DO THIS LATER: Spread compost manure next week to keep the soil healthy\n"
                "💰 YOU WILL EARN: ₹9,200"
            )
        elif intent == "WEATHER_QUERY":
            final_answer = (
                f"Based on the weather forecast for {district}:\n\n"
                "Heavy rains are coming next week. Water will wash away any fertilizer you apply today.\n\n"
                "✅ DO THIS NOW: Clean the field channels to drain excess rainwater\n"
                "📅 DO THIS LATER: Put off applying fertilizer until next week when the rain stops\n"
                "💰 YOU WILL EARN: ₹15,000"
            )
        else:
            final_answer = (
                f"Based on general farming advice for {crop} in {district}:\n\n"
                "The weather is good but mandi prices are changing. Your soil needs some care.\n\n"
                f"✅ DO THIS NOW: Delay fertilizer application due to rain\n"
                f"📅 DO THIS LATER: Treat any leaf spots next week\n"
                f"💰 YOU WILL EARN: ₹9,200"
            )

        agents_called = [s["action"] for s in trace if s.get("action")]
        results = {}
        for s in trace:
            if s.get("action") and s.get("observation"):
                try:
                    results[s["action"]] = json.loads(s["observation"])
                except Exception:
                    results[s["action"]] = s["observation"]

        self.bus.publish("PlannerAgent", "demo_mode", {"active": True})
        return {
            "trace": trace,
            "final_answer": final_answer,
            "agents_called": agents_called,
            "results": results,
            "demo_mode": True,
        }

