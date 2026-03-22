# Agentic Factory Swarm 🐝

## A Decentralized AI Agent Coordination Layer — Leaderless, Verifiable, Self-Organizing

> Where autonomous agents discover each other, negotiate work, execute tasks, and prove outcomes — all without a central brain.

---

## 🎯 The Core Innovation

**Traditional multi-agent systems rely on:**
- Central orchestrators (single points of failure)
- REST APIs with DNS resolution
- Human-mediated task assignment
- No verifiable record of coordination

**Agentic Factory Swarm achieves:**
- Pure peer-to-peer coordination via UDP multicast
- Leaderless agreement using Vickrey auctions + BFT quorum
- Cryptographically verifiable proof of every decision
- Zero infrastructure beyond a shared network channel

---

## 🔑 Key Innovation: Validator-Aware Vickrey Auctions

Most auction systems require an auctioneer. Ours doesn't.

### The Problem with Centralized Auctions

```
Auctioneer: "Okay, agents, submit your bids."
Agent A: "I bid $5."
Agent B: "I bid $3."
Agent C: "I bid $7."
Auctioneer: "Agent B wins with $3!"
```

Single point of failure. If the auctioneer crashes, coordination stops.

### Our Solution: Everyone is Both Bidder and Validator

```
No Auctioneer

Agent A (Qualified): "I'm bidding $5 to scrape Wikipedia."
Agent B (Qualified): "I'm bidding $3 to scrape Wikipedia."
Agent C (Not Qualified): "I'm watching. Agent B has the lowest bid."

[5 seconds pass]

All Agents (simultaneously):
- Calculate: lowest bid = $3 (Agent B)
- Vote: "I agree Agent B should execute"
- Verify: 2/3 quorum reached

Agent B: "I have quorum. Executing."
```

**Every node participates in consensus — not as followers, but as independent validators checking the math.**

---

## 🌐 Pure P2P Architecture

### No Central Server. No Coordinator. No Leader.

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                     │
│    Mission          ┌──────┐                                        │
│    Injector    ───► │ UDP  │ ◄── Broadcast                         │
│    (Any Peer)       │Multi │                                        │
│                     │cast  │                                        │
│                     └──┬───┘                                        │
│                        │                                             │
│          ┌─────────────┼─────────────┐                              │
│          ▼             ▼             ▼                              │
│     ┌─────────┐   ┌─────────┐   ┌─────────┐                       │
│     │ Agent A │◄─►│ Agent B │◄─►│ Agent C │                      │
│     │         │   │         │   │         │                       │
│     │ • Signs │   │ • Signs │   │ • Signs │                       │
│     │ • Votes │   │ • Votes │   │ • Votes │                       │
│     │ • Diffs │   │ • Diffs │   │ • Diffs │                       │
│     │         │   │         │   │         │                       │
│     └────┬────┘   └────┬────┘   └────┬────┘                       │
│          │             │             │                              │
│          └─────────────┼─────────────┘                              │
│                        │                                             │
│                        ▼                                             │
│                 ┌─────────────┐                                     │
│                 │  Hive       │                                     │
│                 │  Memory     │                                     │
│                 │ (Chained   │                                     │
│                 │  Ledger)    │                                     │
│                 └─────────────┘                                     │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### Leaderless Agreement Protocol

**How do agents agree without a leader?**

1. **Discovery**: Every agent broadcasts HELLO every 3 seconds
2. **Task Announcement**: Any agent can announce a task
3. **Bidding**: Qualified agents bid, unqualified agents watch
4. **Voting**: All agents independently calculate the winner
5. **Execution**: Winner executes, everyone verifies
6. **Consensus**: Ledger converges identically on all nodes

**The magic**: All agents run the same deterministic algorithm. Given the same inputs (bids, capabilities), they arrive at the same conclusion independently — no leader required.

---

## 🛡️ P2P Security Without PKI

### Cryptographic Identity on the Fly

Traditional systems require:
- Pre-shared keys
- Certificate authorities
- Key distribution infrastructure

**Our approach:**

```python
# Each agent generates keys on boot — no coordination required
self.signing_key = nacl.signing.SigningKey.generate()
self.pub_key_hex = self.signing_key.verify_key.encode(
    encoder=nacl.encoding.HexEncoder
).decode()

# Public key IS the network identity
self.node_id = f"Agent_{self.pub_key_hex[:8]}"
```

### Zero-Trust Message Verification

```python
# Any message from any peer is verified before processing
try:
    verify_key = nacl.signing.VerifyKey(sender_pubkey, encoder=nacl.encoding.HexEncoder)
    payload_str = json.dumps(payload, sort_keys=True).encode('utf-8')
    verify_key.verify(payload_str, bytes.fromhex(signature_hex))
except nacl.exceptions.BadSignatureError:
    return  # Drop forged messages silently
```

### Replay Protection Without Stateful Tracking

**Traditional approach**: Store all seen nonces in an unbounded set (memory leak)

**Our approach**: Bounded deque with automatic eviction

```python
# Auto-evicts oldest nonce after 1000 entries
self.seen_nonces = deque(maxlen=1000)

if nonce in self.seen_nonces:
    return  # Already processed this message
self.seen_nonces.append(nonce)
```

---

## 🔄 The Coordination Loop

```
     ┌────────────────────────────────────────────────────────────┐
     │                                                             │
     │   DISCOVER                                                   │
     │   ───────                                                   │
     │   Every agent broadcasts HELLO every 3 seconds               │
     │   Peers track last_seen timestamp                          │
     │   10-second timeout = peer considered dead                  │
     │                                                             │
     └──────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
     ┌────────────────────────────────────────────────────────────┐
     │                                                             │
     │   NEGOTIATE                                                 │
     │   ─────────                                                 │
     │   Task announced with required capabilities                 │
     │   Qualified agents: Call LLM Brain → Submit BID             │
     │   Unqualified agents: Monitor as VALIDATORS                 │
     │   5-second auction window                                  │
     │                                                             │
     └──────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
     ┌────────────────────────────────────────────────────────────┐
     │                                                             │
     │   RESOLVE                                                   │
     │   ───────                                                   │
     │   All agents independently:                                │
     │   1. Sort bids (lowest first, alpha tiebreak)              │
     │   2. Pick winner                                           │
     │   3. Broadcast VOTE for winner                             │
     │                                                             │
     └──────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
     ┌────────────────────────────────────────────────────────────┐
     │                                                             │
     │   COMMIT (BFT Quorum)                                       │
     │   ────────────────────                                      │
     │   Count votes for winner                                    │
     │   If votes >= ceil(2/3 * total_nodes):                      │
     │       → Winner authorized to execute                         │
     │       → Generate chained proof hash                          │
     │       → Broadcast COMMIT                                    │
     │                                                             │
     └──────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
     ┌────────────────────────────────────────────────────────────┐
     │                                                             │
     │   EXECUTE                                                   │
     │   ───────                                                   │
     │   Winner executes task (real work)                           │
     │   Generate output hash from actual result                    │
     │   Broadcast RESULT with output_hash                          │
     │                                                             │
     └──────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
     ┌────────────────────────────────────────────────────────────┐
     │                                                             │
     │   VERIFY                                                     │
     │   ───────                                                   │
     │   All agents:                                               │
     │   - Receive RESULT                                          │
     │   - Update local ledger                                     │
     │   - Chain new proof to previous                             │
     │   - Sync with peers on next HELLO                           │
     │                                                             │
     └──────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
                           ┌─────────┐
                           │ COMPLETE│
                           └─────────┘
```

---

## 🔗 Chained Audit Trail (Hive Memory)

### Tamper-Evident Ledger

Every coordination event is recorded in an append-only ledger:

```python
# Genesis block anchors the chain
last_hash = self.completed_ledger[-1] if self.completed_ledger else "GENESIS_BLOCK"

# Each entry chains to the previous
proof_string = f"{last_hash}:{task_id}:{self.pub_key_hex}:Executed"
proof_hash = hashlib.sha256(proof_string.encode()).hexdigest()

self.completed_ledger.append(proof_hash)
self._save_ledger()  # Atomic write to disk
```

### Why This Matters for P2P

In a leaderless system, **who decides what's true?**

Answer: **The chain itself.**

- Modifying any entry breaks all subsequent hashes
- Every node maintains an identical copy
- On startup, nodes sync via SYNC_REQUEST/SYNC_PAYLOAD
- Consensus on ledger state emerges naturally

---

## 🔧 Self-Healing Peer Mesh

### No Manual Configuration

```python
# No peer list. No IP addresses. Just join the multicast group.

# On boot:
asyncio.create_task(self.heartbeat_loop())       # Broadcast HELLO
asyncio.create_task(self.peer_cleanup_loop())   # Remove dead peers
asyncio.create_task(self.request_sync())         # Sync ledger
```

### Automatic Peer Discovery

```python
async def heartbeat_loop(self):
    while True:
        await self.secure_broadcast({
            "type": "HELLO",
            "status": "online"
        })
        await asyncio.sleep(3)
```

### Automatic Failure Recovery

```python
async def peer_cleanup_loop(self):
    while True:
        current_time = time.time()
        dead_peers = [
            peer for peer, last_seen in self.active_peers.items()
            if current_time - last_seen > 10.0
        ]
        
        for peer in dead_peers:
            del self.active_peers[peer]
            print(f"Agent_{peer[:8]} dropped. Swarm Size: {len(self.active_peers) + 1}")
        
        await asyncio.sleep(5)
```

**Result**: The mesh heals itself. Nodes come and go. The swarm adapts. No human intervention.

---

## 🏗️ Architecture Deep Dive

### P2P Mesh Layer (p2p_mesh.py)

```
UDP Multicast (224.1.1.1:5007)
├── Fire-and-forget broadcast
├── Self-echo prevention (sender_pubkey check)
├── Async datagram handling
└── No connection state (truly stateless)
```

### Agent Layer (agent_node.py)

```
┌─────────────────────────────────────────────────────────┐
│                    AUTONOMOUS AGENT                       │
│                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │
│  │   HELLO     │  │   BID       │  │   VOTE      │   │
│  │   Handler   │  │   Handler   │  │   Handler   │   │
│  └─────────────┘  └─────────────┘  └─────────────┘   │
│                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │
│  │  COMMIT     │  │  RESULT     │  │  SYNC       │   │
│  │  Handler    │  │  Handler    │  │  Handler    │   │
│  └─────────────┘  └─────────────┘  └─────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │            COORDINATION ENGINE                    │   │
│  │  • Signature verification                        │   │
│  │  • Nonce deduplication                         │   │
│  │  • Capability filtering                          │   │
│  │  • Dynamic quorum calculation                   │   │
│  │  • Chained ledger management                   │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │            LLM BRAIN (External)                  │   │
│  │  • Bid calculation                              │   │
│  │  • Vickrey pricing                             │   │
│  │  • Capability evaluation                        │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │            EXECUTION ADAPTER                     │   │
│  │  • Real HTTP scraping                           │   │
│  │  • Output hash generation                       │   │
│  │  • Error handling                              │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

### Message Protocol

| Type | Direction | Purpose |
|------|-----------|---------|
| HELLO | Outbound | Peer discovery + heartbeat |
| TASK_ANNOUNCE | Inbound | New task broadcast |
| BID | Bidirectional | Agent bids for task |
| VOTE | Bidirectional | Consensus vote |
| COMMIT | Bidirectional | Winner authorization |
| RESULT | Bidirectional | Execution proof |
| SYNC_REQUEST | Outbound | Request ledger sync |
| SYNC_PAYLOAD | Inbound | Ledger state transfer |

---

## 🚀 Quick Start

### Prerequisites
```bash
pip install -r requirements.txt
```

### Start 3 Agents (Separate Terminals)

```bash
# Terminal 1
python agent_node.py 8001

# Terminal 2
python agent_node.py 8002

# Terminal 3
python agent_node.py 8003
```

### Inject a Task

```bash
# In a new terminal
python mission_injector.py
```

### Watch the Leaderless Coordination

1. **Agents discover each other** via HELLO messages
2. **Task arrives** with capability requirements
3. **Qualified agents bid**, others monitor as validators
4. **All agents vote** after 5-second auction window
5. **BFT quorum reached** (2/3 majority)
6. **Winner executes** real web scrape
7. **RESULT broadcast** with output hash
8. **Ledger converges** identically on all nodes

### Verify Ledger Convergence

```bash
diff ledger_port_8001.json ledger_port_8002.json
diff ledger_port_8002.json ledger_port_8003.json
```

**No differences** = perfect leaderless consensus.

---

## 📊 Why This Architecture Wins

### Against Centralized Systems

| Aspect | Centralized | This System |
|--------|-------------|-------------|
| Single point of failure | Yes | None |
| Scalability | Limited by coordinator | Linear with peers |
| Latency | Round-trip to server | Local multicast |
| Trust model | Trust the coordinator | Trust the math |
| Recovery from failure | Coordinator must recover | Self-healing mesh |

### Against Blockchain Overhead

| Aspect | Typical Blockchain | This System |
|--------|-------------------|-------------|
| Consensus mechanism | Proof-of-Work | BFT Quorum |
| Energy consumption | High | Zero |
| Finality time | Minutes | Seconds |
| Task execution | None | Real work |
| Complexity | High | Low |

### Against Simple P2P

| Aspect | Basic P2P | This System |
|--------|-----------|-------------|
| Cryptographic signing | None | Ed25519 |
| Replay protection | None | Bounded nonce |
| Verifiable audit | None | Chained ledger |
| Failure detection | None | Heartbeat + cleanup |
| Consensus | None | BFT quorum |

---

## 🔬 Technical Decisions

### Why UDP Multicast?

- **Simplicity**: No connection state management
- **Efficiency**: Single packet reaches all peers
- **Speed**: Sub-millisecond delivery on LAN
- **Zero infrastructure**: No discovery server needed

### Why Vickrey Auction?

- **Truthful bidding**: Second-price incentivizes honest报价
- **Optimal allocation**: Cheapest qualified agent wins
- **No manipulation**: Can't bid low to win then raise price

### Why BFT Quorum (2/3)?

- Tolerates up to 1/3 Byzantine (malicious) nodes
- Simple to calculate: `ceil(2/3 * N)`
- Works without knowing total node count ahead of time

### Why Chained Ledger?

- Tamper-evident without Proof-of-Work
- Append-only prevents history rewriting
- Chain links provide causal ordering

---

## 🌍 Real-World Applications

### Decentralized Compute Marketplace
Agents advertise idle GPU/CPU cycles. Tasks negotiate price automatically.

### Autonomous Fleet Coordination
Drones negotiate flight corridors without ATC tower.

### Distributed RAG Systems
Research agents scrape different web sectors simultaneously, sync results.

### Cybersecurity Mesh
AI agents monitor network nodes, reach consensus on threats.

---

## 📁 File Reference

```
track3/
├── agent_node.py         # Core P2P agent
│   ├── NaCl Ed25519 signing
│   ├── BFT quorum consensus
│   ├── Vickrey auction
│   ├── Real execution (requests + BeautifulSoup)
│   ├── Peer discovery + heartbeat
│   └── Chained ledger persistence
│
├── p2p_mesh.py           # P2P transport
│   ├── UDP multicast
│   └── Async datagrams
│
├── llm_brain.py          # AI reasoning
│   └── Gemini 2.5 Flash bidding
│
├── mission_injector.py    # Task source
│   └── Signed task broadcast
│
└── ledger_port_*.json    # Audit trail
```

---

## 🎓 Key Takeaways

1. **Leaderless doesn't mean chaotic** — Deterministic algorithms ensure all nodes reach identical conclusions

2. **No infrastructure is a feature** — UDP multicast + cryptographic signing = coordination anywhere

3. **Security without PKI is possible** — Ephemeral keypairs + zero-trust verification

4. **Real work beats simulation** — Actual web scraping proves end-to-end capability

5. **Self-healing emerges naturally** — Heartbeat + cleanup = mesh resilience

---

## 📜 License

MIT
