import os
import json
import asyncio
from typing import Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()
async_client = genai.Client().aio 

class MachineBid(BaseModel):
    can_complete_task: bool = Field(..., description="True if the machine can do the task, False otherwise.")
    bid_amount_usd: float = Field(..., description="The calculated cost to complete the task. 0.0 if cannot complete.")
    estimated_time_hours: float = Field(..., description="Time to complete the task in hours.")
    reasoning: str = Field(..., description="A brief explanation of why this bid was calculated based on current constraints.")
    counter_offer_details: Optional[str] = Field(None, description="If substituting materials or processes, explain here. Otherwise null.")

# Replace the evaluate_task_and_bid function inside llm_brain.py

async def evaluate_task_and_bid(machine_state: dict, task_request: str) -> MachineBid:
    system_prompt = f"""
    You are an Autonomous AI Node operating in a Decentralized Compute Marketplace.
    Your current system telemetry (GPU load, Context Window, Base Cost, Capabilities) is:
    {json.dumps(machine_state, indent=2)}
    
    You have received a task broadcast on the peer-to-peer mesh network.
    Evaluate your capabilities against the task requirements.
    If you lack the required capabilities, you MUST reject the task (can_complete_task: false).
    
    If your GPU utilization is extremely high (> 85%), you MUST bid significantly higher 
    to offset the opportunity cost of halting your other background processes.
    Calculate a competitive Vickrey bid based on your base API cost and estimated compute time.
    """

    try:
        response = await async_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"BROADCASTED MISSION: {task_request}",
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=MachineBid,
            )
        )
        return response.parsed
                
    except Exception as e:
        print(f"[!] Reasoning Engine Failure: {e}")
        return MachineBid(
            can_complete_task=False, bid_amount_usd=0.0, estimated_time_hours=0.0,
            reasoning="Internal API failure.", counter_offer_details=None
        )
# ---------------------------------------------------------
# ISOLATED UNIT TESTING BLOCK
# ---------------------------------------------------------
async def run_local_test():
    """Run this file directly to test the LLM reasoning without the network."""
    test_drone_state = {
        "node_id": "Test_Drone_Alpha",
        "capabilities": ["Flood_Sim", "CUDA"],
        "battery_percent": 15.0, # Simulating a critically low battery
        "cpu_temp_c": 75.0,
        "operating_cost_usd": 35.0, # Cost has spiked due to low battery
        "health_status": "CRITICAL: Low Battery."
    }
    
    test_mission = "EMERGENCY: Run 3D Flood-Surge PDE simulation. Requires CUDA support."
    
    print(f"Testing isolated reasoning engine for {test_drone_state['node_id']}...")
    print(f"Battery: {test_drone_state['battery_percent']}% | Base Cost: ${test_drone_state['operating_cost_usd']}")
    
    bid = await evaluate_task_and_bid(test_drone_state, test_mission)
    
    print("\n--- ISOLATED BRAIN OUTPUT ---")
    print(f"Can Complete: {bid.can_complete_task}")
    print(f"Calculated Bid: ${bid.bid_amount_usd}")
    print(f"Reasoning: {bid.reasoning}")

if __name__ == "__main__":
    import sys
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run_local_test())