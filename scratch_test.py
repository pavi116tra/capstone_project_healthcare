import sys
import asyncio
from app import run_analysis, check_alerts_only

def test_backend():
    print("Testing backend logic directly...")
    
    # We will iterate through the generator to get the final result
    print("Testing run_analysis...")
    generator = run_analysis(
        "Coimbatore", 
        "Rice", 
        2.0, 
        "English", 
        "Should I apply fertilizer today?", 
        None, 
        None, 
        "9876543210", 
        None
    )
    
    final_yield = None
    for item in generator:
        print(f"Intermediate trace length: {len(item[0])}")
        final_yield = item
        
    print("\n--- FINAL YIELD ---")
    if final_yield:
        print(f"Trace Text length: {len(final_yield[0])}")
        print(f"Report MD length: {len(final_yield[1]) if final_yield[1] else 0}")
        print(f"Audio Path: {final_yield[2]}")
        print(f"SMS Preview: {final_yield[-1]}")
    else:
        print("Generator yielded nothing.")

if __name__ == "__main__":
    test_backend()
