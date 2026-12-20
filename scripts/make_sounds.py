"""Generate Jarvis's interface sounds with the ElevenLabs sound effects API.

  python scripts/make_sounds.py              three takes of every sound
  python scripts/make_sounds.py heard 2      two takes of one sound
  python scripts/make_sounds.py pick heard 2 use take 2 as the "heard" sound

Takes go to assets/sounds/candidates/ (not committed); the chosen ones are
copied to assets/sounds/<moment>.mp3. Each sound is made once, so playing it
never costs credits. The prompts describe original sounds: nothing is copied
from any film.
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jarvis_mode.config import SOUNDS, api_key  # noqa: E402
from jarvis_mode.eleven import ElevenLabsError, sound_effect  # noqa: E402

STYLE = ("clean futuristic holographic computer interface sound, soft metallic shimmer, "
         "high-tech AI assistant, crisp, no music, no voice")

PROMPTS = {
    "start": (f"Power-up sequence of an AI assistant coming online: rising digital sweep "
              f"ending in a bright confident chime. {STYLE}", 1.8),
    "listening": (f"Short soft two-note rising beep, the assistant is now listening. {STYLE}", 0.6),
    "heard": (f"Tiny subtle single blip acknowledging input, very short and quiet. {STYLE}", 0.5),
    "sent": (f"Quick satisfying confirmation swoosh with a light ping, message sent. {STYLE}", 0.7),
    "error": (f"Low gentle descending double tone, polite error warning, not harsh. {STYLE}", 0.8),
    "shutdown": (f"Power-down: soft descending digital sweep fading to silence. {STYLE}", 1.5),
}

CANDIDATES = os.path.join(SOUNDS, "candidates")


def generate(moment: str, takes: int):
    prompt, seconds = PROMPTS[moment]
    os.makedirs(CANDIDATES, exist_ok=True)
    for i in range(1, takes + 1):
        path = os.path.join(CANDIDATES, f"{moment}_{i}.mp3")
        with open(path, "wb") as f:
            f.write(sound_effect(prompt, api_key(), seconds=seconds))
        print(f"  {path}")


def pick(moment: str, take: int):
    src = os.path.join(CANDIDATES, f"{moment}_{take}.mp3")
    if not os.path.exists(src):
        sys.exit(f"No such take: {src}")
    shutil.copy(src, os.path.join(SOUNDS, f"{moment}.mp3"))
    print(f"{moment} -> take {take}")
    subprocess.run(["afplay", "-v", "2", src])


def main():
    args = sys.argv[1:]
    try:
        if args[:1] == ["pick"] and len(args) == 3:
            pick(args[1], int(args[2]))
        elif args and args[0] in PROMPTS:
            generate(args[0], int(args[1]) if len(args) > 1 else 3)
        elif not args:
            for moment in PROMPTS:
                print(moment)
                generate(moment, 3)
            print("\nListen with: afplay assets/sounds/candidates/start_1.mp3")
            print("Choose with: python scripts/make_sounds.py pick start 1")
        else:
            print(__doc__)
    except ElevenLabsError as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
