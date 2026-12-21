"""The only network-enabled installer for speech models. No downloads on import."""

import hashlib
import shutil
import tarfile
import tempfile
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".models"
ASR = "sherpa-onnx-whisper-small"
VOICES = {"pl": "vits-piper-pl_PL-gosia-medium", "en": "vits-piper-en_US-lessac-medium"}
SHA256 = {
    ASR: "486a46afbb7ba798507190ffe02fea2dd726049af212e774537efac6afb210a6",
    VOICES["pl"]: "75bd34dcbdc4dd98d763954756b4b34b4208100497c836381542e4d73dcefa9c",
    VOICES["en"]: "9e3febfacf0abf4270172d2958bcec246032b7e88efc2720840cc80c93de334e",
}


def ready(name):
    folder = ROOT / name
    marker = folder / ".verified"
    files = (
        ("small-encoder.int8.onnx", "small-decoder.int8.onnx", "small-tokens.txt")
        if name == ASR
        else (name.removeprefix("vits-piper-") + ".onnx", "tokens.txt", "espeak-ng-data/phondata")
    )
    return (
        marker.is_file()
        and marker.read_bytes() == SHA256[name].encode()
        and all((folder / f).is_file() and (folder / f).stat().st_size > 0 for f in files)
    )


def install(name, cache=None):
    if ready(name):
        print(name, "OK")
        return
    ROOT.mkdir(exist_ok=True)
    tag = "asr-models" if name == ASR else "tts-models"
    file = name + ".tar.bz2"
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        archive = Path(cache or temp) / file
        if not cache:
            url = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/{tag}/{file}"
            print("Downloading", name, flush=True)
            with urllib.request.urlopen(url, timeout=120) as source, archive.open("wb") as target:
                shutil.copyfileobj(source, target)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256[name]:
                raise ValueError(f"{name}: SHA256 mismatch")
        with tarfile.open(archive, "r|bz2") as bundle:
            for item in bundle:
                if (
                    item.isfile()
                    and item.name.startswith(name + "/")
                    and (name != ASR or item.name.endswith((".int8.onnx", "tokens.txt")))
                ):
                    bundle.extract(item, temp, filter="data")
        folder = Path(temp) / name
        (folder / ".verified").write_text(SHA256[name])
        if (ROOT / name).exists():
            backup = ROOT / (name + ".old-" + uuid.uuid4().hex)
            (ROOT / name).rename(backup)
            print("Previous incomplete model retained at", backup)
        folder.rename(ROOT / name)
        print(name, "installed", flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(install, SHA256))
