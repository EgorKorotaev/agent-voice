# Agent Voice user guide

[Русский](README.md) · [Install on Windows](../README.en.md#windows) · [Install on Linux](../README.en.md#linux) · [Release notes](../RELEASE.md#english)

Agent Voice synthesizes Russian speech. The instructions below include the Russian labels you will see in the player. On a headless machine you can [export a WAV and word timings](speech.en.md#export-a-recording) without opening a player.

## Compare voices

1. On Windows, open the console from the tray menu. For a browser on either platform, start the web service and open the [local console](http://127.0.0.1:18765/).
2. Pick a speaker and select **Послушать голос** (Preview voice). All five speakers read the same sentence. The first request loads the model into memory. Select **Сделать основным** (Set as default) to keep your choice across restarts.
3. Paste the contents of [first-phrase.json](../examples/first-phrase.json) into **Сценарий реплики** (Speech script). Select **Сгенерировать** (Generate), then **Воспроизвести** (Play). Change the pitch or rate and generate the line again to hear the difference.
4. Try [performance.json](../examples/performance.json). The character looks serious while saying “Слушай” (Listen). After a pause, the character smiles on “Получилось!” (It worked!). A sparkle appears when that word ends. Open **Manifest** below the player to inspect the timing of each event.

## Connect an agent or build a player

- [Set up MCP](agent.en.md) to check connected players, choose a voice per agent or send a voice note to a configured Telegram chat. The [bundled skill](../skills/agent-voice/SKILL.md#english) contains short instructions for clients that support skills.
- [Write a speech script](speech.en.md) to control emphasis, pauses and facial expressions. The [export example](../examples/render.py) saves each recording and its timing data together. Use the recording's playback position to drive your own subtitles.
- [Diagnose problems](agent.en.md#troubleshooting) if the first request fails, speech plays twice or a visual cue disappears.

## Silero resources

Look for `v5_6_ru` in the [model table](https://github.com/snakers4/silero-models#text-to-speech). The [SSML guide](https://github.com/snakers4/silero-models/wiki/SSML) and [Python notebook](https://github.com/snakers4/silero-models/blob/master/examples_tts.ipynb) show how to use the model directly. Silero publishes the [model catalog](https://github.com/snakers4/silero-models/blob/master/models.yml) and [model terms](https://github.com/snakers4/silero-models/blob/master/LICENSE) separately.
