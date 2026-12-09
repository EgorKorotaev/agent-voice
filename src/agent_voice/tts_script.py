"""Compile Lynne's structured voice script into one performance document."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
import re
import textwrap
from typing import Any, Mapping, Sequence


SCRIPT_VERSION = 1
MAX_BLOCKS = 256
MAX_TEXT_CHARS = 20_000
MAX_PAUSE_MS = 10_000
RATES = frozenset({"slow", "medium", "fast", "x-fast"})
PITCHES = frozenset({"x-low", "low", "medium", "high", "x-high"})
EVENT_KINDS = frozenset({"expression", "emoji_burst"})
ANCHORS = frozenset({"previous_end", "next_start"})
_IDENTIFIER_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_.-]{0,95}")


class VoiceScriptError(ValueError):
    """The structured voice script is invalid."""


@dataclass(frozen=True, slots=True)
class CompiledVoiceScript:
    version: int
    performance_xml: str
    block_count: int
    text_chars: int


def _object(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise VoiceScriptError(f"{label} must be an object")
    return value


def _keys(block: Mapping[str, Any], allowed: set[str], label: str) -> None:
    unexpected = set(block) - allowed
    if unexpected:
        raise VoiceScriptError(
            f"unsupported fields in {label}: {', '.join(sorted(unexpected))}"
        )


def compile_voice_script(payload: Mapping[str, Any]) -> CompiledVoiceScript:
    """Compile a versioned say/pause/event script without splitting speech."""

    script = _object(payload, "voice script")
    _keys(script, {"version", "blocks"}, "voice script")
    if script.get("version") != SCRIPT_VERSION:
        raise VoiceScriptError(f"voice script version must be {SCRIPT_VERSION}")
    blocks = script.get("blocks")
    if not isinstance(blocks, Sequence) or isinstance(blocks, (str, bytes)):
        raise VoiceScriptError("voice script blocks must be an array")
    if not blocks or len(blocks) > MAX_BLOCKS:
        raise VoiceScriptError(f"voice script must contain 1 to {MAX_BLOCKS} blocks")

    output: list[str] = ["<speak>"]
    current_style: tuple[str | None, str | None] | None = None
    text_chars = 0
    say_count = 0
    event_count = 0
    last_text = ""

    def close_style() -> None:
        nonlocal current_style
        if current_style and any(current_style):
            output.append("</prosody>")
        current_style = None

    for index, raw_block in enumerate(blocks):
        label = f"block {index}"
        block = _object(raw_block, label)
        block_type = block.get("type")

        if block_type == "say":
            _keys(block, {"type", "text", "rate", "pitch"}, label)
            text = block.get("text")
            if not isinstance(text, str) or not text.strip():
                raise VoiceScriptError(f"{label} say.text must be a non-empty string")
            rate = block.get("rate", "medium")
            pitch = block.get("pitch", "medium")
            if not isinstance(rate, str) or rate not in RATES:
                raise VoiceScriptError(f"{label} has unsupported rate: {rate}")
            if not isinstance(pitch, str) or pitch not in PITCHES:
                raise VoiceScriptError(f"{label} has unsupported pitch: {pitch}")
            style = (
                None if rate == "medium" else str(rate),
                None if pitch == "medium" else str(pitch),
            )
            if current_style != style:
                close_style()
                attributes = []
                if style[0]:
                    attributes.append(f'rate="{style[0]}"')
                if style[1]:
                    attributes.append(f'pitch="{style[1]}"')
                if attributes:
                    output.append(f"<prosody {' '.join(attributes)}>")
                current_style = style
            # Пробел между репликами: иначе после удаления <cue> Silero видит
            # «кресле.Но» как одно слово, и разметка слов расходится с компилятором.
            glued = say_count and not last_text[-1:].isspace() and not text[:1].isspace()
            output.append((" " if glued else "") + escape(text, quote=False))
            last_text = text
            text_chars += len(text)
            say_count += 1
            continue

        if block_type == "pause":
            _keys(block, {"type", "ms"}, label)
            milliseconds = block.get("ms")
            if (
                not isinstance(milliseconds, int)
                or isinstance(milliseconds, bool)
                or not 1 <= milliseconds <= MAX_PAUSE_MS
            ):
                raise VoiceScriptError(
                    f"{label} pause.ms must be between 1 and {MAX_PAUSE_MS}"
                )
            output.append(f'<break time="{milliseconds}ms"/>')
            continue

        if block_type == "event":
            _keys(block, {"type", "kind", "value", "anchor"}, label)
            kind = block.get("kind")
            value = block.get("value")
            anchor = block.get("anchor")
            if not isinstance(kind, str) or kind not in EVENT_KINDS:
                raise VoiceScriptError(f"{label} has unsupported event kind: {kind}")
            if not isinstance(anchor, str) or anchor not in ANCHORS:
                raise VoiceScriptError(f"{label} has unsupported event anchor: {anchor}")
            if not isinstance(value, str) or not value or len(value) > 32:
                raise VoiceScriptError(
                    f"{label} event.value must contain 1 to 32 characters"
                )
            if kind == "expression" and not _IDENTIFIER_RE.fullmatch(value):
                raise VoiceScriptError(
                    f"{label} expression value must be a stable identifier"
                )
            event_count += 1
            output.append(
                f'<cue id="event-{event_count}" kind="{kind}" '
                f'value="{escape(value, quote=True)}" edge="{anchor}"/>'
            )
            continue

        raise VoiceScriptError(f"{label} has unsupported type: {block_type}")

    close_style()
    output.append("</speak>")
    if not say_count:
        raise VoiceScriptError("voice script must contain at least one say block")
    if text_chars > MAX_TEXT_CHARS:
        raise VoiceScriptError("voice script spoken text is too large")
    return CompiledVoiceScript(
        version=SCRIPT_VERSION,
        performance_xml="".join(output),
        block_count=len(blocks),
        text_chars=text_chars,
    )


# Silero падает на длинном вводе («too long»): в архиве — с ~690 знаков за проход.
CHUNK_CHARS = 450
_PARAGRAPH_RE = re.compile(r"\n\s*\n")
_SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")


def _sentences(text: str, max_chars: int) -> list[tuple[str, bool]]:
    """Split say text into sentences; the flag marks the start of a new paragraph."""

    pieces: list[tuple[str, bool]] = []
    for paragraph_index, paragraph in enumerate(_PARAGRAPH_RE.split(text)):
        for sentence_index, sentence in enumerate(_SENTENCE_RE.split(paragraph.strip())):
            for index, piece in enumerate(textwrap.wrap(sentence, width=max_chars, break_on_hyphens=False)):
                pieces.append((piece.strip(), paragraph_index > 0 and sentence_index == 0 and index == 0))
    return pieces


def split_voice_script(
    payload: Mapping[str, Any], *, max_chars: int = CHUNK_CHARS
) -> list[dict[str, Any]]:
    """Split by say, paragraph, sentence and finally word boundaries for long sentences."""

    compile_voice_script(payload)
    script = _object(payload, "voice script")
    blocks = script.get("blocks")
    if not isinstance(blocks, Sequence) or isinstance(blocks, (str, bytes)):
        return [dict(script)]

    chunks: list[list[dict[str, Any]]] = [[]]
    chars = 0

    def has_say(chunk: list[dict[str, Any]]) -> bool:
        return any(item.get("type") == "say" for item in chunk)

    def start_chunk() -> None:
        nonlocal chars
        current = chunks[-1]
        carried: list[dict[str, Any]] = []
        while current and current[-1].get("type") == "event" and current[-1].get("anchor") == "next_start":
            carried.insert(0, current.pop())
        chunks.append(carried)
        chars = 0

    for raw in blocks:
        block = dict(_object(raw, "voice block"))
        if block.get("type") != "say" or not isinstance(block.get("text"), str):
            chunks[-1].append(block)
            continue
        style = {key: block[key] for key in ("rate", "pitch") if key in block}
        for index, (sentence, new_paragraph) in enumerate(_sentences(block["text"], max_chars)):
            # Каждый say — абзац Линн (как <p> в v1) и отдельный кусок;
            # по предложениям режем только абзац длиннее лимита.
            new_block = index == 0
            if has_say(chunks[-1]) and (
                new_block or new_paragraph or chars + len(sentence) > max_chars
            ):
                start_chunk()
            chunks[-1].append({"type": "say", "text": sentence, **style})
            chars += len(sentence) + 1

    # Хвост из пауз и событий без речи прилипает к предыдущему куску.
    result: list[list[dict[str, Any]]] = []
    for chunk in chunks:
        if has_say(chunk) or not result:
            result.append(chunk)
        else:
            result[-1].extend(chunk)
    if len(result) > 1 and not has_say(result[0]):
        result[1] = result[0] + result[1]
        result.pop(0)
    return [{**script, "blocks": chunk} for chunk in result]
