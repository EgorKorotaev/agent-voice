import unittest

from agent_voice.tts_performance import (
    PerformanceMarkupError,
    TimelineAlignmentError,
    compile_performance,
    resolve_cues,
)


class PerformanceMarkupTests(unittest.TestCase):
    def test_no_cues_do_not_require_source_and_silero_word_counts_to_match(self) -> None:
        compiled = compile_performance("<speak>Версия 2.1 готова.</speak>")

        self.assertEqual(resolve_cues(compiled, (("два", 0.0, 0.2),)), ())

    def test_keeps_one_ssml_utterance_and_removes_only_cues(self) -> None:
        compiled = compile_performance(
            """<speak>Слушай.
            <cue id="pause-start" kind="expression" value="still" edge="previous_end"/>
            <break time="700ms"/>
            <cue id="pause-end" kind="expression" value="serious" edge="next_start"/>
            Ты <prosody rate="slow">точно</prosody> этого хочешь?</speak>"""
        )

        self.assertEqual(compiled.spoken_words, ("Слушай", "Ты", "точно", "этого", "хочешь"))
        self.assertEqual(len(compiled.cues), 2)
        self.assertEqual(compiled.breaks[0].duration_seconds, 0.7)
        self.assertEqual(compiled.breaks[0].word_boundary, 1)
        self.assertIn('<break time="700ms"', compiled.ssml)
        self.assertIn('<prosody rate="slow">точно</prosody>', compiled.ssml)
        self.assertNotIn("<cue", compiled.ssml)
        self.assertEqual(compiled.ssml.count("<speak>"), 1)

    def test_resolves_both_edges_of_a_pause_from_real_word_timestamps(self) -> None:
        compiled = compile_performance(
            """<speak>Слушай.
            <cue id="pause-start" kind="expression" value="still" edge="previous_end"/>
            <break time="700ms"/>
            <cue id="pause-end" kind="expression" value="serious" edge="next_start"/>
            Иди сюда.</speak>"""
        )

        cues = resolve_cues(
            compiled,
            [
                ["Слушай.", 0.05, 0.61],
                ["Иди", 1.34, 1.62],
                ["сюда.", 1.65, 2.10],
            ],
        )

        self.assertEqual(cues[0].time_seconds, 0.61)
        self.assertEqual(cues[1].time_seconds, 1.34)

    def test_preserves_silero_question_focus_markup(self) -> None:
        compiled = compile_performance("<speak>Ты *точно* этого хочешь?</speak>")
        self.assertIn("*точно*", compiled.ssml)

    def test_consecutive_cues_do_not_lose_spoken_text(self) -> None:
        compiled = compile_performance(
            """<speak>Стой.
            <cue id="face" kind="expression" value="serious" edge="previous_end"/>
            <cue id="hands" kind="gesture" value="still" edge="previous_end"/>
            Дыши.</speak>"""
        )
        self.assertEqual(compiled.spoken_words, ("Стой", "Дыши"))
        self.assertIn("Дыши", compiled.ssml)
        self.assertNotIn("<cue", compiled.ssml)

    def test_paragraph_emotion_becomes_exact_expression_cue(self) -> None:
        compiled = compile_performance(
            '<speak><p emotion="warm">Подойди.</p>'
            '<p emotion="sad">Теперь послушай.</p></speak>'
        )

        self.assertEqual(compiled.spoken_words, ("Подойди", "Теперь", "послушай"))
        self.assertEqual(
            [(cue.kind, cue.value, cue.edge, cue.word_boundary) for cue in compiled.cues],
            [
                ("expression", "warm", "next_start", 0),
                ("expression", "sad", "next_start", 1),
            ],
        )
        self.assertNotIn("emotion=", compiled.ssml)
        self.assertEqual(compiled.ssml.count("<p>"), 2)
        self.assertEqual(compiled.ssml.count("<speak>"), 1)

        resolved = resolve_cues(
            compiled,
            [
                ["Подойди", 0.05, 0.4],
                ["Теперь", 0.8, 1.1],
                ["послушай", 1.15, 1.7],
            ],
        )
        self.assertEqual([cue.time_seconds for cue in resolved], [0.05, 0.8])

    def test_rejects_invalid_paragraph_emotion(self) -> None:
        with self.assertRaisesRegex(PerformanceMarkupError, "stable identifier"):
            compile_performance(
                '<speak><p emotion="not valid">Текст.</p></speak>'
            )

    def test_rejects_unknown_tags_before_silero(self) -> None:
        with self.assertRaisesRegex(PerformanceMarkupError, "unsupported performance tag"):
            compile_performance("<speak>Текст <flash emoji=\"x\"/></speak>")

    def test_rejects_cue_without_a_resolvable_word_edge(self) -> None:
        with self.assertRaisesRegex(PerformanceMarkupError, "no previous word"):
            compile_performance(
                '<speak><cue id="x" kind="expression" value="still" '
                'edge="previous_end"/>Текст.</speak>'
            )

    def test_never_falls_back_to_character_ratio_timing(self) -> None:
        compiled = compile_performance(
            '<speak>Раз <cue id="x" kind="gesture" value="look"/>два.</speak>'
        )
        with self.assertRaisesRegex(TimelineAlignmentError, "approximate timing is forbidden"):
            resolve_cues(compiled, [["Раз", 0.0, 0.2]])


if __name__ == "__main__":
    unittest.main()
