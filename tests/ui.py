"""Headless Chromium/Edge end-to-end check using Piper audio as a virtual microphone."""

import asyncio
import io
import os
import re
import shutil
import tempfile
import wave
from pathlib import Path

from playwright.async_api import async_playwright, expect

from sense.server import Server
from sense.shortcuts import Shortcuts
from sense.voice import synthesize


def sample(path):
    wav = synthesize("Ile to czterdzieści dwa razy osiem?", "pl")
    with wave.open(io.BytesIO(wav), "rb") as src, wave.open(str(path), "wb") as out:
        out.setparams(src.getparams())
        silence = bytes(src.getframerate() * 2)
        out.writeframes(silence + src.readframes(src.getnframes()) + silence * 3)


async def verify(browser, path):
    page = await browser.new_page(viewport={"width": 1120, "height": 750}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda r: (
            errors.append("nonlocal request")
            if not r.url.startswith((path, "blob:", "data:"))
            else None
        ),
    )
    await page.goto(path)
    await page.locator("#help").click()
    await expect(page.locator(".reply p")).to_contain_text("Spróbuj")
    await page.locator("#text").fill("Ile to 15 razy 7?")
    await page.locator("#text").press("Enter")
    await expect(page.locator(".reply p").last).to_have_text("105")
    await page.locator("#past").click()
    await expect(page.locator(".log")).to_have_count(2)
    await page.keyboard.press("Escape")
    await page.locator("#new").click()
    await page.locator("#clock").click()
    await page.get_by_text("5 min", exact=True).click()
    await expect(page.locator("#timer")).to_be_visible()
    await page.locator("#timer button").click()
    await expect(page.locator("#timer")).to_be_hidden()
    await page.locator("#prefs").click()
    await page.locator("#shortcuts").click()
    await page.locator("#phrase").fill("Test przepływu")
    await page.locator("#steps").fill("12 * 8\n15 - 5")
    await page.locator("#savePhrase").click()
    await expect(page.locator(".recipe")).to_have_count(1)
    await page.keyboard.press("Escape")
    await page.locator("#text").fill("Test przepływu")
    await page.locator("#text").press("Enter")
    await expect(page.locator(".reply p").last).to_have_text("96\n10")
    await page.locator("#prefs").click()
    await page.locator("select").select_option("en")
    await page.keyboard.press("Escape")
    await page.locator("#new").click()
    await expect(page.locator("h1")).to_have_text("How can I help?")
    await page.set_viewport_size({"width": 390, "height": 820})
    if not await page.evaluate("document.body.scrollWidth <= innerWidth"):
        raise AssertionError("Horizontal overflow")
    await page.locator("#mic").click()
    await expect(page.locator("#mic")).to_have_attribute("aria-pressed", "true", timeout=12000)
    await expect(page.locator(".user")).to_contain_text(
        re.compile(r"(42|czterdzieści dwa) *(x|×|razy) *(8|osiem)", re.IGNORECASE), timeout=20000
    )
    print("Virtual microphone:", await page.locator(".user").inner_text())
    await expect(page.locator(".reply p")).to_have_text("336", timeout=10000)
    if errors:
        raise AssertionError(errors)
    await page.close()
    print("UI, timer, memory, English, mobile layout and Polish microphone command OK")


async def main():
    directory = tempfile.TemporaryDirectory()
    server = await Server(Shortcuts(Path(directory.name) / "phrases.json")).start(warm=False)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            sample_path = Path(tmp) / "speech.wav"
            sample(sample_path)
            async with async_playwright() as pw:
                options = (
                    {"channel": "msedge"}
                    if os.name == "nt"
                    else {"executable_path": shutil.which("chromium")}
                )
                browser = await pw.chromium.launch(
                    **options,
                    headless=True,
                    args=[
                        "--use-fake-device-for-media-stream",
                        "--use-fake-ui-for-media-stream",
                        "--use-file-for-fake-audio-capture=" + str(sample_path),
                    ],
                )
                try:
                    await verify(browser, server.url)
                finally:
                    await browser.close()
    finally:
        await server.close()
        directory.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
