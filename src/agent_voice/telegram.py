"""Send a single voice note to the bot owner's configured destination."""

import argparse
import base64
import io
import os

import httpx
import soundfile as sf

from .client import request_voice, utterance
from .tts_script import split_voice_script
from .voices import SPEAKERS


def encode_note(payload: dict) -> bytes:
    output = io.BytesIO()
    with sf.SoundFile(output, mode="w", samplerate=48000, channels=1, format="OGG", subtype="OPUS") as voice:
        speaker = payload.get("speaker")
        for part in split_voice_script(payload["performance"]):
            part_request = {**payload, "performance": part, "sample_rate": 48000}
            if speaker:
                part_request["speaker"] = speaker
            result = request_voice("/api/synthesize", part_request)
            speaker = result["options"]["speaker"]
            wav = base64.b64decode(result["audio"]["data"], validate=True)
            samples, rate = sf.read(io.BytesIO(wav), dtype="float32")
            if rate != 48000 or samples.ndim != 1:
                raise ValueError("Expected mono 48 kHz audio from the synthesizer")
            voice.write(samples)
    return output.getvalue()


def send_note(payload: dict) -> dict:
    token = os.environ.get("AGENT_VOICE_BOT_TOKEN")
    chat = os.environ.get("AGENT_VOICE_CHAT_ID")
    if not token or not chat:
        raise ValueError("Set AGENT_VOICE_BOT_TOKEN and AGENT_VOICE_CHAT_ID before sending.")
    note = encode_note(payload)
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/sendVoice",
            data={"chat_id": chat}, files={"voice": ("voice.ogg", note, "audio/ogg")}, timeout=60,
        )
    except httpx.RequestError:
        # HTTP exceptions may include the bot token in the URL.
        raise RuntimeError("Telegram connection failed. Check the chat before retrying.") from None
    if not response.is_success:
        raise RuntimeError(f"Telegram rejected sendVoice (HTTP {response.status_code}).")
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError("Telegram did not confirm delivery.")
    return {"message_id": result["result"]["message_id"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", help="Russian text to speak")
    parser.add_argument("--speaker", choices=SPEAKERS)
    args = parser.parse_args()
    try:
        receipt = send_note(utterance(args.text, args.speaker))
    except (ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Sent voice message {receipt['message_id']}")
