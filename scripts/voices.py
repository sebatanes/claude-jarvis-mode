"""List the British voices your ElevenLabs account can use, to pick a voice_id."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jarvis_mode.config import api_key  # noqa: E402
from jarvis_mode.eleven import ElevenLabsError, voices  # noqa: E402


def main():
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
