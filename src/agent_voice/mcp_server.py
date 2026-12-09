"""Agent Voice tools for stdio MCP clients."""

import logging
import os
from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field

from .client import request_voice
from .telegram import send_note
from .voices import Speaker


class Block(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Say(Block):
    type: Literal["say"]
    text: str = Field(min_length=1, max_length=20000)
    rate: Literal["slow", "medium", "fast", "x-fast"] = "medium"
    pitch: Literal["x-low", "low", "medium", "high", "x-high"] = "medium"


class Pause(Block):
    type: Literal["pause"]
    ms: int = Field(ge=1, le=10000)


class Event(Block):
    type: Literal["event"]
    kind: Literal["expression", "emoji_burst"]
    value: str = Field(min_length=1, max_length=32)
    anchor: Literal["previous_end", "next_start"]


Blocks = list[Say | Pause | Event]
server = FastMCP("Agent Voice")


def payload(blocks: Blocks, speaker: Speaker | None) -> dict:
    request = {"performance": {"version": 1, "blocks": [b.model_dump() for b in blocks]}}
    selected = speaker or os.environ.get("AGENT_VOICE_SPEAKER")
    if selected:
        request["speaker"] = selected
    return request


@server.tool()
def voice_status() -> dict:
    """Check the local model and connected subtitle players."""
    return request_voice("/health")


@server.tool()
def speak(blocks: Blocks, speaker: Speaker | None = None) -> dict:
    """Speak Russian through connected local players. Returns listener count and duration."""
    return request_voice("/api/speak", payload(blocks, speaker))


def telegram_voice(blocks: Blocks, speaker: Speaker | None = None) -> dict:
    """Send a voice message to the Telegram chat configured by the operator."""
    return send_note(payload(blocks, speaker))


def main() -> None:
    # Telegram's Bot API puts the token in the URL. httpx logs URLs at INFO.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    if os.environ.get("AGENT_VOICE_BOT_TOKEN") and os.environ.get("AGENT_VOICE_CHAT_ID"):
        server.tool()(telegram_voice)
    server.run(transport="stdio")
