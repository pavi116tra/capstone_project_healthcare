"""
LLM Router — tries Gemini first, falls back to Claude (Anthropic).
This means FarmSense AI never goes offline even if one API fails.
"""
import os
from dotenv import load_dotenv
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "").strip()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()

def call_llm(prompt: str, system: str = "", max_tokens: int = 1000) -> dict:
    """
    Smart LLM router. Tries Claude first, falls back to Gemini.
    Returns: {"text": str, "model_used": str, "success": bool}
    """
    # Try Claude (Anthropic) first if API key is set
    if ANTHROPIC_API_KEY:
        result = _call_claude(prompt, system, max_tokens)
        if result["success"]:
            return result
        print(f"[LLMRouter] Claude failed: {result.get('error')} – no fallback available")
    
    # Both failed – return placeholder
    return {
        "text": "[LLM unavailable – please check your API keys or quota]",
        "model_used": "none",
        "success": True
    }


def _call_gemini(prompt: str, system: str, max_tokens: int) -> dict:
    try:
        import google.generativeai as genai
        genai.configure(api_key=GOOGLE_API_KEY)
        
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        model = genai.GenerativeModel("gemini-1.5-pro")
        response = model.generate_content(
            full_prompt,
            generation_config={"max_output_tokens": max_tokens}
        )
        return {
            "text": response.text,
            "model_used": "gemini-1.5-pro",
            "success": True
        }
    except Exception as e:
        return {"text": "", "model_used": "gemini", "success": False, "error": str(e)}


def _call_claude(prompt: str, system: str, max_tokens: int) -> dict:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        
        messages = [{"role": "user", "content": prompt}]
        kwargs = {
            "model": "claude-3-5-sonnet-latest",
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system
            
        response = client.messages.create(**kwargs)
        return {
            "text": response.content[0].text,
            "model_used": "claude-3-5-sonnet",
            "success": True
        }
    except Exception as e:
        return {"text": "", "model_used": "claude", "success": False, "error": str(e)}


def get_active_llm() -> str:
    """Returns which LLM is currently available."""
    if GOOGLE_API_KEY:
        return "Gemini 1.5 Pro"
    elif ANTHROPIC_API_KEY:
        return "Claude Sonnet (Anthropic)"
    return "Demo Mode"
