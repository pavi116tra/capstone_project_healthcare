"""
utils/formatter.py
──────────────────
Report formatter for FarmSense AI.
Generates rich markdown farming reports from planner + debate results.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

_CROPS_PATH = Path(__file__).parent.parent / "data" / "crops.json"

try:
    with open(_CROPS_PATH) as f:
        CROPS: dict = json.load(f)
except FileNotFoundError:
    CROPS = {}

SEVERITY_EMOJI = {
    "None": "✅",
    "Mild": "🟡",
    "Moderate": "🟠",
    "Severe": "🔴",
    "Risk Assessment": "⚠️",
}

TREND_EMOJI = {"rising": "📈", "falling": "📉", "stable": "➡️"}
CONFIDENCE_EMOJI = {"High": "⭐⭐⭐", "Medium": "⭐⭐", "Low": "⭐"}


def build_report(
    planner_result: dict,
    debate_result: dict,
    district: str,
    crop: str,
    language: str = "English",
) -> str:
    """
    Build a complete formatted markdown farming report.

    Args:
        planner_result: Output from PlannerAgent.plan()
        debate_result: Output from DebateAgent.debate()
        district: District name
        crop: Crop name
        language: "English" or "Tamil"

    Returns:
        Formatted markdown string
    """
    results = planner_result.get("results", {})
    agents_called = planner_result.get("agents_called", [])
    final_answer = planner_result.get("final_answer", "")

    now = datetime.now()
    timestamp = now.strftime("%d %B %Y, %I:%M %p")
    is_demo = planner_result.get("demo_mode", False)

    # Extract sub-results
    weather = _safe_parse(results.get("get_weather", {}))
    market = _safe_parse(results.get("get_market_price", {}))
    soil = _safe_parse(results.get("get_soil_advice", {}))
    disease = _safe_parse(results.get("detect_disease", {}))
    impact = _safe_parse(results.get("calculate_impact", {}))

    # Debate outcomes
    conflicts = debate_result.get("conflicts", [])
    unified_rec = debate_result.get("final_recommendation", "")
    confidence = debate_result.get("confidence", "Medium")
    action_steps = debate_result.get("unified_action_steps", [])
    urgency = debate_result.get("urgency", "This week")

    crop_info = CROPS.get(crop, {})
    n_agents = len([a for a in agents_called if a])

    lines = []

    # ── Header ────────────────────────────────────────────────────────────────
    lines.append(f"# 🌾 FarmSense AI Report")
    lines.append(f"**{district} District | {crop} | {timestamp}**")
    lines.append("")
    lines.append(f"**Agents deployed:** {n_agents} | **Confidence:** {confidence} {CONFIDENCE_EMOJI.get(confidence, '⭐⭐')} | **Urgency:** {urgency}")
    lines.append("")
    lines.append("---")

    # ── 1. Weather Intelligence ───────────────────────────────────────────────
    if weather:
        temp = weather.get("temperature", "?")
        rain = weather.get("rain_48h", 0)
        humidity = weather.get("humidity", "?")
        desc = weather.get("description", "Variable")
        heat = weather.get("heat_stress", False)
        rain_icon = "🌧️" if rain > 20 else "☀️" if rain == 0 else "🌦️"
        heat_warn = " ⚠️ **HEAT STRESS RISK**" if heat else ""

        lines.append("## 🌤️ Weather Intelligence")
        lines.append(f"| Parameter | Value | Status |")
        lines.append(f"|-----------|-------|--------|")
        lines.append(f"| Temperature | {temp}°C | {'🔥 High' if float(temp) > 35 else '✅ Normal'}{heat_warn} |")
        lines.append(f"| Humidity | {humidity}% | {'⚠️ High — disease risk' if float(humidity) > 80 else '✅ Normal'} |")
        lines.append(f"| Rain (48h) | {rain:.1f}mm | {rain_icon} {'Heavy rain coming' if rain > 40 else 'Light rain' if rain > 10 else 'Dry'} |")

        forecast = weather.get("forecast", [])
        if forecast:
            lines.append("")
            lines.append("**5-Day Forecast:**")
            for day in forecast[:5]:
                cond_icon = "🌧️" if day.get("rain_mm", 0) > 15 else "⛅" if day.get("rain_mm", 0) > 5 else "☀️"
                lines.append(f"  - **{day.get('day', '?')}**: {day.get('temp', '?')}°C, {day.get('rain_mm', 0)}mm {cond_icon} {day.get('condition', '')}")
        lines.append("")

    # ── 2. Market Intelligence ────────────────────────────────────────────────
    if market:
        price = market.get("current_price", 0)
        prev = market.get("prev_price", 0)
        trend = market.get("trend", "stable")
        trend_pct = market.get("trend_pct", 0)
        rec = market.get("recommendation", "NEUTRAL")
        mandi = market.get("mandi", f"{district} APMC")
        signal = market.get("signal", "")

        rec_colors = {"SELL": "🟢 **SELL NOW**", "HOLD": "🔵 **HOLD**", "NEUTRAL": "⚪ **NEUTRAL**",
                      "SELL NOW": "🟢 **SELL NOW**"}
        rec_display = rec_colors.get(rec, f"**{rec}**")

        lines.append("## 💹 Market Intelligence")
        lines.append(f"**Mandi:** {mandi}")
        lines.append("")
        lines.append(f"| Metric | Value |")
        lines.append(f"|--------|-------|")
        lines.append(f"| Current Price | **Rs {price:,}/quintal** |")
        lines.append(f"| Previous Price | Rs {prev:,}/quintal |")
        lines.append(f"| Price Trend | {TREND_EMOJI.get(trend, '➡️')} {trend.title()} ({trend_pct:.1f}%) |")
        lines.append(f"| Signal | {signal} |")
        lines.append(f"| **Recommendation** | {rec_display} |")
        lines.append("")

    # ── 3. Soil & Season Advice ───────────────────────────────────────────────
    if soil:
        npk = soil.get("npk_status", {})
        ph = soil.get("ph", 6.5)
        season_fit = soil.get("season_fit", "Unknown")
        soil_rec = soil.get("recommendation", "")
        fert_schedule = soil.get("fertilizer_schedule", "")
        sow_advice = soil.get("sowing_advice", "")

        def npk_icon(level):
            return "🔴 Low" if level == "low" else "🟡 Medium" if level == "medium" else "🟢 High"

        lines.append("## 🌱 Soil & Season Intelligence")
        lines.append(f"**Season Fit:** {season_fit}")
        lines.append("")
        lines.append(f"| Nutrient | Status |")
        lines.append(f"|----------|--------|")
        lines.append(f"| Nitrogen (N) | {npk_icon(npk.get('N', 'medium'))} |")
        lines.append(f"| Phosphorus (P) | {npk_icon(npk.get('P', 'medium'))} |")
        lines.append(f"| Potassium (K) | {npk_icon(npk.get('K', 'medium'))} |")
        lines.append(f"| Soil pH | {ph} |")
        lines.append("")
        if soil_rec:
            lines.append(f"**Fertilizer Advice:** {soil_rec}")
        if fert_schedule:
            lines.append(f"**Schedule:** {fert_schedule}")
        if sow_advice:
            lines.append(f"**Sowing:** {sow_advice}")
        lines.append("")

    # ── 4. Disease Intelligence ───────────────────────────────────────────────
    if disease:
        dis_name = disease.get("disease_detected", "None detected")
        severity = disease.get("severity", "None")
        confidence_d = disease.get("confidence", 0)
        affected = disease.get("affected_area_pct", 0)
        treatment = disease.get("treatment", "")
        spread = disease.get("spread_risk", "Low")
        urgency_d = disease.get("urgency", "Monitor")
        note = disease.get("note", "")

        sev_icon = SEVERITY_EMOJI.get(severity, "⚠️")

        lines.append("## 🔬 Disease Intelligence")
        lines.append(f"| Parameter | Value |")
        lines.append(f"|-----------|-------|")
        lines.append(f"| Disease | **{dis_name}** |")
        lines.append(f"| Severity | {sev_icon} {severity} |")
        if confidence_d > 0:
            lines.append(f"| AI Confidence | {confidence_d:.0%} |")
        if affected > 0:
            lines.append(f"| Affected Area | {affected:.0f}% of crop |")
        lines.append(f"| Spread Risk | {spread} |")
        lines.append(f"| Urgency | {urgency_d} |")
        lines.append("")
        if note:
            lines.append(f"> ℹ️ {note}")
        if treatment:
            lines.append(f"**Treatment:** {treatment}")
        lines.append("")

    # ── 5. Financial Impact ───────────────────────────────────────────────────
    if impact:
        headline = impact.get("headline", "")
        revenue_fol = impact.get("revenue_if_followed", 0)
        loss_ign = impact.get("loss_if_ignored", 0)
        net_benefit = impact.get("net_benefit", 0)
        per_acre = impact.get("per_acre_benefit", 0)
        payback = impact.get("payback", "At next harvest")
        roi = impact.get("roi_percent", 0)

        lines.append("## 💰 Financial Impact Analysis")
        if headline:
            lines.append(f"### 🎯 {headline}")
        lines.append("")
        lines.append(f"| Scenario | Amount |")
        lines.append(f"|----------|--------|")
        lines.append(f"| Revenue if advice followed | **Rs {revenue_fol:,.0f}** |")
        lines.append(f"| Loss if advice ignored | Rs {loss_ign:,.0f} |")
        lines.append(f"| **Net benefit** | **Rs {net_benefit:,.0f}** |")
        lines.append(f"| Per acre benefit | **Rs {per_acre:,.0f}/acre** |")
        if roi:
            lines.append(f"| ROI | {roi:.0f}% |")
        lines.append(f"| Payback | {payback} |")
        lines.append("")

    # ── 6. Final Recommendation ───────────────────────────────────────────────
    lines.append("---")
    lines.append("## ✅ What To Do This Week")
    lines.append(f"*Based on {n_agents}-agent consensus | Confidence: {confidence}*")
    lines.append("")

    if action_steps:
        for i, step in enumerate(action_steps, 1):
            lines.append(f"**{i}.** {step}")
        lines.append("")

    if unified_rec:
        lines.append(f"**Summary:** {unified_rec}")
    elif final_answer:
        lines.append(f"**Summary:** {final_answer}")

    lines.append("")

    # ── 7. Conflict Resolution ────────────────────────────────────────────────
    if conflicts:
        lines.append("---")
        lines.append("## ⚔️ Agent Debate Summary")
        for c in conflicts:
            lines.append(f"**{c.get('topic', 'Conflict')}:**")
            lines.append(f"- {c.get('agent_a', 'Agent A')}: *\"{c.get('position_a', '')}\"*")
            lines.append(f"- {c.get('agent_b', 'Agent B')}: *\"{c.get('position_b', '')}\"*")
            lines.append(f"- 🏆 **Winner:** {c.get('winner', '?')} — {c.get('reason', '')}")
            lines.append("")

    # ── 8. Footer ─────────────────────────────────────────────────────────────
    lines.append("---")
    lines.append("*FarmSense AI v2 — Powered by Google Gemini | Open-Meteo Weather | Tamil Nadu APMC*")
    lines.append(f"*Report generated: {timestamp} IST*")

    return "\n".join(lines)


def translate_to_tamil(report_md: str) -> str:
    """Translate the markdown report to Tamil using Gemini."""
    import os
    if not os.getenv("GOOGLE_API_KEY"):
        return report_md + "\n\n*[Tamil translation requires GOOGLE_API_KEY]*"

    prompt = f"""Translate this farming report from English to Tamil (தமிழ்).

Rules:
- Keep all numbers, Rs amounts, percentages, and table formatting exactly as-is
- Keep markdown formatting (##, **, |, etc.) exactly as-is
- Translate only the text content to Tamil
- Use simple, farmer-friendly Tamil words (avoid complex literary Tamil)
- Keep crop names, chemical names, and proper nouns in English

Report to translate:
{report_md}"""

    try:
        from utils.llm_router import call_llm
        res = call_llm(prompt=prompt)
        return res["text"].strip()
    except Exception as e:
        logger.error(f"Tamil translation failed: {e}")
        return report_md + "\n\n*[Tamil translation failed — showing English report]*"


def _safe_parse(value) -> dict:
    """Safely parse a value that may be a JSON string or dict."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return {}
    return {}
