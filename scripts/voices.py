"""List British voices for the engine in use: Edge (edge_voice) or ElevenLabs (voice_id)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jarvis_mode.config import api_key, load_config  # noqa: E402
from jarvis_mode.eleven import ElevenLabsError, voices  # noqa: E402


def edge_main():
    from jarvis_mode import edge
    for v in edge.voices("en-GB"):
        print(f"{v['ShortName']:<24} {v.get('Gender', ''):<7} {', '.join(v.get('VoiceTag', {}).get('VoicePersonalities', []))}")
    print('\nSet one as "edge_voice" in ~/.claude-jarvis-mode/config.json')


def main():
    if load_config().get("tts", "edge") != "elevenlabs":
        return edge_main()
    try:
        found = voices(api_key())
    except ElevenLabsError as e:
        sys.exit(f"Error: {e}")
    british = [v for v in found if "brit" in str(v.get("labels", {}).get("accent", "")).lower()]
    for v in british or found:
        labels = v.get("labels", {})
        print(f"{v['voice_id']}  {v['name']:<12} {labels.get('gender', ''):<7} "
              f"{labels.get('age', ''):<12} {labels.get('description', labels.get('descriptive', ''))}")
    if not british:
        print("\n(No voice is labelled British; showing all of them.)")
    print('\nSet one as "voice_id" in ~/.claude-jarvis-mode/config.json')


if __name__ == "__main__":
    main()
