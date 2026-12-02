"""Project properties scrolls (the owner, Dec 2 2026: "Project properties is too long for my
screen. It needs to be able to scroll now"): each tab's page is in a scroll area, so the window
fits a short screen."""
import unittest

from PySide6.QtWidgets import QCheckBox, QDialog, QScrollArea, QTabWidget

from tests.util import APP, window

from kanzonascad import dialogs


class ProjectPropertiesScrollTest(unittest.TestCase):
    def test_every_tab_scrolls_and_the_window_fits(self):
        win, v = window()
        real = dialogs.QDialog.exec
        seen = {}

        def look(dlg):
            tabs = dlg.findChild(QTabWidget)
            seen["kinds"] = [type(tabs.widget(i)).__name__ for i in range(tabs.count())]
            seen["min"] = dlg.minimumSizeHint().height()
            seen["boxes"] = dlg.findChild(QCheckBox, "report_roman") is not None
            return QDialog.Rejected
        try:
            dialogs.QDialog.exec = look
            win.project_properties()
        finally:
            dialogs.QDialog.exec = real
            v.project.saved_at = len(v.project.undo_stack)
            win.close()
        self.assertTrue(seen["kinds"])
        self.assertEqual(set(seen["kinds"]), {QScrollArea.__name__})
        self.assertLess(seen["min"], 600)          # (fits a 768-pixel-high screen)
        self.assertTrue(seen["boxes"])             # (its fields still found through it)
        self.assertTrue(APP)


if __name__ == "__main__":
    unittest.main()
