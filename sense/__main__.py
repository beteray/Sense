"""Launch Edge in app mode on Windows. The UI never needs an inbound network port."""

import asyncio
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from .brain import local_server
from .desktop import WINDOWS
from .server import Server


def launch(url):
    if WINDOWS:
        for folder in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            if folder not in os.environ:
                continue
            edge = Path(os.environ[folder]) / "Microsoft/Edge/Application/msedge.exe"
            if edge.is_file():
                profile = Path(os.environ["LOCALAPPDATA"]) / "Sense" / "Web"
                child = subprocess.Popen(
                    [
                        str(edge),
                        f"--app={url}",
                        f"--user-data-dir={profile}",
                        "--window-size=1120,790",
                        "--no-first-run",
                        "--disable-sync",
                        "--disable-background-networking",
                        "--no-default-browser-check",
                        "--disable-features=msEdgeFirstRunExperience",
                    ]
                )
                return child.pid
    webbrowser.open(url)


async def main():
    with local_server():
        server = await Server().start()
        try:
            if "--headless" in sys.argv:
                print("Sense", server.url, flush=True)
                await asyncio.Event().wait()
            else:
                server.pid = launch(server.url)
                await asyncio.wait_for(server.connected.wait(), 90)
                while True:
                    await server.closed.wait()
                    await asyncio.sleep(4)
                    if not server.sessions:
                        break
        finally:
            await server.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
