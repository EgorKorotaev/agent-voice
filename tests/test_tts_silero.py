import unittest

from agent_voice.tts_performance import BreakAnchor
from agent_voice.tts_silero import (
    SynthesisOptions,
    apply_global_prosody,
    trim_explicit_breaks,
    word_timestamps_from_symbol_durations,
)


class SileroAdapterHelperTests(unittest.TestCase):
    def test_default_prosody_does_not_rewrite_ssml(self) -> None:
        ssml = "<speak>Один непрерывный ответ.</speak>"
        self.assertEqual(apply_global_prosody(ssml, rate="medium", pitch="medium"), ssml)

    def test_global_prosody_wraps_the_same_utterance_once(self) -> None:
        result = apply_global_prosody(
            '<speak>До.<break time="500ms" />После.</speak>',
            rate="slow",
            pitch="low",
        )
        self.assertEqual(result.count("<speak>"), 1)
        self.assertEqual(result.count("<prosody"), 1)
        self.assertIn('rate="slow"', result)
        self.assertIn('pitch="low"', result)
        self.assertIn('<break time="500ms"', result)

    def test_options_validate_parameter_experiments(self) -> None:
        SynthesisOptions(
            speaker="xenia",
            sample_rate=24_000,
            intensity=3,
            rate="x-slow",
            pitch="x-high",
        ).validate()

    def test_options_reject_unknown_prosody(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported global prosody rate"):
            SynthesisOptions(rate="faster").validate()

    def test_options_match_checkpoint_focus_embedding_range(self) -> None:
        SynthesisOptions(intensity=0).validate()
        with self.assertRaisesRegex(ValueError, "between 0 and 3"):
            SynthesisOptions(intensity=4).validate()

    def test_builds_word_timestamps_from_internal_symbol_durations(self) -> None:
        timestamps = word_timestamps_from_symbol_durations(
            ["|", "д", "а", ".", " ", "н", "е", "т", ".", "~"],
            [2, 3, 4, 2, 1, 2, 3, 4, 2, 1],
            window_seconds=0.01,
            display_words=("Да", "нет"),
        )
        self.assertEqual(timestamps[0], ["Да", 0.02, 0.11])
        self.assertEqual(timestamps[1][:2], ["нет", 0.12])
        self.assertAlmostEqual(timestamps[1][2], 0.23)

    def test_uses_actual_silero_words_when_no_source_anchors_need_mapping(self) -> None:
        timestamps = word_timestamps_from_symbol_durations(
            ["|", "п", "я", "т", "ь", " ", "н", "о", "л", "ь", "~"],
            [1] * 11,
            window_seconds=0.01,
        )
        self.assertEqual([item[0] for item in timestamps], ["пять", "ноль"])

    def test_ssml_break_punctuation_groups_are_timing_not_words(self) -> None:
        timestamps = word_timestamps_from_symbol_durations(
            ["|", "д", "а", ".", " ", ".", ".", " ", ".", " ", "н", "е", "т", "~"],
            [1] * 14,
            window_seconds=0.01,
            display_words=("Да", "нет"),
        )

        self.assertEqual([item[0] for item in timestamps], ["Да", "нет"])
        self.assertEqual(timestamps[0][1:], [0.01, 0.04])
        self.assertAlmostEqual(timestamps[1][1], 0.1)

    def test_explicit_break_is_not_counted_as_word_animation(self) -> None:
        timestamps = [["Слушай", 0.05, 1.30], ["Дыши", 1.32, 1.80]]
        trim_explicit_breaks(
            timestamps,
            (BreakAnchor(word_boundary=1, duration_seconds=0.7),),
            audio_duration_seconds=1.9,
        )
        self.assertAlmostEqual(timestamps[0][2], 0.62)


if __name__ == "__main__":
    unittest.main()
