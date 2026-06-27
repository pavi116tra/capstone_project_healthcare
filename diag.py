import os
from dotenv import load_dotenv
load_dotenv(".env")
import google.genai as genai
from google.genai import types

client = genai.Client()
config = types.GenerateContentConfig(
    stop_sequences=["Observation:", "observation:", "\nObservation:"]
)

prompt = """You are a ReAct agent. Answer the question using this format:
Thought: I need to do something.
Action: get_weather
Action Input: {"district": "Coimbatore"}
Observation:

Begin!
Question: What is the weather in Coimbatore?
"""

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,
    config=config
)

print("--- RESPONSE ---")
print(response.text)
print("--- END RESPONSE ---")
