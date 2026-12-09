import unittest

from agent_voice.tts_performance import compile_performance, resolve_cues
from agent_voice.tts_script import VoiceScriptError, compile_voice_script


class VoiceScriptTests(unittest.TestCase):
    def test_event_splits_input_but_not_effective_silero_text(self) -> None:
        script = compile_voice_script(
            {
                "version": 1,
                "blocks": [
                    {"type": "say", "text": "Я сейчас "},
                    {
                        "type": "event",
                        "kind": "emoji_burst",
                        "value": "💥",
                        "anchor": "previous_end",
                    },
                    {"type": "say", "text": "взорвусь."},
                ],
            }
        )
        compiled = compile_performance(script.performance_xml)

        self.assertEqual(compiled.spoken_text, "Я сейчас взорвусь.")
        self.assertEqual(compiled.ssml, "<speak>Я сейчас взорвусь.</speak>")
        self.assertEqual(len(compiled.cues), 1)
        event = resolve_cues(
            compiled,
            [["Я", 0.05, 0.1], ["сейчас", 0.15, 0.5], ["взорвусь", 0.55, 1.2]],
        )[0]
        self.assertEqual(event.kind, "emoji_burst")
        self.assertEqual(event.value, "💥")
        self.assertEqual(event.time_seconds, 0.5)

    def test_same_prosody_is_coalesced_across_zero_width_event(self) -> None:
        script = compile_voice_script(
            {
                "version": 1,
                "blocks": [
                    {"type": "say", "text": "Тише ", "rate": "slow", "pitch": "low"},
                    {
                        "type": "event",
                        "kind": "expression",
                        "value": "serious",
                        "anchor": "previous_end",
                    },
                    {"type": "say", "text": "и ниже.", "rate": "slow", "pitch": "low"},
                ],
            }
        )

        self.assertEqual(script.performance_xml.count("<prosody"), 1)
        compiled = compile_performance(script.performance_xml)
        self.assertEqual(compiled.ssml.count("<prosody"), 1)
        self.assertNotIn("<cue", compiled.ssml)

    def test_text_is_xml_escaped_and_pause_remains_in_one_document(self) -> None:
        script = compile_voice_script(
            {
                "version": 1,
                "blocks": [
                    {"type": "say", "text": "R&D < 5 "},
                    {"type": "pause", "ms": 700},
                    {"type": "say", "text": "готово."},
                ],
            }
        )
        compiled = compile_performance(script.performance_xml)

        self.assertIn("R&amp;D &lt; 5", compiled.ssml)
        self.assertIn('<break time="700ms"', compiled.ssml)
        self.assertEqual(compiled.ssml.count("<speak>"), 1)

    def test_rejects_invalid_blocks(self) -> None:
        cases = [
            {"version": 1, "blocks": [{"type": "pause", "ms": 500}]},
            {"version": 1, "blocks": [{"type": "say", "text": "x", "rate": "x-slow"}]},
            {"version": 1, "blocks": [{"type": "event", "kind": "shell", "value": "x", "anchor": "next_start"}]},
        ]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(VoiceScriptError):
                compile_voice_script(value)


if __name__ == "__main__":
    unittest.main()


class SplitVoiceScriptTests(unittest.TestCase):
    def test_each_say_is_its_own_chunk_and_events_follow_their_words(self) -> None:
        from agent_voice.tts_script import split_voice_script

        parts = split_voice_script({"version": 1, "blocks": [
            {"type": "event", "kind": "expression", "value": "warm", "anchor": "next_start"},
            {"type": "say", "text": "Первый абзац."},
            {"type": "pause", "ms": 400},
            {"type": "event", "kind": "expression", "value": "joy", "anchor": "next_start"},
            {"type": "say", "text": "Второй абзац.", "pitch": "low"},
            {"type": "event", "kind": "expression", "value": "still", "anchor": "previous_end"},
        ]})
        self.assertEqual(len(parts), 2)
        self.assertEqual([b["type"] for b in parts[0]["blocks"]], ["event", "say", "pause"])
        self.assertEqual(parts[1]["blocks"][0]["value"], "joy")
        self.assertEqual(parts[1]["blocks"][1], {"type": "say", "text": "Второй абзац.", "pitch": "low"})
        self.assertEqual(parts[1]["blocks"][-1]["value"], "still")
        for part in parts:
            compile_voice_script(part)

    def test_long_say_is_split_at_sentences_without_cutting_them(self) -> None:
        from agent_voice.tts_script import split_voice_script

        sentence = "Это одно цельное предложение про кофе и плед."
        parts = split_voice_script(
            {"version": 1, "blocks": [{"type": "say", "text": " ".join([sentence] * 20)}]},
            max_chars=200,
        )
        self.assertGreater(len(parts), 1)
        for part in parts:
            texts = [b["text"] for b in part["blocks"]]
            self.assertTrue(all(text == sentence for text in texts))
            self.assertLessEqual(sum(len(t) + 1 for t in texts), 200 + len(sentence))

    def test_split_keeps_each_chunk_style_and_script_fields(self) -> None:
        from agent_voice.tts_script import split_voice_script

        sentence = "Это одно цельное предложение про кофе и плед."
        parts = split_voice_script(
            {"version": 1, "blocks": [
                {"type": "say", "text": " ".join([sentence] * 12), "rate": "slow", "pitch": "low"},
                {"type": "say", "text": "Тихо.", "rate": "fast"},
            ]},
            max_chars=200,
        )
        self.assertTrue(all(part["version"] == 1 for part in parts))
        for part in parts[:-1]:
            for block in part["blocks"]:
                self.assertEqual((block["rate"], block["pitch"]), ("slow", "low"))
        self.assertEqual(parts[-1]["blocks"], [{"type": "say", "text": "Тихо.", "rate": "fast"}])
