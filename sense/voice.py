"""In-memory mono PCM16 ↔ text. The caller serializes model access in worker threads."""

from functools import lru_cache
import io
import wave
import re
import threading

import numpy as np
import sherpa_onnx as sherpa

from .models import ASR, ROOT, VOICES, ready

_asr_lock = threading.Lock()
_voice_lock = threading.Lock()


@lru_cache(maxsize=1)
def _recognizer(lang):
    if not ready(ASR):
        raise RuntimeError("Missing Whisper model")
    base = ROOT / ASR
    return sherpa.OfflineRecognizer.from_whisper(
        encoder=str(base / "small-encoder.int8.onnx"),
        decoder=str(base / "small-decoder.int8.onnx"),
        tokens=str(base / "small-tokens.txt"),
        language=lang,
        num_threads=6,
        tail_paddings=400,
    )


@lru_cache(maxsize=2)
def _speaker(lang):
    name = VOICES[lang]
    if not ready(name):
        raise RuntimeError("Missing Piper model")
    folder = ROOT / name
    config = sherpa.OfflineTtsVitsModelConfig(
        model=str(folder / (name.removeprefix("vits-piper-") + ".onnx")),
        tokens=str(folder / "tokens.txt"),
        data_dir=str(folder / "espeak-ng-data"),
    )
    model = sherpa.OfflineTtsModelConfig(vits=config, num_threads=4)
    return sherpa.OfflineTts(sherpa.OfflineTtsConfig(model=model))


def transcribe(pcm, language=""):
    """Decode up to 25 seconds at 16 kHz. Empty language requests automatic detection."""
    if len(pcm) % 2 or not 6400 <= len(pcm) <= 800000 or language not in ("", "pl", "en"):
        raise ValueError("Invalid audio")
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(samples)) < 0.009:
        return ""
    with _asr_lock:
        model = _recognizer(language)
        stream = model.create_stream()
        stream.accept_waveform(16000, samples)
        model.decode_stream(stream)
        return stream.result.text.strip()


def synthesize(text, lang):
    text = re.sub(r"[`*_#<>]", "", text)[:500].strip()
    if not text:
        raise ValueError("Empty speech")
    with _voice_lock:
        output = _speaker(lang).generate(text, speed=1.04)
    samples = np.asarray(output.samples, np.float32)
    if not len(samples) or not np.isfinite(samples).all():
        raise ValueError("No audio")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, output.sample_rate, 0, "NONE", "NONE"))
        w.writeframes((samples.clip(-1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def warm():
    if ready(ASR):
        with _asr_lock:
            _recognizer("")
    for lang in VOICES:
        if ready(VOICES[lang]):
            with _voice_lock:
                _speaker(lang)
