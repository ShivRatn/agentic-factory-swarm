# FILE: agentic_factory_swarm/p2p_mesh.py
import asyncio
import socket
import json
import struct

MULTICAST_GROUP = '224.1.1.1'
MULTICAST_PORT = 5007

class P2PMeshNode:
    def __init__(self, pub_key_hex, message_handler):
        self.pub_key_hex = pub_key_hex  # We now use the Public Key as the network ID
        self.message_handler = message_handler
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        try:
            envelope = json.loads(data.decode('utf-8'))
            # Ignore our own broadcasts using our public key
            if envelope.get("sender_pubkey") != self.pub_key_hex:
                asyncio.create_task(self.message_handler(envelope))
        except Exception as e:
            pass # Ignore malformed packets quietly

    async def broadcast(self, envelope):
        """Broadcasts a PRE-SIGNED cryptographic envelope."""
        data = json.dumps(envelope).encode('utf-8')
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.sendto(data, (MULTICAST_GROUP, MULTICAST_PORT))
        sock.close()

async def create_p2p_listener(pub_key_hex, handler):
    loop = asyncio.get_running_loop()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(('', MULTICAST_PORT))

    mreq = struct.pack("4sl", socket.inet_aton(MULTICAST_GROUP), socket.INADDR_ANY)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)

    transport, protocol = await loop.create_datagram_endpoint(
        lambda: P2PMeshNode(pub_key_hex, handler),
        sock=sock
    )
    return transport, protocol