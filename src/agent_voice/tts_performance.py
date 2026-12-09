"""Compile Lynne performance markup without splitting one TTS utterance."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import re
import xml.etree.ElementTree as ET
from typing import Iterable, Mapping, Sequence


MAX_SCRIPT_CHARS = 20_000

_WORD_RE = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*", flags=re.UNICODE)
_BREAK_TIME_RE = re.compile(r"(?:\d{1,5}ms|(?:\d+(?:\.\d+)?)s)")
_ALLOWED_TAG_ATTRIBUTES = {
    "speak": frozenset(),
    "break": frozenset({"time", "strength"}),
    "prosody": frozenset({"rate", "pitch"}),
    "p": frozenset({"emotion"}),
    "s": frozenset(),
    "cue": frozenset({"id", "kind", "value", "edge"}),
}
_BREAK_STRENGTHS = frozenset({"x-weak", "weak", "medium", "strong", "x-strong"})
_PROSODY_RATES = frozenset({"x-slow", "slow", "medium", "fast", "x-fast"})
_PROSODY_PITCHES = frozenset({"x-low", "low", "medium", "high", "x-high"})
_CUE_EDGES = frozenset({"previous_end", "next_start"})
_IDENTIFIER_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_.-]{0,95}")


class PerformanceMarkupError(ValueError):
    """The performance script cannot be compiled safely."""


class TimelineAlignmentError(ValueError):
    """Silero timestamps cannot resolve the compiled cue anchors exactly."""


@dataclass(frozen=True)
class CueAnchor:
    cue_id: str
    kind: str
    value: str
    edge: str
    word_boundary: int

    def to_dict(self) -> dict[str, object]:
        return {
            "cue_id": self.cue_id,
            "kind": self.kind,
            "value": self.value,
            "edge": self.edge,
            "word_boundary": self.word_boundary,
        }


@dataclass(frozen=True)
class BreakAnchor:
    word_boundary: int
    duration_seconds: float | None

    def to_dict(self) -> dict[str, object]:
        return {
            "word_boundary": self.word_boundary,
            "duration_seconds": self.duration_seconds,
        }


@dataclass(frozen=True)
class CompiledPerformance:
    ssml: str
    spoken_text: str
    spoken_words: tuple[str, ...]
    cues: tuple[CueAnchor, ...]
    breaks: tuple[BreakAnchor, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "ssml": self.ssml,
            "spoken_text": self.spoken_text,
            "spoken_words": list(self.spoken_words),
            "cues": [cue.to_dict() for cue in self.cues],
            "breaks": [item.to_dict() for item in self.breaks],
        }


@dataclass(frozen=True)
class WordTimestamp:
    word: str
    start_seconds: float
    end_seconds: float

    @classmethod
    def from_silero(cls, value: Sequence[object]) -> WordTimestamp:
        if len(value) != 3:
            raise TimelineAlignmentError("Silero word timestamp must contain word/start/end")
        word = str(value[0])
        start = float(value[1])
        end = float(value[2])
        if not word or start < 0 or end < start:
            raise TimelineAlignmentError("Silero returned an invalid word timestamp")
        return cls(word=word, start_seconds=start, end_seconds=end)


@dataclass(frozen=True)
class ResolvedCue:
    cue_id: str
    kind: str
    value: str
    edge: str
    time_seconds: float

    def to_dict(self) -> dict[str, object]:
        return {
            "cue_id": self.cue_id,
            "kind": self.kind,
            "value": self.value,
            "edge": self.edge,
            "time_seconds": self.time_seconds,
        }


def _words(text: str) -> tuple[str, ...]:
    return tuple(match.group(0) for match in _WORD_RE.finditer(text))


def _validate_identifier(value: str | None, field: str) -> str:
    candidate = (value or "").strip()
    if not _IDENTIFIER_RE.fullmatch(candidate):
        raise PerformanceMarkupError(f"cue {field} must be a stable identifier")
    return candidate


def _validate_tree(root: ET.Element) -> None:
    if root.tag != "speak":
        raise PerformanceMarkupError("performance script root must be <speak>")

    cue_ids: set[str] = set()
    for node in root.iter():
        if node.tag not in _ALLOWED_TAG_ATTRIBUTES:
            raise PerformanceMarkupError(f"unsupported performance tag: <{node.tag}>")
        unexpected = set(node.attrib) - _ALLOWED_TAG_ATTRIBUTES[node.tag]
        if unexpected:
            names = ", ".join(sorted(unexpected))
            raise PerformanceMarkupError(f"unsupported attributes on <{node.tag}>: {names}")

        if node.tag == "break":
            if list(node) or (node.text and node.text.strip()):
                raise PerformanceMarkupError("<break> must be empty")
            if not node.attrib:
                raise PerformanceMarkupError("<break> requires time or strength")
            time = node.attrib.get("time")
            strength = node.attrib.get("strength")
            if time is not None and not _BREAK_TIME_RE.fullmatch(time):
                raise PerformanceMarkupError("invalid Silero break time")
            if strength is not None and strength not in _BREAK_STRENGTHS:
                raise PerformanceMarkupError("invalid Silero break strength")

        if node.tag == "prosody":
            if not node.attrib:
                raise PerformanceMarkupError("<prosody> requires rate or pitch")
            rate = node.attrib.get("rate")
            pitch = node.attrib.get("pitch")
            if rate is not None and rate not in _PROSODY_RATES:
                raise PerformanceMarkupError("invalid Silero prosody rate")
            if pitch is not None and pitch not in _PROSODY_PITCHES:
                raise PerformanceMarkupError("invalid Silero prosody pitch")

        if node.tag == "p" and "emotion" in node.attrib:
            emotion = node.attrib["emotion"].strip()
            if not _IDENTIFIER_RE.fullmatch(emotion):
                raise PerformanceMarkupError(
                    "paragraph emotion must be a stable identifier"
                )

        if node.tag == "cue":
            if list(node) or (node.text and node.text.strip()):
                raise PerformanceMarkupError("<cue> must be empty")
            cue_id = _validate_identifier(node.attrib.get("id"), "id")
            _validate_identifier(node.attrib.get("kind"), "kind")
            if cue_id in cue_ids:
                raise PerformanceMarkupError(f"duplicate cue id: {cue_id}")
            cue_ids.add(cue_id)
            if not (node.attrib.get("value") or "").strip():
                raise PerformanceMarkupError("cue value must not be empty")
            edge = node.attrib.get("edge", "next_start")
            if edge not in _CUE_EDGES:
                raise PerformanceMarkupError(f"unsupported cue edge: {edge}")


def _break_seconds(value: str | None) -> float | None:
    if value is None:
        return None
    if value.endswith("ms"):
        return float(value[:-2]) / 1000
    if value.endswith("s"):
        return float(value[:-1])
    raise AssertionError("validated break time has an unexpected unit")


def _collect(
    root: ET.Element,
) -> tuple[str, tuple[CueAnchor, ...], tuple[BreakAnchor, ...]]:
    text_parts: list[str] = []
    cues: list[CueAnchor] = []
    breaks: list[BreakAnchor] = []

    def visit(node: ET.Element) -> None:
        if node.tag == "cue":
            cues.append(
                CueAnchor(
                    cue_id=node.attrib["id"].strip(),
                    kind=node.attrib["kind"].strip(),
                    value=node.attrib["value"].strip(),
                    edge=node.attrib.get("edge", "next_start"),
                    word_boundary=len(_words("".join(text_parts))),
                )
            )
            return
        if node.tag == "break":
            breaks.append(
                BreakAnchor(
                    word_boundary=len(_words("".join(text_parts))),
                    duration_seconds=_break_seconds(node.attrib.get("time")),
                )
            )
            return

        if node.tag == "p" and "emotion" in node.attrib:
            cues.append(
                CueAnchor(
                    cue_id=f"paragraph-emotion-{len(cues) + 1}",
                    kind="expression",
                    value=node.attrib["emotion"].strip(),
                    edge="next_start",
                    word_boundary=len(_words("".join(text_parts))),
                )
            )

        if node.text:
            text_parts.append(node.text)
        for child in node:
            visit(child)
            if child.tail:
                text_parts.append(child.tail)

    visit(root)
    spoken_text = re.sub(r"\s+", " ", "".join(text_parts)).strip()
    return spoken_text, tuple(cues), tuple(breaks)


def _remove_cues(root: ET.Element) -> None:
    for parent in root.iter():
        previous_kept: ET.Element | None = None
        for child in list(parent):
            if child.tag != "cue":
                previous_kept = child
                continue
            tail = child.tail or ""
            if previous_kept is None:
                parent.text = (parent.text or "") + tail
            else:
                previous_kept.tail = (previous_kept.tail or "") + tail
            parent.remove(child)


def _strip_lynne_attributes(root: ET.Element) -> None:
    """Remove Lynne-only metadata before passing the SSML tree to Silero."""

    for node in root.iter("p"):
        node.attrib.pop("emotion", None)


def compile_performance(script: str) -> CompiledPerformance:
    """Remove Lynne-only cues and retain one continuous Silero SSML document."""

    source = script.strip()
    if not source:
        raise PerformanceMarkupError("performance script must not be empty")
    if len(source) > MAX_SCRIPT_CHARS:
        raise PerformanceMarkupError("performance script is too large")
    if re.search(r"<!DOCTYPE|<!ENTITY", source, flags=re.IGNORECASE):
        raise PerformanceMarkupError("DTD and entities are not allowed")

    try:
        root = ET.fromstring(source)
    except ET.ParseError as exc:
        raise PerformanceMarkupError(f"invalid performance XML: {exc}") from exc

    _validate_tree(root)
    spoken_text, cues, breaks = _collect(root)
    spoken_words = _words(spoken_text)
    if not spoken_words:
        raise PerformanceMarkupError("performance script contains no spoken words")

    cue_ids: set[str] = set()
    for cue in cues:
        if cue.cue_id in cue_ids:
            raise PerformanceMarkupError(f"duplicate resolved cue id: {cue.cue_id}")
        cue_ids.add(cue.cue_id)
        if cue.edge == "previous_end" and cue.word_boundary == 0:
            raise PerformanceMarkupError(
                f"cue {cue.cue_id} has no previous word for previous_end"
            )
        if cue.edge == "next_start" and cue.word_boundary >= len(spoken_words):
            raise PerformanceMarkupError(f"cue {cue.cue_id} has no next word for next_start")

    silero_root = deepcopy(root)
    _remove_cues(silero_root)
    _strip_lynne_attributes(silero_root)
    ssml = ET.tostring(silero_root, encoding="unicode", short_empty_elements=True)
    return CompiledPerformance(
        ssml=ssml,
        spoken_text=spoken_text,
        spoken_words=spoken_words,
        cues=cues,
        breaks=breaks,
    )


def resolve_cues(
    compiled: CompiledPerformance,
    silero_timestamps: Iterable[Sequence[object]],
) -> tuple[ResolvedCue, ...]:
    """Resolve cue boundaries using Silero's actual `return_ts=True` output."""

    if not compiled.cues:
        return ()

    words = tuple(WordTimestamp.from_silero(value) for value in silero_timestamps)
    if len(words) != len(compiled.spoken_words):
        raise TimelineAlignmentError(
            "Silero timestamp count differs from compiled spoken-word count; "
            "approximate timing is forbidden"
        )

    resolved: list[ResolvedCue] = []
    for cue in compiled.cues:
        if cue.edge == "previous_end":
            time_seconds = words[cue.word_boundary - 1].end_seconds
        else:
            time_seconds = words[cue.word_boundary].start_seconds
        resolved.append(
            ResolvedCue(
                cue_id=cue.cue_id,
                kind=cue.kind,
                value=cue.value,
                edge=cue.edge,
                time_seconds=time_seconds,
            )
        )
    return tuple(resolved)
