"""Loopback integration tests. No real model required here."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp import ClientSession, WSServerHandshakeError, web

from sense.brain import MODEL
from sense.server import Server
from sense.shortcuts import Shortcuts


class Connection(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.server = await Server(Shortcuts(Path(directory.name) / "phrases.json")).start(
            warm=False
        )
        self.addAsyncCleanup(self.server.close)
        self.http = ClientSession()
        self.addAsyncCleanup(self.http.close)
        self.ws = await self.connect()
        self.addAsyncCleanup(self.ws.close)
        await self.get("ready")

    async def connect(self, origin=None, token=None):
        return await self.http.ws_connect(
            self.server.url + "/ws",
            origin=origin or self.server.url,
            protocols=[token or self.server.token],
        )

    async def get(self, kind):
        msg = await self.ws.receive_json(timeout=4)
        self.assertEqual(msg["type"], kind)
        return msg

    async def ask(self, text):
        await self.ws.send_json({"type": "ask", "text": text})

    async def test_boundary(self):
        with self.assertRaises(WSServerHandshakeError):
            await self.connect(origin="http://example.org")
        with self.assertRaises(WSServerHandshakeError):
            await self.connect(token="wrong")
        for headers in [{"Host": "example.org"}, {"Sec-Fetch-Site": "cross-site"}]:
            async with self.http.get(self.server.url, headers=headers) as r:
                self.assertEqual(r.status, 403)

    async def test_fast_timer_and_malformed_input(self):
        await self.ws.send_bytes(b"bad")
        await self.get("error")
        await self.ask("Ile to 8 razy 9?")
        self.assertEqual((await self.get("done"))["text"], "72")
        await self.ask("set timer for 1 second")
        self.assertEqual((await self.get("timer"))["seconds"], 1)
        await self.get("done")
        await self.get("alarm")

    async def test_click_needs_fresh_one_shot_token(self):
        info = {
            "window": {"title": "Local"},
            "meta": {"label": "Yes"},
            "canInvoke": True,
            "image": "preview",
        }
        with (
            patch("sense.desktop.WINDOWS", True),
            patch("sense.desktop.inspect_window", return_value=info) as call,
        ):
            await self.ask("click Yes")
            token = (await self.get("preview"))["token"]
            await self.get("done")
            self.assertEqual(call.call_count, 1)
            for _ in range(2):
                await self.ws.send_json({"type": "confirm", "token": token})
                await self.get("done")
            self.assertEqual(call.call_count, 2)
            self.assertEqual(call.call_args.args, ("invoke",))
            await self.ask("click Yes")
            token = (await self.get("preview"))["token"]
            await self.get("done")
            await self.ws.send_json({"type": "cancel"})
            await self.ws.send_json({"type": "confirm", "token": token})
            await self.get("done")
            self.assertEqual(call.call_count, 3)

    async def test_ollama_protocol_stream_history_and_one_frame(self):
        received = []

        async def handler(request):
            received.append(await request.json())
            lines = [
                json.dumps({"message": {"content": s}, "done": i == 1})
                for i, s in enumerate(["Text ", "open notepad"])
            ]
            return web.Response(text="\n".join(lines) + "\n")

        app = web.Application()
        app.router.add_post("/api/chat", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        self.server.brain.url = f"http://127.0.0.1:{runner.addresses[0][1]}"
        session = self.server.sessions[0]
        session.image = "jpeg"
        with patch("sense.desktop.execute") as action:
            for q in ["time", "more details"]:
                await self.ask(q)
                self.assertEqual((await self.get("delta"))["text"], "Text ")
                await self.get("delta")
                self.assertEqual((await self.get("done"))["text"], "Text open notepad")
            action.assert_not_called()
        self.assertEqual(received[0]["model"], MODEL)
        self.assertEqual(received[0]["messages"][-1]["images"], ["jpeg"])
        self.assertEqual(received[1]["messages"][-2]["content"], "Text open notepad")
        self.assertNotIn("jpeg", json.dumps(received[1]))

    async def test_interrupt_discards_partial_turn(self):
        async def slow(*args):
            yield "..."
            await asyncio.sleep(20)

        with patch.object(self.server.brain, "stream", slow):
            await self.ask("explain something")
            await self.get("delta")
            await self.ask("12*7")
            self.assertEqual((await self.get("done"))["text"], "84")
            self.assertEqual(len(self.server.sessions[0].history), 2)

    async def test_guided_action_never_autoexecutes_and_rejects_moved_targets(self):
        session = self.server.sessions[0]
        window = {"title": "Test", "pid": 14}
        meta = {"label": "Dalej", "rect": [10, 10, 20, 20]}
        choices = {"items": [meta]}
        preview = {"window": window, "meta": meta, "image": "jpeg", "canInvoke": True}
        moved = {**preview, "meta": {**meta, "rect": [11, 10, 21, 20]}}
        calls = [choices, preview, choices, moved]
        with (
            patch("sense.desktop.inspect_window", side_effect=calls) as get,
            patch.object(self.server.brain, "guide", return_value=(1, "Proponuję Dalej.")),
        ):
            for idx in range(2):
                session.selected = window
                session.image = "jpeg"
                await self.ws.send_json({"type": "ask", "text": "Chcę kontynuować.", "guide": True})
                if idx == 0:
                    self.assertTrue((await self.get("preview"))["token"])
                    self.assertIn("Dalej", (await self.get("done"))["text"])
                else:
                    self.assertIn("zmieniło", (await self.get("done"))["text"])
            self.assertEqual([x.args[0] for x in get.call_args_list], ["candidates", "click"] * 2)

    async def test_guide_schema_denies_arbitrary_targets(self):
        async def handler(request):
            body = await request.json()
            self.assertEqual(body["format"]["properties"]["index"]["maximum"], 1)
            return web.json_response({"message": {"content": '{"index":2,"tip":"Click it"}'}})

        app = web.Application()
        app.router.add_post("/api/chat", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        self.server.brain.url = f"http://127.0.0.1:{runner.addresses[0][1]}"
        with self.assertRaises(ValueError):
            await self.server.brain.guide("Continue", ["Next"], "jpeg")
