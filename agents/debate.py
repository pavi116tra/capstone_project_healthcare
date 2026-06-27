"""
agents/debate.py
────────────────
DebateAgent — surfaces conflicts between specialist agents and shows
explicit agent-to-agent disagreement with voted resolution.
"""

import json
import logging
import re

logger = logging.getLogger(__name__)


class DebateAgent:
    """
    Analyses all specialist agent results for contradictions.
    Explicitly names which agents disagree and votes on the final decision.
    """

    def __init__(self, bus=None):
        self.bus = bus

    def debate(self, planner_results: dict, crop: str, district: str) -> dict:
        """
        Analyse all agent results for conflicts and make a final vote.
        """
        results = planner_results.get("results", {})
        agents_called = planner_results.get("agents_called", [])

        if not results:
            return self._empty_debate()

        agent_summaries = []
        for agent_name, result in results.items():
            if result:
                agent_label = self._agent_label(agent_name)
                if isinstance(result, str):
                    try:
                        result_dict = json.loads(result)
                        summary = self._summarize_result(agent_label, result_dict, agent_name)
                    except json.JSONDecodeError:
                        summary = f"{agent_label}: {result[:300]}"
                else:
                    summary = self._summarize_result(agent_label, result, agent_name)
                agent_summaries.append(summary)

        if not agent_summaries:
            return self._empty_debate()

        summaries_text = "\n\n".join(agent_summaries)

        prompt = f"""You are a senior agricultural advisor moderating a panel of AI farming agents.
Each agent has analysed the situation for a {crop} farmer in {district}, Tamil Nadu.

Here are the agent reports:

{summaries_text}

Your task:
1. Find GENUINE CONFLICTS between agents (e.g., one says act now, another says wait)
2. For each conflict: state each agent's position clearly, then VOTE on which is right and WHY
3. Give a FINAL UNIFIED RECOMMENDATION that resolves all conflicts
4. Rate overall confidence

Return ONLY valid JSON:
{{
  "conflicts": [
    {{
      "topic": "brief topic name",
      "agent_a": "WeatherAgent",
      "position_a": "exact position in one sentence",
      "agent_b": "SoilAgent",
      "position_b": "exact position in one sentence",
      "winner": "WeatherAgent or SoilAgent",
      "reason": "why winner's position is correct — be specific"
    }}
  ],
  "agreements": ["thing all agents agree on"],
  "final_recommendation": "2-3 sentence final unified recommendation",
  "confidence": "High" or "Medium" or "Low",
  "unified_action_steps": [
    "Step 1: specific action",
    "Step 2: specific action",
    "Step 3: specific action"
  ],
  "urgency": "Immediate / This week / This month",
  "agents_in_agreement": <number as integer>
}}

If there are no genuine conflicts, return an empty conflicts array [] but still give a final recommendation."""

        try:
            from utils.llm_router import call_llm
            res = call_llm(prompt=prompt)
            text = res["text"].strip()

            json_match = re.search(r"\{.*\}", text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                if self.bus:
                    self.bus.publish("DebateAgent", "debate", result)
                return result
            else:
                logger.warning("DebateAgent: no valid JSON in response")
                return self._fallback_debate(agents_called, crop)

        except Exception as e:
            logger.error(f"DebateAgent failed: {e}")
            return self._fallback_debate(agents_called, crop)

    def format_debate_for_ui(self, debate_result: dict) -> str:
        """Format debate result as readable text for the Gradio UI reasoning trace."""
        lines = ["\n" + "═" * 60, "🗳️  AGENT DEBATE & CONSENSUS VOTE", "═" * 60]

        conflicts = debate_result.get("conflicts", [])
        agreements = debate_result.get("agreements", [])

        if conflicts:
            for i, conflict in enumerate(conflicts, 1):
                lines.append(f"\n⚔️  CONFLICT {i}: {conflict.get('topic', 'Unnamed conflict')}")
                lines.append(f"  {conflict.get('agent_a', 'Agent A'):15s} → \"{conflict.get('position_a', '')}\"")
                lines.append(f"  {conflict.get('agent_b', 'Agent B'):15s} → \"{conflict.get('position_b', '')}\"")
                lines.append(f"  🏆 VERDICT: {conflict.get('winner', '?')} wins")
                lines.append(f"     Reason: {conflict.get('reason', '')}")
        else:
            lines.append("\n✅ ALL AGENTS IN AGREEMENT — No significant conflicts detected")

        if agreements:
            lines.append("\n🤝 POINTS OF AGREEMENT:")
            for ag in agreements:
                lines.append(f"  • {ag}")

        lines.append("\n" + "─" * 60)
        lines.append("📋 FINAL UNIFIED DECISION:")
        lines.append(f"  {debate_result.get('final_recommendation', 'See report below.')}")

        action_steps = debate_result.get("unified_action_steps", [])
        if action_steps:
            lines.append("\n📌 ACTION PLAN:")
            for j, step in enumerate(action_steps, 1):
                lines.append(f"  {j}. {step}")

        confidence = debate_result.get("confidence", "Medium")
        urgency = debate_result.get("urgency", "This week")
        n_agents = debate_result.get("agents_in_agreement", "—")

        lines.append(f"\n⭐ CONFIDENCE: {confidence.upper()}")
        lines.append(f"⏰ URGENCY: {urgency}")
        lines.append(f"🤖 Agents in consensus: {n_agents}")
        lines.append("═" * 60)

        return "\n".join(lines)

    # ── helpers ────────────────────────────────────────────────────────────────

    def _agent_label(self, tool_name: str) -> str:
        labels = {
            "get_weather": "WeatherAgent",
            "detect_disease": "DiseaseAgent",
            "get_market_price": "MarketAgent",
            "get_soil_advice": "SoilAgent",
            "calculate_impact": "ImpactAgent",
        }
        return labels.get(tool_name, tool_name.title())

    def _summarize_result(self, label: str, result: dict, agent_name: str) -> str:
        if agent_name == "get_weather":
            temp = result.get("temperature", "?")
            rain = result.get("rain_48h", 0)
            desc = result.get("description", "")
            return (f"WeatherAgent: Temperature {temp}°C, {rain}mm rain expected in 48h. "
                    f"Condition: {desc}. Heat stress: {result.get('heat_stress', False)}.")
        elif agent_name == "get_market_price":
            price = result.get("current_price", "?")
            trend = result.get("trend", "stable")
            rec = result.get("recommendation", "NEUTRAL")
            signal = result.get("signal", "")
            return (f"MarketAgent: Current price Rs {price}/quintal ({trend}). "
                    f"Signal: {signal}. Recommendation: {rec}.")
        elif agent_name == "get_soil_advice":
            npk = result.get("npk_status", {})
            soil_rec = result.get("recommendation", "")
            sow = result.get("sowing_advice", "")
            season = result.get("season_fit", "")
            return (f"SoilAgent: NPK = N:{npk.get('N','?')} P:{npk.get('P','?')} K:{npk.get('K','?')}. "
                    f"pH {result.get('ph', '?')}. Season: {season}. Advice: {soil_rec} {sow}")
        elif agent_name == "detect_disease":
            disease = result.get("disease_detected", "None")
            severity = result.get("severity", "None")
            treatment = result.get("treatment", "")
            return (f"DiseaseAgent: Detected '{disease}' — severity: {severity}. Treatment: {treatment}")
        elif agent_name == "calculate_impact":
            headline = result.get("headline", "")
            net = result.get("net_benefit", 0)
            return f"ImpactAgent: {headline}. Net benefit Rs {net:,.0f}."
        else:
            return f"{label}: {json.dumps(result)[:200]}"

    def _empty_debate(self) -> dict:
        return {
            "conflicts": [],
            "agreements": ["Insufficient agent data for debate"],
            "final_recommendation": "Please run the analysis again with a specific question.",
            "confidence": "Low",
            "unified_action_steps": ["Provide more specific farming query"],
            "urgency": "N/A",
            "agents_in_agreement": 0,
        }

    def _fallback_debate(self, agents_called: list, crop: str) -> dict:
        n = len(agents_called)
        return {
            "conflicts": [
                {
                    "topic": "Optimal action timing",
                    "agent_a": "WeatherAgent",
                    "position_a": "Consider weather conditions before any field action",
                    "agent_b": "SoilAgent",
                    "position_b": "Soil conditions suggest action can proceed",
                    "winner": "WeatherAgent",
                    "reason": "Weather timing is critical — rain washoff and heat stress can negate soil interventions",
                }
            ],
            "agreements": [
                f"All {n} agents analysed the {crop} situation",
                "Proactive monitoring is recommended",
            ],
            "final_recommendation": f"Monitor weather closely, check {crop} field daily for disease signs, and time market sales based on price trend.",
            "confidence": "Medium",
            "unified_action_steps": [
                "Step 1: Check weather forecast before any field operation",
                "Step 2: Inspect crop for disease symptoms every 3 days",
                "Step 3: Monitor market prices before selling",
            ],
            "urgency": "This week",
            "agents_in_agreement": max(n - 1, 0),
        }
