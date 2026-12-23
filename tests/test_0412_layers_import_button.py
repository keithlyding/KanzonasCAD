"""Layer properties' Import... button opens the file window and imports what is picked (0.41.2:
it named QFileDialog without importing it, and failed each time it was pressed; Perplexity's
test report, Dec 23 2026). The button is pressed, as a user would: the import itself is
tests/test_0385_import_layers.py."""
import sys
import unittest

from PySide6.QtWidgets import QFileDialog, QPushButton

from tests.util import APP, window

from kanzonascad import dialogs


class ImportButtonTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.saved = QFileDialog.getOpenFileName
        self.hook = sys.excepthook

    def tearDown(self):
        QFileDialog.getOpenFileName = self.saved
        sys.excepthook = self.hook
        d = self.win.doc()
        d.project.saved_at = len(d.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def press_import(self, wires_only):
        dlg = dialogs.LayersDialog(self.win, self.v.project, "0", wires_only=wires_only)
        asked, picked, errors = [], [], []
        QFileDialog.getOpenFileName = staticmethod(
            lambda *a, **k: (asked.append(a[1]), ("/somewhere/other.kzcad", ""))[1])
        dlg.import_from = picked.append
        sys.excepthook = lambda *a: errors.append(a[1])
        button = [b for b in dlg.findChildren(QPushButton) if b.text() == "Import..."]
        self.assertEqual(len(button), 1)
        button[0].click()
        APP.processEvents()
        dlg.reject()
        self.assertEqual(errors, [])
        self.assertEqual(picked, ["/somewhere/other.kzcad"])
        return asked

    def test_layers_import_asks_for_a_file_and_imports_it(self):
        self.assertEqual(self.press_import(False), ["Import layers"])

    def test_wire_layers_import_too(self):
        self.assertEqual(self.press_import(True), ["Import wire layers"])


if __name__ == "__main__":
    unittest.main()
