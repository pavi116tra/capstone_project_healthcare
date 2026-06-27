"""
agents/soil_agent.py
────────────────────
SoilAgent — provides soil quality assessment, seasonal sowing advice,
and NPK fertilizer recommendations using Gemini + crop/district data.
"""

import json
import logging
import re
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

_CROPS_PATH = Path(__file__).parent.parent / "data" / "crops.json"
_DISTRICTS_PATH = Path(__file__).parent.parent / "data" / "districts.json"
_DEMO_DATA_PATH = Path(__file__).parent.parent / "data" / "demo_data.json"

try:
    with open(_CROPS_PATH) as f:
        CROPS: dict = json.load(f)
except FileNotFoundError:
    CROPS = {}

try:
    with open(_DISTRICTS_PATH) as f:
        DISTRICTS: dict = json.load(f)
except FileNotFoundError:
    DISTRICTS = {}

REGION_SOIL_PROFILES = {
    "western": {"N": "medium", "P": "medium", "K": "high", "ph_range": "6.0-7.0", "organic_matter": "medium"},
    "coastal": {"N": "low", "P": "low", "K": "high", "ph_range": "6.5-7.5", "organic_matter": "low"},
    "southern": {"N": "low", "P": "medium", "K": "medium", "ph_range": "5.5-6.5", "organic_matter": "low"},
    "central": {"N": "medium", "P": "high", "K": "medium", "ph_range": "6.0-7.5", "organic_matter": "medium"},
    "delta": {"N": "high", "P": "medium", "K": "high", "ph_range": "6.5-7.0", "organic_matter": "high"},
    "northern": {"N": "medium", "P": "medium", "K": "medium", "ph_range": "6.5-7.5", "organic_matter": "medium"},
}


def _get_season_fit(crop: str) -> dict:
    crop_info = CROPS.get(crop, {})
    seasons = crop_info.get("season", ["year-round"])
    month = datetime.now().month

    season_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }

    def months_in_range(season_str: str) -> list:
        if season_str == "year-round":
            return list(range(1, 13))
        parts = season_str.split("-")
        if len(parts) == 2:
            start = season_map.get(parts[0][:3], 1)
            end = season_map.get(parts[1][:3], 12)
            if start <= end:
                return list(range(start, end + 1))
            else:
                return list(range(start, 13)) + list(range(1, end + 1))
        return []

    in_season = any(month in months_in_range(s) for s in seasons)

    if seasons == ["year-round"]:
        return {"in_season": True, "fit": "Excellent", "seasons": seasons}
    elif in_season:
        return {"in_season": True, "fit": "Excellent — peak season", "seasons": seasons}
    else:
        return {"in_season": False, "fit": "Off-season — consider waiting", "seasons": seasons}


def get_soil_advice(district: str, crop: str, weather: dict = None) -> dict:
    """
    Provide soil quality assessment and sowing/fertilizer recommendations.
    """
    district_key = district.strip().title()
    crop_info = CROPS.get(crop, {})
    district_info = DISTRICTS.get(district_key, {})
    region = district_info.get("region", "central")
    soil_profile = REGION_SOIL_PROFILES.get(region, REGION_SOIL_PROFILES["central"])

    season_data = _get_season_fit(crop)
    preferred_soil = crop_info.get("soil", "loam")
    water_need = crop_info.get("water", "medium")

    weather_context = ""
    if weather and isinstance(weather, dict):
        weather_context = f"""
Current weather in {district}:
- Temperature: {weather.get('temperature', 30)}°C
- Humidity: {weather.get('humidity', 70)}%
- Rain forecast (48h): {weather.get('rain_48h', 0)}mm
"""

    prompt = f"""You are an expert soil scientist and agronomist for Tamil Nadu, India.

Farmer Profile:
- District: {district_key} (region: {region})
- Crop: {crop}
- Preferred soil type for {crop}: {preferred_soil}
- Water requirement: {water_need}
- Season status: {season_data['fit']} | Growing seasons: {', '.join(season_data['seasons'])}
- Typical soil NPK for {region} region: N={soil_profile['N']}, P={soil_profile['P']}, K={soil_profile['K']}
- Typical soil pH: {soil_profile['ph_range']}
- Organic matter: {soil_profile['organic_matter']}
{weather_context}

Return ONLY valid JSON:
{{
  "district": "{district_key}",
  "crop": "{crop}",
  "npk_status": {{
    "N": "low/medium/high",
    "P": "low/medium/high",
    "K": "low/medium/high"
  }},
  "soil_moisture": "dry/adequate/waterlogged",
  "ph": 6.5,
  "ph_status": "optimal/acidic/alkaline",
  "season_fit": "{season_data['fit']}",
  "recommendation": "specific fertilizer recommendation in 2 sentences",
  "fertilizer_schedule": "when and what to apply",
  "irrigation_advice": "specific to current weather",
  "sowing_advice": "should they sow now or wait — be specific",
  "estimated_yield_impact": "what following this advice means for yield",
  "source": "gemini"
}}"""

    try:
        from utils.llm_router import call_llm
        res = call_llm(prompt=prompt)
        text = res["text"].strip()

        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        else:
            logger.warning("Soil agent: Gemini did not return valid JSON")
            return _fallback_soil(district_key, crop, soil_profile, season_data)

    except Exception as e:
        logger.error(f"Soil advice failed: {e}")
        try:
            with open(_DEMO_DATA_PATH) as f:
                demo = json.load(f)
            result = demo.get("soil_advice", {})
            if result:
                result["source"] = "demo"
                return result
        except Exception:
            pass
        return _fallback_soil(district_key, crop, soil_profile, season_data)


def _fallback_soil(district: str, crop: str, soil_profile: dict, season_data: dict) -> dict:
    return {
        "district": district,
        "crop": crop,
        "npk_status": {
            "N": soil_profile["N"],
            "P": soil_profile["P"],
            "K": soil_profile["K"],
        },
        "soil_moisture": "adequate",
        "ph": 6.5,
        "ph_status": "optimal",
        "season_fit": season_data["fit"],
        "recommendation": f"Apply balanced NPK fertilizer for {crop}. Soil N levels are {soil_profile['N']} — adjust accordingly.",
        "fertilizer_schedule": "Apply Urea 50kg/acre and SSP 25kg/acre before next irrigation.",
        "irrigation_advice": "Maintain adequate moisture without waterlogging.",
        "sowing_advice": "Proceed with sowing if soil moisture is adequate." if season_data["in_season"] else "Current season may not be optimal — consider crop calendar.",
        "estimated_yield_impact": "Following recommendations can improve yield by 10-20%.",
        "source": "fallback",
    }
