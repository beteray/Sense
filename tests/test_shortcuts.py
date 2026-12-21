import tempfile
import unittest
from pathlib import Path

from sense.shortcuts import Shortcuts


class Phrases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "test.json"
        self.store = Shortcuts(self.file)

    def test_phrase(self):
        self.store.change("Tryb skupienia", ["otwórz notatnik", "minutnik na 25 minut"])
        second = Shortcuts(self.file)
        self.assertEqual([i.kind for i in second.lookup("Tryb skupienia!")], ["open", "timer"])
        self.assertIsNone(second.lookup("Nie włączaj trybu skupienia"))
        with self.assertRaises(ValueError):
            second.change("TRYB SKUPIENIA", ["time"])
        second.change("Tryb skupienia", None)
        self.assertFalse(Shortcuts(self.file).entries)

    def test_invalid_macros_leave_nothing(self):
        for steps in [
            ["click yes"],
            ["time", "yes"],
            ["open calc.exe"],
            ["describe my screen"],
            ["time"] * 5,
            [],
        ]:
            with self.assertRaises(ValueError):
                self.store.change("Begin", steps)
        with self.assertRaises(ValueError):
            self.store.change("help", ["time"])
        self.assertFalse(self.file.exists())

    def test_unrecognized_file_is_preserved(self):
        self.file.write_text("invalid json")
        with self.assertRaises(ValueError):
            Shortcuts(self.file).change("Morning", ["time"])
        self.assertEqual(self.file.read_text(), "invalid json")
