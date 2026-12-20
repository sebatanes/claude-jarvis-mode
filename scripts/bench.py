"""Benchmark time to first audio across ElevenLabs models and transports.

  python scripts/bench.py            all models, HTTP and WebSocket
  python scripts/bench.py --http     HTTP streaming only

Reads the same replies (scripts/sample_replies.txt) with each combination,
without playing them, and records time to first audio, total time and the
estimated credits. Results go to bench/results-<date>.csv, and a Markdown
table of medians is printed for the README.
"""
import asyncio
import base64
import csv
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jarvis_mode.config import ROOT, api_key, load_config  # noqa: E402
from jarvis_mode.eleven import SSL, ElevenLabsError, stream_speech  # noqa: E402

MODELS = ["eleven_flash_v2_5", "eleven_turbo_v2_5", "eleven_multilingual_v2"]
# Credits per character. Flash and Turbo cost half on most plans; check your plan.
CREDITS = {"eleven_flash_v2_5": 0.5, "eleven_turbo_v2_5": 0.5, "eleven_multilingual_v2": 1.0}


def run_http(text: str, cfg: dict, key: str):
    t0 = time.perf_counter()
    first = None
    for _ in stream_speech(text, key, cfg):
        if first is None:
            first = time.perf_counter() - t0
    return first, time.perf_counter() - t0


async def _run_ws(text: str, cfg: dict, key: str):
    import websockets

    url = (f"wss://api.elevenlabs.io/v1/text-to-speech/{cfg['voice_id']}/stream-input"
           f"?model_id={cfg['model_id']}&output_format={cfg['output_format']}")
    t0 = time.perf_counter()
    first = None
    async with websockets.connect(url, additional_headers={"xi-api-key": key}, ssl=SSL) as ws:
        await ws.send(json.dumps({"text": " ", "voice_settings": {
            "stability": cfg["stability"], "similarity_boost": cfg["similarity_boost"]}}))
        await ws.send(json.dumps({"text": text + " ", "flush": True}))
        await ws.send(json.dumps({"text": ""}))
        async for message in ws:
            data = json.loads(message)
            if data.get("audio") and first is None and base64.b64decode(data["audio"]):
                first = time.perf_counter() - t0
            if data.get("isFinal"):
                break
    return first, time.perf_counter() - t0


def run_ws(text: str, cfg: dict, key: str):
    return asyncio.run(_run_ws(text, cfg, key))


def main():
    key = api_key()
    base = load_config()
    texts = [t.strip() for t in open(os.path.join(ROOT, "scripts", "sample_replies.txt")) if t.strip()]
    transports = {"http": run_http} if "--http" in sys.argv else {"http": run_http, "websocket": run_ws}

    os.makedirs(os.path.join(ROOT, "bench"), exist_ok=True)
    out = os.path.join(ROOT, "bench", f"results-{time.strftime('%Y-%m-%d')}.csv")
    rows = []
    for model in MODELS:
        cfg = {**base, "model_id": model}
        for name, fn in transports.items():
            for i, text in enumerate(texts, 1):
                try:
                    first, total = fn(text, cfg, key)
                except ElevenLabsError as e:
                    sys.exit(f"Error: {e}")
                except Exception as e:  # a WebSocket hiccup should not lose the run
                    print(f"  {model} {name} #{i}: {e}")
                    continue
                rows.append({"model": model, "transport": name, "reply": i, "chars": len(text),
                             "first_audio_ms": round((first or 0) * 1000), "total_ms": round(total * 1000),
                             "credits": len(text) * CREDITS[model]})
                print(f"  {model:<24} {name:<9} #{i:<2} first audio {rows[-1]['first_audio_ms']:>5} ms")

    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved {out}\n")
    print("| Model | Transport | Median first audio | p90 first audio | Median total | Credits for 10 replies |")
    print("|---|---|---|---|---|---|")
    for model in MODELS:
        for name in transports:
            r = [x for x in rows if x["model"] == model and x["transport"] == name]
            if not r:
                continue
            firsts = sorted(x["first_audio_ms"] for x in r)
            p90 = firsts[min(len(firsts) - 1, int(len(firsts) * 0.9))]
            print(f"| {model} | {name} | {statistics.median(firsts):.0f} ms | {p90} ms | "
                  f"{statistics.median(x['total_ms'] for x in r):.0f} ms | {sum(x['credits'] for x in r):.0f} |")


if __name__ == "__main__":
    main()
