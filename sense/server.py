"""Loopback-only UI and per-window WebSocket controller."""

import asyncio
import json
import secrets
import threading
from contextlib import suppress
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

from . import desktop, voice
from .brain import Brain
from .session import Session
from .shortcuts import Shortcuts

STATIC = Path(__file__).with_name("static")
POLICY = (
    "default-src 'self'; connect-src 'self' ws://127.0.0.1:*; object-src 'none'; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'none'; "
    "img-src 'self' data:; media-src blob:; style-src 'self' 'unsafe-inline'"
)


class Server:
    def __init__(self, shortcuts=None):
        self.shortcuts = shortcuts or Shortcuts()
        self.token = secrets.token_urlsafe(32)
        self.pid = self.restore = None
        self.sessions = []
        self.hotkey = False
        self.closed = asyncio.Event()
        self.connected = asyncio.Event()
        self.warm_jobs = []

    async def start(self, warm=True):
        self.http = ClientSession(timeout=ClientTimeout(total=150, connect=3), trust_env=False)
        self.brain = Brain(self.http)
        app = web.Application()
        app.router.add_get("/", self.file)
        app.router.add_get("/ws", self.socket)
        app.router.add_get("/{name}", self.file)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.host = f"127.0.0.1:{self.runner.addresses[0][1]}"
        self.url = "http://" + self.host
        if desktop.WINDOWS and warm:
            loop = asyncio.get_running_loop()

            def toggle():
                if self.sessions:
                    asyncio.create_task(self.sessions[-1].send("hotkey"))

            threading.Thread(
                target=desktop.hotkey,
                args=(
                    lambda: loop.call_soon_threadsafe(toggle),
                    lambda ok: loop.call_soon_threadsafe(setattr, self, "hotkey", ok),
                ),
                daemon=True,
            ).start()
        if warm:
            self.warm_jobs = [
                asyncio.create_task(asyncio.to_thread(voice.warm)),
                asyncio.create_task(self.brain.preload()),
            ]
        return self

    async def close(self):
        for session in list(self.sessions):
            await session.ws.close()
        for job in self.warm_jobs:
            job.cancel()
        await asyncio.gather(*self.warm_jobs, return_exceptions=True)
        await self.runner.cleanup()
        await self.http.close()

    async def file(self, request):
        if request.host != self.host or request.headers.get("Sec-Fetch-Site") == "cross-site":
            raise web.HTTPForbidden
        name = request.match_info.get("name", "index.html")
        if name not in ("index.html", "style.css", "app.js", "wave.js", "pcm.js", "mark.svg"):
            raise web.HTTPNotFound
        headers = {
            "Content-Security-Policy": POLICY,
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(),geolocation=(),microphone=(self)",
        }
        if name == "index.html":
            html = (STATIC / name).read_text(encoding="utf-8").replace("__SESSION__", self.token)
            return web.Response(text=html, content_type="text/html", headers=headers)
        return web.FileResponse(STATIC / name, headers=headers)

    async def socket(self, request):
        if (
            request.host != self.host
            or request.headers.get("Origin") != self.url
            or request.headers.get("Sec-WebSocket-Protocol") != self.token
        ):
            raise web.HTTPForbidden
        ws = web.WebSocketResponse(protocols=[self.token], max_msg_size=810000, heartbeat=25)
        await ws.prepare(request)
        s = Session(ws, self.brain, self.shortcuts)
        self.sessions.append(s)
        self.connected.set()
        self.closed.clear()
        try:
            await s.send(
                "ready",
                windows=desktop.WINDOWS,
                hotkey=self.hotkey,
                pin=bool(self.pid),
                compact=bool(self.restore),
            )
            async for msg in ws:
                if msg.type == WSMsgType.BINARY:
                    await s.dispatch(msg.data)
                elif msg.type == WSMsgType.TEXT and len(msg.data) < 20000:
                    with suppress(ValueError, RecursionError):
                        data = json.loads(msg.data)
                        if self.pid and data == {"type": "pin"}:
                            try:
                                self.restore = desktop.resize_app(self.pid, self.restore)
                                await s.send("pinned", compact=bool(self.restore))
                            except OSError:
                                await s.send("pinError")
                        else:
                            await s.dispatch(data)
        finally:
            self.sessions.remove(s)
            await s.close()
            if not self.sessions:
                self.closed.set()
        return ws
