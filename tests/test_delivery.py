import base64
import io
import unittest
from unittest.mock import patch

import httpx
import numpy as np
import soundfile as sf

from agent_voice.client import utterance
from agent_voice.telegram import encode_note, send_note
from agent_voice.tts_script import VoiceScriptError, split_voice_script


class DeliveryTests(unittest.TestCase):
    def test_long_unpunctuated_sentence_respects_limit_and_preserves_words(self):
        words = ["длинная", "фраза"] * 90
        parts = split_voice_script(utterance(" ".join(words), "xenia")["performance"])
        texts = [" ".join(b["text"] for b in part["blocks"]) for part in parts]
        self.assertTrue(all(len(text) <= 450 for text in texts))
        self.assertEqual(" ".join(texts).split(), words)

    def test_invalid_last_block_is_rejected_before_delivery(self):
        script = utterance("Начало.", "xenia")["performance"]
        script["blocks"].append({"type": "say", "text": "Конец.", "rate": []})
        with self.assertRaises(VoiceScriptError):
            split_voice_script(script)

    def test_encoder_keeps_all_parts_in_one_opus_note(self):
        wav = io.BytesIO()
        sf.write(wav, np.zeros(4800), 48000, format="WAV")
        result = {"audio": {"data": base64.b64encode(wav.getvalue()).decode()}, "options": {"speaker": "eugene"}}
        payload = utterance("Первая.", "eugene")
        payload["performance"]["blocks"].append({"type": "say", "text": "Вторая."})
        with patch("agent_voice.telegram.request_voice", return_value=result) as synth:
            note = encode_note(payload)
        self.assertEqual(synth.call_count, 2)
        with sf.SoundFile(io.BytesIO(note)) as audio:
            self.assertEqual((audio.format, audio.subtype, audio.samplerate), ("OGG", "OPUS", 48000))
            self.assertEqual(audio.frames, 9600)

    @patch.dict("os.environ", {"AGENT_VOICE_BOT_TOKEN": "dummy", "AGENT_VOICE_CHAT_ID": "42"})
    @patch("agent_voice.telegram.encode_note", return_value=b"test")
    def test_telegram_upload_and_ambiguous_network_failure(self, _encode):
        with patch("agent_voice.telegram.httpx.post") as post:
            post.return_value = httpx.Response(200, json={"ok": True, "result": {"message_id": 11}})
            self.assertEqual(send_note({}), {"message_id": 11})
            self.assertEqual(post.call_args.kwargs["data"], {"chat_id": "42"})
            self.assertEqual(post.call_args.kwargs["files"]["voice"][2], "audio/ogg")
            post.side_effect = httpx.ReadTimeout("URL containing dummy token")
            with self.assertRaisesRegex(RuntimeError, "Check the chat") as error:
                send_note({})
            self.assertNotIn("dummy", str(error.exception))
