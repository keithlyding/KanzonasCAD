"""The user manual in a window of its own, kept open while you work, and saved as a PDF (the
owner, Dec 2 2026: "I can't keep it open and still work on my project... Maybe even a pdf?");
the grid paragraph names ladder references."""
import os
import re
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import manual


class ManualWindowTest(unittest.TestCase):
    def test_its_own_window_kept_open(self):
        win, v = window()
        try:
            win.show_manual()
            m = win._manual_window
            self.assertTrue(m.isVisible())
            self.assertFalse(m.isModal())
            self.assertIsNone(m.parent())          # can go behind the drawing
            win.show_manual("ladders")             # F1 again: the same window, to the front
            self.assertIs(win._manual_window, m)
            self.assertTrue(m.isVisible())
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()
        self.assertFalse(m.isVisible())            # closed with the program's window
        self.assertTrue(APP)

    def test_save_as_pdf(self):
        win, v = window()
        try:
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "manual.pdf")
                self.assertEqual(win.save_manual_pdf(path=path), path)
                with open(path, "rb") as f:
                    data = f.read()
                self.assertTrue(data.startswith(b"%PDF"))
                # (every page, not the first only: the manual runs to dozens of pages; how a
                # PDF writer spells a page differs between Windows and Linux)
                pages = len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data))
                self.assertGreaterEqual(pages, 5)
        finally:
            v.project.saved_at = len(v.project.undo_stack)
            win.close()

    def test_grid_paragraph_names_ladder_references(self):
        sheets = [b for _l, t, _a, b in manual.chapters() if t == "Projects and sheets"][0]
        self.assertIn("ladder rung", sheets)
        self.assertIn("6-01", sheets)


if __name__ == "__main__":
    unittest.main()
