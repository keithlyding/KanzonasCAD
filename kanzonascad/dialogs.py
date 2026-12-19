"""Dialogs: sheet properties, project properties (title block fields), layers, drafting
settings. Every change they make goes through one undoable Edit."""

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QDoubleValidator, QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QComboBox, QSpinBox,
                               QDialogButtonBox, QVBoxLayout, QTableWidget, QTableWidgetItem,
                               QHBoxLayout, QPushButton, QInputDialog,
                               QMessageBox, QDoubleSpinBox, QLabel, QHeaderView,
                               QCheckBox, QTabWidget, QWidget, QTreeWidget,
                               QTreeWidgetItem, QAbstractItemView, QListWidget,
                               QListWidgetItem)

from . import model as M



# a tap's suffix styles, as the windows offer them (model.TAP_STYLES; the owner, 0.22.4)
TAP_STYLE_LABELS = (("-1", "-1, -2, -3 (2007-1; a tap off it 2007-1a)"),
                    ("a", "a, b, c (2007a; a tap off it 2007a1)"),
                    ("-a", "-a, -b, -c (2007-a; a tap off it 2007-a1)"))


def write_failed_text(path, ex):
    """What a box says when a file couldn't be written (0.26, the owner: an Export to PDF over
    a PDF open in Adobe failed without a word): in use in another program, most likely, for a
    PermissionError (Windows says no to a file another program has open)."""
    if isinstance(ex, PermissionError):
        return ("Couldn't write %s.\n\nIt is probably open in another program (a PDF viewer "
                "such as Adobe Acrobat, or Excel), or the folder can't be written to. Close it "
                "there and try again, or choose another name or folder.\n\n(%s)" % (path, ex))
    return ("Couldn't write %s:\n%s\n\nChoose another name or folder and try again."
            % (path, ex))


def write_failed(parent, title, path, ex):
    """Say that path couldn't be written (write_failed_text), in a box: never silently."""
    QMessageBox.warning(parent, title, write_failed_text(path, ex))


def _tap_style_name(style):
    return {"-1": "-1, -2, -3", "a": "a, b, c", "-a": "-a, -b, -c"}.get(style, "-1, -2, -3")


def _buttons(dlg):
    b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    b.accepted.connect(dlg.accept)
    b.rejected.connect(dlg.reject)
    return b


class _LayoutBoxes:
    """Size and zone fields (Sheet properties and Project properties share them)."""

    def __init__(self, form, values):
        self.size = QComboBox()
        self.size.addItems(list(M.SHEET_SIZES))
        self.size.setCurrentText(values["size"])
        self.cols = QSpinBox()
        self.cols.setObjectName("cols")
        self.cols.setRange(1, 40)
        self.cols.setValue(values["cols"])
        self.col_start = QSpinBox()
        self.col_start.setRange(0, 9999)
        self.col_start.setValue(values["col_start"])
        self.rows = QSpinBox()
        self.rows.setObjectName("rows")
        self.rows.setRange(1, 26)
        self.rows.setValue(values["rows"])
        self.row_start = QComboBox()
        for i, letter in enumerate(M.row_letters(26)):
            self.row_start.addItem(letter, i)
        self.row_start.setCurrentIndex(max(0, min(25, values["row_start"])))
        self.shown = QLabel()
        self.shown.setStyleSheet("color: gray;")
        for w in (self.cols, self.rows, self.col_start):
            w.valueChanged.connect(self._show)
        self.row_start.currentIndexChanged.connect(self._show)
        self._show()
        self.rows_widgets = [("Size", self.size), ("Zone columns along the top", self.cols),
                             ("First column number", self.col_start),
                             ("Zone rows down the left", self.rows),
                             ("First row letter", self.row_start), ("", self.shown)]
        for label, w in self.rows_widgets:
            form.addRow(label, w)
        self.form = form

    def _show(self):
        c0, n = self.col_start.value(), self.cols.value()
        letters = M.row_letters(self.rows.value(), self.row_start.currentData())
        self.shown.setText("Along the top: %d to %d.  Down the left: %s to %s."
                           % (c0, c0 + n - 1, letters[0], letters[-1]))

    def values(self):
        return {"size": self.size.currentText(), "cols": self.cols.value(),
                "rows": self.rows.value(), "col_start": self.col_start.value(),
                "row_start": self.row_start.currentData()}

    def set_values(self, values):
        self.size.setCurrentText(values["size"])
        self.cols.setValue(values["cols"])
        self.rows.setValue(values["rows"])
        self.col_start.setValue(values["col_start"])
        self.row_start.setCurrentIndex(values["row_start"])

    def set_enabled(self, on):
        for label, w in self.rows_widgets:
            w.setEnabled(on)
            lab = self.form.labelForField(w)
            if lab is not None:
                lab.setEnabled(on)


# where wire numbers show (model.NUM_SPOTS: Project properties, Sheet properties, a wire's
# Properties)
SPOT_NAMES = {"above": "Above the wire", "inline": "In line"}


def _order_name(key):
    """A numbering order's name inside "As the project (...)": across, then down..."""
    from .tags import ORDERS
    return "along the wires" if key == "wires" else ORDERS[key][0].lower() + ORDERS[key][1:]


def widen_for_table(dlg, table, beside=0):
    """dlg made wide enough to show every column of table as its contents measure (call it
    after resizeColumnsToContents), as far as the screen it opens on allows, never narrower
    than it is unless the screen is narrower (the owner, Dec 14 2026: report windows should "open wider to either show all
    of the columns (if room on monitor view) or the most amount of columns available based on
    the user's screen resolution"). beside: the width in pixels of what sits beside the table
    (a list to its left)."""
    h = table.horizontalHeader()
    need = sum(h.sectionSize(i) for i in range(h.count()) if not h.isSectionHidden(i))
    if table.verticalHeader().isVisible():
        need += table.verticalHeader().sizeHint().width()
    need += 2 * table.frameWidth() + table.verticalScrollBar().sizeHint().width() + beside
    lay = dlg.layout()
    if lay is not None:
        m = lay.contentsMargins()
        need += m.left() + m.right()
    owner = dlg.parentWidget()
    screen = (owner.screen() if owner is not None else None) or dlg.screen()
    room = int(screen.availableGeometry().width() * 0.95) if screen is not None else need
    width = min(max(dlg.width(), need), room)
    dlg.resize(width, dlg.height())
    return width


class PrintRevisionDialog(QDialog):
    """Asked before Print and Export to PDF when the drawing changed since it was last printed
    (Project.unprinted_changes): update the revision and its date first? Filled with the next
    revision and today; with a revision history, a description for its new row too."""

    UPDATE, KEEP = 1, 2

    def __init__(self, parent, project, record, what="Print"):
        super().__init__(parent)
        self.setWindowTitle(what)
        self.history = bool(project.revisions)
        lay = QVBoxLayout(self)
        rev, _date = project.current_revision()
        when = record.get("date", "")
        msg = QLabel("The drawing has changed since it was last printed%s, at revision %s. "
                     "Update the revision number and date first?" % (
                         " (%s)" % when if when else "", rev or "(none)"))
        msg.setWordWrap(True)
        lay.addWidget(msg)
        form = QFormLayout()
        nxt = M.next_revision(project.revisions) if self.history else M.bump_revision(rev)
        self.rev = QLineEdit(nxt)
        self.rev.setObjectName("revision")
        self.date = QLineEdit(M.today_text())
        self.date.setObjectName("revision_date")
        form.addRow("Revision", self.rev)
        form.addRow("Revision date", self.date)
        self.desc = None
        if self.history:
            self.desc = QLineEdit()
            self.desc.setObjectName("description")
            form.addRow("Description", self.desc)
        lay.addLayout(form)
        box = QDialogButtonBox()
        self.update_btn = box.addButton("Update and %s" % what.lower(), QDialogButtonBox.AcceptRole)
        self.keep_btn = box.addButton("%s as it is" % what, QDialogButtonBox.ActionRole)
        box.addButton(QDialogButtonBox.Cancel)
        self.update_btn.setDefault(True)
        self.update_btn.clicked.connect(lambda: self.done(self.UPDATE))
        self.keep_btn.clicked.connect(lambda: self.done(self.KEEP))
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def answer(self, code):
        """("update", revision, date, description) / ("keep",) / None (Cancel) for the code
        exec() gave."""
        if code == self.UPDATE:
            return ("update", self.rev.text().strip(), self.date.text().strip(),
                    self.desc.text().strip() if self.desc is not None else "")
        return ("keep",) if code == self.KEEP else None


def _gray(text):
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setStyleSheet("color: gray;")
    return lab


RUNS_W = 280                    # (pixels: Cables between locations' list of runs)
_VARY = "\u0000varies"          # (a box's item for sheets that differ: left as each has it)
VARIES = "*varies*"


def _combo_for(box, values):
    """A box showing the sheets' value, or *varies* (picked) when they differ. True: varies."""
    if all(v == values[0] for v in values):
        box.setCurrentIndex(max(box.findData(values[0]), 0))
        return False
    box.insertItem(0, VARIES, _VARY)
    box.setCurrentIndex(0)
    return True


def _line_for(edit, values, placeholder=""):
    """A text box showing the sheets' text, or empty with *varies* in gray when they differ.
    True: varies."""
    if all(v == values[0] for v in values):
        edit.setText(values[0])
        if placeholder:
            edit.setPlaceholderText(placeholder)
        return False
    edit.setPlaceholderText(VARIES)
    return True


def _kept(box):
    """A box's choice, or None when it shows *varies* (each sheet keeps its own)."""
    return None if box.currentData() == _VARY else (box.currentData(),)


def sheet_properties(parent, project, sheet):
    """What belongs to one sheet, or to several at once (sheet: a list of them, the Sheets
    panel's selection; the owner, Dec 3 2026: "select multiple sheets in the sheets side panel
    and do certain things like change them from manual sheet numbers to automatic"): title,
    page number, its own revision, and its size and zones (the project's unless it has its
    own). A field the sheets differ in shows *varies* and each keeps its own unless it is
    changed; several sheets' page numbers are left as they are, made automatic, or typed,
    numbered on from a number in sheet order. One Undo step. True when changed."""
    sheets = list(sheet) if isinstance(sheet, (list, tuple)) else [sheet]
    sheet = sheets[0]
    many = len(sheets) > 1
    dlg = QDialog(parent)
    dlg.setWindowTitle("Sheet properties (%d sheets)" % len(sheets) if many
                       else "Sheet properties")
    form = QFormLayout(dlg)
    title = QLineEdit()
    title_varies = _line_for(title, [s.title for s in sheets])
    rev = QLineEdit()
    rev.setObjectName("revision")
    rev_varies = _line_for(rev, [s.fields.get("Revision", "") for s in sheets],
                           "the project's: %s" % (project.fields.get("Revision") or "(none)"))
    kind = QComboBox()
    kind.setObjectName("kind")
    for key, label in M.SHEET_KINDS.items():
        kind.addItem(label, key)
    _combo_for(kind, [s.kind for s in sheets])
    loc = QLineEdit()
    loc.setObjectName("location")
    loc_varies = _line_for(loc, [s.location for s in sheets], "MCP, JB-1, FIELD...")
    loc.setToolTip("Where what's drawn on this sheet is: a panel or box. Wires that land in two "
                   "locations are listed in Cables between locations (Reports menu). A device "
                   "elsewhere gets its own (double-click it: Location).")
    order = QComboBox()
    order.setObjectName("number_order")
    from .tags import ORDERS
    order.addItem("As the project (%s)" % _order_name(project.number_order(None)), None)
    for key, label in ORDERS.items():
        order.addItem(label, key)
    _combo_for(order, [s.number_order for s in sheets])
    order.setToolTip("The order Renumber sheet and Update numbers number this sheet's devices "
                     "and wires in: as Project properties says, or this sheet's own")
    scale = _scale_box(sheet.scale, sheet.scale_name)
    scale.setObjectName("scale")
    if any((s.scale_name, s.scale) != (sheet.scale_name, sheet.scale) for s in sheets):
        scale.setEditText(VARIES)

    def kind_changed(_i):
        # (nothing on the sheet yet: it takes the project's scale for its new kind; the owner,
        # 0.19.6: "If nothing on the page, change to default scale"; picked again afterward
        # if you like)
        got = project.kind_scale(sheet, kind.currentData())
        if got is not None:
            k, n = got
            i = next((j for j in range(scale.count()) if scale.itemData(j) == (n, k)), -1)
            if i >= 0:
                scale.setCurrentIndex(i)
            else:
                tmp = M.Sheet()
                tmp.scale, tmp.scale_name = k, n
                scale.setEditText(tmp.scale_text())
    if not many:
        kind.currentIndexChanged.connect(kind_changed)
    scale.setToolTip("Panel sheets: draw everything at real size; the scale only sets how big "
                     "it prints. Type 1:6 for a scale that isn't listed.")
    from .scalefit import ROTATIONS
    orient = QComboBox()
    orient.setObjectName("rotation")
    for r, label in ROTATIONS:
        orient.addItem(label, r)
    _combo_for(orient, [s.rotation for s in sheets])
    orient.setToolTip("Turn this sheet (a tall cabinet on a tall sheet): its border, zones and "
                      "title block turn with it, the drawing stays upright. Ctrl+Shift+Plus / "
                      "Ctrl+Shift+Minus turn it a quarter turn")
    form.addRow("Title", title)
    form.addRow("Type", kind)
    form.addRow("Location", loc)
    form.addRow("Scale", scale)
    form.addRow("Rotation", orient)
    form.addRow("Numbering order", order)
    worder = QComboBox()
    worder.setObjectName("wire_order")
    follow = bool(project.settings.get("wire_order_tags", True))
    worder.addItem("As the project (%s)" % ("the tags' order" if follow else
                                            "across, then down"), None)
    worder.addItem("The tags' order (above)", True)
    worder.addItem("Across, then down", False)
    _combo_for(worder, [s.wire_order_tags for s in sheets])
    worder.setToolTip("The order wire numbers go in on this sheet: the tags' numbering order "
                      "(along the wires too), or across and down")
    form.addRow("Wire numbers in", worder)
    ptext = QComboBox()
    ptext.setObjectName("sheet_paper_text")
    ptext.addItem("As the project (%s)" % ("keeps its printed size" if bool(
        project.settings.get("paper_text", True)) else "keeps its size in the drawing"), None)
    ptext.addItem("Keeps its printed size", True)
    ptext.addItem("Keeps its size in the drawing", False)
    _combo_for(ptext, [s.paper_text for s in sheets])
    ptext.setToolTip("When this sheet's scale changes: texts, tags, attributes, footprint "
                     "labels and dimensions grow or shrink so they print the same size, or "
                     "keep their size in the drawing and print bigger or smaller with what is "
                     "drawn")
    form.addRow("Text, when the scale changes", ptext)
    sspot = QComboBox()
    sspot.setObjectName("sheet_num_spot")
    sspot.addItem("As the project (%s)" % SPOT_NAMES[project.num_spot(None)].lower(), None)
    for key, label in SPOT_NAMES.items():
        sspot.addItem(label, key)
    _combo_for(sspot, [s.num_spot for s in sheets])
    sspot.setToolTip("Where this sheet's wire numbers show: above each wire (left of it when "
                     "upright), or in line: in the wire, with a gap round the number. A wire "
                     "can choose its own (Properties)")
    form.addRow("Wire numbers placed", sspot)
    # (the owner, Dec 15 2026: "set the wire number and wire gauge and wire label size from
    # the project settings. Overridable on each sheet")
    wire_hs = {}
    for key, label, where in (("wire_number_height", "Wire number height", "Project properties"),
                              ("wire_gauge_height", "Gauge label height", "Project properties"),
                              ("fp_wire_label_height", "Terminal wire label height",
                               "Panel settings")):
        box = QLineEdit()
        box.setObjectName("sheet_" + key)
        box.setValidator(QDoubleValidator(0.0, 10.0, 4, box))
        varies = _line_for(box, ["%g" % getattr(s, key) if getattr(s, key) else ""
                                 for s in sheets],
                           "As the project (%g)" % project.wire_text_height(None, key))
        box.setToolTip("Inches on paper on this sheet; blank: the project's (%s)" % where)
        wire_hs[key] = (box, varies)
        form.addRow(label + " (on paper)", box)
    srefs = QComboBox()
    srefs.setObjectName("sheet_referencing")
    srefs.addItem("As the project (%s)" % ("ladder" if project.settings.get("referencing") ==
                                          "ladder" else "grid"), None)
    srefs.addItem("Grid (6-D1)", "grid")
    srefs.addItem("Ladder (the rung: 603)", "ladder")
    _combo_for(srefs, [s.referencing for s in sheets])
    srefs.setToolTip("How places on this sheet are given in cross-references and reports: as "
                     "Project properties says, or by grid or by ladder on this sheet")
    form.addRow("References", srefs)
    sroman = QComboBox()
    sroman.setObjectName("sheet_roman")
    as_kind = bool(project.settings.get(M.ROMAN_SETTING.get(sheet.kind, ""))) or \
        sheet.report == "contents"
    sroman.addItem("As the project (%s)" % ("i, ii, iii" if as_kind else "1, 2, 3")
                   if not many else "As the project (for each sheet's kind)", None)
    sroman.addItem("i, ii, iii... (counted with the Roman pages)", True)
    sroman.addItem("1, 2, 3... (counted with the numbered pages)", False)
    _combo_for(sroman, [s.roman for s in sheets])
    sroman.setToolTip("This sheet's page number: as Project properties says for its kind "
                      "(Page numbers i, ii, iii...), or Roman or digits on this sheet alone. A "
                      "page number typed above stays as typed.")
    form.addRow("Page numbers", sroman)
    stap = QComboBox()
    stap.setObjectName("sheet_tap_style")
    stap.addItem("As the project (%s)" % _tap_style_name(project.tap_style()), None)
    for key, label in TAP_STYLE_LABELS:
        stap.addItem(label, key)
    _combo_for(stap, [s.tap_style for s in sheets])
    stap.setToolTip("How the numbers of taps on this sheet end: as Project properties says, or "
                    "2007-1, 2007a or 2007-a here (a wire's Wire number window can choose "
                    "otherwise)")
    form.addRow("Tap numbers end in", stap)
    from . import wirelayers
    wlay = QComboBox()
    wlay.setObjectName("sheet_wire_layer")
    wlay.addItem("As the project (%s)" % wirelayers.project_wire_layer(project), None)
    for name in wirelayers.wire_layers(project):
        wlay.addItem(_swatch(project.layers[name].color), name, name)

    def own_wl(s):
        return s.wire_layer if s.wire_layer and wirelayers.is_wire_layer(
            project, s.wire_layer) else None
    _combo_for(wlay, [own_wl(s) for s in sheets])
    wlay.setToolTip("The layer new wires on this sheet go on unless another is picked on the "
                    "Schematic tab (picking 0 goes back to it): the project's (Project "
                    "properties, Wire layers) or this sheet's own")
    form.addRow("Wire layer", wlay)
    shows = {}
    for key, label, what in (("show_border", "Border and zones", "border and zones"),
                             ("show_title_block", "Title block", "title block")):
        box = QComboBox()
        box.setObjectName(key)
        box.addItem("As the project (%s)" % ("shown" if project.settings.get(key, True)
                                             else "off"), None)
        box.addItem("Shown", True)
        box.addItem("Off", False)
        _combo_for(box, [getattr(s, key) for s in sheets])
        box.setToolTip("This sheet's %s: as Project properties says, or shown or off on this "
                       "sheet alone (drawn, printed and exported as shown here)" % what)
        form.addRow(label, box)
        shows[key] = box
    xdev = QComboBox()
    xdev.setObjectName("xref_device")
    xdev.addItem("As the project (%s)" % ("shown" if project.settings.get("xref_device", True)
                                          else "off"), None)
    xdev.addItem("Shown", True)
    xdev.addItem("Off", False)
    _combo_for(xdev, [s.xref_device for s in sheets])
    xdev.setToolTip("Whether this sheet's source and destination arrows show the device at "
                    "the other end under their reference: as Project properties says, or "
                    "shown or off on this sheet; an arrow's attributes can say otherwise")
    form.addRow("Arrows show the far device", xdev)
    number = QLineEdit("" if sheet.number in (None, "") else str(sheet.number))
    number.setPlaceholderText("automatic: %s" % project.auto_number(sheet))
    pages = QComboBox()
    pages.setObjectName("page_numbers")
    start = QSpinBox()
    start.setObjectName("page_from")
    start.setRange(1, 99999)
    if many:
        pages.addItem("Automatic (each sheet's place)", "auto")
        pages.addItem("Typed: numbered from", "from")
        first = project.sheet_number(sheet)
        start.setValue(int(first) if str(first).isdigit() else 1)
        if not all(s.number in (None, "") for s in sheets):
            pages.insertItem(0, "As each sheet has it", _VARY)
        pages.setCurrentIndex(0)
        start.setEnabled(pages.currentData() == "from")
        pages.currentIndexChanged.connect(
            lambda _i: start.setEnabled(pages.currentData() == "from"))
        row = QHBoxLayout()
        row.addWidget(pages, 1)
        row.addWidget(start)
        form.addRow("Page number", row)
    else:
        form.addRow("Page number", number)
    form.addRow("Revision", rev)
    from .wirenums import digits as _wd, make as _wm
    form.addRow(_gray("The page number starts each wire number (page 6: %s, %s ...) and "
                      % (_wm("6", 1, "", _wd(project)), _wm("6", 2, "", _wd(project))) +
                      "each grid reference (6-D1). Leave it, or the revision, empty to use "
                      "the automatic number or the project's revision." +
                      (" A field showing *varies* is left as each sheet has it unless you "
                       "change it." if many else "")))
    own = QCheckBox("This sheet has its own size and zones (not the project's)" if not many
                    else "These sheets have their own size and zones (not the project's)")
    own_before = [s.own_layout for s in sheets]
    if all(v == own_before[0] for v in own_before):
        own.setChecked(own_before[0])
    else:
        own.setTristate(True)
        own.setCheckState(Qt.PartiallyChecked)
    form.addRow(own)
    layout = _LayoutBoxes(form, sheet.meta_dict())
    project_layout = {k: project.settings[k] for k in M.LAYOUT_KEYS}

    def own_changed(on):
        layout.set_enabled(on)
        if not on:
            layout.set_values(project_layout)
    own.toggled.connect(own_changed)
    own_changed(own.checkState() == Qt.Checked)
    layout_before = layout.values()
    form.addRow(_gray("Grid references (6-D1), and the cross-references to come, follow the "
                      "zones as they are set: change them and every reference updates. The "
                      "project's size and zones are set in Project properties."))
    form.addRow(_buttons(dlg))
    while True:
        if dlg.exec() != QDialog.Accepted:
            return False
        picked = None if many and scale.currentText().strip() == VARIES else _scale_of(scale)
        if picked is not None or (many and scale.currentText().strip() == VARIES):
            break
        QMessageBox.warning(parent, "Sheet properties", "Type the scale as 1:4 (or pick one "
                                                        "from the list).")
    common = {}
    if not (title_varies and not title.text().strip()):
        common["title"] = title.text().strip()
    if not (loc_varies and not loc.text().strip()):
        common["location"] = loc.text().strip()
    for key, (box, varies) in wire_hs.items():
        txt = box.text().strip()
        if varies and not txt:
            continue                    # (each sheet keeps its own)
        try:
            v = float(txt) if txt else 0.0
        except ValueError:
            continue                    # (a lone "." or "-": nothing typed to set)
        common[key] = v if v > 0 else None
    for key, box in (("kind", kind), ("number_order", order), ("wire_order_tags", worder),
                     ("paper_text", ptext),
                     ("num_spot", sspot),
                     ("referencing", srefs), ("roman", sroman), ("tap_style", stap),
                     ("show_border", shows["show_border"]),
                     ("show_title_block", shows["show_title_block"]), ("xref_device", xdev)):
        got = _kept(box)
        if got is not None:
            common[key] = got[0]
    # (the size and zones: one sheet's as the window says; several sheets' only when the box
    # or the fields were changed, each keeping its own otherwise)
    own_state = own.checkState()
    layout_new = layout.values()
    if not many or (own_state != Qt.PartiallyChecked and
                    ([own_state == Qt.Checked] * len(sheets) != own_before or
                     layout_new != layout_before)):
        on = own_state == Qt.Checked
        common["own_layout"] = on
        common.update(layout_new if on else project_layout)
    rot = _kept(orient)
    wl = _kept(wlay)
    plans = []
    for i, s in enumerate(sheets):
        changes = dict(common)
        if not many:
            changes["number"] = number.text().strip() or None
        elif pages.currentData() == "auto":
            changes["number"] = None
        elif pages.currentData() == "from":
            changes["number"] = str(start.value() + i)
        if not (rev_varies and not rev.text().strip()):
            fields = dict(s.fields)
            if rev.text().strip():
                fields["Revision"] = rev.text().strip()
            else:
                fields.pop("Revision", None)
            changes["fields"] = fields
        if wl is not None:
            changes["wire_layer"] = wl[0] if wl[0] != own_wl(s) else s.wire_layer
        before = s.meta_dict()
        new_scale = picked is not None and picked != (s.scale_name, s.scale)
        turn = rot is not None and rot[0] != s.rotation
        if all(before.get(k) == v for k, v in changes.items()) and not new_scale and not turn:
            continue
        moved = None
        if turn:
            from . import scalefit
            moved = scalefit.turned_offset(project, s, rot[0])
        plans.append((s, changes, new_scale, turn, moved))
    if not plans:
        return False
    with project.edit("Sheet properties") as ed:
        for s, changes, new_scale, turn, moved in plans:
            ed.sheet_meta(s, **changes)
            if new_scale:
                ed.sheet_scale(s, picked[1], picked[0])
            if turn:
                ed.sheet_meta(s, rotation=rot[0])
                if moved:
                    for e in list(s.entities.values()):
                        ed.change(s, e.moved(*moved))
    return True


def _scale_box(k, name=""):
    """An editable box of the scale presets, showing this scale (typed when not a preset);
    read back with _scale_of."""
    box = QComboBox()
    box.setEditable(True)
    for n, v in M.SCALE_PRESETS:
        tmp = M.Sheet()
        tmp.scale, tmp.scale_name = v, n
        box.addItem(tmp.scale_text(), (n, v))
    i = next((j for j in range(box.count()) if box.itemData(j) == (name, k)), -1)
    if i >= 0:
        box.setCurrentIndex(i)
    else:
        tmp = M.Sheet()
        tmp.scale, tmp.scale_name = k, name
        box.setEditText(tmp.scale_text())
    return box


def _scale_of(combo):
    """(name, paper / real) picked or typed in the scale box, or None when it can't be read:
    a preset, 1:4, 1/4, 4:1, or a plain number (the paper / real factor)."""
    text = combo.currentText().strip()
    i = combo.findText(text)
    if i >= 0:
        return combo.itemData(i)
    import re
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)", text)
    try:
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            v = a / b
        else:
            v = float(text)
    except (ValueError, ZeroDivisionError):
        return None
    return ("", v) if v > 0 else None


def _color_button(color):
    """A button showing a color; clicking it picks another. .color holds the choice."""
    b = QPushButton()

    def show():
        b.setText("by theme (black/white)" if b.color in (None, M.ADAPTIVE) else b.color)
        b.setIcon(_swatch(b.color))

    def pick():
        start = QColor("#000000" if b.color in (None, M.ADAPTIVE) else b.color)
        from . import no_wheel
        c = no_wheel.get_color(start, b, "Color")
        if c.isValid():
            b.color = c.name()
            show()
    b.color = color
    b.clicked.connect(pick)
    show()
    return b


# (the letters Yes to ask_retag gives, by the standard switched to)
RETAG_LETTERS = {"iec": "IEC 81346-2", "jic": "JIC"}


def ask_retag(parent, project, standard):
    """The project's symbol standard is being changed to standard: asks "Retag the unlocked
    devices with the <new> letters?" when some unlocked devices have tags made of the other
    standard's letters. True: retag them (tags.retag_letters); False: keep them (or there are
    none: not asked); None: Cancel, the whole change cancelled."""
    from .tags import digits, make, prefix_for, split, tag_prefix, to_retag
    found = to_retag(project, standard)
    if not found:
        return False
    e = found[0][1]
    w = digits(project)
    got = split(e.attrs.get("TAG", ""), tag_prefix(project, e, standard), w)
    r = QMessageBox.question(
        parent, "Project properties",
        "Retag the unlocked devices with the %s letters?\n\n%d %s of the other letters (%s "
        "becomes %s when that number is free). Their contacts, terminals and "
        "cross-references follow, in the same Undo step; locked tags stay as they are.\n\n"
        "No: they keep their tags (Renumber sheet gives them the new letters later). Cancel: "
        "nothing is changed." % (
            RETAG_LETTERS.get(standard, standard), len(found),
            "device has a tag" if len(found) == 1 else "devices have tags", e.attrs["TAG"],
            make(prefix_for(project, e.defn, standard), got[0], got[1], w)),
        QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
    if r == QMessageBox.Yes:
        return True
    return False if r == QMessageBox.No else None


def _scrolled(page):
    """A tab's page in a scroll area, so a window taller than the screen scrolls instead of
    running off it (the owner, Dec 2 2026: "Project properties is too long for my screen")."""
    from PySide6.QtWidgets import QFrame, QScrollArea
    area = QScrollArea()
    area.setWidget(page)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    return area


def _size_project_properties(dlg, table):
    """Project properties opened 75% of the screen's height and wide enough to show every
    column of the wire layers (the owner, Dec 3 2026: "it needs to be wide enough to be able
    to see all the rows and columns of the wire layers... maybe 70-75% of the height of the
    screen"), within the screen."""
    from PySide6.QtGui import QGuiApplication
    scr = dlg.screen() or QGuiApplication.primaryScreen()
    if scr is None:
        return
    g = scr.availableGeometry()
    need = table.horizontalHeader().length() + table.frameWidth() * 2 + \
        table.verticalScrollBar().sizeHint().width() + 80
    dlg.resize(min(max(520, need), int(g.width() * 0.95)), int(g.height() * 0.75))


def project_properties(parent, project, tab=0):
    """What belongs to the whole project, in four tabs: General (title block fields,
    revision, grid references, text size), Schematic (sheet size and zones, tags, wires),
    Panel (footprints, dimensions), Wire layers (the layers wires go on, and the one they go
    on on a sheet with none of its own). True when changed."""
    from .sheetframe import fields_used, is_auto_field
    dlg = QDialog(parent)
    dlg.setWindowTitle("Project properties")
    dlg.resize(520, 520)
    outer = QVBoxLayout(dlg)
    tabs = QTabWidget()
    outer.addWidget(tabs)
    st = project.settings

    # ---- General ---------------------------------------------------------------------------
    page = QWidget()
    form = QFormLayout(page)
    edits = {}
    # the usual fields, then any other the title block uses ({Job number}...), then any kept
    # from before (a field the title block no longer shows keeps its value)
    names = list(M.PROJECT_FIELDS)
    for k in fields_used(project) + list(project.fields):
        if k not in names and not is_auto_field(k):
            names.append(k)
    for k in names:
        e = QLineEdit(project.fields.get(k, ""))
        edits[k] = e
        if k in ("Revision", "Date") and project.revisions:
            # (the revision history fills them: Sheets > Revisions...)
            last = project.revisions[-1]
            e.setText(last["rev"] if k == "Revision" else last["date"])
            e.setReadOnly(True)
            e.setToolTip("From the revision history: Sheets > Revisions...")
            edits.pop(k)
        if k == "Date":
            # (the owner, Dec 2026: "revision date just says, "date." I think that should
            # say revision date": the title block's {Date}, the date of its revision)
            e.setToolTip("The date of the current revision: the title block's {Date}")
        form.addRow("Revision date" if k == "Date" else k, e)
    form.addRow(_gray("These fill the title block's {Field} texts on every sheet. {Sheet}, "
                      "{Sheets}, {Sheet title}, {Next sheet}, {Prev sheet}, {First sheet} and "
                      "{Last sheet} come from each sheet, and a sheet can have its own "
                      "revision (Sheet properties). Sheets > Edit title block changes the "
                      "title block's layout and adds fields of your own."))
    # (the owner, Dec 15 2026: a new revision highlighted on its first print, so the
    # electricians notice they have the new one)
    rev_lit = QCheckBox("Highlight a new revision on its first print")
    rev_lit.setObjectName("rev_highlight")
    rev_lit.setChecked(bool(st.get("rev_highlight", True)))
    rev_lit.setToolTip("The first time a sheet is printed on paper at a new revision, its "
                       "revision in the title block is highlighted, in the next of five "
                       "colors in turn; later prints of that revision aren't. PDF files never "
                       "are.")
    form.addRow("", rev_lit)
    zf = QLineEdit(project.zone_format)
    zf.setToolTip("{sheet}, {row} and {col} are replaced: {sheet}-{row}{col} gives 6-D1")
    form.addRow("Grid reference format", zf)
    # (by grid or by ladder, 0.22: the owner, "Let's do ladder references as an option")
    refs = QComboBox()
    refs.setObjectName("referencing")
    refs.addItem("Grid (6-D1)", "grid")
    refs.addItem("Ladder: the rung a device is on (603)", "ladder")
    refs.setCurrentIndex(max(refs.findData(st.get("referencing", "grid")), 0))
    refs.setToolTip("How cross-references, reports and the status bar give a device's place. "
                    "Ladder: the number of the rung it is on (Draw > Ladder); off every "
                    "ladder, its grid zone. A sheet can choose otherwise (Sheet properties).")
    form.addRow("References", refs)
    rung_nums = QComboBox()
    rung_nums.setObjectName("ladder_numbers")
    rung_nums.addItem("The page times 100 on (page 6: 600, 601, 602...)", "hundreds")
    rung_nums.addItem("The page, a dash, the rung (6-01, 6-02...)", "prefix")
    rung_nums.setCurrentIndex(max(rung_nums.findData(st.get("ladder_numbers", "hundreds")), 0))
    rung_nums.setToolTip("How ladders number their rungs (a ladder can be given a first "
                         "number of its own: double-click it)")
    form.addRow("Rung numbers", rung_nums)
    rung_sp = QDoubleSpinBox()
    rung_sp.setObjectName("ladder_spacing")
    rung_sp.setDecimals(4)
    rung_sp.setRange(0.0625, 10)
    rung_sp.setSuffix(" in")
    rung_sp.setValue(float(st.get("ladder_spacing", 0.5)))
    rung_sp.setToolTip("How far apart a new ladder's rungs are, on paper")
    form.addRow("Rung spacing (new ladders)", rung_sp)
    text_h = QDoubleSpinBox()
    text_h.setDecimals(4)
    text_h.setRange(0.01, 5)
    text_h.setSuffix(" in")
    text_h.setValue(float(st["text_height"]))
    form.addRow("Text height (new text)", text_h)
    tbpos = QComboBox()
    tbpos.setObjectName("tb_position")
    for key, label in (("corner", "Lower right corner"),
                       ("right", "Right-hand strip (the zones stop at it)"),
                       ("bottom", "Bottom strip (the zones stop at it)")):
        tbpos.addItem(label, key)
    tbpos.setCurrentIndex(max(tbpos.findData(st.get("tb_position", "corner")), 0))
    form.addRow("Title block position", tbpos)
    swap = QCheckBox("Replace the title block with one made for this position")
    swap.setObjectName("tb_replace")
    swap.setToolTip("The title block you had for this position, if you have been here before "
                    "(the one you leave is kept for when you come back); else a ready-made one "
                    "for the strip (or the corner), with the same fields. Edit it afterward with "
                    "Sheets > Edit title block. Undo puts the old one back.")
    tbpos.currentIndexChanged.connect(lambda _i: swap.setChecked(False))
    form.addRow("", swap)
    show_border = QCheckBox("Border and zones (the zone letters and numbers)")
    show_border.setObjectName("show_border")
    show_border.setChecked(bool(st.get("show_border", True)))
    show_tb = QCheckBox("Title block")
    show_tb.setObjectName("show_title_block")
    show_tb.setChecked(bool(st.get("show_title_block", True)))
    for b in (show_border, show_tb):
        b.setToolTip("On every sheet that doesn't say otherwise in its Sheet properties: drawn, "
                     "printed and exported, or left off")
    form.addRow("Show on sheets", show_border)
    form.addRow("", show_tb)
    # (the owner, Dec 1 2026: a panel page added mustn't shift the schematic pages' numbers;
    # Dec 2: report pages, title pages, the BOM may want Roman numerals too, ticked by kind)
    roman_pages = QCheckBox("Panel sheets")
    roman_pages.setObjectName("panel_roman")
    roman_report = QCheckBox("Report sheets (bill of materials, wire list...)")
    roman_report.setObjectName("report_roman")
    roman_other = QCheckBox("Other sheets (cover, title page, notes...)")
    roman_other.setObjectName("other_roman")
    for b, key in ((roman_pages, "panel_roman"), (roman_report, "report_roman"),
                   (roman_other, "other_roman")):
        b.setChecked(bool(st.get(key, False)))
        b.setToolTip("Sheets of the kinds ticked take lowercase Roman page numbers, i, ii, "
                     "iii..., counted together (with the table of contents, always Roman) in "
                     "their order in the list; the other sheets 1, 2, 3..., counting only "
                     "themselves, so adding a Roman page never changes a schematic page's "
                     "number, wire numbers or tags. A sheet's own number (Sheet properties) "
                     "stays as typed. A sheet's kind: Sheet properties.")
    form.addRow("Page numbers i, ii, iii...", roman_pages)
    form.addRow("", roman_report)
    form.addRow("", roman_other)
    tabs.addTab(_scrolled(page), "General")

    # ---- Schematic -------------------------------------------------------------------------
    page = QWidget()
    form = QFormLayout(page)
    form.addRow(_gray("Sheets use this size and these zones unless a sheet has its own "
                      "(Sheet properties)."))
    layout = _LayoutBoxes(form, st)
    tag_h = QDoubleSpinBox()
    tag_h.setDecimals(4)
    tag_h.setRange(0.01, 5)
    tag_h.setSuffix(" in")
    tag_h.setValue(float(st["tag_height"]))
    form.addRow("Device tag height", tag_h)
    # (the owner, Nov 2026: past 99 devices of a letter on a page, asked to switch; here too;
    # past 999, four, Nov 30 2026)
    from . import tags as _tags, wirenums
    tdig = QComboBox()
    tdig.setObjectName("tag_digits")
    for w in _tags.WIDTHS:
        tdig.addItem("%d (%s, %s on page 1)" % (w, _tags.make("CR", "1", 1, w),
                                                _tags.make("CR", "1", 2, w)), w)
    tdig.setCurrentIndex(max(tdig.findData(_tags.digits(project)), 0))
    tdig.setToolTip("The digits a device tag counts with on its page: two to start (CR101), "
                    "three for pages with more than 99 devices of one letter (CR1001; "
                    "CR12001 on page 12), four past 999 (CR10001). Changing it retags every "
                    "device numbering gave, its page and count kept; locked tags stay as "
                    "typed. Fewer digits are refused while a page has more devices of a "
                    "letter than they count.")
    form.addRow("Tag count digits", tdig)
    tauto = QCheckBox("Number tags automatically, in each page's order (as wire numbers)")
    tauto.setObjectName("tags_auto")
    tauto.setChecked(bool(st.get("tags_auto", False)))
    tauto.setToolTip("After every change, each page's unlocked device tags are numbered in its "
                     "numbering order, as Renumber sheet does: a device moved, placed or "
                     "erased renumbers the others of its letter on that page. A tag typed or "
                     "locked stays. On for new projects; turning it on renumbers every page "
                     "in one step (Undo takes it back).")
    form.addRow("", tauto)
    # (the owner, 0.22.1: "also put in IEC symbols"; a project's own, JIC to start)
    from .symbols_iec import STANDARDS, standard_of
    std = QComboBox()
    std.setObjectName("symbol_standard")
    for key, label in STANDARDS.items():
        std.addItem(label, key)
    std.setCurrentIndex(max(std.findData(standard_of(project)), 0))
    std.setToolTip("The symbols Insert symbol offers for this project: JIC/NFPA (US) or IEC "
                   "60617, and the letters its device tags are made of: US prefixes (CR, M, "
                   "PB...) or IEC 81346-2 letters (K, Q, S...). Symbols already placed stay as "
                   "they are; OK asks whether to retag the unlocked devices with the new "
                   "letters when some have the other ones. Your own symbols are offered "
                   "either way.")
    form.addRow("Symbol standard", std)
    wire_nums = QCheckBox("Number wires (the page number and a count: %s, %s... on page 6)" % (
        wirenums.make("6", 1, "", wirenums.digits(project)),
        wirenums.make("6", 2, "", wirenums.digits(project))))
    wire_nums.setChecked(bool(st.get("wire_numbers", True)))
    form.addRow("Wire numbers", wire_nums)
    # (the owner, Nov 30 2026: "Start at 2, ask for 3, then 4"; asked past 99 and 999 wires on
    # a page, and here)
    wdig = QComboBox()
    wdig.setObjectName("wire_digits")
    for w in wirenums.WIDTHS:
        wdig.addItem("%d (%s, %s on page 6)" % (w, wirenums.make("6", 1, "", w),
                                                wirenums.make("6", 2, "", w)), w)
    wdig.setCurrentIndex(max(wdig.findData(wirenums.digits(project)), 0))
    wdig.setToolTip("The digits a wire number counts with on its page: two in a new project "
                    "(601), three for pages with more than 99 wires (6001), four past 999 "
                    "(60001); a project from before 0.31 has three. Changing it renumbers "
                    "every wire numbering gave, its page and count kept (taps and "
                    "distribution outlets with it); locked numbers stay as typed. Fewer "
                    "digits are refused while a page has more wires than they count.")
    form.addRow("Wire number digits", wdig)
    wire_io = QCheckBox("Number wires on PLC I/O points by their address (O:3/0, I:2/7)")
    wire_io.setObjectName("wire_numbers_io")
    wire_io.setChecked(bool(st.get("wire_numbers_io", False)))
    wire_io.setToolTip("A wire on a PLC module's input or output point (IN n, OUT n; not V, C "
                       "or RTN) takes the point's address: the one Import I/O list kept, else "
                       "I: or O: with the module's SLOT and the point. A PLC input or output "
                       "point takes its ADDR. A number typed and locked stays.")
    form.addRow("", wire_io)
    wire_io_page = QCheckBox("...with the page in front (6-O:7/4 on page 6)")
    wire_io_page.setObjectName("wire_numbers_io_page")
    wire_io_page.setChecked(bool(st.get("wire_numbers_io_page", True)))
    wire_io_page.setToolTip("The page of the module's point before its address, so a wire "
                            "numbered by its address shows where it starts. An analog "
                            "channel with both a voltage and a current terminal numbers their "
                            "wires with V and I after the address (O:7/4V, O:7/4I).")
    wire_io_page.setEnabled(wire_io.isChecked())
    wire_io.toggled.connect(wire_io_page.setEnabled)
    form.addRow("", wire_io_page)
    num_h = QDoubleSpinBox()
    num_h.setDecimals(4)
    num_h.setRange(0.01, 5)
    num_h.setSuffix(" in")
    num_h.setValue(float(st.get("wire_number_height", 0.08)))
    form.addRow("Wire number height", num_h)
    ends = QDoubleSpinBox()
    ends.setDecimals(2)
    ends.setRange(0.0, 100.0)
    ends.setSuffix(" in")
    ends.setSpecialValueText("Off")
    ends.setValue(float(st.get("wire_label_ends", 6.0) or 0.0))
    ends.setToolTip("A wire longer than this (on paper) shows its number near both ends; 0: "
                    "one number per wire, on its longest run")
    ends.setObjectName("wire_label_ends")
    form.addRow("Number near both ends of wires longer than", ends)
    pspot = QComboBox()
    pspot.setObjectName("wire_num_spot")
    for key, label in SPOT_NAMES.items():
        pspot.addItem(label, key)
    pspot.setCurrentIndex(max(pspot.findData(project.num_spot(None)), 0))
    pspot.setToolTip("Where wire numbers show on every sheet that doesn't choose its own (Sheet "
                     "properties): above each wire (left of it when upright), or in line: in "
                     "the wire, with a gap round the number, as AutoCAD Electrical's in-line "
                     "wire numbers")
    form.addRow("Wire numbers placed", pspot)
    porder = QComboBox()
    porder.setObjectName("number_order")
    for key, label in _tags.ORDERS.items():
        porder.addItem(label, key)
    porder.setCurrentIndex(max(porder.findData(project.number_order(None)), 0))
    porder.setToolTip("The order Renumber sheet and Update numbers number devices and wires in, "
                      "on every sheet that doesn't choose its own (Sheet properties). Along the "
                      "wires: each sheet from its Numbering source (Schematic tab); a sheet with "
                      "none is numbered across, then down. Changing it renumbers nothing by "
                      "itself.")
    form.addRow("Numbering order", porder)
    worder = QCheckBox("Wire numbers follow the tags' numbering order (along the wires too)")
    worder.setObjectName("wire_order_tags")
    worder.setChecked(bool(st.get("wire_order_tags", True)))
    worder.setToolTip("Unticked, wire numbers go across and down even on a sheet numbered along "
                      "the wires; a sheet can choose otherwise in its Sheet properties")
    form.addRow("", worder)
    ptext = QCheckBox("Text keeps its printed size when a sheet's scale changes")
    ptext.setObjectName("paper_text")
    ptext.setChecked(bool(st.get("paper_text", True)))
    ptext.setToolTip("Ticked: texts, tags, attributes, footprint labels and dimensions grow or "
                     "shrink on the drawing when a sheet's scale changes, so they print the "
                     "same size. Unticked: they keep their size in the drawing and print "
                     "bigger or smaller with what is drawn. On every sheet that doesn't choose "
                     "its own (Sheet properties, or the Sheet scale window)")
    form.addRow("", ptext)
    taps = QComboBox()
    taps.setObjectName("tap_numbers")
    for key, label in (("suffix", "The wire's number with -1, -2, -3 (2007-1, 2007-2...)"),
                       ("same", "The same number as the wire"),
                       ("own", "A number of its own")):
        taps.addItem(label, key)
    taps.setCurrentIndex(max(taps.findData(st.get("tap_numbers", "same")), 0))
    taps.setToolTip("A wire tapped off another (its end on the other's middle, a dot): a drop "
                    "off a bus. With -1, -2..., in the numbering order; a tap off a tap takes "
                    "a, b... (2007-1a). A number typed on a wire stays.")
    form.addRow("Wires tapped off a wire are numbered", taps)
    terms = QComboBox()
    terms.setObjectName("terminal_numbers")
    for key, label in (("jumpered", "Off the feeding wire where terminals are jumpered "
                                    "(2011-1, -2...), otherwise numbers of their own"),
                       ("suffix", "The feeding wire's and the terminal's (2011-11 off "
                                  "TB902-11)"),
                       ("own", "A number of their own")):
        terms.addItem(label, key)
    terms.setCurrentIndex(max(terms.findData(st.get("terminal_numbers", "own")), 0))
    terms.setToolTip("Jumpered: terminals jumpered together in Terminal strips are one bus, "
                     "the first wire on them in the numbering order feeds it and every other "
                     "wire on them takes its number with -1, -2... (as Tap numbers end in "
                     "says); a terminal on no jumper gives its wires numbers of their own. "
                     "A terminal can say otherwise (Properties panel, Wires leaving it). "
                     "Otherwise the wires on a terminal other than the one feeding it (the one first in "
                     "the numbering order; on a junction, the branch off the run): its number, "
                     "a dash and the terminal's, 2011-11 off TB902-11; through a second "
                     "terminal, the first wire's and the last terminal's, 2011-4 off TB903-4. "
                     "A terminal with no number yet: -1, "
                     "-2..., as taps end. A number typed on a wire stays.")
    form.addRow("Wires leaving a terminal are numbered", terms)
    hole_order = QComboBox()
    hole_order.setObjectName("hole_order")
    for key, label in (("drawn", "On the terminal each is drawn on"),
                       ("order", "In order, filling each terminal before the next")):
        hole_order.addItem(label, key)
    hole_order.setCurrentIndex(max(hole_order.findData(st.get("hole_order", "order")), 0))
    hole_order.setToolTip("Where the terminal plan puts the wires of jumpered terminals: in "
                          "a hole of the terminal the schematic draws each on (the plan and "
                          "the wire numbers agree; a terminal with more wires than holes "
                          "sends the rest to the group's free holes), or in the group's "
                          "holes in order, the source first.")
    form.addRow("Wires on jumpered terminals go", hole_order)
    tstyle = QComboBox()
    tstyle.setObjectName("tap_style")
    for key, label in TAP_STYLE_LABELS:
        tstyle.addItem(label, key)
    tstyle.setCurrentIndex(max(tstyle.findData(st.get("tap_style", "-1")), 0))
    tstyle.setToolTip("How a tap's number ends when taps (or wires leaving a terminal with no "
                      "number) take the "
                      "wire's number with a suffix: "
                      "2007-1, 2007a or 2007-a; a tap off a tap takes the other kind (2007-1a, "
                      "2007a1, 2007-a1). A sheet (Sheet properties) or a wire (its Wire number "
                      "window) can choose otherwise.")
    def style_used(_i=None):
        tstyle.setEnabled(taps.currentData() == "suffix" or terms.currentData() != "own")
    style_used()
    taps.currentIndexChanged.connect(style_used)
    terms.currentIndexChanged.connect(style_used)
    form.addRow("Tap numbers end in", tstyle)
    n_own = sum(1 for sh in project.sheets for w in sh.wires()
                if w.own_num or w.same_num or w.from_term)
    taps_all = QCheckBox("Apply to wires set one by one too (%d)" % n_own)
    taps_all.setObjectName("tap_numbers_all")
    taps_all.setToolTip("Taps given a number of their own (N, or the Wire number window) or the "
                        "wire's number (S), and wires leaving a terminal set to From the "
                        "terminal or a number of their own, keep that choice whatever the "
                        "project says; ticked, they follow the project again. Ticks itself "
                        "when you change either setting.")
    taps_all.setEnabled(n_own > 0)
    taps.currentIndexChanged.connect(lambda _i: taps_all.setChecked(n_own > 0))
    terms.currentIndexChanged.connect(lambda _i: taps_all.setChecked(n_own > 0))
    form.addRow("", taps_all)
    cross = QComboBox()
    for key, label in (("plain", "Plain: the wires just cross"),
                       ("gap", "Gap: one wire is broken where it crosses"),
                       ("loop", "Loop: one wire hops over the other")):
        cross.addItem(label, key)
    cross.setCurrentIndex(max(cross.findData(st.get("wire_crossing", "plain")), 0))
    form.addRow("Wire crossings", cross)
    jump = QComboBox()
    jump.addItem("The up-and-down wire", "vertical")
    jump.addItem("The across wire", "horizontal")
    jump.setCurrentIndex(max(jump.findData(st.get("wire_jump", "vertical")), 0))
    form.addRow("Which wire jumps", jump)
    wclean = QCheckBox("Clean up wires as they're drawn")
    wclean.setToolTip("A wire drawn where one already runs isn't added twice; a wire carried "
                      "on from another wire's end joins it; Trim wire and Delete wire join "
                      "the wires they leave meeting end to end.")
    wclean.setChecked(bool(st.get("wire_cleanup", True)))
    form.addRow("", wclean)
    wgauge = QCheckBox("Show a wire layer's gauge beside its wires")
    wgauge.setObjectName("wire_gauge_shown")
    wgauge.setToolTip("Layers: AWG. Each run of wire on such a layer shows it (10 AWG), under "
                      "its wire number")
    wgauge.setChecked(bool(st.get("wire_gauge_shown", True)))
    form.addRow("", wgauge)
    # (the owner, 0.22.4: "These wire colors aren't showing. None of them have it in the whole
    # project": the color shown everywhere at once; Wire color label still turns it on or off
    # for the wires picked)
    wcolor = QCheckBox("...and its color (14 AWG BLU)")
    wcolor.setObjectName("wire_color_shown")
    wcolor.setToolTip("Layers: Wire color. On every wire, unless Wire color label (Schematic "
                      "tab) turned it otherwise for that wire")
    wcolor.setChecked(bool(st.get("wire_color_shown", False)))
    wcolor.setEnabled(wgauge.isChecked())
    wgauge.toggled.connect(wcolor.setEnabled)
    form.addRow("", wcolor)
    wgroup = QComboBox()
    wgroup.setObjectName("wire_gauge_each")
    wgroup.addItem("Once for wires side by side of one gauge and color", "group")
    wgroup.addItem("On every wire", "each")
    wgroup.setCurrentIndex(max(wgroup.findData(st.get("wire_gauge_each", "group")), 0))
    wgroup.setToolTip("Wires running side by side within 3/4\" of each other, of one gauge and "
                      "color (a starter's three conductors to its drive, a bus), show it once, on "
                      "the outside wire")
    form.addRow("Gauge and color shown", wgroup)
    wgh = QDoubleSpinBox()
    wgh.setObjectName("wire_gauge_height")
    wgh.setDecimals(4)
    wgh.setRange(0.01, 5)
    wgh.setSuffix(" in")
    wgh.setValue(float(st.get("wire_gauge_height", 0.06)))
    form.addRow("Gauge label height", wgh)
    wauto = QCheckBox("A wire takes its layer from the pin it starts on")
    wauto.setObjectName("wire_layer_auto")
    wauto.setToolTip("A wire started (or, failing that, ended) on a PLC input or output goes "
                     "on 24VDC BLU, on a PLC common on 24VDC BLU-WHT, on a motor's or drive's "
                     "power terminal on 480V BLK (its ground on 480V GRN), on a control "
                     "transformer's X1 on 120V RED (X2: 120V WHT), and on a pin given a wire "
                     "layer of its own (Pins..., in a block's tab) on that layer, when the "
                     "project has that layer. A wire joined to another still takes the other "
                     "wire's layer. Off: the layer picked.")
    wauto.setChecked(bool(st.get("wire_layer_auto", True)))
    form.addRow("", wauto)
    wlead = QCheckBox("A second wire on a pin leaves it on a 45-degree lead")
    wlead.setToolTip("Double landing as drawn by hand: a wire started or ended on a pin that "
                     "already has one bends off it beside the first. Off: it runs straight "
                     "onto the pin.")
    wlead.setChecked(bool(st.get("wire_lead", False)))
    form.addRow("", wlead)
    waround = QCheckBox("Wires go around the symbols in their way")
    waround.setToolTip("Drawing a wire, a leg that would run through a symbol goes round it "
                       "instead, arriving at a pin straight out of its side. Off: straight, "
                       "one corner a click.")
    waround.setChecked(bool(st.get("wire_around", True)))
    form.addRow("", waround)
    wclear = QDoubleSpinBox()
    wclear.setObjectName("wire_clear")
    wclear.setDecimals(4)
    wclear.setRange(0.03125, 2.0)
    wclear.setSingleStep(0.0625)
    wclear.setSuffix(" in")
    wclear.setValue(float(st.get("wire_clear", 0.125)))
    wclear.setToolTip("How far a wire or bus going round a symbol keeps from it, on paper "
                      "(1/8 inch to start; 0.25 for 1/4 inch)")
    wclear.setEnabled(waround.isChecked())
    waround.toggled.connect(wclear.setEnabled)
    form.addRow("...keeping this far from them", wclear)
    xref_h = QDoubleSpinBox()
    xref_h.setDecimals(4)
    xref_h.setRange(0.01, 5)
    xref_h.setSuffix(" in")
    xref_h.setValue(float(st.get("xref_height", 0.08)))
    form.addRow("Cross-reference height", xref_h)
    xdev = QCheckBox("Source and destination arrows show the device at the other end")
    xdev.setObjectName("xref_device")
    xdev.setChecked(bool(st.get("xref_device", True)))
    xdev.setToolTip("Under an arrow's reference (4001 / 9-D2), the device its wire lands on "
                    "at the other arrow (VFD201). A sheet (Sheet properties) or one arrow (its "
                    "attributes) can say otherwise.")
    form.addRow("", xdev)
    sch_scale = _scale_box(*project.default_scale("schematic"))
    sch_scale.setObjectName("scale_schematic")
    sch_scale.setToolTip("The scale a new schematic, report or other sheet starts at; each "
                         "sheet's own afterward (Sheet scale, Sheet properties). Sheets already "
                         "made keep theirs.")
    form.addRow("New sheets' scale", sch_scale)
    sym_color = _color_button(project.layer_color("SYMBOLS"))
    form.addRow("Symbol color (layer SYMBOLS)", sym_color)
    tabs.addTab(_scrolled(page), "Schematic")

    # ---- Panel -----------------------------------------------------------------------------
    page = QWidget()
    form = QFormLayout(page)
    pnl_scale = _scale_box(*project.default_scale("panel"))
    pnl_scale.setObjectName("scale_panel")
    pnl_scale.setToolTip("The scale a new panel sheet starts at (draw at real size; the scale "
                         "sets how big it prints); each sheet's own afterward (Sheet scale, "
                         "Sheet properties). Sheets already made keep theirs.")
    form.addRow("New panel sheets' scale", pnl_scale)
    fp_color = _color_button(project.layer_color("PANEL"))
    form.addRow("Footprint color (layer PANEL)", fp_color)
    dim_color = _color_button(project.layer_color("DIMENSIONS"))
    form.addRow("Dimension color (layer DIMENSIONS)", dim_color)
    dim_h = QDoubleSpinBox()
    dim_h.setDecimals(4)
    dim_h.setRange(0.01, 5)
    dim_h.setSuffix(" in")
    dim_h.setValue(float(st.get("dim_height", 0.1)))
    form.addRow("Dimension text height (on paper)", dim_h)
    dim_u = QComboBox()
    dim_u.setObjectName("dim_units")
    for key, text in (("decimal", "Decimal (12.50\")"), ("1/8", "Fractional, to 1/8\""),
                      ("1/16", "Fractional, to 1/16\" (1-9/16\")"),
                      ("1/32", "Fractional, to 1/32\""), ("1/64", "Fractional, to 1/64\"")):
        dim_u.addItem(text, key)
    dim_u.setCurrentIndex(max(dim_u.findData(M.dim_units(st.get("dim_units"))), 0))
    form.addRow("Dimension units", dim_u)
    dim_all = QCheckBox("Change the dimensions already drawn too")
    dim_all.setObjectName("dim_units_all")
    dim_all.setChecked(True)
    dim_all.setToolTip("Unticked, only new dimensions read the new way; Dimension units (Modify "
                       "menu) changes the dimensions you pick")
    form.addRow("", dim_all)
    fp_show = QComboBox()
    for key, text in (("tag", "Its tag (the device it is)"), ("cat", "Its part number"),
                      ("desc", "Its description"), ("name", "Its block name"),
                      ("", "No label")):
        fp_show.addItem(text, key)
    fp_show.setCurrentIndex(max(fp_show.findData(st.get("footprint_label", "tag")), 0))
    fp_show.setToolTip("A footprint you place shows this to start (Footprint label changes "
                       "it later); one with no tag shows its part number or block name.")
    form.addRow("New footprints show", fp_show)
    fp_h = QDoubleSpinBox()
    fp_h.setObjectName("fp_label_height")
    fp_h.setDecimals(4)
    fp_h.setRange(0.01, 5)
    fp_h.setSuffix(" in")
    fp_h.setValue(float(st.get("fp_label_height", 0.08)))
    fp_h.setToolTip("How tall what footprints show on them is, on paper (every footprint in "
                    "the project)")
    form.addRow("Footprint label height (on paper)", fp_h)
    # (the owner, 0.31.1: "I'd like the group of four to only be labeled once", "Tag once,
    # numbers each")
    from . import stripgroups
    strip_once = QCheckBox("Terminal strips: tag once over each group, numbers on each")
    strip_once.setObjectName("fp_strip_tag_once")
    strip_once.setChecked(stripgroups.on(project))
    strip_once.setToolTip("Terminals of one strip side by side in a row show their numbers "
                          "(1, 2, 3...) and the strip's tag once over the group, like a "
                          "marker strip; unticked, each shows TB101-4")
    form.addRow("", strip_once)
    # (0.28: Terminal wire labels, a panel sheet's footprint terminals with their wires)
    from . import panelwiring
    fp_wh = QDoubleSpinBox()
    fp_wh.setObjectName("fp_wire_label_height")
    fp_wh.setDecimals(4)
    fp_wh.setRange(0.01, 5)
    fp_wh.setSuffix(" in")
    fp_wh.setValue(panelwiring.label_height(project))
    fp_wh.setToolTip("How tall the wire labels on footprint terminals are, on paper (Terminal "
                     "wire labels, Panel tab: 6001 → CR101:A1)")
    form.addRow("Terminal wire label height (on paper)", fp_wh)
    # (the owner, 0.18.7: footprints are mostly on layer 0, white: "I want the tagname to be
    # discernible")
    fp_c_on = QCheckBox("In a color of their own:")
    fp_c_on.setObjectName("fp_label_color_on")
    fp_c_on.setChecked(bool(st.get("fp_label_color")))
    fp_c = _color_button(st.get("fp_label_color") or "#00ffff")
    fp_c.setObjectName("fp_label_color")
    fp_c.setToolTip("What footprints show on them (tag, part number...) in this color on "
                    "every footprint, whatever the footprint's own color; unticked, the "
                    "footprint's")
    row_c = QHBoxLayout()
    row_c.addWidget(fp_c_on)
    row_c.addWidget(fp_c, 1)
    form.addRow("Footprint label color", row_c)
    # (0.25: the devices no footprint stands for yet, marked orange; the count in the status
    # bar either way)
    from . import missing_fp
    fp_marks = QCheckBox("Mark devices without a footprint on the drawing (orange)")
    fp_marks.setObjectName("fp_missing_marks")
    fp_marks.setChecked(missing_fp.marks_on(project))
    fp_marks.setToolTip("An orange frame round each schematic device no panel footprint stands "
                        "for yet; the status bar counts them either way (click it for the "
                        "list)")
    form.addRow("", fp_marks)
    stocks = {}
    for key, label in (("rail_stock", "DIN rail bought in lengths of"),
                       ("duct_stock", "Wire duct bought in lengths of")):
        b = QDoubleSpinBox()
        b.setDecimals(3)
        b.setRange(1, 10000)
        b.setSuffix(" in")
        b.setValue(float(st.get(key, 39.37 if key == "rail_stock" else 72.0)))
        b.setToolTip("1 m = 39.37 in, 2 m = 78.74 in, 6 ft = 72 in")
        stocks[key] = b
        form.addRow(label, b)
    hatch = QCheckBox("Wire duct drawn with a light hatch (as a mask)")
    hatch.setObjectName("duct_hatch")
    hatch.setChecked(bool(st.get("duct_hatch", False)))
    hatch.setToolTip("Light diagonal lines across every wire duct in the project, besides its "
                     "finger slots and mounting holes")
    form.addRow("", hatch)
    form.addRow(_gray("Objects take their layer's color (ByLayer), as in AutoCAD, unless you "
                      "give them their own (Modify > Color...)."))
    tabs.addTab(_scrolled(page), "Panel")

    # ---- Wire layers -------------------------------------------------------------------------
    # (the owner, 0.21: "I still don't love that for the project properties, there is only one
    # default wire layer"; the layers' own changes are made at once, as in Layers...)
    from . import wirelayers
    page = QWidget()
    lay_v = QVBoxLayout(page)
    form = QFormLayout()
    wdefault = QComboBox()
    wdefault.setObjectName("project_wire_layer")
    wdefault.setToolTip("The layer new wires go on, on every sheet that hasn't a default of "
                        "its own (Sheet properties), unless another is picked on the Schematic "
                        "tab")
    form.addRow("New wires go on", wdefault)
    wstart = QComboBox()
    wstart.setObjectName("wire_layer_start")
    for key, text in wirelayers.START.items():
        wstart.addItem(text, key)
    wstart.setCurrentIndex(max(0, wstart.findData(wirelayers.start_mode(project))))
    wstart.setToolTip("The layer a sheet's new wires go on when you open the project or go to "
                      "the sheet, until you pick one there on the Schematic tab: the sheet's "
                      "default (its own, else the one above), the layer most of its wires are "
                      "on, or the wire layer you last picked, on every sheet")
    form.addRow("A sheet starts on", wstart)
    lay_v.addLayout(form)

    def fill_default():
        keep = wdefault.currentText() or wirelayers.project_wire_layer(project)
        wdefault.blockSignals(True)
        wdefault.clear()
        for name in wirelayers.wire_layers(project):
            wdefault.addItem(_swatch(project.layers[name].color), name)
        i = wdefault.findText(keep)
        if i < 0:       # (renamed: the project's follows it; deleted: back to WIRES)
            i = wdefault.findText(wirelayers.project_wire_layer(project))
        wdefault.setCurrentIndex(max(i, 0))
        wdefault.blockSignals(False)
    wtable = LayersDialog(page, project, "", wires_only=True, embedded=True,
                          changed=fill_default)
    wtable.setObjectName("wire_layers_table")
    lay_v.addWidget(wtable, 1)
    lay_v.addWidget(_gray("A sheet can have its own default (Sheet properties). The Schematic "
                          "tab's layer box picks another for the sheet you're on until you pick "
                          "a layer that isn't a wire layer (0). Wires drawn on or off another "
                          "wire take that wire's layer."))
    tabs.addTab(_scrolled(page), "Wire layers")
    tabs.setCurrentIndex(tab)
    _size_project_properties(dlg, wtable.table)
    outer.addWidget(_buttons(dlg))

    while True:
        if dlg.exec() != QDialog.Accepted:
            return False
        fmt = zf.text().strip() or "{sheet}-{row}{col}"
        scales = {"scale_schematic": _scale_of(sch_scale), "scale_panel": _scale_of(pnl_scale)}
        if None in scales.values():
            QMessageBox.warning(parent, "Project properties", "Type a scale as 1:4 (or pick one "
                                                              "from the list).")
            continue
        try:
            fmt.format(sheet="6", row="D", col=1)
            break
        except (KeyError, IndexError, ValueError):
            QMessageBox.warning(parent, "Project properties",
                                "The grid reference format can only use {sheet}, {row} and "
                                "{col}.")
    fields = {k: e.text().strip() for k, e in edits.items()}
    for k in ("Revision", "Date"):
        if k in project.fields and k not in fields:     # (shown from the revision history)
            fields[k] = project.fields[k]
    for k in list(fields):
        if not fields[k] and k not in project.fields:   # (a field the project never had, left
            del fields[k]                               # empty: Drawn date in an older one)
    settings = dict(st)
    settings.update(layout.values())
    for key, (name, k) in scales.items():
        settings[key] = [float(k), name]
    settings["text_height"] = text_h.value()
    settings["tb_position"] = tbpos.currentData()
    settings["referencing"] = refs.currentData()
    settings["rev_highlight"] = rev_lit.isChecked()
    settings["ladder_numbers"] = rung_nums.currentData()
    settings["ladder_spacing"] = rung_sp.value()
    settings["show_border"] = show_border.isChecked()
    settings["show_title_block"] = show_tb.isChecked()
    settings["tag_height"] = tag_h.value()
    settings["tag_digits"] = tdig.currentData()
    settings["tags_auto"] = tauto.isChecked()
    if settings["tag_digits"] < _tags.digits(project):
        over = _tags.digits_fit(project, settings["tag_digits"])
        if over:
            QMessageBox.warning(
                parent, "Project properties",
                "The tags stay at %d digits: %s %s more than %d devices of a letter, which %d "
                "digits can't number." % (
                    _tags.digits(project),
                    ", ".join("page %s (%s)" % (pg, pre) for pre, pg in over[:6]),
                    "has" if len(over) == 1 else "have", 10 ** settings["tag_digits"] - 1,
                    settings["tag_digits"]))
            settings["tag_digits"] = _tags.digits(project)
    settings["wire_digits"] = wdig.currentData()
    if settings["wire_digits"] < wirenums.digits(project):
        over = wirenums.over(project, settings["wire_digits"])
        if over:
            QMessageBox.warning(
                parent, "Project properties",
                "The wire numbers stay at %d digits: %s %s more than %d wires numbered by "
                "page, which %d digits can't number." % (
                    wirenums.digits(project), ", ".join("page %s" % pg for pg in over[:6]),
                    "has" if len(over) == 1 else "have", 10 ** settings["wire_digits"] - 1,
                    settings["wire_digits"]))
            settings["wire_digits"] = wirenums.digits(project)
    settings["symbol_standard"] = std.currentData()
    settings["wire_numbers"] = wire_nums.isChecked()
    settings["wire_numbers_io"] = wire_io.isChecked()
    settings["wire_numbers_io_page"] = wire_io_page.isChecked()
    settings["wire_number_height"] = num_h.value()
    settings["wire_label_ends"] = ends.value()
    settings["wire_num_spot"] = pspot.currentData()
    settings["number_order"] = porder.currentData()
    settings["wire_order_tags"] = worder.isChecked()
    settings["paper_text"] = ptext.isChecked()
    settings["tap_numbers"] = taps.currentData()
    settings["terminal_numbers"] = terms.currentData()
    settings["hole_order"] = hole_order.currentData()
    settings["tap_style"] = tstyle.currentData()
    settings["wire_crossing"] = cross.currentData()
    settings["wire_jump"] = jump.currentData()
    settings["wire_cleanup"] = wclean.isChecked()
    settings["wire_lead"] = wlead.isChecked()
    settings["wire_layer_auto"] = wauto.isChecked()
    settings["wire_around"] = waround.isChecked()
    settings["wire_clear"] = wclear.value()
    settings["wire_gauge_shown"] = wgauge.isChecked()
    settings["wire_color_shown"] = wcolor.isChecked()
    settings["wire_gauge_each"] = wgroup.currentData()
    settings["wire_gauge_height"] = wgh.value()
    settings["footprint_label"] = fp_show.currentData()
    settings["duct_hatch"] = hatch.isChecked()
    settings["panel_roman"] = roman_pages.isChecked()
    settings["report_roman"] = roman_report.isChecked()
    settings["other_roman"] = roman_other.isChecked()
    settings["xref_height"] = xref_h.value()
    settings["xref_device"] = xdev.isChecked()
    settings["fp_label_height"] = fp_h.value()
    settings[stripgroups.SETTING] = strip_once.isChecked()
    settings[panelwiring.HEIGHT] = fp_wh.value()
    settings["fp_label_color"] = fp_c.color if fp_c_on.isChecked() and fp_c.color not in (
        None, M.ADAPTIVE) else ""
    settings[missing_fp.SETTING] = fp_marks.isChecked()
    settings["dim_height"] = dim_h.value()
    settings["dim_units"] = dim_u.currentData()
    if wdefault.currentText():
        settings["wire_layer"] = wdefault.currentText()
    settings["wire_layer_start"] = wstart.currentData()
    for key, b in stocks.items():
        # (a length the box can only show rounded, 1 m = 39.3700787 in, stays as it was
        # unless changed: OK alone changed it and marked the project modified)
        if abs(b.value() - round(float(st.get(key, 39.37 if key == "rail_stock" else 72.0)),
                                 b.decimals())) > 1e-9:
            settings[key] = b.value()
    colors = {"SYMBOLS": sym_color.color, "PANEL": fp_color.color,
              "DIMENSIONS": dim_color.color}
    changed_colors = {n: c for n, c in colors.items() if c != project.layer_color(n)
                      or n not in project.layers}
    if fields == project.fields and fmt == project.zone_format and settings == st \
            and not changed_colors and not swap.isChecked() and not taps_all.isChecked():
        return False
    retag = False
    if settings["symbol_standard"] != standard_of(project) and not settings.get("tags_auto"):
        # (with Number tags automatically on, the unlocked tags follow the new letters
        # without asking: the next edit to a page would give them anyway)
        # (the owner, Nov 27 2026: switching asks, when tags of the other standard's letters
        # would be left; Cancel cancels the whole change)
        retag = ask_retag(parent, project, settings["symbol_standard"])
        if retag is None:
            return False
    with project.edit("Project properties") as ed:
        if fields != project.fields or fmt != project.zone_format:
            ed.project_fields(fields, fmt)
        if swap.isChecked():
            from .sheetframe import strip_title_block, default_title_block
            tb = project.title_block
            pos = tbpos.currentData()
            was = st.get("tb_position", "corner")
            # (the title block of the position left is kept, and one kept for the position
            # chosen comes back: the owner, 0.22.4, "it goes back to the old one if I change to
            # right hand strip then back to lower right hand corner", their edits lost. The same
            # position chosen again: a fresh ready-made one, as before)
            kept = dict(st.get("tb_kept") or {})
            if pos != was:
                kept[was] = [e.to_dict() for e in tb.entities.values()]
            back = kept.pop(pos, None) if pos != was else None
            for eid in list(tb.entities):
                ed.remove(tb, eid)
            if back:
                new = []
                for d in back:
                    d = dict(d)
                    d.pop("id", None)
                    new.append(M.Entity.from_dict(d, project.blocks))
            else:
                new = strip_title_block(tb, pos) if pos in ("right", "bottom") \
                    else default_title_block(tb)
            for e in new:
                ed.add(tb, e)
            settings["tb_kept"] = kept
        if settings["tag_digits"] != _tags.digits(project):
            # (every device numbering gave retagged in the new digits, in this step)
            _tags.set_digits(ed, project, settings["tag_digits"])
        if settings["wire_digits"] != wirenums.digits(project):
            # (and every wire numbering gave renumbered in them)
            wirenums.set_digits(ed, project, settings["wire_digits"])
        if settings != st:
            ed.project_settings(settings)
        if retag:
            from .tags import retag_letters
            retag_letters(ed, project)
        if taps_all.isChecked():
            # (every tap follows the project's tap numbers again: its own choice cleared, its
            # number given again; the owner, 0.18.4: "I had already changed all these wires
            # manually to be a number of their own ... it left that setting, even though I
            # changed it for the whole project")
            for sh in project.sheets:
                for w in list(sh.wires()):
                    if w.own_num or w.same_num or w.from_term:
                        ed.change(sh, w.copy(own_num=False, same_num=False, from_term=False,
                                             num=None if not w.num_lock else w.num))
        if bool(settings.get("duct_hatch")) != bool(st.get("duct_hatch", False)):
            # (every duct in the project takes it: kept on each, HATCH)
            on = bool(settings.get("duct_hatch"))
            for s in project.sheets:
                for e in list(s.entities.values()):
                    if isinstance(e, M.Duct) and (e.attrs.get("HATCH") == "1") != on:
                        attrs = dict(e.attrs)
                        if on:
                            attrs["HATCH"] = "1"
                        else:
                            attrs.pop("HATCH", None)
                        ed.change(s, e.copy(attrs=attrs))
        if dim_all.isChecked() and settings["dim_units"] != M.dim_units(st.get("dim_units")):
            # (every dimension in the project reads the new way)
            for sh in project.sheets:
                for e in list(sh.entities.values()):
                    if isinstance(e, M.Dimension) and e.units != settings["dim_units"]:
                        ed.change(sh, e.copy(units=settings["dim_units"]))
        for name, color in changed_colors.items():
            lay = project.layers.get(name)
            before = lay.to_dict() if lay else None
            after = dict(before or M.Layer(name).to_dict(), color=color)
            ed.layer(name, before, after)
    return True


def layer_on_icon():
    """A layer's lit bulb: yellow, as AutoCAD's, in either theme."""
    from . import theme
    return theme.icon_named("lightbulb-on", "#f2b705")


def _swatch(color):
    pm = QPixmap(14, 14)
    pm.fill(QColor("#808080") if color in (None, M.ADAPTIVE) else QColor(color))
    return QIcon(pm)


def layer_places(project, name):
    """[(sheet, [ids of its objects on layer name])]: the sheets holding any, in the
    project's order, then the title block (Layers' Where used)."""
    out = []
    for s in project.sheets + [project.title_block]:
        ids = [e.id for e in s.entities.values() if e.layer == name]
        if ids:
            out.append((s, ids))
    return out


class LayersDialog(QDialog):
    """Add, rename, recolor, hide and lock layers (each change is one undoable step). With
    wires_only, the wire layers alone (New makes one), as a part of another window
    (embedded: Project properties' Wire layers); changed is called after every change."""
    COLS = ["Name", "Color", "Line type", "On", "Locked", "Print", "AWG", "Wire color",
            "Gauge shown", "Named by device"]
    GAUGES = ["22", "20", "18", "16", "14", "12", "10", "8", "6", "4", "3", "2", "1", "1/0",
              "2/0", "3/0", "4/0", "250 kcmil", "350 kcmil", "500 kcmil"]
    WIRE_COLORS = ["BLK", "WHT", "RED", "BLU", "GRN", "GRN/YEL", "BRN", "ORG", "YEL", "GRY",
                   "VIO", "PNK", "WHT/BLU", "BLU/WHT"]

    def __init__(self, parent, project, current, wires_only=False, embedded=False,
                 changed=None):
        super().__init__(parent)
        if embedded:
            self.setWindowFlags(Qt.Widget)
        self.project = project
        self.current = current
        self.wires_only = wires_only
        self.changed = changed
        self.setWindowTitle("Wire layers" if wires_only else "Layers")
        self.resize(600, 380)
        v = QVBoxLayout(self)
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        # (every column resized by dragging its divider, or double-clicking it to fit its
        # longest text, as in Excel; each fitted to its text when the window opens: the owner,
        # Dec 3 2026)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        # (several at once, Ctrl+click or Shift+click: Delete takes them all)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.cellDoubleClicked.connect(self._double)
        self.table.cellClicked.connect(self._clicked)
        v.addWidget(self.table)
        row = QHBoxLayout()
        buttons = [("New", self._new), ("Rename", self._rename), ("Color...", self._color),
                   ("Delete", self._delete), ("Select unused", self._select_unused),
                   ("Where used...", self._where_used),
                   ("Set current", self._set_current), ("Wire layers...", self._wire_layers),
                   ("Import...", self._import)]
        if wires_only:
            buttons = [(("Add preset..." if lab == "Wire layers..." else lab), slot)
                       for lab, slot in buttons if lab not in ("Set current", "Where used...")]
        self.goto = None        # (Where used: (sheet id, layer) to go to once it closes)
        for label, slot in buttons:
            b = QPushButton(label)
            b.setObjectName("layers_" + label.lower().replace(" ", "_").strip("."))
            b.clicked.connect(slot)
            row.addWidget(b)
        v.addLayout(row)
        note = QLabel("Click the bulb (On), the padlock (Locked), the printer (Print: off, "
                      "the layer is shown here but left out of a print and a PDF) or the Line "
                      "type (Continuous / Dashed: for its objects that are ByLayer) to switch "
                      "it. Double-click a "
                      "name to make it the "
                      "current layer (new objects go on it). Double-click AWG or Wire color to "
                      "give a wire layer its wire's gauge and color: its wires show them (a "
                      "color of two, BLU/WHT, draws them striped); click Gauge shown to show it beside "
                      "the layer's wires or not (control power, say). Wire layers adds the "
                      "480 V, 120 V, 24 VDC and Ethernet ones; Import takes layers from "
                      "another project or a template. "
                      "Select several (Ctrl or Shift) to delete them together; Select unused "
                      "picks the empty ones. Where used lists the sheets holding a layer's "
                      "objects: Go shows one with them selected.")
        if wires_only:
            note.setText("The layers wires go on. New makes one; Add preset adds the 480 V, "
                         "120 V, 24 VDC and Ethernet ones; Import takes the wire layers of "
                         "another project or a template. Double-click AWG or Wire color to "
                         "give a layer its wire's gauge and color (BLU/WHT draws them "
                         "striped); click the Line type (Dashed: field wiring, say), the bulb "
                         "(On), the padlock (Locked), the printer (Print), Gauge shown or Named "
                         "by device (Yes: its "
                         "wires numbered by the devices they connect, VFD201, as for Ethernet "
                         "cables) to switch it. Changes here are made at once (Undo takes them "
                         "back).")
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")
        v.addWidget(note)
        if not embedded:
            close = QDialogButtonBox(QDialogButtonBox.Close)
            close.rejected.connect(self.accept)
            v.addWidget(close)
        self._fill()
        self.table.resizeColumnsToContents()

    def _fill(self):
        from . import theme, wirelayers
        t = self.table
        names = (wirelayers.wire_layers(self.project) if self.wires_only
                 else wirelayers.names(self.project))
        t.setRowCount(len(names))
        for r, name in enumerate(names):
            lay = self.project.layers[name]
            it = QTableWidgetItem(("> " if name == self.current else "") + name)
            it.setData(Qt.UserRole, name)
            t.setItem(r, 0, it)
            c = QTableWidgetItem("by theme" if lay.color in (None, M.ADAPTIVE) else lay.color)
            c.setIcon(_swatch(lay.color))
            t.setItem(r, 1, c)
            # (its objects' line type when theirs is ByLayer, as AutoCAD's Linetype column)
            lt = QTableWidgetItem(lay.linetype.capitalize())
            lt.setToolTip("Click to switch Continuous / Dashed: the line type of its wires, "
                          "lines, polylines, arcs and circles that are ByLayer")
            t.setItem(r, 2, lt)
            # (a bulb, lit when the layer is on, and a padlock, as AutoCAD's layer list shows
            # them: the owner, Dec 2026, "on/off bulbs ... just the layer properties")
            on = QTableWidgetItem("Yes" if lay.visible else "No")
            on.setIcon(layer_on_icon() if lay.visible else theme.icon_named(
                "lightbulb-off-outline"))
            on.setToolTip("On: click to turn it off" if lay.visible else
                          "Off: click to turn it on")
            t.setItem(r, 3, on)
            locked = QTableWidgetItem("Yes" if lay.locked else "No")
            locked.setIcon(theme.icon_named("lock" if lay.locked else "lock-open-variant-outline"))
            locked.setToolTip("Locked: click to unlock it" if lay.locked else
                              "Unlocked: click to lock it")
            t.setItem(r, 4, locked)
            # (printed or not: off, shown and edited here but left out of a print and a PDF,
            # as AutoCAD's Plot; the owner, Dec 10 2026)
            pr = QTableWidgetItem("Yes" if lay.plot else "No")
            pr.setIcon(theme.icon_named("printer-outline" if lay.plot else
                                        "printer-off-outline"))
            pr.setToolTip("Printed: click to leave it out of prints and PDFs" if lay.plot else
                          "Not printed (shown on the screen only): click to print it")
            t.setItem(r, 5, pr)
            t.setItem(r, 6, QTableWidgetItem(lay.awg))
            t.setItem(r, 7, QTableWidgetItem(lay.wire_color))
            t.setItem(r, 8, QTableWidgetItem(("Yes" if lay.gauge_shown else "No")
                                             if (lay.awg or lay.wire_color) else ""))
            # (its wires numbered by the devices they connect: an Ethernet cable VFD201, or
            # VFD201 / VFD202 between two drives; wire layers only)
            dev = QTableWidgetItem(("Yes" if lay.tag_numbers else "No")
                                   if wirelayers.is_wire_layer(self.project, name) else "")
            dev.setToolTip("Click to switch: Yes numbers its wires by the tags of the devices "
                           "they connect (VFD201; VFD201 / VFD202 between two devices), not "
                           "by page")
            t.setItem(r, 9, dev)
        if self.changed is not None:
            self.changed()

    def _name(self):
        r = self.table.currentRow()
        if r < 0:
            return None
        return self.table.item(r, 0).data(Qt.UserRole)

    def _change(self, name, **kw):
        lay = self.project.layers[name]
        before = lay.to_dict()
        after = dict(before)
        after.update(kw)
        with self.project.edit("Layer") as ed:
            ed.layer(name, before, after)
        if name == self.current and after["name"] != name:
            self.current = after["name"]
        self._fill()

    def _clicked(self, r, c):
        from . import wirelayers
        name = self.table.item(r, 0).data(Qt.UserRole)
        lay = self.project.layers[name]
        col = self.COLS[c]
        if col == "Line type":
            self._change(name, linetype="continuous" if lay.linetype == "dashed" else "dashed")
        elif col == "On":
            self._change(name, visible=not lay.visible)
        elif col == "Locked":
            self._change(name, locked=not lay.locked)
        elif col == "Print":
            self._change(name, plot=not lay.plot)
        elif col == "Gauge shown" and (lay.awg or lay.wire_color):
            self._change(name, gauge_shown=not lay.gauge_shown)
        elif col == "Named by device" and wirelayers.is_wire_layer(self.project, name):
            self._change(name, tag_numbers=not lay.tag_numbers)

    def _double(self, r, c):
        if c == 0:
            self.current = self.table.item(r, 0).data(Qt.UserRole)
            self._fill()
        elif c == 1:
            self._color()
        elif self.COLS[c] in ("AWG", "Wire color"):
            self._wire(self.table.item(r, 0).data(Qt.UserRole), self.COLS[c] == "AWG")

    def _wire(self, name, gauge):
        """A wire layer's gauge (AWG) or insulation color: picked from the usual ones or
        typed; empty for none."""
        lay = self.project.layers[name]
        items = [""] + (self.GAUGES if gauge else self.WIRE_COLORS)
        cur = lay.awg if gauge else lay.wire_color
        if cur and cur not in items:
            items.insert(1, cur)
        from . import no_wheel
        got, ok = no_wheel.get_item(
            self, "Layers", "%s for the wires on %s:" % ("Gauge (AWG)" if gauge else
                                                      "Wire color", name),
            items, items.index(cur) if cur in items else 0, True)
        if ok:
            got = got.strip()
            if gauge and got.upper().endswith("AWG"):
                got = got[:-3].strip()
            self._change(name, **({"awg": got} if gauge else {"wire_color": got.upper()}))

    def _wire_layers(self):
        """The wire layer preset (as Format > Add wire layers)."""
        from . import wirelayers
        groups = wire_layers_question(self)
        if groups:
            with self.project.edit("Add wire layers") as ed:
                wirelayers.add_preset(ed, self.project, groups)
            self._fill()

    def _import(self):
        """Import...: layers of another project or a template (layer_import.py)."""
        import os
        # (starting in this project's folder: the one it's beside is the likely source)
        start = os.path.dirname(self.project.path) if self.project.path else ""
        path, _f = QFileDialog.getOpenFileName(
            self, "Import wire layers" if self.wires_only else "Import layers", start,
            "KanzonasCAD project (*.kzcad)")
        if path:
            self.import_from(path)

    def import_from(self, path, ask=None):
        """The layers of the project or template at path, those ticked in Import layers (ask:
        a stand-in for that window, given the rows, for the tests) added or updated in one
        edit. Returns (added, changed), or None (unreadable, nothing to import, cancelled)."""
        import os
        from . import layer_import
        try:
            layers = layer_import.read(path)
        except (OSError, ValueError) as ex:
            QMessageBox.warning(self, "Import layers", "Couldn't read %s:\n%s" % (path, ex))
            return None
        if self.wires_only:
            layers = {n: d for n, d in layers.items() if layer_import.is_wire(d)}
        if not layers:
            QMessageBox.information(self, "Import layers", "%s has no %slayers to import."
                                    % (os.path.basename(path),
                                       "wire " if self.wires_only else ""))
            return None
        rows = [(n, d, layer_import.status(self.project, n, d)) for n, d in layers.items()]
        names = (ask or import_layers_question)(self, os.path.basename(path), rows)
        if not names:
            return None
        with self.project.edit("Import layers") as ed:
            got = layer_import.apply(ed, self.project, layers, names)
        self._fill()
        return got

    def _set_current(self):
        n = self._name()
        if n:
            self.current = n
            self._fill()

    def _new(self):
        name, ok = QInputDialog.getText(self, "New layer", "Name:")
        name = name.strip()
        if not ok or not name:
            return
        if name in self.project.layers:
            QMessageBox.information(self, "Layers", "There is already a layer %s." % name)
            return
        with self.project.edit("New wire layer" if self.wires_only else "New layer") as ed:
            ed.layer(name, None, M.Layer(name, wire=self.wires_only).to_dict())
        self._fill()

    def _rename(self):
        n = self._name()
        if not n:
            return
        if n == "0":
            QMessageBox.information(self, "Layers", "Layer 0 can't be renamed.")
            return
        new, ok = QInputDialog.getText(self, "Rename layer", "New name:", text=n)
        new = new.strip()
        if not ok or not new or new == n:
            return
        if new in self.project.layers:
            QMessageBox.information(self, "Layers", "There is already a layer %s." % new)
            return
        with self.project.edit("Rename layer") as ed:
            lay = self.project.layers[n]
            before = lay.to_dict()
            after = dict(before, name=new)
            ed.layer(n, before, after)
            for s in self.project.sheets:
                for e in list(s.entities.values()):
                    if e.layer == n:
                        ed.change(s, e.copy(layer=new))
                if s.wire_layer == n:               # (its wires go on it still)
                    ed.sheet_meta(s, wire_layer=new)
            if self.project.settings.get("wire_layer") == n:
                ed.project_settings({"wire_layer": new})
        if self.current == n:
            self.current = new
        self._fill()

    def _color(self):
        n = self._name()
        if not n:
            return
        lay = self.project.layers[n]
        start = QColor("#000000" if lay.color in (None, M.ADAPTIVE) else lay.color)
        from . import no_wheel
        c = no_wheel.get_color(start, self, "Layer color")
        if c.isValid():
            self._change(n, color=c.name())

    def _selected(self):
        """The names of the selected rows, in the list's order."""
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if not rows and self.table.currentRow() >= 0:
            rows = [self.table.currentRow()]
        return [self.table.item(r, 0).data(Qt.UserRole) for r in rows]

    def _usage(self):
        """{layer: how many objects are on it}, on every sheet and in the title block."""
        out = {}
        for s in self.project.sheets + [self.project.title_block]:
            for e in s.entities.values():
                out[e.layer] = out.get(e.layer, 0) + 1
        return out

    def _where_used(self):
        """The sheets (and the title block) holding objects on the selected layer, with how
        many on each; Go (or a double-click) closes Layers and shows that sheet with them
        selected (main_window.layers_dialog)."""
        name = self._name()
        if name is None:
            QMessageBox.information(self, "Layers", "Select a layer first.")
            return
        places = layer_places(self.project, name)
        if not places:
            QMessageBox.information(self, "Layers", "Nothing is on %s." % name)
            return
        d = QDialog(self)
        d.setWindowTitle("Where %s is used" % name)
        v = QVBoxLayout(d)
        v.addWidget(QLabel("Objects on %s:" % name))
        lst = QListWidget()
        lst.setObjectName("where_used_list")
        for sheet, ids in places:
            if sheet is self.project.title_block:
                where = "Title block"
            else:
                where = ("Sheet %s  %s" % (self.project.sheet_number(sheet), sheet.title or "")
                         ).rstrip()
            it = QListWidgetItem("%s: %d object%s" % (where, len(ids),
                                                     "" if len(ids) == 1 else "s"))
            it.setData(Qt.UserRole, sheet.id)
            lst.addItem(it)
        lst.setCurrentRow(0)
        v.addWidget(lst)
        box = QDialogButtonBox(QDialogButtonBox.Cancel)
        go = box.addButton("Go", QDialogButtonBox.AcceptRole)
        go.setObjectName("where_used_go")
        box.accepted.connect(d.accept)
        box.rejected.connect(d.reject)
        lst.itemDoubleClicked.connect(lambda _it: d.accept())
        v.addWidget(box)
        d.resize(380, 260)
        if d.exec() and lst.currentItem() is not None:
            self.goto = (lst.currentItem().data(Qt.UserRole), name)
            self.accept()

    def _select_unused(self):
        used = self._usage()
        t = self.table
        t.clearSelection()
        t.setSelectionMode(QTableWidget.MultiSelection)     # (select adds, row by row)
        for r in range(t.rowCount()):
            name = t.item(r, 0).data(Qt.UserRole)
            if name != "0" and not used.get(name):
                t.selectRow(r)
        t.setSelectionMode(QTableWidget.ExtendedSelection)

    def _ask_in_use(self, in_use, used):
        """What to do with selected layers that hold objects: "delete" (with their objects),
        "keep" (only the empty ones go) or None (cancel)."""
        lines = "\n".join("  %s: %d object(s)" % (n, used[n]) for n in in_use[:12])
        if len(in_use) > 12:
            lines += "\n  ... and %d more" % (len(in_use) - 12)
        box = QMessageBox(QMessageBox.Question, "Delete layers",
                          "These layers hold objects:\n%s\n\nDelete them too, with "
                          "everything on them? (Undo brings them back.)" % lines, parent=self)
        delete = box.addButton("Delete them too", QMessageBox.DestructiveRole)
        keep = box.addButton("Keep them", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(keep)
        box.exec()
        got = box.clickedButton()
        return "delete" if got is delete else "keep" if got is keep else None

    def _delete(self):
        """Delete the selected layers: the empty ones; those holding objects (on any sheet
        or in the title block) only when you say so, and their objects with them. Layer 0
        stays. One undoable step."""
        names = [n for n in self._selected() if n and n in self.project.layers]
        if not names:
            return
        if "0" in names:
            names.remove("0")
            if not names:
                QMessageBox.information(self, "Layers", "Layer 0 can't be deleted.")
                return
        used = self._usage()
        in_use = [n for n in names if used.get(n)]
        if in_use:
            what = self._ask_in_use(in_use, used)
            if what is None:
                return
            if what == "keep":
                names = [n for n in names if not used.get(n)]
                in_use = []
                if not names:
                    return
        gone = set(names)
        with self.project.edit("Delete layer" if len(names) == 1 else "Delete layers") as ed:
            for s in self.project.sheets + [self.project.title_block]:
                for e in list(s.entities.values()):
                    if e.layer in gone:
                        ed.remove(s, e.id)
            for n in names:
                ed.layer(n, self.project.layers[n].to_dict(), None)
        if self.current in gone:
            self.current = "0"
        self._fill()


def drafting_settings(parent, view):
    dlg = QDialog(parent)
    dlg.setWindowTitle("Drafting settings")
    lay = QVBoxLayout(dlg)
    page, apply = drafting_page(view)
    lay.addWidget(page)
    lay.addWidget(_buttons(dlg))
    while True:
        if dlg.exec() != QDialog.Accepted:
            return False
        if apply(parent):
            return True


def drafting_page(view):
    """The drafting settings as a page (Drafting settings, and Options' Drafting tab):
    (widget, apply(parent)); apply puts them on the view, or says what's wrong and returns
    False."""
    page = QWidget()
    form = QFormLayout(page)
    snap = QDoubleSpinBox()
    snap.setDecimals(4)
    snap.setRange(0.001, 10)
    snap.setSuffix(" in")
    snap.setValue(view.snap_spacing)
    grid = QDoubleSpinBox()
    grid.setDecimals(4)
    grid.setRange(0.01, 10)
    grid.setSuffix(" in")
    grid.setValue(view.grid_spacing)
    cross = QSpinBox()
    cross.setRange(1, 100)
    cross.setSuffix(" % of the view")
    cross.setValue(int(view.crosshair_size))
    full = QCheckBox("Full-screen crosshair (lines across the whole view)")
    full.setChecked(view.crosshair_full)
    full.toggled.connect(lambda on: cross.setEnabled(not on))
    cross.setEnabled(not view.crosshair_full)
    inc = QComboBox()
    inc.setEditable(True)
    for a in ("90", "45", "30", "22.5", "18", "15", "10", "5"):
        inc.addItem(a)
    inc.setCurrentText(("%.4f" % view.polar_inc).rstrip("0").rstrip("."))
    extra = QLineEdit(", ".join(("%.4f" % a).rstrip("0").rstrip(".") for a in view.polar_extra))
    extra.setPlaceholderText("for example: 60, 120")
    form.addRow("Snap spacing", snap)
    form.addRow("Grid spacing (dots)", grid)
    form.addRow("Crosshair size", cross)
    form.addRow("", full)
    # object snaps, as AutoCAD's Drafting Settings: ticked ones run while Object snap (F3) is on
    from . import osnap as OS
    from PySide6.QtWidgets import QGridLayout, QGroupBox
    box = QGroupBox("Object snaps (F3 turns them all off and on)")
    grid_l = QGridLayout(box)
    checks = {}
    for i, (key, name, typed) in enumerate(OS.MODES):
        c = QCheckBox("%s  (%s)" % (name, typed))
        c.setChecked(key in view.osnap_modes)
        checks[key] = c
        grid_l.addWidget(c, i // 2, i % 2)
    row = len(OS.MODES) // 2 + 1
    all_b, none_b = QPushButton("Select all"), QPushButton("Clear all")
    all_b.clicked.connect(lambda: [c.setChecked(True) for c in checks.values()])
    none_b.clicked.connect(lambda: [c.setChecked(False) for c in checks.values()])
    grid_l.addWidget(all_b, row, 0)
    grid_l.addWidget(none_b, row, 1)
    form.addRow(box)
    form.addRow("Polar tracking: every (degrees)", inc)
    form.addRow("Polar tracking: also these angles", extra)
    note = QLabel("Polar tracking (F10, POLAR) locks the cursor to every multiple of the first "
                  "angle (90 gives 0, 90, 180, 270; 30 gives 0, 30, 60, 90...) and to the "
                  "extra angles. Ortho and Polar tracking can't be on together.")
    note.setWordWrap(True)
    note.setStyleSheet("color: gray;")
    form.addRow(note)

    def apply(parent):
        try:
            step = float(inc.currentText().strip() or "0")
            angles = [float(t) for t in extra.text().replace(";", ",").split(",") if t.strip()]
            if not 0 < step <= 360:
                raise ValueError("the angle must be more than 0 and up to 360")
        except ValueError as ex:
            QMessageBox.warning(parent, "Drafting settings",
                                "Polar tracking angles: %s.\nType numbers in degrees, the extra "
                                "ones separated by commas." % ex)
            return False
        view.snap_spacing = snap.value()
        view.grid_spacing = grid.value()
        view.polar_inc = step
        view.polar_extra = angles
        view.crosshair_size = cross.value()
        view.crosshair_full = full.isChecked()
        view.osnap_modes = {k for k, c in checks.items() if c.isChecked()}
        view.update()
        return True
    return page, apply


def mtext_text(parent, text=""):
    """A box to type several lines of text in (MTEXT). The text, or None when cancelled or
    empty."""
    from PySide6.QtWidgets import QPlainTextEdit
    dlg = QDialog(parent)
    dlg.setWindowTitle("Multiline text")
    v = QVBoxLayout(dlg)
    box = QPlainTextEdit(text)
    box.setTabChangesFocus(True)
    box.setMinimumSize(420, 160)
    v.addWidget(box)
    v.addWidget(_buttons(dlg))
    box.setFocus()
    if dlg.exec() != QDialog.Accepted:
        return None
    t = box.toPlainText().rstrip()
    return t or None


def mtext_dialog(parent, ent):
    """A multiline text's text, height, wrap width and attachment. The changed MText, or
    None."""
    from PySide6.QtWidgets import QPlainTextEdit
    dlg = QDialog(parent)
    dlg.setWindowTitle("Edit multiline text")
    form = QFormLayout(dlg)
    box = QPlainTextEdit(ent.text)
    box.setTabChangesFocus(True)
    box.setMinimumHeight(120)
    height = QDoubleSpinBox()
    height.setDecimals(4)
    height.setRange(0.001, 100)
    height.setSuffix(" in")
    height.setValue(ent.height)
    width = QDoubleSpinBox()
    width.setDecimals(3)
    width.setRange(0, 1000)
    width.setSuffix(" in")
    width.setSpecialValueText("No wrapping")
    width.setValue(ent.width)
    attach = QComboBox()
    names = {"TL": "Top left", "TC": "Top center", "TR": "Top right", "ML": "Middle left",
             "MC": "Middle center", "MR": "Middle right", "BL": "Bottom left",
             "BC": "Bottom center", "BR": "Bottom right"}
    for code in M.MTEXT_ATTACH:
        attach.addItem(names[code], code)
    attach.setCurrentIndex(attach.findData(ent.attach))
    form.addRow("Text", box)
    form.addRow("Height", height)
    form.addRow("Wrap width", width)
    form.addRow("Attached at", attach)
    form.addRow(_buttons(dlg))
    if dlg.exec() != QDialog.Accepted or not box.toPlainText().strip():
        return None
    new = ent.copy(text=box.toPlainText().rstrip(), height=height.value(), width=width.value(),
                   attach=attach.currentData())
    return None if new.to_dict() == ent.to_dict() else new


def leader_dialog(parent, ent):
    """A leader's note (several lines) or balloon number, its text height, the width its note
    wraps to and how its lines are justified. Returns the changed Leader, or None."""
    from PySide6.QtWidgets import QPlainTextEdit, QRadioButton
    dlg = QDialog(parent)
    dlg.setWindowTitle("Edit leader")
    form = QFormLayout(dlg)
    note = QRadioButton("Note")
    balloon = QRadioButton("Balloon (item number)")
    (balloon if ent.balloon else note).setChecked(True)
    row = QHBoxLayout()
    row.addWidget(note)
    row.addWidget(balloon)
    text = QPlainTextEdit(ent.text)
    text.setTabChangesFocus(True)
    text.setMinimumHeight(80)
    height = QDoubleSpinBox()
    height.setDecimals(4)
    height.setRange(0.001, 100)
    height.setSuffix(" in")
    height.setValue(ent.height)
    form.addRow("Shows", row)
    form.addRow("Text", text)
    form.addRow(_gray("A note can have several lines; a balloon shows its first line (the "
                      "item number)."))
    form.addRow("Height", height)
    # (its note wrapped word by word at a width, and its lines justified in it; the owner,
    # Dec 13 2026: "Width plus justify, plus wrapping of the words to the next line")
    width = QDoubleSpinBox()
    width.setDecimals(4)
    width.setRange(0.0, 10000)
    width.setSuffix(" in")
    width.setSpecialValueText("No wrapping")
    width.setValue(ent.width)
    just = QComboBox()
    for label, key in (("Toward the leader", ""), ("Left", "left"), ("Center", "center"),
                       ("Right", "right")):
        just.addItem(label, key)
    just.setCurrentIndex(max(0, just.findData(ent.just)))
    form.addRow("Wrap width", width)
    form.addRow(_gray("Words wrap to the next line at this width (No wrapping: only where "
                      "you press Enter). Its grip past the note's end drags it."))
    form.addRow("Justify", just)
    form.addRow(_buttons(dlg))
    if dlg.exec() != QDialog.Accepted:
        return None
    t = text.toPlainText().rstrip()
    if balloon.isChecked():
        t = t.splitlines()[0].strip() if t.strip() else ""
    new = ent.copy(text=t, balloon=balloon.isChecked(), height=height.value(),
                   width=width.value(), just=just.currentData())
    return None if new.to_dict() == ent.to_dict() else new


def edit_text_dialog(parent, ent):
    """A text's wording, height, angle and justification. Returns the changed Text, or None."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Edit text")
    form = QFormLayout(dlg)
    text = QLineEdit(ent.text)
    text.selectAll()
    height = QDoubleSpinBox()
    height.setDecimals(4)
    height.setRange(0.001, 100)
    height.setSuffix(" in")
    height.setValue(ent.height)
    angle = QDoubleSpinBox()
    angle.setDecimals(2)
    angle.setRange(-360, 360)
    angle.setSuffix(" \u00b0")
    angle.setValue(ent.angle)
    just = QComboBox()
    names = {"L": "Left (baseline)", "C": "Center (baseline)", "R": "Right (baseline)",
             "TL": "Top left", "TC": "Top center", "TR": "Top right",
             "ML": "Middle left", "MC": "Middle center", "MR": "Middle right",
             "BL": "Bottom left", "BC": "Bottom center", "BR": "Bottom right"}
    for code in ("TL", "TC", "TR", "ML", "MC", "MR", "BL", "BC", "BR", "L", "C", "R"):
        just.addItem("%s  (%s)" % (names[code], code), code)
    just.setCurrentIndex(just.findData(M.justify_code(ent.align, ent.valign)))
    keep = QCheckBox("Keep the text where it is on the drawing")
    keep.setChecked(False)              # (the owner, 0.16.8: not ticked to start with)
    keep.setToolTip("Changing the justification moves the insertion point instead of the text")
    form.addRow("Text", text)
    form.addRow("Height", height)
    form.addRow("Angle", angle)
    form.addRow("Justification", just)
    form.addRow("", keep)
    form.addRow(_buttons(dlg))
    if dlg.exec() != QDialog.Accepted or not text.text().strip():
        return None
    align, valign = M.JUSTIFY[just.currentData()]
    new = ent.copy(text=text.text(), height=height.value(), angle=angle.value() % 360.0,
                   align=align, valign=valign)
    if keep.isChecked() and (align, valign) != (ent.align, ent.valign):
        # move the insertion point by the change of offset, so the text's box stays put
        same = new.copy(align=ent.align, valign=ent.valign)
        (ox, oy), (nx, ny) = same.offset(), new.offset()
        dx, dy = ox - nx, oy - ny
        a = math.radians(new.angle)
        new = new.copy(pos=[ent.pos[0] + dx * math.cos(a) - dy * math.sin(a),
                            ent.pos[1] + dx * math.sin(a) + dy * math.cos(a)])
    if new.to_dict() == ent.to_dict():
        return None
    return new


class RunPropertiesDialog(QDialog):
    """A DIN rail's or wire duct's properties: its profile (rail) or its width and depth (duct:
    the width is drawn, the depth isn't but goes on the materials list and the bill of
    materials), its length, its part and the stock length it is bought in. With other pieces
    of the same kind selected, all of them can take the size and part (each keeps its
    length). Up to 0.15.8 a duct's size was one box to type "2 x 3" into, easy to miss."""

    def __init__(self, parent, project, e, others=()):
        super().__init__(parent)
        self.project, self.e = project, e
        self.others = [o for o in others if type(o) is type(e) and o.id != e.id]
        self.rail = isinstance(e, M.Rail)
        self.setWindowTitle(e.name())
        form = QFormLayout(self)
        if self.rail:
            self.profile = QComboBox()
            for key, (name, _w, _d) in M.RAIL_PROFILES.items():
                self.profile.addItem(name, key)
            self.profile.setCurrentIndex(max(self.profile.findData(e.size), 0))
            form.addRow("Profile", self.profile)
        else:
            self.width = self._inches(e.width, "width")
            self.depth = self._inches(e.depth, "depth")
            self.width.setToolTip("Across the duct, as drawn")
            self.depth.setToolTip("How deep the duct is: not drawn (a plan view), but it goes on "
                                  "the materials list and the bill of materials")
            self.standard = QComboBox()
            self.standard.setObjectName("standard")
            self.standard.addItem("Pick a standard size...", -1)
            for i, (w, d) in enumerate(M.DUCT_SIZES):
                self.standard.addItem(M.size_text(w, d) + " in", i)
            self.standard.activated.connect(self._pick_standard)
            form.addRow("Standard size", self.standard)
            form.addRow("Width", self.width)
            form.addRow("Depth", self.depth)
        self.length = QDoubleSpinBox()
        self.length.setObjectName("length")
        self.length.setDecimals(3)
        self.length.setRange(0.01, 10000)
        self.length.setSuffix(" in")
        self.length.setValue(e.length())
        form.addRow("Length (from its start)", self.length)
        self.edits = {}
        for k, label in (("MFR", "Manufacturer"), ("CAT", "Catalog number"),
                         ("DESC", "Description")):
            self.edits[k] = QLineEdit(e.attrs.get(k, ""))
            self.edits[k].setObjectName(k)
            form.addRow(label, self.edits[k])
        self.stock = QDoubleSpinBox()
        self.stock.setObjectName("stock")
        self.stock.setDecimals(3)
        self.stock.setRange(0, 10000)
        self.stock.setSuffix(" in")
        self.stock.setSpecialValueText("the project's (%s)" % M.fmt_inches(
            float(project.settings.get("rail_stock" if self.rail else "duct_stock", 0))))
        self.stock.setValue(e.stock)
        form.addRow("Bought in lengths of", self.stock)
        self.behind = None
        if self.rail:
            from . import railhide
            self.behind = QCheckBox("Hidden behind parts")
            self.behind.setObjectName("hide")
            self.behind.setToolTip("Draw the rail only where no footprint covers it (a footprint's "
                                 "pieces on layers that print: an Airgaps layer whose Print "
                                 "is off doesn't hide it)")
            self.behind.setChecked(railhide.hides(e))
            form.addRow(self.behind)
        self.all = None
        if self.others:
            what = "DIN rails" if self.rail else "wire ducts"
            self.all = QCheckBox("Also the other %d selected %s (each keeps its length)"
                                 % (len(self.others), what))
            self.all.setObjectName("all")
            self.all.setChecked(True)
            form.addRow(self.all)
        form.addRow(_buttons(self))

    def _inches(self, value, name):
        b = QDoubleSpinBox()
        b.setObjectName(name)
        b.setDecimals(3)
        b.setRange(0.1, 48)
        b.setSingleStep(0.25)
        b.setSuffix(" in")
        b.setValue(value)
        return b

    def _pick_standard(self, i):
        k = self.standard.itemData(i)
        if k is not None and k >= 0:
            w, d = M.DUCT_SIZES[k]
            self.width.setValue(w)
            self.depth.setValue(d)

    def changed(self):
        """The changed copies (this piece, and the other selected ones when ticked)."""
        if self.rail:
            key = self.profile.currentData()
            _n, w, d = M.RAIL_PROFILES[key]
        else:
            key, w, d = "", self.width.value(), self.depth.value()
        typed = {k: x.text().strip() for k, x in self.edits.items()}

        def kept(e):
            # (its other attributes kept, the mask among them: HATCH, Panel settings; only
            # what this window shows changed. The owner, 0.18.2: "When I edit wire duct
            # dimensions, and I have selected a mask for the project, the mask goes away")
            a = {k: v for k, v in e.attrs.items() if k not in typed}
            a.update({k: v for k, v in typed.items() if v})
            if self.behind is not None:
                a.pop("HIDE", None)
                if self.behind.isChecked():
                    a["HIDE"] = "1"
            return a
        out = []
        new = self.e.copy(size=key, width=w, depth=d, attrs=kept(self.e),
                          stock=self.stock.value())
        if abs(self.length.value() - self.e.length()) > 1e-9:
            new = new.with_length(self.length.value())
        if new.to_dict() != self.e.to_dict():
            out.append(new)
        if self.all is not None and self.all.isChecked():
            for o in self.others:
                c = o.copy(size=key, width=w, depth=d, attrs=kept(o),
                           stock=self.stock.value())
                if c.to_dict() != o.to_dict():
                    out.append(c)
        return out


class JumperPropertiesDialog(QDialog):
    """A jumper's properties (0.37): its poles, pitch and width, and its part. With other
    jumpers selected, all of them can take the same (each keeps its start and direction)."""

    def __init__(self, parent, project, e, others=()):
        super().__init__(parent)
        self.project, self.e = project, e
        self.others = [o for o in others if isinstance(o, M.Jumper) and o.id != e.id]
        self.setWindowTitle(e.name())
        form = QFormLayout(self)
        self.poles = QSpinBox()
        self.poles.setObjectName("poles")
        self.poles.setRange(1, 200)
        self.poles.setValue(e.poles())
        form.addRow("Poles", self.poles)
        self.pitch = QLineEdit(M.fmt_inches(e.pitch))
        self.pitch.setObjectName("pitch")
        self.pitch.setToolTip("From one pole's center to the next: inches, or millimeters "
                              "typed with mm (5.2mm)")
        form.addRow("Pitch", self.pitch)
        self.width = QLineEdit(M.fmt_inches(e.width))
        self.width.setObjectName("width")
        self.width.setToolTip("Across the bar, as drawn: inches, or millimeters typed with mm")
        form.addRow("Width", self.width)
        self.edits = {}
        for k, label in (("MFR", "Manufacturer"), ("CAT", "Catalog number"),
                         ("DESC", "Description")):
            self.edits[k] = QLineEdit(e.attrs.get(k, ""))
            self.edits[k].setObjectName(k)
            form.addRow(label, self.edits[k])
        self.all = None
        if self.others:
            self.all = QCheckBox("Also the other %d selected jumpers" % len(self.others))
            self.all.setObjectName("all")
            self.all.setChecked(True)
            form.addRow(self.all)
        form.addRow(_buttons(self))

    def _inches(self, box, was):
        from .commands import parse_number
        v = parse_number(box.text().strip().replace('"', "").lower())
        return v if v is not None and v > 0 else was

    def changed(self):
        """The changed copies (this jumper, and the other selected ones when ticked)."""
        pitch = self._inches(self.pitch, self.e.pitch)
        width = self._inches(self.width, self.e.width)
        typed = {k: x.text().strip() for k, x in self.edits.items()}

        def made(o):
            a = {k: v for k, v in o.attrs.items() if k not in typed}
            a.update({k: v for k, v in typed.items() if v})
            return o.copy(width=width, attrs=a).with_poles(self.poles.value(), pitch)
        out = []
        for o in [self.e] + (self.others if self.all is not None and self.all.isChecked()
                             else []):
            new = made(o)
            if new.to_dict() != o.to_dict():
                out.append(new)
        return out


def run_properties(parent, project, e, others=()):
    """A DIN rail's, wire duct's or jumper's properties (RunPropertiesDialog,
    JumperPropertiesDialog). Returns the changed
    copies ([] when nothing changed), or None when cancelled."""
    dlg = (JumperPropertiesDialog if isinstance(e, M.Jumper) else RunPropertiesDialog)(
        parent, project, e, others)
    if dlg.exec() != QDialog.Accepted:
        return None
    return dlg.changed()


def report_dialog(parent, title, head, rows, folder, filename, empty_text, note):
    """A report as a table (reports.py: wire list, terminal strip list) with Save as CSV."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.resize(980, 460)
    lay = QVBoxLayout(dlg)
    t = QTableWidget(len(rows), len(head))
    t.setObjectName("report_table")
    t.setHorizontalHeaderLabels(head)
    t.verticalHeader().setVisible(False)
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            it = QTableWidgetItem(cell)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            t.setItem(i, j, it)
    t.resizeColumnsToContents()
    lay.addWidget(t, 1)
    widen_for_table(dlg, t)
    if not rows:
        lay.addWidget(QLabel(empty_text))
    lay.addWidget(_gray(note))
    box = QDialogButtonBox(QDialogButtonBox.Close)
    save = box.addButton("Save as CSV or Excel...", QDialogButtonBox.ActionRole)
    save.setEnabled(bool(rows))
    box.rejected.connect(dlg.reject)

    def do_save():
        from PySide6.QtWidgets import QFileDialog
        import os
        from . import reports
        path, _f = QFileDialog.getSaveFileName(dlg, "Save %s" % title.lower(),
                                               os.path.join(folder, filename),
                                               reports.SAVE_TYPES)
        if not path:
            return
        try:
            n = reports.write_csv(path, head, rows, title)
        except OSError as ex:
            write_failed(dlg, title, path, ex)
            return
        QMessageBox.information(dlg, title, "Saved %d line(s) to %s." % (n, path))
    save.clicked.connect(do_save)
    lay.addWidget(box)
    dlg.exec()


class _GoTable(QTableWidget):
    """A table whose rows Enter (or a double-click) asks to go to."""

    def __init__(self, rows, cols, go):
        super().__init__(rows, cols)
        self.go = go
        self.itemDoubleClicked.connect(lambda it: go(it.row()))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.currentRow() >= 0:
            self.go(self.currentRow())
            e.accept()
            return
        super().keyPressEvent(e)


class MissingFootprintsDialog(QDialog):
    """Devices without a footprint (missing_fp.py; the status bar's count opens it): one row a
    device, in page order; double-click a row, or Enter on it, to go there (its sheet shown,
    it selected and centered); Save as CSV or Excel. It stays open while you work, and
    follows the project's changes."""
    goRequested = Signal(int, int)          # sheet id, entity id

    def __init__(self, parent):
        from . import missing_fp
        super().__init__(parent)
        self.setWindowTitle("Devices without a footprint")
        self.setObjectName("missing_fp_dialog")
        self.resize(820, 420)
        self.widened = False
        self.project = None
        self.folder = ""
        self.targets = []
        lay = QVBoxLayout(self)
        self.count = QLabel()
        self.count.setObjectName("missing_fp_header")
        lay.addWidget(self.count)
        self.table = _GoTable(0, len(missing_fp.HEAD), self._go)
        self.table.setObjectName("missing_fp_table")
        self.table.setHorizontalHeaderLabels(missing_fp.HEAD)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lay.addWidget(self.table, 1)
        lay.addWidget(_gray(
            "A device needs a footprint when it is a schematic symbol with a tag of its own (a "
            "coil, an operator, a breaker...): contacts take their device's, and off-sheet "
            "arrows and the like none. It has one when a footprint on a panel sheet is linked "
            "to it (placed for it, or with its tag). Left out: devices in the field (a Location "
            "called FIELD, or one no panel sheet has) and those ticked No footprint needed. "
            "Project properties, Panel, turns the orange marks on the drawing off."))
        box = QDialogButtonBox(QDialogButtonBox.Close)
        self.save = box.addButton("Save as CSV or Excel...", QDialogButtonBox.ActionRole)
        self.save.clicked.connect(self._save)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def fill(self):
        """The rows from the project as it is now (the check is kept until it changes)."""
        from . import missing_fp
        got = missing_fp.find(self.project)
        rows = missing_fp.rows(self.project)
        self.targets = [(s.id, e.id) for s, e in got.missing]
        t = self.table
        t.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, cell in enumerate(row):
                t.setItem(i, j, QTableWidgetItem(cell))
        t.resizeColumnsToContents()
        if rows and not self.widened:
            # (once, at its first rows: made narrower by hand, it stays so as it follows the
            # project's changes)
            self.widened = True
            widen_for_table(self, t)
        self.count.setText(missing_fp.describe(len(rows)).capitalize() if rows else
                           "Every device has a footprint.")
        self.save.setEnabled(bool(rows))
        if rows and t.currentRow() < 0:
            t.setCurrentCell(0, 0)

    def _go(self, row):
        if 0 <= row < len(self.targets):
            self.goRequested.emit(*self.targets[row])

    def _save(self):
        from PySide6.QtWidgets import QFileDialog
        import os
        from . import missing_fp, reports
        path, _f = QFileDialog.getSaveFileName(self, "Save devices without a footprint",
                                               os.path.join(self.folder,
                                                            "devices without a footprint.csv"),
                                               reports.SAVE_TYPES)
        if not path:
            return
        head, rows = missing_fp.table(self.project)
        try:
            n = reports.write_csv(path, head, rows, "Devices without a footprint")
        except OSError as ex:
            write_failed(self, self.windowTitle(), path, ex)
            return
        QMessageBox.information(self, self.windowTitle(), "Saved %d line(s) to %s." % (n, path))


def bom_dialog(parent, project, folder):
    """The bill of materials (bom.py): one line per part (manufacturer and catalog number)
    with how many, description, tags and sheets, rail and duct as stock lengths; Save as
    CSV..."""
    from . import bom
    dlg = QDialog(parent)
    dlg.setWindowTitle("Bill of materials")
    dlg.resize(980, 460)
    lay = QVBoxLayout(dlg)
    loose = QCheckBox("Include parts without a catalog number (listed by their block)")
    loose.setChecked(True)
    lay.addWidget(loose)
    t = QTableWidget(0, len(bom.HEAD))
    t.setObjectName("bom_table")
    t.setHorizontalHeaderLabels(bom.HEAD)
    t.verticalHeader().setVisible(False)
    lay.addWidget(t, 1)
    empty = QLabel("No parts in this project yet: place symbols and footprints and give them "
                   "their manufacturer and catalog number (double-click one).")
    lay.addWidget(empty)

    def fill():
        _head, body = bom.table(project, loose.isChecked())
        t.setRowCount(len(body))
        for i, row in enumerate(body):
            for j, cell in enumerate(row):
                it = QTableWidgetItem(cell)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                t.setItem(i, j, it)
        t.resizeColumnsToContents()
        empty.setVisible(not body)
        save.setEnabled(bool(body))
    lay.addWidget(_gray("A device and its panel footprint share a tag: one part. Contacts with "
                        "no catalog number of their own are their device's. Rail and duct: "
                        "the stock lengths to buy (Panel "
                        "materials has their cuts). Item numbers follow this list: a leader's "
                        "balloon (LE, B) can show them."))
    box = QDialogButtonBox(QDialogButtonBox.Close)
    save = box.addButton("Save as CSV or Excel...", QDialogButtonBox.ActionRole)
    box.rejected.connect(dlg.reject)

    def do_save():
        from PySide6.QtWidgets import QFileDialog
        import os
        from . import reports
        path, _f = QFileDialog.getSaveFileName(dlg, "Save bill of materials",
                                               os.path.join(folder, "bill of materials.csv"),
                                               reports.SAVE_TYPES)
        if not path:
            return
        try:
            n = bom.write_csv(project, path, loose.isChecked())
        except OSError as ex:
            write_failed(dlg, "Bill of materials", path, ex)
            return
        QMessageBox.information(dlg, "Bill of materials", "Saved %d line(s) to %s." % (n, path))
    save.clicked.connect(do_save)
    loose.toggled.connect(lambda _on: fill())
    lay.addWidget(box)
    fill()
    widen_for_table(dlg, t)
    dlg.exec()


def materials_dialog(parent, project, folder):
    """The project's DIN rail and wire duct: per size and part, pieces, cut lengths, total,
    stock pieces; Save as CSV..."""
    from . import materials
    head, body = materials.table(project)
    dlg = QDialog(parent)
    dlg.setWindowTitle("Panel materials")
    dlg.resize(900, 360)
    lay = QVBoxLayout(dlg)
    if not body:
        lay.addWidget(QLabel("No DIN rail or wire duct in this project yet (Panel tab: DIN rail, "
                             "Wire duct)."))
    t = QTableWidget(len(body), len(head))
    t.setHorizontalHeaderLabels(head)
    for i, row in enumerate(body):
        for j, cell in enumerate(row):
            it = QTableWidgetItem(cell)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            t.setItem(i, j, it)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.resizeColumnsToContents()
    lay.addWidget(t, 1)
    widen_for_table(dlg, t)
    lay.addWidget(_gray("Stock pieces: the cut lengths packed into the stock lengths, longest "
                        "first (saw cuts take no width). Set a piece's stock length, part and "
                        "size by double-clicking it; the project's stock lengths are in Project "
                        "properties, Panel."))
    box = QDialogButtonBox(QDialogButtonBox.Close)
    save = box.addButton("Save as CSV or Excel...", QDialogButtonBox.ActionRole)
    save.setEnabled(bool(body))
    box.rejected.connect(dlg.reject)

    def do_save():
        from PySide6.QtWidgets import QFileDialog
        import os
        from . import reports
        path, _f = QFileDialog.getSaveFileName(dlg, "Save panel materials",
                                               os.path.join(folder, "panel materials.csv"),
                                               reports.SAVE_TYPES)
        if not path:
            return
        try:
            n = materials.write_csv(project, path)
        except OSError as ex:
            write_failed(dlg, "Panel materials", path, ex)
            return
        QMessageBox.information(dlg, "Panel materials", "Saved %d row(s) to %s." % (n, path))
    save.clicked.connect(do_save)
    lay.addWidget(box)
    dlg.exec()


def options_dialog(parent, cur, view, tab=None):
    """Edit > Options...: General (look, updates), Files (library, template, backups,
    autosave) and Drafting (as Drafting settings). cur: the current values; view: the
    drawing whose drafting settings the Drafting tab shows (None: no tab). Returns the new
    values (with "drafting": True when that tab was applied), or None when cancelled."""
    from PySide6.QtWidgets import QFileDialog
    dlg = QDialog(parent)
    dlg.setWindowTitle("Options")
    lay = QVBoxLayout(dlg)
    tabs = QTabWidget()
    tabs.setObjectName("options_tabs")
    lay.addWidget(tabs)

    # General
    page = QWidget()
    form = QFormLayout(page)
    theme = QComboBox()
    theme.setObjectName("theme")
    for key, label in (("light", "Light"), ("dark", "Dark"), ("system", "Same as system")):
        theme.addItem(label, key)
    theme.setCurrentIndex(max(theme.findData(cur["theme"]), 0))
    form.addRow("Theme", theme)
    black = QCheckBox("Black drawing area (as AutoCAD; PDFs print black on white unless "
                      "exported in color)")
    black.setChecked(bool(cur["black"]))
    form.addRow("", black)
    upd = QCheckBox("Check for updates automatically (once a day)")
    upd.setChecked(bool(cur["update_check"]))
    form.addRow("", upd)
    reopen = QCheckBox("Open the files that were open when KanzonasCAD last closed")
    reopen.setChecked(bool(cur.get("reopen", False)))
    form.addRow("", reopen)
    dxf_blocks = QCheckBox("Export DXF with symbols and footprints as blocks (with attributes)")
    dxf_blocks.setObjectName("dxf_blocks")
    dxf_blocks.setChecked(bool(cur.get("dxf_blocks", True)))
    dxf_blocks.setToolTip("On: each symbol and footprint goes out as an AutoCAD block with its "
                          "tag, description, maker and catalog number as attributes. Off: as "
                          "plain lines and texts, as before version 0.20")
    form.addRow("", dxf_blocks)
    # (the same setting as the Export to PDF window's Save as type: its last pick, 0.26)
    pdf_colors = QCheckBox("Export to PDF in the layers' colors (off: black and white; the "
                           "Export to PDF window picks it too)")
    pdf_colors.setObjectName("pdf_colors")
    pdf_colors.setChecked(bool(cur.get("pdf_colors", False)))
    form.addRow("", pdf_colors)
    tabs.addTab(page, "General")

    # Files
    page = QWidget()
    form = QFormLayout(page)
    lib = QLineEdit(cur["library_folder"])
    lib.setObjectName("library_folder")
    lib_b = QPushButton("Browse...")

    def pick_lib():
        f = QFileDialog.getExistingDirectory(dlg, "Library folder", lib.text())
        if f:
            lib.setText(f)
    lib_b.clicked.connect(pick_lib)
    row = QHBoxLayout()
    row.addWidget(lib)
    row.addWidget(lib_b)
    form.addRow("Library folder", row)
    tpl = QLineEdit(cur["template_path"])
    tpl.setObjectName("template_path")
    tpl.setPlaceholderText("Built-in settings (no template)")
    tpl_b = QPushButton("Browse...")
    tpl_none = QPushButton("Built-in")
    tpl_none.setToolTip("Start new projects from KanzonasCAD's own settings")

    def pick_tpl():
        from .templates import folder
        import os
        start = tpl.text() or folder(lib.text())
        if not os.path.exists(start):
            start = lib.text()
        f, _flt = QFileDialog.getOpenFileName(dlg, "Template for new projects", start,
                                              "KanzonasCAD project (*.kzcad)")
        if f:
            tpl.setText(f)
    tpl_b.clicked.connect(pick_tpl)
    tpl_none.clicked.connect(lambda: tpl.setText(""))
    row = QHBoxLayout()
    row.addWidget(tpl)
    row.addWidget(tpl_b)
    row.addWidget(tpl_none)
    form.addRow("Template for new projects", row)
    note = QLabel("A template is an ordinary project: a new one starts with its settings, "
                  "layers, title block, field values and sheets. File > Save as template... "
                  "makes one.")
    note.setWordWrap(True)
    note.setStyleSheet("color: gray;")
    form.addRow(note)
    keep = QSpinBox()
    keep.setObjectName("backups_keep")
    keep.setRange(0, 100)
    keep.setValue(int(cur["backups_keep"]))
    keep.setSpecialValueText("None")
    form.addRow("Backups kept of each project", keep)
    auto = QSpinBox()
    auto.setObjectName("autosave_minutes")
    auto.setRange(0, 120)
    auto.setSuffix(" minutes")
    auto.setSpecialValueText("Off")
    auto.setValue(int(cur["autosave_minutes"]))
    form.addRow("Autosave unsaved work every", auto)
    tabs.addTab(page, "Files")

    # Drafting
    apply_drafting = None
    if view is not None:
        page, apply_drafting = drafting_page(view)
        tabs.addTab(page, "Drafting")
    if tab is not None:
        for i in range(tabs.count()):
            if tabs.tabText(i) == tab:
                tabs.setCurrentIndex(i)
    lay.addWidget(_buttons(dlg))
    import os
    while True:
        if dlg.exec() != QDialog.Accepted:
            return None
        folder = lib.text().strip()
        if folder and not os.path.isdir(folder):
            QMessageBox.warning(parent, "Options", "The library folder %s doesn't exist." % folder)
            continue
        path = tpl.text().strip()
        if path and not os.path.isfile(path):
            QMessageBox.warning(parent, "Options", "The template %s doesn't exist." % path)
            continue
        if apply_drafting is not None and not apply_drafting(parent):
            continue
        return {"theme": theme.currentData(), "black": black.isChecked(),
                "update_check": upd.isChecked(), "reopen": reopen.isChecked(),
                "library_folder": folder,
                "template_path": path, "backups_keep": keep.value(),
                "autosave_minutes": auto.value(), "drafting": apply_drafting is not None,
                "dxf_blocks": dxf_blocks.isChecked(), "pdf_colors": pdf_colors.isChecked()}


def cables_dialog(parent, project, folder):
    """Cables between locations (pull.py): the runs between locations, each with its cable's tag
    and type, how its conductors are marked, and per conductor its color or marking and where
    it lands in each location; Save as CSV... and Save as PDF... (a page per run). What's typed
    is kept with the project in one undoable step (OK). True when changed."""
    from . import pull
    from PySide6.QtWidgets import QSplitter
    rs, unplaced = pull.runs(project)
    cables = {r["key"]: pull.cable(project, r["key"]) for r in rs}
    dlg = QDialog(parent)
    dlg.setWindowTitle("Cables between locations")
    dlg.resize(1100, 560)
    lay = QVBoxLayout(dlg)
    if not rs:
        lay.addWidget(QLabel(
            "No wire lands in two locations yet. Give each sheet its location (Sheet properties: "
            "MCP, JB-1, FIELD...), or a device that is somewhere else its own (double-click it: "
            "Location). Wires that land on devices in two locations (through off-sheet "
            "connectors too) are listed here, run by run."))
    split = QSplitter()
    lst = QListWidget()
    lst.setObjectName("runs")
    for r in rs:
        it = QListWidgetItem("%s  (%d)" % (r["name"], len(r["conductors"])))
        it.setData(Qt.UserRole, r["key"])
        lst.addItem(it)
    split.addWidget(lst)
    right = QWidget()
    rv = QVBoxLayout(right)
    form = QFormLayout()
    tag = QLineEdit()
    tag.setObjectName("cable_tag")
    tag.setPlaceholderText("W101")
    ctype = QLineEdit()
    ctype.setObjectName("cable_type")
    ctype.setPlaceholderText("12C #14 TC, or loose #14 THHN in 1\" conduit")
    mark = QComboBox()
    mark.setObjectName("marking")
    for k, label in pull.MARKINGS.items():
        mark.addItem(label, k)
    form.addRow("Cable", tag)
    form.addRow("Type", ctype)
    form.addRow("Conductors", mark)
    rv.addLayout(form)
    t = QTableWidget(0, 0)
    t.setObjectName("conductors")
    t.verticalHeader().setVisible(False)
    rv.addWidget(t, 1)
    split.addWidget(right)
    split.setSizes([RUNS_W, 820])
    lay.addWidget(split, 1)
    note = ("Each wire number that lands in two or more locations is a conductor to pull. Where "
            "it lands on a terminal there, the terminal (TB1-12); else the devices' pins "
            "(CR1:A1). Type a conductor's color, or leave numbered wires as they are.")
    if unplaced:
        note += (" %d wire(s) also land on a sheet or device with no location: give them one "
                 "to see where they go." % unplaced)
    lay.addWidget(_gray(note))
    cur = [None]
    filling = [False]

    def keep():
        k = cur[0]
        if k is None:
            return
        c = cables[k]
        c["tag"], c["type"], c["marking"] = tag.text(), ctype.text(), mark.currentData()
        r = next(r for r in rs if r["key"] == k)
        for i, cd in enumerate(r["conductors"]):
            it = t.item(i, 1)
            text = it.text().strip() if it is not None else ""
            # (the shown default for numbered wires isn't typed: not kept)
            default = pull.marking_of(dict(c, colors={}), cd["num"])
            if text and text != default:
                c["colors"][cd["num"]] = text
            else:
                c["colors"].pop(cd["num"], None)

    def show(row):
        keep()
        if row < 0 or row >= len(rs):
            cur[0] = None
            return
        r = rs[row]
        cur[0] = r["key"]
        c = cables[r["key"]]
        filling[0] = True
        tag.setText(c["tag"])
        ctype.setText(c["type"])
        mark.setCurrentIndex(max(mark.findData(c["marking"]), 0))
        head = ["Wire", "Color / marking"] + ["Lands at %s" % loc for loc in r["locs"]]
        t.setColumnCount(len(head))
        t.setHorizontalHeaderLabels(head)
        t.setRowCount(len(r["conductors"]))
        for i, cd in enumerate(r["conductors"]):
            cells = [cd["num"] or "(no number)", pull.marking_of(c, cd["num"])] + \
                [", ".join(cd["lands"][loc]) for loc in r["locs"]]
            for j, cell in enumerate(cells):
                it = QTableWidgetItem(cell)
                if j != 1:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                t.setItem(i, j, it)
        t.resizeColumnsToContents()
        filling[0] = False

    def marking_changed(_i):
        if filling[0] or cur[0] is None:
            return
        keep()
        show(lst.currentRow())
    mark.currentIndexChanged.connect(marking_changed)
    lst.currentRowChanged.connect(show)
    box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    csv_b = box.addButton("Save as CSV or Excel...", QDialogButtonBox.ActionRole)
    pdf_b = box.addButton("Save as PDF...", QDialogButtonBox.ActionRole)
    csv_b.setEnabled(bool(rs))
    pdf_b.setEnabled(bool(rs))
    box.accepted.connect(dlg.accept)
    box.rejected.connect(dlg.reject)

    def save(kind):
        keep()
        from PySide6.QtWidgets import QFileDialog
        import os
        from . import reports
        ext = {"csv": reports.SAVE_TYPES, "pdf": "PDF (*.pdf)"}[kind]
        path, _f = QFileDialog.getSaveFileName(dlg, "Save the pull list",
                                               os.path.join(folder, "pull list." + kind), ext)
        if not path:
            return
        try:
            if kind == "csv":
                n = pull.write_csv(project, path, cables)
                what = "%d conductor(s)" % n
            else:
                write_pull_pdf(project, path, cables)
                what = "%d run(s)" % len(rs)
        except OSError as ex:
            write_failed(dlg, "Cables between locations", path, ex)
            return
        QMessageBox.information(dlg, "Cables between locations", "Saved %s to %s." % (what, path))
    csv_b.clicked.connect(lambda: save("csv"))
    pdf_b.clicked.connect(lambda: save("pdf"))
    lay.addWidget(box)
    if rs:
        lst.setCurrentRow(0)
        # (the runs' list keeps its 280 pixels; the conductors' table takes the rest)
        side = RUNS_W + split.handleWidth()
        wide = widen_for_table(dlg, t, side + rv.contentsMargins().left() +
                               rv.contentsMargins().right())
        split.setSizes([RUNS_W, wide - side])
    if dlg.exec() != QDialog.Accepted:
        return False
    keep()
    new = dict(project.settings.get("cables") or {})
    for k, c in cables.items():
        c = pull.clean_cable(c)
        if c["tag"] or c["type"] or c["colors"] or c["marking"] != "numbered":
            new[k] = c
        else:
            new.pop(k, None)
    if new == (project.settings.get("cables") or {}):
        return False
    with project.edit("Cables between locations") as ed:
        ed.project_settings({"cables": new})
    return True


def write_pull_pdf(project, path, cables=None):
    """The pull list as a PDF, a page per run (Letter, portrait). OSError when it can't be
    written (PermissionError: open in another program)."""
    import os
    from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument
    from PySide6.QtCore import QMarginsF
    from . import pull
    title = project.fields.get("Project", "") or (os.path.splitext(os.path.basename(
        project.path))[0] if project.path else "")
    doc = QTextDocument()
    doc.setHtml(pull.html(project, cables, title))
    from .fileio import written_whole
    with written_whole(path) as tmp:        # (a PDF open in another program: said, 0.26)
        w = QPdfWriter(tmp)
        w.setPageSize(QPageSize(QPageSize.Letter))
        w.setPageLayout(QPageLayout(QPageSize(QPageSize.Letter), QPageLayout.Portrait,
                                    QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter))
        w.setTitle("Pull list")
        doc.print_(w)
        del w                               # (the file closed before it is put in its place)


def attribute_visibility(parent, project, sheet, inserts):
    """Show or hide attributes: for the selected blocks, each attribute any of them can show,
    ticked when shown on all of them, unticked when hidden on all, partly ticked when it
    differs (left so, nothing changes there); OK applies it to them all in one undoable step.
    The values are kept either way. True when something changed."""
    from PySide6.QtWidgets import QScrollArea, QWidget
    names, have, extra = [], {}, set()
    for e in inserts:
        for n in e.shown_names():
            if n not in have:
                names.append(n)
                have[n] = []
            have[n].append(e)
    for e in inserts:
        # (a symbol's other attributes: shown under its tag when ticked, the owner, Dec 12
        # 2026; unticked to start)
        for n in M.symbol_extras(e):
            if n not in have:
                names.append(n)
                have[n] = []
                extra.add(n)
            if e not in have[n]:
                have[n].append(e)
    dlg = QDialog(parent)
    dlg.setWindowTitle("Show or hide attributes")
    lay = QVBoxLayout(dlg)
    if not names:
        lay.addWidget(QLabel("The selected objects show no attributes (select symbols or "
                             "blocks brought in with a drawing)."))
        b = QDialogButtonBox(QDialogButtonBox.Close)
        b.rejected.connect(dlg.reject)
        lay.addWidget(b)
        dlg.exec()
        return False
    lay.addWidget(QLabel("On the %d selected block(s), show on the drawing:" % len(inserts)))
    inner = QWidget()
    il = QVBoxLayout(inner)
    boxes = {}
    for n in names:
        ents = have[n]
        hid = sum(1 for e in ents if n in e.hidden or (n in extra and n not in e.extra_keys()))
        c = QCheckBox("%s   (on %d block%s%s)" % ("Pin names" if n == "PINS" else n, len(ents),
                                                  "" if len(ents) == 1 else "s",
                                                  ", hidden on %d" % hid if 0 < hid < len(ents)
                                                  else ""))
        c.setObjectName("show_" + n)
        c.setTristate(0 < hid < len(ents))
        c.setCheckState(Qt.Checked if hid == 0 else Qt.Unchecked if hid == len(ents)
                        else Qt.PartiallyChecked)
        il.addWidget(c)
        boxes[n] = c
    il.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidget(inner)
    scroll.setWidgetResizable(True)
    lay.addWidget(scroll, 1)
    lay.addWidget(_gray("Partly ticked: shown on some, hidden on others (left as it is). The "
                        "values are kept: hidden ones still count in reports (a location in "
                        "Cables between locations, a description in the bill of materials)."))
    lay.addWidget(_buttons(dlg))
    dlg.resize(460, min(640, 160 + 28 * len(names)))
    if dlg.exec() != QDialog.Accepted:
        return False
    changes = []
    for e in inserts:
        hidden = set(e.hidden)
        for n in e.shown_names():
            st = boxes[n].checkState()
            if st == Qt.Checked:
                hidden.discard(n)
            elif st == Qt.Unchecked:
                hidden.add(n)
        keys = e.extra_keys()
        for n in M.symbol_extras(e):
            st = boxes[n].checkState()
            if st == Qt.Checked:
                hidden.discard(n)
                if n not in keys:
                    keys.append(n)
            elif st == Qt.Unchecked and n in keys:
                keys.remove(n)
        new = e
        if frozenset(hidden) != e.hidden:
            new = new.copy(hidden=sorted(hidden))
        if keys != e.extra_keys():
            new = new.copy(label=",".join(keys))
        if new is not e:
            changes.append(new)
    if not changes:
        return False
    with project.edit("Show or hide attributes") as ed:
        for e in changes:
            ed.change(sheet, e)
    return True


def update_blocks_dialog(parent, doc_name, rows):
    """Update blocks from library's list: rows of (shown name, kind, copies, what differs), one
    per block of the project that the library has differently, each ticked to start. Select
    all / Select none, and OK updates the ticked ones. The row numbers ticked, or None on
    Cancel."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Update blocks from library")
    lay = QVBoxLayout(dlg)
    lay.addWidget(QLabel("%d block(s) in %s differ from the library's. Tick the ones to update:"
                         % (len(rows), doc_name)))
    table = QTableWidget(len(rows), 4)
    table.setObjectName("blocks")
    table.setHorizontalHeaderLabels(["Block", "Kind", "Copies", "What differs"])
    table.verticalHeader().hide()
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    for i, (name, kind, count, what) in enumerate(rows):
        it = QTableWidgetItem(name)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked)
        table.setItem(i, 0, it)
        table.setItem(i, 1, QTableWidgetItem(kind))
        c = QTableWidgetItem(str(count))
        c.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        table.setItem(i, 2, c)
        table.setItem(i, 3, QTableWidgetItem(", ".join(what)))
    h = table.horizontalHeader()
    for col in range(3):
        h.setSectionResizeMode(col, QHeaderView.ResizeToContents)
    h.setSectionResizeMode(3, QHeaderView.Stretch)
    lay.addWidget(table, 1)
    row = QHBoxLayout()
    for label, state in (("Select all", Qt.Checked), ("Select none", Qt.Unchecked)):
        b = QPushButton(label)
        b.setObjectName("all" if state == Qt.Checked else "none")
        b.clicked.connect(lambda _c=False, st=state: [
            table.item(i, 0).setCheckState(st) for i in range(table.rowCount())])
        row.addWidget(b)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(_gray("Each copy keeps its tag, attributes and place, and its wires stay on "
                        "its pins. The ones left unticked keep the project's own copy. Undo "
                        "takes the update back."))
    lay.addWidget(_buttons(dlg))
    dlg.resize(620, min(640, 200 + 28 * len(rows)))
    if dlg.exec() != QDialog.Accepted:
        return None
    return [i for i in range(table.rowCount()) if table.item(i, 0).checkState() == Qt.Checked]


def bus_layers(parent, project, count, current):
    """The Bus command's Layers (L): a layer for each of its wires, from a choice (brown,
    orange, yellow for 480 V; black, red, blue; all black; the WIRES layer) or one by one
    from the project's layers. Returns the list (one a wire), or None when cancelled."""
    from .commands import BUS_LAYERS, bus_layer_list
    dlg = QDialog(parent)
    dlg.setWindowTitle("Bus: layers")
    lay = QVBoxLayout(dlg)
    lay.addWidget(QLabel("Each wire of the bus goes on its layer (and takes its color):"))
    preset = QComboBox()
    preset.addItem("(one by one, below)", None)
    for text, layers in BUS_LAYERS:
        preset.addItem(text, layers)
    lay.addWidget(preset)
    form = QFormLayout()
    names = sorted(set(project.layers) | {n for _t, ls in BUS_LAYERS for n in ls})
    boxes = []
    for i, name in enumerate(bus_layer_list(current, count)):
        b = QComboBox()
        b.setEditable(True)
        b.addItems(names)
        b.setCurrentText(name)
        boxes.append(b)
        form.addRow("Wire %d%s" % (i + 1, " (L%d)" % (i + 1) if count == 3 else ""), b)
    lay.addLayout(form)

    def chosen(_i):
        layers = preset.currentData()
        if layers:
            for b, name in zip(boxes, bus_layer_list(layers, count)):
                b.setCurrentText(name)
    preset.currentIndexChanged.connect(chosen)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addWidget(bb)
    if dlg.exec() != QDialog.Accepted:
        return None
    return [b.currentText().strip() or "WIRES" for b in boxes]


def dash_box_dialog(parent, project, box):
    """A dashed box's note and the device it belongs to (the owner, 0.16: "I'd want to be able
    to type, select a dropdown of parents that are already in the drawing, or be able to
    navigate to a sheet and select it"; and boxes with a note that belong to nothing), and
    where in it the note sits (Justification).
    Returns {"text", "device", "pick", "just"} or None."""
    from PySide6.QtWidgets import QPlainTextEdit
    from . import tags
    dlg = QDialog(parent)
    what = "Dashed polygon" if isinstance(box, M.DashPolygon) else "Dashed box"
    dlg.setWindowTitle(what)
    lay = QVBoxLayout(dlg)
    lay.addWidget(QLabel("Note (written inside it; several lines, or none):"))
    note = QPlainTextEdit()
    note.setPlainText(box.text)
    note.setMinimumHeight(90)
    lay.addWidget(note)
    form = QFormLayout()
    just = QComboBox()
    just.setObjectName("dash_just")
    for code in M.NOTE_JUSTIFY:
        just.addItem("%s  (%s)" % (M.NOTE_JUSTIFY_NAMES[code], code), code)
    just.setCurrentIndex(max(just.findData(box.just), 0))
    form.addRow("Justification", just)
    belongs = QComboBox()
    belongs.setEditable(True)
    belongs.setInsertPolicy(QComboBox.NoInsert)
    belongs.addItem("(nothing: a box with a note)", None)
    choices = tags.device_choices(project)
    for s, e in choices:
        where = project.zone_text(s, e.pos[0], e.pos[1]) or ""
        desc = e.attrs.get("DESC", "") or (e.defn.description if e.defn else "")
        belongs.addItem("%s   %s   %s" % (e.attrs.get("TAG", "?"), where, desc or e.block_name),
                        e.attrs.get("DEV"))
    cur = box.attrs.get("PARENT")
    i = belongs.findData(cur) if cur else 0
    belongs.setCurrentIndex(max(i, 0))
    if belongs.completer() is not None:
        belongs.completer().setFilterMode(Qt.MatchContains)
    form.addRow("Belongs to", belongs)
    lay.addLayout(form)
    hint = QLabel("Type a tag (PDB1, M101), pick one from the list, or Pick on drawing... to "
                  "go to any sheet and click the device.")
    hint.setWordWrap(True)
    lay.addWidget(hint)
    box_buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    pick = box_buttons.addButton("Pick on drawing...", QDialogButtonBox.ActionRole)
    picked = {"pick": False}

    def on_pick():
        picked["pick"] = True
        dlg.accept()
    pick.clicked.connect(on_pick)
    box_buttons.accepted.connect(dlg.accept)
    box_buttons.rejected.connect(dlg.reject)
    lay.addWidget(box_buttons)
    while True:
        if dlg.exec() != QDialog.Accepted:
            return None
        text = note.toPlainText().rstrip()
        code = just.currentData()
        if picked["pick"]:
            return {"text": text, "device": None, "pick": True, "just": code}
        typed = belongs.currentText().strip()
        k = belongs.findText(typed)
        dev = belongs.itemData(k) if k >= 0 else None
        device = None
        if dev:
            device = next((e for _s, e in choices if e.attrs.get("DEV") == dev), None)
        elif k < 0 and typed:
            got = tags.find_tag(project, typed.split()[0])
            if got is None:
                QMessageBox.warning(dlg, what, "No device is tagged %s." % typed)
                continue
            device = got[1]
        return {"text": text, "device": device, "pick": False, "just": code}


def numbering_dialog(parent, count, last=None, attrs=None):
    """How to number count selected texts (NumberCmd): {"sequence", "start", "step",
    "digits", "prefix", "suffix", "letter_start", "order", "mode", "attr"}, or None. last: the
    answers given last time (the window starts with them). attrs: {attribute name: how many
    selected blocks have it} to number one of them instead (the owner, Dec 8 2026: an IP
    address's last number on 22 drives' footprints); "attr" is the one picked, or None for
    the texts."""
    from . import numbering as N
    last = dict(last or {})
    attrs = dict(attrs or {})
    dlg = QDialog(parent)
    title = "Number texts or attributes" if attrs else "Number texts"
    dlg.setWindowTitle(title)
    lay = QVBoxLayout(dlg)
    form = QFormLayout()
    what = QComboBox()
    what.setObjectName("number_what")
    if count:
        what.addItem("The %d selected text%s" % (count, "" if count == 1 else "s"), None)
    for name, n in attrs.items():
        if name == "TAG":           # (devices' tags: a device renamed, as typed in Properties)
            what.addItem("Tag of the %d selected device%s" % (n, "" if n == 1 else "s"), name)
            continue
        what.addItem("%s of the %d selected block%s" % (name, n, "" if n == 1 else "s"), name)
    what.setCurrentIndex(max(what.findData(last.get("attr")), 0))
    if attrs:
        form.addRow("Number", what)
    else:
        lay.addWidget(QLabel("%d text%s selected." % (count, "" if count == 1 else "s")))
    seq = QComboBox()
    for key, label in (("number", "1, 2, 3 ..."), ("letter", "A, B, C ..."),
                       ("lower", "a, b, c ..."), ("letter_number", "A1, B2, C3 ...")):
        seq.addItem(label, key)
    seq.setCurrentIndex(max(seq.findData(last.get("sequence", "number")), 0))
    form.addRow("Numbering", seq)
    prefix = QLineEdit(last.get("prefix", ""))
    prefix.setPlaceholderText("S for S1, S2, S3...; TB1- for TB1-1, TB1-2...")
    form.addRow("Before each (prefix)", prefix)
    start = QLineEdit(last.get("start", "1"))
    form.addRow("Start at", start)
    letter_start = QLineEdit(last.get("letter_start", "A"))
    form.addRow("Letter to start at", letter_start)
    step = QSpinBox()
    step.setRange(-1000, 1000)
    step.setValue(int(last.get("step", 1)) or 1)
    form.addRow("Step", step)
    digits = QSpinBox()
    digits.setRange(0, 6)
    digits.setValue(int(last.get("digits", 0)))
    digits.setSpecialValueText("as they are (1, 2 ... 10)")
    form.addRow("Digits (01, 02...)", digits)
    suffix = QLineEdit(last.get("suffix", ""))
    form.addRow("After each (suffix)", suffix)
    order = QComboBox()
    order.setObjectName("number_order")
    order.addItem("Top to bottom, then left to right", "down")
    order.addItem("Left to right, then top to bottom", "across")
    order.setCurrentIndex(max(order.findData(last.get("order", "down")), 0))
    form.addRow("Order", order)
    mode = QComboBox()
    mode.addItem("Replaces what is there", "replace")
    mode.addItem("Goes in front of what is there", "before")
    mode.addItem("Goes after what is there", "after")
    mode.setCurrentIndex(max(mode.findData(last.get("mode", "replace")), 0))
    form.addRow("The number", mode)
    lay.addLayout(form)
    preview = QLabel()
    preview.setWordWrap(True)
    lay.addWidget(preview)

    def answers():
        return {"sequence": seq.currentData(), "start": start.text().strip() or "1",
                "step": step.value(), "digits": digits.value(), "prefix": prefix.text(),
                "suffix": suffix.text(), "letter_start": letter_start.text().strip() or "A",
                "order": order.currentData(), "mode": mode.currentData(),
                "attr": what.currentData()}

    def how_many():
        return attrs.get(what.currentData(), count) if what.currentData() else count

    def problem(a):
        if a["sequence"] in ("number", "letter_number"):
            try:
                int(a["start"])
            except ValueError:
                return "Start at must be a whole number (1, 10, 101...)"
        if a["sequence"] in ("letter", "lower") and N.letter_index(a["start"]) is None:
            return "Start at must be a letter (A, B... or AA)"
        if a["sequence"] == "letter_number" and N.letter_index(a["letter_start"]) is None:
            return "Letter to start at must be a letter"
        return None

    def refresh():
        a = answers()
        letter_start.setEnabled(a["sequence"] == "letter_number")
        digits.setEnabled(a["sequence"] in ("number", "letter_number"))
        if a["sequence"] in ("letter", "lower") and N.letter_index(a["start"]) is None:
            start.setText("A" if a["sequence"] == "letter" else "a")
            return
        if a["sequence"] in ("number", "letter_number") and problem(a):
            start.setText("1")
            return
        why = problem(a)
        if why:
            preview.setText(why)
            return
        n = how_many()
        got = N.labels(min(n, 6), a["sequence"], a["start"], a["step"], a["digits"],
                       a["prefix"], a["suffix"], a["letter_start"])
        preview.setText("Gives: %s%s" % (", ".join(got), " ..." if n > 6 else ""))
    for w in (seq, order, mode, what):
        w.currentIndexChanged.connect(lambda *_a: refresh())
    for w in (prefix, start, letter_start, suffix):
        w.textChanged.connect(lambda *_a: refresh())
    for w in (step, digits):
        w.valueChanged.connect(lambda *_a: refresh())
    refresh()
    box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    box.accepted.connect(dlg.accept)
    box.rejected.connect(dlg.reject)
    lay.addWidget(box)
    while True:
        if dlg.exec() != QDialog.Accepted:
            return None
        a = answers()
        why = problem(a)
        if why is None:
            return a
        QMessageBox.warning(dlg, title, why)


class PinsDialog(QDialog):
    """Pins... (a block's tab): its pins in order, each with its name and its place (x, y in
    inches from the base point), all editable. Drag a row, or Move up / Move down, to change
    the order (the order a bus lands wire for wire); Delete takes one out; Find shows it on
    the drawing (find(marker id)). Each pin can have a wire layer of its own: a wire started
    on it goes on that layer (autolayer.py); blank, it is worked out from the block. rows()
    gives [(marker id, name, x, y, wire layer)] in order."""

    def __init__(self, parent, rows, find=None):
        super().__init__(parent)
        self.setWindowTitle("Pins")
        self.find = find
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("The pins in their order (a bus lands on them in this order). "
                             "Double-click a name or a place to change it; drag a row to "
                             "move it."))
        t = self.tree = QTreeWidget()
        t.setColumnCount(4)
        t.setHeaderLabels(["Pin", "X (in)", "Y (in)", "Wire layer"])
        t.headerItem().setToolTip(3, "The layer a wire started on this pin goes on (24VDC "
                                     "BLU, 480V BLK...) when the project has it. Blank: "
                                     "worked out from the block (a PLC point: 24VDC BLU...).")
        t.setRootIsDecorated(False)
        t.setDragDropMode(QAbstractItemView.InternalMove)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        for eid, name, x, y, *own in rows:
            it = QTreeWidgetItem([name, _num(x), _num(y), own[0] if own else ""])
            it.setData(0, Qt.UserRole, eid)
            # (no drops onto a row: a dragged row goes between rows, never under one)
            it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable |
                        Qt.ItemIsDragEnabled)
            t.addTopLevelItem(it)
        t.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        lay.addWidget(t)
        row = QHBoxLayout()
        for text, slot in (("Move up", lambda: self.move(-1)), ("Move down", lambda: self.move(1)),
                           ("Delete", self.delete), ("Find", self.find_it)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        lay.addLayout(row)
        lay.addWidget(_buttons(self))
        if rows:
            t.setCurrentItem(t.topLevelItem(0))
        self.resize(520, 360)

    def _current(self):
        it = self.tree.currentItem()
        return (self.tree.indexOfTopLevelItem(it), it) if it is not None else (-1, None)

    def move(self, step):
        i, it = self._current()
        j = i + step
        if it is None or not 0 <= j < self.tree.topLevelItemCount():
            return
        self.tree.takeTopLevelItem(i)
        self.tree.insertTopLevelItem(j, it)
        self.tree.setCurrentItem(it)

    def delete(self):
        i, it = self._current()
        if it is not None:
            self.tree.takeTopLevelItem(i)

    def find_it(self):
        _i, it = self._current()
        if it is not None and self.find is not None:
            self.find(it.data(0, Qt.UserRole))

    def rows(self):
        """The rows as they are now; a place that isn't a number: ValueError naming it."""
        out = []
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            xy = []
            for c in (1, 2):
                try:
                    xy.append(float(it.text(c).strip().rstrip('"')))
                except ValueError:
                    raise ValueError("Pin %s: %r isn't a number" % (it.text(0), it.text(c)))
            out.append((it.data(0, Qt.UserRole), it.text(0).strip(), xy[0], xy[1],
                        it.text(3).strip().upper()))
        return out


def _num(v):
    return ("%.6f" % v).rstrip("0").rstrip(".") if v != 0 else "0"


def pdf_import_dialog(parent, name, pages, k):
    """Import PDF into this sheet...: which page, how big, and whether filled shapes come
    too. Returns {"page", "scale", "filled"} or None."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Import PDF")
    form = QFormLayout(dlg)
    form.addRow(QLabel("Brings in the lines and text of a page of %s. Text drawn as letter "
                       "shapes (as many CAD programs print it) can't be read back as text."
                       % name))
    page = QSpinBox()
    page.setRange(1, max(1, pages))
    page.setEnabled(pages > 1)
    form.addRow("Page (of %d)" % pages, page)
    scale = QDoubleSpinBox()
    scale.setDecimals(4)
    scale.setRange(0.0001, 100000.0)
    scale.setValue(k)
    scale.setToolTip("Drawing inches for each inch of the printed page. The sheet's scale "
                     "(%g) makes the page look on this sheet as it did printed; for a panel "
                     "drawn at 1:4, 4 brings it in at real size." % k)
    form.addRow("Drawing inches per page inch", scale)
    filled = QCheckBox("Bring in filled shapes too (letters drawn as shapes, solid arrowheads)")
    filled.setToolTip("Left out, filled shapes are counted. A filled circle (a junction dot) "
                      "always comes in.")
    form.addRow("", filled)
    form.addRow(_buttons(dlg))
    if dlg.exec() != QDialog.Accepted:
        return None
    return {"page": page.value(), "scale": scale.value(), "filled": filled.isChecked()}


def wire_number_dialog(parent, num, tap_of=None, own="", locked=False, mode="same",
                       tap_style="", sheet_style="-1", term=None, spot=None,
                       sheet_spot="above"):
    """A wire's number (empty: numbering gives one), whether it is locked (the owner, 0.17.5:
    "should there be a checkbox to check locked or unlocked?": ticked by itself when a number
    is typed), and, for a wire tapped off another (tap_of: that wire's number), how it is
    numbered (own: "" as the project's tap numbers say (mode), "same" that wire's number,
    "own" a number of its own) and how its tap number ends (tap_style: "" as its sheet's,
    sheet_style, or "-1", "a", "-a"; 0.22.4). For a wire on a terminal and tapping nothing
    (term: (the terminal's name, the number of the wire on its other side, how the wires
    leaving it are numbered, "suffix" or "own", and whether that is the terminal's own setting
    rather than the project's)), how it is numbered leaving it: own "" as the terminal says,
    "term" from the terminal (9016-1), "own" a number of its own (the owner, Dec 11 2026).
    And where its number shows (spot: None as its sheet's, sheet_spot; "above" or "inline").
    Returns (number, own, locked, tap_style, spot) or None."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Wire number")
    form = QFormLayout(dlg)
    form.addRow(QLabel("The number of this wire and every wire joined to it. Leave it empty to "
                       "let numbering give it one."))
    edit = QLineEdit(num or "")
    form.addRow("Wire number", edit)
    lock = QCheckBox("Lock this number (numbering leaves it alone)")
    lock.setObjectName("num_lock")
    lock.setChecked(bool(locked and num))
    lock.setToolTip("Unlocked, numbering may change it: when its sheet is renumbered or its page "
                    "number changes, or when it doesn't fit its sheet (another page's number)")
    # (a number typed is meant: it locks itself, as a tag does; untick to let numbering have it)
    edit.textEdited.connect(lambda t: lock.setChecked(bool(t.strip())))
    form.addRow("", lock)
    box = None
    if tap_of is not None:
        t = tap_of or "?"
        box = QComboBox()
        box.setObjectName("own_num")
        said = {"suffix": "%s with -1, -2... (%s-1)" % (t, t), "own": "a number of its own",
                "same": "the same number, %s" % t}
        box.addItem("As the project numbers taps: %s" % said.get(mode, said["same"]), "")
        box.addItem("The same number as the wire it taps (%s)" % t, "same")
        box.addItem("A number of its own (not %s)" % t, "own")
        box.setCurrentIndex(max(box.findData(own or ""), 0))
        form.addRow("Tapped off %s" % t, box)
        style = QComboBox()
        style.setObjectName("wire_tap_style")
        style.addItem("As the sheet (%s)" % _tap_style_name(sheet_style), "")
        for key, label in TAP_STYLE_LABELS:
            style.addItem(label, key)
        style.setCurrentIndex(max(style.findData(tap_style or ""), 0))
        style.setToolTip("How this tap's number ends when it takes %s's number with a suffix"
                         % t)
        form.addRow("Tap number ends in", style)
    elif term is not None:
        name, feed, tmode, its_own = (tuple(term) + (False,))[:4]
        like = "%s-%s" % (feed or "the feeding wire's number", name.rsplit("-", 1)[-1]) \
            if "-" in name else "the feeding wire's number with -1, -2..."
        said = {"suffix": "from the terminal (%s)" % like, "own": "a number of its own",
                "count": "off the feeding wire (-1, -2...)",
                "jumpered": "off the feeding wire where jumpered, else a number of its own"}
        box = QComboBox()
        box.setObjectName("term_num")
        box.addItem("As %s numbers them: %s" % ("the terminal" if its_own else "the project",
                                                said.get(tmode, said["own"])), "")
        box.addItem("From the terminal: the feeding wire's and the terminal's (%s)" % like,
                    "term")
        box.addItem("A new number of its own", "own")
        box.setCurrentIndex(max(box.findData(own or ""), 0))
        box.setToolTip("The wire on the terminal first in the numbering order feeds it; one "
                       "set to From the terminal leaves it, whichever is first. The terminal's "
                       "Wires leaving it (Properties panel), else Project properties' Wires "
                       "leaving a terminal are numbered, is the choice for all its wires.")
        form.addRow("Leaving %s" % name, box)
    place = QComboBox()
    place.setObjectName("num_spot")
    place.addItem("As the sheet (%s)" % SPOT_NAMES.get(sheet_spot, "Above the wire").lower(),
                  None)
    for key, label in SPOT_NAMES.items():
        place.addItem(label, key)
    place.setCurrentIndex(max(place.findData(spot), 0))
    place.setToolTip("Where the number shows: above the wire (left of it when upright), or in "
                     "line: in the wire, with a gap round the number")
    form.addRow("Number placed", place)
    form.addRow(_buttons(dlg))
    if dlg.exec() != QDialog.Accepted:
        return None
    text = edit.text().strip().upper()
    return (text, (box.currentData() if box is not None else own),
            bool(text) and lock.isChecked(), style.currentData() if tap_of is not None
            else tap_style, place.currentData())


def _sheet_list(project, sheet, some):
    """The project's sheets with a tick each (this one ticked), usable while the radio button
    some ("These sheets:") is on: Update numbers and Lock numbers."""
    from PySide6.QtWidgets import QListWidget, QListWidgetItem
    lst = QListWidget()
    lst.setObjectName("sheet_list")
    for s in project.sheets:
        it = QListWidgetItem("%s  %s" % (project.sheet_number(s), s.title or ""))
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if s is sheet else Qt.Unchecked)
        it.setData(Qt.UserRole, s.id)
        lst.addItem(it)
    lst.setEnabled(False)
    some.toggled.connect(lst.setEnabled)
    return lst


def _ticked_sheets(project, lst):
    ids = {lst.item(i).data(Qt.UserRole) for i in range(lst.count())
           if lst.item(i).checkState() == Qt.Checked}
    return [s for s in project.sheets if s.id in ids]


def update_numbers_dialog(parent, project, sheet):
    """Update numbers and cross-references (the owner, 0.18: "a way to update wire numbers and
    cross references, tag numbers and cross references, and both ... for specific sheets or
    for the whole project"; asked each time: renumber or keep). Returns {"tags", "wires",
    "xrefs": bool, "renumber": bool, "sheets": [sheets]} or None."""
    from PySide6.QtWidgets import QRadioButton, QGroupBox
    dlg = QDialog(parent)
    dlg.setWindowTitle("Update numbers and cross-references")
    lay = QVBoxLayout(dlg)
    what = QGroupBox("Update")
    wl = QVBoxLayout(what)
    tags_box = QCheckBox("Device tags (CR601, M602...)")
    from .wirenums import digits as _wd, make as _wm
    wires_box = QCheckBox("Wire numbers (%s, %s...)" % (_wm("6", 1, "", _wd(project)),
                                                       _wm("6", 2, "", _wd(project))))
    xref_box = QCheckBox("Cross-references (contacts, connectors and arrows)")
    for name, b in (("tags", tags_box), ("wires", wires_box), ("xrefs", xref_box)):
        b.setObjectName(name)
        b.setChecked(True)
        wl.addWidget(b)
    lay.addWidget(what)
    how = QGroupBox("Numbers")
    hl = QVBoxLayout(how)
    again = QRadioButton("Renumber in order: 01, 02... (001, 002... for wires) in each sheet's "
                         "order; locked ones stay")
    keep = QRadioButton("Keep the numbers: only number what has none, and fix those that "
                        "aren't of their sheet's page")
    again.setObjectName("renumber")
    keep.setObjectName("keep")
    keep.setChecked(True)
    hl.addWidget(again)
    hl.addWidget(keep)
    lay.addWidget(how)
    where = QGroupBox("Sheets")
    pl = QVBoxLayout(where)
    this = QRadioButton("This sheet (%s)" % project.sheet_number(sheet))
    every = QRadioButton("The whole project (%d sheets)" % len(project.sheets))
    some = QRadioButton("These sheets:")
    this.setObjectName("this_sheet")
    every.setObjectName("whole_project")
    some.setObjectName("these_sheets")
    this.setChecked(True)
    lst = _sheet_list(project, sheet, some)
    for b in (this, every, some):
        pl.addWidget(b)
    pl.addWidget(lst, 1)
    lay.addWidget(where, 1)
    lay.addWidget(_gray("One step: Undo takes it all back. Frozen sheets keep their "
                        "cross-references (Freeze cross-references off to update them)."))
    lay.addWidget(_buttons(dlg))
    dlg.resize(520, 520)
    if dlg.exec() != QDialog.Accepted:
        return None
    if this.isChecked():
        sheets = [sheet]
    elif every.isChecked():
        sheets = list(project.sheets)
    else:
        sheets = _ticked_sheets(project, lst)
    return {"tags": tags_box.isChecked(), "wires": wires_box.isChecked(),
            "xrefs": xref_box.isChecked(), "renumber": again.isChecked(), "sheets": sheets}


def lock_numbers_dialog(parent, project, sheet, selected):
    """Lock numbers... (the owner, 0.18: "I would like to be able to freeze wire numbers and/or
    component tag numbers as well. Both individually and by selecting a bunch at a time and by
    choosing the entire sheet"; asked: lock what's there). selected: how many wires and devices
    are selected. Returns {"lock": bool, "wires": bool, "tags": bool, "sheets": [sheets] or
    None for the selection} or None."""
    from PySide6.QtWidgets import QRadioButton, QGroupBox
    dlg = QDialog(parent)
    dlg.setWindowTitle("Lock numbers")
    lay = QVBoxLayout(dlg)
    do = QGroupBox("Do")
    dl = QVBoxLayout(do)
    lock = QRadioButton("Lock: numbering, Renumber sheet and Update numbers leave them alone")
    unlock = QRadioButton("Unlock: numbering may change them again")
    lock.setObjectName("lock")
    unlock.setObjectName("unlock")
    lock.setChecked(True)
    dl.addWidget(lock)
    dl.addWidget(unlock)
    lay.addWidget(do)
    what = QGroupBox("What")
    wl = QVBoxLayout(what)
    wires = QCheckBox("Wire numbers")
    tags_box = QCheckBox("Device tags")
    wires.setObjectName("wires")
    tags_box.setObjectName("tags")
    for b in (wires, tags_box):
        b.setChecked(True)
        wl.addWidget(b)
    lay.addWidget(what)
    where = QGroupBox("Where")
    pl = QVBoxLayout(where)
    sel = QRadioButton("The selected objects (%d wire(s) and device(s))" % selected)
    this = QRadioButton("This sheet (%s)" % project.sheet_number(sheet))
    every = QRadioButton("The whole project (%d sheets)" % len(project.sheets))
    some = QRadioButton("These sheets:")
    for name, b in (("selection", sel), ("this_sheet", this), ("whole_project", every),
                    ("these_sheets", some)):
        b.setObjectName(name)
        pl.addWidget(b)
    sel.setEnabled(selected > 0)
    (sel if selected else this).setChecked(True)
    lst = _sheet_list(project, sheet, some)
    pl.addWidget(lst, 1)
    lay.addWidget(where, 1)
    lay.addWidget(_gray("Each wire and device keeps its lock: the Wire number window's Lock "
                        "this number and a device's Lock this tag show it. New wires and "
                        "devices still get numbers. One step: Undo takes it back."))
    lay.addWidget(_buttons(dlg))
    dlg.resize(500, 520)
    if dlg.exec() != QDialog.Accepted:
        return None
    if sel.isChecked():
        sheets = None
    elif this.isChecked():
        sheets = [sheet]
    elif every.isChecked():
        sheets = list(project.sheets)
    else:
        sheets = _ticked_sheets(project, lst)
    return {"lock": lock.isChecked(), "wires": wires.isChecked(), "tags": tags_box.isChecked(),
            "sheets": sheets}


def cross_reference_question(parent, num, where):
    """A wire number typed that another wire already has (where: its sheet and zone, 7-A2):
    "source" (this wire goes on to that one), "destination" (it comes from there), "same" (two
    wires with one number, as typed), or None (cancelled)."""
    box = QMessageBox(parent)
    box.setWindowTitle("Wire number already used")
    box.setIcon(QMessageBox.Question)
    box.setText("Wire %s is already on the drawing at %s.\n\nIs this the same wire carried on "
                "(a cross-reference)? Off-sheet connectors are put on the open ends of both, "
                "with each other's place under them." % (num, where))
    src = box.addButton("Source: it goes on to %s" % where, QMessageBox.AcceptRole)
    dst = box.addButton("Destination: it comes from %s" % where, QMessageBox.AcceptRole)
    same = box.addButton("No: just the same number", QMessageBox.AcceptRole)
    box.addButton(QMessageBox.Cancel)
    src.setObjectName("source")
    dst.setObjectName("destination")
    same.setObjectName("same")
    box.exec()
    got = box.clickedButton()
    return {src: "source", dst: "destination", same: "same"}.get(got)


def terminal_taken_question(parent, name, where, free):
    """A terminal number typed that another terminal of the strip holds (name, TB902-24;
    where, its place, 9-C3): "free" (take the strip's lowest free number instead), "keep"
    (this number as typed: a terminal drawn twice on purpose), or None (cancelled)."""
    strip, _d, num = name.rpartition("-")
    box = QMessageBox(parent)
    box.setWindowTitle("Terminal number already used")
    box.setIcon(QMessageBox.Question)
    box.setText("%s is already used at %s.\n\nThe lowest number %s has free is %s." % (
        name, where, strip, free))
    use = box.addButton("Use %s" % free, QMessageBox.AcceptRole)
    keep = box.addButton("Keep %s" % num, QMessageBox.AcceptRole)
    box.addButton(QMessageBox.Cancel)
    use.setObjectName("free")
    keep.setObjectName("keep")
    box.setDefaultButton(use)
    box.exec()
    got = box.clickedButton()
    return {use: "free", keep: "keep"}.get(got)


def wire_layers_question(parent):
    """Add wire layers: which of the preset's groups (480 V, 120 V, 24 VDC, Ethernet), each
    listing its layers, sizes and colors; [group names] or None (cancelled)."""
    from . import wirelayers
    dlg = QDialog(parent)
    dlg.setWindowTitle("Add wire layers")
    v = QVBoxLayout(dlg)
    note = QLabel("Layers for the wires of each system, with their gauge and wire color "
                  "(Layers changes them). A layer the project has already is left as it is.")
    note.setWordWrap(True)
    v.addWidget(note)
    boxes = []
    for g, lays in wirelayers.PRESET:
        what = ", ".join("%s%s" % (name, " (%s)" % M.gauge_text(awg) if awg else "")
                         for name, _c, awg, _w in lays)
        b = QCheckBox("%s: %s" % (g, what))
        b.setObjectName("wire_layers_" + g.replace(" ", "").lower())
        b.setChecked(True)
        boxes.append((g, b))
        v.addWidget(b)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    v.addWidget(bb)
    if dlg.exec() != QDialog.Accepted:
        return None
    return [g for g, b in boxes if b.isChecked()]


def import_layers_question(parent, source, rows):
    """Import layers: the file's layers, each ticked to be imported ([(name, layer dict,
    "new" | "same" | "different")]): new ones ticked, ones this project has with other
    settings not (tick to take the file's), ones the same greyed. [names] or None."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Import layers")
    dlg.resize(560, 420)
    v = QVBoxLayout(dlg)
    note = QLabel("The layers of %s. A new one is added as it is there. One this project has "
                  "already, with other settings, takes that file's color, line type, Print, "
                  "gauge and wire color when you tick it; its On and Locked stay as they "
                  "are here. Undo takes the import back." % source)
    note.setWordWrap(True)
    v.addWidget(note)
    table = QTableWidget(len(rows), 3, dlg)
    table.setObjectName("import_layers_table")
    table.setHorizontalHeaderLabels(["Layer", "Wire", "Here"])
    table.verticalHeader().hide()
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    what = {"new": "New", "same": "The same already", "different": "Different here"}
    for r, (name, d, st) in enumerate(rows):
        it = QTableWidgetItem(name)
        flags = Qt.ItemIsUserCheckable | Qt.ItemIsSelectable
        if st != "same":
            flags |= Qt.ItemIsEnabled
        it.setFlags(flags)
        it.setCheckState(Qt.Checked if st == "new" else Qt.Unchecked)
        table.setItem(r, 0, it)
        lay = M.Layer.from_dict(d)
        table.setItem(r, 1, QTableWidgetItem(lay.wire_label()))
        table.setItem(r, 2, QTableWidgetItem(what[st]))
    v.addWidget(table)
    row = QHBoxLayout()
    for label, on in (("Tick all", True), ("Untick all", False)):
        b = QPushButton(label, dlg)
        b.setObjectName("import_layers_" + label.lower().replace(" ", "_"))

        def tick(_c=False, on=on):
            for r in range(table.rowCount()):
                it = table.item(r, 0)
                if it.flags() & Qt.ItemIsEnabled:
                    it.setCheckState(Qt.Checked if on else Qt.Unchecked)
        b.clicked.connect(tick)
        row.addWidget(b)
    row.addStretch(1)
    v.addLayout(row)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText("Import")
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    v.addWidget(bb)
    if dlg.exec() != QDialog.Accepted:
        return None
    return [table.item(r, 0).text() for r in range(table.rowCount())
            if table.item(r, 0).checkState() == Qt.Checked
            and table.item(r, 0).flags() & Qt.ItemIsEnabled]


def assign_part_dialog(parent, parts, brand):
    """Assign part: the parts for the selected devices (the brand's first), a filter, and the
    project's brand: (part id, brand) or None."""
    from PySide6.QtWidgets import QListWidget, QListWidgetItem
    dlg = QDialog(parent)
    dlg.setWindowTitle("Assign part")
    lay = QVBoxLayout(dlg)
    lay.addWidget(QLabel("The part for the selected devices (those using its symbol take it):"))
    find = QLineEdit()
    find.setPlaceholderText("Filter: maker, catalog number, description")
    lay.addWidget(find)
    lst = QListWidget()
    lst.setObjectName("parts")
    for p in parts:
        it = QListWidgetItem("%s   (%s)" % (p.label(), p.symbol))
        it.setData(Qt.UserRole, p.id)
        lst.addItem(it)
    lst.setCurrentRow(0)
    lay.addWidget(lst)

    def narrow(text):
        t = text.strip().lower()
        for i in range(lst.count()):
            it = lst.item(i)
            it.setHidden(bool(t) and t not in it.text().lower())
    find.textChanged.connect(narrow)
    form = QFormLayout()
    brand_box = QLineEdit(brand)
    brand_box.setObjectName("brand")
    brand_box.setPlaceholderText("Allen-Bradley, Siemens...")
    form.addRow("Brand listed first (this project):", brand_box)
    lay.addLayout(form)
    lay.addWidget(_buttons(dlg))
    lst.itemDoubleClicked.connect(lambda _it: dlg.accept())
    if dlg.exec() != QDialog.Accepted or lst.currentItem() is None:
        return None
    return lst.currentItem().data(Qt.UserRole), brand_box.text().strip()


def ladder_dialog(parent, lad, k):
    """A ladder's first rung number (blank: worked out from the page and the ladders before
    it), how many rungs, and their spacing on paper: (first or None, rungs, spacing) or
    None."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Ladder")
    form = QFormLayout(dlg)
    first = QLineEdit("" if lad.first is None else str(lad.first))
    first.setObjectName("ladder_first")
    first.setPlaceholderText("worked out: %s" % (lad.number(0) or "from the page"))
    first.setToolTip("Blank: carries on from the page (600 on page 6) and the ladder to its "
                     "left. A number: this ladder's first rung, whatever the page")
    form.addRow("First rung number", first)
    rungs = QSpinBox()
    rungs.setObjectName("ladder_rungs")
    rungs.setRange(1, 999)
    rungs.setValue(lad.rungs)
    form.addRow("Rungs", rungs)
    spacing = QDoubleSpinBox()
    spacing.setObjectName("ladder_spacing_one")
    spacing.setDecimals(4)
    spacing.setRange(0.0625, 10)
    spacing.setSuffix(" in")
    spacing.setValue(lad.spacing / k)
    form.addRow("Rung spacing (on paper)", spacing)
    form.addRow(_buttons(dlg))
    while True:
        if dlg.exec() != QDialog.Accepted:
            return None
        t = first.text().strip()
        if not t:
            return None, rungs.value(), spacing.value()
        try:
            return int(t), rungs.value(), spacing.value()
        except ValueError:
            QMessageBox.warning(parent, "Ladder", "Type the first rung number as a whole "
                                                  "number (603), or leave it blank.")


def title_blocks_dialog(parent, lib):
    """Title blocks...: the ready-made title blocks and the ones saved in the library; Use
    returns the name of the one picked, Delete takes one of yours out of the library (asked
    first). None when closed (the owner, 0.22.4: "I should be able to save as a new title block
    and then select default ones or different variations I've made")."""
    from PySide6.QtWidgets import QListWidget, QListWidgetItem
    from . import titleblocks as TB
    dlg = QDialog(parent)
    dlg.setWindowTitle("Title blocks")
    lay = QVBoxLayout(dlg)
    lay.addWidget(QLabel("Pick a title block for this project: a ready-made one, or one you "
                         "saved (Edit title block, Save as title block...). It goes where it "
                         "was made for: the corner, a strip down the right or along the bottom. "
                         "Undo puts the old one back."))
    lst = QListWidget()
    lst.setObjectName("title_block_list")
    lay.addWidget(lst)
    got = {}

    def fill():
        lst.clear()
        for name, built in TB.names(lib):
            it = QListWidgetItem(name + ("  (ready-made)" if built else ""))
            it.setData(Qt.UserRole, (name, built))
            lst.addItem(it)
        lst.setCurrentRow(0)
    fill()
    row = QHBoxLayout()
    use = QPushButton("Use")
    use.setObjectName("use")
    delete = QPushButton("Delete")
    delete.setObjectName("delete")
    close = QPushButton("Close")
    for b in (use, delete):
        row.addWidget(b)
    row.addStretch(1)
    row.addWidget(close)
    lay.addLayout(row)

    def picked():
        it = lst.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def on_use():
        p = picked()
        if p is not None:
            got["name"] = p[0]
            dlg.accept()

    def on_delete():
        p = picked()
        if p is None or p[1]:
            return
        if QMessageBox.question(dlg, "Title blocks", "Delete the title block %s from your "
                                "library? Projects using it keep their copy." % p[0],
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            TB.delete(lib, p[0])
        except (OSError, ValueError) as ex:
            QMessageBox.warning(dlg, "Title blocks", "Couldn't delete it:\n%s" % ex)
        fill()

    def on_row(_i):
        p = picked()
        delete.setEnabled(bool(p and not p[1]))
    use.clicked.connect(on_use)
    delete.clicked.connect(on_delete)
    close.clicked.connect(dlg.reject)
    lst.currentRowChanged.connect(on_row)
    lst.itemDoubleClicked.connect(lambda _it: on_use())
    on_row(0)
    dlg.resize(520, 380)
    if dlg.exec() != QDialog.Accepted:
        return None
    return got.get("name")


def _on(settings, key, default):
    v = settings.value(key, default) if settings is not None else default
    return str(v).lower() not in ("false", "0", "")


def simplify_dialog(parent, count, show, settings=None):
    """Modify > Simplify... (0.35): duplicates and overlaps, small details under a size, only
    the outline and its mounting holes. show(opts) works it out and selects what would go
    (a Plan), each time a choice changes. Returns the options for simplify.plan, or None.
    The choices are kept for next time (settings)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Simplify")
    form = QFormLayout(dlg)
    form.addRow(QLabel("Removes detail from the %d selected object(s), such as a drawing from a "
                       "manufacturer's website. What would go is selected on the drawing. "
                       "Blocks and wires are left alone. Undo puts it all back." % count))
    dupes = QCheckBox("Duplicates and overlaps (the picture doesn't change)")
    dupes.setToolTip("Lines, polylines, arcs and circles drawn twice keep one; lines lying over "
                     "each other or along one line become one line; pieces of no size go.")
    dupes.setChecked(_on(settings, "simplify_dupes", True))
    form.addRow("", dupes)
    small = QCheckBox("Small details, smaller than")
    small.setToolTip("Pieces joined end to end make a part; a part or circle smaller than this, "
                     "both across and up and down, goes: screw threads, tiny fillets, logos, "
                     "small holes. A curve brought in as many short lines counts as one part.")
    small.setChecked(_on(settings, "simplify_small", False))
    size = QDoubleSpinBox()
    size.setDecimals(3)
    size.setRange(0.001, 1000.0)
    size.setSuffix(" in")
    try:
        size.setValue(float(settings.value("simplify_size", 0.1)) if settings is not None
                      else 0.1)
    except (TypeError, ValueError):     # (a setting that isn't a number: the default)
        size.setValue(0.1)
    row = QHBoxLayout()
    row.addWidget(small)
    row.addWidget(size)
    form.addRow("", row)
    outline = QCheckBox("Outline only (keeps the outside shape and its mounting holes)")
    outline.setToolTip("Keeps what can be seen from outside the drawing, and circles near its "
                       "edge with nothing drawn inside them (mounting holes); removes the rest "
                       "inside it, lines, texts and hatches. For a panel footprint.")
    outline.setChecked(_on(settings, "simplify_outline", False))
    form.addRow("", outline)
    offer = QCheckBox("Offer after each Import DXF or PDF")
    offer.setChecked(_on(settings, "simplify_after_import", True))
    form.addRow("", offer)
    said = QLabel()
    form.addRow(said)

    def opts():
        return {"dupes": dupes.isChecked(),
                "small": size.value() if small.isChecked() else None,
                "outline": outline.isChecked()}

    def again(*_a):
        got = show(opts())
        n = len(got.remove) - len(got.add)
        said.setText("Removes %d of %d object(s)%s" % (
            n, count, (": " + got.say()) if got.say() else ""))
    for w in (dupes, small, outline):
        w.toggled.connect(again)
    size.valueChanged.connect(again)
    again()
    form.addRow(_buttons(dlg))
    ok = dlg.exec() == QDialog.Accepted
    if settings is not None:
        settings.setValue("simplify_after_import", offer.isChecked())
    if not ok:
        return None
    if settings is not None:
        settings.setValue("simplify_dupes", dupes.isChecked())
        settings.setValue("simplify_small", small.isChecked())
        settings.setValue("simplify_size", size.value())
        settings.setValue("simplify_outline", outline.isChecked())
    return opts()
