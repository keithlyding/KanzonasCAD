"""The main window: menus and the ribbon (the same look as KanzonasPDF), one tab per open
project, the Sheets panel, the command line and the status bar with the drafting aids."""

import json
import os
import sys
import time

from PySide6.QtCore import Qt, QMimeData, QTimer, QByteArray, QPoint, QItemSelectionModel
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QGuiApplication
from PySide6.QtWidgets import (QMainWindow, QTabWidget, QDockWidget, QListWidget,
                               QListWidgetItem, QFileDialog, QMessageBox, QLabel, QToolBar,
                               QToolButton, QComboBox, QMenu, QApplication,
                               QDialog, QVBoxLayout, QTextBrowser, QDialogButtonBox, QWidget,
                               QTabBar, QAbstractItemView, QSizePolicy)

from . import __version__
from . import commands as C
from . import dialogs
from . import geometry as G
from . import fileio
from . import model as M
from . import theme
from .block_window import BlockEditing, is_block_doc
from .tb_window import TitleBlockEditing, is_tb_doc
from .trace_panel import Tracing
from .checks_panel import Checking
from .props_panel import Properties
from .locking import Locking, is_read_only, READ_ONLY_SAVE
from . import where_used
from . import wirelayers
from .commandline import CommandLine
from .render import MISSING_COLOR, install_text_measure
from .view import CadView

APP = "KanzonasCAD"


def app_title():
    """'KanzonasCAD', or 'KanzonasCAD (portable)' when run from a portable folder."""
    from . import paths
    return APP + " (portable)" if paths.is_portable() else APP


CLIP_MIME = "application/x-kanzonascad-entities"
CLIP_TEXT = "KanzonasCAD objects:"      # the same data as plain text (see hand_over_clipboard)
MAX_RECENT = 10
AUTOSAVE_MINUTES = 5
# (the digits of a tag's or wire number's count, in the questions and messages about them)
DIGIT_WORDS = {2: "Two-digit", 3: "Three-digit", 4: "Four-digit"}
NUMBER_WORDS = {2: "two", 3: "three", 4: "four"}


def hand_over_clipboard():
    """Before quitting: put objects this app copied back on the clipboard as plain text that
    Qt itself owns. Qt for Python crashes at exit while the clipboard holds data made in
    Python (seen on Linux and Windows); the text keeps the objects pasteable in a
    KanzonasCAD started later (paste reads it)."""
    cb = QGuiApplication.clipboard()
    mime = cb.mimeData()
    if mime is not None and mime.hasFormat(CLIP_MIME):
        cb.setText(CLIP_TEXT + bytes(mime.data(CLIP_MIME)).decode("utf-8"))


class Document(QWidget):
    """One open project in a tab."""

    def __init__(self, project):
        super().__init__()
        self.project = project
        self.view = CadView(project)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)

    @property
    def autosave_key(self):
        """The project's autosave copy's name (its path once saved): one for every window
        showing the project."""
        k = getattr(self.project, "autosave_key", None)
        if k is None:
            import uuid
            k = self.project.autosave_key = "untitled-" + uuid.uuid4().hex
        return k

    @autosave_key.setter
    def autosave_key(self, key):
        self.project.autosave_key = key

    def name(self):
        if is_block_doc(self):                  # (a block editor: Edit block...)
            return "Block: %s" % self.block_session.name
        if is_tb_doc(self):                     # (Edit title block)
            return "Title block: %s" % self.tb_source.name()
        if self.project.path:
            return os.path.splitext(os.path.basename(self.project.path))[0]
        return "Untitled"

    def title(self):
        """Its tab's and window's title: the name, "*" with unsaved changes, "(read-only)"
        when it is open for editing elsewhere (locking.py)."""
        return self.name() + ("*" if self.project.is_modified() else "") + (
            " (read-only)" if is_read_only(self.project) else "")


class DetachTabBar(QTabBar):
    """The project tabs' bar: a tab dragged away from it and let go moves to a window of its
    own there, or into the KanzonasCAD window it is let go over (as a browser's tabs)."""
    AWAY = 40                   # pixels from the bar that count as away

    def __init__(self, win):
        super().__init__()
        self.win = win
        self._pressed = None    # the tab's page pressed on

    def mousePressEvent(self, e):
        i = self.tabAt(e.position().toPoint())
        self._pressed = self.win.tabs.widget(i) if e.button() == Qt.LeftButton and i >= 0 \
            else None
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        page, self._pressed = self._pressed, None
        super().mouseReleaseEvent(e)
        if page is None or e.button() != Qt.LeftButton:
            return
        a = self.AWAY
        if not self.rect().adjusted(-a, -a, a, a).contains(e.position().toPoint()):
            self.win.tab_dropped(page, e.globalPosition().toPoint())


class ProjectTabs(QTabWidget):
    """One tab per open project (or another window on one: Open this sheet in a new window)."""

    def __init__(self, win):
        super().__init__()
        self.setTabBar(DetachTabBar(win))


class StayOpenMenu(QMenu):
    """A menu that stays open while its tick boxes are clicked (the running snaps: several
    are set in one go). A tick box, or an action marked stay_open, does its work and leaves
    the menu up; anything else closes it, as usual, and so do a click outside it and Esc.
    The click outside only closes it: it doesn't go on to the drawing (the owner, 0.18.2: "I
    have to re click osnap, otherwise it will register the click on the drawing and put my
    object wherever I clicked"; Windows passes that click on unless told not to)."""

    def __init__(self, *a):
        super().__init__(*a)
        self.setAttribute(Qt.WA_NoMouseReplay)

    def _keeps_open(self, a):
        return a is not None and a.isEnabled() and not a.isSeparator() and \
            (a.isCheckable() or a.property("stay_open"))

    def mouseReleaseEvent(self, e):
        a = self.actionAt(e.position().toPoint())
        if self._keeps_open(a):
            a.trigger()
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        a = self.activeAction()
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and self._keeps_open(a):
            a.trigger()
            e.accept()
            return
        super().keyPressEvent(e)


def _kind_name(dxftype):
    """A DXF object type in words, for the import message."""
    t = dxftype.replace(" (unreadable)", "")
    name = {"3DSOLID": "3D solids", "REGION": "regions", "BODY": "bodies", "IMAGE": "pictures",
            "OLE2FRAME": "embedded objects", "ACAD_TABLE": "tables", "MLINE": "multilines",
            "WIPEOUT": "wipeouts", "ACAD_PROXY_ENTITY": "AutoCAD add-on objects",
            "HATCH": "hatches", "POLYLINE": "polylines", "TOLERANCE": "tolerances",
            "XLINE": "construction lines", "RAY": "rays", "SHAPE": "shapes",
            "VIEWPORT": "viewports", "MESH": "meshes"}.get(t, t.lower())
    return name + (" (unreadable)" if t != dxftype else "")


def _simplified_hatches(rep):
    """The import report's sentence on hatches drawn with a simpler pattern than their own
    (KanzonasCAD draws a pattern as one family of solid lines), or "" when there were none."""
    got = rep.get("simplified") or {}
    if not got:
        return ""
    n = sum(got.values())
    names = ", ".join("%s (%d)" % kv for kv in sorted(got.items()))
    return ("%d hatch%s came in with plain lines in place of %s pattern: %s. KanzonasCAD draws "
            "a pattern as one set of evenly spaced solid lines; their outlines are as they were."
            % (n, "" if n == 1 else "es", "its" if n == 1 else "their", names))


def _scale_name(name, val):
    tmp = M.Sheet()
    tmp.scale, tmp.scale_name = val, name
    return tmp.scale_text()


def copy_title(title, taken):
    """A duplicated sheet's title (the owner, 0.21.2: "instead of adding "copy", can you make it
    say -2, -3"): the title with the next number after it that no sheet has, "Motors" ->
    "Motors-2", then "Motors-3"; a title already ending in a number counts on from it, its
    dash kept as written ("480 Distribution - 1" -> "480 Distribution - 2"). An untitled sheet's
    copy is untitled too."""
    import re
    title = (title or "").strip()
    if not title:
        return ""
    m = re.match(r"^(.*?)(\s*-\s*)(\d+)$", title)
    base, dash, n = (m.group(1), m.group(2), int(m.group(3))) if m else (title, "-", 1)
    names = {t.strip().lower() for t in taken if t}
    n += 1
    while ("%s%s%d" % (base, dash, n)).lower() in names:
        n += 1
    return "%s%s%d" % (base, dash, n)


def hover_text(e):
    """The status bar's words for the object under the mouse: a symbol's or footprint's tag
    (else its block's name) and its insertion point, X and Y in inches ("CR101  X 6.250
    Y 4.500"); "" for anything else."""
    if not isinstance(e, M.Insert) or e.defn is None:
        return ""
    name = e.attrs.get("TAG", "").strip() or e.block_name
    return "%s  X %.3f  Y %.3f" % (name, e.pos[0], e.pos[1])


class MainWindow(BlockEditing, TitleBlockEditing, Tracing, Checking, Properties, Locking,
                 QMainWindow):
    _sweep_due = False      # (a gcpolicy.sweep waits for the event loop: tabs were closed)

    @staticmethod
    def _sweep_soon():
        if not MainWindow._sweep_due:
            MainWindow._sweep_due = True
            QTimer.singleShot(0, MainWindow._sweep)

    @staticmethod
    def _sweep():
        from . import gcpolicy
        MainWindow._sweep_due = False
        gcpolicy.sweep()

    def __init__(self, family=None):
        """family: the windows this one opens projects and sheets with (a window from Open
        this sheet in a new window joins its opener's); the first is the main one, which
        keeps the window's place and closes the others with it."""
        super().__init__()
        # (the last Cut: its clipboard's token, project, sheet id and object ids, until its
        # first paste, a move: paste_moves)
        self._cut = None
        self.family = family if family is not None else []
        self.family.append(self)
        install_text_measure()
        from . import no_wheel
        no_wheel.install()              # (the wheel never changes a number box or a list)
        from . import gcpolicy
        # (no long stalls from Python's collector: gcpolicy.py)
        gcpolicy.install(lambda f: QTimer.singleShot(0, f))
        from . import paths
        # (portable: settings.ini in the data folder beside the program, not the registry)
        self.settings = paths.settings()
        self.setWindowTitle(app_title())
        self.setAcceptDrops(True)       # (DXF, DWG and projects dragged in from Explorer)
        from . import sheet_cycle
        self.sheet_cycler = sheet_cycle.install(self)   # (Ctrl+Tab, Ctrl+` through the sheets)
        self.resize(1400, 900)
        self._untitled = 0

        self.tabs = ProjectTabs(self)
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.setCentralWidget(self.tabs)

        self.cmdline = CommandLine()
        self.cmdline.otherCommand.connect(self._other_command)
        self.cmdline.commands = self._command_entries
        dock = self.cmd_dock = QDockWidget("Command line", self)
        dock.setObjectName("command_line")
        dock.setWidget(self.cmdline)
        dock.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable)
        dock.setTitleBarWidget(QWidget())
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)
        from . import typing_focus, dialog_keys
        self._typing_filter = typing_focus.install(self)
        dialog_keys.install()

        self.sheet_list = QListWidget()
        # (Ctrl+click and Shift+click pick several sheets, for Print)
        self.sheet_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.sheet_list.itemClicked.connect(self._sheet_clicked)
        self.sheet_list.itemDoubleClicked.connect(lambda _i: self.sheet_properties())
        self.sheet_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.sheet_list.customContextMenuRequested.connect(self._sheet_menu)
        # (drag sheets to put them in order, as KanzonasPDF's pages, while the lock above the
        # list is open; locked to start, remembered: the owner, Dec 3 2026, "Moving sheets up
        # is kind of a pain... I'd like to be able to click and drag it, like the way
        # KanzonasPDF's works, where it can be locked and unlocked")
        self.sheet_list.setDefaultDropAction(Qt.MoveAction)
        self.sheet_list.setDropIndicatorShown(True)
        self.sheet_list.model().rowsMoved.connect(self._sheets_dragged)
        self._sheet_order_due = False
        self.sheet_lock = QToolButton()
        self.sheet_lock.setObjectName("sheet_lock")
        self.sheet_lock.setCheckable(True)
        self.sheet_lock.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.sheet_lock.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.sheet_lock.toggled.connect(self._set_sheets_locked)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(2)
        sl.addWidget(self.sheet_lock)
        sl.addWidget(self.sheet_list)
        sd = self.sheet_dock = QDockWidget("Sheets", self)
        sd.setObjectName("sheets")
        sd.setWidget(side)
        self.addDockWidget(Qt.LeftDockWidgetArea, sd)
        locked = self.settings.value("sheets_locked", "true") != "false"
        self.sheet_lock.setChecked(locked)
        self._set_sheets_locked(locked)
        self.resizeDocks([sd], [200], Qt.Horizontal)
        self._build_trace()             # (Trace, Ctrl+E: docked, hidden to start)
        self._build_checks()            # (Check project: docked, hidden to start)
        self._build_props()             # (Properties, Ctrl+1: docked at the right, hidden)

        from .library import Library
        from .library_panel import LibraryPanel
        from .paths import follow_drive
        self.library = Library(follow_drive(self.settings.value("library_folder", "") or "")
                               or None,
                               follow_drive(self.settings.value("library_folder2", "") or "")
                               or None)
        self.library.save_second = self.library.second is not None and \
            self.settings.value("library_save_second", False) in (True, "true", "1", 1)
        self.library_panel = LibraryPanel(self.library)
        self.library_panel.insertRequested.connect(self.insert_block)
        self.library_panel.propertiesRequested.connect(self.block_properties)
        self.library_panel.editRequested.connect(self.edit_block)
        self.library_panel.duplicateRequested.connect(self.duplicate_block)
        # (a shared library synced in from elsewhere while this is open: library_watch)
        from .library_watch import LibraryWatcher
        self.library_watch = LibraryWatcher(self.library, self)
        self.library_watch.changed.connect(self.library_changed)
        QApplication.instance().applicationStateChanged.connect(self.library_watch.app_state)
        # a popup, as AutoCAD Electrical's icon menu: the drawing keeps the whole width
        dlg = self.library_dialog = QDialog(self, Qt.Tool)
        dlg.setWindowTitle("Library")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(self.library_panel)
        dlg.resize(520, 620)
        geo = self.settings.value("library_geometry")
        if isinstance(geo, QByteArray):
            dlg.restoreGeometry(geo)

        self._build_actions()
        for act in self.acts.values():
            # (an on/off item shows a check box in the menus: with its icon there, most styles
            # show the state only as a faint frame around the icon; the ribbon keeps the icon)
            if act.isCheckable():
                act.setIconVisibleInMenu(False)
        self._build_menus()
        self._build_ribbon()
        self._build_status()
        self.acts["black"].blockSignals(True)
        self.acts["black"].setChecked(self.settings.value("black_drawing", True) in (True, "true"))
        self.acts["black"].blockSignals(False)
        self._apply_theme(self.settings.value("theme", "light"), save=False)

        geo = self.settings.value("geometry") if self.is_main() else None
        if isinstance(geo, QByteArray):
            self.restoreGeometry(geo)
        state = self.settings.value("window_state")
        if isinstance(state, QByteArray):
            self.restoreState(state)
        self.acts["auto_updates"].setChecked(self._auto_updates_on())
        self._update_ui()
        self.autosave_timer = QTimer(self, interval=AUTOSAVE_MINUTES * 60 * 1000)
        self.autosave_timer.timeout.connect(self.autosave)
        self._set_autosave_timer()

    # ============================================================================================
    # actions
    # ============================================================================================
    def _act(self, key, text, slot=None, shortcut=None, icon=None, checkable=False, tip=None,
             local=False, label=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcuts([QKeySequence(s) for s in
                            (shortcut if isinstance(shortcut, (list, tuple)) else [shortcut])])
            if local:
                # only while the drawing has focus (the command line keeps its own Ctrl+C...)
                a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
                self.tabs.addAction(a)
            else:
                self.addAction(a)
        a.setCheckable(checkable)
        if slot is not None:
            (a.toggled if checkable else a.triggered).connect(slot)
        if tip:
            a.setToolTip(tip)
        a.setProperty("icon_key", icon or key)
        if label:
            a.setIconText(label)
        self.acts[key] = a
        return a

    def _cmd_act(self, key, text, cls, label=None):
        name = cls.name
        self.__dict__.setdefault("_cmd_keys", {})[name] = key
        aliases = C.COMMANDS[name][1]
        tip = "%s (%s)" % (text.replace("&", ""), ", ".join([name] + aliases))
        return self._act(key, text, lambda: self._run(cls), tip=tip, label=label)

    def _escape(self):
        """Esc anywhere in the window (the layer box, the Sheets list, a tab...), not only in
        the drawing: what it does there (the command cancelled, else nothing selected), and
        the keyboard back to the drawing (the owner, 0.16: after the ribbon, Esc never
        deselected until the drawing was clicked)."""
        v = self.view()
        if self.cmdline.edit.text():
            # (what was typed first, and the list of commands with it; Esc again cancels:
            # help/SPEC.md in Kanzonas-Site)
            self.cmdline.edit.clear()
            self.cmdline.hide_list()
            return
        if v is not None:
            v.escape()
            v.setFocus()

    def _build_actions(self):
        self.acts = {}
        A = self._act
        esc = QAction("Cancel", self)
        esc.setShortcut(QKeySequence(Qt.Key_Escape))
        esc.setShortcutContext(Qt.WindowShortcut)
        esc.triggered.connect(self._escape)
        self.addAction(esc)
        A("new", "&New project", self.new_project, "Ctrl+N", label="New")
        A("new_template", "New project from &template...", self.new_from_template,
          icon="new", label="From template")
        A("save_template", "Save as te&mplate...", self.save_as_template, icon="save",
          label="Save as template")
        A("options", "&Options...", self.options, icon="snap", label="Options")
        A("open", "&Open...", self.open_dialog, "Ctrl+O", label="Open")
        A("save", "&Save", self.save, "Ctrl+S", label="Save")
        A("save_as", "Save &as...", self.save_as, "Ctrl+Shift+S", label="Save as")
        A("save_copy", "Save a cop&y as...", self.save_copy_as, icon="save",
          label="Save a copy as",
          tip="Write the project to another file and keep working on this one (its changes "
              "still to save here)")
        A("reopen_edit", "Reopen for &editing", self.reopen_for_editing, icon="open",
          label="Reopen for editing",
          tip="A read-only project opened again for editing, once the other copy has closed it")
        A("import_dxf", "&Import DXF or DWG into this sheet...", self.import_dxf, icon="dxf_in",
          label="Import DXF/DWG")
        # (no argument: the menu's triggered(False) would come in as the path)
        A("import_pdf", "Import PD&F into this sheet...", lambda: self.import_pdf(),
          icon="pdf_in", label="Import PDF",
          tip="Bring in the lines and text of a PDF page (one made by a CAD program, or "
              "printed to PDF): drag a PDF onto the drawing to put it where you let go")
        A("import_picture", "Import pict&ure or SVG into this sheet...",
          lambda: self.import_picture(), icon="pdf_in", label="Picture or SVG",
          tip="A picture (PNG, JPEG...: a logo, a drawing to trace over), kept in the project, "
              "or a simple SVG's lines and texts; drag one onto the drawing to put it there")
        A("export_dxf", "Export this sheet to &DXF...", self.export_dxf, icon="dxf_out",
          label="Sheet to DXF")
        A("export_dxf_all", "Export all sheets to DX&F...", self.export_dxf_all, icon="dxf_out",
          label="All to DXF")
        A("export_dwg", "Export this sheet to D&WG...", self.export_dwg, icon="dxf_out",
          label="Sheet to DWG")
        A("export_dwg_all", "Export all sheets to DW&G...", self.export_dwg_all, icon="dxf_out",
          label="All to DWG")
        A("export_pdf", "Export to &PDF...", self.export_pdf, icon="pdf", label="PDF")
        A("print", "&Print...", self.print_sheets, "Ctrl+P", label="Print")
        A("new_window", "Open this sheet in a new &window", lambda: self.new_window(),
          "Ctrl+Shift+N", label="New window")
        A("move_window", "&Move this project to a new window",
          lambda: self.move_to_new_window(), label="Move to window")
        A("close_window", "&Close this window", self.close)
        A("backups", "Open &backups folder", self.open_backups_folder, icon="open",
          label="Backups")
        A("close", "&Close project", lambda: self.close_tab(self.tabs.currentIndex()), "Ctrl+W",
          icon="delete")
        A("quit", "E&xit", self.close, "Ctrl+Q", icon="delete")

        A("undo", "&Undo", self.undo, "Ctrl+Z", label="Undo")
        A("redo", "&Redo", self.redo, ["Ctrl+Y", "Ctrl+Shift+Z"], label="Redo")
        A("cut", "Cu&t", self.cut, "Ctrl+X", local=True, label="Cut")
        A("copy_clip", "&Copy", self.copy_clip, "Ctrl+C", local=True, label="Copy")
        A("paste", "&Paste", self.paste, "Ctrl+V", local=True, label="Paste")
        A("select_all", "Select &all", self.select_all, "Ctrl+A", local=True, label="Select all")
        A("delete", "&Delete", lambda: self._run(C.EraseCmd), icon="delete", label="Delete")

        A("zoom_ext", "Zoom &extents", lambda: self._zoom("extents"), "Ctrl+Shift+E",
          label="Extents")
        A("zoom_sheet", "Zoom to &sheet", lambda: self._zoom("sheet"), "Ctrl+0", label="Sheet")
        A("zoom_in", "Zoom &in", lambda: self._zoom("in"), "Ctrl+=", label="In")
        A("zoom_out", "Zoom &out", lambda: self._zoom("out"), "Ctrl+-", label="Out")
        A("grid", "&Grid display", self._aid("grid_on"), "F7", checkable=True, label="Grid")
        A("snap", "&Snap to grid", self._aid("snap_on"), "F9", checkable=True, label="Snap")
        A("ortho", "&Ortho mode", self._aid("ortho_on"), "F8", checkable=True, label="Ortho")
        A("osnap", "Object s&nap", self._aid("osnap_on"), "F3", checkable=True, label="Osnap")
        A("polar", "&Polar tracking", self._aid("polar_on"), "F10", checkable=True, label="Polar",
          icon="polar", tip="Lock the cursor to set angles (every 45 degrees to start; "
                             "Drafting settings chooses them)")
        A("drafting", "&Drafting settings...", self.drafting_settings, icon="snap",
          label="Settings")
        A("command_line", "&Command line", self._toggle_cmdline, "Ctrl+9", checkable=True,
          label="Command line")
        A("sheets", "S&heets panel", self._toggle_sheets, checkable=True, label="Sheets panel")
        A("trace", where_used.NAME, self.trace, "Ctrl+E", label=where_used.NAME,
          tip="Every place the selected device, wire or PLC point is in the project, in a "
              "panel that stays open and follows what you select (Ctrl+E); double-click a "
              "row or press Enter to go there")
        # (two actions: Ctrl+E only opens, the button toggles; one checkable action with the
        # shortcut would close the panel on Ctrl+E, which the owner didn't want, Nov 2026)
        A("trace_panel", "%s panel" % where_used.NAME, None, checkable=True, icon="trace",
          label=where_used.NAME,
          tip="Show or hide the %s panel: every place the selected device, wire or PLC point "
              "is in the project (Ctrl+E always opens it)" % where_used.NAME)
        self.acts["trace_panel"].triggered.connect(self.toggle_trace)
        A("check_project", "Chec&k project", self.check_project, icon="check_project",
          label="Check project",
          tip="Every problem found in the project, in a panel: duplicates, wires joined to "
              "nothing or almost touching, contacts and arrows with no other end, missing "
              "footprints, text too small... Click a row to go there")
        # (Properties as Trace: Ctrl+1 only opens or raises it, the button toggles it)
        A("properties", "&Properties", self.properties, "Ctrl+1", icon="properties",
          label="Properties",
          tip="Everything about what is selected, in a panel that stays open and follows the "
              "selection: change a field there and it applies at once (Ctrl+1)")
        A("props_panel", "P&roperties panel", None, checkable=True, icon="properties",
          label="Properties",
          tip="Show or hide the Properties panel: what is selected, its layer, color, tag, "
              "attributes, text lines... changed right there (Ctrl+1 always opens it)")
        self.acts["props_panel"].triggered.connect(self.toggle_props)
        A("collapse", "Co&llapse ribbon", self._toggle_collapse, "Ctrl+F1", checkable=True,
          label="Collapse")
        A("group_names", "Ribbon &group names", self._toggle_group_names, checkable=True,
          label="Group names")
        A("block_tab", "&Block tab", self._toggle_block_tab, checkable=True, label="Block tab",
          tip="Show the ribbon's Block tab all the time (it shows by itself in a block's tab, "
              "Edit block)")
        self.theme_group = QActionGroup(self)
        for mode, text in (("light", "&Light"), ("dark", "&Dark"), ("system", "Same as &system")):
            a = A("theme_" + mode, text, None, checkable=True, icon="theme",
                  label=text.replace("&", ""))
            # (triggered, not toggled: the group unchecking the old one must not apply it)
            a.triggered.connect(lambda _c=False, m=mode: self._apply_theme(m))
            self.theme_group.addAction(a)

        self._cmd_act("line", "&Line", C.LineCmd, "Line")
        self._cmd_act("polyline", "&Polyline", C.PolylineCmd, "Polyline")
        self._cmd_act("rect", "&Rectangle", C.RectangleCmd, "Rectangle")
        self._cmd_act("circle", "Center, &radius", C.CircleCmd, "Circle")
        self._cmd_act("circle_d", "Center, &diameter", C.CircleDiameterCmd, "Circle")
        self._cmd_act("circle_2p", "&2-Point", C.Circle2PCmd, "2-Point")
        self._cmd_act("circle_3p", "&3-Point", C.Circle3PCmd, "3-Point")
        self._cmd_act("circle_ttr", "&Tan, tan, radius", C.CircleTTRCmd, "Tan, tan, radius")
        for k in ("circle_d", "circle_2p", "circle_3p", "circle_ttr"):
            self.acts[k].setProperty("icon_key", "circle")
        self._cmd_act("arc", "&Arc (3 points)", C.ArcCmd, "Arc")
        self._cmd_act("text", "&Text", C.TextCmd, "Text")
        self._cmd_act("move", "&Move", C.MoveCmd, "Move")
        self._cmd_act("copy", "&Copy objects", C.CopyCmd, "Copy")
        self._cmd_act("rotate", "&Rotate", C.RotateCmd, "Rotate")
        self._cmd_act("scale", "&Scale", C.ScaleCmd, "Scale")
        self._cmd_act("mirror", "M&irror", C.MirrorCmd, "Mirror")
        self._cmd_act("array", "Arra&y", C.ArrayCmd, "Array")
        self._cmd_act("array_edit", "Edit arra&y", C.ArrayEditCmd, "Edit array")
        self._cmd_act("offset", "O&ffset", C.OffsetCmd, "Offset")
        self._cmd_act("number", "&Number texts or attributes", C.NumberCmd,
                      "Number texts or attributes")
        self._cmd_act("erase", "&Erase", C.EraseCmd, "Erase")
        self._cmd_act("trim", "&Trim", C.TrimCmd, "Trim")
        self._cmd_act("join", "&Join", C.JoinCmd, "Join")
        self._cmd_act("group", "&Group", C.GroupCmd, "Group")
        self._cmd_act("ungroup", "&Ungroup", C.UngroupCmd, "Ungroup")
        A("group_pick", "Pick &groups whole", self.toggle_group_pick, checkable=True,
          shortcut="Ctrl+Shift+A", icon="group_pick",
          tip="On: a click or window on an object in a group picks the whole group. Off: one "
              "object at a time (Ctrl+Shift+A)")
        pick = self.acts["group_pick"]
        pick.blockSignals(True)     # (checked at start without a message)
        pick.setChecked(True)
        pick.blockSignals(False)
        self._cmd_act("simplify", "Simplif&y...", C.SimplifyCmd, "Simplify")
        self._cmd_act("scoot", "Sc&oot", C.ScootCmd, "Scoot")
        self._cmd_act("align_dev", "&Align devices", C.AlignDevicesCmd, "Align")
        self._cmd_act("align_obj", "Align ob&jects", C.AlignObjectsCmd, "Align")
        self._cmd_act("term_fp_num", "Number terminal &footprints", C.NumberFootprintsCmd,
                      "Number footprints")
        self._cmd_act("term_junctions", "Terminals on &junctions", C.TerminalsOnJunctionsCmd,
                      "Terminals on junctions")
        self._cmd_act("fan", "&Fan in/out", C.FanCmd, "Fan in/out")
        self._cmd_act("cable_mark", "Cable &mark", C.CableMarkCmd, "Cable mark")
        self._cmd_act("distribute", "Dis&tribute objects", C.DistributeCmd, "Distribute")
        self._cmd_act("trim_wire", "Trim w&ire", C.TrimWireCmd, "Trim wire")
        self._cmd_act("wire_label", "Wire number &label", C.WireLabelCmd, "Wire label")
        self._cmd_act("wire_size", "Wire si&ze", C.WireSizeCmd, "Wire size")
        self._cmd_act("wire_color", "Wire color &label", C.WireColorLabelCmd, "Color label")
        self._cmd_act("sig_arrows", "Source/destination &arrows", C.SignalArrowsCmd, "Arrows")
        self._cmd_act("stretch", "Stretc&h", C.StretchCmd, "Stretch")
        self._cmd_act("num_source", "Numbering s&ource", C.NumberSourceCmd, "Source")
        self._cmd_act("del_wire", "&Delete wire", C.DeleteWireCmd, "Delete wire")
        self._cmd_act("del_dot", "Delete d&ot", C.DeleteDotCmd, "Delete dot")
        self._cmd_act("clean_wires", "Clea&n up wires", C.CleanWiresCmd, "Clean up")
        self._cmd_act("del_comp", "Delete co&mponent", C.DeleteComponentCmd, "Delete component")
        self._cmd_act("lay_off", "&Hide layer", C.LayerOffCmd, "Hide layer")
        self._cmd_act("lay_iso", "Show &only this layer", C.LayerIsoCmd, "Show only")
        self._cmd_act("lay_on", "Show &all layers", C.LayerOnCmd, "Show all")
        self._cmd_act("lay_lock", "Loc&k layer", C.LayerLockCmd, "Lock layer")
        self._cmd_act("lay_unlock", "&Unlock all layers", C.LayerUnlockAllCmd, "Unlock all")
        self._cmd_act("dim_linear", "&Linear dimension", C.DimLinearCmd, "Linear")
        self._cmd_act("dim_aligned", "Ali&gned dimension", C.DimAlignedCmd, "Aligned")
        self._cmd_act("dim_units", "Dimension &units", C.DimUnitsCmd, "Units")
        self._cmd_act("leader", "L&eader", C.LeaderCmd, "Leader")
        self._cmd_act("leader_add", "Add lea&der", C.LeaderAddCmd, "Add leader")
        self._cmd_act("leader_remove", "Remove leader", C.LeaderRemoveCmd, "Remove leader")
        self._cmd_act("dash_box", "Dashed bo&x", C.DashBoxCmd, "Dashed box")
        self._cmd_act("dash_poly", "Dashed &polygon", C.DashPolygonCmd, "Dash poly")
        self._cmd_act("detail", "De&tail view", C.DetailCmd, "Detail view")
        self._cmd_act("ladder", "La&dder", C.LadderCmd, "Ladder")
        self._cmd_act("hatch", "&Hatch", C.HatchCmd, "Hatch")
        self._cmd_act("mtext", "&Multiline text", C.MTextCmd, "Multiline text")
        self._cmd_act("use_tb", "&Use as title block", C.UseTitleBlockCmd, "Use as title block")
        self._cmd_act("wire_cross", "Wire cr&ossing", C.WireCrossCmd, "Crossing")
        self._cmd_act("rail", "DIN &rail", C.RailCmd, "DIN rail")
        self._cmd_act("duct", "&Wire duct", C.DuctCmd, "Wire duct")
        self._cmd_act("jumper", "&Jumper", C.JumperCmd, "Jumper")
        A("bom", "&Bill of materials...", self.show_bom, icon="bom", label="Bill of materials",
          tip="Every part the project uses, once, with how many: by manufacturer and catalog "
              "number, with tags and sheets; rail and duct as stock lengths (save as CSV)")
        A("cables", "&Cables between locations...", self.show_cables, icon="cables",
          label="Cables",
          tip="What has to be pulled between panels (each sheet's location: Sheet properties) "
              "and where each wire lands on both sides; the cable, its type and the wires' "
              "colors or numbers (save as CSV or PDF)")
        A("wire_list", "&Wire list...", self.show_wire_list, icon="wire_list", label="Wire list",
          tip="Every wire by its number: its size and color and what it lands on, with where "
              "(save as CSV)")
        A("terminal_list", "&Terminal strip list...", self.show_terminal_list,
          icon="terminal_list", label="Terminals",
          tip="Every terminal strip, terminal by terminal, with the wires on each side and "
              "where it is (save as CSV)")
        A("terminal_strips", "Terminal stri&ps...", lambda: self.terminal_strips(),
          icon="terminal_strips", label="Terminal strips",
          tip="The terminal strips: each strip's terminals in order with the wires on each "
              "side and where they go; reorder, renumber, add spares and jumpers (one Undo)")
        A("terminal_plan", "Terminal p&lan...", self.show_terminal_plan,
          icon="terminal_plan", label="Terminal plan",
          tip="Every strip terminal by terminal in its order: the wire and what it goes to on "
              "the internal and the external side, and its jumper (save as CSV or Excel)")
        A("wiring_list", "Device &wiring list...", self.show_wiring_list,
          icon="wiring_list", label="Wiring list",
          tip="Each device and terminal pin by pin: its wire number, size, color and layer, "
              "where the wire goes (device:pin) and where the pin is on its footprint (save as "
              "CSV or Excel)")
        A("terminal_labels", "Terminal wire la&bels", self.terminal_labels, checkable=True,
          icon="terminal_labels", label="Wire labels",
          tip="On this panel sheet, each footprint terminal labeled with its wire number and "
              "where the wire goes (6001 → CR101:A1), from the schematic as it is")
        A("terminal_count", "Terminal &count...", self.show_terminal_count,
          icon="terminal_count", label="Terminal count",
          tip="How many terminals and jumpers the tapped wires need: a wire number and each of "
              "its taps (-1, -2...) one terminal, bridged by jumpers (save as CSV)")
        A("report_sheet", "Report s&heet...", lambda: self.report_sheet(), icon="bom",
          label="Report sheet",
          tip="A report (bill of materials, wire list, terminals, pull list, panel materials, "
              "torque specs) "
              "drawn as a table on sheets of the project, so it prints with the drawings")
        A("report_update", "Update report sheets", lambda: self.update_report_sheets(),
          icon="bom", label="Update reports",
          tip="Every report sheet drawn again from the drawing as it is now")
        A("io_list", "Import I/O &list...", lambda: self.import_io_list(), icon="pdf_in",
          label="I/O list",
          tip="An I/O list (CSV or Excel: Slot, Catalog, Point, Address, Tag, Description) "
              "brought in as its PLC modules, each on a sheet, every point's tag and "
              "description beside its terminal")
        A("missing_fp", "Devices &without a footprint...", lambda: self.show_missing_footprints(),
          icon="missing_fp", label="No footprint",
          tip="The schematic devices no panel footprint stands for yet (contacts, drawing aids, "
              "devices in the field and those ticked No footprint needed left out): "
              "double-click one to go to it; save as CSV or Excel")
        A("torque", "&Torque specifications...", self.show_torque, icon="torque",
          label="Torque",
          tip="Each part's terminal torque specs in N\u00b7m and lb-in, its devices' tags "
              "together: copied from the part, changed on a device in its attributes window "
              "(save as CSV or Excel)")
        A("materials", "Panel &materials...", self.show_materials, icon="materials",
          label="Materials",
          tip="The DIN rail and wire duct this project takes: lengths, stock pieces and cuts "
              "(save as CSV)")
        A("sheet_scale", "Sheet sc&ale...", self.sheet_scale, icon="sheet_scale",
          label="Sheet scale",
          tip="This sheet's scale, with a preview: the drawing stays real size, the scale "
              "sets how big it prints. Fit picks it from the drawing or the cabinet's size")

        A("renumber", "&Renumber sheet", self.renumber_sheet, icon="renumber",
          label="Renumber sheet",
          tip="Number the devices on this sheet in order (CR601, CR602...); tags you locked "
              "stay as they are")
        A("lock_numbers", "&Lock numbers...", self.lock_numbers, icon="lock_numbers",
          label="Lock numbers",
          tip="Lock (or unlock) wire numbers and device tags as they are: the selected ones, "
              "this sheet, the sheets you pick or the whole project")
        A("update_numbers", "Update &numbers and cross-references...", self.update_numbers,
          icon="update_numbers", label="Update numbers",
          tip="Device tags, wire numbers and cross-references, on this sheet, the sheets you "
              "pick or the whole project: renumbered in order, or kept and only fixed")
        A("xref_update", "&Update cross-references", self.update_xrefs, icon="xref_update",
          label="Update",
          tip="Bring the cross-references of every sheet up to date (frozen sheets keep theirs)")
        A("xref_freeze", "&Freeze cross-references", self.freeze_xrefs, icon="xref_freeze",
          checkable=True, label="Freeze xrefs",
          tip="Keep this sheet's cross-references as they are now (an issued sheet); untick to "
              "let them follow the drawing again")
        A("xref_auto", "Update cross-references &automatically", self.auto_xrefs,
          icon="xref_auto", checkable=True, label="Automatic",
          tip="Cross-references follow every change (off: they change only with Update "
              "cross-references)")
        A("sheet_add", "&New sheet", self.add_sheet, label="New sheet")
        A("sheet_dup", "D&uplicate sheet", self.duplicate_sheet, label="Duplicate sheet")
        A("sheet_del", "&Delete sheet", self.delete_sheet, label="Delete sheet")
        A("sheet_up", "Move sheet &up", lambda: self.move_sheet(-1), label="Move up")
        A("sheet_down", "Move sheet do&wn", lambda: self.move_sheet(1), label="Move down")
        A("sheet_cw", "Rotate sheet &clockwise", lambda: self.rotate_sheet(True),
          ["Ctrl+Shift++", "Ctrl+Shift+="], icon="sheet_cw", label="Clockwise",
          tip="Turn this sheet a quarter turn clockwise: its border, zones and title block turn "
              "with it, the drawing stays upright (a tall cabinet on a tall sheet)")
        A("sheet_ccw", "Rotate sheet counterc&lockwise", lambda: self.rotate_sheet(False),
          ["Ctrl+Shift+-", "Ctrl+Shift+_"], icon="sheet_ccw", label="Counterclockwise",
          tip="Turn this sheet a quarter turn counterclockwise: its border, zones and title "
              "block turn with it, the drawing stays upright")
        A("sheet_props", "&Sheet properties...", self.sheet_properties, label="Sheet")
        A("project_props", "&Project properties...", self.project_properties, label="Project")
        A("layers", "&Layers...", self.layers_dialog, label="Layers")
        A("wire_layers", "Add &wire layers...", self.add_wire_layers, label="Wire layers")
        A("revisions", "Re&visions...", lambda: self.revisions(), icon="revisions",
          label="Revisions",
          tip="The drawing's revision history: the title block's {Revision} and {Date} show "
              "the latest")
        A("new_revision", "&New revision...", lambda: self.revisions(add=True),
          icon="new_revision", label="New revision",
          tip="Add the next revision (0, 1, 2...), dated today")
        A("edit_tb", "Edit &title block", lambda: self.edit_title_block(),
          icon="title_block", label="Edit title block",
          tip="Draw and change the title block (lines and texts; {Field} in a text shows "
              "that field's value) in a tab of its own; Save title block puts it back")
        A("save_tb", "Sa&ve title block", lambda: self.save_title_block(),
          icon="save_block", label="Save title block",
          tip="Put the title block drawn in this tab in its project (Undo there takes it "
              "back) and go back to the drawing")
        A("save_tb_as", "Save as title b&lock...", lambda: self.save_title_block_as(),
          icon="save_block", label="Save as title block",
          tip="Keep the title block drawn in this tab in your library under a name of your "
              "own, for any project (Title blocks... puts it in one)")
        A("title_blocks", "Title bloc&ks...", lambda: self.title_blocks(), icon="title_block",
          label="Title blocks",
          tip="Put a title block in this project: a ready-made one (in the corner, a strip "
              "down the right or along the bottom) or one you saved")
        A("close_tb", "Close title &block", self.close_title_block, icon="close_window",
          label="Close title block",
          tip="Close the title block's tab (asking to save its changes) and go back to the "
              "drawing")
        A("black", "&Black drawing background", self._set_black, checkable=True,
          icon="black_bg", label="Black background",
          tip="Draw on black, as in AutoCAD. PDF export prints black on white, or in color "
              "when picked.")

        self._cmd_act("wire", "&Wire", C.WireCmd, "Wire")
        self.acts["wire"].setProperty("icon_key", "wire")
        self._cmd_act("bus", "&Bus", C.BusCmd, "Bus")
        self.acts["bus"].setProperty("icon_key", "bus")
        self._cmd_act("make_block", "&Make block", C.MakeBlockCmd, "Make block")
        self.acts["make_block"].setProperty("icon_key", "make_block")
        self._cmd_act("explode", "E&xplode", C.ExplodeCmd, "Explode")
        self._cmd_act("tag_side", "Ta&g side", C.TagSideCmd, "Tag side")
        A("attr_vis", "Show or hide a&ttributes...", self.attribute_visibility, icon="attr_vis",
          label="Attributes",
          tip="Choose which attributes the selected symbols and blocks show on the drawing "
              "(their values are kept either way)")
        self.acts["explode"].setProperty("icon_key", "explode")
        A("object_color", "C&olor...", self.object_color, icon="color", label="Color",
          tip="Give the selected objects a color of their own, or back to ByLayer (their "
              "layer's color)")
        A("schematic_settings", "&Schematic settings...", lambda: self.project_properties(1),
          icon="sheet_props", label="Schematic settings")
        A("panel_settings", "Pa&nel settings...", lambda: self.project_properties(2),
          icon="sheet_props", label="Panel settings")
        A("insert_symbol", "Insert &symbol...", lambda: self.show_library(0), icon="library",
          label="Insert symbol")
        A("insert_footprint", "Insert &footprint...", lambda: self.show_library(1),
          icon="library", label="Insert footprint")
        A("insert_circuit", "Insert &circuit...", lambda: self.insert_circuit(),
          icon="insert_circuit", label="Insert circuit",
          tip="Place a circuit saved in your library (a motor starter, a pilot light rung...) "
              "whole: its devices take new tags of this sheet, its contacts stay linked to "
              "its own devices, its wires take this sheet's numbers")
        self._cmd_act("save_circuit", "Sa&ve circuit...", C.SaveCircuitCmd, "Save circuit")
        self.acts["save_circuit"].setProperty("icon_key", "save_circuit")
        self.acts["save_circuit"].setToolTip(
            "Keep the selected objects (symbols, wires, text, a ladder...) in your library as "
            "a circuit, with a name and a category, to place again with Insert circuit...")
        A("insert_udt", "Insert &UDT...", lambda: self.insert_udt(), icon="insert_udt",
          label="Insert UDT",
          tip="Place a UDT (a circuit type: a whole motor circuit with its choices, optional "
              "parts and ratings) as ordinary devices and wires that stay tied together")
        self._cmd_act("make_udt", "Make U&DT...", C.MakeUdtCmd, "Make UDT")
        self.acts["make_udt"].setProperty("icon_key", "make_udt")
        self.acts["make_udt"].setToolTip(
            "Make the selected objects a UDT of your own: its base point, then its choices, "
            "optional parts, values and rating rules in the UDT editor")
        A("udt_props", "UDT propert&ies...", lambda: self.udt_properties(), icon="udt_props",
          label="UDT props",
          tip="Change the selected placed UDT's choices, values and ratings: it is rebuilt "
              "in place, its devices keeping their tags")
        A("update_udt", "Update from UD&T...", lambda: self.update_from_udt(),
          icon="update_udt", label="Update UDTs",
          tip="Bring placed UDTs (those selected, else all) to their UDT as it now is in the "
              "library, showing what will change first")
        A("detach_udt", "Detac&h UDT", lambda: self.detach_udt(), icon="detach_udt",
          label="Detach UDT",
          tip="The selected placed UDTs become plain parts, no longer tied together")
        A("library_panel", "&Library...", lambda: self.show_library(None), icon="library",
          label="Library")
        A("new_part", "New &part...", lambda: self.library_panel.edit_part(new=True),
          icon="part", label="New part")
        A("assign_part", "Assign pa&rt...", lambda: self.assign_part(), icon="part",
          label="Assign part",
          tip="Give every selected device a part from your library (maker, catalog number, "
              "description) in one go: those using the part's symbol take it")
        A("save_as_part", "Save to library as part", lambda: self.save_as_part(), icon="part",
          label="Save as part",
          tip="The selected device's maker, catalog number and description, its symbol and its "
              "footprint, saved to your library as a part to use again")
        A("library_folder", "Library &folder...", self.choose_library_folder, icon="open",
          label="Library folder")
        A("import_blocks", "&Import blocks from folder...", self.import_blocks,
          icon="library", label="Import blocks",
          tip="Bring the blocks you made in AutoCAD or AutoCAD Electrical (a folder of DWG and "
              "DXF files, or one drawing) into your library in one go: pins from their wire "
              "connection attributes")
        A("library_folder2", "Second library fol&der...", self.choose_second_library,
          icon="open", label="Second library",
          tip="A second library folder, searched with the first (one shared in a synced "
              "folder, one of your own, say): Cancel in the folder window takes it away")
        A("library_save2", "Save new blocks and parts to the second library",
          self.toggle_save_second, checkable=True, label="Save to second")
        a2 = self.acts["library_save2"]
        a2.blockSignals(True)
        a2.setChecked(self.library.save_second)
        a2.blockSignals(False)
        a2.setEnabled(self.library.second is not None)
        A("block_props", "Block p&roperties...", lambda: self.block_properties(),
          icon="block_props", label="Block properties",
          tip="The selected block's name, category, description, manufacturer, family and "
              "series, saved to your library")
        A("edit_block", "&Edit block...", lambda: self.edit_block(), icon="edit_block",
          label="Edit block",
          tip="Change the selected block's drawing, pins and tag in your library, in a tab "
              "of its own")
        A("save_block", "Sa&ve block", self.save_block, icon="save_block", label="Save block",
          tip="Put the block open in this tab back in your library (and update its copies in "
              "the project if you say so)")
        A("add_pin", "Add &pin", lambda: self._run(C.AddPinCmd), icon="add_pin",
          label="Add pin",
          tip="Add a pin to the block open in this tab: click where it goes, then its name "
              "(ADDPIN, PIN, AP)")
        A("add_attr", "Add a&ttribute", lambda: self._run(C.AddAttrCmd), icon="add_attr",
          label="Add attribute",
          tip="Add an attribute to the block open in this tab (HP, VOLTS, FLA...): its name, "
              "then where its value shows; each copy gets its own value in Properties... "
              "(ADDATTR, ATTDEF, ATT, AA)")
        A("pins", "P&ins...", self.pins_dialog, icon="pins", label="Pins",
          tip="The pins of the block open in this tab: their names, order and places; rename, "
              "reorder, move, delete or find one")
        A("dup_block", "&Duplicate block...", lambda: self.duplicate_block(),
          icon="block_props", label="Duplicate block",
          tip="Copy the selected block under a new name in your library (catalog number left "
              "blank) and open the copy in Edit block")
        A("update_blocks", "&Update blocks from library...", self.update_blocks_from_library,
          icon="update_blocks", label="Update blocks")
        A("save_block_as", "Save block &as...", self.save_block_as, icon="save_block",
          label="Save block as",
          tip="Save the block open in this tab to your library under a new name (the one it "
              "was opened from stays as it was)")
        for key, text, tip in (
                ("tag", "Show &tag", "its device tag (M1, CR3)"),
                ("cat", "Show &part number", "its part (catalog) number"),
                ("desc", "Show &description", "its description"),
                ("name", "Show &block name", "its library footprint's name"),
                ("", "&No label", "no label")):
            # (each shown or not, several at once: the owner, 0.18.1, "the show tag option
            # needs to show for showing of more than one attribute")
            A("fp_label_" + (key or "none"), text,
              lambda c=False, k=key: self.footprint_label(k, c), checkable=bool(key),
              icon="fp_label", label=text.replace("&", ""),
              tip=("The selected footprints show %s too (again: not any more)" % tip) if key
              else "The selected footprints show nothing on them")
        A("manual", "&User manual", lambda: self.show_manual(), "F1", label="Manual")
        A("manual_pdf", "Save the user manual as &PDF...", lambda: self.save_manual_pdf(),
          icon="pdf", label="Manual as PDF",
          tip="The whole user manual as a PDF, to read or print away from the program")
        A("check_updates", "Check for &updates...", lambda: self.check_updates(True),
          icon="updates", label="Updates")
        A("auto_updates", "Check for updates &automatically", self._toggle_auto_updates,
          checkable=True, icon="updates", label="Automatic updates")
        A("about", "&About KanzonasCAD", self.about, label="About")

        for a in self.acts.values():
            a.setIcon(theme.icon(a.property("icon_key")))

    def _build_menus(self):
        mb = self.menuBar()
        a = self.acts
        m = mb.addMenu("&File")
        for k in ("new", "new_template", "open"):
            m.addAction(a[k])
        self.recent_menu = m.addMenu("Open &recent")
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        m.addAction(a["reopen_edit"])
        m.addSeparator()
        for k in ("save", "save_as", "save_copy", "save_template"):
            m.addAction(a[k])
        m.addSeparator()
        for k in ("import_dxf", "import_pdf", "export_dxf", "export_dxf_all", "export_dwg",
                  "export_dwg_all", "export_pdf"):
            m.addAction(a[k])
        m.addSeparator()
        m.addAction(a["print"])
        m.addSeparator()
        m.addAction(a["backups"])
        m.addSeparator()
        m.addAction(a["close"])
        m.addAction(a["quit"])
        m = mb.addMenu("&Edit")
        for k in ("undo", "redo", None, "cut", "copy_clip", "paste", "delete", None, "select_all",
                  None, "options"):
            m.addSeparator() if k is None else m.addAction(a[k])
        m = mb.addMenu("&View")
        for k in ("zoom_ext", "zoom_sheet", "zoom_in", "zoom_out", None, "grid", "snap", "ortho",
                  "osnap", "polar", "drafting", None, "black", "command_line", "sheets",
                  "trace_panel", "check_project", "props_panel", "collapse", "group_names",
                  "block_tab"):
            m.addSeparator() if k is None else m.addAction(a[k])
        tm = m.addMenu("&Theme")
        for mode in ("light", "dark", "system"):
            tm.addAction(a["theme_" + mode])
        m = mb.addMenu("&Draw")
        for k in ("line", "polyline", "rect", "CIRCLE", "arc", "text", "mtext", "hatch", None,
                  "wire", "bus", "ladder",
                  "wire_cross", "sig_arrows", "fan", "cable_mark", None,
                  "dim_linear", "dim_aligned", "leader", "leader_add", "leader_remove", "dash_box",
                  "dash_poly", "detail", None, "rail",
                  "duct", "jumper"):
            if k == "CIRCLE":
                cm = m.addMenu("&Circle")
                for ck in self.CIRCLE_KEYS:
                    cm.addAction(a[ck])
                cm.menuAction().setIcon(theme.icon("circle"))
                self.circle_menu = cm
            else:
                m.addSeparator() if k is None else m.addAction(a[k])
        m = mb.addMenu("&Modify")
        for k in ("properties", None, "move", "copy", "rotate", "scale", "mirror", "stretch",
                  "array", "array_edit", "offset", "erase", "trim", "join", "simplify", "number", None,
                  "group", "ungroup", "group_pick", None,
                  "scoot", "align_dev", "align_obj", "distribute", None, "trim_wire", "wire_label", "wire_size", "wire_color", "del_wire", "del_dot", "clean_wires", "del_comp", None,
                  "dim_units", "object_color", "FPLABEL", None, "lay_off", "lay_iso",
                  "lay_on", "lay_lock", "lay_unlock"):
            if k == "FPLABEL":
                lm = m.addMenu("&Footprint label")
                for lk in self.LABEL_KEYS:
                    lm.addAction(a[lk])
                lm.menuAction().setIcon(theme.icon("fp_label"))
            else:
                m.addSeparator() if k is None else m.addAction(a[k])
        # (the owner, 0.32: "There are almost too many commands in the sheets file menu...
        # maybe add one or two more menus that are categorically accurate": the sheets and
        # their title blocks; the project's settings, numbers and cross-references; terminals;
        # the reports)
        for title, keys in (
                ("&Sheets", ("sheet_add", "sheet_dup", "sheet_del", "sheet_up", "sheet_down",
                             "sheet_cw", "sheet_ccw", None, "sheet_props", None, "edit_tb",
                             "save_tb", "save_tb_as", "close_tb", "title_blocks", "use_tb",
                             None, "new_revision", "revisions")),
                ("&Project", ("project_props", "schematic_settings", "panel_settings",
                              "layers", "wire_layers", None, "renumber", "update_numbers",
                              "lock_numbers", "num_source", None, "trace", "xref_update",
                              "xref_freeze", "xref_auto", None, "io_list")),
                ("&Terminals", ("terminal_strips", "term_fp_num", "term_junctions", None,
                                "terminal_plan", "terminal_count", "terminal_list",
                                "terminal_labels")),
                ("&Reports", ("bom", "materials", "missing_fp", "torque", None, "cables",
                              "wire_list",
                              "wiring_list", None, "report_sheet", "report_update"))):
            m = mb.addMenu(title)
            for k in keys:
                m.addSeparator() if k is None else m.addAction(a[k])
        m = mb.addMenu("&Library")
        for k in ("insert_symbol", "insert_footprint", "library_panel", None,
                  "insert_circuit", "save_circuit", None, "insert_udt", "make_udt",
                  "udt_props", "update_udt", "detach_udt", None, "make_block",
                  "explode", "attr_vis", "tag_side", None, "block_props", "edit_block", "dup_block", "save_block",
                  "save_block_as", "add_pin", "pins", "add_attr", "update_blocks", None,
                  "new_part", "assign_part", "save_as_part", None, "import_blocks",
                  "library_folder",
                  "library_folder2", "library_save2"):
            m.addSeparator() if k is None else m.addAction(a[k])
        m = mb.addMenu("&Window")
        for k in ("new_window", "move_window", None, "close_window"):
            m.addSeparator() if k is None else m.addAction(a[k])
        m = mb.addMenu("&Help")
        m.addAction(a["manual"])
        m.addAction(a["manual_pdf"])
        m.addSeparator()
        m.addAction(a["check_updates"])
        m.addAction(a["auto_updates"])
        m.addSeparator()
        m.addAction(a["about"])

    CIRCLE_KEYS = ("circle", "circle_d", "circle_2p", "circle_3p", "circle_ttr")

    def _build_ribbon(self):
        from .ribbon import Ribbon, more_button, split_button
        a = self.acts
        # the current layer and the layer list, on the Home tab and again on the Panel tab
        # (each tab its own widgets, kept the same: _fill_layers)
        self.layer_boxes = []
        self.layer_box, self.layer_states = self._layer_widgets()
        self.layer_states_menu = self.layer_states.menu()
        # Circle, with its other ways beside it: the face shows the one used last
        self.circle_button = split_button([a[k] for k in self.CIRCLE_KEYS])
        for k in self.CIRCLE_KEYS:              # (also when picked from the Draw menu)
            a[k].triggered.connect(lambda _c=False, act=a[k]:
                                   self.circle_button.setDefaultAction(act))
        self.panel_layer_box, self.panel_layer_states = self._layer_widgets()
        self.panel_layer_box.setMinimumWidth(100)       # (the Panel tab is a full one)
        # (and on the Schematic tab: the owner, 0.18.6, "I need layer selection in both the
        # schematic and the panel tabs as well as home"; there the wire layers only, the one
        # wires go on, kept with the sheet: the owner, 0.21, "replace the layers dropdown with
        # only the wire layers")
        self.sch_layer_box, self.sch_layer_states = self._layer_widgets()
        self.layer_boxes.remove(self.sch_layer_box)
        self.sch_layer_box.setObjectName("wire_layer_box")
        self.sch_layer_box.setMinimumWidth(100)
        self.sch_layer_box.setToolTip(
            "Wire layer: new wires on this sheet go on it. It starts at the sheet's default "
            "(Sheet properties, or Project properties); picking a layer that isn't a wire "
            "layer (0) goes back to it. With wires selected, picking one moves them to it.")
        self.sch_layer_box.activated.disconnect()
        self.sch_layer_box.activated.connect(self._wire_layer_picked)
        r = self.ribbon = Ribbon()
        self._build_quick_access(r)
        r.add_tab("Home", [
            ("Draw", "large", [a["line"], a["polyline"], a["rect"], self.circle_button,
                               a["arc"], a["text"], a["mtext"], a["hatch"], a["number"]]),
            ("Modify", "small", [a["move"], a["copy"], a["rotate"], a["scale"], a["mirror"],
                                 a["stretch"], a["array"], a["array_edit"], a["offset"],
                                 a["erase"], a["trim"], a["join"], a["simplify"],
                                 a["explode"], a["group"], a["ungroup"]]),
            ("Clipboard", "small", [a["cut"], a["copy_clip"], a["paste"], a["select_all"]]),
            # (the owner, 0.17.4: "I also need the measuring tool repeated in home and
            # schematic tabs")
            # (Linear and Aligned on one button, as on Schematic and Panel: the owner, Dec 10
            # 2026, "combine linear and aligned dimensions")
            ("Dimensions", "small", [split_button([a["dim_linear"], a["dim_aligned"]]),
                                      split_button([a["leader"], a["leader_add"],
                                                    a["leader_remove"]]), a["dim_units"]]),
            # (Color as on the Schematic and Panel tabs: the owner, Dec 2026, "Layer color not
            # in the home tab (needs to be), just like how it is in panel tab")
            ("Layers", "small", [self.layer_box, self.layer_states, a["layers"],
                                 a["object_color"], a["lay_off"], a["lay_iso"], a["lay_on"],
                                 a["lay_lock"], a["lay_unlock"]]),
            ("Zoom", "small", [a["zoom_ext"], a["zoom_sheet"], a["zoom_in"], a["zoom_out"]]),
        ])
        # schematic and panel work, both always there (any sheet can hold either)
        # Schematic and Panel laid out alike (the owner, 0.18.7: "make the things that both
        # the schematic and the panel tabs have in common in the same general location and
        # look and feel"): what you draw first, then placing parts (the same buttons in the same
        # order), Modify, Dimensions; the tab's own groups; then Parts, Layers and Settings at
        # the right end
        r.add_tab("Schematic", [
            # (Ladder shares a button with Dashed box: a fifth button made the tab too wide
            # for a 1000-pixel window on Linux's fonts, 0.22)
            ("Draw", "large", [a["wire"], a["bus"], a["wire_cross"],
                               split_button([a["dash_box"], a["dash_poly"], a["ladder"]])]),
            # (the owner, 0.18: "0.17.4's schematic ribbon goes off the screen. Block
            # properties should generally only be visible when editing/creating a block":
            # Edit block here, the rest on the Block tab; a tab too wide for the window
            # shows its groups' buttons small, from the right: Ribbon.fit)
            # (Block properties beside Edit block again: the owner, 0.25, reversing 0.18's
            # decision; a crowded tab shrinks its groups from the right, Ribbon.fit)
            # (Insert circuit and Save circuit on Insert symbol's button menu: the tab as
            # wide as before, 0.29)
            # (and the UDTs, 0.30)
            # (the owner, Dec 10 2026: "the schematic tab is getting really crowded... combine
            # delete wire and trim wire, linear and aligned dimensions, and color label and wire
            # size", each button showing the one used last, SplitButton; and "a little pop out
            # button in applicable sections. The lesser used stuff can go in there", More,
            # with their list, "except I use stretch quite often")
            ("Symbols", "small", [split_button([a["insert_symbol"], a["insert_circuit"],
                                                a["save_circuit"], a["insert_udt"],
                                                a["make_udt"], a["udt_props"],
                                                a["update_udt"], a["detach_udt"]]),
                                  a["make_block"], a["edit_block"],
                                  a["block_props"], a["attr_vis"], a["del_comp"],
                                  more_button([a["explode"], a["tag_side"], a["new_part"]])]),
            # (the owner: "Copy is not included in schematic and needs to be")
            # (Align objects and Distribute objects too: the owner, 0.21.2, "I need alignment
            # and distribution on the schematic sheet too"; wires on a moved symbol's pins
            # follow)
            ("Modify", "small", [a["move"], a["copy"], a["rotate"], a["stretch"], a["erase"],
                                 more_button([a["mirror"], a["align_obj"], a["distribute"]])]),
            ("Dimensions", "small", [split_button([a["dim_linear"], a["dim_aligned"]]),
                                      split_button([a["leader"], a["leader_add"],
                                                    a["leader_remove"]]),
                                      more_button([a["dim_units"]])]),
            ("Edit wires", "large", [split_button([a["trim_wire"], a["del_wire"]]),
                                     a["wire_label"],
                                     split_button([a["wire_size"], a["wire_color"]]),
                                     more_button([a["del_dot"], a["clean_wires"]])]),
            ("On the wire", "large", [a["scoot"], a["align_dev"], a["term_junctions"],
                                     split_button([a["fan"], a["cable_mark"]])]),
            ("Numbering", "large", [a["update_numbers"], a["renumber"],
                                    more_button([a["lock_numbers"], a["num_source"]])]),
            ("Cross-references", "large", [a["trace_panel"], a["sig_arrows"], a["xref_update"],
                                           more_button([a["xref_freeze"], a["xref_auto"]])]),
            ("Layers", "small", [self.sch_layer_box, self.sch_layer_states, a["layers"],
                                 a["object_color"], a["lay_off"], a["lay_on"],
                                 a["wire_layers"]]),
            ("Settings", "small", [a["schematic_settings"]]),
        ])
        r.add_tab("Panel", [
            ("Rail and duct", "large", [a["rail"], a["duct"], a["jumper"]]),
            ("Footprints", "small", [a["insert_footprint"], a["make_block"], a["edit_block"],
                                     a["block_props"], a["explode"], a["attr_vis"],
                                     split_button([a[k] for k in self.LABEL_KEYS])]),
            # (Align objects and Distribute objects too: the owner, 0.21.2, "I need alignment
            # and distribution on the schematic sheet too"; wires on a moved symbol's pins
            # follow)
            # (Align and Distribute shown, not under More: the owner, Dec 10 2026, "Align and
            # distribute are pretty helpful in a panel drawing too"; the Arrange group that
            # repeated them gone)
            ("Modify", "small", [a["move"], a["copy"], a["rotate"], a["stretch"], a["erase"],
                                 a["align_obj"], a["distribute"], more_button([a["mirror"]])]),
            # (Dashed box and Dashed polygon on the panel too, under More with Units: the
            # owner, Dec 10 2026, "Annotate group")
            ("Annotate", "small", [split_button([a["dim_linear"], a["dim_aligned"]]),
                                    split_button([a["leader"], a["leader_add"],
                                                  a["leader_remove"]]),
                                    more_button([a["dim_units"], a["dash_box"], a["dash_poly"]])]),
            # (Detail view, 0.33: a blowup of a part of a panel, on this sheet or another)
            ("Real size", "small", [a["scale"], a["detail"], more_button([a["sheet_scale"]])]),
            # (Terminal strips: on the Panel tab, as AutoCAD Electrical's terminal strip editor)
            ("Terminals", "large", [a["terminal_strips"], a["term_fp_num"],
                                    a["terminal_labels"]]),
            ("Reports", "large", [a["materials"], a["missing_fp"], a["torque"],
                                  a["wiring_list"]]),
            ("Parts", "small", [a["new_part"], a["assign_part"], a["save_as_part"]]),
            ("Layers", "small", [self.panel_layer_box, self.panel_layer_states, a["layers"],
                                 a["object_color"], a["lay_off"], a["lay_on"]]),
            ("Settings", "small", [a["panel_settings"]]),
        ])
        r.add_tab("Sheets", [
            ("Sheets", "large", [a["sheet_add"], a["sheet_dup"], a["sheet_del"]]),
            ("Order", "small", [a["sheet_up"], a["sheet_down"]]),
            ("Rotate", "small", [a["sheet_cw"], a["sheet_ccw"]]),
            ("Properties", "large", [a["sheet_props"], a["project_props"], a["layers"]]),
            ("Title block", "large", [a["edit_tb"], a["title_blocks"], a["use_tb"]]),
            ("Revisions", "large", [a["new_revision"], a["revisions"]]),
        ])
        r.add_tab("Output", [
            ("Print", "large", [a["print"]]),
            ("Export", "large", [a["export_pdf"], a["export_dxf"], a["export_dxf_all"],
                                 a["export_dwg"], a["export_dwg_all"]]),
            ("Import", "large", [a["import_dxf"], a["import_pdf"], a["import_picture"],
                                 a["import_blocks"]]),
            # (Terminal count on the Terminals button's menu: the tab as wide as before)
            # (Device wiring list on the Wire list button's menu, as Terminal count)
            ("Reports", "large", [a["bom"], a["cables"],
                                  split_button([a["wire_list"], a["wiring_list"]]),
                                  split_button([a["terminal_list"], a["terminal_plan"],
                                                a["terminal_count"]]),
                                  a["materials"], a["missing_fp"], a["torque"],
                                  a["check_project"],
                                  # (the owner, Dec 3 2026: looked for the table of contents
                                  # on the ribbon and didn't find it; Update report sheets on
                                  # its menu)
                                  split_button([a["report_sheet"], a["report_update"]])]),
            ("Project", "large", [a["save"], a["save_as"], a["save_copy"]]),
        ])
        r.add_tab("View", [
            ("Zoom", "small", [a["zoom_ext"], a["zoom_sheet"], a["zoom_in"], a["zoom_out"]]),
            ("Drafting aids", "small", [a["grid"], a["snap"], a["ortho"], a["polar"],
                                        a["osnap"], a["drafting"]]),
            ("Panels", "small", [a["command_line"], a["sheets"], a["trace_panel"],
                                 a["props_panel"], a["black"]]),
            ("Windows", "large", [a["new_window"], a["move_window"]]),
            ("Theme", "small", [a["theme_light"], a["theme_dark"], a["theme_system"]]),
            ("Ribbon", "small", [a["collapse"], a["group_names"], a["block_tab"]]),
        ])
        # a block's own tools: shown in a block's tab (Edit block), or always (View, Block tab)
        # the title block's own tools: shown in its tab only (Edit title block)
        r.add_tab("Title block", [
            ("Title block", "large", [a["save_tb"], a["save_tb_as"], a["close_tb"]]),
            # (a company logo: a picture kept in the project, on every sheet)
            ("Draw", "large", [a["line"], a["rect"], a["text"], a["mtext"],
                               a["import_picture"]]),
            ("Modify", "small", [a["move"], a["copy"], a["stretch"], a["erase"], a["trim"]]),
            ("Zoom", "small", [a["zoom_ext"], a["zoom_sheet"], a["zoom_in"], a["zoom_out"]]),
        ])
        r.add_tab("Block", [
            ("Block", "large", [a["save_block"], a["save_block_as"], a["block_props"],
                                a["dup_block"]]),
            ("Pins", "large", [a["add_pin"], a["pins"]]),
            ("Attributes", "large", [a["add_attr"]]),
            # (measuring the block as it is drawn: not saved into it, block_editor.to_block)
            ("Measure", "large", [a["dim_linear"], a["dim_aligned"]]),
            ("Library", "large", [a["edit_block"], a["update_blocks"], a["import_blocks"]]),
            # (a block placed in the block being edited, exploded there: 0.25)
            ("Modify", "small", [a["explode"], a["object_color"]]),
        ])
        tb = self.ribbon_bar = QToolBar("Ribbon")
        tb.setObjectName("ribbon")
        tb.setMovable(False)
        tb.setFloatable(False)
        tb.addWidget(r)
        tb.setContentsMargins(0, 0, 0, 0)
        self.addToolBar(Qt.TopToolBarArea, tb)
        # (on to start: the groups' names say where things are, "Rail and duct"...)
        names = self.settings.value("ribbon_group_names", "true") in (True, "true")
        a["group_names"].setChecked(names)
        r.set_group_names(names)
        r.setMaximumHeight(r.expanded_height())
        r.collapsedChanged.connect(lambda on: a["collapse"].setChecked(on))
        a["block_tab"].setChecked(self.settings.value("ribbon_block_tab", "false")
                                  in (True, "true"))
        self._show_block_tab()
        self.ribbon.show_tab("Title block", False)

    def _build_status(self):
        sb = self.statusBar()
        self.coords = QLabel()
        self.coords.setMinimumWidth(300)      # (0 while the update notice shows)
        sb.addWidget(self.coords)
        # (the device under the mouse and where it is placed: the owner, 0.26, "Coordinate
        # display for devices": its tag and insertion point, from the hover the view has
        # already found, nothing worked out here)
        self.hover_info = QLabel()
        self.hover_info.setObjectName("hover_info")
        self.hover_info.setToolTip("The symbol or footprint under the mouse: its tag and its "
                                   "insertion point (Properties, Position X and Y, moves it)")
        sb.addWidget(self.hover_info)
        for key in ("grid", "snap", "ortho", "polar", "osnap"):
            b = QToolButton()
            b.setDefaultAction(self.acts[key])
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            b.setAutoRaise(True)
            b.setText(self.acts[key].iconText().upper())
            b.setToolTip("%s (%s)" % (self.acts[key].text().replace("&", ""),
                                      self.acts[key].shortcut().toString()))
            if key == "osnap":
                # as AutoCAD's: the arrow lists every snap, ticked or not, a click away
                b.setPopupMode(QToolButton.MenuButtonPopup)
                self.osnap_menu = StayOpenMenu(b)
                self.osnap_menu.aboutToShow.connect(self._fill_osnap_menu)
                b.setMenu(self.osnap_menu)
                b.setToolTip(b.toolTip() + "; the arrow: which snaps run")
            sb.addPermanentWidget(b)
        self.layer_label = QLabel()
        sb.addPermanentWidget(self.layer_label)
        # the sheet's scale (a panel sheet at 1:4...): click to change it
        self.scale_label = QToolButton()
        self.scale_label.setObjectName("scale_label")
        self.scale_label.setAutoRaise(True)
        self.scale_label.setPopupMode(QToolButton.InstantPopup)
        self.scale_menu = QMenu(self.scale_label)
        self.scale_menu.aboutToShow.connect(self._fill_scale_menu)
        self.scale_label.setMenu(self.scale_menu)
        sb.addPermanentWidget(self.scale_label)
        # shown while a sheet's cross-references aren't what the drawing says
        self.xref_warning = QToolButton()
        self.xref_warning.setAutoRaise(True)
        self.xref_warning.setStyleSheet("color: #d03030; font-weight: bold;")
        self.xref_warning.clicked.connect(self.update_xrefs)
        self.xref_warning.hide()
        sb.addPermanentWidget(self.xref_warning)
        # how many devices have no footprint yet (missing_fp.py): click for the list
        self.missing_fp_button = QToolButton()
        self.missing_fp_button.setObjectName("missing_fp_count")
        self.missing_fp_button.setAutoRaise(True)
        self.missing_fp_button.setStyleSheet("color: %s; font-weight: bold;" % MISSING_COLOR)
        self.missing_fp_button.setToolTip("Schematic devices no panel footprint stands for yet "
                                          "(marked orange on the drawing): click for the list")
        self.missing_fp_button.clicked.connect(lambda: self.show_missing_footprints())
        self.missing_fp_button.hide()
        sb.addPermanentWidget(self.missing_fp_button)

    # ============================================================================================
    # documents
    # ============================================================================================
    def doc(self):
        w = self.tabs.currentWidget()
        return w if isinstance(w, Document) else None

    def view(self):
        d = self.doc()
        return d.view if d else None

    def add_document(self, project):
        project.on_tags_full = self.tags_full
        project.on_wires_full = self.wires_full
        d = Document(project)
        v = d.view
        v.set_dark(self.acts["black"].isChecked())
        self._load_drafting(v)
        for key, attr in (("grid", "grid_on"), ("snap", "snap_on"), ("ortho", "ortho_on"),
                          ("osnap", "osnap_on"), ("polar", "polar_on")):
            setattr(v, attr, self.settings.value("aid_" + attr, getattr(v, attr)) in
                    (True, "true"))
        v.cursorMoved.connect(self._cursor_moved)
        v.selectionChanged.connect(self._update_ui)
        v.selectionChanged.connect(self._label_checks)
        v.selectionChanged.connect(self._fill_layers)
        v.selectionChanged.connect(self._trace_follow)     # (Trace, while it is open)
        v.selectionChanged.connect(self._props_follow)     # (Properties, while it is open)
        from . import sheet_cycle
        sheet_cycle.shown(v)
        v.sheetChanged.connect(lambda v=v: sheet_cycle.shown(v))
        v.sheetChanged.connect(self._fill_sheets)
        v.sheetChanged.connect(self._fill_layers)       # (each sheet its wire layer)
        v.sheetChanged.connect(self._pick_on_sheet_change)
        v.sheetChanged.connect(self._update_ui)
        v.sheetChanged.connect(lambda v=v: self._ribbon_for_sheet(v))
        v.commandChanged.connect(self._update_ui)
        v.commandChanged.connect(lambda v=v: self._command_used(v))
        v.editTextRequested.connect(self.edit_text)
        v.detailPartnerRequested.connect(self.go_to_partner)
        v.titleBlockDoubleClicked.connect(self.project_properties)
        v.attributesRequested.connect(self.edit_attributes)
        v.wireNumberRequested.connect(self.edit_wire_number)
        v.host = self
        v.contextMenuWanted.connect(self._view_menu)
        v.typed.connect(self.cmdline.take_key)
        d.listener = lambda d=d: self._project_changed(d)
        project.listeners.append(d.listener)
        i = self.tabs.addTab(d, d.title())
        self.tabs.setCurrentIndex(i)
        v.setFocus()
        from . import gcpolicy
        gcpolicy.settle()       # (the project set aside: working on it doesn't go through it)
        return d

    def new_project(self):
        """A new project: from the default template (Options, Files), else the built-in
        settings."""
        from .paths import follow_drive
        path = follow_drive(self.settings.value("template_path", "") or "")
        p = None
        if path:
            p = self._from_template(path)
        if p is None:
            p = M.Project.new()
            # (its tags numbered automatically, as wire numbers: the owner, Dec 10 2026, "on
            # for new projects"; a template keeps its own choice)
            p.settings["tags_auto"] = True
        self._untitled += 1
        return self.add_document(p)

    def _from_template(self, path):
        from . import templates
        try:
            return templates.new_from(path)
        except (OSError, ValueError, KeyError) as ex:
            QMessageBox.warning(self, APP, "Couldn't read the template %s:\n%s\n\nThe new "
                                "project starts from the built-in settings instead (Edit > "
                                "Options... chooses the template)." % (path, ex))
            return None

    def new_from_template(self):
        from . import templates
        start = templates.folder(self.library.folder)
        if not os.path.isdir(start):
            start = self._last_dir()
        path, _f = QFileDialog.getOpenFileName(self, "New project from template", start,
                                               "KanzonasCAD project (*.kzcad)")
        if not path:
            return None
        p = self._from_template(path)
        if p is None:
            return None
        self._untitled += 1
        return self.add_document(p)

    def save_as_template(self):
        from . import templates
        d = self.doc()
        if d is None:
            return None
        start = os.path.join(templates.folder(self.library.folder),
                             (os.path.splitext(d.name())[0] or "Template") + M.FILE_SUFFIX)
        path, _f = QFileDialog.getSaveFileName(self, "Save as template", start,
                                               "KanzonasCAD project (*.kzcad)")
        if not path:
            return None
        if not path.lower().endswith(M.FILE_SUFFIX):
            path += M.FILE_SUFFIX
        try:
            templates.save(d.project, path)
        except OSError as ex:
            QMessageBox.warning(self, APP, "Couldn't save the template %s:\n%s" % (path, ex))
            return None
        if QMessageBox.question(
                self, "Save as template",
                "Saved the template %s.\n\nStart every new project from it (File > New "
                "project)?" % os.path.basename(path)) == QMessageBox.Yes:
            self.settings.setValue("template_path", path)
        self.statusBar().showMessage("Template saved: %s" % path, 5000)
        return path

    def backups_keep(self):
        try:
            return max(0, int(self.settings.value("backups_keep", 10)))
        except (TypeError, ValueError):
            return 10

    def autosave_minutes(self):
        try:
            return max(0, int(self.settings.value("autosave_minutes", AUTOSAVE_MINUTES)))
        except (TypeError, ValueError):
            return AUTOSAVE_MINUTES

    def _set_autosave_timer(self):
        mins = self.autosave_minutes()
        if mins:
            self.autosave_timer.start(mins * 60 * 1000)
        else:
            self.autosave_timer.stop()

    def options(self):
        """Edit > Options...: what belongs to you and this computer (Project properties has
        what belongs to one project)."""
        cur = {"theme": self.settings.value("theme", "light"),
               "black": self.acts["black"].isChecked(),
               "update_check": self._auto_updates_on(),
               "reopen": self.reopen_on(),
               "library_folder": self.library.folder,
               "template_path": self.settings.value("template_path", "") or "",
               "backups_keep": self.backups_keep(),
               "autosave_minutes": self.autosave_minutes(),
               "dxf_blocks": self.dxf_blocks(), "pdf_colors": self.pdf_colors()}
        got = dialogs.options_dialog(self, cur, self.view())
        if got is None:
            return False
        if got["theme"] != cur["theme"]:
            self._apply_theme(got["theme"])
            self.acts["theme_" + got["theme"]].setChecked(True)
        if got["black"] != cur["black"]:
            self.acts["black"].setChecked(got["black"])
        if got["update_check"] != cur["update_check"]:
            self.acts["auto_updates"].setChecked(got["update_check"])     # (saves it)
        if got["library_folder"] and got["library_folder"] != cur["library_folder"]:
            self.library.folder = got["library_folder"]
            self.library_watch.check()        # (another folder: watched from now on)
            self.settings.setValue("library_folder", got["library_folder"])
            self.library_panel.refresh()
        self.settings.setValue("reopen_files", bool(got.get("reopen", False)))
        self.settings.setValue("template_path", got["template_path"])
        self.settings.setValue("backups_keep", int(got["backups_keep"]))
        self.settings.setValue("autosave_minutes", int(got["autosave_minutes"]))
        self.settings.setValue("dxf_blocks", bool(got.get("dxf_blocks", True)))
        self.settings.setValue("pdf_colors", bool(got.get("pdf_colors", False)))
        self._set_autosave_timer()
        if got.get("drafting"):
            self._store_drafting(self.view())
        return True

    def _project_changed(self, d):
        i = self.tabs.indexOf(d)
        if i >= 0:
            self.tabs.setTabText(i, d.title())
        if d is self.doc():
            self._fill_sheets()
            self._fill_layers()
            self._update_ui()
            self._say_duplicates(d)
            self._show_missing_fp()
        self._trace_changed(d.project)
        self._checks_changed(d.project)
        self._props_changed(d.project)

    def _say_duplicates(self, d):
        """A duplicate tag or wire number, or a near miss (nearmiss.py), that wasn't there
        before the change: said on the command line (they are marked red on the drawing until
        fixed: dupes.py)."""
        from . import dupes, nearmiss, holes
        if getattr(d, "block_session", None) is not None:
            return
        dup_tags, dup_nums = dupes.find(d.project)
        full = holes.over(d.project)
        over = dupes.over_outlets(d.project)
        srcs = dupes.sources(d.project)
        terms = dupes.terminals(d.project)
        fps = dupes.footprints(d.project)
        lost = dupes.lost_footprints(d.project)
        near = nearmiss.in_project(d.project)

        def spot(s, m):
            return ("near", s.id, round(m[0][0], 4), round(m[0][1], 4))
        now = {("tag", t) for t in dup_tags} | {("num", n) for n in dup_nums} | {
            ("src", n) for n in srcs} | {("term", n) for n in terms} | {
            ("fp", n, len(g)) for n, g in fps.items()} | {
            ("lost", s.id, e.id, t) for s, e, t, _w in lost} | {
            ("over", t, tuple(sorted(e.attrs["OUTLET"] for _s, e in g[1])))
            for t, g in over.items()} | {
            spot(s, m) for s, got in near.items() for m in got} | {
            ("holes", n, w) for n, (_h, w) in full.items()}
        before = getattr(d, "_dupes_seen", None)
        d._dupes_seen = now
        if before is None:
            before = set()              # (a project opened with some: said once)
        new = now - before
        if new:
            newer = {k[1] for k in new if k[0] == "over"}
            text = dupes.describe(d.project,
                                  {t: g for t, g in dup_tags.items() if ("tag", t) in new},
                                  {n: g for n, g in dup_nums.items() if ("num", n) in new},
                                  {t: g for t, g in over.items() if t in newer},
                                  {s: [m for m in got if spot(s, m) in new]
                                   for s, got in near.items()},
                                  {n: g for n, g in srcs.items() if ("src", n) in new},
                                  {n: g for n, g in terms.items() if ("term", n) in new},
                                  {n: g for n, g in full.items()
                                   if ("holes", n, g[1]) in new},
                                  {n: g for n, g in fps.items() if ("fp", n, len(g)) in new})
            gone = dupes.describe_lost(d.project, [x for x in lost
                                                   if ("lost", x[0].id, x[1].id, x[2]) in new])
            text = "; ".join(t for t in (text and text + " (marked red on the drawing)",
                                         gone and gone + " (marked orange)") if t)
            if text:
                self._say(text, 10000)
        self._say_slotless(d)

    def _say_slotless(self, d):
        """A PLC module whose I/O wires can't take its addresses (no SLOT: wirenums.slotless)
        that wasn't so before the change, said on the command line (the owner, Dec 2 2026:
        "We'll add the slot warning to the next fix")."""
        from . import wirenums
        got = wirenums.slotless(d.project)
        now = {e.id for _s, e in got}
        before = getattr(d, "_slotless_seen", None)
        d._slotless_seen = now
        new = [(s, e) for s, e in got if e.id not in (before or set())]
        if not new:
            return
        names = ", ".join("%s (page %s)" % ((e.attrs.get("TAG") or "").strip() or e.block_name,
                                            d.project.sheet_number(s)) for s, e in new)
        self._say("%s %s no SLOT: the wires on %s I/O points take page numbers, not "
                  "their addresses. Type the slot in its attributes (double-click it)."
                  % (names, "has" if len(new) == 1 else "have",
                     "its" if len(new) == 1 else "their"), 10000)

    def _tab_changed(self, _i):
        v = self.view()
        self._show_block_tab(select=True)
        self._show_tb_tab(select=True)
        self.cmdline.attach(v)
        self._fill_sheets()
        self._fill_layers()
        self._update_ui()
        self._trace_follow()
        self._props_follow()
        self._show_missing_fp()
        if self._library_standard() and self.library_dialog.isVisible():
            self.library_panel.refresh()
        if v is not None:
            v.setFocus()

    def close_tab(self, index):
        """Close a tab: the project (asking to save it) when no other window shows it, else
        only this window on it."""
        w = self.tabs.widget(index)
        if not isinstance(w, Document):
            return True
        closing = not self.sharing(w)       # (the project itself, not one more window on it)
        if closing:
            if not self._maybe_save(w):
                return False
            self._drop_autosave(w)
            if not is_block_doc(w) and not is_tb_doc(w):
                self.drop_lock(w.project)
        self.tabs.removeTab(index)
        w.view.cancel()
        for f in (getattr(w, "listener", None), w.view._project_changed):
            if f in w.project.listeners:
                w.project.listeners.remove(f)
        if closing:
            # (the project's memory given back once the tab is gone: gcpolicy.sweep; a window
            # more on a project still open leaves little behind, kept until the next one)
            w.destroyed.connect(lambda _o=None: MainWindow._sweep_soon())
        w.deleteLater()
        if not self.is_main() and self.tabs.count() == 0 and self.isVisible():
            QTimer.singleShot(0, self.close)    # (a window of its own, emptied: it goes)
        return True

    # ---- windows (Open this sheet in a new window; tabs dragged out) -------------------------
    def is_main(self):
        return bool(self.family) and self.family[0] is self

    def documents(self):
        """[(window, document)] of every tab in this window's family."""
        out = []
        for win in list(self.family):
            for i in range(win.tabs.count()):
                d = win.tabs.widget(i)
                if isinstance(d, Document):
                    out.append((win, d))
        return out

    def sharing(self, d):
        """The other tabs (any window of the family) showing d's project."""
        return [(w, o) for w, o in self.documents() if o is not d and o.project is d.project]

    def _window_for(self, d, where=None):
        """A new window of the family with a tab on d's project (its view as d's), put on
        the other screen when there is one, else at `where` (a global point) or beside this
        one."""
        if is_block_doc(d) or is_tb_doc(d):
            QMessageBox.information(self, APP, "A %s being edited stays in its window: "
                                    "save or close it first." % (
                                        "block" if is_block_doc(d) else "title block"))
            return None
        win = MainWindow(self.family)
        nd = win.add_document(d.project)
        v, nv = d.view, nd.view
        nv.show_sheet(v.sheet_id)
        nv.current_layer = v.current_layer
        nv.wire_layer_picks = dict(C.wire_picks(v))
        win.resize(self.size())
        others = [sc for sc in QGuiApplication.screens() if sc is not self.screen()]
        if where is not None:
            win.move(where - QPoint(120, 12))
            win.show()
        elif others:
            win.setGeometry(others[0].availableGeometry())
            win.showMaximized()
        else:
            win.move(self.pos() + QPoint(40, 40))
            win.show()
        QApplication.processEvents()
        nv.zoom("sheet")
        win.raise_()
        win.activateWindow()
        return win

    def new_window(self, sheet_id=None):
        """Open this sheet in a new window (or the sheet sheet_id): the same project, so an
        edit in either is in both, with one Undo and one Save; the window can go on another
        screen. Returns the new window."""
        d = self.doc()
        if d is None:
            return None
        win = self._window_for(d)
        if win is not None and sheet_id is not None:
            win.view().show_sheet(sheet_id)
            win._fill_sheets()
        return win

    def move_to_new_window(self, d=None, where=None):
        """Move this project to a new window: its tab goes to a window of its own."""
        d = d or self.doc()
        if d is None:
            return None
        win = self._window_for(d, where)
        if win is not None:
            self.close_tab(self.tabs.indexOf(d))
        return win

    def tab_dropped(self, d, where):
        """A tab dragged away from the tab bar and let go at `where` (a global point): into
        the family's window there, else into a window of its own."""
        if not isinstance(d, Document) or self.tabs.indexOf(d) < 0:
            return
        at = QApplication.widgetAt(where)
        target = at.window() if at is not None else None
        if target is not self and target in self.family:
            if is_block_doc(d) or is_tb_doc(d):
                return
            nd = target.add_document(d.project)
            nd.view.show_sheet(d.view.sheet_id)
            nd.view.current_layer = d.view.current_layer
            nd.view.wire_layer_picks = dict(C.wire_picks(d.view))
            self.close_tab(self.tabs.indexOf(d))
            target.raise_()
            target.activateWindow()
        elif self.tabs.count() > 1 or not self.is_main():
            self.move_to_new_window(d, where)

    def _maybe_save(self, d):
        if is_block_doc(d):
            return self._ask_save_block(d)
        if is_tb_doc(d):
            return self._ask_save_title_block(d)
        if not d.project.is_modified():
            return True
        self.tabs.setCurrentWidget(d)
        if is_read_only(d.project):
            # (read-only: its changes can only go to a copy of your own)
            r = QMessageBox.question(self, APP, "%s is read-only. Save your changes to a copy "
                                     "of your own (Save As)?" % d.name(),
                                     QMessageBox.Save | QMessageBox.Discard |
                                     QMessageBox.Cancel)
            if r == QMessageBox.Save:
                return self.save_as()
            return r != QMessageBox.Cancel
        r = QMessageBox.question(self, APP, "Save changes to %s?" % d.name(),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Cancel:
            return False
        if r == QMessageBox.Save:
            return self.save()
        return True

    # ---- the files open when KanzonasCAD last closed, and the other copies running --------
    instances = None        # this copy's instances.Instances (set at start-up: __main__)
    reopen_extra = ()       # files the other copies had open when an update closed them

    def reopen_on(self):
        v = self.settings.value("reopen_files", False)
        return v in (True, "true", "1", 1)

    def open_files(self):
        """The saved files open in this window's family, in tab order (no untitled ones)."""
        out = []
        for _w, d in self.documents():
            if d.project.path and d.project.path not in out:
                out.append(d.project.path)
        return out

    def last_open_files(self):
        """The files open when KanzonasCAD last closed (those that still exist)."""
        try:
            got = json.loads(self.settings.value("open_files", "[]") or "[]")
        except (TypeError, ValueError):
            return []
        return [f for f in got if isinstance(f, str) and os.path.exists(f)]

    def reopen_last(self):
        """Open the files that were open when KanzonasCAD last closed (Options: Open the
        files...). Returns how many opened."""
        n = 0
        for f in self.last_open_files():
            if self.open_path(f) is not None:
                n += 1
        return n

    def answer_close_for_update(self):
        """Another copy asked this one to close for an update: close as Quit would (asking
        to save), and tell it so, with the files that were open."""
        files = self.open_files()
        ok = self.close()
        self.instances.answer(ok, files)
        if ok:
            QApplication.instance().quit()

    def close_other_copies(self):
        """Before an update replaces the program: every other running copy asked to close
        (each asks to save its changes). True when none is left running; else the user is
        told and the update stops."""
        if self.instances is None or not self.instances.others():
            return True
        self.statusBar().showMessage("Closing the other KanzonasCAD windows for the update...")
        closed, kept, files = self.instances.close_others()
        self.statusBar().clearMessage()
        MainWindow.reopen_extra = tuple(files)
        if kept:
            QMessageBox.warning(self, "Update", "%d other KanzonasCAD window%s stayed open (its "
                                "changes weren't saved). Close %s, then choose Update again."
                                % (kept, "" if kept == 1 else "s", "it" if kept == 1 else
                                   "them"))
            return False
        return True

    def closeEvent(self, e):
        if self.is_main():
            files = self.open_files()
            for other in self.family[1:]:
                if not other.close():
                    e.ignore()
                    return
        for i in reversed(range(self.tabs.count())):
            if not self.close_tab(i):
                e.ignore()
                return
        if self.is_main():
            for f in MainWindow.reopen_extra:       # (the other copies an update closed)
                if f not in files:
                    files.append(f)
            self.settings.setValue("open_files", json.dumps(files))
            self.settings.setValue("geometry", self.saveGeometry())
            self.settings.setValue("window_state", self.saveState())
            hand_over_clipboard()
        if self in self.family:
            self.family.remove(self)
        if getattr(self, "_manual_window", None) is not None:
            self._manual_window.close()
        from . import typing_focus
        typing_focus.remove(self._typing_filter)
        self.library_watch.stop()
        e.accept()
        # (deleted once closed: the application kept every window closed alive, with its menus,
        # project and caches, for as long as it ran; Perplexity's test report, Dec 23 2026)
        self.deleteLater()

    # ---- opening and saving ----------------------------------------------------------------
    def open_dialog(self):
        path, _f = QFileDialog.getOpenFileName(
            self, "Open", self._last_dir(),
            "Projects and drawings (*.kzcad *.dxf *.dwg);;KanzonasCAD project (*.kzcad);;"
            "DXF (*.dxf);;DWG (*.dwg)")
        if path:
            self.open_path(path)

    def open_path(self, path):
        from .paths import path_key
        path = os.path.abspath(path)
        for win, d in self.documents():
            if d.project.path and path_key(d.project.path) == path_key(path):
                win.tabs.setCurrentWidget(d)
                if win is not self:
                    win.raise_()
                    win.activateWindow()
                return d
        try:
            if path.lower().endswith((".dxf", ".dwg")):
                p = M.Project.new()
                s = p.sheets[0]
                s.title = os.path.splitext(os.path.basename(path))[0]
                ents, rep = fileio.read_drawing(path)
                # (its coordinates are the other program's: put it on the page, worked out
                # before it is added, so a big drawing's pieces are placed once)
                from . import scalefit
                box = None
                for e in ents:
                    box = G.bbox_union(box, e.bbox())
                plan = scalefit.placement(p, s, box)
                placed = None
                if plan is not None:
                    rescale, name, v, dx, dy = plan
                    if rescale:
                        # (a new project nobody has seen: set as it is made, as the title)
                        s.set_meta(dict(s.meta_dict(), scale=float(v), scale_name=name))
                        placed = s.scale_text()
                    else:
                        placed = "moved"
                    ents = [e.moved(dx, dy) for e in ents]
                rep = fileio.add_drawing(p, s, ents, rep, path)
                p.undo_stack.clear()
                p.saved_at = -1
                d = self.add_document(p)
                self._dxf_report(rep)
                if placed == "moved":
                    self.cmdline.add_history("The drawing was moved onto the sheet (it was "
                                             "drawn away from it in the DXF).")
                elif placed:
                    self.cmdline.add_history(
                        "The drawing is bigger than the sheet: the sheet's scale is %s (Fit; "
                        "the drawing stays real size), and the drawing is in the middle. Sheet "
                        "scale... changes it." % placed)
                d.view.zoom("sheet")
            else:
                got = self.lock_for_open(path)
                if got is None:
                    return None                 # (open elsewhere, and Cancel chosen)
                lock, why = got
                try:
                    p = M.Project.load(path)
                except M.NewerFileError as ex:
                    if lock is not None:
                        lock.release()
                    self.tell_newer_file(path, ex.saved_by, False)
                    return None
                except Exception:               # (said below, with the lock taken away first)
                    if lock is not None:
                        lock.release()
                    raise
                p.lock = lock
                d = self.add_document(p)
                if M.newer_than_running(p.saved_by):
                    self.tell_newer_file(path, p.saved_by, True)
                if why:
                    self.set_read_only(d, why)
                self._put_back_kinds(d)
                self._link_orphans(d)
                self._size_tags(d)
                self.say_library_differs(d)
        except Exception as ex:
            QMessageBox.warning(self, APP, "Couldn't open %s:\n%s" % (path, ex))
            return None
        self._remember(path)
        return d

    def tell_newer_file(self, path, saved_by, opened):
        """A project saved by a later KanzonasCAD than this one (the owner, Dec 7 2026: "I
        would rather drawings would know what version they were created on and let the user
        know"): which version saved it and which this is, and Check for updates... offered.
        opened: it opened all the same (nothing in it this version can't read)."""
        from . import __version__
        name = os.path.basename(path)
        if opened:
            text = ("%s was saved with KanzonasCAD %s, and this is KanzonasCAD %s.\n\nIt "
                    "opened, but anything a later version added to it may not show here, "
                    "and saving it with this version would leave that out. Update KanzonasCAD "
                    "before you change it." % (name, saved_by, __version__))
        else:
            text = ("%s was saved with KanzonasCAD %s, and this is KanzonasCAD %s.\n\nIt "
                    "holds something added after this version, so it can't be opened here. "
                    "Update KanzonasCAD and open it again." % (name, saved_by, __version__))
        box = QMessageBox(QMessageBox.Warning, APP, text, QMessageBox.NoButton, self)
        update = box.addButton("Check for updates...", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Close)
        box.exec()
        if box.clickedButton() is update:
            self.check_updates(True)

    def _link_orphans(self, d):
        """A project opened with footprints linked to no device whose tag a device has (placed
        before it was drawn, as tags.link_orphans links them at every change now): linked,
        one step (Undo takes it back), and said."""
        from . import tags
        if not tags.orphan_footprints(d.project):
            return
        with d.project.edit("Link footprints to their devices") as ed:
            got = tags.link_orphans(ed, d.project)
        names = sorted(e.attrs.get("TAG", "") for _s, e, _d in got)
        one = len(got) == 1
        self._say("Linked %d footprint%s to the device%s with %s tag%s: %s (Undo takes it "
                  "back)" % (len(got), "" if one else "s", "" if one else "s",
                             "its" if one else "their", "" if one else "s", ", ".join(names)),
                  15000)

    def _size_tags(self, d):
        """A project opened with symbol copies whose tag isn't sized on paper (M.unsized_tags):
        asked once whether to make them match (the owner, Dec 15 2026: "Yes it should fix my
        copies", asked rather than done, as another's drawing may have them on purpose). No
        is kept in the project, so it isn't asked again."""
        p = d.project
        if p.settings.get("tag_sizes_asked") or is_read_only(p):
            return
        found = M.unsized_tags(p)
        if not found:
            return
        got = self.ask_size_tags(p, found)
        if got is None:
            return
        if got:
            with p.edit("Size symbol tags on paper") as ed:
                M.size_tags(ed, p, found)
            self._say("%d symbol tag%s sized on paper (Undo takes it back)" % (
                len(found), "" if len(found) == 1 else "s"), 12000)
        else:
            with p.edit("Leave symbol tags as they are") as ed:
                ed.project_settings({"tag_sizes_asked": True})

    def ask_size_tags(self, project, found):
        """_size_tags' question: True for Make them match, False for Leave them (kept, not
        asked again), None for neither (nothing changed, asked at the next open)."""
        names = sorted({e.attrs.get("TAG") or e.block for _s, e in found})
        shown = ", ".join(names[:6]) + (", ..." if len(names) > 6 else "")
        h = float(project.settings.get("tag_height", 0.1))
        box = QMessageBox(QMessageBox.Question, APP, (
            "%d symbol tag%s in this project print%s at another size than the rest (%s): "
            "%s sized in the drawing, not on paper.\n\nMake %s match the project's Tag height "
            "(%g in on paper)? Undo takes it back." % (
                len(found), "" if len(found) == 1 else "s", "s" if len(found) == 1 else "",
                shown, "it is" if len(found) == 1 else "they are",
                "it" if len(found) == 1 else "them", h)), QMessageBox.NoButton, self)
        yes = box.addButton("Make them match", QMessageBox.AcceptRole)
        box.addButton("Leave them", QMessageBox.RejectRole)
        box.exec()
        return box.clickedButton() is yes

    def _put_back_kinds(self, d):
        """A project opened that lost a symbol or footprint to one of the other kind with
        the same name (before they were kept apart): the lost one brought back from the
        library, its copies drawn with it again (one step: Undo takes it back), and said."""
        from . import block_editor as BE
        found, missing = BE.lost_kinds(d.project, self.library)
        if found:
            with d.project.edit("Put back blocks of the same name") as ed:
                n = BE.put_back_kinds(ed, d.project, found)
            self._say("%d cop%s of %s drew a block of the other kind with the same name: the "
                      "library's %s put back for them" % (
                          n, "ies" if n != 1 else "y", ", ".join(f[0] for f in found),
                          " and ".join(sorted({f[1] for f in found}))), 12000)
        for name, kind, n in missing:
            self._say("%d cop%s of %s on %s sheets draw%s the %s of that name: the library "
                      "has no %s %s to put back" % (
                          n, "ies" if n != 1 else "y", name,
                          "panel" if kind == "footprint" else "schematic",
                          "" if n != 1 else "s", "symbol" if kind == "footprint" else
                          "footprint", kind, name), 12000)

    def save(self):
        d = self.doc()
        if d is None:
            return False
        if is_block_doc(d):
            return self.save_block()
        if is_tb_doc(d):
            return self.save_title_block()
        if self.refuse_read_only_save(d):
            return False
        if not d.project.path:
            return self.save_as()
        return self._save_to(d, d.project.path)

    def save_as(self):
        d = self.doc()
        if d is None:
            return False
        if is_block_doc(d):
            return self.save_block()
        if is_tb_doc(d):
            return self.save_title_block()
        start = d.project.path or os.path.join(self._last_dir(), d.name() + M.FILE_SUFFIX)
        if is_read_only(d.project):         # (your own copy: beside it, a name of its own)
            start = os.path.splitext(start)[0] + " (copy)" + M.FILE_SUFFIX
        path, _f = QFileDialog.getSaveFileName(self, "Save project", start,
                                               "KanzonasCAD project (*.kzcad)")
        if not path:
            return False
        if not path.lower().endswith(M.FILE_SUFFIX):
            path += M.FILE_SUFFIX
        return self._save_to(d, path)

    def save_copy_as(self):
        """Save a copy as...: the project written to another file, the window staying on its
        own file with its changes still to save (0.34). Returns whether it was written."""
        d = self.doc()
        if d is None or is_block_doc(d) or is_tb_doc(d):
            self._say("Save a copy as saves a project: show one first")
            return False
        base = d.project.path or os.path.join(self._last_dir(), d.name() + M.FILE_SUFFIX)
        start = os.path.splitext(base)[0] + " (copy)" + M.FILE_SUFFIX
        path, _f = QFileDialog.getSaveFileName(self, "Save a copy as", start,
                                               "KanzonasCAD project (*.kzcad)")
        if not path:
            return False
        if not path.lower().endswith(M.FILE_SUFFIX):
            path += M.FILE_SUFFIX
        return self._save_copy_to(d, path)

    def _save_copy_to(self, d, path):
        from . import filelock
        from .paths import path_key
        path = os.path.abspath(path)
        if d.project.path and path_key(path) == path_key(d.project.path):
            self._say("That is this project's own file: Save (Ctrl+S) saves it there")
            return False
        for win, o in self.documents():
            if getattr(o, "project", None) is not None and o.project.path and \
                    path_key(o.project.path) == path_key(path):
                self._say("%s is open here: close it first, or choose another name" % path)
                return False
        held = filelock.read(path)
        if held is not None:          # ({}: a note not readable, held by someone)
            QMessageBox.warning(self, APP, "%s\nIt can't be saved over while it is open there: "
                                "choose another name." % filelock.describe(path, held))
            return False
        try:
            d.project.save_copy(path, backups=self.backups_keep())
        except OSError as ex:
            QMessageBox.warning(self, APP, "Couldn't save a copy as %s:\n%s" % (path, ex))
            return False
        self._remember(path)
        self.statusBar().showMessage("Saved a copy as %s" % path, 4000)
        return True

    def _save_to(self, d, path):
        path = os.path.abspath(path)        # (C:\\a\\b on Windows, as Open gives it)
        from .paths import path_key
        if is_read_only(d.project) and d.project.path and \
                path_key(path) == path_key(d.project.path):
            self._say(READ_ONLY_SAVE)       # (never over the original: Save As another name)
            return False
        if not self.lock_for_save(d, path):
            return False
        try:
            d.project.save(path, backups=self.backups_keep())
        except OSError as ex:
            self.finish_save_lock(d, False)
            QMessageBox.warning(self, APP, "Couldn't save %s:\n%s" % (path, ex))
            return False
        self.finish_save_lock(d, True)
        self._drop_autosave(d)
        d.autosave_key = path
        self._remember(path)
        for win, o in self.documents():
            if o.project is d.project:
                win._project_changed(o)
        self.statusBar().showMessage("Saved %s" % path, 4000)
        return True

    # ---- autosave and recovery ----------------------------------------------------------------
    def _drop_autosave(self, d):
        from . import backup
        try:
            backup.remove_autosave(d.autosave_key)
        except OSError as ex:
            self.statusBar().showMessage("Couldn't remove the autosave copy: %s" % ex, 5000)

    def autosave(self):
        """Write every project with unsaved changes to the recovery folder (never over your
        own file)."""
        from . import backup
        n = 0
        for i in range(self.tabs.count()):
            d = self.tabs.widget(i)
            if isinstance(d, Document) and d.project.is_modified() and not is_block_doc(d) \
                    and not is_tb_doc(d) \
                    and getattr(d.project, "autosaved_at", None) != d.project.revision:
                try:
                    backup.write_autosave(d.project, d.autosave_key)
                    # (another window showing it, or the next tick with nothing new, skips it)
                    d.project.autosaved_at = d.project.revision
                    n += 1
                except OSError as ex:
                    self.statusBar().showMessage("Autosave failed: %s" % ex, 8000)
                    return n
        if n:
            self.statusBar().showMessage("Autosaved %d project(s)" % n, 3000)
        return n

    def offer_recovery(self):
        """At start-up: projects that didn't close normally (a crash, a power cut) left their
        autosave copies; offer to open them. Returns how many were opened."""
        from . import backup
        left = backup.leftovers(self._recent())
        if not left:
            return 0
        import time
        lines = []
        for _p, orig, t, ro in left:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(t))
            lines.append("%s (autosaved %s)" % (
                orig or ("a read-only copy of %s, as an unsaved project" % ro if ro else
                         "an unsaved project"), when))
        r = QMessageBox.question(
            self, APP, "KanzonasCAD didn't close normally last time. Recover these projects "
            "from their autosave copies?\n\n" + "\n".join(lines) + "\n\nNo deletes the "
            "copies.", QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
        if r == QMessageBox.Cancel:
            return 0
        opened = 0
        for p, orig, _t, _ro in left:
            if r == QMessageBox.Yes:
                try:
                    proj = M.Project.load(p)
                except (OSError, ValueError, KeyError) as ex:
                    self._damaged_recovery(p, orig, ex)
                    continue
                proj.path = orig or None
                proj.saved_at = -1              # recovered: not saved yet
                # (its file open for editing elsewhere since: recovered read-only, Save As
                # keeps it; Cancel too, so the work recovered isn't lost)
                got = self.lock_for_open(orig) if orig else (None, None)
                lock, why = got if got is not None else (None, "Cancel was chosen")
                proj.lock = lock
                d = self.add_document(proj)
                d.autosave_key = orig or d.autosave_key
                if why:
                    self.set_read_only(d, why)
                self._project_changed(d)
                opened += 1
            try:
                os.remove(p)
            except OSError as ex:
                self.statusBar().showMessage("Couldn't remove the autosave copy %s: %s"
                                             % (p, ex), 8000)
        if r == QMessageBox.Yes:
            self.statusBar().showMessage("Recovered %d project(s): save them to keep them."
                                         % opened, 8000)
        return opened

    def _damaged_recovery(self, p, orig, ex):
        """An autosave copy that can't be read (cut off by a crash or a full disk): said, and
        set aside, kept but not offered again; the project's own file and its backups are
        untouched."""
        from . import backup
        try:
            kept = backup.set_aside(p)
        except OSError as why:
            kept, ex = p, "%s\n(and it couldn't be set aside: %s)" % (ex, why)
        QMessageBox.warning(
            self, APP, "The autosave copy of %s is damaged and couldn't be recovered:\n%s"
            "\n\nIt is kept as %s.%s" % (
                orig or "an unsaved project or one not in the recent files", ex, kept,
                "\nThe project's own file and the backups beside it weren't touched: open "
                "the file, or the newest backup (File > Open backups folder)."
                if orig else ""))

    def open_backups_folder(self):
        from . import backup
        d = self.doc()
        if d is None or not d.project.path:
            QMessageBox.information(self, APP, "Save the project first: its backups go in a "
                                    "folder beside it.")
            return
        folder = backup.backup_folder(d.project.path)
        if not os.path.isdir(folder):
            QMessageBox.information(self, APP, "No backups yet. Each Save keeps the version "
                                    "before it in:\n%s" % folder)
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _import_dir(self):
        """Where Import DXF or DWG starts: the folder imported from last (manufacturers'
        drawings usually sit together), else the projects' folder."""
        d = self.settings.value("import_dir", "") or ""
        return d if d and os.path.isdir(d) else self._last_dir()

    def _last_dir(self):
        return self.settings.value("last_dir", os.path.expanduser("~"))

    def _remember(self, path):
        from .paths import recent_list
        self.settings.setValue("last_dir", os.path.dirname(path))
        # (each file once, however its name was written: the Save window gives C:/a/b,
        # Explorer C:\\a\\b; up to 0.15.6 both stayed in the list)
        self.settings.setValue("recent", json.dumps(recent_list(self._recent(), path,
                                                                MAX_RECENT)))

    def _recent(self):
        try:
            r = json.loads(self.settings.value("recent", "[]"))
            from .paths import follow_drive, recent_list
            return recent_list([follow_drive(p) for p in r if isinstance(p, str)])
        except (TypeError, ValueError):
            return []

    def _fill_recent(self):
        m = self.recent_menu
        m.clear()
        recent = [p for p in self._recent() if os.path.exists(p)]
        if not recent:
            a = m.addAction("(none)")
            a.setEnabled(False)
        for p in recent:
            m.addAction(p, lambda p=p: self.open_path(p))

    # ---- DXF and PDF -----------------------------------------------------------------------
    def import_dxf(self):
        d = self.doc()
        if d is None:
            return
        path, _f = QFileDialog.getOpenFileName(self, "Import DXF or DWG", self._import_dir(),
                                               "Drawings (*.dxf *.dwg);;DXF (*.dxf);;DWG (*.dwg)")
        if not path:
            return
        self.settings.setValue("import_dir", os.path.dirname(path))
        try:
            rep = fileio.import_dxf(d.project, d.view.sheet(), path)
        except Exception as ex:
            QMessageBox.warning(self, APP, "Couldn't read %s:\n%s" % (path, ex))
            return
        self._dxf_report(rep)
        d.view.zoom("extents")
        self.offer_simplify(d.view, rep.get("ids"))

    def import_picture(self, path=None, at=None):
        """Import picture or SVG into this sheet...: a picture kept in the project, 2" wide on
        paper, or an SVG's lines and texts (svg_import.py), in the middle of the view (or at
        at: where it was dropped), selected; one undoable step. The ids added ([] when not)."""
        d = self.doc()
        if d is None:
            return []
        if path is None:
            path, _f = QFileDialog.getOpenFileName(
                self, "Import picture or SVG", self._import_dir(),
                "Pictures and SVG (*.png *.jpg *.jpeg *.bmp *.gif *.svg);;SVG (*.svg)")
            if not path:
                return []
        self.settings.setValue("import_dir", os.path.dirname(path))
        v = d.view
        if at is None:
            at = v.to_world(v.rect().center())
        from . import svg_import
        try:
            if path.lower().endswith(".svg"):
                rep = fileio.import_dxf(d.project, v.sheet(), path, at)
                what = "%d line(s) and shape(s) and text(s) from the SVG" % rep["count"]
            else:
                rep = fileio.import_picture(d.project, v.sheet(), path, at)
                what = "the picture (kept in the project; drag a corner grip to size it)"
        except svg_import.TooComplex as ex:
            QMessageBox.information(self, APP, "%s is too complex to bring in as lines (%s). "
                                    "Simple drawings (a logo, an outline) come in; save this "
                                    "one as a PNG to bring it in as a picture."
                                    % (os.path.basename(path), ex))
            return []
        except (OSError, ValueError) as ex:
            QMessageBox.warning(self, APP, "Couldn't read %s:\n%s" % (path, ex))
            return []
        v.set_selection(set(rep["ids"]))
        msg = "Imported %s" % what
        if rep["skipped"]:
            msg += "; left out: " + ", ".join("%d %s" % (n, k)
                                              for k, n in sorted(rep["skipped"].items()))
        self._say(msg)
        return rep["ids"]

    def ask_simplify(self, count, show):
        """The Simplify window: how to simplify count objects; show(opts) works it out and
        selects what would go (a Plan). Returns the options for simplify.plan, or None (a
        test replaces it)."""
        from .dialogs import simplify_dialog
        return simplify_dialog(self, count, show, self.settings)

    def offer_simplify(self, view, ids):
        """After Import DXF or PDF (0.35; the owner: "Command + after import"): the Simplify
        window on what came in, unless it was turned off in it ("Offer after each import")."""
        if not ids or str(self.settings.value("simplify_after_import", True)).lower() in (
                "false", "0"):
            return
        sheet = view.sheet()
        ents = [sheet.entities[i] for i in ids if i in sheet.entities]
        if any(e.kind in ("line", "polyline", "arc", "circle") for e in ents):
            C.simplify_objects(view, ents)
            view.update()

    def ask_pdf_import(self, path, pages, k):
        """The Import PDF window: {"page", "scale", "filled"} or None (a test replaces it)."""
        from .dialogs import pdf_import_dialog
        return pdf_import_dialog(self, os.path.basename(path), pages, k)

    def import_pdf(self, path=None, at=None, anchor="center"):
        """Import PDF into this sheet...: a page's lines and text (pdf_import.py), one
        undoable step, selected. at: where its middle goes (a PDF dropped on the drawing);
        None keeps the page's lower left corner at 0,0. Returns the ids added."""
        from . import pdf_import
        d = self.doc()
        if d is None:
            return []
        if path is None:
            path, _f = QFileDialog.getOpenFileName(self, "Import PDF", self._import_dir(),
                                                   "PDF (*.pdf)")
            if not path:
                return []
        try:
            pages = pdf_import.page_count(path)
        except (pdf_import.PdfError, OSError) as ex:
            QMessageBox.warning(self, APP, "Couldn't read %s:\n%s" % (path, ex))
            return []
        s = d.view.sheet()
        got = self.ask_pdf_import(path, pages, s.k())
        if got is None:
            return []
        self.settings.setValue("import_dir", os.path.dirname(path))
        try:
            rep = fileio.import_pdf(d.project, s, path, got["page"], got["scale"],
                                    got["filled"], at, anchor)
        except (pdf_import.PdfError, OSError) as ex:
            QMessageBox.warning(self, APP, "Couldn't read %s:\n%s" % (path, ex))
            return []
        self._pdf_report(rep)
        if rep["ids"]:
            d.view.set_selection(set(rep["ids"]))
            if at is None:
                d.view.zoom("extents")
        d.view.update()
        self.offer_simplify(d.view, rep["ids"])
        return rep["ids"]

    def _pdf_report(self, rep):
        msg = "Imported %s: %d line(s) and shape(s), %d circle(s), %d text(s)." % (
            rep["units"], rep["lines"], rep["circles"], rep["texts"])
        if rep["skipped"]:
            msg += " Left out: " + ", ".join("%s (%d)" % kv for kv in sorted(rep["skipped"].items()))
        if not rep["count"]:
            msg += (" Nothing on it could be brought in: a scan or a picture saved as PDF has "
                    "no lines or text in it, only dots.")
        elif not rep["texts"]:
            msg += " No text came in: its text may be drawn as letter shapes."
        self.cmdline.add_history(msg)
        self.statusBar().showMessage(msg, 8000)

    # ---- files dragged in (Explorer, a file manager) ----------------------------------------
    DROP_TYPES = (".dxf", ".dwg", ".pdf", M.FILE_SUFFIX) + fileio.PICTURE_TYPES + (".svg",)

    @classmethod
    def _dropped_paths(cls, mime):
        """The local files of a drag that KanzonasCAD takes (DXF, DWG, PDF, pictures, SVG,
        projects)."""
        if mime is None or not mime.hasUrls():
            return []
        out = []
        for u in mime.urls():
            p = u.toLocalFile()
            if not p:
                continue
            # (Qt gives C:/Users/... on Windows: the system's own form, C:\Users\..., for the
            # messages and for finding a project already open)
            p = os.path.normpath(p)
            if p.lower().endswith(cls.DROP_TYPES) and os.path.isfile(p):
                out.append(p)
        return out

    def dragEnterEvent(self, e):
        if self._dropped_paths(e.mimeData()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if self._dropped_paths(e.mimeData()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        paths = self._dropped_paths(e.mimeData())
        if not paths:
            e.ignore()
            return
        e.acceptProposedAction()
        d = self.doc()
        at = None
        if d is not None:
            v = d.view
            q = v.mapFrom(self, e.position().toPoint())
            if v.rect().contains(q):
                at = v.to_world(q)
        self.drop_files(paths, at)

    def drop_files(self, paths, at=None):
        """Files dropped on the window. A DXF or DWG dropped on the drawing (at: the point it
        was let go, on the sheet shown) is imported into that sheet with its middle there,
        several side by side, one undoable step each, and selected; dropped anywhere else
        (the tab bar, the ribbon, an empty window) it opens as a project of its own, as
        Open... does. A project opens."""
        d = self.doc()
        imported = []
        dropped = []                    # (DXFs and DWGs: Simplify offered once for all)
        for path in paths:
            if path.lower().endswith(fileio.PICTURE_TYPES + (".svg",)):
                if d is not None:
                    imported += self.import_picture(path, at)
                else:
                    QMessageBox.information(self, APP, "Open or start a project first: a "
                                            "picture is brought into a sheet (%s)" % path)
                continue
            if path.lower().endswith(".pdf"):
                # (a PDF goes into the drawing shown: where it was let go, or as the page was)
                if d is not None:
                    got = self.import_pdf(path, at, "left" if imported else "center")
                    imported += got
                    bb = None
                    for i in got:
                        bb = G.bbox_union(bb, d.view.sheet().entities[i].bbox())
                    if at is not None and bb is not None:
                        # (the next file beside this one, not on top of it)
                        at = (bb[2] + max(bb[2] - bb[0], bb[3] - bb[1]) * 0.1, at[1])
                else:
                    QMessageBox.information(self, APP, "Open or start a project first: a PDF "
                                            "is brought into a sheet (%s)" % path)
                continue
            drawing = path.lower().endswith((".dxf", ".dwg"))
            if not drawing or d is None or at is None:
                self.open_path(path)
                continue
            try:
                rep = fileio.import_dxf(d.project, d.view.sheet(), path, at,
                                        "left" if imported else "center")
            except Exception as ex:     # (any reader failure: told, as Import does)
                QMessageBox.warning(self, APP, "Couldn't read %s:\n%s" % (path, ex))
                continue
            self.settings.setValue("import_dir", os.path.dirname(path))
            self._dxf_report(rep)
            imported += rep["ids"]
            dropped += rep["ids"]
            bb = rep.get("bbox")
            if bb is not None:
                # the next file goes beside this one, not on top of it
                gap = max(bb[2] - bb[0], bb[3] - bb[1]) * 0.1
                at = (bb[2] + gap, at[1])
            self.cmdline.add_history("%s dropped on the drawing: imported where it was let go "
                                     "(Import DXF or DWG into this sheet... keeps its own "
                                     "coordinates)" % os.path.basename(path))
        if imported:
            d.view.set_selection(set(imported))
            d.view.update()
        if dropped:
            self.offer_simplify(d.view, dropped)
        return imported

    def _dxf_report(self, rep):
        msg = "Imported %d object(s); drawing units: %s." % (rep["count"], rep["units"])
        if rep.get("reader") == "ODA File Converter":
            msg += " (Read with the ODA File Converter.)"
        elif str(rep.get("reader", "")).startswith("ezdwg"):
            msg += " (Read the older way: %s.)" % rep["reader"][len("ezdwg ("):-1]
        if rep.get("from_layouts"):
            msg += (" Its model space was all but empty: %d object(s) came from its layout "
                    "(paper space)." % rep["from_layouts"])
        if rep["skipped"]:
            msg += " Skipped: " + ", ".join("%s x%d" % kv for kv in sorted(rep["skipped"].items()))
        simplified = _simplified_hatches(rep)
        if simplified:
            msg += " " + simplified
        self.cmdline.add_history(msg)
        self.statusBar().showMessage(msg, 8000)
        # what was left out, said where it can't be missed (a drawing that came in with only a
        # few lines gave no sign why). Points aren't drawn anyway (a dimension's are hidden)
        left = {t: n for t, n in rep["skipped"].items() if t != "POINT"}
        if left:
            QMessageBox.information(
                self, "Import", "Imported %d object(s). Left out, as KanzonasCAD can't draw "
                "them: %s.\n\nIf something you need is missing, saving the drawing as DXF in "
                "the program that made it (exploding what's left out first) usually brings it "
                "in.%s" % (rep["count"], ", ".join("%s (%d)" % (_kind_name(t), n)
                                                    for t, n in sorted(left.items())),
                           "\n\n" + simplified if simplified else ""))
        elif simplified:
            QMessageBox.information(self, "Import", "Imported %d object(s). %s"
                                    % (rep["count"], simplified))

    # ---- parts on devices (partsassign.py) -------------------------------------------------
    def ask_part(self, parts, brand):
        """The Assign part window: (part id, brand) or None (a test replaces it)."""
        from .dialogs import assign_part_dialog
        return assign_part_dialog(self, parts, brand)

    def assign_part(self):
        """Assign part...: a part from the library on every selected device using its
        symbol, one undoable step. How many took it."""
        from . import partsassign as PA
        d = self.doc()
        if d is None:
            return 0
        s = d.view.sheet()
        ents = PA.devices(s, d.view.sel)
        if not ents:
            self._say("Assign part: select the devices first (contactors, relays...)")
            return 0
        brand = d.project.settings.get("brand", "") or ""
        parts = PA.candidates(self.library, ents, brand)
        if not parts:
            self._say("No part in your library uses %s yet (Library > New part..., or Save "
                      "to library as part)" % ", ".join(sorted({e.block_name for e in ents})))
            return 0
        got = self.ask_part(parts, brand)
        if got is None:
            return 0
        pid, brand = got
        part = next((p for p in parts if p.id == pid), None)
        if part is None:
            return 0
        with d.project.edit("Assign part") as ed:
            if brand != (d.project.settings.get("brand", "") or ""):
                ed.project_settings({"brand": brand})
            n = PA.assign(ed, d.project, s, ents, part)
        left = len(ents) - n
        self._say("%s on %d device(s)%s" % (part.label(), n,
                                             "; %d use another symbol and kept theirs" % left
                                             if left else ""))
        return n

    def save_as_part(self):
        """Save to library as part: the one selected device as a part in the library (its
        symbol and footprint saved there too when the library hasn't got them)."""
        from . import partsassign as PA
        d = self.doc()
        if d is None:
            return None
        ents = PA.devices(d.view.sheet(), d.view.sel)
        if len(ents) != 1:
            self._say("Save to library as part: select one device")
            return None
        dev = ents[0]
        part, why = PA.part_from(d.project, dev)
        if part is None:
            self._say("Save to library as part: " + why)
            return None
        try:
            for kind, name in (("symbol", part.symbol), ("footprint", part.footprint)):
                if name and self.library.get(kind, name) is None:
                    # (by name and kind: a footprint kept as "name (footprint)" goes in under
                    # its own name)
                    defn = M.project_block(d.project, name, kind)
                    if defn is not None:
                        self.library.save_block(M.renamed_block(defn, name))
            same = [p for p in self.library.parts()
                    if (p.manufacturer.lower(), p.catalog.lower()) ==
                    (part.manufacturer.lower(), part.catalog.lower())]
            if same:
                part.id = same[0].id    # (that part again: updated, not a second one)
            self.library.save_part(part)
        except OSError as ex:
            QMessageBox.warning(self, APP, "Couldn't save the part to the library (%s):\n%s"
                                % (self.library.folder, ex))
            return None
        self.library_panel.refresh()
        self._say("Saved %s to your library as a part%s" % (
            part.label(), " (with its footprint %s)" % part.footprint if part.footprint else ""))
        return part

    def pdf_colors(self):
        """Export to PDF in the layers' colors: the last pick in the Export to PDF window (Save
        as type) or in Options (one setting; off to start: black and white)."""
        v = self.settings.value("pdf_colors", False)
        return v not in (False, "false", "0", 0, None)

    def dxf_blocks(self):
        """Export DXF with symbols and footprints as blocks (Options; on to start, 0.20)."""
        v = self.settings.value("dxf_blocks", True)
        return v not in (False, "false", "0", 0)

    def export_dxf(self):
        d = self.doc()
        if d is None:
            return
        s = d.view.sheet()
        name = "%s-%s.dxf" % (d.name(), d.project.sheet_number(s))
        path, _f = QFileDialog.getSaveFileName(self, "Export sheet to DXF",
                                               os.path.join(self._last_dir(), name), "DXF (*.dxf)")
        if not path:
            return
        try:
            fileio.export_dxf(d.project, s, path, blocks=self.dxf_blocks())
        except Exception as ex:         # (any failure said: open in another program, 0.26)
            dialogs.write_failed(self, APP, path, ex)
            return
        self.statusBar().showMessage("Exported %s" % path, 5000)

    def export_dxf_all(self):
        d = self.doc()
        if d is None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Export all sheets to DXF: folder",
                                                  self._last_dir())
        if not folder:
            return
        n = 0
        for s in d.project.sheets:
            path = os.path.join(folder, "%s-%s.dxf" % (d.name(), d.project.sheet_number(s)))
            try:
                fileio.export_dxf(d.project, s, path, blocks=self.dxf_blocks())
            except Exception as ex:     # (any failure said, and the export stops there)
                dialogs.write_failed(self, APP, path, ex)
                break
            n += 1
        self.statusBar().showMessage("Exported %d of %d sheet(s) to %s" % (
            n, len(d.project.sheets), folder), 5000)

    def export_dwg(self):
        """Export this sheet to DWG... (0.41): the drawing Export to DXF writes, as an AutoCAD
        2000 DWG (dwgwrite); what a DWG couldn't keep is said after."""
        d = self.doc()
        if d is None:
            return
        s = d.view.sheet()
        name = "%s-%s.dwg" % (d.name(), d.project.sheet_number(s))
        path, _f = QFileDialog.getSaveFileName(self, "Export sheet to DWG",
                                               os.path.join(self._last_dir(), name), "DWG (*.dwg)")
        if not path:
            return
        from . import dwgwrite
        try:
            lost, colors = dwgwrite.export_dwg(d.project, s, path, blocks=self.dxf_blocks())
        except Exception as ex:         # (any failure said: open in another program, 0.26)
            dialogs.write_failed(self, APP, path, ex)
            return
        self._dwg_said("Exported %s" % path, lost, colors)

    def export_dwg_all(self):
        d = self.doc()
        if d is None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Export all sheets to DWG: folder",
                                                  self._last_dir())
        if not folder:
            return
        from . import dwgwrite
        n = 0
        lost, colors = [], set()
        for s in d.project.sheets:
            path = os.path.join(folder, "%s-%s.dwg" % (d.name(), d.project.sheet_number(s)))
            try:
                got, c = dwgwrite.export_dwg(d.project, s, path, blocks=self.dxf_blocks())
            except Exception as ex:     # (any failure said, and the export stops there)
                dialogs.write_failed(self, APP, path, ex)
                break
            lost.extend("Sheet %s: %s" % (d.project.sheet_number(s), x) for x in got)
            colors.update(c)
            n += 1
        self._dwg_said("Exported %d of %d sheet(s) to %s" % (n, len(d.project.sheets), folder),
                       lost, sorted(colors))

    def _dwg_said(self, done, lost, colors):
        """After Export to DWG: done in the status bar, with how many colors were made the
        nearest of AutoCAD 2000's 255 (every project's are: the default WIRES red is one, so
        no box for them alone); what the DWG lost (groups, objects left out) in a box, with
        the colors."""
        if colors:
            done += " (%d color(s) written as the nearest of AutoCAD 2000's 255)" % len(colors)
        self.statusBar().showMessage(done, 10000)
        if lost:
            text = "\n\n".join(lost)
            if colors:
                text += ("\n\nColors written as the nearest of AutoCAD 2000's 255: %s."
                         % ", ".join(colors))
            QMessageBox.information(self, APP, "Exported, in AutoCAD 2000 format, which "
                                    "every AutoCAD since opens.\n\n" + text)

    PDF_BW = "PDF in black and white (*.pdf)"
    PDF_COLOR = "PDF in color (*.pdf)"

    def export_pdf(self):
        """Export to PDF...: every sheet into one PDF, in black and white or in color, as
        picked in the window's Save as type (the owner, 0.26: asked at export; the last pick
        kept, the same setting as Options' Export to PDF in the layers' colors)."""
        d = self.doc()
        if d is None:
            return
        types = [self.PDF_BW, self.PDF_COLOR]
        if not self.revise_before_print(d.project, "Export"):
            return
        path, picked = QFileDialog.getSaveFileName(
            self, "Export to PDF", os.path.join(self._last_dir(), d.name() + ".pdf"),
            ";;".join(types), types[self.pdf_colors()])
        if not path:
            return
        if picked in types:
            self.settings.setValue("pdf_colors", picked == self.PDF_COLOR)
        if self._fits_or_go_on(d.project, d.project.sheets, "Export") != "go":
            return
        color = self.pdf_colors()
        notes = []
        try:
            n = fileio.export_pdf(d.project, path, mono=not color, note=notes.append)
        except Exception as ex:         # (any failure said: open in another program, 0.26)
            dialogs.write_failed(self, APP, path, ex)
            return
        if n:
            self.note_printed(d.project)
        for msg in notes:
            self.cmdline.add_history(msg)
        self.statusBar().showMessage(" ".join(["Exported %d sheet(s) to %s (%s)." % (
            n, path, "in color" if color else "black and white")] + notes), 5000)

    def _misfits(self, p, sheets):
        """[(sheet, [(entity, why)])] of the sheets chosen whose drawing doesn't fit at their
        scale (a panel sheet, or one not 1:1), with what doesn't (scalefit.culprits)."""
        from . import scalefit
        out = []
        for s in sheets:
            if (s.kind == "panel" or abs(s.scale - 1.0) > 1e-12) and scalefit.outside(p, s):
                out.append((s, scalefit.culprits(p, s)))
        return out

    def _misfit_text(self, p, bad, what):
        """The question for _fits_or_go_on: each sheet by its number and title, and what on it
        doesn't fit (up to five things a sheet, then how many more)."""
        from . import scalefit
        lines = []
        for s, found in bad:
            head = 'Sheet %s "%s"' % (p.sheet_number(s), s.title) if s.title else \
                "Sheet %s" % p.sheet_number(s)
            whys = sorted({why for _e, why in found}) or ["past the border"]
            names = [scalefit.describe(e) for e, _why in found[:5]]
            more = len(found) - len(names)
            lines.append("%s, %s: %s%s" % (head, " and ".join(whys), ", ".join(names) or
                                           "its drawing", (" and %d more" % more)
                                           if more > 0 else ""))
        back = "the Print window again" if what == "Print" else "nothing is exported"
        return ("These don't fit on their sheet at its scale: they would print cut off or "
                "under the title block.\n\n%s\n\n%s anyway? Go back: %s (Fit, in the status "
                "bar's Scale or Sheet scale..., makes a drawing fit). Show them: goes to the "
                "sheet with them selected." % ("\n".join(lines), what, back))

    def ask_fit(self, text, what):
        """The doesn't-fit question: "go" (print or export anyway), "back" or "show" (a test
        replaces it)."""
        box = QMessageBox(QMessageBox.Question, APP, text, QMessageBox.NoButton, self)
        go = box.addButton("%s anyway" % what, QMessageBox.AcceptRole)
        back = box.addButton("Go back", QMessageBox.RejectRole)
        show = box.addButton("Show them", QMessageBox.ActionRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        got = box.clickedButton()
        return "go" if got is go else "show" if got is show else "back"

    def show_misfits(self, p, bad):
        """Show them: the first sheet that doesn't fit, everything on it in view, what doesn't
        fit selected and listed on the command line."""
        d = self.doc()
        if d is None or d.project is not p or not bad:
            return
        s, found = bad[0]
        v = d.view
        v.show_sheet(s.id)
        v.zoom("extents")
        v.set_selection({e.id for e, _why in found})
        from . import scalefit
        self.cmdline.add_history("Sheet %s: %d object(s) don't fit (selected): %s" % (
            p.sheet_number(s), len(found), ", ".join(scalefit.describe(e)
                                                     for e, _why in found[:10])))

    def _fits_or_go_on(self, p, sheets, what):
        """"go" when every scaled sheet's drawing fits or the user prints anyway; "back" or
        "show" (shown already) otherwise. The owner, 0.22.2: "if this message pops up and the
        user clicks no, it needs to go back to the [Print] dialog box. Also, the drawing(s)
        that cause this notification need to be identified"."""
        bad = self._misfits(p, sheets)
        if not bad:
            return "go"
        got = self.ask_fit(self._misfit_text(p, bad, what), what)
        if got == "show":
            self.show_misfits(p, bad)
        return got

    def print_sheets(self):
        """Print... (Ctrl+P): this sheet, all of them or those picked (in the Print window,
        or selected in the Sheets list), on a printer or into a PDF file."""
        v = self.view()
        if v is None:
            return None
        if not self.revise_before_print(v.project, "Print"):
            return None
        from .print_dialog import PrintDialog
        w0, w1 = v.to_world(QPoint(0, v.height())), v.to_world(QPoint(v.width(), 0))
        dlg = PrintDialog(self, v.project, v.sheet(), self.selected_sheet_ids(),
                          display=(w0[0], w0[1], w1[0], w1[1]))
        while True:
            r = dlg.exec()
            if r == PrintDialog.PICK:
                dlg.set_window(self.pick_print_window(v))     # (Window: two corners, then back)
                continue
            if r != QDialog.Accepted:
                return None
            if dlg.area()[0] != "sheet":
                break
            got = self._fits_or_go_on(v.project, dlg.sheets(), "Print")
            if got == "go":
                break
            if got == "show":
                return None
            # (Go back: the Print window again, as it was left)
        lit = dlg.highlights()
        n = dlg.run(self._last_dir())
        if n:
            if lit:
                v.project.note_rev_highlighted(dlg.sheets())
            if dlg.area()[0] == "sheet":
                self.note_printed(v.project)
            self.statusBar().showMessage("Printed %d sheet(s)" % n, 5000)
        return n

    def ask_print_revision(self, p, record, what):
        """The question before printing a changed drawing (PrintRevisionDialog's answer:
        ("update", revision, date, description), ("keep",) or None; a test replaces it)."""
        dlg = dialogs.PrintRevisionDialog(self, p, record, what)
        return dlg.answer(dlg.exec())

    def revise_before_print(self, p, what):
        """Before Print and Export to PDF: when the drawing changed since it was last printed
        and its revision hasn't changed since, ask whether to update the revision and its
        date first (one undoable step). False: Cancel, nothing printed."""
        if p.read_only:
            return True
        record = p.unprinted_changes()
        if record is None:
            return True
        got = self.ask_print_revision(p, record, what)
        if got is None:
            return False
        if got[0] == "update":
            _k, rev, date, desc = got
            if p.revisions:
                row = {"rev": rev, "date": date, "desc": desc,
                       "by": p.fields.get("Drawn by", ""), "sheets": None}
                with p.edit("New revision") as ed:
                    ed.project_revisions(p.revisions + [M.clean_revision(row)])
            else:
                with p.edit("Revision") as ed:
                    ed.project_fields(dict(p.fields, Revision=rev, Date=date))
            self._say("Revision %s, %s" % (rev, date))
        return True

    def note_printed(self, p):
        """A whole-sheet print or a PDF made: remember the drawing as printed (the question
        before the next print goes by it), and show the project as changed (kept in it)."""
        if p.read_only:
            return
        p.note_printed()
        for win, d in self.documents():
            if d.project is p:
                i = win.tabs.indexOf(d)
                win.tabs.setTabText(i, d.title())
                win._update_ui()

    def pick_print_window(self, v):
        """Two corners picked on the drawing for Print's Window (Esc: None)."""
        from PySide6.QtCore import QEventLoop
        loop = QEventLoop()
        got = []

        def done(rect):
            got.append(rect)
            loop.quit()
        v.run(C.PickWindowCmd, done)
        v.setFocus()
        if not got:
            loop.exec()
        return got[0] if got else None

    # ============================================================================================
    # editing
    # ============================================================================================
    def _command_used(self, v):
        """A command started (typed, too): the ribbon's split buttons holding it show it."""
        name = getattr(v.cmd, "name", None)
        key = getattr(self, "_cmd_keys", {}).get(name)
        if key is not None:
            self.ribbon.used(self.acts[key])

    def _run(self, cls):
        v = self.view()
        if v is not None:
            v.run(cls)
            v.setFocus()

    def _command_entries(self):
        """The commands the command line's list offers (command_help.entries)."""
        from . import command_help
        return command_help.entries(self)

    def _other_command(self, what):
        {"undo": self.undo, "redo": self.redo, "save": self.save, "open": self.open_dialog,
         "new": self.new_project, "quit": self.close,
         "insert_circuit": self.insert_circuit, "insert_udt": self.insert_udt,
         "udt_props": self.udt_properties, "update_udt": self.update_from_udt,
         "detach_udt": self.detach_udt}[what]()

    def undo(self):
        d = self.doc()
        if d is None:
            return
        d.view.cancel()
        name = d.project.undo()
        self.cmdline.add_history("Undo %s" % name if name else "Nothing to undo")

    def redo(self):
        d = self.doc()
        if d is None:
            return
        d.view.cancel()
        name = d.project.redo()
        self.cmdline.add_history("Redo %s" % name if name else "Nothing to redo")

    def _selected(self):
        v = self.view()
        if v is None:
            return []
        ents = v.sheet().entities
        return [ents[i] for i in sorted(v.sel) if i in ents]

    def copy_clip(self, cut=False):
        ents = self._selected()
        if not ents:
            return False
        v = self.view()
        bb = None
        for e in ents:
            bb = G.bbox_union(bb, e.bbox())
        blocks = {e.block: e.defn.to_dict() for e in ents
                  if isinstance(e, M.Insert) and e.defn is not None}
        # (their layers come along, with their colors and the rest: pasted into a project
        # without them, they are added as they were; the owner, 0.18.4)
        used = {e.layer for e in ents}
        for e in ents:
            if isinstance(e, M.Insert) and e.defn is not None:
                used.update(x.layer for x in e.defn.entities)
        lays = v.project.layers
        from . import udts
        data = {"base": [bb[0], bb[1]], "entities": [e.to_dict() for e in ents],
                "blocks": list(blocks.values()),
                "layers": [lays[n].to_dict() for n in sorted(used) if n in lays],
                # (placed UDTs copied whole: pasted, each a placed UDT of its own, 0.30)
                "udts": udts.copied(v.sheet(), [e.id for e in ents])}
        if cut:
            # (pasted once as moved: PasteCmd's moved; a second paste is a copy)
            import uuid
            data["cut"] = uuid.uuid4().hex
            self._cut = (data["cut"], v.project, v.sheet().id, {e.id for e in ents})
        mime = QMimeData()
        mime.setData(CLIP_MIME, json.dumps(data).encode("utf-8"))
        mime.setText("%d KanzonasCAD object(s)" % len(ents))
        QGuiApplication.clipboard().setMimeData(mime)
        self.statusBar().showMessage("Copied %d object(s)" % len(ents), 3000)
        return True

    def cut(self):
        if self.copy_clip(cut=True):
            self._run(C.EraseCmd)

    def paste(self):
        v = self.view()
        mime = QGuiApplication.clipboard().mimeData()
        if v is None or mime is None:
            return
        if mime.hasFormat(CLIP_MIME):
            raw = bytes(mime.data(CLIP_MIME)).decode("utf-8")
        elif mime.hasText() and mime.text().startswith(CLIP_TEXT):
            raw = mime.text()[len(CLIP_TEXT):]
        else:
            return
        try:
            data = json.loads(raw)
            # a block the project already has keeps its own drawing; others come along
            blocks = {b["name"]: M.BlockDef.from_dict(b) for b in data.get("blocks", [])}
            for name, b in v.project.blocks.items():
                blocks[name] = b
            ents = [M.Entity.from_dict(d, blocks) for d in data["entities"]]
        except (ValueError, KeyError, TypeError) as ex:
            self.statusBar().showMessage("The clipboard's objects can't be read: %s" % ex, 5000)
            return
        layers = {d["name"]: d for d in data.get("layers", []) or []
                  if isinstance(d, dict) and d.get("name")}
        found = data.get("udts") if isinstance(data.get("udts"), list) else []
        cut = data.get("cut") if isinstance(data.get("cut"), str) else ""
        moved = self.paste_moves(cut, v.project)
        v.run(C.PasteCmd, ents, tuple(data["base"]), blocks, layers,
              [f for f in found if isinstance(f, dict) and "inst" in f and "type" in f],
              moved)
        v.setFocus()

    def paste_moves(self, token, project):
        """Whether pasting the clipboard of token into project moves what was cut: the first
        paste of this window's last Cut, into its project, while what it cut is still gone (Cut,
        Undo, Paste is a copy: the originals are back). Asked once: the next paste is a copy."""
        got, self._cut = self._cut, None
        if not token or got is None or got[0] != token or got[1] is not project:
            self._cut = got
            return False
        sheet = next((s for s in project.sheets if s.id == got[2]), None)
        return sheet is None or not any(i in sheet.entities for i in got[3])

    def select_all(self):
        v = self.view()
        if v is not None:
            v.select_all()

    def ask_mtext(self, text=""):
        """The MTEXT command's text, typed in a box (several lines). None when cancelled."""
        return dialogs.mtext_text(self, text)

    def edit_text(self, ent):
        """A double-click on a text or a multi-line note: edited where it is (text_edit.py);
        leaders and dashed boxes open their windows."""
        v = self.view()
        if v is None:
            return
        if isinstance(ent, M.Ladder):
            self.ladder_properties(ent)
            return
        if isinstance(ent, (M.Text, M.MText)):
            from . import text_edit
            sheet = v.sheet()

            def done(text, side=None, styles=None, ent=ent, sheet=sheet):
                now = sheet.entities.get(ent.id)
                new = text_edit.changed(now, text, side, styles) if now is not None else None
                if new is not None:
                    with v.project.edit("Edit text") as ed:
                        ed.change(sheet, new)

            def more(ent=ent, sheet=sheet):
                now = sheet.entities.get(ent.id)
                if now is not None and v.sheet() is sheet:
                    self.text_properties(now)
            v.in_place = text_edit.InPlace(v, ent, done, more)
            return
        self.text_properties(ent)

    def ladder_properties(self, ent):
        """A ladder's window (a double-click on it): its first rung number (blank: worked out
        from the page), how many rungs and how far apart."""
        v = self.view()
        if v is None:
            return
        got = dialogs.ladder_dialog(self, ent, v.sheet().k())
        if got is None:
            return
        first, rungs, spacing = got
        new = ent.copy(first=first, rungs=rungs, spacing=spacing * v.sheet().k())
        if new.to_dict() != ent.to_dict():
            with v.project.edit("Ladder") as ed:
                ed.change(v.sheet(), new)

    def text_properties(self, ent):
        """Text properties...: a text's wording, height, angle and justification in its
        window (a multi-line note's, a leader's, a dashed box's)."""
        v = self.view()
        if v is None:
            return
        if isinstance(ent, M.MText):
            new = dialogs.mtext_dialog(self, ent)
            if new is not None:
                with v.project.edit("Edit text") as ed:
                    ed.change(v.sheet(), new)
            return
        if isinstance(ent, M.Leader):
            new = dialogs.leader_dialog(self, ent)
            if new is not None:
                with v.project.edit("Edit leader") as ed:
                    ed.change(v.sheet(), new)
            return
        if isinstance(ent, M.DashBox):
            self.edit_dash_box(ent)
            return
        new = dialogs.edit_text_dialog(self, ent)
        if new is not None:
            with v.project.edit("Edit text") as ed:
                ed.change(v.sheet(), new)

    def _view_menu(self, gpos):
        v = self.view()
        if v is None:
            return
        m = QMenu(self)
        m.setAttribute(Qt.WA_NoMouseReplay)     # (a click off it closes it, nothing more)
        if v.last_cmd is not None:
            m.addAction("Repeat %s" % v.last_cmd.title, v.enter)
            m.addSeparator()
        a = self.acts
        for k in ("cut", "copy_clip", "paste"):
            m.addAction(a[k])
        if v.sel:
            m.addSeparator()
            for k in ("erase", "move", "copy", "rotate", "scale", "mirror"):
                m.addAction(a[k])
            if self._selected_footprints():
                lm = m.addMenu("Footprint label")
                for k in self.LABEL_KEYS:
                    lm.addAction(a[k])
            texts = [v.sheet().entities[i] for i in v.sel if i in v.sheet().entities and
                     isinstance(v.sheet().entities[i], (M.Text, M.MText, M.Leader, M.DashBox))]
            if len(texts) == 1:
                m.addAction("Text properties...", lambda t=texts[0]: self.text_properties(t))
                if isinstance(texts[0], M.Leader) and len(v.sel) == 1:
                    m.addAction(a["leader_add"])
                    if texts[0].extra:
                        m.addAction(a["leader_remove"])
            m.addAction("Deselect all", lambda: v.set_selection(set()))
        m.addSeparator()
        m.addAction(a["select_all"])
        m.addAction(a["zoom_ext"])
        m.exec(gpos)

    # ---- layers ----------------------------------------------------------------------------
    def _layer_widgets(self):
        """A current-layer box and a layer-list button for a ribbon tab (Home, Panel)."""
        from PySide6.QtWidgets import QToolButton as _TB
        box = QComboBox()
        box.setMinimumWidth(130)
        box.setToolTip("Current layer (new objects go on it). With objects "
                       "selected, picking a layer moves them to it.")
        box.activated.connect(lambda i, b=box: self._layer_picked(i, b))
        self.layer_boxes.append(box)
        # every layer with its light bulb (shown/hidden) and lock, a click away (AutoCAD's
        # layer list)
        states = _TB()
        states.setFocusPolicy(Qt.NoFocus)
        states.setIcon(theme.icon("lay_states"))
        states.setToolTip("Layers: show or hide, lock or unlock, each one")
        states.setPopupMode(_TB.InstantPopup)
        menu = QMenu(states)
        menu.aboutToShow.connect(lambda m=menu: self._fill_layer_states(m))
        states.setMenu(menu)
        return box, states

    def _fill_layers(self):
        """The layer boxes: the selected objects' layer (empty when they are on several), as
        AutoCAD's; with nothing selected, the current layer (the owner, 0.16: a layer picked
        for selected objects moved them, but the box showed the current layer again, as if
        nothing had happened)."""
        v = self.view()
        sel = self._selected() if v is not None else []
        on = {e.layer for e in sel}
        for box in self.layer_boxes:
            box.blockSignals(True)
            box.clear()
            if v is not None:
                for name in wirelayers.names(v.project):
                    box.addItem(dialogs._swatch(v.project.layers[name].color), name)
                if not sel:
                    box.setCurrentText(v.layer())
                elif len(on) == 1:
                    box.setCurrentText(next(iter(on)))
                else:
                    box.setCurrentIndex(-1)
            box.blockSignals(False)
        self._fill_wire_layers(v, sel)
        self.layer_label.setText("Layer: %s" % (v.layer() if v else ""))

    def _fill_wire_layers(self, v, sel):
        """The Schematic tab's wire layer box: the project's wire layers, showing the selected
        wires' layer (empty when they are on several), else the one this sheet's wires go
        on."""
        box = self.sch_layer_box
        box.blockSignals(True)
        box.clear()
        if v is not None:
            for name in wirelayers.wire_layers(v.project):
                box.addItem(dialogs._swatch(v.project.layers[name].color), name)
            on = {e.layer for e in sel if isinstance(e, M.Wire)}
            if len(on) > 1:
                box.setCurrentIndex(-1)
            else:
                box.setCurrentText(next(iter(on)) if on else C.wire_layer(v))
        box.blockSignals(False)

    def _wire_layer_picked(self, i):
        """A wire layer picked on the Schematic tab: the selected wires go on it, or, with
        none selected, it is the layer this sheet's new wires go on."""
        v = self.view()
        if v is None or i < 0:
            return
        name = self.sch_layer_box.itemText(i)
        wires = [e for e in self._selected() if isinstance(e, M.Wire)]
        if wires:
            with v.project.edit("Change layer") as ed:
                for e in wires:
                    if e.layer != name:
                        ed.change(v.sheet(), e.copy(layer=name))
        else:
            C.set_wire_layer(v, name)
        self._fill_layers()
        v.setFocus()

    def _fill_osnap_menu(self):
        """The running snaps, each ticked or not (a click toggles it, for every open drawing,
        kept between sessions)."""
        from . import osnap as OS
        m = self.osnap_menu
        m.clear()
        v = self.view()
        if v is None:
            return
        ticks = []
        for key, name, typed in OS.MODES:
            act = m.addAction("%s  (%s)" % (name, typed))
            act.setCheckable(True)
            act.setChecked(key in v.osnap_modes)
            act.toggled.connect(lambda on, k=key: self._set_osnap(k, on))
            ticks.append(act)

        def every(on):
            # (the menu stays open: its ticks follow)
            self._set_osnap_all(on)
            for t in ticks:
                t.blockSignals(True)
                t.setChecked(on)
                t.blockSignals(False)
        m.addSeparator()
        for label, on in (("Select all", True), ("Clear all", False)):
            a = m.addAction(label, lambda on=on: every(on))
            a.setProperty("stay_open", True)
        m.addSeparator()
        m.addAction("Object snap settings...", self.drafting_settings)

    def _set_osnap(self, key, on):
        modes = set(self.view().osnap_modes) if self.view() is not None else set()
        (modes.add if on else modes.discard)(key)
        self._store_osnap(modes)

    def _set_osnap_all(self, on):
        from . import osnap as OS
        self._store_osnap({k for k, _n, _t in OS.MODES} if on else set())

    def _store_osnap(self, modes):
        self.settings.setValue("osnap_modes", json.dumps(sorted(modes)))
        for _w, d in self.documents():
            d.view.osnap_modes = set(modes)
            d.view.update()

    def _build_quick_access(self, r):
        """Open, Save and Print, then Undo and Redo, as icons in the ribbon's tab row on the
        left, as KanzonasPDF has them (the owner, 0.19.10: "a save button to the left of the
        undo/redo buttons"; 0.21.3: "Maybe it should be next to the ribbon tabs, like
        KanzonasPDF is?"). The actions themselves: grayed with them (Save with nothing to
        save), their icons following the theme."""
        from PySide6.QtCore import QSize
        q = self.quick_bar = QToolBar()
        q.setObjectName("quick_access")
        q.setIconSize(QSize(16, 16))
        q.setStyleSheet("QToolBar { border: 0; padding: 0; spacing: 0; }")
        self._quick = []
        for key in ("open", "save", "print", None, "undo", "redo"):
            if key is None:
                q.addSeparator()
                continue
            act = self.acts[key]
            plain = act.text().replace("&", "").rstrip(".")
            if act.toolTip().rstrip(".") == plain:          # (none of its own: its shortcut)
                act.setToolTip("%s (%s)" % (plain, act.shortcut().toString()))
            q.addAction(act)
            self._quick.append(act)
        r.setCornerWidget(q, Qt.TopLeftCorner)

    def _fill_layer_states(self, menu=None):
        """The layer list: a light bulb (shown), a lock and a printer (printed) per layer,
        toggled with a click (each click one undoable step)."""
        from PySide6.QtWidgets import QWidgetAction, QCheckBox as _CB, QHBoxLayout as _HB
        menu = menu if menu is not None else self.layer_states_menu
        menu.clear()
        v = self.view()
        if v is None:
            return
        for name in wirelayers.names(v.project):
            lay = v.project.layers[name]
            row = QWidget()
            hb = _HB(row)
            hb.setContentsMargins(8, 2, 8, 2)
            on = _CB()
            on.setIcon(theme.icon("lay_iso" if lay.visible else "lay_off"))
            on.setChecked(lay.visible)
            on.setToolTip("Shown (untick to hide %s)" % name)
            lk = _CB()
            lk.setIcon(theme.icon("lay_lock" if lay.locked else "lay_unlock"))
            lk.setChecked(lay.locked)
            lk.setToolTip("Locked (objects on %s can't be selected or changed)" % name)
            pr = _CB()
            pr.setIcon(theme.icon_named("printer-outline" if lay.plot else
                                        "printer-off-outline"))
            pr.setChecked(lay.plot)
            pr.setToolTip("Printed (untick to show %s on the screen only, not on a print or a "
                          "PDF)" % name)
            label = QLabel(name)
            hb.addWidget(on)
            hb.addWidget(lk)
            hb.addWidget(pr)
            sw = QLabel()
            sw.setPixmap(dialogs._swatch(lay.color).pixmap(14, 14))
            hb.addWidget(sw)
            hb.addWidget(label, 1)
            on.toggled.connect(lambda c, n=name: self._set_layer_state(n, visible=c))
            lk.toggled.connect(lambda c, n=name: self._set_layer_state(n, locked=c))
            pr.toggled.connect(lambda c, n=name: self._set_layer_state(n, plot=c))
            act = QWidgetAction(menu)
            act.setDefaultWidget(row)
            menu.addAction(act)

    def _set_layer_state(self, name, **change):
        v = self.view()
        if v is None:
            return
        words = {"visible": ("shown", "hidden"), "locked": ("locked", "unlocked"),
                 "plot": ("printed", "not printed")}
        C.set_layers(v, "Layer %s %s" % (name, ", ".join(
            words[k][0 if val else 1] for k, val in change.items())), {name: change})
        self._fill_layers()

    def _layer_picked(self, i, box=None):
        v = self.view()
        if v is None:
            return
        name = (box or self.layer_box).itemText(i)
        ents = self._selected()
        if ents:
            with v.project.edit("Change layer") as ed:
                for e in ents:
                    if e.layer != name:
                        ed.change(v.sheet(), e.copy(layer=name))
            self._fill_layers()
        else:
            v.current_layer = name
            C.set_wire_layer(v, name)       # (a wire layer: wires go on it; else the default)
            self._fill_layers()
        v.setFocus()

    def layers_dialog(self):
        v = self.view()
        if v is None:
            return
        dlg = dialogs.LayersDialog(self, v.project, v.layer())
        dlg.exec()
        before = v.layer()
        v.current_layer = dlg.current if dlg.current in v.project.layers else "0"
        if v.current_layer != before:
            C.set_wire_layer(v, v.current_layer)    # (as picked in the layer box)
        self._fill_layers()
        v.update()
        if dlg.goto is not None:
            self.go_to_layer(*dlg.goto)

    def go_to_layer(self, sheet_id, name):
        """Layers' Where used: the sheet (or the title block, in its own tab) shown with its
        objects on layer name selected and in view; a layer that is off is turned on first
        (one step: Undo turns it off again), a locked one's objects only shown."""
        v = self.view()
        if v is None:
            return
        p = v.project
        if name not in p.layers:
            return
        if sheet_id == M.TITLE_BLOCK_ID and v.sheet() is not p.title_block:
            if self.edit_title_block() is None:
                return
            v = self.view()
            p = v.project
        s = p.sheet_by_id(sheet_id)
        ents = [e for e in s.entities.values() if e.layer == name] if s is not None else []
        if not ents:
            self._say("Nothing is on %s there any more" % name)
            return
        lay = p.layers[name]
        said = ""
        if not lay.visible:
            before = lay.to_dict()
            with p.edit("Layer") as ed:
                ed.layer(name, before, dict(before, visible=True))
            self._fill_layers()
            said = "%s was off: it's on now (Undo turns it off again). " % name
        if v.cmd is not None:
            v.cancel()
        if s.id != v.sheet_id:
            self._leave_title_block(v)
            v.show_sheet(s.id)
        box = ents[0].bbox()
        for e in ents[1:]:
            box = G.bbox_union(box, e.bbox())
        k = s.k()
        v.zoom_to(box, (8.0 * k, 6.0 * k))
        n = len(ents)
        if lay.locked:
            v.set_selection(set())
            self._say(said + "%d object%s on %s, shown (not selected: the layer is locked)"
                      % (n, "" if n == 1 else "s", name), 8000)
        else:
            v.set_selection({e.id for e in ents})
            self._say(said + "%d object%s on %s, selected" % (n, "" if n == 1 else "s", name),
                      8000)

    def add_wire_layers(self):
        """Add wire layers: the preset's layers of the groups ticked (480 V, 120 V, 24 VDC,
        Ethernet) added in one step; layers the project has already are left as they are."""
        v = self.view()
        if v is None:
            return
        groups = self.ask_wire_layer_groups()
        if not groups:
            return
        with v.project.edit("Add wire layers") as ed:
            added = wirelayers.add_preset(ed, v.project, groups)
        self._fill_layers()
        v.update()
        self._say("Wire layers added: %s" % ", ".join(added) if added else
                  "The project has those wire layers already")

    def ask_wire_layer_groups(self):
        """The wire layer preset's groups ticked, or None (a test replaces it)."""
        return dialogs.wire_layers_question(self)

    # ---- sheets ----------------------------------------------------------------------------
    def _fill_sheets(self):
        lst = self.sheet_list
        v = self.view()
        # (the title block's tab: no sheets to list, only its working copy's)
        want = [] if v is None or is_tb_doc(self.doc()) else [
            ("%s   %s%s" % (v.project.sheet_number(s), s.title or "(untitled)",
                            "" if s.kind == "schematic" else "  [%s]" % M.SHEET_KINDS[s.kind]),
             s.id) for s in v.project.sheets]
        have = [(lst.item(i).text(), lst.item(i).data(Qt.UserRole)) for i in range(lst.count())]
        if want and want == have:
            # (nothing to rebuild, only the highlight to move: a list rebuilt under the mouse
            # loses the second click of a double-click, and Sheet properties never opened,
            # the owner, 0.18.7)
            # (another sheet shown, by Ctrl+Tab, a shortcut or a link: it alone highlighted,
            # the one before let go; Qt's own setCurrentItem kept every sheet shown so far
            # selected, the owner, Dec 9 2026: "the old sheet stays highlighted on the left in
            # addition to the one I switch to". Sheets picked with Ctrl or Shift stay picked
            # while the sheet shown stays the same)
            lst.blockSignals(True)
            for i in range(lst.count()):
                if lst.item(i).data(Qt.UserRole) == v.sheet_id and \
                        lst.currentItem() is not lst.item(i):
                    lst.setCurrentItem(lst.item(i), QItemSelectionModel.ClearAndSelect)
            lst.blockSignals(False)
            return
        lst.blockSignals(True)
        picked = set(self.selected_sheet_ids())
        lst.clear()
        if v is not None and want:
            p = v.project
            items = []
            for s in p.sheets:
                kind = "" if s.kind == "schematic" else "  [%s]" % M.SHEET_KINDS[s.kind]
                it = QListWidgetItem("%s   %s%s" % (p.sheet_number(s), s.title or "(untitled)",
                                                    kind))
                it.setData(Qt.UserRole, s.id)
                lst.addItem(it)
                items.append(it)
                if s.id == v.sheet_id:
                    lst.setCurrentItem(it, QItemSelectionModel.ClearAndSelect)
            if len(picked) > 1 and v.sheet_id in picked:
                # (several picked, for Print: still picked, while the one shown is among them)
                for it in items:
                    if it.data(Qt.UserRole) in picked:
                        it.setSelected(True)
        lst.blockSignals(False)

    def _set_sheets_locked(self, locked):
        """The sheets' order locked (dragging them does nothing) or open to drag; Move sheet
        up and down, adding and deleting sheets work either way."""
        self.sheet_list.setDragDropMode(QAbstractItemView.NoDragDrop if locked
                                        else QAbstractItemView.InternalMove)
        self.sheet_lock.setText("Locked" if locked else "Unlocked")
        self.sheet_lock.setIcon(theme.icon_named("lock-outline" if locked
                                                 else "lock-open-variant-outline"))
        self.sheet_lock.setToolTip("Sheet order locked: sheets can't be dragged (click to "
                                   "unlock)" if locked else "Unlocked: drag sheets to put them "
                                   "in order (click to lock)")
        self.sheet_list.setToolTip("Unlock (button above) to drag sheets" if locked
                                   else "Drag sheets to put them in order")
        self.settings.setValue("sheets_locked", "true" if locked else "false")

    def _sheets_dragged(self, *_args):
        # (a drag of several sheets moves the rows block by block: the order is taken once
        # they have all moved, on the event loop's next turn)
        if not self._sheet_order_due:
            self._sheet_order_due = True
            QTimer.singleShot(0, self._apply_sheet_order)

    def _apply_sheet_order(self):
        """The order the sheets were dragged into, made the project's in one step (Undo puts
        it back); the sheets dragged stay selected."""
        self._sheet_order_due = False
        v = self.view()
        if v is None:
            return
        lst = self.sheet_list
        ids = [lst.item(i).data(Qt.UserRole) for i in range(lst.count())]
        picked = self.selected_sheet_ids()
        p = v.project
        now = [x.id for x in p.sheets]
        if ids != now and sorted(ids) == sorted(now):
            with p.edit("Move sheets") as ed:
                for i, sid in enumerate(ids):
                    j = [x.id for x in p.sheets].index(sid)
                    if j != i:
                        ed.move_sheet(j, i)
        self._fill_sheets()
        if len(picked) > 1:
            lst.blockSignals(True)
            for i in range(lst.count()):
                lst.item(i).setSelected(lst.item(i).data(Qt.UserRole) in picked)
            lst.blockSignals(False)
        self._update_ui()

    def selected_sheet_ids(self):
        """The ids of the sheets selected in the Sheets list (Ctrl+click, Shift+click)."""
        return [it.data(Qt.UserRole) for it in self.sheet_list.selectedItems()]

    def _ribbon_for_sheet(self, v):
        """Showing a sheet brings up its kind's ribbon tab (Schematic or Panel)."""
        if v is not self.view():
            return
        title = {"schematic": "Schematic", "panel": "Panel"}.get(v.sheet().kind)
        if is_block_doc(self.doc()):
            title = "Block"             # (a block's tab: its own tools)
        elif is_tb_doc(self.doc()):
            title = "Title block"       # (the title block's tab, Edit title block)
        if title is None:
            return
        for i in range(self.ribbon.count()):
            if self.ribbon.tabText(i) == title:
                self.ribbon.setCurrentIndex(i)
                break

    def _sheet_clicked(self, item):
        if QApplication.keyboardModifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            return                      # (picking several sheets: the one shown stays)
        v = self.view()
        if v is not None:
            self._leave_title_block(v)
            v.show_sheet(item.data(Qt.UserRole))
            self._fill_sheets()
            self._update_ui()

    def _sheet_menu(self, pos):
        m = QMenu(self)
        for k in ("sheet_add", "sheet_dup", "sheet_del", "sheet_up", "sheet_down",
                  "sheet_props"):
            m.addAction(self.acts[k])
        m.addSeparator()
        it = self.sheet_list.itemAt(pos)
        if it is not None:
            sid = it.data(Qt.UserRole)
            m.addAction(theme.icon("new_window"), "Open in a new window",
                        lambda: self.new_window(sid))
        n = len(self.selected_sheet_ids())
        m.addAction(theme.icon("print"), "Print the %d selected sheets..." % n if n > 1
                    else "Print...", self.print_sheets)
        m.exec(self.sheet_list.mapToGlobal(pos))

    def add_sheet(self):
        v = self.view()
        if v is None:
            return
        p = v.project
        self._leave_title_block(v)
        cur = v.sheet()
        s = p.make_sheet("Sheet %d" % (len(p.sheets) + 1),
                         cur.kind if cur is not p.title_block else "schematic")
        with p.edit("New sheet") as ed:
            ed.add_sheet(s, p.sheets.index(cur) + 1)
        v.show_sheet(s.id)
        self._fill_sheets()
        if s.kind == "panel":
            self.cmdline.add_history("New panel sheet: Sheet scale (Panel tab, or Scale in the "
                                     "status bar) can pick its scale from the cabinet's size.")

    def duplicate_sheet(self):
        """Duplicate sheet: a copy of the sheet shown, everything on it, just after it, on its
        own page (the owner, 0.18.4: "I need to be able to duplicate a sheet inside the
        project"). Its devices get tags of its page, as pasted ones do; its wires numbers of
        their own (numbering gives them); its off-sheet connectors and arrows no name, so the
        copy isn't joined to the wires the originals are. One step."""
        v = self.view()
        if v is None:
            return
        p = v.project
        self._leave_title_block(v)
        cur = v.sheet()
        if cur is p.title_block:
            return
        from . import tags
        meta = cur.meta_dict()
        for k in ("id", "number", "xref_shown", "xref_frozen", "no_dots", "number_from",
                  "udts", "udt_types", "report_ids"):
            meta.pop(k, None)
        meta["title"] = copy_title(cur.title, [x.title for x in p.sheets])
        s = p.make_sheet(meta["title"])
        s.set_meta(dict(s.meta_dict(), **meta))
        if cur.number:
            # (a page number typed on the original: the next one free, not the automatic one,
            # which could be the original's)
            used = {p.sheet_number(x) for x in p.sheets}
            n = int(cur.number) + 1 if str(cur.number).isdigit() else len(p.sheets) + 1
            while str(n) in used:
                n += 1
            s.number = str(n)
        ents, src = [], list(cur.entities.values())
        for e in src:
            c = e.copy()
            c.id = None
            if isinstance(c, M.Wire) and not c.num_lock:
                # (numbered as the copy's own; a typed number, an arrow's or a connector's
                # name and a typed tag are left blank to type: tags.retag_copies, 0.30.8)
                c = c.copy(num=None)
                c.id = None
            ents.append(c)
        from . import udts
        found = udts.copied(cur, cur.entities)
        with p.edit("Duplicate sheet") as ed:
            ed.add_sheet(s, p.sheets.index(cur) + 1)
            made = {o.id: ed.add(s, e) for o, e in zip(src, tags.retag_copies(p, s, ents))}
            # (its placed UDTs: each one of its own on the copy, its members the copies,
            # 0.30)
            udts.adopt_copies(ed, p, s, found, made)
        v.show_sheet(s.id)
        self._fill_sheets()
        self.cmdline.add_history("Duplicated %s as %s (page %s)" % (
            cur.title or "the sheet", s.title, p.sheet_number(s)))

    def delete_sheet(self):
        v = self.view()
        if v is None:
            return
        p = v.project
        sheets = self.picked_sheets(v)          # (several selected: all of them, one step)
        if len(p.sheets) - len(sheets) < 1:
            QMessageBox.information(self, APP, "A project keeps at least one sheet.")
            return
        s = sheets[0]
        n = sum(len(x.entities) for x in sheets)
        if len(sheets) > 1:
            ask = "Delete the %d selected sheets (%s) and their %d object(s)? Undo brings them " \
                  "back." % (len(sheets), ", ".join(p.sheet_number(x) for x in sheets), n)
        else:
            ask = "Delete sheet %s (%s) and its %d object(s)? Undo brings it back." % (
                p.sheet_number(s), s.title, n)
        if n and QMessageBox.question(self, APP, ask) != QMessageBox.Yes:
            return
        i = p.sheets.index(s)
        with p.edit("Delete sheet" if len(sheets) == 1 else "Delete sheets") as ed:
            for x in sheets:
                ed.remove_sheet(x)
        v.show_sheet(p.sheets[max(0, min(i - 1, len(p.sheets) - 1))].id)
        self._fill_sheets()

    def move_sheet(self, step):
        v = self.view()
        if v is None:
            return
        p = v.project
        i = p.sheets.index(v.sheet())
        j = i + step
        if 0 <= j < len(p.sheets):
            with p.edit("Move sheet") as ed:
                ed.move_sheet(i, j)
            self._fill_sheets()

    # ---- the sheet's scale (scalefit, scale_dialog) ------------------------------------------
    def sheet_scale(self):
        v = self.view()
        if v is None or v.sheet() is v.project.title_block:
            return
        from .scale_dialog import sheet_scale
        if sheet_scale(self, v.project, v.sheet(), self.settings):
            self.cmdline.add_history("Sheet %s: scale %s" % (v.project.sheet_number(v.sheet()),
                                                             v.sheet().scale_text()))
        self._update_ui()

    def rotate_sheet(self, clockwise=True):
        """Rotate sheet clockwise / counterclockwise (Ctrl+Shift+Plus / Minus): a quarter turn,
        the border, zones and title block with it, the drawing upright and kept on the page."""
        v = self.view()
        if v is None or v.sheet() is v.project.title_block:
            return
        from . import scalefit
        p, s = v.project, v.sheet()
        scalefit.rotate(p, s, clockwise)
        self.cmdline.add_history("Sheet %s turned %s (%s)" % (
            p.sheet_number(s), "clockwise" if clockwise else "counterclockwise",
            dict(scalefit.ROTATIONS)[s.rotation].lower()))
        v.zoom("sheet")                 # (the sheet changed shape: show all of it)
        self._update_ui()

    def _show_scale(self, project, sheet):
        """The status bar's scale, amber with a tip when the drawing doesn't fit the sheet."""
        from . import scalefit
        why = None
        if sheet.kind == "panel" or abs(sheet.scale - 1.0) > 1e-12:
            why = scalefit.outside(project, sheet)
        text = "Scale " + sheet.scale_text()
        if why:
            self.scale_label.setText(text + "  - doesn't fit")
            self.scale_label.setStyleSheet("color: %s; font-weight: bold;" % "#b26a00")
            self.scale_label.setToolTip("The drawing runs %s at %s. Click: Fit picks a scale it "
                                        "fits at (and moves it to the middle if needed)."
                                        % (why, sheet.scale_text()))
        else:
            self.scale_label.setText(text)
            self.scale_label.setStyleSheet("")
            self.scale_label.setToolTip("This sheet's scale: the drawing is real size, the "
                                        "scale sets how big it prints. Click to change it.")

    def _fill_scale_menu(self):
        m = self.scale_menu
        m.clear()
        v = self.view()
        if v is None or v.sheet() is v.project.title_block:
            return
        s = v.sheet()
        from . import scalefit
        fit = scalefit.fit_for(v.project, s)
        a = m.addAction("Fit (%s)" % _scale_name(*fit) if fit else "Fit...")
        a.setObjectName("scale_fit")
        a.setToolTip("The biggest scale at which the drawing (or the cabinet) fits the sheet")
        a.triggered.connect(self.fit_scale)
        m.addSeparator()
        for name, val in scalefit.presets_like(s.scale_name):
            act = m.addAction(_scale_name(name, val))
            act.setCheckable(True)
            act.setChecked(name == s.scale_name and abs(val - s.scale) < 1e-12)
            act.triggered.connect(lambda _c=False, n=name, x=val: self._set_scale(n, x))
        m.addSeparator()
        m.addAction("More...", self.sheet_scale)

    def _set_scale(self, name, val):
        v = self.view()
        if v is None:
            return
        from . import scalefit
        s = v.sheet()
        scalefit.apply(v.project, s, name, val)
        self.cmdline.add_history("Sheet %s: scale %s" % (v.project.sheet_number(s),
                                                         s.scale_text()))
        self._update_ui()

    def fit_scale(self):
        """Fit: the biggest scale at which what is drawn (or the cabinet) fits, the drawing
        moved to the middle only when, where it is, something would be past the border or on
        the title block at that scale. With neither, the Sheet scale window (for the
        cabinet's size)."""
        v = self.view()
        if v is None or v.sheet() is v.project.title_block:
            return
        from . import scalefit
        p, s = v.project, v.sheet()
        fit = scalefit.fit_for(p, s)
        if fit is None:
            self.sheet_scale()
            return
        name, val = fit
        # (left where it is when nothing would be past the border or on the title block at
        # that scale, judged object by object: the owner, Dec 2026, "Don't move if it fits")
        move = scalefit.misfit_at(p, s, val) is not None
        scalefit.apply(p, s, name, val, center=move)
        self.cmdline.add_history("Sheet %s: Fit, scale %s%s" % (
            p.sheet_number(s), s.scale_text(), " (the drawing moved to the middle)" if move
            else ""))
        self._update_ui()

    def picked_sheets(self, v):
        """The sheets selected in the Sheets panel, in the project's order, when the one shown
        is among several selected; else the one shown alone."""
        ids = set(self.selected_sheet_ids())
        p = v.project
        if len(ids) > 1 and v.sheet().id in ids:
            return [s for s in p.sheets if s.id in ids]
        return [v.sheet()]

    def sheet_properties(self):
        v = self.view()
        if v is None:
            return
        sheets = self.picked_sheets(v)
        own = {s.id: s.wire_layer for s in sheets}
        if dialogs.sheet_properties(self, v.project, sheets if len(sheets) > 1 else sheets[0]):
            for s in sheets:
                if s.wire_layer != own[s.id]:
                    C.clear_wire_picks(v, s)        # (its new default: used at once)
            self._fill_sheets()
            self._fill_layers()

    def project_properties(self, tab=0):
        v = self.view()
        if v is not None:
            before = (wirelayers.project_wire_layer(v.project), wirelayers.start_mode(v.project))
            dialogs.project_properties(self, v.project, tab if isinstance(tab, int) else 0)
            if (wirelayers.project_wire_layer(v.project),
                    wirelayers.start_mode(v.project)) != before:
                for _w, d in self.documents():          # (the new default: used at once)
                    if d.project is v.project:
                        C.clear_wire_picks(d.view)
            self._fill_layers()
            if self._library_standard():            # (its symbol standard changed)
                self.library_panel.refresh()

    def revisions(self, add=False):
        """Revisions... / New revision...: the revision history, changed in one undoable
        step. True when changed."""
        v = self.view()
        if v is None:
            return False
        from .revisions_dialog import edit_revisions
        new = edit_revisions(self, v.project, add)
        if new is None:
            return False
        with v.project.edit("New revision" if add else "Revisions") as ed:
            ed.project_revisions(new)
        last = new[-1] if new else None
        self._say("Revision %s, %s" % (last["rev"], last["date"]) if last
                  else "No revisions: the title block shows the typed revision and date")
        return True

    LABEL_KEYS = ("fp_label_tag", "fp_label_cat", "fp_label_desc", "fp_label_name",
                  "fp_label_none")

    def _selected_footprints(self):
        v = self.view()
        if v is None:
            return []
        ents = v.sheet().entities
        return [e for e in (ents.get(i) for i in v.sel)
                if isinstance(e, M.Insert) and e.defn is not None
                and e.defn.kind == "footprint" and not v.layer_locked(e.layer)]

    def footprint_label(self, which, on=None):
        """Footprint label: the selected footprints show their tag, part number, description
        or block name besides what they show (on), or not any more (on False); which "":
        nothing. on None: shown unless they all show it. One undoable edit. The label is
        paper-sized (Panel settings: Footprint label height)."""
        v = self.view()
        fps = self._selected_footprints()
        if v is None or not fps:
            self._say("Footprint label: select the footprints first (on a layer that isn't "
                      "locked)")
            self._label_checks()
            return 0
        sheet = v.sheet()
        h = float(v.project.settings.get("fp_label_height", 0.08))
        if which and on is None:
            on = not all(which in M.label_keys(e.label) for e in fps)
        with v.project.edit("Footprint label") as ed:
            for e in fps:
                keys = M.label_keys(e.label)
                if not which:
                    keys = []
                elif on and which not in keys:
                    keys.append(which)
                elif not on and which in keys:
                    keys.remove(which)
                if ",".join(keys) != e.label:
                    ed.change(sheet, e.copy(label=",".join(keys), tag_h=e.tag_h or
                                            h * v.project.text_factor(sheet, e)))
        self._say("%d footprint(s) %s" % (
            len(fps), ("show their %s" if on else "don't show their %s") %
            M.LABEL_NAMES[which].lower() if which else "show no label"))
        self._label_checks()
        return len(fps)

    def _label_checks(self):
        """The Footprint label menu's ticks: what every selected footprint shows."""
        fps = self._selected_footprints()
        for key in M.LABELS:
            a = self.acts["fp_label_" + key]
            a.blockSignals(True)
            a.setChecked(bool(fps) and all(key in M.label_keys(e.label) for e in fps))
            a.blockSignals(False)

    def object_color(self):
        v = self.view()
        ents = self._selected()
        if v is None:
            return
        if not ents:
            self.statusBar().showMessage("Color: select the objects first.", 4000)
            return
        from . import no_wheel
        pick, ok = no_wheel.get_item(
            self, "Color", "Color of the %d selected object(s):" % len(ents),
            ["ByLayer (the layer's color)", "Choose a color..."], 0, False)
        if not ok:
            return
        color = None
        if pick.startswith("Choose"):
            from PySide6.QtGui import QColor
            c = no_wheel.get_color(QColor("#ffffff"), self, "Color")
            if not c.isValid():
                return
            color = c.name()
        with v.project.edit("Color") as ed:
            for e in ents:
                if e.color != color:
                    ed.change(v.sheet(), e.copy(color=color))

    # ---- library -----------------------------------------------------------------------------
    def show_library(self, tab=None):
        """The Library popup: tab 0 symbols, 1 footprints, 2 parts, None: as it was."""
        if tab is not None:
            self.library_panel.tabs.setCurrentIndex(tab)
        self._library_standard()
        self.library_panel.refresh()
        self.library_dialog.show()
        self.library_dialog.raise_()
        self.library_dialog.activateWindow()
        self.library_panel.search.setFocus()
        self.library_panel.search.selectAll()

    def choose_library_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Library folder", self.library.folder)
        if not folder:
            return
        self.library.folder = folder
        self.library_watch.check()        # (another folder: watched from now on)
        self.settings.setValue("library_folder", folder)
        self.library_panel.refresh()
        self.statusBar().showMessage("Library: %s" % folder, 5000)

    def import_blocks(self):
        """Library > Import blocks from folder... (import_blocks_window): the Library popup
        shows what came in."""
        from . import import_blocks_window
        imp = import_blocks_window.import_blocks(self, self.library, self._last_dir())
        self.library_panel.refresh()
        if imp is not None and imp.imported:
            # (the popup on the kind brought in, filtered on their category, or on the one)
            kinds = {r.kind for r, _n in imp.imported}
            self.library_panel.search.setText(imp.category if len(imp.imported) > 1 else
                                              imp.imported[0][1])
            self.show_library(0 if "symbol" in kinds else 1)
        return imp

    def ask_second_library(self):
        """The second library's folder, "" to take it away, or None (a test replaces it)."""
        folder = QFileDialog.getExistingDirectory(
            self, "Second library folder (Cancel: none)",
            self.library.second.folder if self.library.second else self.library.folder)
        if folder:
            return folder
        if self.library.second is None:
            return None
        r = QMessageBox.question(self, APP, "Take away the second library (%s)? Its files stay "
                                 "where they are." % self.library.second.folder)
        return "" if r == QMessageBox.Yes else None

    def choose_second_library(self):
        """Second library folder...: a second library searched with the first."""
        folder = self.ask_second_library()
        if folder is None:
            return
        if folder and os.path.normcase(os.path.abspath(folder)) == \
                os.path.normcase(os.path.abspath(self.library.folder)):
            self._say("That is the first library's folder already")
            return
        self.library.set_second(folder or None)
        self.library_watch.check()        # (another folder: watched from now on)
        self.settings.setValue("library_folder2", folder)
        if not folder:
            self.settings.setValue("library_save_second", False)
        self.acts["library_save2"].setChecked(self.library.save_second)
        self.acts["library_save2"].setEnabled(self.library.second is not None)
        self.library_panel.refresh()
        self._say("Second library: %s" % folder if folder else "No second library")

    def toggle_group_pick(self, on):
        """Pick groups whole (Ctrl+Shift+A): a click or window on an object in a group takes
        the whole group, or, off, one object at a time. It holds for every view."""
        from .view import CadView
        CadView.group_pick = bool(on)
        self._say("Groups are picked whole" if on else "Objects in groups are picked one at a time")

    def toggle_save_second(self, on):
        """Save new blocks and parts to the second library (a block or part already in one
        is always saved back where it is)."""
        self.library.save_second = bool(on) and self.library.second is not None
        self.settings.setValue("library_save_second", self.library.save_second)
        self._say("New blocks and parts go to the %s library" % (
            "second" if self.library.save_second else "first"))

    def _library_standard(self):
        """The Library offers the symbols of the shown project's standard (JIC or IEC). True
        when that changed."""
        from .symbols_iec import standard_of
        v = self.view()
        return v is not None and self.library_panel.set_standard(standard_of(v.project))

    # ---- saved circuits (circuits.py, circuit_window.py) ------------------------------------
    def ask_circuit_details(self, name=""):
        """Save circuit asks this: (name, category, description), or None."""
        from .circuit_window import circuit_details
        got, _bad = self.library.circuits()
        return circuit_details(self, {c.category for c in got.values()}, name)

    def save_circuit_from(self, ents, base):
        """Save circuit's last step (commands.SaveCircuitCmd): the objects kept in the library
        under the name asked. The saved circuit, or None."""
        from . import circuits
        v = self.view()
        if v is None or not ents:
            return None
        details = self.ask_circuit_details()
        if details is None:
            return None
        name, category, description = details
        try:
            have, _bad = self.library.circuits()
            if name in have and QMessageBox.question(
                    self, APP, "A circuit named %s is already in the library. Replace it?" %
                    name) != QMessageBox.Yes:
                return None
            c = circuits.make(v.project, ents, base, name, category, description)
            self.library.save_circuit(c)
        except OSError as ex:
            QMessageBox.warning(self, APP, "Couldn't save the circuit to the library (%s):\n%s"
                                % (self.library.folder, ex))
            return None
        self._say("Saved circuit %s (%d object(s)) to your library: Library > Insert "
                  "circuit... places it" % (name, len(ents)))
        return c

    def ask_circuit(self):
        """Insert circuit's browser: the circuit chosen, or None."""
        from .circuit_window import CircuitBrowser
        dlg = CircuitBrowser(self, self.library, theme.is_dark())
        got = dlg.chosen if dlg.exec() else None
        dlg.deleteLater()
        return got

    def insert_circuit(self):
        """Library > Insert circuit...: pick a saved circuit, then where it goes."""
        v = self.view()
        if v is None:
            return None
        c = self.ask_circuit()
        if c is None:
            return None
        cmd = v.run(C.InsertCircuitCmd, c)
        v.setFocus()
        return cmd

    # ---- UDTs (udts.py, udt_window.py) ------------------------------------------------------
    def ask_udt(self):
        """Insert UDT's browser: (UDT, choices, values, terminal strip) picked, or None."""
        from .udt_window import UdtBrowser
        v = self.view()
        dlg = UdtBrowser(self, self.library, theme.is_dark(), editor=self.edit_udt_definition,
                         circuits=self.ask_circuit,
                         project=v.project if v is not None else None,
                         sheet=v.sheet() if v is not None else None,
                         shown=(lambda u: self.udt_for_project(v.project, u))
                         if v is not None else None)
        got = dlg.chosen if dlg.exec() else None
        dlg.deleteLater()
        return got

    def udt_for_project(self, project, udt):
        """udt with the project's symbols (an IEC 60617 project: IEC symbols where they
        stand in pin for pin, udts.for_standard)."""
        from . import udts
        from .symbols_iec import standard_of
        return udts.for_standard(udt, standard_of(project),
                                 lambda n: self.library.get("symbol", n))

    def insert_udt(self):
        """Library > Insert UDT...: pick a UDT, its choices and its terminals' strip, then
        where it goes."""
        v = self.view()
        if v is None:
            return None
        got = self.ask_udt()
        if got is None:
            return None
        got = (self.udt_for_project(v.project, got[0]),) + tuple(got[1:])
        cmd = v.run(C.InsertUdtCmd, *got)
        v.setFocus()
        return cmd

    def edit_udt_definition(self, udt):
        """The UDT editor on udt; saved to the library (a built-in one as your own copy).
        The UDT saved, or None."""
        from .udt_window import UdtEditor
        v = self.view()
        blocks, _bad = self.library.blocks("symbol")
        dlg = UdtEditor(self, udt, blocks, v.project if v is not None else None,
                        theme.is_dark())
        got = dlg.result_udt if dlg.exec() else None
        dlg.deleteLater()
        if got is None:
            return None
        return self.save_udt(got, old_name=udt.name if not udt.builtin else None)

    def save_udt(self, udt, old_name=None):
        """udt written to the library (asking first before replacing another of its name).
        The UDT, or None."""
        try:
            have, _bad = self.library.udts()
            where = self.library.udt_where(udt.name)
            if udt.name != old_name and where in ("first", "second") and udt.name in have \
                    and QMessageBox.question(self, APP, "A UDT named %s is already in the "
                                             "library. Replace it?" % udt.name) \
                    != QMessageBox.Yes:
                return None
            self.library.save_udt(udt, old_name)
        except OSError as ex:
            QMessageBox.warning(self, APP, "Couldn't save the UDT to the library (%s):\n%s"
                                % (self.library.folder, ex))
            return None
        self._say("Saved UDT %s to your library: Library > Insert UDT... places it; Update "
                  "from UDT... brings placed ones to it" % udt.name)
        return udt

    def ask_udt_details(self):
        """Make UDT asks this: (name, category, description), or None."""
        from .circuit_window import circuit_details
        got, _bad = self.library.udts()
        return circuit_details(self, {u.category for u in got.values()}, title="Make UDT",
                               hint="Next, the UDT editor: make choices (a manual starter "
                                    "or fuses) and optional parts (a line reactor) of its "
                                    "objects, its values (HP, volts) and rating rules.")

    def make_udt_from(self, ents, base):
        """Make UDT's last step (commands.MakeUdtCmd): the objects made a UDT, its choices
        set in the editor, kept in the library. The UDT, or None."""
        from . import udts
        v = self.view()
        if v is None or not ents:
            return None
        details = self.ask_udt_details()
        if details is None:
            return None
        return self.edit_udt_definition(udts.make(v.project, ents, base, *details))

    def _udt_selected(self):
        """(view, [(sheet, group id)] of the placed UDTs an object selected is part of)."""
        from . import udts
        v = self.view()
        if v is None:
            return None, []
        s = v.sheet()
        out = []
        for eid in sorted(v.selection()):
            gid = udts.find(s, eid)
            if gid is not None and (s, gid) not in out:
                out.append((s, gid))
        return v, out

    def ask_udt_properties(self, project, sheet, gid, others):
        """UDT properties' window: its result, or None."""
        from .udt_window import UdtPropertiesDialog
        dlg = UdtPropertiesDialog(self, project, sheet, gid, others)
        got = dlg.result if dlg.exec() else None
        dlg.deleteLater()
        return got

    def confirm_udt_changes(self, title, intro, plans, options=(), recompute=None):
        """What plans will change, shown first: (plans, options ticked), or None."""
        from .udt_window import ChangesDialog
        dlg = ChangesDialog(self, title, intro, plans, options, recompute)
        got = (dlg.plans, dlg.options()) if dlg.exec() else None
        dlg.deleteLater()
        return got

    def _apply_udt_plans(self, v, name, plans):
        from . import udts
        with v.project.edit(name) as ed:
            for p in plans:
                udts.apply(ed, v.project, p)
        warn = [w for p in plans for w in p.warnings]
        self._say("%s: %d placed UDT(s) rebuilt%s" % (name, len(plans), (" - " + warn[0] +
                                                                          (" (and %d more)" %
                                                                           (len(warn) - 1)
                                                                           if len(warn) > 1
                                                                           else ""))
                                                       if warn else ""))
        v.update()

    def udt_properties(self):
        """UDT properties...: the selected placed UDT's choices, values and ratings changed,
        and it rebuilt in place (one undo step); the others of its UDT given the same only
        when asked."""
        from . import udts
        v, picked = self._udt_selected()
        if not picked:
            self._say("UDT properties: select an object of a placed UDT first")
            return None
        s, gid = picked[0]
        others = len([x for x in udts.instances(v.project, s.udts[gid]["udt"])
                      if x != (s, gid)])
        got = self.ask_udt_properties(v.project, s, gid, others)
        if got is None:
            return None
        first = udts.plan(v.project, s, gid, got["choices"], got["values"],
                          overrides=got["overrides"])
        plans = [first]
        if got["all"]:
            plans += udts.apply_all_plans(v.project, s, gid, first.inst["values"],
                                          first.inst["ratings"], first.inst["overrides"],
                                          got["replace"])
        if got["all"] or first.warnings:
            ok = self.confirm_udt_changes(
                "UDT properties", "These changes will be made (one step: Undo takes them "
                "all back):", plans)
            if ok is None:
                return None
        self._apply_udt_plans(v, "UDT properties", plans)
        return plans

    def update_from_udt(self):
        """Update from UDT...: placed UDTs (those selected, else all of the project) brought
        to their UDT as it now is in the library, what will change shown first; each keeps
        its own values and ratings unless asked."""
        from . import udts
        v, picked = self._udt_selected()
        if v is None:
            return None
        picked = picked or udts.instances(v.project)
        if not picked:
            self._say("Update from UDT: no placed UDTs in this project")
            return None
        lib, _bad = self.library.udts()
        names = sorted({s.udts[g]["udt"] for s, g in picked})
        # (in the project's symbols, as Insert UDT places them: an IEC project's IEC ones)
        lib = {n: self.udt_for_project(v.project, lib[n]) for n in names if n in lib}
        missing = [n for n in names if n not in lib]

        def make(opts):
            out = []
            for n in names:
                if n in lib:
                    out += udts.update_plans(v.project, lib[n], opts.get("rules", False),
                                             opts.get("replace", False),
                                             only=[(s, g) for s, g in picked
                                                   if s.udts[g]["udt"] == n])
            return out
        plans = make({})
        if not plans and not missing:
            self._say("Update from UDT: the placed UDTs are as their UDTs are")
        got = self.confirm_udt_changes(
            "Update from UDT", "The placed UDTs brought to their UDT as it is in the library "
            "(one step: Undo takes it all back)." + (" Not in the library: %s." %
                                                     ", ".join(missing) if missing else ""),
            plans, [("rules", "Also give them the UDT's values and rating rules (unticked: "
                              "each keeps its own)"),
                    ("replace", "...and replace their overridden ratings")], make)
        if got is None or not got[0]:
            return None
        self._apply_udt_plans(v, "Update from UDT", got[0])
        return got[0]

    def detach_udt(self):
        """Detach UDT: the selected placed UDTs become plain parts (one undo step)."""
        from . import udts
        v, picked = self._udt_selected()
        if not picked:
            self._say("Detach UDT: select an object of a placed UDT first")
            return 0
        with v.project.edit("Detach UDT") as ed:
            for s, gid in picked:
                udts.detach(ed, s, gid)
        self._say("Detach UDT: %d placed UDT(s) are now plain parts" % len(picked))
        return len(picked)

    def insert_block(self, defn, attrs):
        v = self.view()
        if v is None:
            return
        # out of the way while it is placed (it opens again where it was next time)
        self.settings.setValue("library_geometry", self.library_dialog.saveGeometry())
        self.library_dialog.hide()
        v.run(C.InsertCmd, defn, attrs)
        v.setFocus()

    def ask_block_details(self, ents):
        """Make block asks this after its base point (see commands.MakeBlockCmd)."""
        from .library_panel import block_details_dialog
        v = self.view()
        # (on a panel sheet, what you make a block of is a footprint, as a rule)
        hint = "footprint" if v is not None and v.sheet().kind == "panel" else "symbol"
        return block_details_dialog(self, self.library, hint, on_help=self.show_manual)

    def save_block_to_library(self, defn):
        try:
            self.library.save_block(defn)
        except OSError as ex:
            QMessageBox.warning(self, APP, "Couldn't save %s to the library (%s):\n%s"
                                % (defn.name, self.library.folder, ex))
            return False
        self.library_panel.refresh()
        return True

    def show_bom(self):
        v = self.view()
        if v is None:
            return
        dialogs.bom_dialog(self, v.project, self._last_dir())

    def attribute_visibility(self):
        """Show or hide attributes on the selected blocks (dialogs.attribute_visibility)."""
        v = self.view()
        if v is None:
            return
        s = v.sheet()
        ins = [e for e in (s.entities.get(i) for i in v.sel)
               if isinstance(e, M.Insert) and not v.layer_locked(e.layer)]
        if not ins:
            self._say("Show or hide attributes: select the symbols or blocks first")
            return
        if dialogs.attribute_visibility(self, v.project, s, ins):
            self._say("Attributes shown or hidden on %d block(s) (Undo takes it back)"
                      % len(ins))

    def show_cables(self):
        v = self.view()
        if v is None:
            return
        if dialogs.cables_dialog(self, v.project, self._last_dir()):
            self._say("Cables between locations: kept with the project (Undo takes it back)")

    def ask_report(self, titles):
        """Which report to draw on sheets: its title, or None (a test replaces it)."""
        from . import no_wheel
        got, ok = no_wheel.get_item(self, "Report sheet", "Draw on sheets of the project:",
                                    titles, 0, False)
        return got if ok else None

    def report_sheet(self, key=None):
        """Report sheet...: a report drawn as a table on report sheets (after the sheet shown;
        a report that has sheets already: drawn again there), one step. Its sheets."""
        from . import report_sheets as RS
        v = self.view()
        if v is None:
            return []
        if key is None:
            names = RS.kinds()
            got = self.ask_report(list(names.values()))
            key = next((k for k, t in names.items() if t == got), None)
            if key is None:
                return []
        p = v.project
        with p.edit("Report sheet") as ed:
            RS.update(ed, p, key, v.sheet())
        # (its pages as the edit leaves them: closing it renumbers the sheets after its new
        # pages, their wire numbers and tags with them, and the report is drawn again, on
        # more or fewer pages; the sweep, 0.39, seed 12403: a wire list grew from 7 pages to
        # 10, and the 7 were said)
        made = [s for s in p.sheets if s.report == key]
        self._fill_sheets()
        if made:
            v.show_sheet(made[0].id)
        if key == "contents":
            self._say("Table of contents on %d sheet(s), page %s on: kept up to date by itself "
                      "as sheets change" % (len(made), p.sheet_number(made[0]) if made else "?"))
        else:
            self._say("%s on %d sheet(s): Update report sheets draws them again after changes"
                      % (RS.kinds()[key], len(made)))
        return made

    def update_report_sheets(self):
        """Update report sheets: every report sheet drawn again from the drawing, one step."""
        from . import report_sheets as RS
        v = self.view()
        if v is None:
            return 0
        p = v.project
        if not any(s.report for s in p.sheets):
            self._say("No report sheets yet (Reports > Report sheet...)")
            return 0
        with p.edit("Update report sheets") as ed:
            n = RS.update_all(ed, p)
        self._fill_sheets()
        self._say("%d report(s) drawn again" % n)
        return n

    def import_io_list(self, path=None):
        """Import I/O list...: an I/O list's modules on sheets after the sheet shown, one step
        (io_list.py). The sheets made."""
        from . import io_list
        v = self.view()
        if v is None:
            return []
        if path is None:
            path, _f = QFileDialog.getOpenFileName(
                self, "Import I/O list", self._import_dir(),
                "I/O lists (*.csv *.xlsx);;CSV (*.csv);;Excel workbook (*.xlsx)")
            if not path:
                return []
        p = v.project
        try:
            with p.edit("Import I/O list") as ed:
                made, problems = io_list.import_list(ed, p, self.library, path, v.sheet())
        except (OSError, ValueError) as ex:
            QMessageBox.warning(self, APP, "Couldn't read %s:\n%s" % (path, ex))
            return []
        self._fill_sheets()
        if made:
            v.show_sheet(made[0].id)
        msg = "%d module(s) brought in on %d sheet(s)" % (len(made), len(made))
        if problems:
            msg += "; left out: " + "; ".join(problems[:6]) + (
                " and %d more" % (len(problems) - 6) if len(problems) > 6 else "")
        self._say(msg, 12000)
        return made

    def show_wire_list(self):
        v = self.view()
        if v is None:
            return
        from . import reports
        dialogs.report_dialog(self, "Wire list", reports.WIRE_HEAD, reports.wire_rows(v.project),
                              self._last_dir(), "wire list.csv",
                              "No numbered wires yet: draw wires (Wire, Bus) with wire numbers "
                              "on (Project properties, Schematic).",
                              "Worked out from the drawing: a wire's landings are the pins it "
                              "ends on, terminals by strip and number (TB1-12); off-sheet "
                              "connectors carry it on.")

    def show_terminal_list(self):
        v = self.view()
        if v is None:
            return
        from . import reports
        dialogs.report_dialog(self, "Terminal strip list", reports.TERM_HEAD,
                              reports.terminal_rows(v.project), self._last_dir(),
                              "terminal strip list.csv",
                              "No terminals yet: place Terminal symbols on a Terminal strip.",
                              "Each terminal with the wire numbers on its left and right pins, "
                              "as drawn (a block of several poles: a row per pole); a terminal "
                              "with no number yet shows ?.")

    def terminal_strips(self, key=None):
        """Terminal strips... (Panel tab, Terminals menu): the strip editor, on the strip of the
        terminal or strip selected (else the first). Returns whether it changed anything."""
        v = self.view()
        if v is None:
            return False
        if v.cmd is not None:
            v.cancel()
        from . import strip_window, strips
        if key is None:
            s = v.sheet()
            for eid in sorted(v.selection()):
                e = s.entities.get(eid)
                if e is not None and strips.is_terminal(e):
                    key = strips.key_of(e)
                    break
                if e is not None and strips.is_strip_device(e):
                    key = e.attrs.get("DEV")
                    break
        changed = strip_window.strip_editor(self, v.project, key)
        if changed:
            self._say("Terminal strips changed (Undo takes them back)")
        return changed

    def show_terminal_plan(self):
        v = self.view()
        if v is None:
            return
        from . import strips
        dialogs.report_dialog(self, "Terminal plan", strips.PLAN_HEAD, strips.plan_rows(v.project),
                              self._last_dir(), "terminal plan.csv",
                              "No terminal strips yet: place a Terminal strip and its "
                              "Terminals on a schematic.",
                              "Each strip in its order (Terminal strips...): each terminal's "
                              "wire and what it goes to on its internal side (wired inside the "
                              "strip's location) and its external side (to another location; "
                              "with no locations, its right pin), its jumper, where it is "
                              "drawn, and on a jumper the wire in each of its holes (the "
                              "source in the first).")

    def show_wiring_list(self):
        v = self.view()
        if v is None:
            return
        from . import panelwiring
        p = v.project
        rows = panelwiring.rows(p)
        dialogs.report_dialog(self, "Device wiring list", panelwiring.HEAD, rows,
                              self._last_dir(), "wiring list.csv",
                              "No devices or terminals with pins yet: place symbols on a "
                              "schematic and wire them.",
                              "Each device (with its contacts and points) and each terminal, "
                              "pin by pin, one row per wire on it: its number, size, color and "
                              "layer, and the pins it goes to (through off-sheet connectors and "
                              "arrows; another location shown with it). Footprint: where the "
                              "pin is on its panel footprint, or why it isn't (no footprint, "
                              "no terminal positions: its block has no pins).")
        missing = panelwiring.without_positions(p)
        if missing:
            self._say(panelwiring.describe_missing(missing))

    def terminal_labels(self, on):
        """Terminal wire labels (Panel tab): this panel sheet's footprint terminals labeled
        with their wires and where they go, or not; one step to undo."""
        v = self.view()
        if v is None:
            return
        s = v.sheet()
        if s is v.project.title_block or s.kind != "panel":
            self._say("Terminal wire labels are for panel sheets (Sheet properties: Kind)")
            self._update_ui()
            return
        from . import panelwiring
        p = v.project
        with p.edit("Terminal wire labels " + ("on" if on else "off")) as ed:
            ed.sheet_meta(s, terminal_labels=bool(on))
        if on:
            n = panelwiring.labeled_count(p, s)
            msg = "Terminal wire labels on: %d terminal%s labeled" % (n, "" if n == 1 else "s")
            missing = panelwiring.describe_missing(panelwiring.without_positions(p, s))
            self._say(msg + ("; " + missing if missing else ""))
        else:
            self._say("Terminal wire labels off")
        self._update_ui()

    def show_terminal_count(self):
        v = self.view()
        if v is None:
            return
        from . import reports
        from . import wirenums
        rows, (terms, jumpers) = reports.terminal_count_rows(v.project)
        if rows:
            rows = rows + [["Total", "", str(terms), str(jumpers), "", "", ""]]
        empty = ("Taps are numbered with the wire they tap (Project properties, Schematic: Tap "
                 "numbers): choose -1, -2... (or numbers of their own) to count them."
                 if wirenums.tap_mode(v.project) == "same" else
                 "No tapped wires yet: a wire tapped off another (-1, -2...) is counted here.")
        dialogs.report_dialog(self, "Terminal count", reports.COUNT_HEAD, rows,
                              self._last_dir(), "terminal count.csv", empty,
                              "The wire and each of its drops (the terminals drawn on its "
                              "junctions, else its taps) a hole, in jumpered terminals of so "
                              "many holes (their block's Holes per terminal), bridged by one "
                              "jumper fewer.")

    def _show_missing_fp(self):
        """The status bar's count of devices without a footprint (missing_fp.py: worked out
        once per change of the project), and the list made again if it is open."""
        from . import missing_fp
        d = self.doc()
        b = self.missing_fp_button
        if d is None or getattr(d, "block_session", None) is not None or is_tb_doc(d):
            b.hide()
            return
        n = len(missing_fp.find(d.project))
        b.setText(missing_fp.describe(n))
        b.setVisible(n > 0)
        dlg = getattr(self, "missing_fp_dialog", None)
        if dlg is not None and dlg.isVisible() and dlg.project is d.project:
            dlg.fill()

    def show_missing_footprints(self):
        """Devices without a footprint... (the status bar's count, Reports > Devices without a
        footprint...): the list, double-click (or Enter on) a row to go to the device; Save as
        CSV or Excel. Returns the window."""
        v = self.view()
        if v is None:
            return None
        dlg = getattr(self, "missing_fp_dialog", None)
        if dlg is None:
            dlg = self.missing_fp_dialog = dialogs.MissingFootprintsDialog(self)
            dlg.goRequested.connect(self.go_to_device)
        dlg.project = v.project
        dlg.folder = self._last_dir()
        dlg.fill()
        dlg.show()
        dlg.raise_()
        return dlg

    def go_to_device(self, sheet_id, eid):
        """A device in the open project shown: its sheet, it selected and centered (as
        Trace's rows). Returns whether it is there."""
        v = self.view()
        s = v.project.sheet_by_id(sheet_id) if v is not None else None
        e = s.entities.get(eid) if s is not None else None
        if e is None:
            self._say("That device isn't there any more")
            return False
        if v.cmd is not None:
            v.cancel()
        if s.id != v.sheet_id:
            self._leave_title_block(v)
            v.show_sheet(s.id)
        v.set_selection({e.id})
        from .trace_panel import LEAST
        k = s.k()
        v.zoom_to(e.bbox(), (LEAST[0] * k, LEAST[1] * k))
        return True

    def go_to_partner(self, ent):
        """A detail view's callout double-clicked: its detail shown, and the other way round
        (0.33)."""
        v = self.view()
        if v is None:
            return
        from . import details
        got = details.partner(v.project, v.sheet(), ent)
        if got is None:
            self._say("Its other half isn't there")
            return
        s, e = got
        if v.cmd is not None:
            v.cancel()
        if s.id != v.sheet_id:
            self._leave_title_block(v)
            v.show_sheet(s.id)
        v.set_selection({e.id})
        k = s.k()
        v.zoom_to(e.bbox(), (8.0 * k, 6.0 * k))

    def show_torque(self):
        v = self.view()
        if v is None:
            return
        from . import torque
        head, rows = torque.table(v.project)
        dialogs.report_dialog(self, "Torque specifications", head, rows, self._last_dir(),
                              "torque specifications.csv",
                              "No torque specs yet: give a part its torque specs (Library "
                              "panel, Parts, Edit part...) and place or assign it, or type "
                              "them in a device's attributes window.",
                              "Each part's torque specs, a line per spec, in N\u00b7m and "
                              "lb-in: its devices with the same specs together (TB1-1 to "
                              "TB1-12). Report sheet... draws it on sheets of the project.")

    def show_materials(self):
        v = self.view()
        if v is None:
            return
        dialogs.materials_dialog(self, v.project, self._last_dir())

    def ask_bus_layers(self, count, current):
        """The Bus command's Layers (L): a layer for each wire, or None."""
        v = self.view()
        return dialogs.bus_layers(self, v.project, count, current) if v is not None else None

    def edit_attributes(self, ins):
        v = self.view()
        if v is None:
            return
        if isinstance(ins, M.Run):
            # (with it selected among other pieces of its kind, they can all take its size)
            ents = v.sheet().entities
            others = [ents[i] for i in v.selection() if i in ents and i != ins.id
                      and type(ents[i]) is type(ins)] if ins.id in v.selection() else []
            new = dialogs.run_properties(self, v.project, ins, others)
            if new:
                kind = "DIN rail" if isinstance(ins, M.Rail) else \
                    "Jumper" if isinstance(ins, M.Jumper) else "Wire duct"
                with v.project.edit("%s properties" % kind) as ed:
                    for c in new:
                        ed.change(v.sheet(), c)
            return
        from .library_panel import attributes_dialog
        shown = {}
        ents = v.sheet().entities
        # (a footprint selected with other footprints: they can take the label sizes changed)
        others = [ents[i] for i in v.selection() if i in ents and i != ins.id and
                  isinstance(ents[i], M.Insert) and ents[i].defn is not None and
                  ents[i].defn.kind == "footprint"] \
            if ins.id in v.selection() and ins.defn is not None and \
            ins.defn.kind == "footprint" else []
        attrs = attributes_dialog(self, self.library, ins, v.project, v.sheet(), shown, others)
        if attrs is None:
            return
        from . import wirenums
        typed = (attrs.get("TAG") or "").strip()
        if wirenums.renumbers(v.project, v.sheet(), ins, typed) is not None:
            # (a source arrow's name on a numbered wire: the wire's new number, with the rest
            # of the answer in its step; the owner, Nov 27 2026)
            kept = dict(attrs, TAG=ins.attrs.get("TAG", ""))
            rest = self.attribute_changes(v.project, v.sheet(), ins, kept, shown, others)
            if self.arrow_renumbers(v, ins, typed, rest):
                return
            attrs = kept                # (not taken, as on the wire: the rest of the answer)
        elif ins.defn is not None and ins.defn.wiring == "link" and \
                typed.upper() != (ins.attrs.get("TAG") or "").strip().upper():
            # (an arrow's name numbering would put back: the rest of the answer kept, its
            # name left as it was, and why said; as the Properties panel refuses it)
            try:
                with v.project.edit("Attributes") as ed:
                    for sh, e in self.attribute_changes(v.project, v.sheet(), ins, attrs,
                                                        shown, others):
                        ed.change(sh, e)
                    why = wirenums.name_refused(ed, v.project, v.sheet(), ins.id, typed)
                    if why:
                        raise wirenums.NameRefused(why)
                return
            except wirenums.NameRefused as ex:
                self._say("%s %s kept: %s" % (ins.block, ins.attrs.get("TAG") or "", ex))
                attrs = dict(attrs, TAG=ins.attrs.get("TAG", ""))
        changes = self.attribute_changes(v.project, v.sheet(), ins, attrs, shown, others)
        if changes:
            with v.project.edit("Attributes") as ed:
                for sh, e in changes:
                    ed.change(sh, e)
            self.say_pinless_terminal(ins, attrs)

    def say_pinless_terminal(self, ins, attrs):
        """A footprint just made a strip's terminal (its Terminal number typed) whose block
        has no pins: why its wires can't be shown and how to fix it, on the command line,
        once per block this session (0.31.1). A Tag typed as TB1-4 types the number too."""
        from .strips import typed_terminal
        num = (typed_terminal(self.view().project, ins, attrs).get("TERM") or "").strip()
        if not num or num == (ins.attrs.get("TERM") or "").strip() or ins.defn is None or \
                ins.defn.kind != "footprint":
            return
        from .panelwiring import pinless_note
        note = pinless_note([ins.defn])
        if note:
            self._say(note, 15000)

    def attribute_changes(self, project, sheet, ins, attrs, shown, others=()):
        """[(sheet, changed copy)]: what a placed block's attributes window answers change
        (attrs, its new attributes; shown, what attributes_dialog puts in it: hidden, angles,
        a footprint's label, label sizes, line angles, Keep readable ({key: ticked}), its
        device's ratings),
        nothing when nothing changes. The Properties panel's edits go through it too, so the
        two always change the same things the same way."""
        from . import tags
        hidden = shown.get("hidden", ins.hidden)
        if "TAG" in ins.hidden and "TAG" not in hidden and ins.attrs.get("TAGLINK") == "1":
            # a contact block's tag shown by hand while it is on its operator's dashed line:
            # it stays shown (xrefs.sync_block_tags would hide it again at once)
            attrs = dict(attrs, TAGLINK="0")
        elif "TAG" in hidden and "TAG" not in ins.hidden and "TAGLINK" in attrs:
            attrs = {k: x for k, x in attrs.items() if k != "TAGLINK"}    # (hidden by hand)
        from .wirenums import unlink_renamed
        attrs = unlink_renamed(project, ins, attrs)     # (a destination arrow's name typed)
        from .strips import typed_terminal
        attrs = typed_terminal(project, ins, attrs)     # (TB901-1 typed: strip TB901, 1)
        from .fans import cable_typed
        attrs = cable_typed(ins, attrs)                 # (a marker's Cable: its name follows)
        attrs = self.terminal_number_checked(project, ins, attrs)
        if attrs is None:
            return []                                   # (a used number, and Cancel)
        if ins.defn is not None and ins.defn.kind == "footprint" and \
                attrs.get("TAG", "") != ins.attrs.get("TAG", ""):
            # a footprint's tag typed: the device with that tag is the one it is now (none
            # has it: linked to none), so its tag isn't put back by the old link
            got = tags.find_tag(project, attrs.get("TAG", ""))
            attrs = tags.link_footprint(attrs, got[1], ins.defn) if got is not None else \
                {k: x for k, x in attrs.items() if k != "PARENT"}
        new = ins.copy(attrs=attrs, hidden=sorted(hidden))
        if "extra" in shown and ins.defn is not None and ins.defn.kind == "symbol":
            # (a symbol's other attributes shown under its tag, Model.extra_keys)
            new = new.copy(label=",".join(shown["extra"]))
        if "label" in shown:
            new = new.copy(label=shown["label"], tag_h=ins.tag_h or float(
                project.settings.get("fp_label_height", 0.08)) * project.text_factor(sheet, ins))
        for n, ang in shown.get("angles", {}).items():
            new = new.with_attr_angle(n, ang)
        for n, ang in shown.get("label_angles", {}).items():
            new = new.with_attr_angle(n, ang)       # (a footprint's label line, "@KEY")
        for k, keep in shown.get("label_readable", {}).items():
            if keep != new.label_readable(k):
                new = new.with_label_readable(k, keep)
        more = []
        if "label_sizes" in shown:
            new = new.copy(label_sizes=shown["label_sizes"])
            if shown.get("sizes_all"):
                more = M.label_sizes_to(others, ins.label_sizes, new.label_sizes)
        # a linked footprint's ratings are its device's: typed here, they go there too (the
        # owner, 0.18.1: asked, edit from either); the device then gives them back to it
        got = tags.parent_of(project, ins) if "device" in shown else None
        out = []
        if new.to_dict() != ins.to_dict():
            out.append((sheet, new))
        if got is not None:
            dattrs = dict(got[1].attrs)
            for k, val in shown["device"].items():
                if val:
                    dattrs[k] = val
                else:
                    dattrs.pop(k, None)
            if dattrs != got[1].attrs:
                out.append((got[0], got[1].copy(attrs=dattrs)))
        out += [(sheet, c) for c in more]
        return out

    # ---- cross-references -----------------------------------------------------------------
    def update_xrefs(self):
        v = self.view()
        if v is None:
            return
        from . import xrefs
        frozen = [s for s in v.project.sheets if s.xref_frozen
                  and s in xrefs.out_of_date(v.project)]
        with v.project.edit("Update cross-references") as ed:
            n = xrefs.update(ed, v.project)
        msg = "Cross-references updated on %d sheet(s)" % n
        if frozen:
            msg += "; frozen and not updated: sheet %s (Freeze cross-references off to update " \
                   "them)" % ", ".join(v.project.sheet_number(s) for s in frozen)
        self.cmdline.add_history(msg)
        self._update_ui()

    def freeze_xrefs(self, on):
        v = self.view()
        if v is None or v.sheet() is v.project.title_block:
            return
        from . import xrefs
        with v.project.edit("Freeze cross-references" if on else
                            "Unfreeze cross-references") as ed:
            xrefs.freeze(ed, v.project, v.sheet(), bool(on))
        self._update_ui()

    def auto_xrefs(self, on):
        v = self.view()
        if v is None:
            return
        from . import xrefs
        with v.project.edit("Automatic cross-references " + ("on" if on else "off")) as ed:
            xrefs.set_auto(ed, v.project, bool(on))
        self._update_ui()

    # ---- dashed boxes, and devices picked on the drawing ----------------------------------
    def ask_numbering(self, count, attrs=None):
        """Number texts or attributes' window, starting with the answers given last time
        (attrs: {name: how many selected blocks have it})."""
        got = dialogs.numbering_dialog(self, count, getattr(self, "_numbering", None), attrs)
        if got is not None:
            self._numbering = got
        return got

    def ask_dash_box(self, box):
        """A dashed box's window (DashBoxCmd, double-click): its note and the device it
        belongs to. {"text", "device": an Insert or None, "pick": True to pick it on the
        drawing}, or None when cancelled."""
        v = self.view()
        return dialogs.dash_box_dialog(self, v.project, box)

    def edit_dash_box(self, box):
        v = self.view()
        got = self.ask_dash_box(box)
        if got is None:
            return
        sheet = v.sheet()
        from . import tags

        def apply(dev):
            cur = sheet.entities.get(box.id)
            if cur is None:
                return
            attrs = {k: x for k, x in cur.attrs.items() if k not in ("PARENT", "TAG")}
            if dev is not None:
                attrs = tags.link_attrs(attrs, dev)
            with v.project.edit("Edit dashed polygon" if isinstance(cur, M.DashPolygon)
                                else "Edit dashed box") as ed:
                ed.change(sheet, cur.copy(text=got["text"], attrs=attrs,
                                          just=got.get("just") or cur.just))
        if got.get("pick"):
            # (Esc while picking leaves the box as it was)
            self.pick_device_for(lambda dev: dev is not None and apply(dev))
        else:
            apply(got.get("device"))

    def ask_junction_sheets(self, project, here):
        """Terminals on junctions, L: the schematic sheets to look on (picked from a list, the
        one shown ticked) and the wire numbers whose junctions get terminals (typed, 10004,
        10005); (sheets, numbers), or None when cancelled or nothing was given."""
        from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QLineEdit,
                                       QListWidgetItem, QVBoxLayout)
        dlg = QDialog(self)
        dlg.setWindowTitle("Terminals on junctions")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Sheets to put terminals on:"))
        lst = QListWidget(dlg)
        sheets = [x for x in project.sheets if x.kind == "schematic"]
        for x in sheets:
            it = QListWidgetItem("%s  %s" % (project.sheet_number(x), x.title or ""))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if x is here else Qt.Unchecked)
            lst.addItem(it)
        lay.addWidget(lst)
        lay.addWidget(QLabel("Every junction on these wire numbers (and their taps) gets a "
                             "terminal; separate them with commas:"))
        nums = QLineEdit(dlg)
        nums.setPlaceholderText("10004, 10005")
        lay.addWidget(nums)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=dlg)
        box.accepted.connect(dlg.accept)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        if dlg.exec() != QDialog.Accepted:
            return None
        picked = [x for i, x in enumerate(sheets) if lst.item(i).checkState() == Qt.Checked]
        typed = [t.strip().upper() for t in nums.text().replace(";", ",").split(",")
                 if t.strip()]
        if not picked or not typed:
            self._say("Terminals on junctions: pick at least one sheet and type a wire number")
            return None
        return picked, typed

    _picking = None             # (the sheet shown before, what to do with the device picked)

    def pick_device_for(self, done, kind="device"):
        """Pick a device on the drawing, on any sheet (the owner, 0.16: "be able to navigate
        to a sheet and select it"): commands.PickDeviceCmd runs on the sheet shown, and again
        on each sheet gone to; a device clicked, or Esc, goes back to the sheet it started on
        and calls done(device) (None after Esc)."""
        v = self.view()
        if v is None:
            return
        self._picking = (v, v.sheet_id, done)
        self._pick_kind = kind

        def got(dev):
            QTimer.singleShot(0, lambda: self._picked(dev))
        self._pick_got = got
        v.run(C.PickDeviceCmd, got, kind)

    def _picked(self, dev):
        state = self._picking
        if state is None:
            return
        v, sheet_id, done = state
        if dev is None and isinstance(v.cmd, C.PickDeviceCmd):
            return                      # (only the sheet changed: it runs again there)
        self._picking = None
        v.show_sheet(sheet_id)
        done(dev)

    def _pick_on_sheet_change(self):
        """While a device is being picked, it goes on on the sheet gone to."""
        state = self._picking
        if state is None or state[0] is not self.view():
            return
        v = state[0]
        if not isinstance(v.cmd, C.PickDeviceCmd):
            v.run(C.PickDeviceCmd, self._pick_got, getattr(self, "_pick_kind", "device"))

    def pick_connector(self, cands):
        """The arrow or off-sheet connector a new one pairs with, picked from a list: (sheet,
        connector) or None (a test replaces it)."""
        from . import wirenums
        v = self.view()
        if v is None or not cands:
            self.statusBar().showMessage("No arrow or connector to pair with yet", 5000)
            return None
        ends = wirenums.connectors(v.project)
        rows = []
        for s, c in cands:
            name = c.attrs.get("TAG", "?")
            others = [os_ for os_, oc in ends.get(name.upper(), []) if oc is not c]
            rows.append("%s   %s   wire %s   %s   %s" % (
                name, c.block, wirenums.number_at(s, c) or "?",
                v.project.zone_text(s, c.pos[0], c.pos[1]) or "?",
                "paired" if others else "waiting"))
        i = self._pick_row("Pair with", "Pick the arrow or connector this one continues "
                           "(waiting ones first):", rows)
        return cands[i] if i is not None else None

    def _pick_row(self, title, text, rows):
        """A window listing rows to pick one of: its index, or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(text))
        lst = QListWidget()
        lst.addItems(rows)
        lst.setCurrentRow(0)
        lst.itemDoubleClicked.connect(lambda _i: dlg.accept())
        lay.addWidget(lst)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(dlg.accept)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        if dlg.exec() != QDialog.Accepted or lst.currentRow() < 0:
            return None
        return lst.currentRow()

    def pick_parent(self, cands):
        """The device a contact belongs to, picked from a list: (sheet, device) or None."""
        from . import tags
        v = self.view()
        rows = []
        # (each device's contacts beside it, so one with a spare can be picked: the owner, Dec
        # 10 2026, "how bout giving me a list of contacts to choose from")
        have = tags.contacts_by_device(v.project) if v else {}
        for s, e in cands:
            where = v.project.zone_text(s, e.pos[0], e.pos[1]) if v else ""
            desc = e.attrs.get("DESC", "")
            rows.append("%s   %s   %s%s   %s" % (
                e.attrs.get("TAG", "?"), where, e.block_name, ("   " + desc) if desc else "",
                tags.contacts_text(have.get(e.attrs.get("DEV")))))
        i = self._pick_row("Contact belongs to", "Pick the coil or device this contact belongs "
                           "to:", rows)
        return cands[i] if i is not None else None

    def renumber_sheet(self):
        v = self.view()
        if v is None or v.sheet() is v.project.title_block:
            return
        from . import tags, wirenums
        with v.project.edit("Renumber sheet") as ed:
            n = tags.renumber_sheet(ed, v.project, v.sheet())
            wirenums.sync(ed, v.project, renumber=v.sheet())
        self.cmdline.add_history("Renumbered %d device tag(s) and the unlocked wire numbers on "
                                 "sheet %s" % (n, v.project.sheet_number(v.sheet())))
        self._no_source([v.sheet()])

    def _no_source(self, sheets):
        """Sheets numbered along the wires with no source picked (or it was erased): said, and
        numbered across and down meanwhile."""
        from . import tags
        p = self.view().project
        bad = [s for s in sheets if p.number_order(s) == "wires" and tags.wire_walk(s) is None]
        if bad:
            self._say("Sheet %s: numbered along the wires, but no source is picked (Numbering "
                      "source, Schematic tab): numbered across, then down" % ", ".join(
                          str(p.sheet_number(s)) for s in bad))

    def _window_of(self, project):
        """The window a numbering question about project is asked in: the active one when it
        shows the project, else this one, else the first that does (this one shows it in
        another window of its family, or was closed since it set on_tags_full)."""
        here = [w for w, o in self.documents() if o.project is project]
        active = QApplication.activeWindow()
        return active if active in here else (self if self in here else
                                              (here[0] if here else self))

    def tags_full(self, project, full):
        """Numbering couldn't give tags in the edit just ended: full, {(prefix, page)} whose
        counts are all taken in the project's digits (tags.give: the devices left CR?). With
        two digits (three), asks once whether to switch the project to three (four)
        (ask_tag_digits; Yes retags it in one step of its own: tags.set_digits); else, or No
        (not asked again while the project is open), says why on the command line."""
        from . import tags
        win = self._window_of(project)
        if win is not self:
            return win.tags_full(project, full)
        where = self._full_pages(full)
        w = tags.digits(project)
        declined = getattr(project, "tag_digits_declined", set())
        if w < 4 and w + 1 not in declined:
            if self.ask_tag_digits(project, full, w + 1):
                with project.edit("%s tag counts" % DIGIT_WORDS[w + 1]) as ed:
                    n = tags.set_digits(ed, project, w + 1)
                self._say("%s tag counts: %d device tag(s) retagged (%s is %s)" % (
                    DIGIT_WORDS[w + 1], n, tags.make("CR", "1", 1, w),
                    tags.make("CR", "1", 1, w + 1)))
                self._update_ui()
                return
            project.tag_digits_declined = declined | {w + 1}
        self._say("No tag left for %s: every %d-digit count is taken, so the new "
                  "device(s) have none (shown with ?). %s" % (
                      where, w, "Project properties, Schematic, Tag count digits switches the "
                      "project to %s, %s..." % (tags.make("CR", "1", 1, w + 1),
                                                tags.make("CR", "1", 2, w + 1)) if w < 4 else
                      "Move some devices to another page."), 15000)

    @staticmethod
    def _full_pages(full):
        """"page 1 (CR, M), page 3 (PB)" of {(prefix, page)}."""
        pages = {}
        for pre, page in full:
            pages.setdefault(page, []).append(pre)
        return ", ".join("page %s (%s)" % (pg, ", ".join(sorted(pres)))
                         for pg, pres in sorted(pages.items(),
                                                key=lambda kv: (len(kv[0]), kv[0])))

    def ask_tag_digits(self, project, full, width):
        """Asks whether to switch the project to tag counts of width digits (3 or 4): True for
        Yes."""
        from . import tags
        pre, page = sorted(full)[0]
        old = width - 1
        mk = (lambda n, w: tags.make(pre, page, n, w))
        r = QMessageBox.question(
            self, "Device tags",
            "No %s tag is left for %s: %s to %s are taken, and %s would read as a tag of page "
            "%s1.\n\nSwitch the project to %s tag counts? Every device tag numbering gave "
            "takes %s digits, its page and count kept (%s becomes %s; on page 12, %s becomes "
            "%s), and the new devices get theirs. Locked tags stay as typed; contacts, "
            "footprints and cross-references follow. One Undo step takes it back.\n\nNo: "
            "the new devices are left without a tag (%s?). Project properties, Schematic, "
            "Tag count digits switches the project later." % (
                DIGIT_WORDS[old].lower(), self._full_pages(full), mk(1, old),
                mk(10 ** old - 1, old), mk(10 ** old, old), page, DIGIT_WORDS[width].lower(),
                NUMBER_WORDS[width], mk(1, old), mk(1, width), tags.make("CR", "12", 1, old),
                tags.make("CR", "12", 1, width), pre),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        return r == QMessageBox.Yes

    def wires_full(self, project, pages):
        """Numbering couldn't give wire numbers in the edit just ended: pages, those with every
        count taken in the project's wire digits (wirenums.sync: the groups left unnumbered).
        With two digits (three), asks once whether to switch the project to three (four)
        (ask_wire_digits; Yes renumbers it in one step of its own: wirenums.set_digits); else,
        or No (not asked again while the project is open), says why on the command line."""
        from . import wirenums
        win = self._window_of(project)
        if win is not self:
            return win.wires_full(project, pages)
        where = ", ".join("page %s" % pg for pg in sorted(pages, key=lambda t: (len(t), t)))
        w = wirenums.digits(project)
        declined = getattr(project, "wire_digits_declined", set())
        if w < 4 and w + 1 not in declined:
            if self.ask_wire_digits(project, pages, w + 1):
                with project.edit("%s wire numbers" % DIGIT_WORDS[w + 1]) as ed:
                    n = wirenums.set_digits(ed, project, w + 1)
                self._say("%s wire numbers: %d wire(s) renumbered (%s is %s)" % (
                    DIGIT_WORDS[w + 1], n, wirenums.make("6", 1, "", w),
                    wirenums.make("6", 1, "", w + 1)))
                self._update_ui()
                return
            project.wire_digits_declined = declined | {w + 1}
        self._say("No wire number left for %s: every %d-digit count is taken, so the new "
                  "wire(s) have none. %s" % (
                      where, w, "Project properties, Schematic, Wire number digits switches "
                      "the project to %s, %s..." % (wirenums.make("6", 1, "", w + 1),
                                                    wirenums.make("6", 2, "", w + 1))
                      if w < 4 else "Move some wires to another page."), 15000)

    def ask_wire_digits(self, project, pages, width):
        """Asks whether to switch the project to wire number counts of width digits (3 or 4):
        True for Yes."""
        from . import wirenums
        page = sorted(pages, key=lambda t: (len(t), t))[0]
        old = width - 1
        mk = (lambda n, w, pg=page: wirenums.make(pg, n, "", w))
        r = QMessageBox.question(
            self, "Wire numbers",
            "No %s wire number is left for %s: %s to %s are taken, and %s would read as a "
            "number of page %s1.\n\nSwitch the project to %s wire numbers? Every wire "
            "number numbering gave takes %s digits, its page and count kept (%s becomes %s; "
            "on page 12, %s becomes %s), taps and distribution outlets with it, and the new "
            "wires get theirs. Locked numbers stay as typed. One Undo step takes it back."
            "\n\nNo: the new wires are left without a number. Project properties, "
            "Schematic, Wire number digits switches the project later." % (
                DIGIT_WORDS[old].lower(), ", ".join("page %s" % pg for pg in sorted(
                    pages, key=lambda t: (len(t), t))), mk(1, old), mk(10 ** old - 1, old),
                mk(10 ** old, old), page, DIGIT_WORDS[width].lower(), NUMBER_WORDS[width],
                mk(1, old), mk(1, width), mk(1, old, "12"), mk(1, width, "12")),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        return r == QMessageBox.Yes

    def update_numbers(self):
        """Update numbers and cross-references: device tags, wire numbers and cross-references,
        on this sheet, chosen sheets or the whole project, renumbered or only fixed, in one
        step."""
        v = self.view()
        if v is None:
            return
        got = self.ask_update_numbers(v.project, v.sheet())
        if not got or not got["sheets"] or not (got["tags"] or got["wires"] or got["xrefs"]):
            return
        from . import fpnumber, tags, wirenums, xrefs
        p = v.project
        # (a sheet chosen that is no longer in the project, a report's page an edit took away
        # since: left out; the sweep, 0.33, seed 7610)
        sheets = [s for s in got["sheets"] if s is not p.title_block and s in p.sheets]
        if not sheets:
            return
        done = []
        # (terminals and footprints tagged TB901-1, typed so before 0.31.1: read as strip and
        # number if the answer is Yes, the whole project's, in this same step)
        dashed = fpnumber.dashed(p) if got["tags"] else []
        convert = bool(dashed) and self.ask_convert_dashed(dashed)
        clashes, conv = [], []
        with p.edit("Update numbers and cross-references") as ed:
            if convert:
                conv, clashes = fpnumber.convert_dashed(ed, p, dashed)
                done.append("%d terminal(s) and footprint(s) read as strip and number" %
                            len(conv))
            if got["tags"]:
                if got["renumber"]:
                    # (each with the sheets still to come: their tags are about to go; the
                    # ones done already keep their new tags)
                    n = sum(tags.renumber_sheet(ed, p, s, others=sheets[i + 1:])
                            for i, s in enumerate(sheets))
                else:
                    n = tags.fix_sheets(ed, p, sheets)
                done.append("%d device tag(s)" % n)
            if got["wires"] and wirenums.enabled(p):
                wirenums.sync(ed, p, renumber=sheets if got["renumber"] else None)
                done.append("wire numbers %s" % ("renumbered" if got["renumber"] else
                                                 "checked"))
            frozen = [s for s in sheets if s.xref_frozen]
            if got["xrefs"]:
                n = xrefs.update(ed, p, [s for s in sheets if not s.xref_frozen])
                done.append("cross-references on %d sheet(s)" % n)
        # (a report's page the edit took away, a bill of materials drawn again a page shorter
        # with its parts retagged: not said; the sweep, 0.33, seed 7610)
        sheets = [s for s in sheets if s in p.sheets]
        frozen = [s for s in frozen if s in p.sheets]
        msg = "Updated on sheet(s) %s: %s" % (", ".join(str(p.sheet_number(s)) for s in sheets),
                                              "; ".join(done))
        self._no_source(sheets)
        if got["xrefs"] and frozen:
            msg += "; frozen, cross-references kept: sheet(s) %s" % ", ".join(
                str(p.sheet_number(s)) for s in frozen)
        self.cmdline.add_history(msg)
        if clashes:
            self._say("Left as tagged, that number on the strip already: %s" % "; ".join(
                "%s-%s (sheet %s)" % (head, num, p.sheet_number(s))
                for s, _e, head, num in clashes), 15000)
        from .panelwiring import pinless_note
        note = pinless_note([e.defn for e in conv if e.defn.kind == "footprint"])
        if note:
            self._say(note, 15000)          # (a pinless terminal footprint: said once)
        self._update_ui()

    def ask_convert_dashed(self, found):
        """Asks whether to read the terminals and footprints tagged like TB901-1 as strip
        TB901, terminal 1 (Update numbers): True for Yes (a test replaces it)."""
        _s, _e, head, num = found[0]
        r = QMessageBox.question(
            self, "Update numbers",
            "%d of the project's terminals and terminal footprints %s tagged like %s-%s (a "
            "strip's tag and a terminal number in the tag), so each is a strip of its own.\n\n"
            "Read them as strip %s, terminal %s? Each then takes its strip's tag and its "
            "Terminal number, and footprints link to the schematic terminals of the same strip "
            "and number. A number already on its strip for another terminal is left as it is "
            "(said on the command line). One Undo step with the update.\n\nNo: they stay as "
            "they are." % (len(found), "is" if len(found) == 1 else "are", head, num, head,
                           num),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        return r == QMessageBox.Yes

    def lock_numbers(self):
        """Lock numbers...: lock (or unlock) wire numbers and/or device tags as they are, on
        the selected objects, this sheet, chosen sheets or the whole project, in one step."""
        v = self.view()
        if v is None:
            return
        from . import tags, wirenums
        p, s = v.project, v.sheet()
        ents = s.entities
        picked = [ents[i] for i in v.selection() if i in ents and
                  (isinstance(ents[i], M.Wire) or tags.is_device(ents[i]))]
        got = self.ask_lock_numbers(p, s, len(picked))
        if not got or not (got["wires"] or got["tags"]):
            return
        if got["sheets"] is None:
            pairs = [(s, picked)]
        else:
            pairs = [(sh, list(sh.entities.values())) for sh in got["sheets"]
                     if sh is not p.title_block]
        nw = nt = 0
        with p.edit("Lock numbers" if got["lock"] else "Unlock numbers") as ed:
            for sh, es in pairs:
                if got["wires"]:
                    nw += wirenums.set_locks(ed, sh, [e for e in es if isinstance(e, M.Wire)],
                                             got["lock"])
                if got["tags"]:
                    nt += tags.set_locks(ed, sh, es, got["lock"])
        self.cmdline.add_history("%s %d wire(s) and %d device tag(s)" % (
            "Locked" if got["lock"] else "Unlocked", nw, nt))

    def ask_lock_numbers(self, project, sheet, selected):
        """The Lock numbers window (a test replaces it)."""
        return dialogs.lock_numbers_dialog(self, project, sheet, selected)

    def ask_update_numbers(self, project, sheet):
        """The Update numbers and cross-references window (a test replaces it)."""
        return dialogs.update_numbers_dialog(self, project, sheet)

    def edit_wire_number(self, wire):
        """Double-clicked wire: type its number (locked), or clear it to let numbering give it
        one."""
        v = self.view()
        if v is None:
            return
        from . import wirenums
        if not wirenums.enabled(v.project):
            self.statusBar().showMessage("Wire numbers are off (Project properties, Schematic).",
                                         5000)
            return
        cur = v.sheet().entities.get(wire.id, wire)
        other = wirenums.taps(v.sheet(), cur)
        was = wirenums.wire_choice(cur)
        on_pin = False
        if other is None:
            # (a second wire on a pin: its numbering changeable as a tap's, 0.18.5; not the
            # wire the other one taps)
            partner = wirenums.pin_partner(v.sheet(), cur)
            if partner is not None and not partner.pin_tap:
                other, on_pin = partner, True
                if not cur.pin_tap:
                    was = "same"            # (joined to it so far: one number)
        self._asking_tap_style = (cur.tap_style, v.project.tap_style(v.sheet()))
        self._asking_num_spot = (cur.num_spot, v.project.num_spot(v.sheet()))
        # (on a terminal and tapping nothing: how it is numbered leaving it, its own choice;
        # the owner, Dec 11 2026)
        term = wirenums.terminal_left(v.sheet(), cur) if other is None else None
        self._asking_term = None if term is None else (
            term[0], term[1], term[2] or wirenums.terminal_mode(v.project), bool(term[2]))
        try:
            got = self.ask_wire_number(cur.num, other.num if other is not None else None,
                                       was, locked=cur.num_lock) \
                if other is not None or term is not None or cur.own_num or cur.same_num else \
                self.ask_wire_number(cur.num, locked=cur.num_lock)
        finally:
            self._asking_term = None
        if got is None:
            return
        num, own = got[:2]
        if term is None and own == "term":
            own = was
        # (how its tap number ends, 0.22.4: "" its sheet's; a window of before answers without)
        style = got[3] if len(got) > 3 and got[3] in M.TAP_STYLES + ("",) else cur.tap_style
        own = "own" if own is True else "" if own is False else (own or "")
        lock = got[2] if len(got) > 2 else (cur.num_lock if num == (cur.num or "") else
                                            bool(num))
        self.apply_wire_number(v, cur, num, lock, own, was, style, on_pin)
        if len(got) > 4 and got[4] in M.NUM_SPOTS + (None,):
            self.apply_num_spot(v, cur, got[4])

    def apply_num_spot(self, v, wire, spot):
        """Where a wire's number shows (spot: None as its sheet's, "above", "inline"), for
        every wire of its number, one step; nothing when they all have it."""
        from . import wirenums
        sheet = v.sheet()
        now = sheet.entities.get(wire.id)
        if now is None:
            return False
        got = wirenums.group_of(v.project, sheet, now)
        ws = [(sh, sh.entities.get(w.id)) for sh, w in (got[1] if got is not None else
                                                          [(sheet, now)])]
        ws = [(sh, w) for sh, w in ws if w is not None and w.num_spot != spot]
        if not ws:
            return False
        with v.project.edit("Wire number placed") as ed:
            for sh, w in ws:
                ed.change(sh, w.copy(num_spot=spot))
        return True

    def apply_wire_number(self, v, cur, num, lock, own="", was="", style=None, on_pin=False,
                          before=(), name="Wire number", arrow=None):
        """A wire's number as the Wire number window answers it (num, locked or not; own:
        "own", "same" or "" for how it numbers as a tap, "term" from the terminal it leaves,
        was: as it did; style: its tap
        suffix's), one step; a number another wire has asks whether it is a cross-reference.
        The Properties panel's Wire number goes through it too, and a name typed for a source
        arrow on a numbered wire (arrow_renumbers): before, [(sheet, changed copy)] made in
        the same step (the rest of an attributes window's answer); arrow: that source arrow,
        which must take num as its name. Returns whether it changed."""
        from . import wirenums
        if style is None:
            style = cur.tap_style
        same = num == (cur.num or "") and lock == cur.num_lock and \
            (cur.num_lock or not num or own != was)
        if same and own == was and style == cur.tap_style:
            return False
        go_same, said = False, ""
        if num and num != (cur.num or ""):
            try:
                go = self._cross_reference(v, cur, num, lock, before, arrow)
            except wirenums.NameRefused as ex:
                QMessageBox.information(self, "Source arrow", str(ex))
                return False
            go_same = go == "lock"
            if not go or go == "done":
                return bool(go)
            if go == "lock" and not lock:
                # (two wires with one number: only a locked one stays, numbering gives an
                # unlocked one a free number again; the battery, 0.17.5, seed 77)
                lock = True
                said = "Wire %s locked: another wire has that number, and numbering would " \
                    "change an unlocked one" % num
        try:
            self._wire_number_step(v, cur, num, lock, own, was, style, on_pin, before, name,
                                   same, go_same, arrow)
        except wirenums.NameRefused as ex:
            QMessageBox.information(self, "Source arrow", str(ex))
            return False
        if said:
            self._say(said)
        return True

    def _wire_number_step(self, v, cur, num, lock, own, was, style, on_pin, before, name,
                          same, go_same, arrow):
        """apply_wire_number's step; with arrow, undone (NameRefused, saying why) when that
        source arrow doesn't take num as its name: connectors of that name on another wire
        would join the two (wirenums._follow_numbers leaves it alone; the long battery, 0.30,
        seed 5243: it kept its old name, its destinations with it, on a wire renumbered)."""
        from . import wirenums
        with v.project.edit(name) as ed:
            for sh, e in before:
                ed.change(sh, e)
                cur = v.sheet().entities[cur.id]
            if style != cur.tap_style:
                # (every wire of its group: one style for the tap, whichever is clicked)
                got_g = wirenums.group_of(v.project, v.sheet(), cur)
                for sh, w in (got_g[1] if got_g else [(v.sheet(), cur)]):
                    ed.change(sh, sh.entities[w.id].copy(tap_style=style))
                cur = v.sheet().entities[cur.id]
            if own != was:
                # (its own number where it taps another, or back to that wire's: numbering
                # gives it one first, then a number typed takes over)
                cur = cur.copy(own_num=own == "own", same_num=own == "same",
                               from_term=own == "term", num=None, num_lock=False,
                               pin_tap=cur.pin_tap or on_pin)
                ed.change(v.sheet(), cur)
                wirenums.sync(ed, v.project)
                cur = v.sheet().entities[cur.id]
            if not same:
                wirenums.set_number(ed, v.project, v.sheet(), cur, num, lock)
            if go_same:
                # ("No: just the same number": kept on purpose, so not marked as a duplicate)
                kept = list(v.project.settings.get("same_numbers") or [])
                if num not in kept:
                    ed.project_settings({"same_numbers": kept + [num]})
            if arrow is not None and wirenums.name_refused(ed, v.project, v.sheet(), arrow.id,
                                                          num):
                raise wirenums.NameRefused(wirenums.name_taken_text(v.project, v.sheet(),
                                                                    arrow, num, cur))

    def arrow_renumbers(self, v, ins, typed, before=()):
        """A name typed for a source arrow on a numbered wire (its attributes window, or Tag in
        the Properties panel) numbers the wire, as that number typed on the wire does (the
        owner, Nov 27 2026: "Renumber the wire"): locked, the cross-reference question when
        another wire has it, and its destination arrows follow; before (the rest of an
        attributes window's answer) in the same step. Returns whether it was taken; when
        not, the reason was said or asked as typing it on the wire says it."""
        from . import wirenums
        wire = wirenums.renumbers(v.project, v.sheet(), ins, typed)
        if wire is None:
            return False
        num = (typed or "").strip()
        was = wirenums.wire_choice(wire)
        return self.apply_wire_number(v, wire, num, bool(num), was, was, before=before,
                                      name="Attributes" if before else "Wire number",
                                      arrow=ins if num else None)

    def _cross_reference(self, v, cur, num, lock, before=(), arrow=None):
        """A number typed that another wire already has: asked whether this is a cross-
        reference (the owner, 0.17.5: "it should ask me if it's a cross reference and whether
        it's a source or destination"). Source or destination: off-sheet connectors of a new
        name on the open ends of both, and the number on the one wire they make, in one step;
        True to go on as typed (no other wire has it), "lock" to go on with it locked ("just
        the same number": only a locked number stays beside another wire's); "done" when it is
        done here (with before, apply_wire_number's, in its step), False when cancelled.
        arrow: the source arrow whose name typed this is; when it can't take num once the
        wires are joined (connectors of that name on a third wire: numbering leaves its name
        alone), the step is undone and NameRefused raised, as the message advises (0.31.1:
        the wire was renumbered, its arrows left with their old name)."""
        from . import wirenums
        project, sheet = v.project, v.sheet()
        others = wirenums.others_numbered(project, sheet, cur, num)
        if not others:
            return True
        # (several wires with that number already, one kept as "just the same number": the
        # one with an open end, where an arrow can go, first; the battery, seed 5102)
        others.sort(key=lambda g: wirenums.open_end(g[1]) is None)
        s, w = next((s, w) for s, w in others[0][1] if w.num == num)
        mid = w.points[len(w.points) // 2]
        where = project.zone_text(s, mid[0], mid[1]) or "sheet %s" % project.sheet_number(s)
        how = self.ask_cross_reference(num, where)
        if how is None:
            return False
        if how == "same":
            return "lock"
        mine = wirenums.group_of(project, sheet, cur)
        # (a wire has one source arrow, 0.30.8: one already there is the source; a second
        # would split the wire, battery seed 5805. A source arrow's own name typed, arrow, is
        # its wire's number renamed: that arrow is the source, as before)
        src_here = src_there = []
        if arrow is None:
            src_here = wirenums.sources_of(mine[1] if mine else [(sheet, cur)])
            src_there = wirenums.sources_of(others[0][1])
        said = None
        if src_here:
            said = "This wire leaves through its source arrow already (%s): a wire has one " \
                "source, so it can't be given another. Type this wire's number on the other " \
                "wire instead, and answer Destination." % self._arrow_at(project, src_here)
        elif how == "source" and src_there:
            said = "Wire %s leaves through its source arrow already (%s): a wire has one " \
                "source. Answer Destination to have this wire arrive from it." % (
                    num, self._arrow_at(project, src_there))
        if said is not None:
            QMessageBox.information(self, "Cross-reference", said)
            return False
        here = wirenums.open_end(mine[1] if mine else [(sheet, cur)], first=(sheet, cur))
        # (a destination of a source there already needs no end there)
        there = None if src_there else wirenums.open_end(others[0][1])
        if here is None or there is None and not src_there:
            QMessageBox.information(self, "Cross-reference", self._no_open_end(
                project, mine[1] if mine else [(sheet, cur)], others[0][1], here, num, where))
            return False
        out_def = self.library.get("symbol", "Source arrow")
        in_def = self.library.get("symbol", "Destination arrow")
        with project.edit("Cross-reference") as ed:
            for sh, e in before:
                ed.change(sh, e)
            if src_there:
                # (Destination, the other wire leaving through a source arrow already: this
                # wire arrives from it, a destination of its name alone)
                name = wirenums.destination_of(ed, project, here, in_def,
                                               src_there[0][1].attrs.get("TAG") or num)
            else:
                name = wirenums.cross_reference(ed, project, here, there, out_def, in_def,
                                                how == "source")
            wirenums.set_number(ed, project, sheet, sheet.entities[cur.id], num, lock)
            if not lock:
                wirenums.sync(ed, project)
                if sheet.entities[cur.id].num != num:
                    # (the one wire takes the number of the sheet it starts on: the number
                    # typed stays only locked; the long battery, 0.18, seed 3152)
                    wirenums.set_number(ed, project, sheet, sheet.entities[cur.id], num, True)
                    lock = True
            if arrow is not None and wirenums.name_refused(ed, project, sheet, arrow.id, num):
                raise wirenums.NameRefused(wirenums.name_taken_text(project, sheet, arrow, num,
                                                                    crossref=True))
        locked = " (locked: numbering would change it)" if lock else ""
        if src_there:
            self._say("Wire %s%s: a destination arrow %s here, from its source (%s; Undo takes "
                      "it back)" % (num, locked, name, self._arrow_at(project, src_there)))
        else:
            self._say("Wire %s%s: connectors %s here and at %s (Undo takes them back)"
                      % (num, locked, name, where))
        return "done"

    @staticmethod
    def _arrow_at(project, got):
        """"9011 at 7-B3": the first of [(sheet, arrow)], its name and where it is."""
        sh, e = got[0]
        q = e.pin_points()[0][1]
        return "%s at %s" % (e.attrs.get("TAG") or "unnamed", project.zone_text(
            sh, q[0], q[1]) or "sheet %s" % project.sheet_number(sh))

    def ask_terminal_taken(self, name, where, free):
        """A terminal number typed that the strip already holds: "free", "keep" or None
        (dialogs.terminal_taken_question; a test replaces it)."""
        from .dialogs import terminal_taken_question
        return terminal_taken_question(self, name, where, free)

    def terminal_number_checked(self, project, ins, attrs, defn=None):
        """attrs of terminal ins (or one being placed, of block defn: ins None) with its
        Terminal number as asked when the number typed is already used on its strip by another
        terminal of its kind (the owner, Dec 7 2026: "If I manually choose one and it's
        duplicated, i need to be able to ask or it automatically tell me what the next
        available terminal available is"): the lowest free number instead ("free"), as typed
        ("keep"), or None (cancelled). attrs as they are when nothing new is typed. With a step
        already open it never asks (a box waiting with a step half done): kept, and said."""
        from . import strips
        from .panelwiring import terminal_block
        d = defn if ins is None else ins.defn
        if d is None:
            return attrs
        fp = d.kind == "footprint" and terminal_block(d)
        if not fp and not (d.kind == "symbol" and any(a.get("attr") == "TERM"
                                                      for a in d.attr_texts)):
            return attrs
        tag = (attrs.get("TAG") or "").strip().upper()
        num = (attrs.get("TERM") or "").strip()
        old = ins.attrs if ins is not None else {}
        if not tag or not num or (tag == (old.get("TAG") or "").strip().upper() and
                                  num == (old.get("TERM") or "").strip()):
            return attrs
        skip = ins
        if ins is not None and (ins.id, tag, num) in getattr(self, "_terminal_settled", ()):
            return attrs                # (asked already, before the step: kept as typed)
        held = strips.number_taken(project, fp, tag, num, skip)
        if not held:
            return attrs
        sh, e = held[0]
        q = e.pin_points()[0][1] if e.pin_points() else e.pos
        where = project.zone_text(sh, q[0], q[1]) or "sheet %s" % project.sheet_number(sh)
        if fp:
            where += " (panel)"
        free = strips.free_number(project, fp, tag, skip)
        if project._edits_open:
            # (never a box that waits with a step half done (the owner's program closed on them
            # twice so, 0.36.9): kept as written and said; Check project lists it. The battery,
            # seed 9507, step 406: an attribute set on several terminal footprints in the
            # Properties panel, one's tag written TB908-2, number 2 already used)
            self._say("%s-%s is already used at %s: kept as written (Check project lists it; "
                      "%s-%s is free)" % (tag, num, where, tag, free), 10000)
            return attrs
        got = self.ask_terminal_taken("%s-%s" % (tag, num), where, free)
        if got == "free":
            self._say("%s-%s is already used at %s: took %s-%s" % (tag, num, where, tag, free))
            return dict(attrs, TERM=free)
        if got == "keep":
            return attrs
        return None

    def _no_open_end(self, project, mine, theirs, here, num, where):
        """What the Cross-reference box says when a wire has no open end for its arrow: one
        going into a cable (its end on a Fan in/out marker) gets its number through the cable
        instead (the owner, Dec 13 2026: wire numbers typed on a cable's far end, "This wire
        has no open end for the connector")."""
        from . import fans
        who = "This wire" if here is None else "Wire %s at %s" % (num, where)
        got = fans.marker_at(mine if here is None else theirs)
        if got is None:
            return ("%s has no open end for the connector: draw it out to where it leaves "
                    "the sheet (an end on nothing), then type the number again." % who)
        s, e = got
        cable = (e.attrs.get("CABLE") or "").strip()
        cond = (e.attrs.get("COND") or "").strip()
        return ("%s goes into cable %s at its marker %s (conductor %s, %s): a wire in a cable "
                "takes its number from the wire on the marker of the same cable and conductor "
                "at the cable's other end, with no arrow. To join it to wire %s, give that "
                "marker the cable and conductor of the marker on wire %s at the other end "
                "(double-click the marker's number, or its Cable and Conductor in Properties)."
                % (who, cable, (e.attrs.get("TAG") or "").strip() or "with no name", cond,
                   project.zone_text(s, *e.pos) or "sheet %s" % project.sheet_number(s), num,
                   num))

    def ask_cross_reference(self, num, where):
        """A number already used: "source", "destination", "same" or None (a test replaces
        it)."""
        from .dialogs import cross_reference_question
        return cross_reference_question(self, num, where)

    def ask_wire_number(self, num, tap_of=None, own="", locked=False):
        """The Wire number window: (number, own: "", "same", "own" or "term", locked) or None
        (a test replaces it)."""
        from . import wirenums
        from .dialogs import wire_number_dialog
        v = self.view()
        mode = wirenums.tap_mode(v.project) if v is not None else "same"
        # (the wire's own tap style and its sheet's, noted by edit_wire_number: a test's
        # replacement keeps the four arguments it has always had)
        style, sheet_style = getattr(self, "_asking_tap_style", ("", "-1"))
        spot, sheet_spot = getattr(self, "_asking_num_spot", (None, "above"))
        return wire_number_dialog(self, num, tap_of, own, locked, mode, style, sheet_style,
                                  getattr(self, "_asking_term", None), spot, sheet_spot)

    def _leave_title_block(self, v):
        if v.sheet() is v.project.title_block:
            back = getattr(self, "_tb_return", None)
            if v.project.sheet_by_id(back) is None or back == M.TITLE_BLOCK_ID:
                back = v.project.sheets[0].id
            v.show_sheet(back)

    def _set_black(self, on):
        self.settings.setValue("black_drawing", bool(on))
        for win, d in self.documents():
            d.view.set_dark(on)
            if win is not self and win.acts["black"].isChecked() != bool(on):
                win.acts["black"].blockSignals(True)
                win.acts["black"].setChecked(bool(on))
                win.acts["black"].blockSignals(False)

    def drafting_settings(self):
        v = self.view()
        if v is not None and dialogs.drafting_settings(self, v):
            self._store_drafting(v)

    def _store_drafting(self, v):
        if v is not None:
            st = self.settings
            st.setValue("snap_spacing", v.snap_spacing)
            st.setValue("grid_spacing", v.grid_spacing)
            st.setValue("polar_inc", v.polar_inc)
            st.setValue("polar_extra", json.dumps(v.polar_extra))
            st.setValue("crosshair_size", v.crosshair_size)
            st.setValue("crosshair_full", bool(v.crosshair_full))
            st.setValue("osnap_modes", json.dumps(sorted(v.osnap_modes)))
            for _w, d in self.documents():
                if d.view is not v:
                    self._load_drafting(d.view)

    def _load_drafting(self, v):
        """The drafting settings kept from last time (Drafting settings...)."""
        st = self.settings
        try:
            v.snap_spacing = float(st.value("snap_spacing", v.snap_spacing))
            v.grid_spacing = float(st.value("grid_spacing", v.grid_spacing))
            v.polar_inc = float(st.value("polar_inc", v.polar_inc))
            v.polar_extra = [float(a) for a in json.loads(st.value("polar_extra", "[]"))]
            v.crosshair_size = int(st.value("crosshair_size", v.crosshair_size))
            v.crosshair_full = st.value("crosshair_full", False) in (True, "true")
            from .osnap import NAMES
            got = st.value("osnap_modes", None)
            if got:
                v.osnap_modes = {k for k in json.loads(got) if k in NAMES}
        except (TypeError, ValueError) as ex:
            self.statusBar().showMessage("Drafting settings reset (couldn't read them: %s)" % ex,
                                         5000)

    # ============================================================================================
    # view, theme, status
    # ============================================================================================
    def _zoom(self, how):
        v = self.view()
        if v is not None:
            v.zoom(how)

    def _aid(self, attr):
        def toggle(on):
            v = self.view()
            if v is not None:
                setattr(v, attr, on)
                v.update()
            self.settings.setValue("aid_" + attr, bool(on))
            # Ortho and Polar tracking exclude each other, as in AutoCAD
            other = {"ortho_on": "polar", "polar_on": "ortho"}.get(attr)
            if on and other and self.acts[other].isChecked():
                self.acts[other].setChecked(False)
        return toggle

    def _toggle_cmdline(self, on):
        self.cmd_dock.setVisible(on)

    def _toggle_sheets(self, on):
        self.sheet_dock.setVisible(on)

    def _toggle_collapse(self, on):
        if self.ribbon._collapsed != on:
            self.ribbon.set_collapsed(on)

    def _show_block_tab(self, select=False):
        """The Block tab: there in a block's tab (Edit block), or always when View, Block tab
        is on; hidden elsewhere."""
        in_block = hasattr(self, "tabs") and is_block_doc(self.doc())   # (building: no tabs)
        self.ribbon.show_tab("Block", in_block or self.acts["block_tab"].isChecked(),
                             select=select and in_block)

    def _toggle_block_tab(self, on):
        self.settings.setValue("ribbon_block_tab", bool(on))
        self._show_block_tab(select=False)
        if on:
            self.ribbon.setCurrentIndex(self.ribbon.tab_index("Block"))

    def _toggle_group_names(self, on):
        self.ribbon.set_group_names(on)
        self.settings.setValue("ribbon_group_names", bool(on))

    def _system_scheme_changed(self, _scheme):
        if self._theme_mode == "system":
            self._apply_theme("system", False)

    def _apply_theme(self, mode, save=True):
        if mode not in ("light", "dark", "system"):
            mode = "light"
        self._theme_mode = mode
        if not getattr(self, "_follows_system", False):
            # "Same as system": follow Windows switching between light and dark while open
            try:
                # (a method of the window, not a function holding it: the application
                # outlives a window, and a function it held kept every window closed alive,
                # with its project, Undo and caches; the battery, 0.39.4)
                QGuiApplication.styleHints().colorSchemeChanged.connect(
                    self._system_scheme_changed)
                self._follows_system = True
            except AttributeError:
                pass
        theme.apply(QApplication.instance(), mode)
        self.acts["theme_" + mode].setChecked(True)
        for a in self.acts.values():
            a.setIcon(theme.icon(a.property("icon_key")))
        if getattr(self, "circle_menu", None) is not None:
            self.circle_menu.menuAction().setIcon(theme.icon("circle"))
        if getattr(self, "sheet_lock", None) is not None:
            self._set_sheets_locked(self.sheet_lock.isChecked())   # (its icon in the theme)
        if save:
            self.settings.setValue("theme", mode)

    def _cursor_moved(self, x, y, zone):
        self.coords.setText("X %.4f   Y %.4f%s" % (x, y, ("    Zone " + zone) if zone else ""))
        v = self.sender()
        self.hover_info.setText(hover_text(getattr(v, "_hover", None)))

    def _update_ui(self):
        v = self.view()
        has = v is not None
        p = v.project if has else None
        a = self.acts
        for k in ("save", "save_as", "import_dxf", "import_pdf", "export_dxf", "export_dxf_all",
                  "export_dwg", "export_dwg_all", "export_pdf",
                  "close", "select_all", "zoom_ext", "zoom_sheet", "zoom_in", "zoom_out",
                  "sheet_add", "sheet_dup", "sheet_props", "project_props", "layers", "drafting",
                  "schematic_settings", "panel_settings", "object_color", "renumber",
                  "update_numbers", "lock_numbers", "num_source", "sig_arrows", "fan", "cable_mark", "stretch",
                  "xref_update", "xref_freeze", "xref_auto", "dim_linear", "dim_aligned", "dim_units", "leader", "leader_add", "leader_remove", "hatch", "mtext", "use_tb",
                  "rail", "duct", "jumper", "materials", "missing_fp", "torque", "bom", "cables", "wire_list", "terminal_list", "terminal_strips", "terminal_plan", "terminal_count", "wiring_list", "attr_vis", "wire_cross", "lay_off", "lay_iso", "lay_on",
                  "lay_lock", "lay_unlock",
                  "line", "polyline", "rect", "circle", "circle_d", "circle_2p", "circle_3p",
                  "circle_ttr", "arc", "text", "move", "copy", "rotate",
                  "scale", "mirror", "array", "array_edit", "offset", "dash_box", "dash_poly", "detail", "ladder", "number",
                  "erase", "trim", "join", "simplify", "paste", "group", "ungroup", "group_pick",
                  "scoot", "align_dev", "align_obj", "distribute", "trim_wire", "wire_label", "wire_size", "wire_color", "del_wire", "del_dot",
                  "clean_wires", "del_comp", "wire_layers"):
            a[k].setEnabled(has)
        in_block = is_block_doc(self.doc())
        # (Save grayed with nothing to save, as KanzonasPDF's; the owner, 0.21.3: "the save
        # button needs to be grayed out if the document is already saved". In a block's tab it
        # saves the block)
        in_tb = is_tb_doc(self.doc())
        a["save"].setEnabled(bool(has and (in_block or p.is_modified() or is_read_only(p))))
        a["reopen_edit"].setEnabled(bool(has and is_read_only(p) and not in_block and
                                         not in_tb))
        for k in ("save_tb", "save_tb_as", "close_tb"):
            a[k].setEnabled(in_tb)
            a[k].setVisible(in_tb)
        a["title_blocks"].setEnabled(bool(has and not in_tb and not in_block))
        a["save_block"].setEnabled(in_block)
        a["save_block"].setVisible(in_block)
        for k in ("save_block_as", "add_pin", "pins", "add_attr"):
            a[k].setEnabled(in_block)
            a[k].setVisible(in_block)
        a["undo"].setEnabled(bool(has and p.undo_stack))
        a["redo"].setEnabled(bool(has and p.redo_stack))
        sel = bool(has and v.sel)
        for k in ("cut", "copy_clip", "delete"):
            a[k].setEnabled(sel)
        on_tb = bool(has and v.sheet() is p.title_block)
        pos = p.sheets.index(v.sheet()) if has and not on_tb else -1
        a["sheet_up"].setEnabled(pos > 0)
        a["sheet_down"].setEnabled(0 <= pos < len(p.sheets) - 1)
        a["sheet_del"].setEnabled(bool(has and not on_tb and len(p.sheets) > 1))
        a["sheet_props"].setEnabled(bool(has and not on_tb))
        # (the title block in a tab of its own; no sheets to add or reorder there)
        a["edit_tb"].setEnabled(bool(has and not is_block_doc(self.doc())))
        for k in ("sheet_add", "sheet_dup"):
            if is_tb_doc(self.doc()):
                a[k].setEnabled(False)
        for key, on in (("xref_freeze", bool(has and not on_tb and v.sheet().xref_frozen)),
                        ("xref_auto", bool(has and p.settings.get("xref_auto", True)))):
            a[key].blockSignals(True)
            a[key].setChecked(on)
            a[key].blockSignals(False)
        a["xref_freeze"].setEnabled(bool(has and not on_tb))
        # (Terminal wire labels: a panel sheet's own setting)
        panel = bool(has and not on_tb and v.sheet().kind == "panel")
        a["terminal_labels"].blockSignals(True)
        a["terminal_labels"].setChecked(bool(panel and v.sheet().terminal_labels))
        a["terminal_labels"].blockSignals(False)
        a["terminal_labels"].setEnabled(panel)
        a["sheet_scale"].setEnabled(bool(has and not on_tb))
        a["sheet_cw"].setEnabled(bool(has and not on_tb))
        a["sheet_ccw"].setEnabled(bool(has and not on_tb))
        self.scale_label.setVisible(bool(has and not on_tb))
        if has and not on_tb:
            self._show_scale(p, v.sheet())
        stale = []
        if has:
            from .xrefs import out_of_date
            stale = out_of_date(p)
        if stale:
            self.xref_warning.setText("Cross-references out of date (%d sheet(s))" % len(stale))
            self.xref_warning.setToolTip(
                "Sheet(s) %s show cross-references that aren't what the drawing says now. "
                "Click to update them (frozen sheets keep theirs until unfrozen)."
                % ", ".join(p.sheet_number(s_) for s_ in stale))
        self.xref_warning.setVisible(bool(stale))
        if has:
            for key, attr in (("grid", "grid_on"), ("snap", "snap_on"), ("ortho", "ortho_on"),
                              ("osnap", "osnap_on"), ("polar", "polar_on")):
                a[key].blockSignals(True)
                a[key].setChecked(getattr(v, attr))
                a[key].blockSignals(False)
        a["command_line"].blockSignals(True)
        a["command_line"].setChecked(not self.cmd_dock.isHidden())
        a["command_line"].blockSignals(False)
        a["sheets"].blockSignals(True)
        a["sheets"].setChecked(not self.sheet_dock.isHidden())
        a["sheets"].blockSignals(False)
        self._trace_checked()
        self._props_checked()
        for k in ("make_block", "explode", "wire", "bus"):
            a[k].setEnabled(has)
        d = self.doc()
        title = app_title()
        if d is not None:
            title = "%s - %s" % (d.title(), app_title())
        self.setWindowTitle(title)

    # ---- updates (shown and worded as KanzonasPDF's) ----------------------------------------
    def _checker(self):
        if getattr(self, "_update_checker", None) is None:
            from .updates import UpdateChecker
            c = self._update_checker = UpdateChecker(self.settings, self)
            c.found.connect(self._update_found)
            c.result.connect(lambda t: QMessageBox.information(self, "Check for updates", t))
            c.failed.connect(self._update_failed)
            c.reached.connect(self._update_reached)
        return self._update_checker

    def _auto_updates_on(self):
        """Help > Check for updates automatically: on to start, except in the PortableApps.com
        package (its Platform updates it) until the user turns it on."""
        from .paths import platform_updates
        default = "false" if platform_updates() else "true"
        return self.settings.value("update_check", default) not in (False, "false")

    def start_update_check(self):
        """A few seconds after start-up. First, after Update now ran a setup, says if the
        update didn't take. Then, as the updates standard 2.0 says (Kanzonas-Site's
        updates/SPEC.md, update_schedule.py): asks GitHub only if this is the first start
        today, and at 8 AM while it stays open (one single-shot timer, looking at the clock at
        least once an hour; nothing else retries)."""
        self._update_outcome()
        self._checker().check_at_start()
        self._aim_update_timer()

    def _aim_update_timer(self, now=None):
        from . import update_schedule as us
        now = time.time() if now is None else now
        self._update_target = us.next_eight(now)
        t = getattr(self, "_update_timer", None)
        if t is None:
            t = self._update_timer = QTimer(self, singleShot=True)
            t.timeout.connect(self._update_timer_fired)
        t.start(us.wait_ms(now, self._update_target))

    def _update_timer_fired(self, now=None):
        now = time.time() if now is None else now
        self._checker().eight_oclock(now, self._update_target)
        self._aim_update_timer(now)

    def _update_failed(self, text):
        """An automatic check couldn't reach GitHub: said in a notice in the status bar that
        stays until closed or a check gets through, with Try again (updates standard 2.0: never
        silently; it doesn't block work). A notice of a newer version already there stays."""
        from PySide6.QtWidgets import QHBoxLayout, QPushButton
        if getattr(self, "_update_bar", None) is not None and \
                self._update_bar.objectName() == "update_notice":
            return
        self._close_update_notice()
        bar = QWidget()
        bar.setObjectName("update_failed")
        h = QHBoxLayout(bar)
        h.setContentsMargins(0, 0, 0, 0)
        label = QLabel(text)
        h.addWidget(label)
        again = QPushButton("Try again")
        again.setToolTip("Ask GitHub for updates now")
        close = QPushButton("Close")
        again.clicked.connect(lambda: (self._close_update_notice(), self.check_updates(True)))
        close.clicked.connect(lambda: self._close_update_notice())
        h.addWidget(again)
        h.addWidget(close)
        self._update_bar = bar
        self._coords_room(False)
        self.statusBar().clearMessage()
        self.statusBar().addWidget(bar)
        bar.show()
        label.ensurePolished()
        label.setMinimumWidth(label.sizeHint().width())

    def _update_reached(self):
        """GitHub answered: a notice that a check couldn't reach it goes."""
        bar = getattr(self, "_update_bar", None)
        if bar is not None and bar.objectName() == "update_failed":
            self._close_update_notice()

    def check_updates(self, manual=True):
        self.statusBar().showMessage("Checking for updates...", 4000)
        self._checker().check(manual)

    def _toggle_auto_updates(self, on):
        self.settings.setValue("update_check", "true" if on else "false")

    def _update_found(self, release, since):
        """A newer release (as KanzonasPDF's). Asked for (Help > Check for updates...): the
        update box. Found by the automatic check: a notice in the status bar with What's new,
        Update now, Download, Skip this version and Later; nothing pops up."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QHBoxLayout, QPushButton
        from . import updates
        if self._checker().manual:
            self._update_box(release, since)
            return
        version = str(release["tag_name"]).lstrip("vV")
        url = updates.page(release)
        self._close_update_notice()
        bar = QWidget()
        bar.setObjectName("update_notice")
        h = QHBoxLayout(bar)
        h.setContentsMargins(0, 0, 0, 0)
        text = QLabel("<b>KanzonasCAD %s is available</b> (you have %s)."
                      % (version, __version__))
        h.addWidget(text)
        news = QPushButton("What's new")
        news.setToolTip("What changed since your version")
        get = QPushButton("Download")
        get.setToolTip("Open the release page to download the installer or portable zip"
                       if sys.platform == "win32" else
                       "Open the release page to download the new version")
        how = self._update_now_text()
        upd = QPushButton("Update now") if how else None
        if upd is not None:
            upd.setToolTip(how)
        skip = QPushButton("Skip this version")
        later = QPushButton("Later")
        done = self._close_update_notice
        get.clicked.connect(lambda: (QDesktopServices.openUrl(QUrl(url)), done()))
        skip.clicked.connect(lambda: (self.settings.setValue("update_skip", version), done()))
        later.clicked.connect(lambda: done())
        if upd is not None:
            upd.clicked.connect(lambda: (done(), self.update_now(release)))
        news.clicked.connect(lambda: self._update_box(release, since))
        for b in (news, upd, get, skip, later):
            if b is not None:
                h.addWidget(b)
        self._update_bar = bar
        self._coords_room(False)    # (the coordinates make room for it: the drafting aids stay)
        self.statusBar().clearMessage()      # (a status message would keep the notice hidden)
        self.statusBar().addWidget(bar)
        bar.show()
        text.ensurePolished()               # (measured in the status bar's font: never cut off)
        text.setMinimumWidth(text.sizeHint().width())

    def _close_update_notice(self):
        """Take the update notice out of the status bar (if it is there)."""
        bar = getattr(self, "_update_bar", None)
        self._update_bar = None
        if bar is not None:
            self.statusBar().removeWidget(bar)
            bar.deleteLater()
            self._coords_room(True)

    def _coords_room(self, full):
        """The cursor's coordinates in the status bar: 300 pixels wide (full), or what the
        update notice leaves (it is never cut off, the drafting aids stay)."""
        sb, c = self.statusBar(), self.coords
        sb.removeWidget(c)
        c.setMinimumWidth(300 if full else 0)
        c.setSizePolicy(QSizePolicy.Preferred if full else QSizePolicy.Ignored,
                        QSizePolicy.Preferred)
        sb.insertWidget(0, c, 0 if full else 1)
        c.show()

    def _update_box(self, release, since):
        """The update box (as KanzonasPDF's): the notes of every version newer than this one
        (what changed since your version), then Update now / Download / Later. Update now or
        Download also closes the notice in the status bar."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from . import updates
        version = str(release["tag_name"]).lstrip("vV")
        dlg = QDialog(self)
        dlg.setObjectName("update_box")
        dlg.setWindowTitle("Check for updates")
        lay = QVBoxLayout(dlg)
        first = QLabel("KanzonasCAD %s is available (you have %s)." % (version, __version__))
        first.setTextFormat(Qt.PlainText)
        lay.addWidget(first)
        lay.addWidget(QLabel("<b>What's new since your version</b>"))
        notes = QTextBrowser()
        notes.setObjectName("update_notes")
        notes.setOpenExternalLinks(True)
        parts = []
        for v, text, page in since:
            parts.append("### Version %s" % v)
            parts.append(text or "[What's new in %s](%s)" % (v, page))
        notes.setMarkdown("\n\n".join(parts))
        lay.addWidget(notes)
        how = self._update_now_text()
        info = QLabel((how + "\n\n" if how else "")
                      + "Download opens the release page in your browser.")
        info.setObjectName("update_how")
        info.setTextFormat(Qt.PlainText)
        info.setWordWrap(True)
        lay.addWidget(info)
        box = QDialogButtonBox()
        upd = box.addButton("Update now", QDialogButtonBox.AcceptRole) if how else None
        get = box.addButton("Download", QDialogButtonBox.AcceptRole)
        box.addButton("Later", QDialogButtonBox.RejectRole)
        chosen = []
        box.clicked.connect(lambda b: (chosen.append(b), dlg.accept()))
        lay.addWidget(box)
        dlg.resize(600, 520)
        dlg.exec()
        if not chosen or chosen[0] not in [b for b in (upd, get) if b is not None]:
            return
        self._close_update_notice()
        if chosen[0] is upd:
            self.update_now(release)
        else:
            QDesktopServices.openUrl(QUrl(updates.page(release)))

    def _update_now_text(self):
        """What Update now does, in one sentence for how this copy is installed (as
        KanzonasPDF's); None when this copy can't update itself (Download only)."""
        from . import updates
        how = updates.how()
        if how == "portable":
            return ("Update now downloads it, closes KanzonasCAD, replaces the program files "
                    "in this folder (your data folder is kept) and starts it again.")
        if how == "windows":
            return ("Update now downloads it, closes KanzonasCAD, replaces the program files "
                    "in this folder and starts it again. Your projects and library are kept.")
        if how == "appimage":
            return ("Update now downloads the new AppImage, checks it, closes KanzonasCAD (after "
                    "asking to save your work), puts it in place of %s and starts it again. "
                    "Your projects, library and settings are kept."
                    % os.path.basename(updates.running_appimage() or updates.APPIMAGE))
        if how == "installer":
            text = ("Update now downloads the new setup, checks it, closes KanzonasCAD (after "
                    "asking to save your work) and installs the new version over this one; "
                    "KanzonasCAD starts again when it's done. Your projects, library and "
                    "settings are kept.")
            if updates.for_all_users(updates.app_folder()):
                text += " Installed for all users: Windows asks for administrator rights."
            return text
        if how == "source":
            return ("Update now gets the new version (git pull) and what it needs, closes "
                    "KanzonasCAD (after asking to save your work) and starts it again. Your "
                    "projects, library and settings are kept.")
        return None

    def update_now(self, release):
        """Update now: the way this copy is installed (updates.how)."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from . import updates
        if getattr(self, "_update_download", None) is not None:
            QMessageBox.information(self, "Update", "The new version is already downloading.")
            return
        how = updates.how()
        v = str(release["tag_name"]).lstrip("vV")
        if how == "source":
            self._run_source_update(updates.source_folder())
            return
        if how == "appimage":
            self._run_appimage_update(release)
            return
        name, what = {"windows": (updates.windows_asset_name(v), "Windows download"),
                      "portable": (updates.portable_asset_name(v), "portable download"),
                      "installer": (updates.setup_asset_name(v), "setup")}.get(how, (None, ""))
        got = updates.asset(release, name) if name else None
        if got is None:
            if name:
                QMessageBox.warning(self, "Update", "This release has no checked %s. Opening "
                                    "the release page instead." % what)
            QDesktopServices.openUrl(QUrl(updates.page(release)))
            return
        self._run_zip_update(got[0], got[1], updates.app_folder(), name,
                             version=v if how == "installer" else None)

    def _update_progress(self, cancel=None):
        """The window an update shows while it downloads (as KanzonasPDF's): titled Update,
        "Downloading the new KanzonasCAD...", a progress bar, and Cancel, which calls cancel
        (no Cancel without it)."""
        from PySide6.QtWidgets import QProgressDialog
        prog = QProgressDialog("Downloading the new KanzonasCAD...", "Cancel", 0, 0, self)
        prog.setObjectName("update_progress")
        prog.setWindowTitle("Update")
        prog.setWindowModality(Qt.WindowModal)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setMinimumDuration(0)
        if cancel is None:
            prog.setCancelButton(None)
        else:
            prog.canceled.connect(cancel)
        prog.show()
        return prog

    def _follow_download(self, up, tail):
        """A download (ZipUpdater, AppImageUpdater) and its progress window: the bar follows
        it, Cancel stops it, a failure closes the window and says why, then tail (where else
        to get the new version). Returns the window."""
        self._update_download = up

        def cancel():
            self._update_download = None
            up.cancel()
        prog = self._update_progress(cancel)

        def progress(got, total):
            if total > 0:
                prog.setMaximum(total)
                prog.setValue(min(got, total))

        def failed(text):
            self._update_download = None
            prog.close()
            QMessageBox.warning(self, "Update", text + "\n\n" + tail)
        up.progress.connect(progress)
        up.failed.connect(failed)
        return prog

    def _close_for_update(self):
        """Close every KanzonasCAD window before an update: the other copies running, then
        this one's family (each asks to save its changes). False: one was kept open."""
        main = self.family[0] if self.family else self
        return self.close_other_copies() and main.close()

    def _update_outcome(self):
        """After Update now ran a setup (as KanzonasPDF's): when the version running is still
        the old one, the quiet setup stopped (something kept its files in use, or it was
        refused): say so once, and offer to run that setup with its windows, which say what's
        in the way."""
        from . import updates
        out = updates.update_outcome(self.settings)
        if out is None or out["ok"]:
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Update")
        box.setText("The update to KanzonasCAD %s didn't finish: this is still %s. Windows may "
                    "have kept one of its files in use." % (out["version"], __version__))
        run = None
        if out["setup"] and os.path.exists(out["setup"]):
            box.setInformativeText("Run the setup now to finish it: it shows what's in the way "
                                   "and can close it.")
            run = box.addButton("Run the setup", QMessageBox.AcceptRole)
        else:
            box.setInformativeText("Download the setup from the release page and run it.")
        box.addButton(QMessageBox.Close)
        box.exec()
        if run is not None and box.clickedButton() is run:
            import subprocess
            subprocess.Popen([out["setup"]], close_fds=True)

    def _run_source_update(self, root):
        """Run from source: git pull and pip install (SourceUpdater), then close (asking to
        save) and start the new version."""
        from .updates import SourceUpdater
        prog = self._update_progress()
        log = []
        up = self._update_download = SourceUpdater(root, self)
        up.line.connect(lambda t: t and log.append(t))

        def done(ok, text):
            self._update_download = None
            prog.close()
            if not ok:
                box = QMessageBox(QMessageBox.Warning, "Update", text, parent=self)
                box.setDetailedText("\n".join(log))
                box.exec()
                return
            if not self._close_for_update():        # a project kept open: not now
                QMessageBox.information(self, "Update", "The new version is in place. It "
                                        "starts the next time you open KanzonasCAD.")
                return
            self._restart()
        up.finished.connect(done)
        up.start()

    def _run_zip_update(self, url, sha, app_dir, name, version=None):
        """The Windows zip, the portable zip or (version: the release's) the setup: download
        and check it, close (asking to save), then swap the files or run the setup."""
        from . import updates
        setup = version is not None
        up = updates.ZipUpdater(url, sha, app_dir, self, setup=setup)
        prog = self._follow_download(up, (
            "You can still download the setup from the release page and run it." if setup else
            "You can still download %s from the release page and unzip it over this folder."
            % name))

        def ready(new):
            self._update_download = None
            prog.close()
            if not self._close_for_update():        # a project kept open: not now
                return
            if setup:
                updates.remember_update(self.settings, version, new)
                updates.start_setup(new, app_dir)
            else:
                updates.start_swap(new, app_dir)
            QApplication.instance().quit()
        up.ready.connect(ready)
        up.start()

    def _run_appimage_update(self, release):
        """Linux AppImage (as KanzonasPDF's): download the new one next to it and check it,
        put it in place of the running file, close (asking to save) and start it. When this
        user can't replace the file, the release page opens instead."""
        import subprocess
        from . import updates
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        page = updates.page(release)
        target = updates.running_appimage()
        got = updates.asset(release, updates.APPIMAGE)
        if target is None or got is None:
            QMessageBox.warning(self, "Update", "This release has no checked AppImage. "
                                "Opening the release page instead.")
            QDesktopServices.openUrl(QUrl(page))
            return
        why = updates.appimage_unwritable(target)
        if why:
            QMessageBox.information(self, "Update", "KanzonasCAD can't replace %s: %s\n\nThe "
                                    "release page opens so you can download the new %s "
                                    "yourself." % (target, why, updates.APPIMAGE))
            QDesktopServices.openUrl(QUrl(page))
            return
        up = updates.AppImageUpdater(got[0], got[1], target, self)
        prog = self._follow_download(up, "You can still download %s from the release page "
                                         "and put it in place of this one." % updates.APPIMAGE)

        def ready(new):
            self._update_download = None
            prog.close()
            # in place first (the running program keeps its own copy open until it ends),
            # then close: a project kept open just means the new version starts next time
            try:
                updates.replace_appimage(new, target)
            except OSError as e:
                try:
                    os.remove(new)
                except OSError:
                    pass    # (in use or already gone: the warning below is what matters)
                QMessageBox.warning(self, "Update", "The new version couldn't be put in place "
                                    "of %s (%s). The release page opens so you can download "
                                    "it yourself." % (target, e))
                QDesktopServices.openUrl(QUrl(page))
                return
            if not self._close_for_update():        # a project kept open: not now
                QMessageBox.information(self, "Update", "The new version is in place. It "
                                        "starts the next time you open KanzonasCAD.")
                return
            cwd = os.environ.get("OWD") or os.path.expanduser("~")
            # (started once this process has ended: see updates.appimage_restart_command)
            subprocess.Popen(updates.appimage_restart_command(target),
                             env=updates.restart_env(),
                             cwd=cwd if os.path.isdir(cwd) else None,
                             close_fds=True, start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            QApplication.instance().quit()
        up.ready.connect(ready)
        up.start()

    def _restart(self):
        """Start KanzonasCAD again (once it has closed: see _close_for_update)."""
        from .updates import restart_command
        from PySide6.QtCore import QProcess
        prog, args = restart_command()
        QProcess.startDetached(prog, args)
        QApplication.instance().quit()

    # ---- help ------------------------------------------------------------------------------
    def show_manual(self, anchor=None):
        """Help > User manual; anchor: open it at that section (the "?" buttons). A window of
        its own, kept open beside the drawing while you work (the owner, Dec 2 2026: "I can't
        keep it open and still work on my project"); asked again, the same window comes to the
        front. From a window that waits for an answer (Block properties' "?") it waits with
        it: a window of its own couldn't be clicked there."""
        if QApplication.activeModalWidget() is not None:
            self.manual_dialog(anchor).exec()
            return
        win = getattr(self, "_manual_window", None)
        if win is None:
            win = self._manual_window = self.manual_dialog(anchor, own_window=True)
        elif anchor:
            from . import help as H
            H.open_at(win, anchor)
        win.show()
        win.raise_()
        win.activateWindow()

    def save_manual_pdf(self, parent=None, path=None):
        """Save as PDF... in the manual's window: the whole manual as a PDF, to read or print
        away from the program. Returns the path saved, or None."""
        from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument
        from PySide6.QtCore import QMarginsF
        from . import manual
        if path is None:
            path, _f = QFileDialog.getSaveFileName(
                parent or self, "Save the user manual as PDF",
                os.path.join(self._last_dir(), "KanzonasCAD user manual.pdf"), "PDF (*.pdf)")
            if not path:
                return None
        try:
            with open(path, "ab"):
                pass
        except OSError as err:
            QMessageBox.warning(parent or self, "Save as PDF",
                                "Couldn't write %s (open in another program?):\n%s"
                                % (path, err.strerror or err))
            return None
        pdf = QPdfWriter(path)
        pdf.setPageSize(QPageSize(QPageSize.Letter))
        pdf.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter)
        pdf.setTitle("KanzonasCAD user manual")
        doc = QTextDocument()
        doc.setHtml(manual.html())
        doc.print_(pdf)
        del pdf                                  # (finishes the file)
        return path

    def manual_dialog(self, anchor=None, own_window=False):
        """Help > User manual: the Kanzonas help window (help_window.py, from Kanzonas-Site;
        help.py), its chapters numbered on the left, a search over all of them, and All
        commands last. anchor: a chapter's or topic's id to open it at."""
        from . import help as H
        dlg = H.manual_dialog(self, None if own_window else self)
        if anchor:
            H.open_at(dlg, anchor)
        return dlg

    def about_dialog(self):
        """Help > About KanzonasCAD: the logo, the version and where the source is (as
        KanzonasPDF's)."""
        from .theme import logo_pixmap
        dlg = QDialog(self)
        dlg.setWindowTitle("About KanzonasCAD")
        lay = QVBoxLayout(dlg)
        logo = QLabel()
        logo.setObjectName("about_logo")
        logo.setPixmap(logo_pixmap(110))
        logo.setStyleSheet("background: #f9f9f9; border-radius: 6px; padding: 6px;")
        lay.addWidget(logo)
        from . import paths
        text = QLabel("Version %s%s. Free electrical CAD for Windows and Linux.<br><br>"
                      "Free to use under the PolyForm Shield License 1.0.0 (LICENSE.txt beside the program).<br>"
                      "Source code and downloads: "
                      "<a href='https://github.com/keithlyding/KanzonasCAD'>"
                      "github.com/keithlyding/KanzonasCAD</a>"
                      % (__version__, " (portable)" if paths.is_portable() else ""))
        text.setOpenExternalLinks(True)
        text.setWordWrap(True)
        lay.addWidget(text)
        btns = QDialogButtonBox(QDialogButtonBox.Ok)
        btns.accepted.connect(dlg.accept)
        lay.addWidget(btns)
        return dlg

    def about(self):
        self.about_dialog().exec()
