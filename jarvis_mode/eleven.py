"""Small ElevenLabs client built on the standard library.

Only three calls are needed: streaming text to speech, sound effect
generation and listing voices. Keeping it on urllib means the hooks start fast
and there is one dependency fewer to install.
"""
import json
import ssl
import urllib.error
import urllib.request

API = "https://api.elevenlabs.io/v1"


def _ssl_context():
    """python.org builds of Python ship without CA certificates; certifi fills the gap."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


SSL = _ssl_context()


class ElevenLabsError(Exception):
    """An error worth saying out loud: missing key, no credits, bad voice."""

    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.status = status
        self.code = code


def _request(method: str, path: str, key: str, body=None, query: str = ""):
    if not key:
        raise ElevenLabsError("No ElevenLabs API key. Add ELEVENLABS_API_KEY to ~/.claude-jarvis-mode/.env",
                              code="missing_api_key")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}{path}{query}", data=data, method=method, headers={
        "xi-api-key": key,
        "Content-Type": "application/json",
    })
    try:
        return urllib.request.urlopen(req, timeout=30, context=SSL)
    except urllib.error.HTTPError as e:
        raise _explain(e) from None
    except urllib.error.URLError as e:
        raise ElevenLabsError(f"Could not reach ElevenLabs: {e.reason}", code="network") from None


def _explain(e: urllib.error.HTTPError) -> ElevenLabsError:
    try:
        detail = json.loads(e.read().decode()).get("detail", {})
    except Exception:
        detail = {}
    if isinstance(detail, str):
        detail = {"message": detail}
    code = detail.get("status") or detail.get("code") or ""
    msg = detail.get("message") or e.reason
    if code == "quota_exceeded":
        msg = "ElevenLabs credits have run out for this month."
    elif e.code == 401:
        msg = f"ElevenLabs rejected the API key ({msg})."
    return ElevenLabsError(msg, status=e.code, code=code)


def stream_speech(text: str, key: str, cfg: dict, chunk_size: int = 4096):
    """Yield raw audio bytes as they arrive from the streaming endpoint."""
    body = {
        "text": text,
        "model_id": cfg["model_id"],
        "voice_settings": {
            "stability": cfg.get("stability", 0.5),
            "similarity_boost": cfg.get("similarity_boost", 0.75),
            "speed": cfg.get("speed", 1.0),
        },
    }
    query = f"?output_format={cfg.get('output_format', 'pcm_22050')}"
    with _request("POST", f"/text-to-speech/{cfg['voice_id']}/stream", key, body, query) as resp:
        while True:
            chunk = resp.read(chunk_size)
            if not chunk:
                break
            yield chunk


def sound_effect(prompt: str, key: str, seconds: float = 1.0, influence: float = 0.6) -> bytes:
    """Generate one sound effect from a text prompt and return it as mp3 bytes."""
    body = {"text": prompt, "duration_seconds": seconds, "prompt_influence": influence}
    with _request("POST", "/sound-generation", key, body) as resp:
        return resp.read()


def voices(key: str) -> list:
    with _request("GET", "/voices", key) as resp:
        return json.load(resp).get("voices", [])


def sample_rate(output_format: str) -> int:
    """pcm_22050 -> 22050."""
    try:
        return int(output_format.split("_")[1])
    except (IndexError, ValueError):
        return 22050
