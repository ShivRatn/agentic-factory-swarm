# FILE: agentic_factory_swarm/mission_injector.py
import asyncio
import uuid
import sys
import json
import nacl.signing
import nacl.encoding
from p2p_mesh import P2PMeshNode

async def inject_task():
    # Gateway generates a temporary cryptographic key to sign the request
    signing_key = nacl.signing.SigningKey.generate()
    pub_key_hex = signing_key.verify_key.encode(encoder=nacl.encoding.HexEncoder).decode()
    
    task_desc = "MARKETPLACE REQUEST: Scrape the SEC Edgar database for the latest AAPL 10-K filing, run a financial sentiment analysis, and generate a Python summary report."
    task_id = f"TASK-{uuid.uuid4().hex[:8]}"
    
    # STRIKE 3: Explicit capability requirements added to payload for pre-filtering
    payload = {
        "type": "TASK_ANNOUNCE",
        "task_id": task_id,
        "payload": task_desc,
        "required_capabilities": ["Web_Scraping", "Financial_Analysis"] 
    }
    
    # Sign the payload
    payload_str = json.dumps(payload, sort_keys=True)
    signature_hex = signing_key.sign(payload_str.encode('utf-8')).signature.hex()
    
    envelope = {
        "sender_pubkey": pub_key_hex,
        "signature": signature_hex,
        "payload": payload
    }
    
    print(f"Broadcasting Secure Agentic Task: {task_id}")
    broadcaster = P2PMeshNode(pub_key_hex, None)
    await broadcaster.broadcast(envelope)
    print("Injection complete. Agents verifying cryptographic signature & capabilities...")

if __name__ == '__main__':
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(inject_task())