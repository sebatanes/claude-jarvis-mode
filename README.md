# claude-jarvis-mode

**Hands-free Claude Code.** Say "Jarvis", tell it what you want, say "send", and hear the reply in a British voice.

> **You are on the `edge-tts` branch.** Replies are read with free Microsoft Edge voices through [edge-tts](https://github.com/rany2/edge-tts): no account, no API key, no credits. The text of each reply is sent to Microsoft's online service, and the voice starts about one to two seconds after the reply, slower than ElevenLabs. The [`main` branch](https://github.com/sebatanes/claude-jarvis-mode/tree/main) uses [ElevenLabs](https://elevenlabs.io) by default (better voices, about half a second to first audio, needs a key). This branch can still use ElevenLabs: set `"tts": "elevenlabs"` in the config.

> Unofficial community project. It is not made or endorsed by Anthropic, Microsoft or ElevenLabs. edge-tts uses an unofficial interface to Edge's read-aloud service, which Microsoft can change at any time.

<!-- TODO: 30-second demo GIF or video -->

## What it does

- **Listens locally.** A voice detector and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) run on your Mac; nothing you say leaves the machine until you say "send".
- **Types for you.** Your request is pasted into Claude Code (in Cursor, Terminal or any app you choose) and submitted.
- **Answers out loud.** When Claude Code finishes, a hook sends the reply to Edge's text to speech (or ElevenLabs, if you choose it) and plays the audio as it arrives. Markdown, code blocks, links and file paths are cleaned up first, so it sounds natural.
- **Handles permission prompts by voice.** "Jarvis, yes", "Jarvis, no", "Jarvis, option two".
- **Sounds the part.** Original sci-fi interface sounds, generated once with the ElevenLabs sound effects API.

## How it works

```mermaid
flowchart LR
    Mic[Microphone] --> VAD[Voice detector]
    VAD --> Whisper[faster-whisper<br/>local, en]
    Whisper -->|"Jarvis … send"| App[Claude Code]
    App -->|Stop hook| Clean[Clean up Markdown]
    Clean --> EL[Edge TTS, free<br/>or ElevenLabs]
    EL -->|PCM chunks| Speaker[Speakers]
```

The listener and the speaker are separate processes. The speaker is started by Claude Code's `Stop` and `Notification` hooks, so Claude Code is never held up while it talks, and it only speaks while the listener is running.

## Voice commands

| Say | What happens |
|---|---|
| "Jarvis, refactor the login handler … send" | Dictates across several phrases and sends on "send" |
| "Jarvis, yes" / "Jarvis, no" | Approves or rejects a permission prompt |
| "Jarvis, option two" | Picks an option in a menu |
| "Jarvis, stop" | Cuts off the current reply |
| "Jarvis, repeat" | Reads the last reply again |
| "Jarvis, scrap that" | Clears what you were dictating |
| "Jarvis, shut down" | Closes Jarvis |

Talking over Jarvis with "Jarvis, …" interrupts it.

## Personality

While the listener runs, Claude answers as Jarvis: a calm, dry-witted British butler that leads with the result, keeps replies short enough to hear, and allows itself one understated aside. A `UserPromptSubmit` hook adds that instruction to every message only while Jarvis is on, and the `jarvis-persona` skill holds the full voice guide. Accuracy, safety checks and permission prompts are never traded for the persona. Set how it addresses you with `address` in the config (`""` for none).

## Latency

Time to first audio, measured with `scripts/bench.py` on the same ten replies:

<!-- Paste the table printed by: python scripts/bench.py -->
_Not measured yet._

## Install

Requires macOS, Python 3.12 or newer and Claude Code. [ffmpeg](https://ffmpeg.org) (`brew install ffmpeg`) is recommended so the voice streams; without it each reply is fetched whole and then played. No ElevenLabs account is needed on this branch.

1. In Claude Code, add the plugin:
   ```
   /plugin marketplace add sebatanes/claude-jarvis-mode#edge-tts
   /plugin install claude-jarvis-mode@claude-jarvis-mode
   ```
   If you already added the marketplace from `main`, remove it first with `/plugin marketplace remove claude-jarvis-mode`.
2. Ask Claude Code to "set up Jarvis", or run `bin/jarvis setup` from the plugin folder. It creates `~/.claude-jarvis-mode/` with a virtual environment, `config.json` and `.env`.
3. Nothing to paste: the Edge voices need no key. (Only if you switch to ElevenLabs, paste your [API key](https://elevenlabs.io/app/settings/api-keys) into `~/.claude-jarvis-mode/.env`.)
4. Test the voice: `bin/jarvis say "Good evening. All systems are online."`
5. Say "start Jarvis" to Claude Code, or run `bin/jarvis start`. Grant Accessibility permission to your terminal or editor when macOS asks.

## Configuration

`~/.claude-jarvis-mode/config.json`:

| Key | Default | Meaning |
|---|---|---|
| `app` | `Cursor` | App where Claude Code runs |
| `input_device` | system default | Part of the microphone's name |
| `tts` | `edge` | `edge` (free) or `elevenlabs` |
| `edge_voice` | `en-GB-OliverNeural` | Any Edge voice from `bin/jarvis voices` |
| `edge_rate` | `+5%` | Edge speaking speed |
| `edge_pitch` | `+0Hz` | Edge pitch |
| `voice_id` | Daniel (British) | ElevenLabs voice, from `bin/jarvis voices` with `tts` set to `elevenlabs` |
| `model_id` | `eleven_flash_v2_5` | ElevenLabs model; Flash has the lowest latency |
| `speed` | `1.05` | Speaking speed |
| `summary_chars` | `0` | Read only the first sentences up to this length, to save credits (`0` reads everything) |
| `max_chars` | `4000` | Hard limit per reply |
| `address` | `sir` | How Jarvis addresses you; `""` for no form of address |

## Credits and cost

With the default Edge voices it costs nothing. The rest of this section applies only if you set `tts` to `elevenlabs`.

One character of text costs about one credit on the Multilingual model and about half that on Flash and Turbo. A typical spoken reply is around 500 characters, so heavy daily use can exceed the free plan; `summary_chars: 200` cuts usage by more than half. If the key is missing or the credits run out, Jarvis plays an error sound and explains why in `bin/jarvis log`.

## Interface sounds

```
python scripts/make_sounds.py              # three takes of every sound
python scripts/make_sounds.py pick start 2 # keep take 2 as the start-up sound
```

Until you generate them, Jarvis uses standard macOS sounds. On the ElevenLabs free plan, sounds you generate require attribution to ElevenLabs.

## Project layout

```
.claude-plugin/   plugin and marketplace manifests
hooks/            Stop, Notification and persona (UserPromptSubmit) hooks
skills/jarvis/    the /jarvis skill: set up, start, stop, check
skills/jarvis-persona/  how Claude talks while Jarvis is on
bin/              jarvis command line and hook entry point
jarvis_mode/      listener, speaker and a small ElevenLabs client (standard library only)
scripts/          setup, voices, sounds and benchmark
```

## Licence

MIT
