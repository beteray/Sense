import unittest

from sense.desktop import find_window, resolve


class Targeting(unittest.TestCase):
    def test_exact_or_abstain(self):
        item = ({"label": "&Otwórz"}, object())
        self.assertEqual(resolve([item], "otworz"), item)
        self.assertEqual(resolve([item], "otw"), (None, None))
        self.assertEqual(resolve([item, item], "otworz"), (None, None))

    def test_do_not_switch_to_different_window(self):
        target = {"pid": 1, "title": "Edit"}
        self.assertEqual(find_window(None, [target]), target)
        with self.assertRaises(ValueError):
            find_window(target, [dict(target, pid=2)])
