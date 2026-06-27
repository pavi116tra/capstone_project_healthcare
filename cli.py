import argparse
import sys
import json
from pathlib import Path
from dotenv import load_dotenv

# Add project root to sys.path
BASE_DIR = Path(__file__).parent.resolve()
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

from agents.planner import PlannerAgent
from core.agent_bus import AgentBus

def main():
    # Force UTF-8 encoding for stdout and stderr to prevent crashes on Windows terminals when printing Unicode
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="FarmSense AI CLI Utility")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask_parser = subparsers.add_parser("ask", description="Ask PlannerAgent a farming question")
    ask_parser.add_argument("--district", required=True, help="Tamil Nadu district name (e.g., Coimbatore)")
    ask_parser.add_argument("--crop", required=True, help="Crop name (e.g., Rice)")
    ask_parser.add_argument("--question", required=True, help="Farming question")
    ask_parser.add_argument("--acres", type=float, default=1.0, help="Farm size in acres")
    ask_parser.add_argument("--image", default=None, help="Path to crop leaf photo (optional)")

    args = parser.parse_args()

    if args.command == "ask":
        print("FarmSense AI CLI - Analyzing farming conditions...")
        print(f"Context: District={args.district}, Crop={args.crop}, Acres={args.acres}, Image={args.image}")
        print(f"Question: \"{args.question}\"")
        print("-" * 50)
        
        bus = AgentBus()
        planner = PlannerAgent(bus=bus)
        
        result = planner.plan(
            user_question=args.question,
            district=args.district,
            crop=args.crop,
            image_path=args.image,
            acres=args.acres,
        )
        
        print("\n=== Agent Trace ===")
        for step in result.get("trace", []):
            thought = step.get("thought", "")
            action = step.get("action")
            obs = step.get("observation", "")
            if thought:
                print(f"Thought: {thought}")
            if action:
                print(f"Action: {action}({step.get('action_input', {})})")
            if obs:
                print(f"Observation: {obs[:200]}...")
            print("-" * 30)
            
        print("\n=== Final Recommendation ===")
        print(result.get("final_answer", ""))
        print("-" * 50)
        
        if result.get("demo_mode", False):
            print("NOTE: Run completed in DEMO / FALLBACK mode.")
        else:
            print("NOTE: Run completed successfully in LIVE mode.")

if __name__ == "__main__":
    main()
