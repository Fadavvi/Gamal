"""ICMP raw socket receiver - detects p0s protocol signatures and generic tunnel payloads."""

import os
import socket
import struct
import threading

from utils.log import unified_log

_config = {"enabled": False}
_socket = None
_running = False


def start(cfg):
    global _config, _socket, _running
    _config.update(cfg or {})
    _socket = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    _socket.bind(("0.0.0.0", 0))
    _running = True
    os.makedirs("received/icmp", exist_ok=True)
    unified_log("ICMP receiver started (raw socket)", "icmp")

    threading.Thread(target=_receiver_loop, daemon=True).start()


def stop():
    global _running
    _running = False
    if _socket:
        _socket.close()
    unified_log("ICMP receiver stopped", "icmp")


def receive(packet_bytes):
    """Called with raw IP+ICMP packet bytes."""
    # Validate minimum packet size before slicing (IP header 20 + ICMP header 8 = 28)
    if len(packet_bytes) < 28:
        unified_log(f"Received ICMP packet too small ({len(packet_bytes)} bytes), ignoring", "icmp")
        return {}
    payload = packet_bytes[28:]  # skip IP header (20) + ICMP header (8)
    if payload[:4] == b"P0S!":
        return decode_p0s_payload(payload[4:])
    return {"raw": payload.hex(), "length": len(payload)}


def _receiver_loop():
    """Continuously receive ICMP packets."""
    while _running:
        try:
            data, addr = _socket.recvfrom(1500)
            if data:
                result = receive(data)
                if result and result.get("data"):
                    session = addr[0].replace(".", "_")
                    out_dir = os.path.join("received", "icmp", session)
                    os.makedirs(out_dir, exist_ok=True)
                    out_file = os.path.join(out_dir, f"packet_{len(os.listdir(out_dir))}.bin")
                    with open(out_file, "wb") as f:
                        f.write(bytes.fromhex(result["data"]))
                    unified_log(f"ICMP data saved to {out_file}", "icmp")
        except OSError:
            break


def decode_p0s_payload(data):
    """Decode p0s protocol payload.

    Protocol format: magic(4) + flags(1) + seq(2) + data...
    """
    if len(data) < 3:
        return {}
    flags = data[0]
    seq, = struct.unpack("!H", data[1:3])
    payload_data = data[3:]
    unified_log(f"p0s packet: flags=0x{flags:02x} seq={seq} size={len(payload_data)}", "icmp")
    return {
        "protocol": "p0s",
        "flags": flags,
        "seq": seq,
        "data": payload_data.hex(),
    }


def register():
    from channels import register as reg
    reg("icmp", start, stop, receive)
