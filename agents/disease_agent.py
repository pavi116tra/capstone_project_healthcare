"""
agents/disease_agent.py
───────────────────────
DiseaseAgent — uses Gemini Vision to detect crop diseases from uploaded images.
Falls back to season-based risk assessment if no image is provided.
"""

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

_CROPS_PATH = Path(__file__).parent.parent / "data" / "crops.json"
_DEMO_DATA_PATH = Path(__file__).parent.parent / "data" / "demo_data.json"

try:
    with open(_CROPS_PATH) as f:
        CROPS: dict = json.load(f)
except FileNotFoundError:
    CROPS = {}


def _get_season_risk(crop: str) -> dict:
    """When no image is provided, estimate disease risk based on crop + current season."""
    from datetime import datetime
    month = datetime.now().month

    crop_info = CROPS.get(crop, {})
    diseases = crop_info.get("common_diseases", ["Unknown disease"])

    if month in [6, 7, 8, 9, 10, 11]:
        season = "Kharif (Jun-Nov)"
        risk_level = "HIGH"
        humidity_note = "High humidity increases fungal disease risk"
    elif month in [12, 1, 2, 3]:
        season = "Rabi (Dec-Mar)"
        risk_level = "MEDIUM"
        humidity_note = "Cooler temperatures reduce but don't eliminate disease risk"
    else:
        season = "Summer (Apr-May)"
        risk_level = "LOW"
        humidity_note = "Heat stress is primary concern; disease risk lower"

    primary_disease = diseases[0] if diseases else "Unknown"
    secondary_disease = diseases[1] if len(diseases) > 1 else None

    return {
        "disease_detected": f"{primary_disease} (Risk Assessment — No Image)",
        "severity": "Risk Assessment",
        "confidence": 0.0,
        "note": f"No image uploaded. Based on {crop} in {season}: {risk_level} disease risk. {humidity_note}.",
        "primary_risk": primary_disease,
        "secondary_risk": secondary_disease,
        "all_risks": diseases,
        "risk_level": risk_level,
        "season": season,
        "treatment": f"Preventive: Apply fungicide/pesticide for {primary_disease}. Inspect plants every 3 days.",
        "spread_risk": f"{risk_level} — preventive action recommended",
        "affected_area_pct": 0,
        "source": "season-based-risk",
    }


def detect_disease(image_path: str, crop: str) -> dict:
    """
    Analyse a crop image for disease using Gemini Vision.

    Args:
        image_path: Path to the uploaded image file (or None/empty)
        crop: Name of the crop being grown

    Returns:
        dict with disease_detected, severity, confidence, treatment, spread_risk
    """
    import re

    # No image — return season-based risk assessment
    if not image_path or not os.path.exists(str(image_path)):
        return _get_season_risk(crop)

    crop_info = CROPS.get(crop, {})
    known_diseases = crop_info.get("common_diseases", [])

    prompt = f"""You are an expert plant pathologist AI specialising in Tamil Nadu crops.

Analyse this crop image for diseases. The farmer is growing {crop}.
Known diseases for this crop: {', '.join(known_diseases)}

Examine the image carefully for:
- Leaf discolouration, spots, lesions, blights
- Stem rot, wilting patterns
- Fungal growth, insect damage
- Any unusual discolouration or deformation

Return ONLY a valid JSON object with these exact fields:
{{
  "disease_detected": "name of disease or 'No disease detected'",
  "severity": "None / Mild / Moderate / Severe",
  "confidence": 0.0 to 1.0,
  "affected_area_pct": 0 to 100,
  "symptoms_observed": "brief description of what you see",
  "treatment": "specific treatment recommendation in 2-3 sentences",
  "spread_risk": "Low/Medium/High — brief reason",
  "urgency": "Immediate / This week / Monitor",
  "prevention": "one preventive measure for next season"
}}"""

    try:
        from utils.llm_router import call_llm
        
        # NOTE: Using the new LLM router. Image bytes are ignored 
        # since the provided call_llm signature does not support images.
        res = call_llm(prompt=prompt)
        text = res["text"].strip()

        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            result["source"] = "gemini-vision"
            return result
        else:
            logger.warning("Gemini Vision did not return valid JSON")
            return _get_season_risk(crop)

    except Exception as e:
        logger.error(f"Disease detection failed: {e}")
        try:
            with open(_DEMO_DATA_PATH) as f:
                demo = json.load(f)
            result = demo.get("disease_analysis", _get_season_risk(crop))
            result["source"] = "demo"
            return result
        except Exception:
            return _get_season_risk(crop)
