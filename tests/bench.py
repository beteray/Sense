"""Warm text-to-reply latency on an actual local socket, no UI, LLM or speech."""

import asyncio
import json
import math
import platform
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

from sense.server import Server
from sense.shortcuts import Shortcuts


def stats(values):
    ordered = sorted(values)
    return {
        f"p{p}_ms": round(ordered[math.ceil(p * len(values) / 100) - 1], 4)
        for p in (50, 95, 99, 100)
    }


async def measure(n=1000):
    cases = [
        ("Ile to 42 razy 8?", "336"),
        ("What is (120 + 8) / 4?", "32"),
        ("Co potrafisz?", "Spróbuj"),
        ("Help", "Try"),
    ]
    directory = tempfile.TemporaryDirectory()
    server = await Server(Shortcuts(Path(directory.name) / "phrases.json")).start(warm=False)
    try:
        loopback, engine = [], []
        async with (
            ClientSession() as http,
            http.ws_connect(server.url + "/ws", origin=server.url, protocols=[server.token]) as ws,
        ):
            await ws.receive_json(timeout=3)
            for i in range(-40, n):
                q, expected = cases[i % len(cases)]
                t = time.perf_counter_ns()
                await ws.send_json({"type": "ask", "text": q})
                data = await ws.receive_json(timeout=3)
                total = (time.perf_counter_ns() - t) / 1e6
                if data.get("route") != "local" or not data["text"].startswith(expected):
                    raise AssertionError(data)
                if i >= 0:
                    engine.append(data["ms"])
                    loopback.append(total)
        return {
            "platform": platform.platform(),
            "requests": n,
            "warmups": 40,
            "cases": [q for q, _ in cases],
            "engine": stats(engine),
            "websocket": stats(loopback),
            "over_30_ms": sum(v > 30 for v in loopback),
        }
    finally:
        await server.close()
        directory.cleanup()


if __name__ == "__main__":
    print(json.dumps(asyncio.run(measure()), ensure_ascii=False, indent=2))
