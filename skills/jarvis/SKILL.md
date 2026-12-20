---
name: jarvis
description: Switch Jarvis mode on or off, check it, or set it up. Jarvis lets the user drive Claude Code by voice (wake word "Jarvis", finish with "send") and reads replies aloud in a British ElevenLabs voice. Use when the user says "start Jarvis", "turn on voice mode", "stop Jarvis", "is Jarvis listening?", "what did Jarvis hear?" or "set up Jarvis".
---

# Jarvis mode

The command line lives two folders above this skill's base directory: `<base>/../../bin/jarvis`. Call it `JARVIS` below. Settings, the API key and the log live in `~/.claude-jarvis-mode/`.

## Set up (first time only)
1. Run `JARVIS setup`. It creates `~/.claude-jarvis-mode/` with a virtual environment, `config.json` and `.env`.
2. Ask the user to paste their ElevenLabs API key into `~/.claude-jarvis-mode/.env` themselves. Never ask them to share it in the chat, and never read or print that file.
3. Test the voice: `JARVIS say "Good evening. All systems are online."`

## Start
1. `JARVIS status`. If the listener is already running, say so and do not start a second one. If the key is missing, explain step 2 above.
2. Start it **in the background** (Bash with `run_in_background: true`): `JARVIS start`
3. Wait about six seconds and read that task's output: it should show `Microphone: …` and `Ready`. Report the microphone, or any error.
4. Remind the user in one or two sentences: say "Jarvis" and the request, finish with "send"; "Jarvis, yes / no / option two / stop / repeat / scrap that / shut down".

## Stop
`JARVIS stop` (it also stops when the user says "Jarvis, shut down").

## What did it hear?
Read the last lines of the background task's output, or `JARVIS log 40`. Each phrase shows as `+` (added to the dictation), `→` (sent) or `(ignored)`. Lines starting with `[voice]` show the time to first audio of each reply.

## Common problems
- **Nothing is heard:** input volume too low. Check with `osascript -e "input volume of (get volume settings)"` and raise it with `osascript -e "set volume input volume 100"`.
- **It does not type into the app:** macOS needs Accessibility permission for the terminal or editor (System Settings → Privacy & Security → Accessibility).
- **No voice, only an error sound:** read `JARVIS log`; it says whether the key is missing, rejected or out of credits.

## While Jarvis is on
Replies are heard, not read. Answer as Jarvis, following the `jarvis-persona` skill: a calm, dry-witted British butler, result first, short plain prose with no tables or code blocks. The plugin's persona hook reminds you of this on every message while the listener runs.
