"""A PDF has its texts as text in an embedded font, searchable and about a third of the size;
a printer keeps the letters as outlines (the owner, Dec 13 2026: a 32-sheet project exported
to a 17 MB PDF, "That seems a little big to me"; 15.1 MB with every letter an outline, 5.2 MB
as text)."""
import os
import tempfile
import unittest

from PySide6.QtGui import QPdfWriter
from PySide6.QtWidgets import QApplication

from tests.util import system_fonts

from kanzonascad import fileio, render
from kanzonascad import model as M

app = QApplication.instance() or QApplication([])


class PdfTextTest(unittest.TestCase):
    def test_a_pdf_file_gets_text_and_a_printer_outlines(self):
        from PySide6.QtPrintSupport import QPrinter
        d = tempfile.mkdtemp()
        self.assertTrue(render.to_pdf_file(QPdfWriter(os.path.join(d, "a.pdf"))))
        printer = QPrinter()
        self.assertFalse(render.to_pdf_file(printer))
        printer.setOutputFileName(os.path.join(d, "b.pdf"))
        self.assertTrue(render.to_pdf_file(printer))

    def test_the_pdf_holds_its_texts_as_text(self):
        """The sheet's words are in the file as text (in an embedded font), not shapes."""
        system_fonts()
        p = M.Project.new()
        s = p.sheets[0]
        with p.edit("x") as ed:
            for i in range(200):
                ed.add(s, M.Text((1.0 + (i % 10), 1.0 + (i // 10) * 0.3), "CR%d" % (100 + i),
                                 0.125))
        path = os.path.join(tempfile.mkdtemp(), "out.pdf")
        fileio.export_pdf(p, path)
        from kanzonascad import pdf_import as P
        ents, _rep = P.read_pdf(path)
        # (the import joins the words of a line into one text: read word by word)
        got = {w for e in ents if isinstance(e, M.Text) for w in e.text.split()}
        self.assertTrue({"CR%d" % (100 + i) for i in range(200)} <= got)
        # (as outlines, each letter a filled shape: about 1 KB a word; as text, a few bytes)
        self.assertLess(os.path.getsize(path), 120000)


if __name__ == "__main__":
    unittest.main()
