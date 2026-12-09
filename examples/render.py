"""Render a console script through the local server and save its WAV and timeline."""

import argparse
import base64
from contextlib import ExitStack
import json
from pathlib import Path

from agent_voice.client import request_voice
from agent_voice.voices import SPEAKERS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path, help="UTF-8 JSON with version and blocks")
    parser.add_argument("output", type=Path, help="New .wav file. Its timeline is saved alongside it.")
    parser.add_argument("--speaker", choices=SPEAKERS)
    args = parser.parse_args()
    timeline = args.output.with_suffix(".json")
    if args.output.suffix.lower() != ".wav":
        parser.error("Use a .wav output path")
    if args.output.exists() or timeline.exists():
        parser.error("Choose a new output name for the WAV and JSON files")
    body = {"performance": json.loads(args.script.read_text(encoding="utf-8-sig"))}
    if args.speaker:
        body["speaker"] = args.speaker
    manifest = request_voice("/api/synthesize", body)
    wav = base64.b64decode(manifest["audio"].pop("data"), validate=True)
    metadata = json.dumps(manifest, ensure_ascii=False, indent=2)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with ExitStack() as rollback:
        with args.output.open("xb") as audio:
            rollback.callback(args.output.unlink, missing_ok=True)
            audio.write(wav)
        with timeline.open("x", encoding="utf-8") as timestamps:
            rollback.callback(timeline.unlink, missing_ok=True)
            timestamps.write(metadata + "\n")
        rollback.pop_all()
    print(f"{manifest['options']['speaker']}: {manifest['audio']['duration_seconds']:.2f} s, "
          f"{len(manifest['timeline']['words'])} words, {len(manifest['timeline']['events'])} events")
    print(args.output)
    print(timeline)


if __name__ == "__main__":
    main()
