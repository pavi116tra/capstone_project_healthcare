"""
utils/tts.py
────────────
Text-to-Speech utility for FarmSense AI.
"""

import logging
import os
import tempfile
from pathlib import Path
from gtts import gTTS

logger = logging.getLogger(__name__)

def generate_farming_audio(
    planner_result: dict,
    debate_result: dict, 
    crop: str,
    district: str,
    language: str = "English"
) -> str:
    """
    Generates a SHORT, clear audio advisory in Q&A format.
    Maximum 60 seconds. Farmers want quick answers, not essays.
    
    Format:
    "FarmSense advisory for [crop] in [district].
    Question 1: Should I apply fertilizer?
    Answer: No. Heavy rain expected in 48 hours. 
    Wait 3 days, then apply Urea, 50 kilograms per acre.
    
    Question 2: Is my crop healthy?
    Answer: Rice Blast detected. Moderate severity.
    Apply Tricyclazole at 0.6 grams per litre today. Urgent.
    
    Question 3: Should I sell now?
    Answer: Hold. Price is rising. Current rate Rs 2350 per quintal.
    Wait for better price next week.
    
    Key action: You can save Rs 18,400 by acting within 48 hours.
    That's your FarmSense advisory. Good luck."
    """
    
    # Extract key data
    results = planner_result.get("results", {})
    weather = results.get("get_weather", {})
    disease = results.get("detect_disease", {})
    market = results.get("get_market_price", {})
    soil = results.get("get_soil_advice", {})
    impact = results.get("calculate_impact", {})
    
    rain = weather.get("rain_48h", 0)
    disease_name = disease.get("disease_detected", "None")
    has_disease = disease_name not in ("None", "No disease", "", None)
    market_rec = market.get("recommendation", "HOLD")
    price = market.get("current_price", 0)
    fertilizer = soil.get("recommendation", "")
    saving = impact.get("per_acre_benefit", 0)
    headline = impact.get("headline", "")
    
    # Build Q&A audio script
    lines = []
    lines.append(f"FarmSense advisory for {crop} in {district}.")
    lines.append("")
    
    # Q1: Fertilizer
    lines.append("Question 1. Should I apply fertilizer?")
    if rain > 30:
        lines.append(
            f"Answer. No. Heavy rain of {int(rain)} millimetres expected in 48 hours. "
            f"Wait 3 days to avoid washoff. "
        )
        if fertilizer:
            # Extract key info from fertilizer text
            lines.append(f"Then apply as advised: {fertilizer[:80]}.")
    else:
        lines.append(f"Answer. Yes. Conditions are suitable. {fertilizer[:80]}.")
    lines.append("")
    
    # Q2: Disease (only if detected)
    if has_disease:
        severity = disease.get("severity", "moderate")
        treatment = disease.get("treatment", "")
        lines.append(f"Question 2. Is my crop healthy?")
        lines.append(
            f"Answer. No. {disease_name} detected. Severity is {severity}. "
            f"This is urgent. {treatment[:100]}."
        )
        lines.append("")
    
    # Q3: Market
    q_num = 3 if has_disease else 2
    lines.append(f"Question {q_num}. Should I sell my crop now?")
    trend = market.get("trend", "stable")
    if market_rec == "HOLD":
        lines.append(
            f"Answer. Hold. Price is {trend}. "
            f"Current rate is Rs {int(price)} per quintal. "
            f"Wait for better price."
        )
    else:
        lines.append(
            f"Answer. Sell now. Price is {trend}. "
            f"Current rate is Rs {int(price)} per quintal."
        )
    lines.append("")
    
    # Financial impact
    if saving > 0:
        lines.append(
            f"Key action. {headline}. "
            f"That is Rs {int(saving)} per acre saved by following this advice."
        )
        lines.append("")
    
    lines.append("That is your FarmSense advisory. Act quickly and good luck.")
    
    # Join and clean script
    script = " ".join(lines)
    # Remove special characters that sound bad in TTS
    script = script.replace("**", "").replace("#", "").replace("*", "")
    
    # Generate audio
    output_path = os.path.join(tempfile.gettempdir(), "farmsense_advice.mp3")
    
    try:
        if language == "Tamil":
            # Translate to Tamil first
            script_tamil = _translate_to_tamil(script)
            tts = gTTS(text=script_tamil, lang='ta', slow=False)
        else:
            tts = gTTS(text=script, lang='en', slow=False)
        
        tts.save(output_path)
        print(f"[TTS] Audio generated: {len(script)} chars → {output_path}")
        return output_path
    except Exception as e:
        print(f"[TTS] Error: {e}")
        return None


def _translate_to_tamil(text: str) -> str:
    """Translate English advisory to Tamil using Gemini."""
    try:
        from utils.llm_router import call_llm
        result = call_llm(
            prompt=f"Translate this farming advisory to simple Tamil. "
                   f"Use words a rural farmer in Tamil Nadu understands. "
                   f"Keep numbers in digits. Do not translate crop names or "
                   f"chemical names like Tricyclazole or Urea.\n\nText: {text}",
            max_tokens=500
        )
        return result["text"] if result["success"] else text
    except:
        return text
