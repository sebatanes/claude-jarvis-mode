"""Listens to the microphone and drives Claude Code by voice.

Say "Jarvis, <request>", keep talking, and finish with "send".
Quick commands after "Jarvis": "yes" / "no" / "option two" for permission
prompts, "stop", "repeat", "scrap that", and "shut down" to close Jarvis.
"""
import atexit
import os
import queue
import re
import signal
import subprocess
import sys
import time
import unicodedata

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "jarvis_mode"

import numpy as np
import sounddevice as sd

from . import sounds
from .config import HOME, ON, PIDFILE, api_key, load_config, log

CFG = load_config()
SPEAKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speaker.py")
SR = 16000
BLOCK = 512  # 32 ms, the block size the voice detector expects
WAKE = {w.lower() for w in CFG["wake_words"]}


def norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


# ---------- speaking ----------

_last_spoke = 0.0


def speaking() -> bool:
    """True while Jarvis talks and for 1.5 s afterwards, so it ignores its own echo."""
    global _last_spoke
    try:
        os.kill(int(open(PIDFILE).read().strip()), 0)
        _last_spoke = time.time()
        return True
    except (OSError, ValueError):
        return time.time() - _last_spoke < 1.5


def speak(text: str):
    subprocess.Popen([sys.executable, SPEAKER, "say", text], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_speaking():
    subprocess.run([sys.executable, SPEAKER, "stop"])


# ---------- actions on Claude Code ----------

def osa(script: str):
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode:
        log("osascript error:", r.stderr.strip())


def focus() -> str:
    return f'tell application "{CFG["app"]}" to activate\ndelay 0.3\n'


def send_text(text: str):
    subprocess.run(["pbcopy"], input=text.encode("utf-8"), env={**os.environ, "LANG": "en_GB.UTF-8"})
    osa(focus() + 'tell application "System Events"\n'
        'keystroke "v" using command down\ndelay 0.3\nkey code 36\nend tell')


def press(key: str):
    codes = {"enter": "key code 36", "esc": "key code 53"}
    action = codes.get(key, f'keystroke "{key}"')
    osa(focus() + f'tell application "System Events" to {action}')


# ---------- understanding what was said ----------

YES = {"yes", "yeah", "yep", "yup", "ok", "okay", "sure", "approve", "approved", "go ahead", "confirm",
       "do it", "yes please"}
NO = {"no", "nope", "cancel", "reject", "deny", "escape", "no thanks", "don t"}
SHUT = {"stop", "quiet", "be quiet", "silence", "shush", "shh", "enough", "that s enough"}
REPEAT = {"repeat", "repeat that", "say again", "say that again", "again", "come again"}
QUIT = {"shut down", "shutdown", "power down", "switch off", "goodbye", "goodbye jarvis"}
NUMS = {"one": "1", "won": "1", "two": "2", "to": "2", "too": "2", "three": "3", "four": "4", "for": "4",
        "1": "1", "2": "2", "3": "3", "4": "4"}
SEND = {"send", "sent", "sends", "send it", "zend"}
DISCARD = {"scrap that", "scrap it", "delete that", "clear", "clear that", "discard", "start again",
           "never mind", "cancel that"}
OPTION = re.compile(r"(?:the )?option (\w+)")


def split_wake(text: str):
    """Return (wake word heard, rest of the original text)."""
    words = text.split()
    for i, w in enumerate(words[:4]):
        if norm(w) in WAKE:
            rest = words[i + 1:]
            while rest and norm(rest[0]) in WAKE | {""}:  # "Jarvis, Jarvis, ..."
                rest = rest[1:]
            return True, " ".join(rest).lstrip(" ,.:;!?-")
    return False, text


def is_quick(cmd: str) -> bool:
    n = norm(cmd)
    return n in YES | NO | SHUT | REPEAT | QUIT or bool(OPTION.fullmatch(n))


def split_send(text: str):
    """If the phrase ends in "send", return (the rest, True)."""
    n = norm(text)
    for word in sorted(SEND, key=len, reverse=True):
        if n == word or n.endswith(" " + word):
            keep = len(text.split()) - len(word.split())
            return " ".join(text.split()[:keep]).rstrip(" ,.;:"), True
    return text, False


def handle(cmd: str) -> bool:
    """Carry out a request. Returns False when Jarvis should close."""
    n = norm(cmd)
    log("→", cmd)
    if n in SHUT:
        stop_speaking()
        return True
    stop_speaking()
    if n in QUIT:
        sounds.play("shutdown")
        speak("Right. Shutting down.")
        return False
    if n in REPEAT:
        subprocess.run([sys.executable, SPEAKER, "repeat"])
    elif n in YES:
        press("enter")
        sounds.play("sent")
    elif n in NO:
        press("esc")
        sounds.play("sent")
    elif m := OPTION.fullmatch(n):
        if m.group(1) in NUMS:
            press(NUMS[m.group(1)])
            sounds.play("sent")
    else:
        send_text(cmd[0].upper() + cmd[1:])
        sounds.play("sent")
    return True


# ---------- listening loop ----------

def main():
    from faster_whisper import WhisperModel
    from faster_whisper.vad import get_vad_model

    if load_config().get("tts", "edge") == "elevenlabs" and not api_key():
        log("Warning: no ElevenLabs API key in", os.path.join(HOME, ".env"), "- replies will not be read aloud.")

    log(f"Loading Whisper ({CFG['whisper_model']})…")
    try:
        model = WhisperModel(CFG["whisper_model"], device="mps", compute_type="float16")
    except Exception:
        model = WhisperModel(CFG["whisper_model"], device="cpu", compute_type="int8")
    vad = get_vad_model()

    def voice_prob(window: np.ndarray) -> float:
        return float(np.asarray(vad(window)).reshape(-1)[-1])

    def transcribe(audio: np.ndarray) -> str:
        peak = float(np.max(np.abs(audio)))
        audio = audio * (0.6 / max(peak, 1e-4))  # normalise: Bluetooth headsets arrive quiet
        segs, _ = model.transcribe(audio, language=CFG.get("language", "en"), beam_size=1,
                                   hotwords="Jarvis", condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segs).strip()

    q: "queue.Queue[np.ndarray]" = queue.Queue()

    def callback(indata, frames, t, status):
        q.put(indata[:, 0].copy())

    os.makedirs(HOME, exist_ok=True)
    open(ON, "w").close()
    atexit.register(lambda: os.path.exists(ON) and os.remove(ON))
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))

    blk_s = BLOCK / SR
    silence_blocks = int(CFG.get("silence_seconds", 1.1) / blk_s)
    max_blocks = int(CFG.get("max_seconds", 12) / blk_s)
    ctx = []  # the last ~0.5 s, for the voice detector
    pre, seg, in_speech, quiet, loud = [], [], False, 0, 0
    seg_while_speaking = False
    dictation = None  # phrases collected while you dictate
    last_heard = 0.0

    device = None
    want = CFG.get("input_device", "")
    for i, d in enumerate(sd.query_devices()):
        if want and want.lower() in d["name"].lower() and d["max_input_channels"] > 0:
            device = i
    log("Microphone:", sd.query_devices(device if device is not None else sd.default.device[0])["name"])

    with sd.InputStream(device=device, samplerate=SR, channels=1, dtype="float32", blocksize=BLOCK,
                        callback=callback):
        log('Ready. Say "Jarvis, …" (Ctrl+C to quit)')
        sounds.play("start")

        while True:
            block = q.get()
            if dictation is not None and time.time() - last_heard > CFG.get("dictation_timeout", 120):
                log('(dictation timed out: you never said "send")')
                sounds.play("error")
                dictation = None
            ctx = (ctx + [block])[-16:]
            p = voice_prob(np.concatenate(ctx)) if len(ctx) == 16 else 0.0
            if not in_speech:
                pre = (pre + [block])[-12:]
                loud = loud + 1 if p > 0.5 else 0
                if loud >= 2:
                    in_speech, seg, quiet = True, pre[:], 0
                    seg_while_speaking = speaking()
                continue

            seg.append(block)
            quiet = quiet + 1 if p < 0.35 else 0
            if quiet < silence_blocks and len(seg) < max_blocks:
                continue

            # end of a segment
            in_speech = False
            audio = np.concatenate(seg)
            if len(audio) < SR * 0.4:
                continue
            t0 = time.time()
            text = transcribe(audio)
            log(f"[{len(audio) / SR:.1f}s of audio, {time.time() - t0:.2f}s to transcribe]")
            if not text:
                continue
            woke, rest = split_wake(text)
            now = time.time()

            if seg_while_speaking or speaking():
                # While talking it only reacts to "Jarvis…", so it never hears itself.
                if not woke:
                    continue
                if norm(rest) in SHUT | QUIT:
                    if not handle(rest):
                        break
                    continue
                stop_speaking()  # "Jarvis, …" interrupts and starts dictation

            if dictation is None:
                if not woke:
                    log("(ignored)", text)
                    continue
                if is_quick(rest):
                    if not handle(rest):
                        break
                    continue
                dictation, last_heard = [], now
                log('(dictating… say "send" to send)')
                sounds.play("listening")
                text = rest
            elif woke and norm(rest) in DISCARD:
                dictation = None
                log("(dictation cleared)")
                sounds.play("error")
                continue
            elif woke:
                text = rest

            last_heard = now
            body, send = split_send(text)
            if body:
                dictation.append(body)
                log("  +", body)
                if not send:
                    sounds.play("heard")
            if send:
                msg = " ".join(dictation).strip()
                dictation = None
                if msg:
                    handle(msg)
                else:
                    sounds.play("error")
    time.sleep(2)  # let the goodbye finish


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
