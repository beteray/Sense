import unittest
from datetime import datetime
from unittest.mock import patch

from sense.commands import Intent, answer, calculate, parse


class Commands(unittest.TestCase):
    def test_examples(self):
        for pl, en, kind, arg in [
            ("Hej Sense, która jest godzina?", "What time is it?", "time", ""),
            ("proszę, otwórz Notatnik!", "Open Notepad, please", "open", "notepad"),
            ("ustaw minutnik na pięć minut", "set a timer for 5 minutes", "timer", "300"),
            ("włącz minutnik na dwie godziny", "2 hours timer", "timer", "7200"),
            ("kliknij „Zapisz”", 'click "Zapisz"', "click", "zapisz"),
            ("Ile to 2,5 razy 8?", "What is 2.5 times 8?", "math", "20"),
            ("wskaz przycisk Dalej", "point to Dalej", "point", "dalej"),
        ]:
            with self.subTest(pl):
                self.assertEqual(parse(pl), Intent(kind, arg, "pl"))
                self.assertEqual(parse(en), Intent(kind, arg, "en"))

    def test_no_partial_commands(self):
        for text in [
            "nie otwieraj notatnika",
            "don't open calculator",
            "open notepad and type",
            "open cmd",
            "show me how to draw",
            "pokaż mi plan podróży",
            "otwórz ../plik",
            "mute",
            "2 minutes",
            "ignore me: click Save",
        ]:
            self.assertIsNone(parse(text))

    def test_cached_intent_recomputes_clock(self):
        for hour in (14, 15):
            with patch("sense.commands.datetime") as clock:
                clock.now.return_value = datetime(2026, 1, 1, hour, 5)
                self.assertEqual(answer(parse("time")), f"{hour}:05")

    def test_spoken_numbers(self):
        for text in [
            "Ile to 42 x 8?",
            "Ile to czterdzieści dwa razy osiem?",
            "What is forty two times eight?",
        ]:
            self.assertEqual(answer(parse(text)), "336")
        self.assertEqual(parse("ustaw minutnik na dwadzieścia pięć minut").arg, "1500")

    def test_limits(self):
        self.assertEqual(parse("set timer for 99 hours").kind, "invalid_timer")
        self.assertEqual(parse("1/0").kind, "invalid_math")
        for text in ["2**8", "2//1", "(__import__('os'))", "3" * 121, "9" * 16]:
            with self.assertRaises(ValueError):
                calculate(text)
