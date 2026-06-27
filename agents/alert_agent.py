import os
import requests
import urllib.parse
from dotenv import load_dotenv
load_dotenv(override=True)

def send_whatsapp_free(phone_number: str, message: str) -> str:
    """
    Send WhatsApp message using CallMeBot - 100% FREE
    
    SETUP (farmer does this ONCE):
    1. Save +34 644 61 33 89 in phone contacts as "CallMeBot"
    2. Send this message on WhatsApp: "I allow callmebot to send me messages"
    3. You will receive your API key in reply
    4. Enter that API key below
    
    phone_number: format like 919876543210 (91 = India code, no + or spaces)
    """
    # Clean phone number - remove +, spaces, dashes
    clean_phone = phone_number.replace("+", "").replace(" ", "").replace("-", "")
    
    # Add India code if not present
    if not clean_phone.startswith("91") and len(clean_phone) == 10:
        clean_phone = "91" + clean_phone
    
    # URL encode the message
    encoded_message = urllib.parse.quote(message)
    
    # NOTE: Replace YOUR_API_KEY with the key received from CallMeBot
    api_key = os.getenv("CALLMEBOT_API_KEY", "YOUR_API_KEY").strip()
    
    url = f"https://api.callmebot.com/whatsapp.php?phone={clean_phone}&text={encoded_message}&apikey={api_key}"
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            return f"✅ WhatsApp sent to {phone_number}"
        else:
            return f"❌ Failed: {response.text}"
    except Exception as e:
        return f"❌ Error: {str(e)}"


def format_whatsapp_message(district, crop, acres, report_summary, savings):
    """Format a short farmer-friendly WhatsApp message"""
    return f"""
🌾 *FarmSense AI Advice*
📍 {district} | {crop} | {acres} acres
━━━━━━━━━━━━━━━━━━
{report_summary[:400]}
━━━━━━━━━━━━━━━━━━
💰 You can save: *₹{savings}*
🌐 FarmSense AI | Tamil Nadu
    """.strip()
