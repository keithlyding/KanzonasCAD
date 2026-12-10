"""The notice that the last run closed unexpectedly doesn't block (0.36.9, the Windows build's
installer test: the run before was ended from outside, so the next start said so in a box
waiting for OK, and Update now's setup couldn't close KanzonasCAD with it open: code 5).
Shown without waiting, the window can still close."""
import unittest
from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from tests.util import APP, window

from kanzonascad import crashlog


class CrashNoticeTest(unittest.TestCase):
    def test_the_notice_does_not_wait(self):
        win, v = window()
        blocked = []
        with mock.patch.object(QMessageBox, "information",
                               side_effect=lambda *a, **k: blocked.append(a)), \
                mock.patch.object(QMessageBox, "exec",
                                  side_effect=lambda *a, **k: blocked.append(a)):
            box = crashlog.say_last(win, "crash-last.log")
        self.assertEqual(blocked, [], "the notice waited for OK")
        self.assertTrue(box.isVisible())
        self.assertEqual(box.windowModality(), Qt.NonModal)
        self.assertIn("crash-last.log", box.text())
        v.project.saved_at = len(v.project.undo_stack)
        self.assertTrue(win.close(), "the window didn't close with the notice open")
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
