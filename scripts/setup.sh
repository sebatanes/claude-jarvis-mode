#!/bin/sh
# Creates ~/.claude-jarvis-mode with a virtual environment, a config file and
# an empty .env (only needed if you switch to ElevenLabs voices). Safe to run again: it never overwrites
# your config or key.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
JHOME="${JARVIS_HOME:-$HOME/.claude-jarvis-mode}"
mkdir -p "$JHOME"

# Prefer the python.org build: Homebrew upgrades can delete the Python a venv
# points at, which silently breaks it.
PYTHON=""
for p in /Library/Frameworks/Python.framework/Versions/3.1[0-9]/bin/python3 python3.14 python3.13 python3.12 python3; do
  if command -v "$p" >/dev/null 2>&1; then PYTHON="$p"; fi
  [ -n "$PYTHON" ] && break
done
[ -z "$PYTHON" ] && { echo "Python 3.12 or newer is needed." >&2; exit 1; }

if [ ! -x "$JHOME/venv/bin/python" ]; then
  echo "Creating the virtual environment with $($PYTHON --version)…"
  "$PYTHON" -m venv "$JHOME/venv"
fi
"$JHOME/venv/bin/pip" install --quiet --upgrade pip
"$JHOME/venv/bin/pip" install --quiet -r "$ROOT/requirements.txt"

[ -f "$JHOME/config.json" ] || cp "$ROOT/config.example.json" "$JHOME/config.json"
if [ ! -f "$JHOME/.env" ]; then
  cp "$ROOT/.env.example" "$JHOME/.env"
  chmod 600 "$JHOME/.env"
fi

echo
echo "Done. Next steps:"
echo "  1. Optional: set your microphone and app in $JHOME/config.json"
echo "  2. Voices are free Edge voices; for ElevenLabs set \"tts\": \"elevenlabs\" and paste your key into $JHOME/.env"
echo "  3. Test the voice:  $ROOT/bin/jarvis say \"Good evening. All systems are online.\""
echo "  4. Start listening: $ROOT/bin/jarvis start"
