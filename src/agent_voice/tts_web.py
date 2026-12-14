"""Optional local web console for the Lynne TTS adapter."""

from __future__ import annotations

import asyncio
import time
from importlib.resources import files
import os
from pathlib import Path
from typing import Any

from .tts_silero import SileroSynthesizer, SileroUnavailableError, SynthesisOptions
from .tts_script import compile_voice_script, split_voice_script
from .voices import SPEAKERS, Speaker, default_speaker, save_default_speaker
from .voices import data_home
from . import __version__

try:
    from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
    from fastapi.concurrency import run_in_threadpool
    from fastapi.responses import HTMLResponse
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from pydantic import BaseModel, Field
except ImportError as exc:  # pragma: no cover - exercised only without the optional extra
    raise RuntimeError("Install agent-voice to run the TTS web service") from exc


class SynthesisRequest(BaseModel):
    performance: dict[str, Any]
    speaker: Speaker = Field(default_factory=default_speaker)
    sample_rate: int = 48_000
    intensity: int = Field(default=3, ge=0, le=3)
    rate: str = "medium"
    pitch: str = "medium"
    put_accent: bool = True
    put_yo: bool = True


def _configured_model_path() -> Path:
    configured = os.environ.get("AGENT_VOICE_MODEL") or data_home() / "models" / "v5_6_ru.pt"
    return Path(configured).expanduser().resolve()


app = FastAPI(title="Agent Voice", version=__version__)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
synthesizer = SileroSynthesizer(_configured_model_path())
speech_queue = asyncio.Lock()
update_pending = False
playback_until = 0.0


@app.post("/api/update/{action}")
async def update_state(action: str, x_agent_voice_update: str = Header(default="")):
    global update_pending
    if not x_agent_voice_update or x_agent_voice_update != os.environ.get("AGENT_VOICE_UPDATE_TOKEN"):
        raise HTTPException(status_code=403)
    if action not in {"drain", "resume"}:
        raise HTTPException(status_code=404)
    update_pending = action == "drain"
    if update_pending:
        async with speech_queue:
            await asyncio.sleep(max(0, playback_until - time.monotonic()))
    return {"ok": True}



class PlaybackHub:
    """Connected local playback consoles."""

    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.client_kinds: dict[WebSocket, str] = {}

    async def connect(self, websocket: WebSocket, *, client_kind: str = "unknown") -> None:
        await websocket.accept()
        self.clients.add(websocket)
        self.client_kinds[websocket] = client_kind

    def disconnect(self, websocket: WebSocket) -> None:
        self.clients.discard(websocket)
        self.client_kinds.pop(websocket, None)

    def listener_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for client in self.clients:
            kind = self.client_kinds.get(client, "unknown")
            counts[kind] = counts.get(kind, 0) + 1
        return counts

    async def broadcast(self, manifest: dict[str, object]) -> int:
        delivered = 0
        stale: list[WebSocket] = []
        payload = {"type": "voice", "manifest": manifest}
        for client in tuple(self.clients):
            try:
                await client.send_json(payload)
                delivered += 1
            except Exception:
                stale.append(client)
        for client in stale:
            self.disconnect(client)
        return delivered


playback = PlaybackHub()


def _build_manifest(request: SynthesisRequest) -> dict[str, object]:
    compiled_script = compile_voice_script(request.performance)
    manifest = synthesizer.synthesize(
        compiled_script.performance_xml,
        SynthesisOptions(
            speaker=request.speaker,
            sample_rate=request.sample_rate,
            intensity=request.intensity,
            rate=request.rate,
            pitch=request.pitch,
            put_accent=request.put_accent,
            put_yo=request.put_yo,
        ),
    )
    manifest["input"] = {
        "format": "structured-performance",
        "version": compiled_script.version,
        "block_count": compiled_script.block_count,
        "text_chars": compiled_script.text_chars,
    }
    return manifest


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return files("agent_voice.resources").joinpath("tts-console.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, object]:
    return {
        "status": "ready" if synthesizer.model_path.is_file() else "model-missing",
        "model_path": str(synthesizer.model_path),
        "loaded": synthesizer.loaded,
        "listeners": playback.listener_counts(),
        "service": "agent-voice",
        "version": __version__,
        "synthesis_protocol": 1,
        "default_speaker": default_speaker(),
    }


@app.get("/api/speakers")
def speakers() -> dict[str, object]:
    try:
        available = synthesizer.speakers()
        return {"speakers": [s for s in SPEAKERS if s in available], "default_speaker": default_speaker()}
    except SileroUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


class VoicePreference(BaseModel):
    speaker: Speaker


@app.post("/api/speakers/default")
def choose_voice(preference: VoicePreference) -> dict[str, str]:
    save_default_speaker(preference.speaker)
    return {"default_speaker": preference.speaker}


@app.websocket("/ws/playback")
async def playback_socket(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if origin and origin != f"http://{websocket.headers.get('host')}":
        await websocket.close(code=1008)
        return
    client_kind = websocket.query_params.get("client", "unknown")
    if client_kind not in {"companion", "console"}:
        client_kind = "unknown"
    await playback.connect(websocket, client_kind=client_kind)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        playback.disconnect(websocket)


@app.post("/api/synthesize")
def synthesize(request: SynthesisRequest) -> dict[str, object]:
    try:
        return _build_manifest(request)
    except (ValueError, SileroUnavailableError) as exc:
        status = 503 if isinstance(exc, SileroUnavailableError) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@app.post("/api/speak")
async def speak(request: SynthesisRequest) -> dict[str, object]:
    """Synthesize once, push to consoles, and return only a compact receipt."""

    global playback_until
    # Длинную реплику синтезируем по кускам (абзацы/предложения) и отдаём
    # последовательно: консоль ставит их в очередь, первый кусок звучит,
    # пока синтезируется следующий.
    try:
        listeners = 0
        duration = 0.0
        words = 0
        async with speech_queue:
            if update_pending:
                raise HTTPException(status_code=503, detail="Agent Voice is updating")
            for part in split_voice_script(request.performance):
                chunk = request.model_copy(update={"performance": part})
                manifest = await run_in_threadpool(_build_manifest, chunk)
                listeners = max(listeners, await playback.broadcast(manifest))
                audio = manifest.get("audio")
                if isinstance(audio, dict):
                    seconds = float(audio.get("duration_seconds") or 0)
                    duration += seconds
                    if listeners:
                        playback_until = max(time.monotonic(), playback_until) + seconds
                words += len(manifest.get("timeline", {}).get("words", []))
        return {
            "status": "delivered" if listeners else "no_listeners",
            "listeners": listeners,
            "duration_seconds": duration,
            "words": words,
            "speaker": request.speaker,
        }
    except (ValueError, SileroUnavailableError) as exc:
        status = 503 if isinstance(exc, SileroUnavailableError) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
