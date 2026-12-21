"""One-time Windows installer. Runtime never calls the download endpoints."""

import hashlib
import http.client
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from sense.brain import HOST, MODEL, PORTABLE, local_server

URL = "https://github.com/ollama/ollama/releases/download/v0.40.25/ollama-windows-amd64.zip"
DIGEST = "200af8fb0c11526e1f35fff6302edd18908e571da77d30a228eeed49a73b0ec1"


def unpack(archive, target):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Ollama SHA-256 mismatch")
    with zipfile.ZipFile(archive) as package:
        package.extractall(target)
    if (
        not (target / "ollama.exe").is_file()
        or not (target / "lib/ollama/cuda_v12/ggml-cuda.dll").is_file()
    ):
        raise ValueError("Incomplete Ollama release")


def install():
    if not PORTABLE.is_file():
        root = PORTABLE.parent.parent
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as temp:
            path = Path(temp) / "ollama.zip"
            subprocess.run(["curl.exe", "-fL", "--retry", "2", "-o", str(path), URL], check=True)
            unpack(path, Path(temp) / "release")
            (Path(temp) / "release").rename(PORTABLE.parent)

    with local_server() as child:
        for _ in range(60):
            if child.poll() is not None:
                raise RuntimeError(
                    f"Ollama failed to start. Close other Sense instances on {HOST}."
                )
            conn = http.client.HTTPConnection(HOST, timeout=2)
            try:
                conn.request("GET", "/api/version")
                if conn.getresponse().status == 200:
                    break
            except OSError:
                pass
            finally:
                conn.close()
            time.sleep(0.5)
        else:
            raise RuntimeError("Ollama startup timed out")
        subprocess.run(
            [str(PORTABLE), "pull", MODEL],
            env={**os.environ, "OLLAMA_HOST": HOST, "OLLAMA_NO_CLOUD": "1"},
            check=True,
        )


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Windows 11 x64 required")
    install()
