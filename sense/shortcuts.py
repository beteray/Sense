"""User-taught local phrases. Only explicit, built-in intents may be bound."""

import json
import os
import tempfile
from pathlib import Path

from .commands import normalize, parse

ALLOWED = {
    "time",
    "date",
    "math",
    "open",
    "play",
    "mute",
    "up",
    "down",
    "next",
    "previous",
    "timer",
    "cancel",
}


def compile_steps(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 4:
        raise ValueError("Invalid shortcut")
    intents = []
    for step in steps:
        if not isinstance(step, str) or len(step) > 120:
            raise ValueError("Invalid step")
        intent = parse(step)
        if not intent or intent.kind not in ALLOWED:
            raise ValueError("Unsupported step")
        intents.append(intent)
    return tuple(intents)


class Shortcuts:
    def __init__(self, path=None):
        self.path = (
            path
            or Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
            / "Sense"
            / "shortcuts.json"
        )
        self.entries = {}
        self.compiled = {}
        self.invalid = False
        if self.path.is_file():
            try:
                for key, steps in json.loads(self.path.read_text(encoding="utf-8")).items():
                    self._bind(key, steps)
            except (OSError, ValueError, TypeError, AttributeError):
                self.invalid = True
                self.entries.clear()
                self.compiled.clear()

    def _bind(self, name, steps):
        if not isinstance(name, str):
            raise TypeError
        key = normalize(name)
        if (
            not 3 <= len(key) <= 70
            or parse(key)
            or key in self.compiled
            or len(self.compiled) >= 24
        ):
            raise ValueError("Invalid or duplicate phrase")
        self.compiled[key] = compile_steps(steps)
        self.entries[name] = steps

    def change(self, name, steps):
        if self.invalid or not isinstance(name, str):
            raise ValueError("Read error")
        old = (self.entries.copy(), self.compiled.copy())
        if steps is None:
            del self.entries[name]
            del self.compiled[normalize(name)]
        else:
            self._bind(name, steps)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.path.parent) as temp:
                staged = Path(temp) / "phrases.json"
                staged.write_text(json.dumps(self.entries, ensure_ascii=False), encoding="utf-8")
                staged.replace(self.path)
        except OSError:
            self.entries, self.compiled = old
            raise

    def lookup(self, text):
        return self.compiled.get(normalize(text))
