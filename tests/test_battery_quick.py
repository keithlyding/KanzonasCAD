"""The battery (tests/battery.py), short, on every build: random editing with the model's
checks after every step and undo / redo all the way, and every menu command in three states
(a sheet, the title block, no project). The long run (thousands of steps, several seeds) stays
a hand run before releases."""
import tempfile
import unittest

from tests.util import APP  # noqa: F401  (the QApplication)
from tests import battery


class QuickBatteryTest(unittest.TestCase):
    def test_random_editing(self):
        for seed in (11, 12):
            stats = battery.random_editing(None, tempfile.mkdtemp(), 120, seed)
            self.assertIn("120 steps", stats)

    def test_a_seed_runs_alike_on_any_computer(self):
        """The same seed, the same run (its steps and the project it ends with), whatever
        fonts the computer has (texts measured otherwise, the window's own text bigger) and
        whatever ids it would make (battery.same_everywhere): the build's Windows and Linux
        computers and a developer's replay one another's seeds."""
        from unittest import mock
        from PySide6.QtGui import QFont
        from kanzonascad import model as M
        from kanzonascad import render
        here = battery.random_editing(None, tempfile.mkdtemp(), 60, 24)
        font = APP.font()
        big = QFont(font)
        big.setPointSize(font.pointSize() + 5 if font.pointSize() > 0 else 15)
        APP.setFont(big)

        def wider(text, height, style=""):  # (another computer's font: wider letters)
            return len(text) * height * (1.0 if "b" in style else 0.9)
        try:
            with mock.patch.object(render, "measure", wider), \
                    mock.patch.object(M, "TEXT_MEASURE", wider):
                there = battery.random_editing(None, tempfile.mkdtemp(), 60, 24)
        finally:
            APP.setFont(font)
        self.assertIn("the final project", here)
        self.assertEqual(here, there)

    def test_every_menu_command(self):
        battery.CLOSER = battery.DialogCloser()
        try:
            note = battery.every_command(None, tempfile.mkdtemp())
        finally:
            battery.CLOSER.stop()
        self.assertIn("menu commands triggered", note)

    def test_norm(self):
        """States compare as drawings: entities in id order on sheets and in the title block
        (undo puts a restored entity back at the end); anything else that differs, differs."""
        a = {"sheets": [{"entities": [{"id": 2}, {"id": 1}]}], "title_block": [{"id": 5, "t": "A"},
                                                                               {"id": 4}]}
        b = {"sheets": [{"entities": [{"id": 1}, {"id": 2}]}], "title_block": [{"id": 4},
                                                                               {"id": 5, "t": "A"}]}
        self.assertEqual(battery.norm(a), battery.norm(b))
        b["title_block"][1]["t"] = "B"
        self.assertNotEqual(battery.norm(a), battery.norm(b))
        self.assertIn("title_block", battery.first_difference(battery.norm(a), battery.norm(b)))

    def test_files(self):
        note = battery.files(None, tempfile.mkdtemp())
        self.assertIn("save/open", note)


if __name__ == "__main__":
    unittest.main()
