"""Reads Claude Code's replies aloud, streaming the audio: free Edge voices by default, ElevenLabs if configured.

Usage:
  speaker.py hook-stop      (Stop hook: reads the final reply; JSON on stdin)
  speaker.py hook-notify    (Notification hook: announces permission prompts)
  speaker.py say "text"     (speaks and waits until it has finished)
  speaker.py stop           (cuts off whatever is playing)
  speaker.py repeat         (reads the last reply again)

The hooks only speak while the listener is running (the ON file exists).
"""
import json
import os
import re
import signal
import subprocess
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "jarvis_mode"

from . import sounds
from .config import LAST, ON, PIDFILE, api_key, load_config, log
from .edge import EdgeError
from .edge import play as play_edge
from .eleven import ElevenLabsError, sample_rate, stream_speech

CFG = load_config()


# ---------- text clean-up ----------

def clean(t: str) -> str:
    """Turn a Markdown reply into something pleasant to listen to."""
    t = re.sub(r"```.*?```", "\n(I've left a code block on screen.)\n", t, flags=re.S)
    t = re.sub(r"`([^`]*)`", lambda m: m.group(1) if len(m.group(1)) < 30 and "/" not in m.group(1) else "", t)
    t = re.sub(r"!?\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", "a link", t)
    t = re.sub(r"~?(/[\w.\-]+){2,}/?(:\d+)?", "", t)            # file paths
    t = re.sub(r"^\s*(#+|>|[-*+]|\d+\.)\s+", "", t, flags=re.M)   # headings and lists
    t = re.sub(r"^\s*\|.*\|\s*$", "", t, flags=re.M)              # tables
    t = re.sub(r"[*_#|]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{2,}", "\n", t).strip()
    return t[: CFG.get("max_chars", 4000)]


def summarise(t: str, limit: int) -> str:
    """Keep whole sentences up to `limit` characters (always at least one)."""
    out = ""
    for sentence in re.split(r"(?<=[.!?])\s+", t):
        if out and len(out) + len(sentence) + 1 > limit:
            break
        out = f"{out} {sentence}".strip()
    return out


# ---------- playback control ----------

def current_pid():
    try:
        pid = int(open(PIDFILE).read().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def stop():
    pid = current_pid()
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            pass
    try:
        os.remove(PIDFILE)
    except FileNotFoundError:
        pass


def _play(text: str) -> float:
    """Stream `text` to the speakers. Returns seconds until the first audio."""
    if CFG.get("tts", "edge") != "elevenlabs":
        return play_edge(text, CFG)
    import sounddevice as sd

    fmt = CFG.get("output_format", "pcm_22050")
    if not fmt.startswith("pcm_"):
        raise ElevenLabsError(f"output_format must be a pcm_ format for streaming playback, not {fmt}")
    t0 = time.perf_counter()
    first = None
    leftover = b""
    with sd.RawOutputStream(samplerate=sample_rate(fmt), channels=1, dtype="int16") as out:
        for chunk in stream_speech(text, api_key(), CFG):
            if first is None:
                first = time.perf_counter() - t0
            chunk = leftover + chunk
            cut = len(chunk) - len(chunk) % 2      # 16-bit samples: keep whole frames
            out.write(chunk[:cut])
            leftover = chunk[cut:]
    return first or 0.0


def say(text: str):
    """Speak in this process (blocking)."""
    text = clean(text)
    if CFG.get("summary_chars"):
        text = summarise(text, int(CFG["summary_chars"]))
    if not text:
        return
    stop()
    if os.getpid() != os.getpgid(0):
        os.setpgid(0, 0)  # own process group, so "stop" can kill it whole
    with open(PIDFILE, "w") as f:
        f.write(str(os.getpid()))
    try:
        ttfa = _play(text)
        log(f"[voice] {len(text)} chars, first audio after {ttfa * 1000:.0f} ms")
    except (ElevenLabsError, EdgeError) as e:
        log(f"[voice] error: {e}")
        sounds.play("error", wait=True)
    finally:
        if current_pid() in (os.getpid(), None):
            try:
                os.remove(PIDFILE)
            except FileNotFoundError:
                pass


def say_background(text: str):
    """Speak in a separate process, so Claude Code is never held up."""
    if not os.path.exists(ON) or not text.strip():
        return
    subprocess.Popen(
        [sys.executable, os.path.abspath(__file__), "say", text],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


# ---------- hooks ----------

def last_text_from_transcript(path: str) -> str:
    texts = []
    try:
        with open(path) as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                content = (e.get("message") or {}).get("content")
                if e.get("type") == "user":
                    if isinstance(content, str) or any(
                        isinstance(x, dict) and x.get("type") == "text" for x in content or []
                    ):
                        texts = []  # a new request from the user
                elif e.get("type") == "assistant" and isinstance(content, list):
                    texts += [x["text"] for x in content if x.get("type") == "text" and x.get("text")]
    except OSError:
        pass
    return texts[-1] if texts else ""


def hook_stop():
    d = json.load(sys.stdin)
    text = d.get("last_assistant_message")
    if not isinstance(text, str) or not text.strip():
        time.sleep(0.3)  # the transcript is sometimes written a moment later
        text = last_text_from_transcript(d.get("transcript_path", ""))
    if text:
        with open(LAST, "w") as f:
            f.write(text)
        say_background(text)


def hook_notify():
    d = json.load(sys.stdin)
    kind = d.get("notification_type", "")
    msg = d.get("message", "")
    if kind == "idle_prompt" or "waiting for your input" in msg:
        return
    m = re.search(r"permission to use (\S+)", msg)
    if m:
        text = f"I need your permission to use {m.group(1)}. Say yes or no."
    elif "permission" in msg.lower():
        text = "I need your permission. Say yes or no."
    else:
        text = msg
    say_background(text)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "hook-stop":
        hook_stop()
    elif cmd == "hook-notify":
        hook_notify()
    elif cmd == "say":
        say(" ".join(sys.argv[2:]))
    elif cmd == "stop":
        stop()
    elif cmd == "repeat":
        if os.path.exists(LAST):
            say_background(open(LAST).read())
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
