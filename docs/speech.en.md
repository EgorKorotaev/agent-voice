# Speech, subtitles and visual cues

[Русский](speech.md) · [User guide](README.en.md) · [MCP examples](agent.en.md)

A performance contains an ordered list of blocks. A `say` block carries Russian text, a `pause` sets a duration, and an `event` cues a visual change. The console accepts a JSON object with `version` and `blocks`. For MCP, pass the same array in the `blocks` argument. See [the complete scene](../examples/performance.json).

## Control the voice

| Goal | Example or allowed values |
|---|---|
| Speak normally | `{"type":"say","text":"Добрый вечер."}` |
| Change speed | Set `rate` on a `say` block to `slow`, `medium`, `fast` or `x-fast`. |
| Change pitch | Set `pitch` to `x-low`, `low`, `medium`, `high` or `x-high`. |
| Insert a pause | `{"type":"pause","ms":350}` accepts an integer from 1 to 10,000 milliseconds. |
| Clarify pronunciation | Write `ё` where appropriate. Put `+` immediately before the stressed vowel when necessary. |
| Focus a question | Compare `Это *ты* звонил?` (was it you?) with `Это ты *звонил*?` (did you call?). |
| Emphasize a correction | `Я приду **завтра**.` puts the emphasis on tomorrow. |
| Exclaim | `Получилось!` means “It worked!” |

Ordinary narration can stay plain. Try [the three intonation examples](../examples/emphasis.json) to hear how emphasis changes the meaning. The console applies global options to the whole line. HTTP options include `put_accent` and `put_yo` (both enabled by default), `intensity` from 0 to 3 (default 3) and `sample_rate` of 8000, 24000 or 48000 Hz (default 48000).

Agent Voice escapes `say.text` as text and generates [Silero SSML](https://github.com/snakers4/silero-models/wiki/SSML) from the blocks. Use a separate pause block for silence. Inspect `effective_ssml` in the response to see how the service translated your script.

## Time the visuals

Choose an `expression` value from `neutral`, `joy`, `warm`, `sad`, `angry`, `surprised`, `sleepy`, `serious` and `still`. An `emoji_burst` displays the symbol in `value`. These effects belong to the player. To change the sound as well, adjust the pitch, speed or wording.

Place an event before a word with `next_start` to fire at its start. To wait for the word to finish, place the event after it with `previous_end`. The [sample scene](../examples/performance.json) ends with this cue.

```json
{"type":"event","kind":"emoji_burst","value":"✨","anchor":"previous_end"}
```

The service derives word boundaries from the model's character durations and uses those boundaries to place the cues. In one recording with `xenia`, the serious expression appeared at 0.0625 seconds on “Слушай”, joy at 1.125 seconds on “Получилось”, and the sparkle at 2.0375 seconds. The recording lasted 2.0875 seconds. Always use the timeline returned with your own audio, since another voice or speed can change these times.

| Response field | Use |
|---|---|
| `audio.data` | Decode the Base64 string to a 16-bit PCM WAV. |
| `audio.duration_seconds` | Read the total duration. |
| `timeline.words[]` | Show each `word` from `start_seconds` to `end_seconds`. |
| `timeline.events[]` | Apply `kind` and `value` when playback reaches `time_seconds`. |
| `timeline.alignment` | `exact` means a successful match. With `silero_only` the recording keeps the model's words and timings and omits ambiguous cues. |
| `effective_ssml` and `options` | Check the generated markup, speaker and synthesis settings. |

In a browser, follow `audio.currentTime`, starting from zero for each new WAV. The example player groups short subtitle phrases and interpolates the appearance of letters between the word boundaries.

## Export a recording

Start the local service. From the installation directory, run the example for your platform. Choose a new filename for each export.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe .\examples\render.py .\examples\performance.json .\.runtime\demo.wav --speaker xenia
```

**Linux**

```sh
.venv/bin/python examples/render.py examples/performance.json .runtime/demo.wav --speaker xenia
```

The [export script](../examples/render.py) writes `.runtime/demo.wav` and `.runtime/demo.json`. The JSON contains timing, synthesis options and SSML. The script calls `POST /api/synthesize` to render a short scene without playing it.

For live speech, `POST /api/speak` starts a new playback segment at each `say` block and further splits long passages. The player receives a `voice` message with a `manifest` for each segment over `/ws/playback`. Queue the segments and start each one when the previous recording ends. Telegram delivery combines the audio into a single Ogg/Opus note. The local player handles subtitles and visuals.
