"""The torque specs table (torque.py): a part's in its window, a device's in its attributes
window. A row a spec: the terminals it is for, the torque in N·m and in lb-in (typing either
fills in the other), and a note (the wire size or ferrule it is for). Add row adds one to type
into, Remove takes off the selected rows; a device's window also has "Use the part's", which
puts back its part's specs."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import torque as T

COLS = ["Terminals", "Torque (%s)" % T.NM, "Torque (%s)" % T.LBIN, "Note"]
UNIT_COL = {1: "Nm", 2: "lbin"}


class TorqueTable(QWidget):
    def __init__(self, rows, part_rows=None, parent=None):
        """rows: the specs shown (torque.clean). part_rows: a device's part's specs (None for a
        part, or a device placed with no part): "Use the part's" puts them back."""
        super().__init__(parent)
        self.part_rows = part_rows
        self._busy = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        lead = QLabel("Torque specs: what its terminals are tightened to, a value (0.5) or a "
                      "range (0.5-0.6) in either unit, the other filled in. Terminals blank: "
                      "all of them. A spec for each wire size or ferrule: a row for each, "
                      "its size in Note.")
        lead.setWordWrap(True)
        v.addWidget(lead)
        self.table = QTableWidget(0, len(COLS))
        self.table.setObjectName("torque_specs")
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().hide()
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 110)
        self.table.setColumnWidth(1, 100)
        self.table.setColumnWidth(2, 100)
        self.table.setMinimumHeight(90)
        v.addWidget(self.table)
        row = QHBoxLayout()
        buttons = [("Add row", self.add_blank), ("Remove", self.remove)]
        if part_rows is not None:
            buttons.append(("Use the part's", self.use_part))
        for label, slot in buttons:
            b = QPushButton(label)
            b.setObjectName("torque_" + label.lower().replace(" ", "_").replace("'", ""))
            b.clicked.connect(slot)
            row.addWidget(b)
        self.state = QLabel("")
        self.state.setObjectName("torque_state")
        row.addWidget(self.state)
        row.addStretch(1)
        v.addLayout(row)
        self.table.itemChanged.connect(self._changed)
        self.set_rows(rows)

    def set_rows(self, rows):
        self._busy = True
        try:
            self.table.setRowCount(0)
            for r in rows:
                self._add(r)
        finally:
            self._busy = False
        self._say()

    def _add(self, r):
        n = self.table.rowCount()
        self.table.insertRow(n)
        cells = [r.get("pins", ""), T.shown(r, "Nm") if r.get("min") is not None else "",
                 T.shown(r, "lbin") if r.get("min") is not None else "", r.get("note", "")]
        for c, t in enumerate(cells):
            self.table.setItem(n, c, QTableWidgetItem(t))
        # (the row's unit, the column typed in last, kept on its first cell)
        self.table.item(n, 0).setData(Qt.UserRole, r.get("unit") or "Nm")
        return n

    def add_blank(self):
        self._busy = True
        try:
            n = self._add({})
        finally:
            self._busy = False
        self.table.setCurrentCell(n, 1)
        self.table.editItem(self.table.item(n, 1))

    def remove(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)
        self._say()

    def use_part(self):
        self.set_rows(self.part_rows or [])

    def _text(self, r, c):
        it = self.table.item(r, c)
        return it.text().strip() if it is not None else ""

    def _unit_cell(self, r):
        it = self.table.item(r, 0)
        if it is None:
            it = QTableWidgetItem("")
            self.table.setItem(r, 0, it)
        return it

    def _changed(self, item):
        """A torque typed in one unit: the other unit's cell filled in from it."""
        if self._busy:
            return
        c, r = item.column(), item.row()
        if c in UNIT_COL:
            unit = UNIT_COL[c]
            got = T.parse(item.text())
            other = 2 if c == 1 else 1
            self._busy = True
            try:
                if got is not None:
                    self._unit_cell(r).setData(Qt.UserRole, unit)
                    row = {"min": got[0], "max": got[1], "unit": unit}
                    self.table.item(r, other).setText(T.shown(row, UNIT_COL[other]))
                elif not item.text().strip():
                    self.table.item(r, other).setText("")
            finally:
                self._busy = False
        self._say()

    def rows(self):
        """The rows as torque specs (torque.clean), those with no torque left out."""
        out = []
        for r in range(self.table.rowCount()):
            got = T.row_from(self._text(r, 0), self._text(r, 1), self._text(r, 2),
                             self._text(r, 3),
                             prefer=self._unit_cell(r).data(Qt.UserRole) or "Nm")
            if got is not None:
                out.append(got)
        return out

    def _say(self):
        """Whether a device's specs are its part's or changed on it."""
        if self.part_rows is None:
            self.state.setText("")
        elif T.same(self.rows(), self.part_rows):
            self.state.setText("Same as its part")
        else:
            self.state.setText("Changed on this device")
