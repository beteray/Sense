"""Real, offline speech round trip. No microphone or speakers required."""

import io
import time
import wave

import numpy as np

from sense import voice


def roundtrip(lang, text, words):
    t = time.perf_counter()
    wav = voice.synthesize(text, lang)
    elapsed = time.perf_counter() - t
    with wave.open(io.BytesIO(wav), "rb") as f:
        samples = np.frombuffer(f.readframes(f.getnframes()), "<i2")
        if f.getnframes() < f.getframerate() / 2 or samples.max() < 500:
            raise AssertionError("Silent or truncated waveform")
        pcm = np.interp(
            np.arange(0, len(samples), f.getframerate() / 16000), np.arange(len(samples)), samples
        )
    t = time.perf_counter()
    result = voice.transcribe(pcm.astype("<i2").tobytes())
    print(lang, repr(result), f"TTS {elapsed:.3f}s, ASR {time.perf_counter() - t:.3f}s", flush=True)
    if not all(word in result.lower() for word in words):
        raise AssertionError(f"Expected {words}, got {result!r}")


if __name__ == "__main__":
    voice.warm()
    roundtrip("pl", "Dzień dobry, powiedz mi, która jest teraz godzina?", ("dobry", "godzina"))
    roundtrip("en", "Hello, could you please tell me what time it is?", ("hello", "time"))
