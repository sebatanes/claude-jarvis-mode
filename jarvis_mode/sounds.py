"""Interface sounds. Uses the generated ones in assets/sounds when present,
and plain macOS system sounds until you have made your own."""
import os
import subprocess

from .config import SOUNDS

# moment -> (system sound fallback, volume)
FALLBACK = {
    "start": ("Submarine", 5),
    "listening": ("Hero", 6),
    "heard": ("Ping", 5),
    "sent": ("Glass", 6),
    "error": ("Basso", 5),
    "shutdown": ("Bottle", 5),
}
MOMENTS = list(FALLBACK)


def play(moment: str, wait: bool = False):
    for ext in ("mp3", "wav", "aiff"):
        path = os.path.join(SOUNDS, f"{moment}.{ext}")
        if os.path.exists(path):
            cmd = ["afplay", "-v", "2", path]
            break
    else:
        name, vol = FALLBACK.get(moment, ("Ping", 4))
        cmd = ["afplay", "-v", str(vol), f"/System/Library/Sounds/{name}.aiff"]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if wait:
        proc.wait()
