"""
agents/impact.py
────────────────
ImpactAgent — calculates the financial impact (in Indian Rupees) of following
vs. ignoring farming recommendations. The "wow factor" agent.
"""

import json
import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

_CROPS_PATH = Path(__file__).parent.parent / "data" / "crops.json"
_DEMO_DATA_PATH = Path(__file__).parent.parent / "data" / "demo_data.json"

try:
    with open(_CROPS_PATH) as f:
        CROPS: dict = json.load(f)
except FileNotFoundError:
    CROPS = {}


def calculate_impact(
    recommendation: str,
    crop: str,
    acres: float = 1.0,
    market_price: float = None,
    disease_severity: str = "None",
) -> dict:
    """
    Calculate the financial impact (Rs) of following vs. ignoring a recommendation.
    """
    crop_info = CROPS.get(crop, {})
    avg_yield = crop_info.get("avg_yield_per_acre", 1000)
    base_price = crop_info.get("avg_price_per_quintal", 2000)
    effective_price = market_price if market_price and market_price > 0 else base_price
    yield_quintals = avg_yield / 100

    prompt = f"""You are an agricultural economist specialising in Tamil Nadu farming economics.

Farmer's situation:
- Crop: {crop}
- Farm size: {acres} acres
- Current market price: Rs {effective_price} per quintal
- Average yield for {crop}: {avg_yield} kg per acre ({yield_quintals:.1f} quintals/acre)
- Disease detected: {disease_severity} severity
- Recommendation given: "{recommendation}"

Calculate the FINANCIAL IMPACT in Indian Rupees (Rs):

Disease severity impacts: None=0%, Mild=10-20%, Moderate=30-50%, Severe=60-80% yield loss

Return ONLY a valid JSON object:
{{
  "revenue_if_followed": <total revenue in Rs for {acres} acres as integer>,
  "loss_if_ignored": <estimated loss in Rs for {acres} acres as integer>,
  "net_benefit": <net financial benefit in Rs as integer>,
  "per_acre_benefit": <benefit per acre in Rs as integer>,
  "cost_of_treatment": <estimated treatment cost in Rs as integer>,
  "roi_percent": <return on investment as integer>,
  "headline": "Save Rs X by acting now" or "Gain Rs X with this advice",
  "payback": "when farmer will see the benefit",
  "confidence": "High/Medium/Low"
}}"""

    try:
        from utils.llm_router import call_llm
        res = call_llm(prompt=prompt)
        text = res["text"].strip()

        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            result["source"] = "gemini"
            result["crop"] = crop
            result["acres"] = acres
            return result
        else:
            logger.warning("Impact agent: no valid JSON in response")
            return _compute_fallback_impact(crop, acres, effective_price, disease_severity)

    except Exception as e:
        logger.error(f"Impact calculation failed: {e}")
        try:
            with open(_DEMO_DATA_PATH) as f:
                demo = json.load(f)
            result = demo.get("impact_data", {})
            if result:
                result["source"] = "demo"
                return result
        except Exception:
            pass
        return _compute_fallback_impact(crop, acres, effective_price, disease_severity)


def _compute_fallback_impact(
    crop: str, acres: float, price: float, disease_severity: str
) -> dict:
    crop_info = CROPS.get(crop, {})
    avg_yield = crop_info.get("avg_yield_per_acre", 1000)
    yield_quintals_per_acre = avg_yield / 100

    loss_factors = {"None": 0.05, "Mild": 0.15, "Moderate": 0.40, "Severe": 0.65}
    loss_factor = loss_factors.get(disease_severity, 0.10)

    base_revenue = yield_quintals_per_acre * price * acres
    revenue_if_followed = base_revenue * 1.08
    loss_if_ignored = base_revenue * loss_factor

    net_benefit = round(revenue_if_followed - (base_revenue - loss_if_ignored))
    per_acre = round(net_benefit / acres) if acres > 0 else net_benefit

    return {
        "revenue_if_followed": round(revenue_if_followed),
        "loss_if_ignored": round(loss_if_ignored),
        "net_benefit": net_benefit,
        "per_acre_benefit": per_acre,
        "cost_of_treatment": round(acres * 800),
        "roi_percent": round((net_benefit / max(acres * 800, 1)) * 100),
        "headline": f"Save Rs {per_acre:,} per acre by following this advice",
        "payback": "Benefit realized at current harvest",
        "confidence": "Medium",
        "source": "computed",
        "crop": crop,
        "acres": acres,
    }
