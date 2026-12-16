"""Add part's table (addparts.py): a device's extra parts, in its attributes window and in a
library part's window. A row a part: quantity, manufacturer, catalog number, description,
and Footprint (ticked: it is drawn by a footprint of its own under the device's tag).
Add part adds a row to type into, From library... one of your library's parts, Remove the
selected rows."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import addparts

COLS = ["Qty", "Manufacturer", "Catalog number", "Description", "Footprint"]


class ExtraPartsTable(QWidget):
    def __init__(self, parts, library=None, parent=None):
        super().__init__(parent)
        self.library = library
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(QLabel("Extra parts bought with it (a 4th pole, a handle, fuses...): "
                           "each a line of the bill of materials under its tag. Tick "
                           "Footprint for one drawn on the panel by a footprint of its own."))
        v.itemAt(0).widget().setWordWrap(True)
        self.table = QTableWidget(0, len(COLS))
        self.table.setObjectName("extra_parts")
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().hide()
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 40)
        self.table.setMinimumHeight(110)
        v.addWidget(self.table)
        row = QHBoxLayout()
        for label, slot in (("Add part", self.add_blank), ("From library...", self.from_library),
                            ("Remove", self.remove)):
            b = QPushButton(label)
            b.setObjectName("extra_parts_" + label.lower().replace(" ", "_").strip("."))
            b.clicked.connect(slot)
            if label == "From library..." and library is None:
                b.setEnabled(False)
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        for p in parts:
            self.add(p)

    def add(self, part):
        """A row for a part (a dict as addparts.clean gives)."""
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, k in enumerate(("qty", "mfr", "cat", "desc")):
            self.table.setItem(r, c, QTableWidgetItem(str(part.get(k, "") or
                                                          ("1" if k == "qty" else ""))))
        it = QTableWidgetItem("")
        it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        it.setCheckState(Qt.Checked if part.get("fp") else Qt.Unchecked)
        self.table.setItem(r, 4, it)
        return r

    def add_blank(self):
        r = self.add({"qty": 1})
        self.table.setCurrentCell(r, 2)
        self.table.editItem(self.table.item(r, 2))

    def remove(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def from_library(self):
        got = pick_library_part(self, self.library)
        if got is not None:
            self.add({"qty": 1, "mfr": got.manufacturer, "cat": got.catalog,
                      "desc": got.description, "fp": bool(got.footprint)})

    def parts(self):
        """The rows as extra parts (addparts.clean), those with nothing to buy left out."""
        out = []
        for r in range(self.table.rowCount()):
            def text(c):
                it = self.table.item(r, c)
                return it.text().strip() if it is not None else ""
            p = addparts.clean({"qty": text(0), "mfr": text(1), "cat": text(2),
                                "desc": text(3),
                                "fp": self.table.item(r, 4).checkState() == Qt.Checked})
            if p is not None:
                out.append(p)
        return out


def pick_library_part(parent, library):
    """One of the library's parts, picked from a list with a filter, or None."""
    try:
        parts = sorted(library.parts(), key=lambda p: p.label().lower())
    except (OSError, ValueError):
        parts = []                      # (the library unreadable: an empty list to pick from)
    dlg = QDialog(parent)
    dlg.setWindowTitle("Part from your library")
    dlg.resize(520, 420)
    v = QVBoxLayout(dlg)
    flt = QLineEdit()
    flt.setObjectName("extra_parts_filter")
    flt.setPlaceholderText("Filter: catalog number, maker or description")
    v.addWidget(flt)
    lst = QListWidget()
    lst.setObjectName("extra_parts_library")
    for p in parts:
        it = QListWidgetItem(p.label())
        it.setData(Qt.UserRole, p.id)
        lst.addItem(it)
    v.addWidget(lst)

    def filtered(text):
        t = text.strip().lower()
        for i in range(lst.count()):
            lst.item(i).setHidden(bool(t) and t not in lst.item(i).text().lower())
    flt.textChanged.connect(filtered)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lst.itemDoubleClicked.connect(lambda _it: dlg.accept())
    v.addWidget(bb)
    if dlg.exec() != QDialog.Accepted or lst.currentItem() is None:
        return None
    return library.part(lst.currentItem().data(Qt.UserRole))
