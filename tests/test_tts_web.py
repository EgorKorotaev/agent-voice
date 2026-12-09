import unittest

from agent_voice.tts_web import PlaybackHub


class FakeSocket:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.messages: list[dict[str, object]] = []

    async def send_json(self, payload: dict[str, object]) -> None:
        if self.fail:
            raise RuntimeError("closed")
        self.messages.append(payload)


class PlaybackHubTests(unittest.IsolatedAsyncioTestCase):
    async def test_broadcast_delivers_manifest_and_prunes_stale_clients(self) -> None:
        hub = PlaybackHub()
        live = FakeSocket()
        stale = FakeSocket(fail=True)
        hub.clients.update((live, stale))
        hub.client_kinds[live] = "companion"
        hub.client_kinds[stale] = "console"

        manifest = {"audio": {"data": "encoded"}, "timeline": {"words": []}}
        delivered = await hub.broadcast(manifest)

        self.assertEqual(delivered, 1)
        self.assertEqual(live.messages, [{"type": "voice", "manifest": manifest}])
        self.assertEqual(hub.clients, {live})
        self.assertEqual(hub.listener_counts(), {"companion": 1})
