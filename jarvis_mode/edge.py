"""Free voices from Microsoft Edge's online text to speech, through the edge-tts package.

No account or key. The text is sent to Microsoft's service, which returns mp3;
ffmpeg decodes it as it arrives so playback starts before the whole reply is
ready. Without ffmpeg the reply is fetched whole and played with afplay.
"""
import asyncio
import os
import shutil
import subprocess
import tempfile
import threading
import time

RATE = 24000  # edge-tts sends 24 kHz mono mp3


class EdgeError(Exception):
    """An error worth saying out loud: no network, no audio, missing package."""


def _communicate(text: str, cfg: dict):
    try:
        import edge_tts
    except ImportError:
        raise EdgeError("edge-tts is not installed. Run: bin/jarvis setup") from None
    return edge_tts.Communicate(text, cfg.get("edge_voice", "en-GB-OliverNeural"),
                                rate=cfg.get("edge_rate", "+0%"), pitch=cfg.get("edge_pitch", "+0Hz"))


def play(text: str, cfg: dict) -> float:
    """Speak `text`. Returns seconds until the first audio."""
    t0 = time.perf_counter()
    ffmpeg = shutil.which("ffmpeg") or next((p for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg")
                                             if os.path.exists(p)), None)
    try:
        if not ffmpeg:
            return _play_whole(text, cfg, t0)
        return _play_streaming(text, cfg, t0, ffmpeg)
    except EdgeError:
        raise
    except Exception as e:  # network errors, NoAudioReceived, …
        raise EdgeError(f"Edge text to speech failed: {e}") from None


def _play_whole(text, cfg, t0):
    fd, path = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)
    try:
        asyncio.run(_communicate(text, cfg).save(path))
        first = time.perf_counter() - t0
        subprocess.run(["afplay", path], check=False)
        return first
    finally:
        os.remove(path)


def _play_streaming(text, cfg, t0, ffmpeg):
    import sounddevice as sd

    proc = subprocess.Popen([ffmpeg, "-loglevel", "error", "-fflags", "nobuffer", "-probesize", "32", "-analyzeduration", "0", "-f", "mp3", "-i", "pipe:0", "-f", "s16le", "-ac", "1",
                             "-ar", str(RATE), "pipe:1"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    first = [None]

    def pump():
        leftover = b""
        with sd.RawOutputStream(samplerate=RATE, channels=1, dtype="int16") as out:
            while True:
                chunk = proc.stdout.read(4096)
                if not chunk:
                    break
                if first[0] is None:
                    first[0] = time.perf_counter() - t0
                chunk = leftover + chunk
                cut = len(chunk) - len(chunk) % 2      # 16-bit samples: keep whole frames
                out.write(chunk[:cut])
                leftover = chunk[cut:]

    player = threading.Thread(target=pump)
    player.start()

    async def feed():
        async for part in _communicate(text, cfg).stream():
            if part["type"] == "audio":
                proc.stdin.write(part["data"])
                proc.stdin.flush()

    try:
        asyncio.run(feed())
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        player.join()
        proc.wait()
    return first[0] or 0.0


def voices(locale_prefix: str = "en-GB") -> list:
    import edge_tts
    found = asyncio.run(edge_tts.list_voices())
    return [v for v in found if v.get("Locale", "").startswith(locale_prefix)]
