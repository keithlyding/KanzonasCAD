"""The orange marks round devices without a footprint and the red ones round duplicates are on
the screen only (render.py's _paint_missing and _paint_dupes, run only at pen width 0): never
in a print (print_out.paint_sheet) or a PDF export (fileio.export_pdf), in color or not, while
the screen draws them (the owner, 0.31.1)."""
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from tests.test_025_missing_footprints import Base

from kanzonascad import dupes
from kanzonascad import fileio
from kanzonascad import missing_fp as MF
from kanzonascad import print_out
from kanzonascad.render import MISSING_COLOR

DPI = 40
RED = "#ff2020"


def count(img, color):
    """Pixels of img near color (every second one each way)."""
    want = QColor(color)
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixelColor(x, y)
            if abs(c.red() - want.red()) < 30 and abs(c.green() - want.green()) < 30 \
                    and abs(c.blue() - want.blue()) < 40:
                n += 1
    return n


def no_marks():
    """Neither kind of mark worked out (what a page must look like anyway)."""
    return mock.patch.object(MF, "marks", return_value=[]), \
        mock.patch.object(dupes, "marks", return_value=[])


class MarksNeverPrintTest(Base):
    def setUp(self):
        super().setUp()
        # a device without a footprint, and two devices with one tag
        self.add(self.coil, (8, 6), TAG="CR101", DEV="c1")
        self.add(self.light, (4, 3), TAG="LT101", DEV="l1")
        self.add(self.light, (12, 3), TAG="LT101", DEV="l2")
        self.assertTrue(MF.marks(self.p, self.s))
        self.assertTrue(dupes.marks(self.p, self.s))

    def screen(self):
        w, h = self.s.paper()
        img = QImage(int(w * DPI), int(h * DPI), QImage.Format_ARGB32)
        img.fill(Qt.white)
        qp = QPainter(img)
        qp.scale(DPI, -DPI)
        qp.translate(0, -h)
        self.v.renderer().paint(qp)
        qp.end()
        return img

    def printed(self, mono):
        w, h = self.s.paper()
        img = QImage(int(w * DPI), int(h * DPI), QImage.Format_ARGB32)
        img.fill(Qt.white)
        qp = QPainter(img)
        print_out.paint_sheet(qp, self.p, self.s, w, h, DPI, mono=mono)
        qp.end()
        return img

    def pdf(self, mono):
        from PySide6.QtPdf import QPdfDocument
        path = os.path.join(tempfile.mkdtemp(), "marks.pdf")
        fileio.export_pdf(self.p, path, [self.s], mono=mono, links=False)
        doc = QPdfDocument()
        doc.load(path)
        size = doc.pagePointSize(0)
        f = DPI / 72.0
        img = doc.render(0, QSize(int(size.width() * f), int(size.height() * f)))
        doc.close()
        return img.convertToFormat(QImage.Format_ARGB32)

    def test_the_screen_draws_them(self):
        img = self.screen()
        self.assertGreater(count(img, MISSING_COLOR), 0)
        self.assertGreater(count(img, RED), 0)
        a, b = no_marks()
        with a, b:
            self.assertEqual(count(self.screen(), MISSING_COLOR), 0)

    def test_never_printed(self):
        # (the print stamp held at one minute: two prints either side of a minute's turn
        # differ in it, a failure of the clock, not the marks; the unit suite, Dec 2026)
        from unittest import mock
        with mock.patch("kanzonascad.sheetframe.stamp_now", lambda: "12/02/2026 3:14 AM"):
            for mono in (False, True):
                img = self.printed(mono)
                self.assertEqual(count(img, MISSING_COLOR), 0, mono)
                # (exactly the page with no marks at all: the red ones neither)
                a, b = no_marks()
                with a, b:
                    self.assertEqual(img, self.printed(mono), mono)

    def test_never_in_a_pdf(self):
        for mono in (False, True):
            img = self.pdf(mono)
            self.assertEqual(count(img, MISSING_COLOR), 0, mono)
            if not mono:
                self.assertEqual(count(img, RED), count(self.pdf_without(), RED))

    def pdf_without(self):
        a, b = no_marks()
        with a, b:
            return self.pdf(False)


if __name__ == "__main__":
    unittest.main()
