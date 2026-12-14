"""Thin Silero adapter for one-pass speech with an exact event timeline."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import io
from pathlib import Path
import threading
import xml.etree.ElementTree as ET
from typing import Any

from .tts_performance import TimelineAlignmentError, compile_performance, resolve_cues
from .pronunciation import russian_ssml


SAMPLE_RATES = frozenset({8_000, 24_000, 48_000})
QUESTION_INTENSITIES = frozenset({0, 1, 2, 3})
PROSODY_RATES = frozenset({"x-slow", "slow", "medium", "fast", "x-fast"})
PROSODY_PITCHES = frozenset({"x-low", "low", "medium", "high", "x-high"})


class SileroUnavailableError(RuntimeError):
    """The local model or its runtime dependencies are unavailable."""


class SileroSynthesisError(ValueError):
    """Silero rejected an otherwise valid synthesis request."""


class _DurationCapture:
    """Transparent proxy capturing the packaged model's symbol durations."""

    def __init__(self, inner: Any):
        self.inner = inner
        self.sequence: list[int] | None = None
        self.durations: list[float] | None = None

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def __call__(self, *args: object, **kwargs: object) -> Any:
        result = self.inner(*args, **kwargs)
        sequence = kwargs.get("sequence")
        if (
            isinstance(result, tuple)
            and len(result) == 2
            and sequence is not None
            and hasattr(sequence, "detach")
            and hasattr(result[1], "detach")
        ):
            self.sequence = [int(item) for item in sequence.detach().cpu()[0].tolist()]
            self.durations = [float(item) for item in result[1].detach().cpu()[0].tolist()]
        return result


def word_timestamps_from_symbol_durations(
    symbols: list[str],
    durations: list[float],
    *,
    window_seconds: float,
    display_words: tuple[str, ...] | None = None,
) -> list[list[object]]:
    """Reduce exact model symbol durations to exact word intervals."""

    if len(symbols) != len(durations) or not symbols:
        raise SileroUnavailableError("Silero symbol duration output is inconsistent")
    if window_seconds <= 0:
        raise SileroUnavailableError("Silero duration window is invalid")

    raw_words: list[tuple[str, float, float]] = []
    characters: list[str] = []
    start: float | None = None
    end: float | None = None
    cursor = 0.0

    def flush_word() -> None:
        nonlocal characters, start, end
        if start is not None and end is not None:
            text = "".join(characters)
            # Silero represents SSML breaks as space-delimited punctuation
            # groups. They consume real time but are not spoken words and must
            # not shift lexical cue boundaries.
            if any(character.isalnum() for character in text):
                raw_words.append((text, start, end))
        characters = []
        start = None
        end = None

    for symbol, duration in zip(symbols, durations, strict=True):
        symbol_start = cursor
        cursor += duration * window_seconds
        if symbol in {"|", "~", "+"}:
            continue
        if symbol.isspace():
            flush_word()
            continue
        if start is None:
            start = symbol_start
        characters.append(symbol)
        end = cursor
    flush_word()

    if display_words is not None and len(raw_words) != len(display_words):
        raise SileroUnavailableError(
            "Silero produced "
            f"{len(raw_words)} words for {len(display_words)} compiled words; "
            "cue/break mapping would be ambiguous and approximate timing is forbidden"
        )
    labels = display_words or tuple(item[0] for item in raw_words)
    return [
        [word, start_seconds, end_seconds]
        for word, (_, start_seconds, end_seconds) in zip(labels, raw_words, strict=True)
    ]


def trim_explicit_breaks(
    timestamps: list[list[object]],
    breaks: tuple[Any, ...],
    *,
    audio_duration_seconds: float,
) -> None:
    """Keep an explicit SSML pause outside the preceding word animation."""

    for item in breaks:
        if item.duration_seconds is None or item.word_boundary <= 0:
            continue
        previous = timestamps[item.word_boundary - 1]
        if item.word_boundary < len(timestamps):
            pause_end = float(timestamps[item.word_boundary][1])
        else:
            pause_end = audio_duration_seconds
        previous[2] = max(float(previous[1]), min(float(previous[2]), pause_end - item.duration_seconds))


@dataclass(frozen=True)
class SynthesisOptions:
    speaker: str = "xenia"
    sample_rate: int = 48_000
    intensity: int = 3
    rate: str = "medium"
    pitch: str = "medium"
    put_accent: bool = True
    put_yo: bool = True

    def validate(self) -> None:
        if self.sample_rate not in SAMPLE_RATES:
            raise ValueError(f"unsupported sample rate: {self.sample_rate}")
        if self.intensity not in QUESTION_INTENSITIES:
            raise ValueError("question intensity must be between 0 and 3")
        if self.rate not in PROSODY_RATES:
            raise ValueError(f"unsupported global prosody rate: {self.rate}")
        if self.pitch not in PROSODY_PITCHES:
            raise ValueError(f"unsupported global prosody pitch: {self.pitch}")
        if not self.speaker.strip():
            raise ValueError("speaker must not be empty")


def apply_global_prosody(ssml: str, *, rate: str, pitch: str) -> str:
    """Wrap one SSML utterance without splitting it into synthesis calls."""

    if rate not in PROSODY_RATES or pitch not in PROSODY_PITCHES:
        raise ValueError("unsupported global prosody")
    if rate == "medium" and pitch == "medium":
        return ssml

    root = ET.fromstring(ssml)
    wrapper = ET.Element("prosody")
    if rate != "medium":
        wrapper.set("rate", rate)
    if pitch != "medium":
        wrapper.set("pitch", pitch)
    wrapper.text = root.text
    root.text = None
    for child in list(root):
        root.remove(child)
        wrapper.append(child)
    root.append(wrapper)
    return ET.tostring(root, encoding="unicode", short_empty_elements=True)


class SileroSynthesizer:
    """Lazy, process-local adapter around a packaged Silero model."""

    def __init__(self, model_path: Path | str):
        self.model_path = Path(model_path).expanduser().resolve()
        self._model: Any = None
        self._torch: Any = None
        self._soundfile: Any = None
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _load(self) -> None:
        if self.loaded:
            return
        if not self.model_path.is_file():
            raise SileroUnavailableError(f"Silero model not found: {self.model_path}")
        try:
            import soundfile  # type: ignore[import-not-found]
            import torch  # type: ignore[import-not-found]
        except ImportError as exc:
            raise SileroUnavailableError(
                "TTS runtime requires torch and soundfile. Run the setup script for your platform."
            ) from exc

        model = torch.package.PackageImporter(str(self.model_path)).load_pickle(
            "tts_models", "model"
        )
        model.to(torch.device("cpu"))
        self._torch = torch
        self._soundfile = soundfile
        self._model = model

    def speakers(self) -> tuple[str, ...]:
        with self._lock:
            self._load()
            return tuple(str(item) for item in self._model.speakers)

    def synthesize(self, script: str, options: SynthesisOptions) -> dict[str, object]:
        options.validate()
        compiled = compile_performance(script)
        ssml = apply_global_prosody(compiled.ssml, rate=options.rate, pitch=options.pitch)
        spoken_ssml = russian_ssml(ssml)

        with self._lock:
            self._load()
            if options.speaker not in self._model.speakers:
                raise ValueError(f"speaker is not available in this model: {options.speaker}")
            package_index = int(self._model.speaker_to_package[options.speaker])
            package = self._model.packages[package_index]
            captures: list[tuple[int, _DurationCapture, Any]] = []
            for index, inner in enumerate(package.models):
                proxy = _DurationCapture(inner)
                captures.append((index, proxy, inner))
                package.models[index] = proxy
            try:
                try:
                    audio = self._model.apply_tts(
                        ssml_text=spoken_ssml,
                        speaker=options.speaker,
                        sample_rate=options.sample_rate,
                        put_accent=options.put_accent,
                        put_yo=options.put_yo,
                        intensity=options.intensity,
                    )
                except Exception as exc:
                    raise SileroSynthesisError(
                        f"Silero could not synthesize this input: {exc}"
                    ) from exc
            finally:
                for index, _, inner in captures:
                    package.models[index] = inner

        capture = next(
            (proxy for _, proxy, _ in captures if proxy.sequence is not None),
            None,
        )
        if capture is None or capture.sequence is None or capture.durations is None:
            raise SileroUnavailableError("Silero did not expose symbol durations")
        symbols = [str(package.id_to_symbol.get(item, item)) for item in capture.sequence]
        needs_source_boundaries = bool(compiled.cues or compiled.breaks or spoken_ssml != ssml)
        audio_duration_seconds = float(audio.numel()) / options.sample_rate
        alignment = "exact"
        try:
            raw_timestamps = word_timestamps_from_symbol_durations(
                symbols,
                capture.durations,
                window_seconds=float(package.window),
                display_words=compiled.spoken_words if needs_source_boundaries else None,
            )
            trim_explicit_breaks(
                raw_timestamps,
                compiled.breaks,
                audio_duration_seconds=audio_duration_seconds,
            )
            cues = resolve_cues(compiled, raw_timestamps)
        except (SileroUnavailableError, TimelineAlignmentError):
            # Голос важнее точной разметки: если Silero посчитал слова иначе
            # (числа, сокращения), звук уже готов — отдаём его с собственной
            # разметкой Silero, но без реакций аватара в этом куске.
            raw_timestamps = word_timestamps_from_symbol_durations(
                symbols,
                capture.durations,
                window_seconds=float(package.window),
                display_words=None,
            )
            cues = ()
            alignment = "silero_only"

        buffer = io.BytesIO()
        self._soundfile.write(
            buffer,
            audio,
            options.sample_rate,
            format="WAV",
            subtype="PCM_16",
        )
        wav = buffer.getvalue()
        word_timestamps = [
            {
                "word": str(word),
                "start_seconds": float(start),
                "end_seconds": float(end),
            }
            for word, start, end in raw_timestamps
        ]
        return {
            "audio": {
                "encoding": "base64",
                "mime_type": "audio/wav",
                "data": base64.b64encode(wav).decode("ascii"),
                "sample_rate": options.sample_rate,
                "duration_seconds": audio_duration_seconds,
            },
            "timeline": {
                "words": word_timestamps,
                "events": [cue.to_dict() for cue in cues],
                "source": "silero_internal_symbol_durations",
                "alignment": alignment,
            },
            "spoken_text": compiled.spoken_text,
            "effective_ssml": spoken_ssml,
            "options": {
                "speaker": options.speaker,
                "sample_rate": options.sample_rate,
                "intensity": options.intensity,
                "rate": options.rate,
                "pitch": options.pitch,
                "put_accent": options.put_accent,
                "put_yo": options.put_yo,
            },
        }
