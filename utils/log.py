"""Unified logging - simple function that appends to gamal.log."""

_log_file = "gamal.log"


def set_log_file(path):
    global _log_file
    _log_file = path


def unified_log(msg, channel="default"):
    """Write a log message with timestamp and optional channel tag."""
    from datetime import datetime as date
    line = f"[{date.now().strftime('%Y-%m-%d %H:%M:%S')}] [{channel.upper():<8}] {msg}\n"
    try:
        with open(_log_file, "a") as f:
            f.write(line)
    except OSError:
        pass  # silently ignore if file can't be opened


def log_to_file(filepath, msg):
    """Write directly to a specific file (preserves original gamal.py behavior)."""
    try:
        with open(filepath, "a") as f:
            f.write(msg + "\n")
    except OSError:
        pass
