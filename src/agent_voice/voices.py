"""Speakers in the pinned Russian Silero package and the user's playback preference."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal, get_args

# Display order in the upstream README's v5_6_ru table.
Speaker = Literal["aidar", "baya", "kseniya", "xenia", "eugene"]
SPEAKERS = get_args(Speaker)


def preference_path() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "AgentVoice" / "speaker.txt"


def default_speaker() -> str:
    try:
        selected = preference_path().read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return "xenia"
    return selected if selected in SPEAKERS else "xenia"


def save_default_speaker(speaker: str) -> None:
    if speaker not in SPEAKERS:
        raise ValueError(f"Unknown speaker: {speaker}")
    path = preference_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(speaker.encode("utf-8"))
    try:
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)
