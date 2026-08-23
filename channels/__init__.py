"""Channel registry - each channel registers itself via register()."""

import os

_registered = []


def register(name, start_fn, stop_fn, receive_fn=None, send_fn=None):
    _registered.append({
        "name": name,
        "start": start_fn,
        "stop": stop_fn,
        "receive": receive_fn,
        "send": send_fn,
    })


def get_all():
    return _registered


def _discover_modules():
    """Scan the channels/ package directory and return module names."""
    pkg_dir = os.path.dirname(__file__)
    return sorted(
        f[:-3] for f in os.listdir(pkg_dir)
        if f.endswith('.py') and f != '__init__.py'
    )


def start_all(config):
    """Start all channels enabled in config dict.

    Channels are discovered dynamically by scanning the channels/ directory.
    Each channel module should define a ``register()`` that calls back into
    this function's ``register()`` - adding a new channel only requires a
    file and its own register() call, no central list updates needed.
    """
    for mod_name in _discover_modules():
        cfg = (config or {}).get('channels', {}).get(mod_name, {})
        if not cfg.get('enabled', False):
            continue
        try:
            module = __import__(f'.{mod_name}', fromlist=['start'])
            if hasattr(module, 'start'):
                module.start(cfg)
            if hasattr(module, 'register'):
                module.register()  # channel self-registers
            else:
                register(
                    mod_name,
                    module.start,
                    getattr(module, 'stop', lambda: None),
                    getattr(module, 'receive', None),
                    getattr(module, 'send', None),
                )
        except Exception as e:
            unified_log(f"Failed to start channel '{mod_name}': {e}", "channels")


def exfil(filepath, channels=None):
    """Exfiltrate a file through available channel senders.

    Args:
        filepath: Path to the file to send.
        channels: Optional list of channel names (e.g. ['cloud']). None = all senders.

    Returns: dict mapping channel name -> result status.
    """
    if not os.path.isfile(filepath):
        return {"error": f"File not found: {filepath}"}

    targets = _registered if channels is None else [c for c in _registered if c["name"] in channels]
    results = {}
    for ch in targets:
        if not ch.get("send"):
            continue
        try:
            results[ch["name"]] = ch["send"](filepath)
        except Exception as e:
            results[ch["name"]] = {"status": "error", "error": str(e)}
    return results


def stop_all():
    """Stop all started channels."""
    for ch in _registered:
        if ch.get('stop'):
            try:
                ch['stop']()
            except Exception as e:
                print(f"[gamal] Error stopping channel '{ch['name']}': {e}")
