from typing import Any

import httpx

from .server import PORT


def request_voice(path: str, payload: dict | None = None) -> dict[str, Any]:
    """Call the installed service. The local request never needs a proxy."""
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=180, trust_env=False) as client:
            response = client.get(path) if payload is None else client.post(path, json=payload)
    except httpx.RequestError as exc:
        raise RuntimeError(f"Local voice service unavailable on port {PORT}: {exc}") from exc
    if response.is_error:
        raise ValueError(f"Voice service returned {response.status_code}: {response.text[:600]}")
    return response.json()


def utterance(text: str, speaker: str | None = None) -> dict:
    request = {"performance": {"version": 1, "blocks": [{"type": "say", "text": text}]}}
    if speaker:
        request["speaker"] = speaker
    return request
