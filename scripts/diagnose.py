"""Write a local diagnostic report. No input from personal windows or devices."""

import asyncio
import base64
import io
import json
import platform
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout
from PIL import Image

from sense.brain import MODEL, Brain, local_server
from sense.desktop import inspect_window
from tests.bench import measure


def window():
    # An isolated target with a harmless observable state transition, no input into user apps.
    name = "SenseFixture" + uuid.uuid4().hex
    script = """
    Add-Type -AssemblyName System.Windows.Forms
    $form = New-Object System.Windows.Forms.Form
    $form.Text = 'NAME'
    $button = New-Object System.Windows.Forms.Button
    $button.Text = 'SenseButton'
    $button.Dock = 'Fill'
    $button.Add_Click({ $form.Text = 'NAMEDone' })
    $form.Controls.Add($button)
    [System.Windows.Forms.Application]::Run($form)
    """
    child = subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-STA",
            "-Command",
            script.replace("NAME", name),
        ]
    )
    try:

        def lookup(title):
            for _ in range(8):
                available = inspect_window("windows")["windows"]
                for w in available:
                    if w["pid"] == child.pid and w["title"] == title:
                        return w
                time.sleep(0.25)
            raise AssertionError("Windows fixture not visible or button did not react")

        w = lookup(name)
        preview = inspect_window("click", window=w, target="sensebutton")
        frame = Image.open(io.BytesIO(base64.b64decode(preview["image"])))
        frame.load()
        if (
            not preview["canInvoke"]
            or min(frame.size) < 50
            or frame.convert("L").getextrema()[0] == frame.convert("L").getextrema()[1]
        ):
            raise AssertionError("UIA invoke unavailable or invalid window capture")
        inspect_window(
            "invoke",
            window=w,
            target="sensebutton",
            expected=preview["meta"],
            expires=time.monotonic() + 15,
        )
        lookup(name + "Done")
        return {"frame": frame.size, "verified_title_change": True}
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(10)


async def infer(brain, prompt, image=None):
    text = ""
    start = time.perf_counter()
    first = None
    async for part in brain.stream(prompt, [], image):
        if first is None:
            first = time.perf_counter() - start
        text += part
    if not text.strip():
        raise AssertionError("Empty model reply")
    return {
        "text": text,
        "first_ms": round(first * 1000, 1),
        "total_ms": round((time.perf_counter() - start) * 1000, 1),
    }


async def model():
    async with ClientSession(timeout=ClientTimeout(total=200), trust_env=False) as http:
        brain = Brain(http)
        if not await brain.preload():
            raise RuntimeError("Preload failed. Check Setup.cmd and local port 11439.")
        sample = io.BytesIO()
        Image.new("RGB", (336, 336), (0, 0, 255)).save(sample, format="PNG")
        pl = await infer(brain, "Jak nazywa się stolica Polski? Odpowiedz jednym słowem.")
        en = await infer(brain, "What is the capital of Italy? Reply in one English word.")
        vision = await infer(
            brain,
            "Which color fills the image? Answer with the English color name only.",
            base64.b64encode(sample.getvalue()).decode(),
        )
        async with http.get(brain.url + "/api/ps", allow_redirects=False) as r:
            info = next(x for x in (await r.json())["models"] if x["name"] == MODEL)
        return {
            "pl": pl,
            "en": en,
            "vision": vision,
            "vram_bytes": info["size_vram"],
            "correct": "warszawa" in pl["text"].lower()
            and "rome" in en["text"].lower()
            and "blue" in vision["text"].lower(),
        }


def command(*args):
    run = subprocess.run(
        args, check=False, timeout=180, capture_output=True, encoding="utf-8", errors="replace"
    )
    if run.returncode:
        raise RuntimeError((run.stdout + run.stderr)[-3000:])
    return (run.stdout + run.stderr)[-1200:]


def main():
    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "platform": platform.platform(),
        "checks": {},
    }

    def check(key, fn, valid=bool):
        try:
            data = fn()
            ok = bool(valid(data))
        except Exception as e:  # noqa: BLE001 - record each failed probe and continue
            ok, data = False, str(e)
        print(key, "PASS" if ok else "FAIL", data, flush=True)
        report["checks"][key] = {"passed": ok, "details": data}

    for module in ("unittest", "tests.speech", "tests.ui", "scripts.cuda_check"):
        check(module, lambda m=module: command(sys.executable, "-m", m))
    check("warm_text", lambda: asyncio.run(measure()), lambda d: d["websocket"]["p95_ms"] <= 30)
    check("Windows UI Automation", window)
    check(
        "NVIDIA",
        lambda: command(
            "nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv"
        ),
    )

    def test_ai():
        with local_server():
            return asyncio.run(model())

    check("Qwen", test_ai, lambda d: d["correct"])
    check("GPU offload", lambda: report["checks"]["Qwen"]["details"]["vram_bytes"], lambda n: n > 0)
    folder = Path(".reports")
    folder.mkdir(exist_ok=True)
    file = folder / datetime.now().strftime("sense-%Y%m%d-%H%M%S.json")
    file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(file.resolve())
    if not all(r["passed"] for r in report["checks"].values()):
        sys.exit(1)


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Run this diagnostic on Windows 11.")
    main()
