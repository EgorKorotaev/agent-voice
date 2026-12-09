import unittest
from unittest.mock import patch

from mcp.shared.memory import create_connected_server_and_client_session

from agent_voice.mcp_server import server
from agent_voice.tts_script import compile_voice_script


class VoiceMcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_discovers_markup_and_forwards_it_through_speak(self):
        blocks = [
            {"type": "say", "text": "Я приду **завтра**."},
            {"type": "say", "text": "Это *ты* звонил?"},
            {"type": "say", "text": "Получилось!"},
        ]
        async with create_connected_server_and_client_session(server) as session:
            tools = {item.name: item for item in (await session.list_tools()).tools}
            guidance = tools["speak"].description
            for token in ("**", "*ты*", "!"):
                self.assertIn(token, guidance)
            with patch("agent_voice.mcp_server.request_voice", return_value={"listeners": 1}) as send:
                result = await session.call_tool("speak", {"blocks": blocks, "speaker": "baya"})
            self.assertFalse(result.isError)
            path, request = send.call_args.args
            self.assertEqual((path, request["speaker"]), ("/api/speak", "baya"))
            script = compile_voice_script(request["performance"])
            for block in blocks:
                self.assertIn(block["text"], script.performance_xml)
