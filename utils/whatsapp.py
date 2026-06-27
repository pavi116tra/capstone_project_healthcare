"""
utils/whatsapp.py
─────────────────
WhatsApp alert utility using Twilio API.
Falls back to simulation if Twilio credentials are not configured.
"""

import logging
import os

logger = logging.getLogger(__name__)


def send_whatsapp_alert(phone: str, alert: dict) -> bool:
    """
    Send a WhatsApp message via Twilio.

    Args:
        phone: Recipient phone number (e.g. +919876543210)
        alert: Alert dict with alert_type, title, message, action, estimated_impact

    Returns:
        True if sent successfully, False otherwise.
    """
    twilio_sid = os.getenv("TWILIO_SID")
    twilio_token = os.getenv("TWILIO_TOKEN")
    twilio_from = os.getenv("TWILIO_FROM", "whatsapp:+14155238886")

    emoji_map = {"URGENT": "🚨", "WARNING": "⚠️", "OPPORTUNITY": "💰"}
    emoji = emoji_map.get(alert.get("alert_type", "WARNING"), "📢")

    message_body = (
        f"{emoji} FarmSense Alert — {alert.get('alert_type', 'ALERT')}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📌 {alert.get('title', 'Farming Alert')}\n\n"
        f"{alert.get('message', '')}\n\n"
        f"👉 Action: {alert.get('action', '')}\n"
        f"💰 At stake: Rs {alert.get('estimated_impact', 0):,}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"— FarmSense AI | farmsense.ai"
    )

    if not twilio_sid or not twilio_token:
        logger.info(f"[SIMULATED WhatsApp → {phone}]\n{message_body}")
        return False

    try:
        from twilio.rest import Client
        client = Client(twilio_sid, twilio_token)
        msg = client.messages.create(
            body=message_body,
            from_=twilio_from,
            to=f"whatsapp:{phone}",
        )
        logger.info(f"WhatsApp message sent: SID={msg.sid}")
        return True
    except ImportError:
        logger.warning("Twilio package not installed — pip install twilio")
        return False
    except Exception as e:
        logger.error(f"WhatsApp send failed: {e}")
        return False


def is_twilio_configured() -> bool:
    """Check if Twilio credentials are available."""
    return bool(os.getenv("TWILIO_SID") and os.getenv("TWILIO_TOKEN"))
