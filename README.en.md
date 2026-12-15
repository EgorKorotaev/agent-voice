# Agent Voice

[Русский](README.md) · **English**

[![Preview v0.2.1](https://img.shields.io/badge/preview-v0.2.1-725AC1)](https://github.com/EgorKorotaev/agent-voice/releases/tag/v0.2.1)
[![Linux x86-64](https://img.shields.io/badge/Linux-x86__64-225B56)](#linux)
[![Windows x64](https://img.shields.io/badge/Windows-x64-0078D4)](#installation)
[![Silero TTS 5.6 · CPU](https://img.shields.io/badge/Silero_TTS-5.6_%C2%B7_CPU-6554C0)](docs/speech.en.md)
[![MCP stdio](https://img.shields.io/badge/MCP-stdio-333333)](docs/agent.en.md)
[![Telegram Bot API](https://img.shields.io/badge/Telegram-Bot_API-229ED9?logo=telegram&logoColor=white)](#telegram)
[![GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-298355)](LICENSE)

Agent Voice gives AI agents a **Russian speaking voice** on Windows x64 and Linux x86-64. Silero synthesizes speech locally on the CPU. The desktop window and browser player highlight words as they play. A script can change the pace, pitch and facial expression, add pauses, and cue emoji.

**Download v0.2.1** · [Windows x64](https://github.com/EgorKorotaev/agent-voice/releases/download/v0.2.1/Agent-Voice-0.2.1-windows-x64.zip) · [Linux x86-64](https://github.com/EgorKorotaev/agent-voice/releases/download/v0.2.1/Agent-Voice-0.2.1-linux-x86_64.tar.gz) · [SHA-256](https://github.com/EgorKorotaev/agent-voice/releases/download/v0.2.1/SHA256SUMS.txt)

[![Слушай. 350 ms. Получилось!](.github/timeline.svg)](examples/performance.json)

In the [sample scene](examples/performance.json) the speaker says “Listen”, pauses for 350 ms and smiles on “It worked!”. Speech is in Russian. Connect [Harness Bridge](https://github.com/EgorKorotaev/harness-bridge) for voice replies from Codex or OpenCode in Telegram.

| I want to… | Start here |
|---|---|
| Hear a sample | [Install](#installation) and [pick a voice](#first-phrase) |
| Let an agent speak | [Connect an MCP client](#connect-an-agent) |
| Send a voice note | [Set up Telegram](#telegram) |
| Build a player | [Get WAV audio and timing data](#api-and-tests) |

Created by [Egor Korotaev](https://github.com/EgorKorotaev). The voice engine, web console and tray app grew out of Lynne2. Early SSML tools were used in WebHex and Lynne. See the [user guide](docs/README.en.md), [MCP examples](docs/agent.en.md), [speech reference](docs/speech.en.md) and [troubleshooting guide](docs/agent.en.md#troubleshooting).

## Installation

Choose the [Windows package](#windows) or the [Linux installation](#linux). See [what changed in 0.2.1](docs/RELEASE.md).

### Windows

**Windows release.** Download `Agent-Voice-…-windows-x64.zip` from **Assets** on the [0.2.1 preview](https://github.com/EgorKorotaev/agent-voice/releases/tag/v0.2.1). Extract it to a permanent folder and run `Install.cmd`. The archive includes the tray app with its .NET runtime, MCP server, skill, Telegram sender and examples. Setup installs Python, CPU dependencies and the Silero model. The desktop window requires Microsoft Edge WebView2 Runtime.

**From source.** Open PowerShell in the repository root. Building the tray app requires the .NET 8 SDK. For browser use, start with Windows x64, PowerShell and `curl.exe`. Choose one setup command.

```powershell
.\setup.ps1                 # Voice, MCP, Telegram and the desktop app
.\setup.ps1 -WithoutTray    # Voice, MCP, Telegram and the browser console
```

If local scripts are blocked, you can run the reviewed installer in a separate process with `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`. Setup uses uv from PATH or downloads a verified version for the current user. It selects Python 3.12, creates `.venv`, installs dependencies from `uv.lock` and downloads `v5_6_ru.pt` from Silero. Setup checks the SHA-256 hashes of the uv archive and model. The model takes about 141 MiB in `%LOCALAPPDATA%\AgentVoice\models`. To reuse a local copy, set `AGENT_VOICE_MODEL` to its absolute path for both setup and the server.

**Updates.** Select **Проверить обновления** (Check for updates) in the tray menu. The app contacts GitHub on demand and displays the version, release notes and download sizes. After confirmation it checks both archives, waits for speech to finish and restarts. It keeps voice and window preferences, the WebView2 profile, adjacent files and the MCP launch path. An update stops if it would replace a manually modified file. In a Git checkout the menu opens the release page instead.

### Linux

Extract `Agent-Voice-0.2.1-linux-x86_64.tar.gz` or open a checkout of this version. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) for your account. After reviewing the [Silero terms](https://github.com/snakers4/silero-models/blob/master/LICENSE), obtain [v5_6_ru.pt](https://models.silero.ai/models/tts/ru/v5_6_ru.pt) separately and place it in `~/.local/share/agent-voice/models/`. Set `AGENT_VOICE_MODEL` to an absolute path for both installation and use if you already have the model elsewhere. Run these commands from the extracted directory.

```sh
sh setup.sh
.venv/bin/agent-voice
```

Setup verifies the model checksum and prepares Python 3.12 with CPU-only dependencies. On a headless machine, leave the server running and open a second terminal. The following example creates a WAV and a timing file without playing audio.

```sh
.venv/bin/python examples/render.py examples/first-phrase.json sample.wav
.venv/bin/python -m unittest discover -s tests
```

Use the absolute path to `.venv/bin/agent-voice-mcp` as the MCP command. For standalone Telegram delivery, follow [Telegram](#telegram) and use `.venv/bin/agent-voice-telegram`. Harness Bridge 0.1.0 handles its own delivery. Select the installed interpreter with `harness-bridge voice auto`. To switch releases, stop Voice, extract the new package into another directory and repeat setup. Reinstall the previous package to roll back. Preferences live in `$XDG_DATA_HOME/agent-voice` or `~/.local/share/agent-voice`. Set `AGENT_VOICE_HOME` to override this location.

If the health check at `http://127.0.0.1:18765/health` fails, verify that the server is running and the port is free. For a missing model, check the file path and checksum. Use an SSH tunnel to access the [web console](http://127.0.0.1:18765/) from another machine. The Windows tray is optional and available on Windows only.

## First phrase

1. Open **Agent Voice** from Start or run `dist\desktop\AgentVoice.Desktop.exe`. Open the console from its tray icon. For browser-only use, run `.\.venv\Scripts\agent-voice.exe` and open the [local console](http://127.0.0.1:18765/).
2. Choose `aidar`, `baya`, `kseniya`, `xenia` or `eugene`. Click **Послушать голос** (Preview voice). The first request loads the model into memory. **Сделать основным** saves the default voice for MCP and Telegram across restarts.
3. Paste the [first phrase](examples/first-phrase.json) into **Сценарий реплики**. Click **Сгенерировать** (Generate), then **Воспроизвести** (Play). Try the [performance example](examples/performance.json) for facial expressions and pauses. The console also controls speed, pitch, automatic stress and the Russian letter ё.

All connected players receive the same speech. Use the tray menu to show the voice window, toggle **Запускать вместе с Windows** (Start with Windows) or select **Выход** (Exit). Preferences live in `%LOCALAPPDATA%\AgentVoice`. If you move the desktop executable away from its parent folder containing `.venv`, set `AGENT_VOICE_PYTHON` to the full Python executable path.

## Connect an agent

Register the stdio command printed by setup in your MCP client. For a checkout at `C:\Tools\agent-voice`, the TOML entry looks like this.

```toml
[mcp_servers.agent-voice]
command = 'C:\Tools\agent-voice\.venv\Scripts\agent-voice-mcp.exe'
```

An explicit `speaker` applies to one call. Otherwise the MCP process uses `AGENT_VOICE_SPEAKER` if set, then the saved default.

If your client supports skills, copy [skills/agent-voice](skills/agent-voice/SKILL.md#english) into its skills directory, such as `~/.codex/skills/` for Codex. Start the tray app or web service and open a player. In a fresh session ask the agent to say “Проверка связи” aloud. Use `voice_status` to check the model and listeners. The `speak` tool reports duration and listener count. Check Windows output and volume separately if you hear nothing.

## Telegram

These settings are for sending directly from Agent Voice. When another application handles delivery and only asks for synthesized audio, keep the bot credentials in that application.

Create a bot through @BotFather and start a chat with it, or add it to a group with permission to send messages. Set `AGENT_VOICE_BOT_TOKEN` and `AGENT_VOICE_CHAT_ID` in the sender's environment. Keep the token out of version control. For a private chat, use the numeric `message.chat.id` from a bot update after /start. A public channel can use its @username.

With the local service running, the following command sends one Ogg/Opus voice note and prints its message ID. Encoding uses libsndfile through Python's soundfile package.

```powershell
.\.venv\Scripts\agent-voice-telegram.exe "Проверка голосовой связи."
```

When both variables are present at MCP startup, `telegram_voice` sends to the same configured destination. If the connection drops, check the chat before retrying to avoid a duplicate. [Telegram sendVoice](https://core.telegram.org/bots/api#sendvoice)

## API and tests

Send this JSON to `POST /api/synthesize` on the local service to get base64-encoded WAV audio, word timings and visual events.

```json
{"performance":{"version":1,"blocks":[{"type":"say","text":"Добрый вечер."}]}}
```

Use `POST /api/speak` to stream a performance in consecutive chunks to players connected at `/ws/playback`. Timing comes from character durations inside the model. When Silero's normalized words cannot be matched reliably to the input, the service keeps the audio and model timings and omits ambiguous events.

Run the test suite from the repository root.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Credits and licensing

From 0.2.0, Agent Voice source code uses [GPL-3.0-only](LICENSE). We chose it so recipients of distributed modifications can inspect, change and share them under the same terms. Versions 0.1.0 through 0.1.2 retain the [MIT notice](LICENSE-MIT). The code can be used commercially. The separately obtained [Silero model](https://github.com/snakers4/silero-models/blob/master/models.yml) has [its own terms](https://github.com/snakers4/silero-models/blob/master/LICENSE), including limits on commercial use. See [third-party notices and build instructions](docs/RELEASE.md).

## Feedback

Heard the wrong stress? Give us a short invented phrase, capitalize the stressed vowel and name the speaker. No recording needed. English and Russian are welcome.

[Report a bug](https://github.com/EgorKorotaev/agent-voice/issues/new?template=01-bug.yml) · [Suggest an idea](https://github.com/EgorKorotaev/agent-voice/issues/new?template=02-idea.yml) · [Pronunciation](https://github.com/EgorKorotaev/agent-voice/issues/new?template=03-speech.yml) · [Contribute](https://github.com/EgorKorotaev/agent-voice/blob/main/CONTRIBUTING.md)
