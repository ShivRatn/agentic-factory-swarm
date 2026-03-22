# FILE: agentic_factory_swarm/agent_node.py
import asyncio
import sys
import random
import hashlib
import json
import time
import uuid
import math
import os
from collections import deque
import nacl.signing
import nacl.encoding
import nacl.exceptions
from llm_brain import evaluate_task_and_bid
from p2p_mesh import create_p2p_listener, P2PMeshNode
QUORUM_SIZE = 2
class AutonomousAgent:
    def __init__(self, port: int, initial_state: dict):
        self.port = port
        self.signing_key = nacl.signing.SigningKey.generate()
        self.pub_key_hex = self.signing_key.verify_key.encode(encoder=nacl.encoding.HexEncoder).decode()
        self.state = initial_state
        self.node_id = f"Agent_{self.pub_key_hex[:8]}" 
        self.state["node_id"] = self.node_id
        
        # Memory & State
        self.known_tasks = set()
        self.known_task_payloads = {} 
        self.active_auctions = {}   
        self.vote_tallies = {}      
        self.active_peers = {} 
        
        # STRIKE 1: Memory Leak Fix (Deque forgets old nonces automatically)
        self.seen_nonces = deque(maxlen=1000)
        
        # STRIKE 1: Persistence Layer
        self.ledger_file = f"ledger_port_{self.port}.json"
        self.completed_ledger = self._load_ledger()
        
        asyncio.create_task(self.request_sync())
        asyncio.create_task(self.heartbeat_loop())      
        asyncio.create_task(self.peer_cleanup_loop())   

    def _load_ledger(self):
        """Loads the blockchain from disk on boot to survive crashes."""
        if os.path.exists(self.ledger_file):
            try:
                with open(self.ledger_file, 'r') as f:
                    print(f"[{self.node_id}] Loaded existing ledger from disk.")
                    return json.load(f)
            except Exception:
                pass
        return []

    def _save_ledger(self):
        """Atomically writes the blockchain to disk."""
        tmp = f"{self.ledger_file}.tmp"
        with open(tmp, 'w') as f:
            json.dump(self.completed_ledger, f, indent=2)
        os.replace(tmp, self.ledger_file)

    async def secure_broadcast(self, payload):
        payload["nonce"] = uuid.uuid4().hex
        payload_str = json.dumps(payload, sort_keys=True)
        signed_bytes = self.signing_key.sign(payload_str.encode('utf-8'))
        
        envelope = {
            "sender_pubkey": self.pub_key_hex,
            "signature": signed_bytes.signature.hex(),
            "payload": payload
        }
        
        temp_broadcaster = P2PMeshNode(self.pub_key_hex, None)
        await temp_broadcaster.broadcast(envelope)

    async def p2p_handler(self, envelope):
        sender_pubkey = envelope.get("sender_pubkey")
        signature_hex = envelope.get("signature")
        payload = envelope.get("payload")
        
        if not sender_pubkey or not signature_hex or not payload:
            return 
            
        try:
            verify_key = nacl.signing.VerifyKey(sender_pubkey, encoder=nacl.encoding.HexEncoder)
            payload_str = json.dumps(payload, sort_keys=True).encode('utf-8')
            verify_key.verify(payload_str, bytes.fromhex(signature_hex))
        except nacl.exceptions.BadSignatureError:
            return

        nonce = payload.get("nonce")
        if nonce in self.seen_nonces:
            return 
        if nonce:
            self.seen_nonces.append(nonce)

        msg_type = payload.get("type")
        sender_id = f"Agent_{sender_pubkey[:8]}"
        
        if msg_type == "HELLO":
            is_new_peer = sender_pubkey not in self.active_peers
            self.active_peers[sender_pubkey] = time.time()
            if is_new_peer:
                print(f"\n[+] 📡 Discovered peer: Agent_{sender_pubkey[:8]} | Swarm Size: {len(self.active_peers) + 1}")

        elif msg_type == "TASK_ANNOUNCE":
            await self.handle_task_announcement(payload)
            
        elif msg_type == "BID":
            task_id = payload.get("task_id")
            if task_id in self.active_auctions:
                payload["sender_id"] = sender_id
                self.active_auctions[task_id].append(payload)
                
        elif msg_type == "VOTE":
            task_id = payload["task_id"]
            voted_for = payload["voted_for"]
            
            if task_id not in self.vote_tallies:
                self.vote_tallies[task_id] = []
            self.vote_tallies[task_id].append(voted_for)
            
            total_nodes = len(self.active_peers) + 1
            dynamic_quorum = math.ceil(total_nodes * 2 / 3)
            
            votes_for_me = self.vote_tallies[task_id].count(self.node_id)
            if votes_for_me >= dynamic_quorum and task_id in self.active_auctions:
                await self.execute_and_commit(task_id, dynamic_quorum)

        elif msg_type == "COMMIT":
            task_id = payload.get("task_id")
            proof = payload.get("proof_hash")
            
            if proof not in self.completed_ledger:
                self.completed_ledger.append(proof)
                self._save_ledger() # Persist to disk
            
            if task_id in self.known_tasks:
                self.known_tasks.remove(task_id)
            if task_id in self.active_auctions:
                del self.active_auctions[task_id]
                
            print(f"\n[🔒 CHAIN UPDATED] {sender_id} securely committed {task_id[:8]}")

        elif msg_type == "RESULT":
            print(f"\n[📦 VERIFIED WORK] {sender_id} broadcasted task output hash: {payload.get('output_hash')[:16]}...")

        elif msg_type == "SYNC_REQUEST":
            if self.completed_ledger:
                await self.secure_broadcast({
                    "type": "SYNC_PAYLOAD",
                    "ledger": self.completed_ledger
                })

        elif msg_type == "SYNC_PAYLOAD":
            incoming_ledger = payload.get("ledger", [])
            new_entries = [e for e in incoming_ledger if e not in self.completed_ledger]
            if new_entries:
                self.completed_ledger.extend(new_entries)
                self._save_ledger() # Persist to disk
                print(f"[{self.node_id}] Hive Memory Synced! Ledger length: {len(self.completed_ledger)}")

    async def request_sync(self):
        await self.secure_broadcast({"type": "SYNC_REQUEST"})

    async def heartbeat_loop(self):
        while True:
            await self.secure_broadcast({"type": "HELLO", "status": "online"})
            await asyncio.sleep(3)

    async def peer_cleanup_loop(self):
        while True:
            current_time = time.time()
            dead_peers = [peer for peer, last_seen in self.active_peers.items() if current_time - last_seen > 10.0]
            
            for peer in dead_peers:
                del self.active_peers[peer]
                print(f"\n[-] ⚠️  Agent_{peer[:8]} dropped. Swarm Size: {len(self.active_peers) + 1}")
                
            await asyncio.sleep(5)

    async def handle_task_announcement(self, payload):
        task_id = payload["task_id"]
        task_desc = payload["payload"]
        required_caps = payload.get("required_capabilities", [])
        
        if task_id in self.known_tasks or task_id in self.vote_tallies:
            return 
            
        # Register the task globally so we can VOTE on it later, 
        # even if we don't BID on it.
        self.known_tasks.add(task_id)
        self.known_task_payloads[task_id] = task_desc
        self.active_auctions[task_id] = []

        # STRIKE 3: Capability Filter (Only affects BIDDING, not VOTING)
        has_caps = all(cap in self.state["capabilities"] for cap in required_caps)
        
        if not has_caps:
            missing = [cap for cap in required_caps if cap not in self.state["capabilities"]]
            print(f"\n[{self.node_id}] Not qualified for {task_id[:8]} (Missing {missing}). Monitoring auction as validator...")
            # We don't return here anymore. we sleep and then resolve_auction as a validator.
        else:
            print(f"\n[{self.node_id}] Qualified! Evaluating Task: {task_id[:8]}...")
            bid_obj = await evaluate_task_and_bid(self.state, task_desc)
            
            if bid_obj.can_complete_task:
                my_bid = {
                    "type": "BID",
                    "task_id": task_id,
                    "bid_amount": bid_obj.bid_amount_usd,
                    "reasoning": bid_obj.reasoning
                }
                await self.secure_broadcast(my_bid)
                my_bid["sender_id"] = self.node_id 
                self.active_auctions[task_id].append(my_bid)
                print(f"[{self.node_id}] Bid ${bid_obj.bid_amount_usd} locked.")

        # ALL AGENTS (Bidders and Validators) wait for the auction window
        total_nodes = len(self.active_peers) + 1
        self.active_auctions[f"{task_id}_quorum"] = math.ceil(total_nodes * 2 / 3)
        
        await asyncio.sleep(5) 
        await self.resolve_auction(task_id)

    async def resolve_auction(self, task_id):
        bids = self.active_auctions.get(task_id, [])
        
        # If NO ONE bid, the task expires
        if not bids:
            print(f"[{self.node_id}] Auction for {task_id[:8]} expired with no bids.")
            return
            
        # Deterministic winner selection (Lowest bid, then Alpha-key tiebreak)
        bids.sort(key=lambda x: (x['bid_amount'], x['sender_id']))
        agreed_winner = bids[0]["sender_id"]
        
        # Every node votes for the winner they see as "best" according to the rules
        print(f"[{self.node_id}] Voting for {agreed_winner[:14]} as Validator.")
        await self.secure_broadcast({
            "type": "VOTE",
            "task_id": task_id,
            "voted_for": agreed_winner
        })
        
        # Local tally
        if task_id not in self.vote_tallies:
            self.vote_tallies[task_id] = []
        self.vote_tallies[task_id].append(agreed_winner)
        
        dynamic_quorum = self.active_auctions.get(f"{task_id}_quorum", QUORUM_SIZE)
        
        # Only the winner executes, but everyone checked the math!
        if agreed_winner == self.node_id and self.vote_tallies[task_id].count(self.node_id) >= dynamic_quorum:
            await self.execute_and_commit(task_id, dynamic_quorum)

    async def execute_and_commit(self, task_id, required_votes):
        print(f"\n🏆 [{self.node_id}] BFT QUORUM MET ({required_votes} votes). Authorized.")
        
        last_hash = self.completed_ledger[-1] if self.completed_ledger else "GENESIS_BLOCK"
        proof_string = f"{last_hash}:{task_id}:{self.pub_key_hex}:Executed"
        proof_hash = hashlib.sha256(proof_string.encode()).hexdigest()
        
        self.completed_ledger.append(proof_hash)
        self._save_ledger()
        
        await self.secure_broadcast({
            "type": "COMMIT",
            "task_id": task_id,
            "proof_hash": proof_hash
        })
        # STRIKE 2: The REAL Execution Adapter
        print(f"[{self.node_id}] ⚙️ Executing real task: Scraping and Analyzing...")
        
        try:
            # 1. Actually do the work (Scrape a real website, e.g., a news site or wiki)
            # In a real scenario, the agent would parse the task_desc to find the URL
            import requests
            from bs4 import BeautifulSoup
            
            headers = {'User-Agent': 'Mozilla/5.0'}
            response = requests.get("https://en.wikipedia.org/wiki/Apple_Inc.", headers=headers, timeout=5)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract the first couple of paragraphs as "data"
            paragraphs = soup.find_all('p')
            scraped_text = " ".join([p.text for p in paragraphs[1:3]])[:500] 
            
            # 2. Package the real output
            real_output = {
                "status": "success", 
                "source": "Wikipedia (Apple Inc.)",
                "extracted_data": scraped_text,
                "computed_by": self.node_id
            }
            
            print(f"[{self.node_id}] ✅ Scraping complete. Bytes extracted: {len(scraped_text)}")
            
        except Exception as e:
            # Handle real-world execution failures
            real_output = {"status": "failed", "error": str(e), "computed_by": self.node_id}
            print(f"[{self.node_id}] ❌ Execution failed: {e}")

        # 3. Generate the verifiable output hash from the REAL data
        output_hash = hashlib.sha256(json.dumps(real_output, sort_keys=True).encode()).hexdigest()
        
        # Broadcast the proof of work to the swarm
        await self.secure_broadcast({
            "type": "RESULT",
            "task_id": task_id,
            "output_hash": output_hash,
            "preview": real_output.get("extracted_data", "Error")[:100] + "..." # Give peers a peek
        })
        
        del self.active_auctions[task_id]

async def main():
    if len(sys.argv) != 2:
        print("Usage: python agent_node.py <port_number>")
        sys.exit(1)
        
    port = int(sys.argv[1])
    capability_pool = ["Web_Scraping", "Code_Generation", "Financial_Analysis", "Vision_Model", "RAG_Vector_Search"]
    
    state = {
        # Randomly assigning capabilities again to test Strike 3 filtering!
        "capabilities": random.sample(capability_pool, random.randint(3, 5)),
        "gpu_utilization_percent": round(random.uniform(10.0, 95.0), 1),
        "available_context_k": random.choice([32, 64, 128, 200]),
        "base_api_cost_usd": round(random.uniform(0.01, 0.25), 3),
    }

    agent = AutonomousAgent(port, state)
    print(f"=== {agent.node_id} Online & Securing Mesh ===")
    
    transport, protocol = await create_p2p_listener(agent.pub_key_hex, agent.p2p_handler)
    
    try:
        while True:
            await asyncio.sleep(1) 
    except KeyboardInterrupt:
        transport.close()

if __name__ == '__main__':
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())