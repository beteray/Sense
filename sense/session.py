"""Per-connection state, cancellable streaming and a single-use confirmation boundary."""

import asyncio
import secrets
import subprocess
import time
from collections import deque
from contextlib import suppress

from aiohttp import ClientError

from . import desktop, voice
from .commands import answer, language_of, normalize, parse


class Session:
    def __init__(self, ws, brain, shortcuts):
        self.shortcuts = shortcuts
        self.ws = ws
        self.brain = brain
        self.jobs = {}
        self.history = deque(maxlen=12)
        self.windows = []
        self.voice_guide = False
        self.pending = None
        self.turn = 0
        self.image = self.selected = None
        self.lang = "pl"
        self.timer = None

    def tr(self, pl, en):
        return pl if self.lang == "pl" else en

    async def send(self, kind, **data):
        if kind in {
            "delta",
            "done",
            "error",
            "transcript",
            "windows",
            "attachment",
            "preview",
            "speechError",
        }:
            data["turn"] = self.turn
        await self.ws.send_json({"type": kind, **data})

    async def stop(self, key):
        task = self.jobs.pop(key, None)
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError, ConnectionError):
                await task

    async def close(self):
        parse.cache_clear()
        for key in list(self.jobs):
            await self.stop(key)

    async def dispatch(self, msg):
        if isinstance(msg, bytes):
            await self.stop("turn")
            self.pending = None
            self.jobs["turn"] = asyncio.create_task(
                self.run({"type": "audio", "pcm": msg, "guide": self.voice_guide})
            )
            self.voice_guide = False
            return
        if not isinstance(msg, dict):
            return
        kind = msg.get("type")
        if kind in ("ask", "confirm", "cancel", "clear", "windows", "capture", "voiceSettings"):
            n = msg.get("turn", 0)
            if type(n) is not int or not 0 <= n < 2**32:
                return
            self.turn = n
        if msg.get("lang") in ("pl", "en") and kind in (
            "ask",
            "windows",
            "capture",
            "voiceSettings",
        ):
            self.lang = msg["lang"]
        if kind in ("shortcuts", "bind", "forget"):
            try:
                if kind != "shortcuts":
                    self.shortcuts.change(msg["name"], msg["steps"] if kind == "bind" else None)
                await self.send(
                    "shortcuts", entries=self.shortcuts.entries, invalid=self.shortcuts.invalid
                )
            except (KeyError, ValueError, OSError, TypeError):
                await self.send("shortcutError")
        elif kind == "status":
            await self.send(
                "status",
                model=await self.brain.available(),
                windows=desktop.WINDOWS,
                asr=voice.ready(voice.ASR),
                tts=all(voice.ready(n) for n in voice.VOICES.values()),
            )
        elif kind == "speak":
            await self.stop("speech")
            self.jobs["speech"] = asyncio.create_task(self.speak(msg))
        elif kind == "voiceSettings":
            self.voice_guide = msg.get("guide") is True
        elif kind == "detach":
            self.image = self.selected = None
        elif kind in ("ask", "confirm", "cancel", "clear", "windows", "capture"):
            await self.stop("turn")
            await self.stop("speech")
            if kind != "confirm":
                self.pending = None
            if kind == "clear":
                self.history.clear()
                parse.cache_clear()
                self.image = self.selected = None
                self.windows = []
            elif kind != "cancel":
                self.jobs["turn"] = asyncio.create_task(self.run(msg))

    async def speak(self, msg):
        try:
            turn = self.turn
            lang = msg.get("lang", self.lang)
            audio = await asyncio.to_thread(voice.synthesize, msg["text"], lang)
            await self.ws.send_bytes(turn.to_bytes(4, "big") + audio)
        except (KeyError, ValueError, RuntimeError, TypeError):
            await self.send("speechError")

    async def ring(self, seconds):
        await asyncio.sleep(seconds)
        self.timer = None
        await self.send("alarm")

    async def fast(self, intent):
        kind = intent.kind
        if (result := answer(intent)) is not None:
            return result
        if kind in ("timer", "cancel"):
            await self.stop("timer")
            self.timer = None
            if kind == "cancel":
                await self.send("timer", seconds=0)
                return self.tr("Minutnik wyłączony.", "Timer off.")
            seconds = int(intent.arg)
            self.timer = time.monotonic() + seconds
            self.jobs["timer"] = asyncio.create_task(self.ring(seconds))
            await self.send("timer", seconds=seconds)
            h, m = divmod(seconds, 3600)
            m, s = divmod(m, 60)
            duration = f"{h:02}:{m:02}:{s:02}"
            return self.tr("Minutnik ustawiony na ", "Timer set for ") + duration + "."
        if not desktop.WINDOWS:
            return self.tr(
                "Sterowanie pulpitem wymaga Windows 11.", "Desktop controls require Windows 11."
            )
        if kind in desktop.MEDIA or kind == "open":
            await asyncio.to_thread(desktop.execute, kind, intent.arg)
            return self.tr("Wysłano polecenie do Windows.", "Command sent to Windows.")
        if kind == "screen":
            await self.list_windows()
            return self.tr(
                "Wybierz okno, sprawdź podgląd i wyślij pytanie.",
                "Choose a window, review the preview and send a question.",
            )
        info = await asyncio.to_thread(desktop.inspect_window, kind, target=intent.arg)
        if "labels" in info:
            head = (
                self.tr("Brak jednoznacznego dopasowania. ", "No unique match. ")
                if info.get("unresolved")
                else ""
            )
            return (
                head
                + info["title"]
                + "\n"
                + (" · ".join(info["labels"]) or self.tr("Brak przycisków.", "No buttons."))
            )
        return await self.preview(info, intent.arg, kind == "click")

    async def preview(self, info, target, request_click):
        label = info["meta"]["label"]
        title = info["window"]["title"]
        token = None
        if request_click and info["canInvoke"]:
            token = secrets.token_urlsafe(16)
            self.pending = (
                token,
                {
                    "window": info["window"],
                    "target": target,
                    "expected": info["meta"],
                    "expires": time.monotonic() + 25,
                },
            )
        await self.send("preview", image=info["image"], token=token, title=title, label=label)
        result = f"{title} · {label}"
        if request_click:
            result += (
                self.tr(" — potwierdź kliknięcie.", " — confirm click.")
                if token
                else self.tr(" — dostępny tylko podgląd.", " — preview only.")
            )
        return result

    async def guide(self, goal, window, image):
        info = await asyncio.to_thread(desktop.inspect_window, "candidates", window=window)
        entries = info["items"]
        index, tip = await self.brain.guide(goal, [m["label"] for m in entries], image)
        if not index:
            return tip
        chosen = entries[index - 1]
        target = normalize(chosen["label"].replace("&", ""))
        current = await asyncio.to_thread(
            desktop.inspect_window, "click", window=window, target=target
        )
        if current.get("meta") != chosen:
            return self.tr(
                "Okno się zmieniło. Dołącz je ponownie.", "Window changed. Attach it again."
            )
        caption = await self.preview(current, target, True)
        return tip + "\n" + caption

    async def list_windows(self):
        info = await asyncio.to_thread(desktop.inspect_window, "windows")
        self.windows = info["windows"]
        await self.send("windows", titles=[w["title"] for w in self.windows])

    async def confirm(self, token):
        pending, self.pending = self.pending, None
        if not pending or pending[0] != token or time.monotonic() > pending[1]["expires"]:
            return self.tr("Potwierdzenie wygasło.", "Confirmation expired.")
        await asyncio.to_thread(desktop.inspect_window, "invoke", **pending[1])
        return self.tr("Przekazano kliknięcie do aplikacji.", "Click sent to the app.")

    async def run(self, msg):
        kind = msg["type"]
        try:
            if kind == "windows":
                await self.list_windows()
                return
            if kind == "capture":
                index = msg["index"]
                if type(index) is not int or not 0 <= index < len(self.windows):
                    raise ValueError
                window = self.windows[index]
                self.windows = []
                info = await asyncio.to_thread(desktop.inspect_window, "capture", window=window)
                self.image = info["image"]
                self.selected = window
                await self.send("attachment", **info)
                return
            if kind == "confirm":
                await self.send("done", text=await self.confirm(msg["token"]), route="desktop")
                return
            if kind == "audio":
                start = time.perf_counter()
                text = await asyncio.to_thread(voice.transcribe, msg["pcm"])
                if not text:
                    raise ValueError
                await self.send("transcript", text=text, ms=(time.perf_counter() - start) * 1000)
            else:
                text = msg["text"].strip()
            if not text or len(text) > 4000:
                raise ValueError
            await self.ask(text, msg.get("guide") is True)
        except (
            OSError,
            ValueError,
            RuntimeError,
            KeyError,
            IndexError,
            AttributeError,
            TypeError,
            subprocess.SubprocessError,
        ):
            if kind == "audio":
                error = self.tr(
                    "Nie udało się rozpoznać mowy. Spróbuj ponownie.",
                    "Speech not recognized. Please retry.",
                )
            elif kind in ("capture", "windows") and not desktop.WINDOWS:
                error = self.tr(
                    "Ten podgląd wymaga Windows 11.", "Window previews require Windows 11."
                )
            else:
                error = self.tr(
                    "Nie potwierdzono operacji. Sprawdź okno lub treść polecenia.",
                    "Could not verify the operation. Check the window or command.",
                )
            await self.send("error", text=error)

    async def ask(self, text, guide=False):
        started = time.perf_counter()
        image, window = self.image, self.selected
        self.image = self.selected = None
        self.lang = language_of(text, self.lang)
        intent = None if image else parse(text, self.lang)
        steps = None if image or intent else self.shortcuts.lookup(text)
        if steps:
            route = "local"
            if not desktop.WINDOWS and any(
                i.kind in desktop.MEDIA or i.kind == "open" for i in steps
            ):
                result = self.tr("Ten skrót wymaga Windows 11.", "This shortcut needs Windows 11.")
            else:
                lines = []
                for i in steps:
                    try:
                        lines.append(await self.fast(i))
                    except OSError:
                        lines.append(
                            self.tr("Zatrzymano na kroku ", "Stopped at step ")
                            + str(len(lines) + 1)
                        )
                        break
                result = "\n".join(lines)
        elif intent:
            self.lang = intent.lang
            result = await self.fast(intent)
            route = "local"
        else:
            route = "vision" if image else "model"
            result = ""
            try:
                if image and window and guide:
                    result = await self.guide(text, window, image)
                else:
                    async for part in self.brain.stream(text, list(self.history), image):
                        result += part
                        await self.send("delta", text=part, lang=self.lang)
                if not result.strip():
                    raise RuntimeError
            except (ClientError, TimeoutError, RuntimeError, ValueError, KeyError, TypeError):
                await self.send(
                    "error",
                    text=self.tr(
                        "Model lokalny jest niedostępny. Uruchom Setup.cmd, a potem Start.cmd. Polecenia z listy nadal działają.",
                        "Local model unavailable. Run Setup.cmd, then Start.cmd. Built-in commands are still available.",
                    ),
                )
                return
        elapsed = (time.perf_counter() - started) * 1000
        self.history.extend(
            [
                {"role": "user", "content": text[:1200]},
                {"role": "assistant", "content": result[:1600]},
            ]
        )
        await self.send("done", text=result, route=route, ms=elapsed, lang=self.lang)
