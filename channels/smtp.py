"""SMTP relay receiver - listens for incoming emails with exfiltrated data.

Uses aiosmtpd to receive emails and extracts encrypted attachments,
auto-decrypts if GPG key is configured.
"""

import os
import re
import base64
from utils.log import unified_log
from utils.crypto import decrypt_data

_config = {"port": 25, "gpg_key_path": None, "crypto_key": b""}
_controller = None
_running = False


def start(cfg):
    global _config, _controller, _running
    _config.update(cfg or {})
    os.makedirs("received/smtp", exist_ok=True)
    crypto_status = "enabled" if _config.get("crypto_key") else "disabled (no key configured)"
    unified_log(
        "SMTP receiver started on port {} (encryption: {})".format(
            _config["port"], crypto_status
        ),
        "smtp",
    )
    # Simple approach: use aiosmtpd or listen manually
    _running = True

    import asyncio
    try:
        from aiosmtpd.controller import Controller
        from aiosmtpd.handlers import Message

        def handler(message):
            _process_email(message)

        _controller = Controller(handler, hostname="0.0.0.0", port=_config["port"])
        _controller.start()
    except ImportError:
        unified_log("aiosmtpd not installed - SMTP receiver will use manual mode", "smtp")


def stop():
    global _running
    _running = False
    if _controller and hasattr(_controller, "stop"):
        _controller.stop()
    unified_log("SMTP receiver stopped", "smtp")


def receive(data):
    """Called with raw email data for manual processing."""
    return _process_email_raw(data)


def _process_email(message):
    """Process incoming SMTP email (aiosmtpd handler)."""
    from aiosmtpd.messages import Message as AioMsg
    msg = message if hasattr(message, "as_string") else AioMsg(message)

    sender = ""  # extract sender from message headers
    filename = "email_body.txt"
    body = b""

    for part in msg.walk():
        content_type = part.get_content_type()
        disposition = part.get("Content-Disposition") or ""

        if "attachment" in disposition:
            filename = part.get_filename() or "attachment.bin"
            payload = part.get_payload(decode=True) or b""
            if _config.get("gpg_key_path"):
                body = _try_decrypt(payload)
            else:
                body = payload
        elif content_type == "text/plain":
            payload = part.get_payload(decode=True) or b""
            body = payload

    out_dir = os.path.join("received", "smtp")
    out_file = os.path.join(out_dir, filename.replace("/", "_"))
    with open(out_file, "wb") as f:
        f.write(body)
    unified_log(f"Email attachment saved to {out_file}", "smtp")
    return {"saved": out_file}


def _process_email_raw(data):
    """Process raw email data (string or bytes)."""
    # Extract filename from Content-Disposition if present
    filename_match = re.search(r'filename="([^"]+)"', str(data))
    filename = filename_match.group(1) if filename_match else "raw_email.txt"

    out_dir = os.path.join("received", "smtp")
    out_file = os.path.join(out_dir, f"{os.urandom(4).hex()}_{filename}")

    with open(out_file, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode())

    unified_log(f"Raw email saved to {out_file}", "smtp")
    return {"saved": out_file}


def _try_decrypt(payload):
    """Try GPG or AES decryption."""
    crypto_key = _config.get("crypto_key")
    if not crypto_key:
        unified_log(
            "Decryption skipped: no crypto_key configured. Set it in config.yaml or via --crypto-key",
            "smtp",
        )
        return payload

    try:
        from utils.crypto import decrypt_data
        return decrypt_data(payload, crypto_key)[: len(payload)]
    except Exception as exc:
        unified_log(f"Decryption failed - returning plaintext ({exc})", "smtp")
        return payload


def register():
    from channels import register as reg
    reg("smtp", start, stop, receive)
