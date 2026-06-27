"""
core/react_loop.py
──────────────────
ReAct (Reason-Act-Observe) loop engine for FarmSense AI.

Implements the core reasoning loop:
  THOUGHT → ACTION → OBSERVATION → THOUGHT → ACTION → ...
until the planner decides it has enough information.
"""

import json
import re
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a farming intelligence planning agent for Tamil Nadu, India.
You have access to these tools:
  - get_weather(district): Get real-time weather data for the district
  - detect_disease(image_path, crop): Analyse crop image for disease (only if image_path is provided)
  - get_market_price(crop, district): Get current mandi prices for the crop
  - get_soil_advice(district, crop, weather): Get soil quality and seasonal advice
  - calculate_impact(recommendation, crop, acres): Calculate financial impact in Indian Rupees

Use the ReAct format EXACTLY as shown:

Thought: [your reasoning about what to do next]
Action: [tool name from the list above]
Action Input: {"param1": "value1", "param2": "value2"}
Observation: [you will receive the tool result here]
... (repeat Thought/Action/Observation as needed)
Thought: I now have enough information to answer.
Final Answer: [your synthesis and final recommendation]

RULES:
- Only call tools that are RELEVANT to the user's question.
- You MUST retrieve information using tools first. Do NOT make up weather data, market prices, soil advice, disease analysis, or financial impact. If you need any of this information, call the corresponding tool.
- You MUST output 'Thought:', 'Action:', and 'Action Input:' for every step until you have all the information.
- DO NOT answer the user directly or output 'Final Answer:' on your first step unless the question is completely trivial and cannot be resolved by any tool.
- If the user did NOT upload an image, do NOT call detect_disease.
- If the user only asked about price, skip weather and soil tools.
- Always call calculate_impact LAST to quantify the recommendation in Rs.
- Never call the same tool twice with identical parameters.
- Always reason about what information you already have before calling a tool.
- Be specific and cite actual numbers in your Final Answer.
"""


class ReActLoop:
    """
    Implements the ReAct pattern for multi-agent orchestration.
    THOUGHT → ACTION → OBSERVATION → THOUGHT → ACTION → ...
    """

    def __init__(self, model: Any, available_tools: dict[str, Callable], max_steps: int = 6):
        self.model = model
        self.available_tools = available_tools
        self.max_steps = max_steps

    def _parse_action(self, text: str) -> tuple[str | None, dict | None]:
        # Clean up common formatting issues from text
        cleaned_text = text.replace("`", "").replace("**", "")

        # 1. Look for standard "Action: <tool_name>"
        action_match = re.search(r"Action:\s*(\w+)", cleaned_text, re.IGNORECASE)
        action_name = None
        action_input = {}

        if action_match:
            action_name = action_match.group(1).strip()
            # Look for "Action Input: { ... }"
            input_match = re.search(r"Action Input:\s*(\{.*?\})", cleaned_text, re.DOTALL | re.IGNORECASE)
            if input_match:
                try:
                    action_input = json.loads(input_match.group(1))
                except json.JSONDecodeError:
                    raw = input_match.group(1)
                    pairs = re.findall(r'"(\w+)"\s*:\s*"([^"]*)"', raw)
                    action_input = dict(pairs)
            else:
                # If regex for "{...}" failed, search for the first bracket after "Action Input"
                ai_idx = cleaned_text.lower().find("action input:")
                if ai_idx != -1:
                    bracket_idx = cleaned_text.find("{", ai_idx)
                    if bracket_idx != -1:
                        bracket_count = 0
                        end_idx = -1
                        for i in range(bracket_idx, len(cleaned_text)):
                            if cleaned_text[i] == '{':
                                bracket_count += 1
                            elif cleaned_text[i] == '}':
                                bracket_count -= 1
                                if bracket_count == 0:
                                    end_idx = i + 1
                                    break
                        if end_idx != -1:
                            try:
                                action_input = json.loads(cleaned_text[bracket_idx:end_idx])
                            except Exception:
                                pass
        else:
            # 2. Fallback: Check for tool-use function call style directly in text
            # e.g., get_weather(district="Coimbatore") or get_weather("Coimbatore")
            for tool in self.available_tools.keys():
                tool_call_match = re.search(rf"\b({tool})\((.*?)\)", cleaned_text, re.DOTALL | re.IGNORECASE)
                if tool_call_match:
                    action_name = tool_call_match.group(1)
                    args_str = tool_call_match.group(2).strip()
                    # Try parsing as JSON first
                    if args_str.startswith("{") and args_str.endswith("}"):
                        try:
                            action_input = json.loads(args_str)
                        except Exception:
                            pass
                    else:
                        # Try parsing key=value pairs: district="Coimbatore"
                        pairs = re.findall(r'(\w+)\s*=\s*["\']([^"\']*)["\']', args_str)
                        if pairs:
                            action_input = {k: v for k, v in pairs}
                        else:
                            # Try positional arguments
                            val_match = re.search(r'^["\']?([^"\']+)["\']?$', args_str)
                            if val_match:
                                val = val_match.group(1)
                                if action_name == "get_weather":
                                    action_input = {"district": val}
                                elif action_name == "get_market_price":
                                    action_input = {"crop": val}
                                elif action_name == "detect_disease":
                                    action_input = {"image_path": val}
                                elif action_name == "get_soil_advice":
                                    action_input = {"district": val}
                    break

        return action_name, action_input

    def _parse_thought(self, text: str) -> str:
        # Match Thought: ... up until Action: or Final Answer: / Final Recommendation:
        match = re.search(r"Thought:\s*(.+?)(?=\nAction:|\nFinal Answer:|\nFinal Recommendation:|$)", text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        # Fallback: Extract anything before Action: or Final Answer:
        match_before = re.search(r"^(.*?)(?=\nAction:|\nFinal Answer:|\nFinal Recommendation:|$)", text, re.DOTALL | re.IGNORECASE)
        if match_before:
            val = match_before.group(1).strip()
            if val:
                return val
        return text.strip()

    def _parse_final_answer(self, text: str) -> str | None:
        # Match Final Answer: ... or Final Recommendation: ...
        match = re.search(r"(?:Final Answer|Final Recommendation):\s*(.+)", text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return None

    def _call_tool(self, action_name: str, action_input: dict, context: dict) -> str:
        if action_name not in self.available_tools:
            return f"ERROR: Tool '{action_name}' not found. Available: {list(self.available_tools.keys())}"

        tool_fn = self.available_tools[action_name]

        if action_name == "get_weather" and "district" not in action_input:
            action_input["district"] = context.get("district", "Coimbatore")

        if action_name == "detect_disease":
            if "image_path" not in action_input:
                action_input["image_path"] = context.get("image_path")
            if "crop" not in action_input:
                action_input["crop"] = context.get("crop", "Rice")
            if not action_input.get("image_path"):
                return "No image provided — cannot analyse. Skipping disease detection."

        if action_name == "get_market_price":
            if "crop" not in action_input:
                action_input["crop"] = context.get("crop", "Rice")
            if "district" not in action_input:
                action_input["district"] = context.get("district", "Coimbatore")

        if action_name == "get_soil_advice":
            if "district" not in action_input:
                action_input["district"] = context.get("district", "Coimbatore")
            if "crop" not in action_input:
                action_input["crop"] = context.get("crop", "Rice")

        if action_name == "calculate_impact":
            if "crop" not in action_input:
                action_input["crop"] = context.get("crop", "Rice")
            if "acres" not in action_input:
                action_input["acres"] = context.get("acres", 1.0)

        try:
            result = tool_fn(**action_input)
            if isinstance(result, dict):
                return json.dumps(result, indent=2, ensure_ascii=False)
            return str(result)
        except Exception as e:
            logger.error(f"Tool '{action_name}' failed: {e}")
            return f"Tool error: {str(e)}"

    def _build_prompt(self, task: str, conversation_turns: list) -> str:
        """Build the full conversation string for the model."""
        parts = [SYSTEM_PROMPT, "\n\n", task, "\n\n"]
        for turn in conversation_turns:
            parts.append(turn)
        return "".join(parts)

    def run(self, task: str, context: dict = {}) -> tuple[str, list]:
        """
        Run the ReAct loop for a given task.
        Returns (final_answer, trace list of step dicts).
        """
        trace = []
        conversation_turns = []
        called_tools: set = set()
        final_answer = "Unable to generate recommendation. Please try again."

        from google.genai import types
        config = types.GenerateContentConfig(
            stop_sequences=[
                "Observation:", "observation:"
            ]
        )

        for step_num in range(1, self.max_steps + 1):
            try:
                full_prompt = self._build_prompt(task, conversation_turns)
                response_text = self.model.generate_content(full_prompt, config=config).text
            except Exception as e:
                logger.error(f"ReAct step {step_num} model call failed: {e}")
                break

            # Check for Final Answer
            final = self._parse_final_answer(response_text)
            if final:
                thought = self._parse_thought(response_text)
                trace.append({
                    "step": step_num,
                    "thought": thought,
                    "action": None,
                    "action_input": {},
                    "observation": "",
                    "is_final": True,
                })
                final_answer = final
                break

            thought = self._parse_thought(response_text)
            action_name, action_input = self._parse_action(response_text)

            if not action_name:
                final_answer = response_text.strip()
                break

            # Deduplicate tool calls
            tool_key = f"{action_name}:{json.dumps(action_input, sort_keys=True)}"
            if tool_key in called_tools:
                observation = f"Skipped — already called {action_name} with same parameters."
            else:
                called_tools.add(tool_key)
                observation = self._call_tool(action_name, action_input or {}, context)

            step = {
                "step": step_num,
                "thought": thought,
                "action": action_name,
                "action_input": action_input or {},
                "observation": observation,
                "is_final": False,
            }
            trace.append(step)

            # Strip trailing Observation: markers to avoid double printing
            cleaned_response = response_text.strip()
            for stop_word in ["Observation:", "observation:", "Observation", "observation"]:
                if cleaned_response.endswith(stop_word):
                    cleaned_response = cleaned_response[:-len(stop_word)].strip()

            # Append to conversation turns for next iteration
            conversation_turns.append(f"Assistant: {cleaned_response}\n")
            conversation_turns.append(f"Observation: {observation}\n\n")

        return final_answer, trace
