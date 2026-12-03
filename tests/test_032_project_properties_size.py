"""Project properties opens big enough (the owner, Dec 3 2026: "it needs to be wide enough to
be able to see all the rows and columns of the wire layers... maybe 70-75% of the height of
the screen"), and the wire layers' columns resize, a divider double-clicked fitting its column
to its longest text ("like how excel does it")."""
import unittest

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHeaderView, QTableWidget

from tests.util import APP, window

from kanzonascad import dialogs


class ProjectPropertiesSizeTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()

    def tearDown(self):
        self.win.close()
        self.assertTrue(APP)

    def test_opened_tall_and_wide_enough_for_the_wire_layers(self):
        seen = {}

        def answer(dlg):
            t = [x for x in dlg.findChildren(QTableWidget)
                 if x.parent() is not None and
                 x.parent().objectName() == "wire_layers_table"][0]
            seen["size"] = (dlg.width(), dlg.height())
            seen["need"] = t.horizontalHeader().length()
            seen["modes"] = {t.horizontalHeader().sectionResizeMode(i)
                             for i in range(t.columnCount())}
            return dialogs.QDialog.Rejected
        real = dialogs.QDialog.exec
        dialogs.QDialog.exec = answer
        try:
            dialogs.project_properties(self.win, self.v.project, 3)
        finally:
            dialogs.QDialog.exec = real
        g = QGuiApplication.primaryScreen().availableGeometry()
        w, h = seen["size"]
        self.assertGreaterEqual(h, int(g.height() * 0.7))
        self.assertLessEqual(h, g.height())
        self.assertGreater(w, min(seen["need"], int(g.width() * 0.95) - 100))
        self.assertLessEqual(w, g.width())
        self.assertEqual(seen["modes"], {QHeaderView.Interactive})

    def test_a_divider_double_clicked_fits_the_longest_text(self):
        d = dialogs.LayersDialog(self.win, self.v.project, "", wires_only=True, embedded=True)
        t = d.table
        h = t.horizontalHeader()
        h.resizeSection(0, 10)
        h.sectionHandleDoubleClicked.emit(0)
        widest = max(t.fontMetrics().horizontalAdvance(t.item(r, 0).text())
                     for r in range(t.rowCount()))
        self.assertGreaterEqual(h.sectionSize(0), widest)
        d.deleteLater()


if __name__ == "__main__":
    unittest.main()
