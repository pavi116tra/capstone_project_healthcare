import os
import requests
from datetime import datetime
from dotenv import load_dotenv
load_dotenv(override=True)


def send_farming_solution_sms(
    phone: str,
    crop: str,
    district: str,
    planner_result: dict,
    debate_result: dict
) -> dict:
    """
    Sends the COMPLETE farming solution as SMS to farmer's phone.
    Not just an alert — the full actionable advice in plain text.
    Uses Fast2SMS Quick route — no DLT registration needed.
    """
    api_key = os.getenv("FAST2SMS_KEY", "").strip()
    
    # Clean phone number
    number = (
        phone.replace("+91", "")
             .replace(" ", "")
             .replace("-", "")
             .strip()
    )
    
    if len(number) != 10 or not number.isdigit():
        return {"status": "error", "reason": f"Invalid phone: {phone}"}
    
    # Extract key data from results
    results = planner_result.get("results", {})
    weather = results.get("get_weather", {})
    disease = results.get("detect_disease", {})
    market = results.get("get_market_price", {})
    soil = results.get("get_soil_advice", {})
    impact = results.get("calculate_impact", {})
    
    rain = weather.get("rain_48h", 0)
    disease_name = disease.get("disease_detected", "None")
    has_disease = disease_name not in ("None", "No disease", "", None)
    price = market.get("current_price", 0)
    saving = impact.get("per_acre_benefit", 0)
    action_steps = debate_result.get("unified_action_steps", [])
    
    # Build SMS message — clear, actionable, short
    today = datetime.now().strftime("%d %b %Y")
    
    lines = [
        f"FarmSense AI | {crop} | {district}",
        f"Date: {today}",
        f"---",
    ]
    
    # Weather warning
    if rain > 30:
        lines.append(f"WEATHER: Rain {int(rain)}mm in 48hrs")
        lines.append(f"ACTION: Delay fertilizer 3 days")
    else:
        lines.append(f"WEATHER: Clear. Good for field work")
    
    # Disease alert
    if has_disease:
        severity = disease.get("severity", "moderate")
        treatment = disease.get("treatment", "")[:60]
        lines.append(f"DISEASE: {disease_name} ({severity})")
        lines.append(f"TREAT: {treatment}")
    else:
        lines.append(f"CROP: Healthy. No disease detected")
    
    # Market signal
    lines.append(f"MARKET: Rs {int(price)}/quintal")
    lines.append(f"SIGNAL: {market.get('recommendation', 'HOLD')}")
    
    # Financial impact
    if saving > 0:
        lines.append(f"SAVING: Rs {int(saving)}/acre if followed")
    
    # Top 2 action steps
    if action_steps:
        lines.append(f"---")
        lines.append(f"DO NOW:")
        for i, step in enumerate(action_steps[:2], 1):
            lines.append(f"{i}. {str(step)[:50]}")
    
    lines.append(f"---")
    lines.append(f"FarmSense AI | farmsense.app")
    
    message = "\n".join(lines)
    
    # Show preview always (for UI)
    preview = "\n".join([
        f"📱 SMS Preview → +91{number[:5]}XXXXX",
        f"{'─'*35}",
        message,
        f"{'─'*35}",
        f"Characters: {len(message)}/160"
    ])
    
    print(f"[SMS] Message preview:\n{preview}")
    
    # Send if API key available
    if not api_key:
        return {
            "status": "preview_only",
            "preview": preview,
            "reason": "Add FAST2SMS_KEY to .env to send real SMS"
        }
    
    try:
        response = requests.post(
            "https://www.fast2sms.com/dev/bulkV2",
            json={
                "route": "q",
                "message": message,
                "language": "english",
                "flash": 0,
                "numbers": number,
            },
            headers={
                "authorization": api_key,
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        result = response.json()
        
        if result.get("return"):
            print(f"[SMS] ✅ Sent to +91{number[:5]}XXXXX")
            return {
                "status": "sent",
                "to": f"+91{number[:5]}XXXXX",
                "preview": preview,
                "request_id": result.get("request_id", "")
            }
        else:
            return {
                "status": "failed",
                "preview": preview,
                "reason": str(result.get("message", "SMS failed"))
            }
    except Exception as e:
        return {"status": "error", "preview": preview, "reason": str(e)}
