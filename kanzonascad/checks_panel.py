"""The Check project panel (0.34): every problem checks.py finds in the project, a row each,
errors first, in a panel docked at the bottom of the window as Trace is. A click on a row (or
Enter, or Up and Down through them) goes there: its sheet shown, what it is about selected and
centered. The Checks button turns each check on or off (kept in the project, one Undo step)
and sets the smallest text height not warned about. A row's right-click menu marks its problem
OK (meant as drawn: no longer listed) or, shown again through the Checks button, not OK; with
rows selected (Shift, Ctrl), all of them at once. While
it is open the list follows the project, made again shortly after each change. A mixin of MainWindow (main_window.py), as
trace_panel.py is."""

from PySide6.QtCore import QItemSelectionModel, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QDockWidget, QHBoxLayout,
                               QInputDialog, QMenu, QPushButton, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from . import checks
from .fit_label import FitLabel
from .trace_panel import LEAST, set_up_rows

NAME = "Check project"
COLUMNS = ("Level", "Where", "Problem")
REFRESH_MS = 300                # the list made again this long after the last change
COLORS = {checks.ERROR: "#d32f2f", checks.WARNING: "#e08a00", checks.INFO: "#1976d2"}
OK_COLOR = "#808080"


class ProblemTable(QTreeWidget):
    """The problems, one a row; a click, Enter, or moving to a row with the keys asks to go
    to it."""
    goRequested = Signal(object)
    markRequested = Signal(object, bool)    # ([Problem], OK or not)

    def __init__(self):
        super().__init__()
        set_up_rows(self, COLUMNS, (90, 150))
        # (several rows picked, Shift for a run of them and Ctrl one by one, then marked OK
        # at once from the right-click menu: the owner, Dec 13 2026)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context)
        self.itemClicked.connect(self._clicked)
        self._keyed = False
        self._click_keys = Qt.NoModifier
        self.currentItemChanged.connect(self._moved)
        from .typing_focus import KEEPS_ENTER
        self.setProperty(KEEPS_ENTER, True)     # (its Enter, not the command line's)

    def mousePressEvent(self, ev):
        # (the keys held for this click, from the click itself: Qt's own record of the keys
        # held stays stale when a key's release went elsewhere, and every click was a Ctrl one)
        self._click_keys = ev.modifiers()
        super().mousePressEvent(ev)

    def _clicked(self, it, _c):
        # (a click with Shift or Ctrl picks rows; a plain click goes to the row)
        keys, self._click_keys = self._click_keys, Qt.NoModifier
        if not keys & (Qt.ShiftModifier | Qt.ControlModifier):
            self.goRequested.emit(it.data(0, Qt.UserRole))

    def picked(self, it):
        """The problems the right-click on row it is for: every row selected when it is one
        of them, else it alone."""
        rows = self.selectedItems() if it.isSelected() else [it]
        return [p for p in (r.data(0, Qt.UserRole) for r in rows) if p is not None]

    def context_menu(self, it):
        """The menu of a row: Mark as OK, or Not OK for one marked; for every row selected
        when the row is one of them (those not marked yet, or those marked)."""
        m = QMenu(self)
        p = it.data(0, Qt.UserRole)
        if p is None:
            return m
        those = [x for x in self.picked(it) if x.ok == p.ok]
        n = "" if len(those) == 1 else " %d" % len(those)
        if p.ok:
            a = m.addAction("Not OK%s (list %s again)" % (n, "it" if not n else "them"))
            a.setObjectName("check_not_ok")
        else:
            a = m.addAction("Mark%s as OK" % n)
            a.setObjectName("check_mark_ok")
        a.setToolTip("Meant as drawn: no longer listed (Checks, Show problems marked OK "
                     "shows it again)")
        a.triggered.connect(lambda _c=False, ps=those, ok=not p.ok:
                            self.markRequested.emit(ps, ok))
        return m

    def _context(self, pos):
        it = self.itemAt(pos)
        if it is not None:
            self.context_menu(it).exec(self.viewport().mapToGlobal(pos))

    def _moved(self, it, _was):
        if self._keyed and it is not None:
            self.goRequested.emit(it.data(0, Qt.UserRole))

    def keyPressEvent(self, e):
        it = self.currentItem()
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and it is not None:
            self.goRequested.emit(it.data(0, Qt.UserRole))
            e.accept()
            return
        self._keyed = e.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown,
                                  Qt.Key_Home, Qt.Key_End)
        try:
            super().keyPressEvent(e)
        finally:
            self._keyed = False


class ChecksPanel(QWidget):
    """The header (how many of each, the Checks and Check again buttons) over the table."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        top = QHBoxLayout()
        self.head = FitLabel("")
        top.addWidget(self.head, 1)
        self.which = QToolButton()
        self.which.setText("Checks")
        self.which.setPopupMode(QToolButton.InstantPopup)
        self.which.setObjectName("checks_which")
        self.menu = QMenu(self.which)
        self.which.setMenu(self.menu)
        top.addWidget(self.which)
        self.again = QPushButton("Check again")
        self.again.setObjectName("checks_again")
        top.addWidget(self.again)
        lay.addLayout(top)
        self.table = ProblemTable()
        lay.addWidget(self.table, 1)

    def show_problems(self, project, problems, n_ok=0):
        """The rows (problems marked OK among them, grayed, when shown); n_ok: how many are
        marked OK, shown or not."""
        n = checks.counts(problems)
        ok = ", %d marked OK" % n_ok if n_ok else ""
        if not any(not p.ok for p in problems):
            self.head.setText("No problems found" + ok)
        else:
            parts = [(n[checks.ERROR], "error"), (n[checks.WARNING], "warning"),
                     (n[checks.INFO], "information")]
            self.head.setText(", ".join("%d %s%s" % (c, w, "s" if c != 1 and w != "information"
                                                     else "") for c, w in parts) + ok)
        t = self.table
        # (the place in the list kept when it is made again: the owner, Dec 13 2026, "if I
        # mark something as ok down lower, after I mark it as ok, it goes back up to the top".
        # The row that was current stays current, or, when it went (marked OK), the one now in
        # its place, the next one down; the rows selected that are still there stay selected)
        bar = t.verticalScrollBar().value()
        cur = t.currentItem()
        at = t.indexOfTopLevelItem(cur) if cur is not None else -1
        cur_key = _key(cur)
        picked = {_key(x) for x in t.selectedItems()} - {None}
        t.setUpdatesEnabled(False)
        t.blockSignals(True)
        try:
            t.clear()
            rows = []
            for p in problems:
                level = checks.LEVEL_NAMES[p.level] + (" (OK)" if p.ok else "")
                it = QTreeWidgetItem([level, checks.where(project, p.sheet, p.box), p.text])
                if p.ok:
                    for c in range(len(COLUMNS)):
                        it.setForeground(c, QBrush(QColor(OK_COLOR)))
                else:
                    it.setForeground(0, QBrush(QColor(COLORS[p.level])))
                it.setData(0, Qt.UserRole, p)
                it.setToolTip(2, "%s: %s" % (checks.TITLES[p.check], p.text))
                rows.append(it)
            t.addTopLevelItems(rows)
            if rows and at >= 0:
                keys = [_key(it) for it in rows]
                i = keys.index(cur_key) if cur_key in keys else min(at, len(rows) - 1)
                t.setCurrentItem(rows[i], 0, QItemSelectionModel.NoUpdate)
                for it, k in zip(rows, keys):
                    if k in picked:
                        it.setSelected(True)
                if not t.selectedItems():
                    rows[i].setSelected(True)
            t.verticalScrollBar().setValue(bar)
        finally:
            t.blockSignals(False)
            t.setUpdatesEnabled(True)


def _key(it):
    """What a row is about (checks.Problem.key), None for no row."""
    p = it.data(0, Qt.UserRole) if it is not None else None
    return p.key() if p is not None else None


class Checking:
    """MainWindow's Check project: the dock, the list, the checks turned on or off, going to a
    row."""

    def _build_checks(self):
        self.checks_panel = ChecksPanel()
        self.checks_panel.table.goRequested.connect(self.checks_go)
        self.checks_panel.table.markRequested.connect(self.mark_ok)
        self.checks_show_ok = False         # (the problems marked OK listed too, grayed)
        self.checks_panel.again.clicked.connect(self.checks_refresh)
        self.checks_panel.menu.aboutToShow.connect(self._checks_menu)
        dock = self.checks_dock = QDockWidget(NAME, self)
        dock.setObjectName("checks")
        dock.setWidget(self.checks_panel)
        dock.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.LeftDockWidgetArea |
                             Qt.RightDockWidgetArea)
        dock.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable |
                         QDockWidget.DockWidgetFloatable)
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)
        self.splitDockWidget(dock, self.cmd_dock, Qt.Vertical)
        dock.hide()
        dock.visibilityChanged.connect(self._checks_shown)
        self._checks_project = None         # (the project listed)
        self._checks_timer = QTimer(self, singleShot=True, interval=REFRESH_MS)
        self._checks_timer.timeout.connect(self.checks_refresh)

    def check_project(self, _checked=False):
        """Check project: the panel opened (or brought to the front) and filled with what the
        checks find now. Returns the problems listed."""
        dock = self.checks_dock
        dock.show()
        dock.raise_()
        got = self.checks_refresh()
        self.checks_panel.table.setFocus()
        return got

    def checks_refresh(self):
        """The list made again for the project shown. Returns the problems listed."""
        self._checks_timer.stop()
        v = self.view()
        if v is None:
            self._checks_project = None
            self.checks_panel.show_problems(None, [])
            self.checks_panel.head.setText("No project open")
            return []
        p = v.project
        every = checks.run(p, marked=True)
        got = [x for x in every if not x.ok]
        self._checks_project = p
        self.checks_panel.show_problems(p, every if self.checks_show_ok else got,
                                        len(every) - len(got))
        return got

    def _checks_changed(self, project):
        """The project changed: the list made again (once, shortly) while it is shown."""
        if self.checks_dock.isVisible():
            self._checks_timer.start()

    def _checks_shown(self, on):
        if on:
            self._checks_timer.start()      # (changes made while it was closed)

    def _checks_menu(self):
        """The Checks button's menu: each check, ticked when on, then the minimum text
        height."""
        m = self.checks_panel.menu
        m.clear()
        v = self.view()
        if v is None:
            m.addAction("No project open").setEnabled(False)
            return
        off = checks.checks_off(v.project)
        for key, title, _level in checks.CHECKS:
            a = m.addAction(title)
            a.setCheckable(True)
            a.setChecked(key not in off)
            a.setObjectName("check_" + key)
            a.toggled.connect(lambda on, k=key: self.set_check(k, on))
        m.addSeparator()
        a = m.addAction("Show problems marked OK (%d)" % len(checks.marked_ok(v.project)))
        a.setCheckable(True)
        a.setChecked(self.checks_show_ok)
        a.setObjectName("check_show_ok")
        a.toggled.connect(self.show_marked_ok)
        a = m.addAction("Minimum text height (%s\")..." % (
            "%g" % checks.min_text(v.project)))
        a.setObjectName("check_min_text")
        a.triggered.connect(self._ask_min_text)

    def set_check(self, key, on):
        """A check turned on or off in the project shown (one Undo step)."""
        v = self.view()
        if v is None or v.project.read_only:
            return False
        off = checks.checks_off(v.project)
        if (key not in off) == bool(on):
            return False
        off = off - {key} if on else off | {key}
        with v.project.edit("Checks: %s %s" % (checks.TITLES[key], "on" if on else "off")) as ed:
            ed.project_settings({"checks_off": sorted(off)})
        self.checks_refresh()
        return True

    def show_marked_ok(self, on):
        """The problems marked OK listed too (grayed, to be marked not OK) or not."""
        self.checks_show_ok = bool(on)
        self.checks_refresh()

    def mark_ok(self, problems, ok=True):
        """Problems marked OK (no longer listed) or not OK, in the project shown (one Undo
        step). Returns whether anything changed."""
        v = self.view()
        if v is None or v.project.read_only or not problems:
            return False
        was = checks.marked_ok(v.project)
        now = checks.with_marks(v.project, problems, ok)
        if now == was:
            return False
        with v.project.edit("Check project: %s" % ("marked OK" if ok else "not OK")) as ed:
            ed.project_settings({"checks_ok": now})
        self._say("%d problem%s %s" % (len(problems), "" if len(problems) == 1 else "s",
                                       "marked OK: no longer listed (Checks, Show problems "
                                       "marked OK lists them again)" if ok
                                       else "listed again"))
        self.checks_refresh()
        return True

    def set_min_text(self, value):
        """The smallest text height on paper not warned about (one Undo step)."""
        v = self.view()
        if v is None or v.project.read_only or value <= 0:
            return False
        with v.project.edit("Minimum text height") as ed:
            ed.project_settings({"min_text_height": float(value)})
        self.checks_refresh()
        return True

    def _ask_min_text(self):
        v = self.view()
        if v is None:
            return
        value, ok = QInputDialog.getDouble(self, NAME, "Warn about text printing smaller than "
                                           "(inches on paper):", checks.min_text(v.project),
                                           0.01, 1.0, 3)
        if ok:
            self.set_min_text(value)

    def checks_go(self, problem):
        """Go to a row's problem: its sheet shown, what it is about selected and centered (a
        problem of the whole project is said on the command line). Returns whether it went."""
        v = self.view()
        if problem is None or v is None or self._checks_project is not v.project:
            return False
        if problem.sheet is None:
            self._say(problem.text)
            return False
        s = v.project.sheet_by_id(problem.sheet.id)
        if s is None:
            self._say("That sheet isn't there any more (the list is made again)")
            self.checks_refresh()
            return False
        ids = {i for i in problem.ids if i in s.entities}
        if problem.ids and not ids:
            self._say("That isn't there any more (the list is made again)")
            self.checks_refresh()
            return False
        if v.cmd is not None:
            v.cancel()
        if s.id != v.sheet_id:
            self._leave_title_block(v)
            v.show_sheet(s.id)
        v.set_selection(ids)
        k = s.k()
        if problem.box is not None:
            v.zoom_to(problem.box, (LEAST[0] * k, LEAST[1] * k))
        self._say(problem.text)
        return True
