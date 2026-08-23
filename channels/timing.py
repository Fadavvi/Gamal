"""Timing channel receiver - accepts encoded bits via HTTP query timing."""

import time
from fastapi import APIRouter
from utils.log import unified_log

router = APIRouter()  # mounts to main app later
_timing_buffer = {}
_config = {"bit_threshold_ms": 100}


def start(cfg):
    global _config
    _config.update(cfg or {})
    unified_log("Timing channel receiver started", "timing")


def stop():
    pass


def register():
    from channels import register as reg
    reg("timing", start, stop)


@router.get("/_t")
async def timing_endpoint(request):
    """Decode bits from inter-request timing (short=0, long=1)."""
    ip = request.client.host if request.client else "unknown"
    now = time.time()

    _timing_buffer.setdefault(ip, []).append(now)

    buf = _timing_buffer[ip]
    if len(buf) >= 2:
        diff_ms = (buf[-1] - buf[-2]) * 1000
        bit = "1" if diff_ms > _config.get("bit_threshold_ms", 100) else "0"
        unified_log(f"Timing channel bit from {ip}: {bit} ({diff_ms:.1f}ms)", "timing")

    return "", 204
