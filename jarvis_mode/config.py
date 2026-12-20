"""Paths, settings and logging shared by the listener and the speaker.

Everything that belongs to one machine (settings, API key, state files, the
virtual environment) lives in ~/.claude-jarvis-mode, not in the repo, so the
plugin can be updated or reinstalled without losing anything.
"""
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.environ.get("JARVIS_HOME", os.path.expanduser("~/.claude-jarvis-mode"))

ON = os.path.join(HOME, "ON")              # exists while the listener runs
PIDFILE = os.path.join(HOME, "speaking.pid")
LAST = os.path.join(HOME, "last.txt")       # last reply, for "repeat"
LOG = os.path.join(HOME, "jarvis.log")
SOUNDS = os.path.join(ROOT, "assets", "sounds")

DEFAULTS = json.load(open(os.path.join(ROOT, "config.example.json")))


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    path = os.path.join(HOME, "config.json")
    if os.path.exists(path):
        with open(path) as f:
            cfg.update(json.load(f))
    return cfg


def api_key() -> str:
    """Read ELEVENLABS_API_KEY from the environment or ~/.claude-jarvis-mode/.env."""
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key
    path = os.path.join(HOME, ".env")
    if os.path.exists(path):
        for line in open(path):
            name, _, value = line.partition("=")
            if name.strip() == "ELEVENLABS_API_KEY":
                return value.strip().strip('"').strip("'")
    return ""


def log(*parts):
    line = time.strftime("%H:%M:%S ") + " ".join(str(p) for p in parts)
    print(line, flush=True)
    try:
        os.makedirs(HOME, exist_ok=True)
        with open(LOG, "a") as f:
            f.write(time.strftime("%Y-%m-%d ") + line + "\n")
    except OSError:
        pass
