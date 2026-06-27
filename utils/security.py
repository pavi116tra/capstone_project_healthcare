"""
utils/security.py
──────────────────
Security utilities: input sanitization, phone number masking, and rate limiting.
"""

import time
import re
import logging

logger = logging.getLogger(__name__)

# Token Bucket Rate Limiter
class TokenBucketLimiter:
    """Simple in-memory token bucket rate limiter per client IP."""
    def __init__(self, capacity: int = 5, refill_rate: float = 12.0):
        self.capacity = capacity
        self.refill_rate = refill_rate  # Seconds per token
        self.buckets = {}  # client_ip -> (tokens, last_update)

    def is_allowed(self, client_ip: str) -> bool:
        if not client_ip:
            return True  # Fallback if no IP
            
        now = time.time()
        if client_ip not in self.buckets:
            self.buckets[client_ip] = (self.capacity - 1, now)
            return True

        tokens, last_update = self.buckets[client_ip]
        elapsed = now - last_update
        refilled = int(elapsed / self.refill_rate)
        new_tokens = min(self.capacity, tokens + refilled)
        
        # If tokens refilled, update the last_update timestamp
        if refilled > 0:
            last_update = last_update + refilled * self.refill_rate
            
        if new_tokens >= 1:
            self.buckets[client_ip] = (new_tokens - 1, last_update)
            return True
        else:
            self.buckets[client_ip] = (new_tokens, last_update)
            return False

# Global rate limiter instance
rate_limiter = TokenBucketLimiter(capacity=5, refill_rate=12.0)


def sanitize_prompt(text: str, max_length: int = 500) -> str:
    """Sanitize user input to prevent prompt injection and cap input length."""
    if not text:
        return ""
    
    # Cap length
    text = text[:max_length]
    
    # Remove common prompt injection patterns
    injection_patterns = [
        r"(?i)\bignore\s+all\s+previous\s+instructions\b",
        r"(?i)\bsystem\s+prompt\b",
        r"(?i)\bdeveloper\s+mode\b",
        r"(?i)\byou\s+are\s+now\b",
        r"(?i)\btranslate\s+this\s+instead\b",
    ]
    
    sanitized = text
    for pattern in injection_patterns:
        sanitized = re.sub(pattern, "[removed]", sanitized)
        
    return sanitized


def mask_phone_number(phone: str) -> str:
    """Mask user phone number to prevent plaintext storage in logs."""
    if not phone:
        return ""
    phone = phone.strip()
    if len(phone) >= 7:
        return phone[:3] + "*" * (len(phone) - 7) + phone[-4:]
    return "*" * len(phone)
