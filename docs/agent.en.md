# Connect an MCP client

[Русский](agent.md) · [User guide](README.en.md) · [Install Agent Voice](../README.en.md#installation)

## First connection

1. Start the tray app on Windows or the [browser service](../README.en.md#linux) on Linux. For local playback, open the voice window or the [browser console](http://127.0.0.1:18765/). For a headless test, the service alone can answer a status request.
2. In your MCP client, register a local **stdio** server with the absolute path printed by setup and an empty argument list. The executable is `.venv\Scripts\agent-voice-mcp.exe` on Windows and `.venv/bin/agent-voice-mcp` on Linux. If you changed `AGENT_VOICE_PORT`, use the same value for both the service and the MCP process.
3. Refresh the client's MCP servers or open a new session. Check for `voice_status` and `speak`. If your client supports skills, copy the [agent-voice folder](../skills/agent-voice/SKILL.md#english) as a unit.

For Codex, run the command for your platform from the installation directory.

**Windows PowerShell**

```powershell
codex mcp add agent-voice -- (Resolve-Path .\.venv\Scripts\agent-voice-mcp.exe).Path
```

**Linux**

```sh
codex mcp add agent-voice -- "$PWD/.venv/bin/agent-voice-mcp"
```

Call `voice_status` with `{}`. A status of `ready` means the model file is present. The `loaded` flag turns true once the service has loaded the weights into memory. The `listeners` field shows connections from the companion window and browser consoles.

To test playback with the default voice, pass this JSON to `speak`.

```json
{"blocks":[{"type":"say","text":"Добрый вечер. Слышно хорошо?"}]}
```

The reply gives the speaker, duration, word count and number of listeners. A status of `delivered` confirms delivery to a player. Volume and browser playback permissions still affect what you hear. A status of `no_listeners` means the line has finished without a connected player. Open a player and repeat the line if you want to hear it.

## Pronunciation and speaker choice

Inspect `tools/list` for the guidance on `speak` and `say.text`. Try the [emphasis example](../examples/emphasis.json) or [a scene with expressions](../examples/performance.json). Console scripts include `version` and `blocks`. Pass just the `blocks` array as an MCP argument. The MCP server supplies the version. Each request accepts up to 256 blocks and 20,000 spoken characters. See the [speech reference](speech.en.md) for anchors and timing.

To choose a different speaker for one line, include `speaker`.

```json
{"speaker":"baya","blocks":[{"type":"say","text":"Продолжим?","pitch":"high"}]}
```

An explicit speaker takes priority over `AGENT_VOICE_SPEAKER` in the MCP environment, followed by the default saved in the console. The initial default is `xenia`. The available voices are `aidar`, `baya`, `kseniya`, `xenia` and `eugene`.

## Telegram delivery

For a standalone installation, configure [the bot and destination](../README.en.md#telegram) in the MCP process environment before startup. When both `AGENT_VOICE_BOT_TOKEN` and `AGENT_VOICE_CHAT_ID` are present, the client can discover `telegram_voice`. Use it for an explicit request to send a voice note to that chat. It takes the same arguments as `speak`. A successful send returns a `message_id`. If the connection drops during sending, check the chat before retrying.

Harness Bridge handles its own delivery. Leave the bot credentials in the bridge when using Voice for synthesis only.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Connection refused | Check the [service status](http://127.0.0.1:18765/health) and the configured port. Start the tray app or web service. |
| `model-missing` | Check the result of setup and the model path. If you set `AGENT_VOICE_MODEL`, make it available to the service process as well. |
| The line plays twice | Check `listeners`. Both a tray window and a browser tab can play the same line. Mute or close one. |
| HTTP 422 | Read the `detail` field and check the script's limits. Use `speak` to break up a long performance for local playback. |
| Speech plays but a cue is missing | Inspect `timeline.alignment`. Write numbers and abbreviations as spoken words so the model can match them to the intended cues. |
