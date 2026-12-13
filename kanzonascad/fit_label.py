"""A label that lets its panel be made narrow (the owner, Dec 13 2026: the panes at the right
had a minimum width "a little too large"; a footprint's long name in Properties held that
pane at about 345 pixels).

It wraps at spaces, and a word wider than the label (a part number such as
29_87567402_hi_1_0_in_A84XM7818FTCLPG_hi_cl_1300) is shown shortened in the middle with an
ellipsis, so it keeps its start and its end. The whole text is its tooltip, and text()
gives the whole text back (a selectable value copied with Ctrl+C or the right-click menu
copies the whole value)."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QApplication, QLabel, QMenu

NARROW = 24             # the narrowest the label lets its panel be, in pixels


class FitLabel(QLabel):
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setTextFormat(Qt.PlainText)
        self._full = ""
        self._room = None
        self.setText(text)

    def text(self):
        return self._full

    def setText(self, text):
        text = str(text)
        if text == self._full and self._room is not None:
            return
        self._full = text
        self._room = None
        self.setToolTip(text if text else "")
        self._fit()

    def minimumSizeHint(self):
        return QSize(NARROW, super().minimumSizeHint().height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _shown(self):
        return super().text()

    def _fit(self):
        room = max(1, self.contentsRect().width() - 2)
        if room == self._room and self._shown():
            return
        self._room = room
        fm = self.fontMetrics()
        words = [w if fm.horizontalAdvance(w) <= room else
                 fm.elidedText(w, Qt.ElideMiddle, room) for w in self._full.split(" ")]
        shown = " ".join(words)
        if shown != super().text():
            super().setText(shown)

    def keyPressEvent(self, e):
        if e.matches(e.StandardKey.Copy) and self.hasSelectedText():
            QApplication.clipboard().setText(self._copied())
            return
        super().keyPressEvent(e)

    def contextMenuEvent(self, e):
        if not self.textInteractionFlags() & Qt.TextSelectableByMouse:
            return super().contextMenuEvent(e)
        menu = QMenu(self)
        menu.addAction("Copy", lambda: QApplication.clipboard().setText(self._copied()))
        menu.exec(e.globalPos())

    def _copied(self):
        """What is copied: the whole text when it is shown shortened (a part of a shortened
        word means nothing), else the part selected."""
        if self._shown() != self._full or not self.hasSelectedText():
            return self._full
        return self.selectedText()
