"""Printing on the page the printer really draws on, and the Print window starting with the
printer and paper printed on last (the owner, Dec 2026: a Window printed on a Ricoh on
11" x 17" came out bigger than the preview and cut off on two sides; and the paper went back
to the driver's "Custom paper size" every time)."""
import os
import tempfile
import unittest

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPageSize

from tests.util import APP, window

from kanzonascad import print_out as P
from kanzonascad import print_dialog as PD


class _ScalingPrinter:
    """A Windows printer whose driver draws on Letter while the paper chosen is 11" x 17":
    pageRect says 11" x 17", the device (width(), height()) is Letter."""
    def resolution(self):
        return 600

    def pageRect(self, _unit=None):
        return QRectF(0, 0, 11 * 600, 17 * 600)

    def width(self):
        return int(8.5 * 600)

    def height(self):
        return 11 * 600


class PageTest(unittest.TestCase):
    def test_the_device_page_not_page_rect(self):
        w, h = P.page_inches(_ScalingPrinter())
        self.assertAlmostEqual(w, 8.5)
        self.assertAlmostEqual(h, 11.0)

    def test_a_pdf_page_is_as_before(self):
        from PySide6.QtPrintSupport import QPrinter
        with tempfile.TemporaryDirectory() as tmp:
            pr = P.pdf_printer(os.path.join(tmp, "a.pdf"), QPageSize(QPageSize.Tabloid))
            r = pr.pageRect(QPrinter.DevicePixel)
            w, h = P.page_inches(pr)
            self.assertAlmostEqual(w, r.width() / pr.resolution(), places=2)
            self.assertAlmostEqual(h, r.height() / pr.resolution(), places=2)


class PaperToStartTest(unittest.TestCase):
    def setUp(self):
        from PySide6.QtCore import QSizeF
        self.sizes = [QPageSize(QSizeF(600, 800), QPageSize.Unit.Point, "Custom paper size"),
                      QPageSize(QPageSize.Letter), QPageSize(QPageSize.Tabloid),
                      QPageSize(QPageSize.Legal)]

    def test_never_the_drivers_custom_size_to_start(self):
        self.assertEqual(PD.paper_to_start(self.sizes, self.sizes[0], ""), 1)

    def test_the_drivers_default(self):
        self.assertEqual(PD.paper_to_start(self.sizes, QPageSize(QPageSize.Legal), ""), 3)

    def test_the_paper_printed_on_last(self):
        last = PD.paper_id(self.sizes[2])
        self.assertEqual(PD.paper_to_start(self.sizes, self.sizes[0], last), 2)
        # (the driver naming it otherwise now: found by its size)
        self.assertEqual(PD.paper_to_start(self.sizes, self.sizes[0],
                                           "Ledger|" + last.rpartition("|")[2]), 2)


class RememberedTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        st = PD._settings()
        st.remove("print")

    def tearDown(self):
        PD._settings().remove("print")
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def dialog(self):
        return PD.PrintDialog(self.win, self.p, self.v.sheet(), self.win.selected_sheet_ids())

    def test_printer_and_paper_kept_for_next_time(self):
        d = self.dialog()
        d.printer_box.setCurrentIndex(d.printer_box.count() - 1)      # (PDF file)
        names = [d.paper_box.itemText(i) for i in range(d.paper_box.count())]
        tabloid = [i for i in range(d.paper_box.count())
                   if d.paper_box.itemData(i).isEquivalentTo(QPageSize(QPageSize.Tabloid))]
        self.assertTrue(tabloid, names)
        self.assertNotEqual(d.paper_box.currentIndex(), tabloid[0], "nothing to test")
        d.paper_box.setCurrentIndex(tabloid[0])
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.pdf")
            from PySide6.QtWidgets import QFileDialog
            saved = QFileDialog.getSaveFileName
            QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (path, ""))
            try:
                self.assertEqual(d.run(tmp), 1)
            finally:
                QFileDialog.getSaveFileName = saved
        d2 = self.dialog()
        self.assertEqual(d2.printer_box.currentText(), PD.PDF_FILE)
        self.assertTrue(d2.paper_box.currentData().isEquivalentTo(
            QPageSize(QPageSize.Tabloid)))


if __name__ == "__main__":
    unittest.main()
