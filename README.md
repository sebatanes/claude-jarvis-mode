# claude-jarvis-mode

**Hands-free Claude Code.** Say "Jarvis", tell it what you want, say "send", and hear the reply in a British voice from [ElevenLabs](https://elevenlabs.io), streamed so it starts talking almost at once.

> Unofficial community project. It is not made or endorsed by Anthropic or ElevenLabs.

> **No ElevenLabs account?** The [`edge-tts` branch](https://github.com/sebatanes/claude-jarvis-mode/tree/edge-tts) reads replies with free Microsoft Edge voices: no key, no credits. The voices sound less natural and start about one to two seconds after the reply. Install it with `/plugin marketplace add sebatanes/claude-jarvis-mode#edge-tts`.

<!-- TODO: 30-second demo GIF or video -->

## What it does

- **Listens locally.** A voice detector and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) run on your Mac; nothing you say leaves the machine until you say "send".
- **Types for you.** Your request is pasted into Claude Code (in Cursor, Terminal or any app you choose) and submitted.
- **Answers out loud.** When Claude Code finishes, a hook sends the reply to the ElevenLabs streaming API and plays the audio as it arrives. Markdown, code blocks, links and file paths are cleaned up first, so it sounds natural.
- **Handles permission prompts by voice.** "Jarvis, yes", "Jarvis, no", "Jarvis, option two".
- **Sounds the part.** Original sci-fi interface sounds, generated once with the ElevenLabs sound effects API.

## How it works

```mermaid
flowchart LR
    Mic[Microphone] --> VAD[Voice detector]
    VAD --> Whisper[faster-whisper<br/>local, en]
    Whisper -->|"Jarvis … send"| App[Claude Code]
    App -->|Stop hook| Clean[Clean up Markdown]
    Clean --> EL[ElevenLabs<br/>streaming TTS]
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

Requires macOS, Python 3.12 or newer, Claude Code and an ElevenLabs account (the free plan works for trying it out).

1. In Claude Code, add the plugin:
   ```
   /plugin marketplace add sebatanes/claude-jarvis-mode
   /plugin install claude-jarvis-mode@claude-jarvis-mode
   ```
2. Ask Claude Code to "set up Jarvis", or run `bin/jarvis setup` from the plugin folder. It creates `~/.claude-jarvis-mode/` with a virtual environment, `config.json` and `.env`.
3. Paste your [ElevenLabs API key](https://elevenlabs.io/app/settings/api-keys) into `~/.claude-jarvis-mode/.env`.
4. Test the voice: `bin/jarvis say "Good evening. All systems are online."`
5. Say "start Jarvis" to Claude Code, or run `bin/jarvis start`. Grant Accessibility permission to your terminal or editor when macOS asks.

## Configuration

`~/.claude-jarvis-mode/config.json`:

| Key | Default | Meaning |
|---|---|---|
| `app` | `Cursor` | App where Claude Code runs |
| `input_device` | system default | Part of the microphone's name |
| `voice_id` | Daniel (British) | Any voice from `bin/jarvis voices` |
| `model_id` | `eleven_flash_v2_5` | ElevenLabs model; Flash has the lowest latency |
| `speed` | `1.05` | Speaking speed |
| `summary_chars` | `0` | Read only the first sentences up to this length, to save credits (`0` reads everything) |
| `max_chars` | `4000` | Hard limit per reply |
| `address` | `sir` | How Jarvis addresses you; `""` for no form of address |

## Credits and cost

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
