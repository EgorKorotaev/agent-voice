import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agent_voice.mcp_server import payload, Say
from agent_voice.tts_web import SynthesisRequest
from agent_voice.voices import save_default_speaker


class SpeakerTests(unittest.TestCase):
    def test_saved_default_is_shared_without_overriding_explicit_requests(self):
        blocks = [Say(type="say", text="Привет.")]
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"AGENT_VOICE_HOME": directory, "AGENT_VOICE_SPEAKER": ""}):
            self.assertEqual(SynthesisRequest(**payload(blocks, None)).speaker, "xenia")
            save_default_speaker("kseniya")
            self.assertEqual(SynthesisRequest(**payload(blocks, None)).speaker, "kseniya")
            with patch.dict(os.environ, {"AGENT_VOICE_SPEAKER": "baya"}):
                self.assertEqual(SynthesisRequest(**payload(blocks, None)).speaker, "baya")
                self.assertEqual(SynthesisRequest(**payload(blocks, "aidar")).speaker, "aidar")
            self.assertEqual(SynthesisRequest(**payload(blocks, None)).speaker, "kseniya")
