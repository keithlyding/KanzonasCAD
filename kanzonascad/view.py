"""The drawing view: one sheet of a project, drawn with the AutoCAD feel (crosshair cursor,
pickbox, object snaps with markers, ortho, grid snap, window and crossing selection, grips,
wheel zoom at the cursor, middle-button pan) and the commands of commands.py.
"""

import math
import time

from PySide6.QtCore import Qt, QPointF, QRectF, Signal, QTimer
from PySide6.QtGui import (QPainter, QPen, QColor, QTransform, QPainterPath,
                           QPolygonF, QGuiApplication, QPixmap)
from PySide6.QtWidgets import QWidget

from . import geometry as G
from . import model as M
from . import commands as C
from .render import SheetRenderer, entities_path, Palette
from .trim import entity_intersections

APERTURE = 10           # object snap reach, pixels
PICKBOX = 5             # pick reach, pixels
GRIP = 7                # grip square, pixels
GRIP_LIMIT = 100        # grips are shown for at most this many selected objects (GRIPOBJLIMIT)
from . import osnap as OS
from . import railsnap


def _step_text(dx, dy):
    """'0.125 in right', '0.0125 in up'..."""
    if abs(dx) >= abs(dy):
        return "%g in %s" % (abs(dx), "right" if dx > 0 else "left")
    return "%g in %s" % (abs(dy), "up" if dy > 0 else "down")


LASSO_BEND = 12             # screen pixels a drag's path strays from a straight line to be a lasso


def _bends(path, a, b, limit=LASSO_BEND):
    """Does the dragged path (screen points) stray more than limit pixels from the straight line
    a-b (from where it started to where the cursor is)? A quick drag nearly along a line stays a
    window; a drag that has bent away is a lasso, and stays one (the owner: "lasso turned into
    rectangle": a lasso was a window again while it enclosed less than a quarter of its box, as
    a lasso along a slanting row of devices or a C half drawn does)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = (dx * dx + dy * dy) ** 0.5
    for q in path:
        if n < 1e-9:
            d = ((q[0] - a[0]) ** 2 + (q[1] - a[1]) ** 2) ** 0.5
        else:
            d = abs(dx * (q[1] - a[1]) - dy * (q[0] - a[0])) / n
        if d > limit:
            return True
    return False


GLOW_LIMIT = 6000           # path elements past which the hover glow is drawn plainly
# (objects a window or lasso may reach while its preview still lights what it would select:
# 3,000 up to 0.34.11, under a maker's drawing of 4,509 pieces, so the glow stopped partway
# across it, the owner, Dec 8 2026; 22,000 pieces take a lasso 0.1-0.2 s, and the preview
# waits a moment between updates when it is slow, so the mouse keeps up)
PREVIEW_LIMIT = 25000
LIT_KEEP = 3                # lit pictures kept (each the size of the view)


def glow_paths(e):
    """(strokes, fills, thin) of an entity lit by the hover glow: what entities_path gives,
    but a pattern hatch's lines (its own, or a block's hatch's) in thin, lit with a plain
    one-pixel line, its outline glowing (the halo and bright line, smoothed and up to 9 pixels
    wide, took 0.2 s a mouse move over one hatch's 96 lines across a sheet)."""
    hatches = [e] if isinstance(e, M.Hatch) else \
        [w for w in e.world_entities() if isinstance(w, M.Hatch)] if isinstance(e, M.Insert) \
        else []
    if not any(not h.solid() for h in hatches):
        strokes, fills = entities_path([e])
        return strokes, fills, QPainterPath()
    if isinstance(e, M.Hatch):
        rest = [M.Polyline(lp, True) for lp in e.loops]
        pats = [e]
    else:
        rest, pats = [], []
        for w in e.world_entities():
            if isinstance(w, M.Hatch) and not w.solid():
                rest += [M.Polyline(lp, True) for lp in w.loops]
                pats.append(w)
            else:
                rest.append(w)
    strokes, fills = entities_path(rest)
    thin = QPainterPath()
    for h in pats:
        for a, b in h.pattern_lines():
            thin.moveTo(a[0], a[1])
            thin.lineTo(b[0], b[1])
    return strokes, fills, thin


def _local_parts(e, rect):
    """The plain entities of e whose box touches rect: e itself, or, for a block reference,
    the lines, arcs and texts of its drawing that come into rect (its drawing in sheet
    coordinates is kept on the reference); for wire duct, DIN rail or a dimension, the lines
    it is drawn with (Intersection where a line crosses a duct's edge: the owner, 0.18, "the
    linear measurement not being able to select an intersection is killing me"; as one object
    they had no pieces to cross)."""
    if isinstance(e, M.Composite):
        sub = [w for w in e.parts() if not isinstance(w, M.Text)]
    elif isinstance(e, M.Insert):
        sub = e.world_entities()
    else:
        return [e]
    x0, y0, x1, y1 = rect
    out = []
    for w in sub:
        b = w.bbox()
        if b[0] <= x1 and b[2] >= x0 and b[1] <= y1 and b[3] >= y0:
            out.append(w)
        elif isinstance(w, (M.Arc, M.Circle)) and x0 <= w.center[0] <= x1 and \
                y0 <= w.center[1] <= y1:
            # (an arc's center, outside the arc's box: a breaker's arc, the mouse by its
            # center zoomed in, gave no Center snap; the sweep, 0.18.2, seed 907)
            out.append(w)
    return out


# the snap points hovering picks up for tracking (Extension): a midpoint and a center too, as
# AutoCAD's (the owner, 0.18.3, moving text to center it under the middle of a box: the box's
# midpoint wasn't picked up, and Parallel took the point instead)
ACQUIRED = ("end", "int", "node", "insert", "mid", "center", "quad", "gcen")


class CadView(QWidget):
    promptChanged = Signal(str, list, bool)     # text, [(label, key)], typing
    messaged = Signal(str)
    cursorMoved = Signal(float, float, str)     # x, y, zone
    selectionChanged = Signal()
    commandChanged = Signal()
    sheetChanged = Signal()
    editTextRequested = Signal(object)
    titleBlockDoubleClicked = Signal()
    detailPartnerRequested = Signal(object)     # (a detail's callout or view: go to the other)
    attributesRequested = Signal(object)        # a block reference double-clicked
    wireNumberRequested = Signal(object)        # a wire double-clicked
    contextMenuWanted = Signal(object)          # global QPoint
    typed = Signal(object)                      # a key typed over the drawing (QKeyEvent)

    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.host = None                # the main window: dialogs commands need (Make block)
        self.sheet_id = project.sheets[0].id
        self.renderers = {}
        self.dark = True                # black drawing area (printing is always black on white)
        self.scale = 50.0               # pixels per inch
        self.center = (8.5, 5.5)        # drawing point at the middle of the view
        self.sel = set()
        # (the order things were picked in, for Trace's "last one picked": each id selected,
        # the number of the selection change that added it; a window, a lasso or a selection
        # set by a command adds many under one number)
        self._pick_seq = {}
        self._pick_n = 0
        self.cmd = None
        self.last_cmd = None            # what Enter repeats
        self.cursor = None              # raw drawing point under the mouse
        self.snap = None                # (kind, point) of the object snap in use
        self.grid_on = True
        self.snap_on = True
        self.ortho_on = False
        self.osnap_on = True
        self.osnap_modes = set(OS.DEFAULT)      # the running snaps (Drafting settings)
        self.osnap_once = None                  # a snap typed for the next point only
        self.tracked = []                       # ends acquired by hovering (Extension)
        self.track_pts = []                     # points acquired: in line with them (Extension)
        self.par_dirs = []                      # directions acquired by hovering (Parallel)
        self.app_segs = []                      # lines hovered (Apparent intersection)
        self.app_circles = []                   # circles and arcs hovered (the same)
        self.ortho_ray = None                   # the Ortho line from the last point, while
                                                # a point is looked for (Apparent intersection)
        self.snap_from = None                   # where an Extension / Parallel snap runs from
        self.polar_on = False
        # crosshair: arms this % of the view long, as AutoCAD's CURSORSIZE (5 to start), or
        # across the whole view
        self.crosshair_size = 5
        self.crosshair_full = False
        self.polar_inc = 45.0           # polar tracking: every multiple of this angle...
        self.polar_extra = []           # ...and these angles too (AutoCAD's additional angles)
        self.polar = None               # (angle, distance) while the cursor is on a polar ray
        self.grid_spacing = 0.5
        self.snap_spacing = 0.125
        self.current_layer = "0"
        self.wire_layer_picks = {}      # {sheet id: the wire layer picked there} (commands)
        self.text_justify = ("left", "baseline")     # TEXT's justification (align, valign)
        self._pan = None
        # panning and zooming show the last picture moved and scaled (a millisecond), and the
        # drawing is drawn again sharp once they stop (the owner: "the gui doesn't seem to move
        # and zoom in/out as smoothly as autocad"; a pan step drew everything again: 35 ms on
        # the owner's panel): _shown is (what it shows, scale, center, picture) of the last one
        # drawn in full; _moving_until when the motion counts as stopped
        self._shown = None
        self._moving_until = 0.0
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(int(self.SETTLE * 1000))
        self._settle.timeout.connect(self.update)
        # a picture bigger than the view (MARGIN of it more on every side), drawn while the
        # view is still: panning and zooming out show the drawing around it instead of an
        # empty band (the owner: "the black edges is a minor annoyance"): (what it shows,
        # scale, center, picture, margin x, margin y)
        self._wide = None
        self._widen = QTimer(self)
        self._widen.setSingleShot(True)
        self._widen.setInterval(int(self.WIDEN * 1000))
        self._widen.timeout.connect(self._make_wide)
        # while selecting with a window or a lasso: {"start", "pressed" (the button is still
        # down from the first click), "lasso" (points, once dragged), "crossing"}
        self._window = None
        self._preview = set()           # what the window or lasso would select now
        # pressing on a selected object: {"start", "ents", "moved"} until the button is let go
        # (dragged: the selection moves, or with Ctrl a copy goes, where it is dropped)
        self._drag = None
        self._rail_hit = None        # (the rail magnet's last catch: railsnap.magnet)
        self._typing = False         # (a point typed being given to the command: exact)
        self._hover = None
        self._hover_parts = None         # (what a picking command would act on: Trim)
        self._hot_grip = None
        self.picked_grips = set()       # {(entity id, grip index)}: grips picked with Shift
        self._picture = None            # (key, QPixmap): the drawing as last drawn
        self._lit = None                # (key, QPixmap): that, with the selection lit
        self._lit_recent = []           # [(key, QPixmap)]: the last few of those (LIT_KEEP)
        self._sel_picture = None        # (key, QPixmap): the picture with the selection
        self._shift_cache = None        # (key, objects, paths): what a Move preview slides
        self._glow_paths = {}           # id -> (entity, paths): the hover glow's, kept
        self.overlay = None             # f(painter, view): more drawn into the picture (the
                                        # block editor's pin points)
        self._sel_cache = None
        self._prompt = ("", [], False)
        # f() -> whether there was something typed on the command line, not entered yet, now
        # entered (CommandLine.attach): a click takes it as Enter would, toward the click
        self.enter_typed = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.BlankCursor)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMinimumSize(200, 150)
        project.listeners.append(self._project_changed)
        self.idle_prompt()
        # (the view's real size comes once its window is laid out: until the user zooms or
        # pans, a resize fits it again; a later zoom of the program's, opening a drawing say,
        # is no longer undone by a delayed one)
        self._fit = None
        self.zoom("sheet")

    # ---- context the commands use ----------------------------------------------------------
    def sheet(self):
        s = self.project.sheet_by_id(self.sheet_id)
        if s is None:
            s = self.project.sheets[0]
            self.sheet_id = s.id
        return s

    def selection(self):
        return set(self.sel)

    def pick_batches(self):
        """The selection as it was picked, newest first: lists of ids, each those one selection
        change added (a click one, a window or lasso all it caught) and still selected."""
        seq, groups = self._pick_seq, {}
        for i in self.sel:
            groups.setdefault(seq.get(i, 0), []).append(i)
        return [sorted(groups[n]) for n in sorted(groups, reverse=True)]

    group_pick = True       # (a click or window takes a whole group; Ctrl+Shift+A turns it off)

    def grouped(self, ids):
        """ids picked with the others of their groups (while groups are picked whole), but
        those on a layer turned off or locked: they can't be picked by themselves either."""
        if not self.group_pick:
            return set(ids)
        from .groups import expand
        ids = set(ids)
        ents = self.sheet().entities
        return ids | {i for i in expand(self.sheet(), ids) - ids
                      if self.layer_visible(ents[i].layer) and
                      not self.layer_locked(ents[i].layer)}

    def set_selection(self, ids):
        new = set(ids)
        old, seq = self.sel, self._pick_seq
        self._pick_n += 1
        n = self._pick_n
        # (one pass over what is selected, not over the sheet: those kept keep their number)
        self._pick_seq = {i: seq.get(i, n) if i in old else n for i in new}
        self.sel = new
        self.picked_grips = {g for g in getattr(self, "picked_grips", set()) if g[0] in self.sel}
        self._sel_cache = None
        self.selectionChanged.emit()
        self.update()

    def prompt(self, text, options=(), typing=False):
        self._prompt = (text, list(options), typing)
        self.promptChanged.emit(text, list(options), typing)

    def message(self, text):
        self.messaged.emit(text)

    def idle_prompt(self):
        self.prompt("", [], False)

    def edit(self, name):
        return self.project.edit(name)

    def layer(self):
        if self.current_layer not in self.project.layers:
            self.current_layer = "0"
            self.project.ensure_layer("0")
        return self.current_layer

    def text_height(self):
        """New text's height in drawing units: the project's paper height (Project properties;
        TEXT's height prompt sets it too, as AutoCAD's TEXTSIZE), times the sheet's factor on
        a scaled panel sheet, so it prints the same size at any scale."""
        return float(self.project.settings["text_height"]) * self.sheet().text_k()

    def set_text_height(self, v):
        self.project.settings["text_height"] = float(v) / self.sheet().text_k()

    def switch_to(self, cls):
        """A command handing over to another way of doing it (CIRCLE's 3P, 2P, TTR)."""
        self.cmd = None             # (the old one just stops: nothing of it to keep)
        self.run(cls)

    def cursor_point(self):
        return self.cursor

    def layer_visible(self, name):
        lay = self.project.layers.get(name)
        return lay is None or lay.visible

    def layer_locked(self, name):
        lay = self.project.layers.get(name)
        return lay is not None and lay.locked

    def undo(self):
        self.project.undo()

    def done(self, cmd):
        if self.cmd is cmd:
            self.cmd = None
            if cmd.repeatable:
                self.last_cmd = type(cmd)
                # (what it was started with: Insert repeats the same symbol)
                self.last_args = tuple(getattr(cmd, "repeat_args", ()))
            self.idle_prompt()
            self.commandChanged.emit()
            self.update()

    # ---- commands --------------------------------------------------------------------------
    def run(self, cls, *args):
        """Start a command (cancelling the one in progress)."""
        if self.cmd is not None:
            self.cancel()
        self._window = None
        self.osnap_once = None
        self.tracked, self.par_dirs, self.app_segs = [], [], []
        self.app_circles = []
        self.track_pts = []
        self.cmd = cls(self, *args)
        self.commandChanged.emit()
        self.messaged.emit(self.cmd.title.upper())
        self.cmd.start()
        self.update()
        return self.cmd

    def run_name(self, text):
        cls = C.lookup(text)
        if cls is None:
            return False
        self.run(cls)
        return True

    def cancel(self):
        if self.cmd is not None:
            cmd = self.cmd
            cmd.cancel()
            if self.cmd is cmd:         # a command that didn't end itself
                self.done(cmd)
            self.messaged.emit("*Cancel*")
        self._drag = None
        self._window = None
        self.picked_grips = set()
        self._preview = set()
        self.update()

    def enter(self):
        """Enter (or Space, or a right-click in a command): finish the step, or repeat the
        last command when idle."""
        if self.cmd is not None:
            self.cmd.enter()
        elif self.last_cmd is not None:
            self.run(self.last_cmd, *getattr(self, "last_args", ()))
        self.update()

    def input_text(self, text):
        """Something typed on the command line while a command runs. True when it was used."""
        cmd = self.cmd
        if cmd is None:
            return False
        raw = getattr(cmd, "wants_raw_text", lambda: False)()
        if raw:
            return cmd.text(text)
        if not text.strip():
            cmd.enter()
            return True
        if cmd.text(text):
            self.update()
            return True
        # a snap for the next point only (END, PER, TAN, NEA... NON): what the command didn't
        # take as its own option
        once = OS.TYPED.get(text.strip().upper())
        if once is not None and not cmd.selecting() and not cmd.picking:
            self.osnap_once = once
            self.message("Next point: %s" % ("no snap" if once == "none" else OS.NAMES[once]))
            self.update()
            return True
        p = C.parse_point(text, cmd.last)
        if p is not None and not cmd.selecting() and not cmd.picking:
            self.osnap_once = None              # (typed coordinates: no snap involved)
            self._typed_point(cmd, p)
            self.update()
            return True
        v = C.parse_number(text)
        if v is not None:
            if cmd.number(v):
                self.update()
                return True
            if cmd.base is not None and self.cursor is not None:
                # direct distance entry: that far toward the cursor
                # (toward the cursor as ortho or polar tracking aims it)
                aim = self.resolve(self.cursor)
                if G.dist(cmd.base, aim) > 1e-12:
                    self._typed_point(cmd, G.polar(cmd.base, v, G.angle_of(cmd.base, aim)))
                    self.update()
                    return True
        return False

    def _click_enters_typed(self, e):
        """A left click giving a point, or a right click (Enter), with something typed on the
        command line and not entered: that is entered, a distance toward the click (the owner,
        Dec 7 2026: "When trying to insert a linear dimension, I type in 0.5 and then click and
        the measurement goes away": the click took the point clicked and the 0.5 was lost).
        Not while text is typed for a prompt that takes it (TEXT), nor with Shift."""
        cmd = self.cmd
        if cmd is None or self.enter_typed is None or self._prompt[2] or \
                e.modifiers() & Qt.ShiftModifier:
            return False
        if e.button() == Qt.LeftButton:
            if cmd.picking or cmd.selecting():
                return False
        elif e.button() != Qt.RightButton:
            return False
        return self.enter_typed()

    def _typed_point(self, cmd, p):
        """A point typed: exactly there (the rail magnet doesn't pull it: a typed Move of
        part of a panel, every snap on, shifted it all by another distance when a footprint
        in it came over a DIN rail, the owner, 0.18.2: "one of my vfds disappeared")."""
        self._typing = True
        try:
            cmd.point(p)
        finally:
            self._typing = False

    # ---- sheets ----------------------------------------------------------------------------
    def show_sheet(self, sheet_id):
        if sheet_id == self.sheet_id:
            return
        if not getattr(self.cmd, "across_sheets", False):
            self.cancel()                # (Source/destination arrows goes on: its other end)
        self.sel = set()
        self._sel_cache = None
        self.sheet_id = sheet_id
        self.zoom("sheet")
        self.selectionChanged.emit()
        self.sheetChanged.emit()

    def renderer(self):
        s = self.sheet()
        r = self.renderers.get(s.id)
        if r is None or r.sheet is not s:
            r = self.renderers[s.id] = SheetRenderer(self.project, s, self.dark)
        r.set_dark(self.dark)
        return r

    def set_dark(self, dark):
        self.dark = bool(dark)
        self.update()

    def _project_changed(self):
        s = self.project.sheet_by_id(self.sheet_id)
        if s is None:
            self.sheet_id = self.project.sheets[0].id
            self.sheetChanged.emit()
        ents = self.sheet().entities
        gone = {i for i in self.sel if i not in ents}
        if gone:
            self.sel -= gone
            self.selectionChanged.emit()
        self._sel_cache = None
        self.update()

    # ---- transform -------------------------------------------------------------------------
    def transform(self):
        t = QTransform()
        t.translate(self.width() / 2, self.height() / 2)
        t.scale(self.scale, -self.scale)
        t.translate(-self.center[0], -self.center[1])
        return t

    def to_world(self, pos):
        x = (pos.x() - self.width() / 2) / self.scale + self.center[0]
        y = -(pos.y() - self.height() / 2) / self.scale + self.center[1]
        return (x, y)

    def to_screen(self, p):
        return QPointF((p[0] - self.center[0]) * self.scale + self.width() / 2,
                       -(p[1] - self.center[1]) * self.scale + self.height() / 2)

    def zoom(self, how):
        s = self.sheet()
        if how in ("sheet", "extents"):
            w, h = s.paper()
            bb = (0, 0, w, h)
            drawn = s.extents() if how == "extents" else None
            if drawn is not None:
                # everything drawn, and the sheet's border and title block when it's drawn on
                # the sheet (the owner, Dec 3 2026: the title block ran off past the right
                # panel; "Extents needs to show everything in the current displayable area");
                # a drawing opened away from the sheet, in its own coordinates, by itself
                on = drawn[0] <= w and drawn[2] >= 0 and drawn[1] <= h and drawn[3] >= 0
                bb = G.bbox_union(bb, drawn) if on else drawn
            bw, bh = max(bb[2] - bb[0], 1e-3), max(bb[3] - bb[1], 1e-3)
            vw, vh = max(self.width(), 100), max(self.height(), 100)
            self.scale = max(1e-9, min(vw / bw, vh / bh) * 0.94)   # (any size shown)
            self.center = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
            self._fit = how
        elif how == "in":
            self.zoom_at(1.5, None)
        elif how == "out":
            self.zoom_at(1 / 1.5, None)
        self.update()

    def zoom_to(self, box, least):
        """Centered on box (x0, y0, x1, y1), showing at least least (width, height) around
        it, or the box with room to spare when it is bigger (Trace goes to an object)."""
        bw = max((box[2] - box[0]) * 1.5, least[0], 1e-3)
        bh = max((box[3] - box[1]) * 1.5, least[1], 1e-3)
        vw, vh = max(self.width(), 100), max(self.height(), 100)
        lo, hi = self.zoom_limits()
        self.scale = min(max(min(vw / bw, vh / bh), lo), hi)
        self.center = ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)
        self._fit = None
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._fit is not None:
            self.zoom(self._fit)

    ZOOM_OUT_ROOM = 4.0     # how far past the whole sheet and drawing zooming out may go

    def zoom_limits(self):
        """(least, most) pixels per inch the wheel and Zoom in/out may reach: out until the
        sheet and everything drawn take a quarter of the view (a scaled sheet is 1/scale
        times its paper size: an ANSI B sheet at 1:24 is 408" x 264"; up to 0.15.6 the least
        was 2 pixels an inch, too close to show it), in to 50,000."""
        from . import scalefit
        s = self.sheet()
        w, h = s.paper()
        bb = (0.0, 0.0, w, h)
        box = scalefit.drawing_box(s)           # (kept per sheet version)
        if box is not None:
            bb = (min(bb[0], box[0]), min(bb[1], box[1]), max(bb[2], box[2]),
                  max(bb[3], box[3]))
        bw, bh = max(bb[2] - bb[0], 1e-3), max(bb[3] - bb[1], 1e-3)
        vw, vh = max(self.width(), 100), max(self.height(), 100)
        fit = min(vw / bw, vh / bh)
        return min(2.0, fit / self.ZOOM_OUT_ROOM), 50000.0

    def zoom_at(self, factor, pos):
        self._fit = None                # (the user's zoom: a resize keeps it)
        lo, hi = self.zoom_limits()
        new = min(max(self.scale * factor, lo), hi)
        # (never the other way: zoomed out past the limit by Zoom extents, a step out stays)
        if (factor < 1 and new > self.scale) or (factor > 1 and new < self.scale):
            new = self.scale
        if pos is None:
            self.scale = new
        else:
            before = self.to_world(pos)
            self.scale = new
            after = self.to_world(pos)
            self.center = (self.center[0] + before[0] - after[0],
                           self.center[1] + before[1] - after[1])
        self._moving()
        self.update()

    # ---- picking and snapping --------------------------------------------------------------
    def _near(self, p, px):
        r = px / self.scale
        return (p[0] - r, p[1] - r, p[0] + r, p[1] + r), r

    def pick_entity(self, p, only=None):
        """The visible, unlocked entity nearest p within the pickbox (only: of that class)."""
        rect, r = self._near(p, PICKBOX)
        best, bd = None, None
        ren = self.renderer()
        # (a text with fields is picked by what it shows, which can reach past what's typed)
        shown = dict((e.id, f) for e, f in ren.shown_near(rect)) if ren.field_ids else {}
        cands = self.sheet().query(rect)
        if shown:
            ids = {e.id for e in cands}
            cands = list(cands) + [self.sheet().entities[i] for i in shown if i not in ids]
        for e in cands:
            if not self.layer_visible(e.layer) or self.layer_locked(e.layer):
                continue
            if only is not None and not isinstance(e, only):
                continue
            # (a block: only its pieces that reach the pickbox can be within it; measuring
            # every piece of a big footprint on every mouse move made hovering lag)
            if isinstance(e, M.Insert):
                parts = _local_parts(e, rect)
                if not parts:
                    continue
                d = min(w.distance(p) for w in parts)
            else:
                d = (shown.get(e.id) or ren.shown(e)).distance(p)
            if d <= r and (bd is None or d < bd):
                best, bd = e, d
        return best

    def snap_modes(self):
        """The snaps in use for the next point: a typed one, else the ticked ones (when
        Object snap, F3, is on), else none."""
        if self.osnap_once is not None:
            return set() if self.osnap_once == "none" else {self.osnap_once}
        modes = set(self.osnap_modes) if self.osnap_on else set()
        if self._wiring():
            # drawing a wire or bus: pins and wire ends always pull the point onto them, even
            # with Object snap off, and a symbol's insertion point (its middle, not a pin) never
            # does (the owner, 0.16: a wire ending a hair off a pin looks joined and isn't)
            modes = (modes - {"insert"}) | {"node", "end"}
        return modes

    def _pin_inside(self, p):
        """The nearest pin of a placed symbol whose drawing p is on (inside its box), or
        None."""
        from .wires import body_box
        best = None
        for e in self.snap_query((p[0], p[1], p[0], p[1])):
            if not isinstance(e, M.Insert) or e.defn is None or e.defn.kind != "symbol" or \
                    not e.defn.pins or not self.layer_visible(e.layer):
                continue
            bb = body_box(e)
            if bb is None or not (bb[0] < p[0] < bb[2] and bb[1] < p[1] < bb[3]):
                continue
            for _n, q in e.pin_points():
                d = G.dist(p, q)
                if best is None or d < best[0]:
                    best = (d, q)
        return best[1] if best else None

    def _wiring(self):
        return bool(getattr(self.cmd, "wire_snaps", False))

    def _frame_index(self):
        """(entities by id, SpatialIndex) of the sheet's border, zone strips and filled-in
        title block, so snaps reach them as they reach the drawing (they are drawn apart from
        it and are not the sheet's entities: never picked or selected). Kept until the frame
        changes; ids are negative so they never meet a sheet entity's."""
        from .sheetframe import frame_entities, frame_sig
        p, s = self.project, self.sheet()
        key = (id(s), s.size, s.rotation, s.scale, s.scale_name, s.reserve, s.cols, s.rows,
               s.col_start, s.row_start, s.title, p.sheet_number(s), len(p.sheets),
               tuple(sorted(p.fields.items())), p.title_block.version,
               s is p.title_block, frame_sig(p, s))
        got = getattr(self, "_frame_snap", None)
        if got is not None and got[0] == key:
            return got[1], got[2]
        ents, index = {}, M.SpatialIndex()
        for i, e in enumerate(frame_entities(p, s), 1):
            e.id = -i
            ents[e.id] = e
            index.add(e)
        self._frame_snap = (key, ents, index)
        return ents, index

    def _outside_snaps(self, rect):
        """[(kind, point, entity)] of the snap points in rect that lie outside their own
        entity's box, which the sheet's index finds entities by: an arc's center (fewer than a
        half circle) and a block's insertion point off its drawing and pins (a block drawn
        away from its base point: the battery, 0.31, seed 549, step 285, no insert snap on
        a symbol's base point). Found by the point: cells of an inch, kept until the sheet
        changes."""
        s = self.sheet()
        got = getattr(self, "_outside_cells", None)
        if got is None or got[0] != (s.uid, s.version):
            cells = {}
            for e in s.entities.values():
                if isinstance(e, M.Arc):
                    kind, c = "center", e.center
                elif isinstance(e, M.Insert):
                    kind, c = "insert", e.pos
                else:
                    continue
                b = e.bbox()
                if not (b[0] <= c[0] <= b[2] and b[1] <= c[1] <= b[3]):
                    cells.setdefault((math.floor(c[0]), math.floor(c[1])), []).append(
                        (kind, c, e))
            got = self._outside_cells = ((s.uid, s.version), cells)
        cells = got[1]
        if not cells:
            return []
        x0, y0, x1, y1 = rect
        out = []
        for i in range(math.floor(x0), math.floor(x1) + 1):
            for j in range(math.floor(y0), math.floor(y1) + 1):
                for kind, c, e in cells.get((i, j), ()):
                    if x0 <= c[0] <= x1 and y0 <= c[1] <= y1:
                        out.append((kind, c, e))
        return out

    def snap_query(self, rect):
        """What snapping looks at in rect: the sheet's entities, then its frame's, then what
        the command has drawn so far (a dashed polygon's own corners and sides, the owner,
        0.36.13: "it doesn't snap to itself or do apparent intersections")."""
        out = self.sheet().query(rect)
        ents, index = self._frame_index()
        out = out + [ents[i] for i in index.query(rect)]
        if self.cmd is not None:
            for e in self.cmd.drawn():
                b = e.bbox()
                if b[0] <= rect[2] and rect[0] <= b[2] and b[1] <= rect[3] and rect[1] <= b[3]:
                    out.append(e)
        return out

    def object_snap(self, p, modes=None):
        """(kind, point) of the best snap within the aperture, or None."""
        modes = self.snap_modes() if modes is None else modes
        if not modes:
            return None
        rect, r = self._near(p, APERTURE)
        cands = [e for e in self.snap_query(rect) if self.layer_visible(e.layer)]
        best = None

        def offer(kind, q, frm=None, inner=0):
            nonlocal best
            d = G.dist(p, q)
            if d <= r:
                key = (OS.rank(kind, d, r), inner, d)
                if best is None or key < best[0]:
                    best = (key, kind, q, frm)
        for e in cands:
            for kind, q in e.snap_points():
                if kind in modes:
                    offer(kind, q)
            if isinstance(e, M.Insert) and not self._wiring():
                # a block's own drawing snaps too (a footprint's corners, ends and middles,
                # as in AutoCAD), after its pins and other objects' points of the same kind,
                # so a wire still lands on a pin
                for w in _local_parts(e, rect):
                    for kind, q in w.snap_points():
                        if kind in modes:
                            offer(kind, q, inner=1)
        if "center" in modes or "insert" in modes:
            # (arcs on the sheet whose center, and blocks whose insertion point, is outside
            # their box: the index finds them by their box only)
            for kind, c, e in self._outside_snaps(rect):
                if kind in modes and self.layer_visible(e.layer):
                    offer(kind, c)
        # what lies under the aperture, piece by piece: a block (a footprint made from a
        # maker's drawing: thousands of lines) gives only its own lines that come near, not all
        # of them (every piece of every block nearby against every other, on every mouse move,
        # froze the program for seconds)
        near, owner = [], []
        for e in cands:
            parts = _local_parts(e, rect)
            if isinstance(e, M.Run):
                # (a rail's or duct's centerline: Nearest and Perpendicular along it, to
                # center something on it)
                parts = parts + [e.centerline()]
            for part in parts:
                if part.distance(p) <= r:
                    near.append(part)
                    # (a duct's, rail's or dimension's own lines don't cross each other for
                    # Intersection: a duct's slots meet its edges every quarter inch)
                    owner.append(e.id if isinstance(e, M.Composite) else None)
            if len(near) >= 40:
                break
        near = near[:40]
        if "int" in modes:
            for i in range(len(near)):
                for j in range(i + 1, len(near)):
                    if owner[i] is not None and owner[i] == owner[j]:
                        continue
                    for q in entity_intersections(near[i], near[j]):
                        offer("int", q)
        base = self.cmd.base if self.cmd is not None else None
        for e in near:
            if "near" in modes:
                q = OS.nearest(e, p)
                if q is not None:
                    offer("near", q)
            if base is not None and "perp" in modes:
                for q in OS.perpendicular(e, base, p)[:1]:
                    offer("perp", q)
            if base is not None and "tan" in modes:
                for q in OS.tangent(e, base, p)[:1]:
                    offer("tan", q)
        # tracking (AutoCAD's): along an acquired end's extension, parallel to an acquired
        # line from the last point, where nearby lines would meet if extended
        if "ext" in modes:
            for q, q0 in OS.extension(self.tracked, p, r):
                offer("ext", q, q0)
            for q, q0, inner in OS.alignment(self.track_pts, base, p, r):
                offer("ext", q, q0, inner)
            # (where a tracking line crosses a line, a wire, a circle: before a point
            # anywhere along it; against the pieces that come within the aperture only, not
            # every piece of every block near: a maker's drive footprints made it 190 ms a
            # mouse move with every snap on, the owner, 0.18.2: "it was very laggy")
            for q, q0 in OS.track_crossings(self.tracked, self.track_pts, near, p, r):
                offer("ext", q, q0, -1)
        if base is not None and "par" in modes:
            for q in OS.parallel(base, self.par_dirs, p, r):
                offer("par", q, base)
        if "app" in modes and (len(self.app_segs) >= 2 or self.app_circles or
                               (self.ortho_ray is not None and self.app_segs)):
            for q in OS.apparent(self.app_segs, p, r, self.app_circles, self.ortho_ray):
                offer("app", q)
        if best is None:
            self.snap_from = None
            return None
        self.snap_from = best[3]
        return (best[1], best[2])

    def _acquire(self):
        """Hovering acquires what tracking follows (as AutoCAD's): the point under any
        object snap (for Extension: in line with it), the ends under an Endpoint snap (their
        extensions), the line under the cursor (for Parallel)."""
        modes = self.snap_modes()
        if "ext" in modes and self.snap is not None and \
                self.snap[0] in ACQUIRED:
            # (a wire's end, a pin...: what is in line with it snaps, across and up or down)
            q0 = self.snap[1]
            if not any(G.dist(q0, t) < 1e-9 for t in self.track_pts):
                self.track_pts = (self.track_pts + [q0])[-6:]
        if "ext" in modes and self.snap is not None and self.snap[0] in ("end", "int"):
            q = self.snap[1]
            tol = 1e-6
            for e in self.snap_query((q[0] - tol, q[1] - tol, q[0] + tol, q[1] + tol)):
                for end, u in OS.ends_at(e, q, 1e-6):
                    if not any(G.dist(end, t[0]) < 1e-9 and abs(u[0] - t[1][0]) < 1e-9 and
                               abs(u[1] - t[1][1]) < 1e-9 for t in self.tracked):
                        self.tracked = (self.tracked + [(end, u)])[-6:]
        if ("par" in modes or "app" in modes) and self.cursor is not None:
            rect, r = self._near(self.cursor, APERTURE)
            for e in self.snap_query(rect):
                if "app" in modes:
                    for c, rad in OS.rounds(e):
                        if abs(G.dist(self.cursor, c) - rad) <= r and \
                                (c, rad) not in self.app_circles:
                            self.app_circles = (self.app_circles + [(c, rad)])[-3:]
                            return
                for a, b in OS.segments(e):
                    if G.dist_to_segment(self.cursor, a, b) > r:
                        continue
                    L = G.dist(a, b)
                    if L < 1e-12:
                        continue
                    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                    if "par" in modes and not any(abs(u[0] * t[1] - u[1] * t[0]) < 1e-9
                                                  for t in self.par_dirs):
                        self.par_dirs = (self.par_dirs + [u])[-3:]
                    if "app" in modes and (a, b) not in self.app_segs:
                        self.app_segs = (self.app_segs + [(a, b)])[-4:]
                    return

    @staticmethod
    def _ortho(base, p):
        if abs(p[0] - base[0]) >= abs(p[1] - base[1]):
            return (p[0], base[1])
        return (base[0], p[1])

    def polar_angles(self):
        """Every angle polar tracking locks onto, degrees in [0, 360)."""
        inc = self.polar_inc
        out = set()
        if inc > 0:
            k = 0
            while k * inc < 360 - 1e-9:
                out.add(round(k * inc, 6))
                k += 1
        for a in self.polar_extra:
            out.add(round(float(a) % 360.0, 6))
        return sorted(out)

    def _polar_lock(self, base, p):
        """(point, angle, distance) when p is near a polar ray from base, else None."""
        d = G.dist(base, p)
        if d * self.scale < 4:
            return None
        ang = G.angle_of(base, p)
        best = None
        for a in self.polar_angles():
            diff = abs((ang - a + 180.0) % 360.0 - 180.0)
            off = d * math.sin(math.radians(min(diff, 90.0)))      # distance from the ray
            if diff < 90 and off * self.scale <= APERTURE and (best is None or off < best[0]):
                best = (off, a)
        if best is None:
            return None
        a = best[1]
        along = d * math.cos(math.radians(abs((ang - a + 180.0) % 360.0 - 180.0)))
        if self.snap_on:
            k = self.snap_spacing
            along = max(k, round(along / k) * k)
        return G.polar(base, along, a), a, along

    def resolve(self, p):
        """The point a click at p gives: object snap, else polar tracking or ortho, else grid
        snap."""
        self.snap = None
        self.polar = None
        cmd = self.cmd
        wants_point = cmd is not None and not cmd.selecting() and not cmd.picking
        if not wants_point:
            return p
        # with Ortho, the crosshair shows the point on the Ortho line, not the mouse: the
        # snaps are looked for around it (around the mouse, one far off the line, by the
        # hidden mouse, pulled the line to it: "far away from where my cursor is")
        # (a point a command measures, a dimension's two ends say, goes where the snap is:
        # Ortho and Polar don't bend it)
        free = getattr(cmd, "free_point", False)
        probe = p
        self.ortho_ray = None
        if self.ortho_on and cmd.base is not None and not free:
            probe = self._ortho(cmd.base, p)
            b = cmd.base
            self.ortho_ray = (b, (b[0] + 1.0, b[1]) if probe[1] == b[1] else (b[0], b[1] + 1.0))
        # (a dimension's points: an object's point near the mouse first, even off the Ortho
        # line; then Ortho and Polar, as for any point)
        s = self.object_snap(p) if getattr(cmd, "snap_at_mouse", False) else None
        if s is None:
            s = self.object_snap(probe)
        self.ortho_ray = None
        if s is not None:
            self.snap = s
            return s[1]
        if self._wiring():
            # (a wire or bus clicked on a symbol's drawing: its nearest pin, where a wire
            # joins it, the owner, 0.17.1: "connect to the nearest ... points on the device")
            q = self._pin_inside(probe)
            if q is not None:
                self.snap = ("node", q)
                return q
        if free:
            if self.snap_on:
                k = self.snap_spacing
                return (round(p[0] / k) * k, round(p[1] / k) * k)
            return p
        if self.polar_on and not self.ortho_on and cmd.base is not None:
            lock = self._polar_lock(cmd.base, p)
            if lock is not None:
                self.polar = (lock[1], lock[2])
                return lock[0]
        q = p
        if self.snap_on:
            k = self.snap_spacing
            q = (round(q[0] / k) * k, round(q[1] / k) * k)
        if self.ortho_on and cmd.base is not None:
            q = self._ortho(cmd.base, q)
            if self.snap_on:
                # keep the free coordinate on the snap grid too
                k = self.snap_spacing
                if q[1] == cmd.base[1]:
                    q = (round(p[0] / k) * k, q[1])
                else:
                    q = (q[0], round(p[1] / k) * k)
        return q

    def grip_at(self, pos):
        """(entity, grip index) under the screen point, among the selected objects."""
        if not self.sel or len(self.sel) > GRIP_LIMIT:
            return None
        ents = self.sheet().entities
        half = GRIP / 2 + 2
        for i in self.sel:
            e = ents.get(i)
            if e is None or self.layer_locked(e.layer):
                continue
            for k, g in enumerate(e.grips()):
                q = self.to_screen(g)
                if abs(q.x() - pos.x()) <= half and abs(q.y() - pos.y()) <= half:
                    return e, k
        return None

    # ---- selection -------------------------------------------------------------------------
    def _window_ids(self, end, limit=None):
        """Ids the window (or lasso) would select with the cursor at end; None when more than
        limit objects would have to be checked (the preview then waits for the click)."""
        w = self._window
        lasso = w["lasso"]
        if lasso is not None and len(lasso) >= 3 and w.get("bent"):
            poly = G.PolygonIndex(lasso + [end])
            rect = poly.box
            crossing = w["crossing"]
        else:
            # (a quick drag gives a few points nearly on a line: a lasso with nothing inside
            # it selected nothing; it is the window from where it started to where it ends)
            poly = None
            start = w["start"]
            rect = (min(start[0], end[0]), min(start[1], end[1]),
                    max(start[0], end[0]), max(start[1], end[1]))
            crossing = end[0] < start[0]        # right to left: crossing, as in AutoCAD
        cands = self.sheet().query(rect)
        if limit is not None and len(cands) > limit:
            return None
        ren = self.renderer()
        # (a text with fields is selected by what it shows)
        shown = dict((e.id, f) for e, f in ren.shown_near(rect)) if ren.field_ids else {}
        if ren.field_ids:
            # (and one the index found by what's typed, whose filled-in box is off the window:
            # by what it shows too; the sweep, 0.33, seed 7210: "{Sheets}" showing "5" was
            # caught by a crossing that reached only past the 5)
            ids = {e.id for e in cands}
            cands = [shown.get(e.id) or ren.shown(e) for e in cands] + [
                f for i, f in shown.items() if i not in ids]
        found = set()
        for e in cands:
            if not self.layer_visible(e.layer) or self.layer_locked(e.layer):
                continue
            if poly is None:
                # (inside first: a box test, where crosses walks every piece)
                hit = (e.inside(rect) or e.crosses(rect)) if crossing else e.inside(rect)
            elif crossing:
                hit = poly.touches(self._drag_outline(e), e.bbox())
            else:
                box = e.bbox()
                hit = G.bbox_inside(box, rect) and poly.holds(self._drag_outline(e), box)
            if hit:
                found.add(e.id)
        return found

    def _update_preview(self):
        """What the window or lasso would select, worked out again for the cursor where it is:
        at once when that is quick; when it took a while (a lasso over a big imported panel),
        a moment later, so the lasso keeps up with the mouse and the lit preview follows."""
        w = self._window
        if w is None or self.cursor is None:
            return
        now = time.perf_counter()
        if now < w.get("quiet_until", 0.0):
            if not w.get("pending"):
                w["pending"] = True
                QTimer.singleShot(max(1, int((w["quiet_until"] - now) * 1000)),
                                  self._preview_due)
            return
        ids = self._window_ids(self.cursor, limit=PREVIEW_LIMIT)
        self._preview = self.grouped(ids) if ids is not None else set()
        took = time.perf_counter() - now
        if took > 0.02:
            w["quiet_until"] = time.perf_counter() + min(took * 1.5, 0.25)

    def _preview_due(self):
        w = self._window
        if w is None:
            return
        w["pending"] = False
        w["quiet_until"] = 0.0
        self._update_preview()
        self.update()

    def _drag_outline(self, e):
        """An entity's outline, kept while a lasso is dragged (nothing changes meanwhile; a
        block's outline is all its pieces')."""
        cache = self._window.setdefault("outlines", {})
        got = cache.get(e.id)
        if got is None or got[0] is not e:
            got = cache[e.id] = (e, e.outline())
        return got[1]

    def _start_drag_window(self, w, start_px, pos):
        """A press dragged on: a window or lasso from where it was pressed (to the right a
        window, to the left a crossing); a pick made by the press undone. Pressed in an empty
        spot it is a lasso at once, however straight the drag (the owner, Dec 9 2026: no wait
        for it to bend); pressed on an object, a window until it bends (_bends)."""
        w["lasso"] = [w["start"]]
        w["crossing"] = pos.x() < start_px.x()
        if w.get("picked"):
            w["picked"] = False
            self.set_selection(w["before"])
        else:
            w["bent"] = True

    def _finish_window(self, end, shift=False):
        """The window or lasso done: what it caught is added to the selection, or, with
        Shift (held when it started or when it ends), taken out of it (as AutoCAD's)."""
        found = self.grouped(self._window_ids(end))
        remove = shift or self._window.get("remove", False)
        self._window = None
        self._preview = set()
        self.set_selection(self.sel - found if remove else self.sel | found)

    def _drag_delta(self, d, p, copy=None):
        """How far a dragged selection goes: from where it was grabbed to p, on the snap grid
        and straight across or up and down with Ortho, as a Move would."""
        s = d["start"]
        dx, dy = p[0] - s[0], p[1] - s[1]
        if self.ortho_on:
            if abs(dx) >= abs(dy):
                dy = 0.0
            else:
                dx = 0.0
        if self.snap_on:
            k = self.snap_spacing
            dx, dy = round(dx / k) * k, round(dy / k) * k
        if copy is None:                # (the preview: Ctrl held now makes a copy)
            copy = bool(QGuiApplication.keyboardModifiers() & Qt.ControlModifier)
        return self.rail_magnet(d["ents"], dx, dy, copy)

    RAIL_PIXELS = 10        # how near (on the screen) a footprint locks onto a rail or neighbor

    def rail_magnet(self, ents, dx, dy, copy=False):
        """(dx, dy) for objects shifted by (dx, dy): a footprint among them whose rail point
        comes over a DIN rail locks onto its centerline, and butts against a footprint on the
        rail whose end is near (railsnap.magnet). With the object snaps off (F3), as given.
        What it did is kept for the marker (_paint_rail)."""
        self._rail_hit = None
        if not self.osnap_on or self.snap is not None or self._typing:
            # (a point snapped to, as an intersection on a duct's edge, is where it goes: the
            # owner, 0.18, copying a footprint at a duct's intersection, "the grabbed location
            # changes on the new device")
            return dx, dy
        dx, dy, hit = railsnap.magnet(self.sheet(), ents, dx, dy,
                                      self.RAIL_PIXELS / max(self.scale, 1e-9), copy)
        self._rail_hit = hit
        return dx, dy

    def cursor_hint(self):
        """What a click here would do, shown on the cursor: "grip" (stretch), "move" (a
        selected object: drag it), "pick" (an object to select) or None."""
        if self._drag is not None:
            return "move"
        if self._window is not None or self.cursor is None:
            return None
        if self.cmd is None and self._hot_grip is not None:
            return "grip"
        h = self._hover
        if h is None or h.id not in self.sheet().entities:
            return None
        if self.cmd is None and h.id in self.sel:
            return "move"
        return "pick"

    def select_all(self):
        ids = {e.id for e in self.sheet().entities.values()
               if self.layer_visible(e.layer) and not self.layer_locked(e.layer)}
        self.set_selection(ids)

    # ---- mouse -----------------------------------------------------------------------------
    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._pan is not None:
            start, c0 = self._pan
            self.center = (c0[0] - (pos.x() - start.x()) / self.scale,
                           c0[1] + (pos.y() - start.y()) / self.scale)
            self._moving()
            self.update()
            return
        self.cursor = self.to_world(pos)
        pt = self.resolve(self.cursor)
        if self.cmd is not None and not self.cmd.selecting() and not self.cmd.picking:
            self._acquire()
        d = self._drag
        if d is not None and e.buttons() & Qt.LeftButton:
            if not d["moved"] and G.dist(self.to_screen(d["start"]).toTuple(),
                                         pos.toTuple()) > 5:
                d["moved"] = True
            self.cursorMoved.emit(self.cursor[0], self.cursor[1],
                                  self.project.zone_text(self.sheet(), *self.cursor))
            self.update()
            return
        w = self._window
        if w is not None:
            if w["pressed"] and e.buttons() & Qt.LeftButton:
                start_px = self.to_screen(w["start"])
                if w["lasso"] is None:
                    if G.dist(start_px.toTuple(), pos.toTuple()) > 5:
                        # held down and dragged: a lasso, as in AutoCAD (dragged to the
                        # right: window lasso; to the left: crossing lasso)
                        self._start_drag_window(w, start_px, pos)
                else:
                    last = self.to_screen(w["lasso"][-1])
                    if G.dist(last.toTuple(), pos.toTuple()) > 4:
                        w["lasso"].append(self.cursor)
                    if not w.get("bent"):
                        w["bent"] = _bends([self.to_screen(q).toTuple() for q in w["lasso"]],
                                           start_px.toTuple(), pos.toTuple())
            self._update_preview()
        if self.cmd is None or self.cmd.selecting() or self.cmd.picking:
            # (a command picking one kind of object lights only what it would take: Pick
            # device, a device and not the wire across it)
            only = getattr(self.cmd, "hover_only", None) if self.cmd is not None else None
            self._hover = self.pick_entity(self.cursor, only) if self._window is None else None
            ok = getattr(self.cmd, "hover_ok", None) if self.cmd is not None else None
            if ok is not None and self._hover is not None and not ok(self._hover):
                self._hover = None
            self._hot_grip = self.grip_at(pos) if self.cmd is None else None
            # (a command picking objects may light only the part a click would act on: Trim,
            # the piece it would cut away)
            parts = getattr(self.cmd, "hover_parts", None) if self.cmd is not None and \
                self.cmd.picking else None
            self._hover_parts = parts(self._hover, self.cursor) \
                if parts is not None and self._hover is not None else None
        else:
            self._hover = None
            self._hover_parts = None
        zone = self.project.zone_text(self.sheet(), pt[0], pt[1])
        self.cursorMoved.emit(pt[0], pt[1], zone)
        self.update()

    def mousePressEvent(self, e):
        pos = e.position()
        self.setFocus()
        if e.button() == Qt.MiddleButton:
            self._fit = None
            self._pan = (pos, self.center)
            self.setCursor(Qt.ClosedHandCursor)
            return
        p = self.to_world(pos)
        self.cursor = p
        if self._click_enters_typed(e):
            self.update()
            return
        if e.button() == Qt.RightButton:
            if self.cmd is not None and e.modifiers() & Qt.ShiftModifier:
                self._snap_menu(e.globalPosition().toPoint())      # (AutoCAD's Shift+right)
            elif self.cmd is not None and getattr(self.cmd, "right_menu", False):
                self._command_menu(e.globalPosition().toPoint())
            elif self.cmd is not None:
                self.enter()
            else:
                self.contextMenuWanted.emit(e.globalPosition().toPoint())
            return
        if e.button() != Qt.LeftButton:
            return
        cmd = self.cmd
        if cmd is not None and cmd.picking:
            cmd.pick(p)
            self.update()
            return
        if cmd is not None and not cmd.selecting():
            q = self.resolve(p)
            self.osnap_once = None              # (a typed snap is for one point)
            cmd.point(q)
            self.update()
            return
        # idle, or a command selecting objects
        if cmd is not None and self._window is None and cmd.select_click(p):
            self.update()
            return
        if self._window is not None:
            # (the second click of a click-click window)
            self._finish_window(p, bool(e.modifiers() & Qt.ShiftModifier))
            return
        if cmd is None:
            g = self.grip_at(pos)
            if g is not None:
                key = (g[0].id, g[1])
                if e.modifiers() & Qt.ShiftModifier:
                    # (Shift: picks the grip, or puts it back; picked ones move together)
                    self.picked_grips ^= {key}
                    self.update()
                    return
                ents = self.sheet().entities
                others = [(ents[i], k) for i, k in self.picked_grips
                          if i in ents and key in self.picked_grips]
                self.picked_grips = set()
                self.run(C.GripCmd, g[0], g[1], others)
                return
        ent = self.pick_entity(p)
        before = set(self.sel)
        if ent is not None:
            if cmd is None and ent.id in self.sel and not e.modifiers() & Qt.ShiftModifier:
                ents = self.sheet().entities
                self._drag = {"start": p, "moved": False,
                              "ents": [ents[i] for i in self.sel if i in ents]}
                return
            got = self.grouped({ent.id})
            if e.modifiers() & Qt.ShiftModifier:
                self.set_selection(self.sel - got)
            else:
                self.set_selection(self.sel | got)
        # (a press on an object picks it; dragged on from it, it is a window or lasso after
        # all, and the pick is undone: people start a window wherever the hand lands, on a
        # wire as often as not; the owner, 0.21.2: "if I move my mouse too quickly, the
        # rectangular lassos don't register")
        self._window = {"start": p, "pressed": True, "lasso": None, "crossing": None,
                        "remove": bool(e.modifiers() & Qt.ShiftModifier),
                        "picked": ent is not None, "before": before}
        self._preview = set()
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MiddleButton and self._pan is not None:
            self._pan = None
            self.setCursor(Qt.BlankCursor)
            return
        d = self._drag
        if e.button() == Qt.LeftButton and d is not None:
            self._drag = None
            if d["moved"]:
                copy = bool(e.modifiers() & Qt.ControlModifier)
                dx, dy = self._drag_delta(d, self.to_world(e.position()), copy)
                if abs(dx) > 1e-12 or abs(dy) > 1e-12:
                    sheet = self.sheet()
                    try:
                        with self.edit("Copy" if copy else "Move") as ed:
                            new = set()
                            moved = [ent.moved(dx, dy) for ent in d["ents"]]
                            if copy:
                                from .tags import retag_copies
                                from . import udts
                                found = udts.copied(sheet, [ent.id for ent in d["ents"]])
                                made = {}
                                for ent, c in zip(d["ents"], retag_copies(self.project, sheet,
                                                                          moved)):
                                    c.id = None
                                    made[ent.id] = ed.add(sheet, c)
                                    new.add(made[ent.id].id)
                                # (a copied wire across a pin: refused, as Copy refuses it)
                                hit = C.copies_cross(sheet, list(made.values()))
                                if hit:
                                    raise C._CrossesPin(hit)
                                # (one on top of another wire: refused too, Dec 10 2026)
                                hit = C.copies_along(sheet, list(made.values()), ed)
                                if hit:
                                    raise C._LiesAlong(hit)
                                # (a placed UDT copied whole: one of its own, 0.30)
                                udts.adopt_copies(ed, self.project, sheet, found, made)
                            else:
                                # (a moved wire run across a pin: refused, as Move refuses
                                # it; the owner, Dec 9 2026)
                                olds = {ent.id: ent for ent in d["ents"]
                                        if isinstance(ent, M.Wire)}
                                was = C.pins_met(sheet, olds)
                                own = C.own_wires(sheet, d["ents"])
                                for c in moved:
                                    ed.change(sheet, c)
                                    new.add(c.id)
                                # (a symbol dropped on another wire: off its old one, that
                                # joined back up, and the new one cut, as Move does)
                                C.detach_moved(self, ed, sheet,
                                               {ent.id: ent for ent in d["ents"]}, moved, own)
                                C._cut_under(self, ed, sheet, moved, own)
                                hit = C._pins_crossed(sheet, olds, was)
                                if hit:
                                    raise C._CrossesPin(hit[0])
                    except C._CrossesPin as why:
                        if copy:
                            C.say_crossed(self, why.args[0], "drop the copy elsewhere", "Copied")
                        else:
                            C.say_crossed(self, why.args[0], "drop it elsewhere, or to one "
                                          "side of the pin")
                        self.update()
                        return
                    except C._LiesAlong as why:
                        C.say_along(self, why.args[0], "drop the copy elsewhere")
                        self.update()
                        return
                    self.set_selection(new)
                    self.messaged.emit("%s %d object(s)" % ("Copied" if copy else "Moved",
                                                            len(new)))
            self.update()
            return
        w = self._window
        if e.button() == Qt.LeftButton and w is not None and w["pressed"]:
            pos = e.position()
            start_px = self.to_screen(w["start"])
            if w["lasso"] is None and G.dist(start_px.toTuple(), pos.toTuple()) > 5:
                # (let go away from where it was pressed with no move between, as a quick
                # flick of the mouse can be: a dragged window, not a click)
                self._start_drag_window(w, start_px, pos)
            if w["lasso"] is not None:
                self._finish_window(self.to_world(pos), bool(e.modifiers() & Qt.ShiftModifier))
            elif w.get("picked"):
                self._window = None         # a click on an object: picked, as it was
                self._preview = set()
                self.update()
            else:
                w["pressed"] = False        # a click: the window follows until the next click

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self.zoom("extents")
            return
        if e.button() == Qt.LeftButton and self.cmd is None:
            p = self.to_world(e.position())
            ent = self.pick_entity(p)
            if isinstance(ent, (M.Text, M.Leader, M.MText, M.DashBox, M.Ladder)):
                self._window = None
                self.editTextRequested.emit(ent)
                return
            if isinstance(ent, (M.Insert, M.Run)):
                self._window = None
                self.attributesRequested.emit(ent)
                return
            if isinstance(ent, (M.Callout, M.Detail)):
                self._window = None
                self.detailPartnerRequested.emit(ent)
                return
            if isinstance(ent, M.Wire):
                self._window = None
                self.wireNumberRequested.emit(ent)
                return
            if ent is None and self.sheet() is not self.project.title_block:
                from .sheetframe import title_block_rect
                r = title_block_rect(self.project, self.sheet())
                if r is not None and r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]:
                    self._window = None
                    self.titleBlockDoubleClicked.emit()
                    return
        self.mousePressEvent(e)

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120.0
        if steps:
            self.zoom_at(1.2 ** steps, e.position())

    def leaveEvent(self, e):
        self.cursor = None
        self.update()

    # ---- keys ------------------------------------------------------------------------------
    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Control and self._drag is not None:
            self.update()                   # the copy + goes
        super().keyReleaseEvent(e)

    def escape(self):
        """Esc: the command (or a window being dragged) cancelled, else nothing selected."""
        if self.cmd is not None or self._window is not None:
            self.cancel()
        else:
            self.set_selection(set())

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Control and self._drag is not None:
            self.update()                   # the copy + shows
            return
        if k == Qt.Key_Escape:
            self.escape()
            return
        typing = self._prompt[2]
        text = e.text()
        mods = e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)
        if text and text.isprintable() and not mods and (text != " " or typing):
            self.typed.emit(e)
            return
        if k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.enter()
            return
        if k == Qt.Key_Delete and self.cmd is None and self.sel:
            self.run(C.EraseCmd)
            return
        arrows = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, 1),
                  Qt.Key_Down: (0, -1)}
        if k in arrows and e.modifiers() & Qt.ControlModifier and self.cmd is None \
                and self.sel:
            fine = bool(e.modifiers() & Qt.ShiftModifier)
            ux, uy = arrows[k]
            step = self.snap_spacing / (10.0 if fine else 1.0)
            self.nudge(ux * step, uy * step)
            return
        super().keyPressEvent(e)

    def nudge(self, dx, dy):
        """Ctrl+arrow: the selection moved one snap step (Ctrl+Shift+arrow: a tenth of one),
        as a Move would (one undoable step; wires stay on the pins they land on). Objects on
        locked layers stay."""
        sheet = self.sheet()
        ents = [sheet.entities[i] for i in self.sel if i in sheet.entities and
                not self.layer_locked(sheet.entities[i].layer)]
        if not ents:
            return 0
        olds = {e.id: e for e in ents if isinstance(e, M.Wire)}
        was = C.pins_met(sheet, olds)
        try:
            with self.edit("Move") as ed:
                for ent in ents:
                    ed.change(sheet, ent.moved(dx, dy))
                hit = C._pins_crossed(sheet, olds, was)
                if hit:
                    raise C._CrossesPin(hit[0])
        except C._CrossesPin as why:
            # (refused as Move refuses it: a wire's run left through a pin joins it)
            C.say_crossed(self, why.args[0], "nudge it on past the pin, or to one side")
            return 0
        self.messaged.emit("Moved %d object(s) %s" % (len(ents), _step_text(dx, dy)))
        self.update()
        return len(ents)

    # ---- painting --------------------------------------------------------------------------
    def _drawing_key(self):
        """What the picture of the drawing depends on: the view (size, zoom, pan, colors,
        grid) and the drawing (the project's changes, the sheet, the title block, the
        layers). The same key: the same picture."""
        s = self.sheet()
        p = self.project
        return (self.width(), self.height(), self.devicePixelRatioF(), self.scale,
                self.center, self.dark, self.grid_on, self.grid_spacing, s.uid, s.version,
                p.revision, p.title_block.version,
                tuple((n, l.color, l.visible, l.linetype) for n, l in p.layers.items()))

    SETTLE = 0.10           # seconds without a pan or zoom step before the sharp redraw
    MARGIN = 0.5            # the wide picture: this much of the view more on every side
    WIDEN = 0.4             # seconds the view stays still before the wide picture is drawn
    FAST_ZOOM = 4.0         # past this much zoom from the last sharp picture, redraw at once
    FAST_PAN = 0.6          # ...or past this much of the view panned

    def _moving(self):
        """A pan or zoom step just happened: show the last picture moved until it stops."""
        self._moving_until = time.perf_counter() + self.SETTLE
        self._settle.start()

    def _shown_key(self):
        """What the last sharp picture shows besides the view's zoom and position: the same
        key means it can be shown moved and scaled."""
        k = self._drawing_key()
        return k[:3] + k[5:] + (frozenset(self.sel), frozenset(self._preview))

    def _moved(self, k0, c0, room_x=0.0, room_y=0.0):
        """The transform from a picture of the view at zoom k0 and center c0 to the view now,
        or None when it zoomed or panned too far for it (room: how much of a margin the
        picture has beyond the view, in pixels)."""
        r = self.scale / k0
        if not (1 / self.FAST_ZOOM <= r <= self.FAST_ZOOM):
            return None
        dx = (c0[0] - self.center[0]) * self.scale
        dy = -(c0[1] - self.center[1]) * self.scale
        if abs(dx) > self.width() * self.FAST_PAN + room_x * r or \
                abs(dy) > self.height() * self.FAST_PAN + room_y * r:
            return None
        w2, h2 = self.width() / 2, self.height() / 2
        t = QTransform()
        t.translate(w2 + dx, h2 + dy)
        t.scale(r, r)
        t.translate(-w2, -h2)
        return t

    def _fast_view(self):
        """The transform that puts the last sharp picture where it belongs now, while panning
        or zooming, and that picture (None: draw it all again). The wide one (with a margin
        round the view) when there is one for what is shown, else the view's own."""
        if time.perf_counter() > self._moving_until:
            return None
        key = self._shown_key()
        w = self._wide
        if w is not None and w[0] == key:
            _k, k0, c0, pm, mx, my = w
            t = self._moved(k0, c0, mx, my)
            if t is not None:
                # (the wide picture's pixel (u, v) is the view's (u - mx, v - my) then)
                return QTransform.fromTranslate(-mx, -my) * t, pm
        got = self._shown
        if got is None or got[0] != key:
            return None
        t = self._moved(got[1], got[2])
        return None if t is None else (t, got[3])

    def _make_wide(self):
        """Draw the wide picture (the view and MARGIN more on every side) while the view is
        still, for panning and zooming out to show instead of an empty band."""
        if time.perf_counter() <= self._moving_until or not self.isVisible():
            return
        key = self._shown_key()
        if self._wide is not None and self._wide[0] == key and \
                self._wide[1] == self.scale and self._wide[2] == self.center:
            return
        pal = Palette(self.dark)
        mx, my = round(self.width() * self.MARGIN), round(self.height() * self.MARGIN)
        dpr = self.devicePixelRatioF()
        W, H = self.width() + 2 * mx, self.height() + 2 * my
        pm = QPixmap(max(1, round(W * dpr)), max(1, round(H * dpr)))
        pm.setDevicePixelRatio(dpr)
        p = QPainter(pm)
        try:
            p.fillRect(QRectF(0, 0, W, H), pal.backdrop)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setTransform(self.transform() * QTransform.fromTranslate(mx, my))
            self.renderer().paint(p, under=(lambda q: self._paint_grid(q, pal, (mx, my)))
                                  if self.grid_on else None)
            if self.overlay is not None:
                self.overlay(p, self)
            self._paint_selection(p, pal)
        finally:
            # (an error while painting must not leave the painter open: the
            # picture would be destroyed while painted on, and Qt may crash)
            p.end()
        self._wide = (key, self.scale, self.center, pm, mx, my)

    def _drawing_picture(self, pal):
        """The paper, grid, border, title block and drawing as a picture, drawn again only
        when what it shows changes: a mouse move (the crosshair, a snap marker, a rubber
        band) only puts it on the screen, instead of drawing every object again (a busy
        sheet took tens of milliseconds a move, more zoomed out)."""
        key = self._drawing_key()
        got = self._picture
        if got is not None and got[0] == key:
            return got[1]
        dpr = self.devicePixelRatioF()
        pm = QPixmap(max(1, round(self.width() * dpr)), max(1, round(self.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        p = QPainter(pm)
        try:
            p.fillRect(QRectF(0, 0, self.width(), self.height()), pal.backdrop)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setTransform(self.transform())
            self.renderer().paint(p, under=(lambda q: self._paint_grid(q, pal))
                                  if self.grid_on else None)
            if self.overlay is not None:
                self.overlay(p, self)
        finally:
            # (an error while painting must not leave the painter open: the
            # picture would be destroyed while painted on, and Qt may crash)
            p.end()
        self._picture = (key, pm)
        return pm

    def _lit_picture(self, pal):
        """The drawing's picture with the selection, and what a click or the window would
        select, lit: made again only when one of them changes (lighting a big footprint took
        a fifth of a second, on every mouse move)."""
        base = self._drawing_picture(pal)
        s = self.sheet()
        h = self._hover
        hover = h.id if h is not None and h.id in s.entities and self._window is None else None
        parts = getattr(self, "_hover_parts", None)
        if hover is not None and parts is not None:
            hover = (hover, tuple(tuple(round(c, 9) for c in e.bbox() or ()) for e in parts))
        key = (self._picture[0], frozenset(self.sel), frozenset(self._preview), hover)
        got = self._lit
        if got is not None and got[0] == key:
            return got[1]
        for k, pm in self._lit_recent:
            if k == key:
                # (lit just before: the pointer going back and forth between two objects,
                # two wire ducts side by side, lit each one's glow again on every crossing;
                # the owner, Dec 5 2026)
                self._lit = (k, pm)
                return pm
        if got is not None and hover is None and got[0][3] is None and \
                got[0][:2] == key[:2] and got[0][2] < key[2]:
            # a window or lasso growing: only what it has just taken in is lit on the picture
            # as it was (lighting everything again each move took a third of a second over an
            # imported panel)
            pm = QPixmap(got[1])
            p = QPainter(pm)
            try:
                p.setRenderHint(QPainter.Antialiasing, True)
                p.setTransform(self.transform())
                self._paint_glow(p, [s.entities[i] for i in key[2] - got[0][2] if i in s.entities])
            finally:
                # (an error while painting must not leave the painter open: the
                # picture would be destroyed while painted on, and Qt may crash)
                p.end()
            self._lit = (key, pm)
            return pm
        # (the selection drawn once on a picture of its own, the hover and preview lit over a
        # copy of it: with a whole panel selected, lighting it again on every hover change
        # took 0.6 s a mouse move, the owner, 0.18.2: "When I select everything on that
        # first panel page, it's very laggy")
        sel_key = (self._picture[0], key[1])
        got = self._sel_picture
        if got is None or got[0] != sel_key:
            spm = QPixmap(base)
            p = QPainter(spm)
            try:
                p.setRenderHint(QPainter.Antialiasing, True)
                p.setTransform(self.transform())
                self._paint_selected(p, pal)
            finally:
                # (an error while painting must not leave the painter open: the
                # picture would be destroyed while painted on, and Qt may crash)
                p.end()
            self._sel_picture = got = (sel_key, spm)
        pm = QPixmap(got[1])
        p = QPainter(pm)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setTransform(self.transform())
            self._paint_lit(p)
        finally:
            # (an error while painting must not leave the painter open: the
            # picture would be destroyed while painted on, and Qt may crash)
            p.end()
        self._lit = (key, pm)
        self._lit_recent = [(key, pm)] + [x for x in self._lit_recent
                                          if x[0][0] == key[0]][:LIT_KEEP - 1]
        return pm

    def paintEvent(self, _e):
        pal = Palette(self.dark)
        fast = self._fast_view()
        p = QPainter(self)
        try:
            if fast is not None:
                # (panning or zooming: the last picture, moved and scaled; sharp once it stops)
                t, old = fast
                p.fillRect(QRectF(0, 0, self.width(), self.height()), pal.backdrop)
                # (past the picture's edge, the sheet's paper where it lies, not an empty band;
                # the objects there come with the sharp picture)
                w, h = self.sheet().paper()
                p.save()
                p.setTransform(self.transform())
                p.fillRect(QRectF(0, 0, w, h), pal.paper)
                p.restore()
                p.save()
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.setTransform(t)
                p.drawPixmap(0, 0, old)
                p.restore()
            else:
                pm = self._lit_picture(pal)
                p.drawPixmap(0, 0, pm)
                self._shown = (self._shown_key(), self.scale, self.center, pm)
                if time.perf_counter() > self._moving_until:
                    self._widen.start()         # (the wide picture, once the view stays still)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.save()
            p.setTransform(self.transform())
            cmd = self.cmd
            self._rail_hit = None
            if cmd is not None and self.cursor is not None and not cmd.selecting() \
                    and not cmd.picking:
                pt = self.resolve(self.cursor)
                sh = cmd.shift(pt) if hasattr(cmd, "shift") else None
                prev = None if sh is not None else cmd.preview(pt)
                if sh is not None:
                    ents, dx, dy = sh
                    self._paint_shifted(p, pal, ents, dx, dy)
                    pen = QPen(pal.select, 0)
                    pen.setCosmetic(True)
                    p.setPen(pen)
                    p.drawLine(QPointF(*cmd.from_pt), QPointF(*pt))
                if prev:
                    self._paint_preview(p, pal, prev)
            elif cmd is not None and cmd.selecting():
                # (what the command took from clicks while selecting: Fan in/out's pins)
                marks = cmd.select_marks()
                if marks:
                    self._paint_preview(p, pal, marks)
            d = self._drag
            if d is not None and d["moved"] and self.cursor is not None:
                dx, dy = self._drag_delta(d, self.cursor)
                self._paint_shifted(p, pal, d["ents"], dx, dy)
            p.restore()
            self._paint_grips(p, pal)
            self._paint_window(p)
            self._paint_tracking(p)
            self._paint_snap(p)
            self._paint_rail(p)
            self._paint_polar(p)
            self._paint_misses(p)
            self._paint_crosshair(p, pal)
        finally:
            # (an error while painting must not leave the painter open: the
            # picture would be destroyed while painted on, and Qt may crash)
            p.end()

    def _paint_preview(self, p, pal, ents):
        """A command's rubber band ents, in the selection color (in the sheet's transform)."""
        strokes, fills = entities_path(ents)
        pen = QPen(pal.select, 0)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(strokes)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.select)
        p.drawPath(fills)

    # ---- wire ends that stop just short (wires.near_misses) -----------------------------------
    def flag_near_misses(self, points):
        """After a wire or bus is drawn: its ends that stop just short of a pin or another
        wire without joining it are marked (a red ring, until the next change to the sheet)
        and named on the command line. Returns them."""
        from .wires import near_misses
        s = self.sheet()
        got = near_misses(s, points)
        self.miss_marks = (s.uid, s.version, [q for q, _w, _d in got])
        if got:
            q, what, d = got[0]
            more = " (and %d more, marked)" % (len(got) - 1) if len(got) > 1 else " (marked)"
            self.messaged.emit("A wire end stops %s short of %s without joining it%s: move it "
                               "onto it, or draw it with the snaps" % (
                                   ("%.4f" % d).rstrip("0").rstrip(".") + '"', what, more))
            self.update()
        return got

    def _paint_misses(self, p):
        got = getattr(self, "miss_marks", None)
        s = self.sheet()
        if not got or got[0] != s.id or got[1] != s.version or not got[2]:
            return
        pen = QPen(QColor("#ff3030"), 2)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        for q in got[2]:
            c = self.to_screen(q)
            p.drawEllipse(c, 9, 9)

    def _paint_grid(self, p, pal, margin=(0, 0)):
        """The grid's dots over the view (and margin pixels more round it: the wide
        picture's)."""
        k = self.grid_spacing
        if k * self.scale < 8:
            return
        s = self.sheet()
        x0, y0, x1, y1 = s.frame()
        mx, my = margin
        w0 = self.to_world(QPointF(-mx, self.height() + my))
        w1 = self.to_world(QPointF(self.width() + mx, -my))
        x0, y0 = max(x0, w0[0]), max(y0, w0[1])
        x1, y1 = min(x1, w1[0]), min(y1, w1[1])
        if x0 >= x1 or y0 >= y1:
            return
        pen = QPen(pal.grid, 2.5 if k * self.scale > 30 else 1.5)
        pen.setCosmetic(True)
        p.setPen(pen)
        pts = []
        i0, i1 = int(math.ceil(x0 / k)), int(math.floor(x1 / k))
        j0, j1 = int(math.ceil(y0 / k)), int(math.floor(y1 / k))
        if (i1 - i0 + 1) * (j1 - j0 + 1) > 40000:
            return
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                pts.append(QPointF(i * k, j * k))
        p.drawPoints(QPolygonF(pts))

    def _paint_shifted(self, p, pal, ents, dx, dy):
        """Objects drawn shifted by (dx, dy) (a Move, Copy or drag on its way): their drawing
        is made once and slid along, not made again on every mouse move (a footprint from a
        maker's drawing, thousands of lines and arcs, froze the program)."""
        key = tuple(id(e) for e in ents)
        got = self._shift_cache
        if got is None or got[0] != key:
            got = self._shift_cache = (key, list(ents), entities_path(ents))
        strokes, fills = got[2]
        p.save()
        p.translate(dx, dy)
        pen = QPen(pal.select, 0)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        # (one-pixel lines without smoothing, as the drawing itself: several times faster)
        p.setRenderHint(QPainter.Antialiasing, False)
        p.drawPath(strokes)
        p.setPen(Qt.NoPen)
        p.setBrush(pal.select)
        p.drawPath(fills)               # (texts too: smoothed, a big block's took 100+ ms)
        p.restore()

    def _paint_selection(self, p, pal):
        self._paint_selected(p, pal)
        self._paint_lit(p)

    def _paint_selected(self, p, pal):
        """The selected objects, dashed."""
        s = self.sheet()
        ren = self.renderer()
        key = (s.version, frozenset(self.sel), ren._field_sig)
        if self._sel_cache is None or self._sel_cache[0] != key:
            ents = [ren.shown(s.entities[i]) for i in self.sel if i in s.entities]
            self._sel_cache = (key, entities_path(ents))
        strokes, fills = self._sel_cache[1]
        pen = QPen(pal.select, 2)
        pen.setCosmetic(True)
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        # (without smoothing, as the drawing: a big selected footprint took a second to light)
        smooth = p.testRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.Antialiasing, False)
        p.drawPath(strokes)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(51, 153, 255, 140))
        p.drawPath(fills)
        p.setRenderHint(QPainter.Antialiasing, smooth)

    def _paint_lit(self, p):
        """What a click (hover) or the window would select, lit."""
        s = self.sheet()
        lit = [s.entities[i] for i in self._preview if i in s.entities]
        h = self._hover
        if h is not None and h.id in s.entities and self._window is None:
            parts = getattr(self, "_hover_parts", None)
            if parts is not None:
                lit.extend(parts)               # (only what a click there acts on)
            else:
                lit.append(s.entities[h.id])
        if lit:
            ren = self.renderer()
            if ren.field_ids:
                lit = [ren.shown(e) for e in lit]       # (a text as it shows, fields filled)
            self._paint_glow(p, lit)

    def _paint_glow(self, p, ents):
        """Light up what a click (or the window/lasso) would select: a soft wide halo under a
        bright, thicker line."""
        def one(e):
            # (each one's drawing kept, so passing back and forth over a big block, or a lasso
            # growing over a panel, doesn't make the same drawings again on every move)
            got = self._glow_paths.get(id(e))
            if got is None or got[0] is not e:
                if len(self._glow_paths) > 4000:
                    self._glow_paths.clear()
                got = self._glow_paths[id(e)] = (e, glow_paths(e))
            return got[1]
        if len(ents) == 1:
            strokes, fills, thin = one(ents[0])
        else:
            key = tuple(sorted(id(e) for e in ents))
            got = getattr(self, "_glow_many", None)
            if got is not None and got[0] == key and all(
                    a is b for a, b in zip(got[1], sorted(ents, key=id))):
                strokes, fills, thin = got[2]
            else:
                strokes, fills, thin = QPainterPath(), QPainterPath(), QPainterPath()
                for e in ents:
                    s_, f_, t_ = one(e)
                    strokes.addPath(s_)
                    fills.addPath(f_)
                    thin.addPath(t_)
                self._glow_many = (key, sorted(ents, key=id), (strokes, fills, thin))
        # a big block (a footprint from a maker's drawing) gets the bright line only, not
        # smoothed: its soft halo took seconds to draw, just from the mouse passing over it
        big = strokes.elementCount() + fills.elementCount() > GLOW_LIMIT
        smooth = p.testRenderHint(QPainter.Antialiasing)
        if not big:
            halo = QColor(80, 170, 255, 90)
            pen = QPen(halo, 9)
            pen.setCosmetic(True)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(strokes)
            p.drawPath(fills)
        else:
            p.setRenderHint(QPainter.Antialiasing, False)
        bright = QColor(150, 210, 255)
        pen = QPen(bright, 2.5 if not big else 2)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(strokes)
        p.setPen(Qt.NoPen)
        p.setBrush(bright)
        p.drawPath(fills)
        if not thin.isEmpty():
            # (a hatch's pattern lines lit thin, one pixel, not smoothed: the halo and bright
            # line over them took a tenth of a second for one hatch, the owner, Dec 2026:
            # "When I browse the mouse over, it's really laggy")
            p.setRenderHint(QPainter.Antialiasing, False)
            pen = QPen(bright, 1)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(thin)
        p.setRenderHint(QPainter.Antialiasing, smooth)

    def _paint_grips(self, p, pal):
        if self.cmd is not None and not isinstance(self.cmd, C.GripCmd):
            return
        if not self.sel or len(self.sel) > GRIP_LIMIT:
            return
        ents = self.sheet().entities
        hot = self._hot_grip
        p.setPen(QPen(QColor("#1a1a1a"), 1))
        for i in self.sel:
            e = ents.get(i)
            if e is None:
                continue
            for k, g in enumerate(e.grips()):
                q = self.to_screen(g)
                is_hot = (hot is not None and hot[0].id == e.id and hot[1] == k) or \
                    (e.id, k) in self.picked_grips
                p.setBrush(QColor("#ff3030") if is_hot else QColor("#2f7bff"))
                p.drawRect(QRectF(q.x() - GRIP / 2, q.y() - GRIP / 2, GRIP, GRIP))

    def _paint_window(self, p):
        w = self._window
        if w is None or self.cursor is None:
            return
        lasso = w["lasso"]
        if lasso is not None and len(lasso) >= 3 and w.get("bent"):
            poly = QPolygonF([self.to_screen(q) for q in lasso + [self.cursor]])
            crossing = w["crossing"]
        else:                           # (a window, or a drag too quick to be a lasso)
            a = self.to_screen(w["start"])
            b = self.to_screen(self.cursor)
            r = QRectF(a, b).normalized()
            poly = QPolygonF([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()])
            crossing = b.x() < a.x()
        if crossing:
            fill, pen = QColor(40, 180, 60, 45), QPen(QColor(40, 160, 60), 1, Qt.DashLine)
        else:
            fill, pen = QColor(40, 110, 230, 45), QPen(QColor(40, 110, 230), 1)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawPolygon(poly)

    def _paint_polar(self, p):
        cmd = self.cmd
        if self.polar is None or cmd is None or cmd.base is None or self.cursor is None:
            return
        ang, dist = self.polar
        a = self.to_screen(cmd.base)
        far = self.to_screen(G.polar(cmd.base, 4 * max(self.width(), self.height()) /
                                     self.scale, ang))
        pen = QPen(QColor(60, 200, 90), 1, Qt.DashLine)
        p.setPen(pen)
        p.drawLine(a, far)
        c = self.to_screen(G.polar(cmd.base, dist, ang))
        text = "Polar: %s < %s\u00b0" % (("%.4f" % dist).rstrip("0").rstrip("."),
                                         ("%.2f" % ang).rstrip("0").rstrip("."))
        fm = p.fontMetrics()
        box = QRectF(c.x() + 14, c.y() + 14, fm.horizontalAdvance(text) + 10,
                     fm.height() + 4)
        p.setPen(QPen(QColor(90, 90, 90)))
        p.setBrush(QColor(255, 255, 225) if not self.dark else QColor(40, 40, 40))
        p.drawRect(box)
        p.setPen(QColor(0, 0, 0) if not self.dark else QColor(230, 230, 230))
        p.drawText(box, Qt.AlignCenter, text)

    def _paint_tracking(self, p):
        """Acquired points as small green crosses; an Extension or Parallel snap's dotted line
        from where it runs."""
        if self.cmd is None:
            return
        col = QColor(60, 200, 90)
        p.setPen(QPen(col, 1))
        for q in [t[0] for t in self.tracked] + self.track_pts:
            c = self.to_screen(q)
            p.drawLine(QPointF(c.x() - 4, c.y()), QPointF(c.x() + 4, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - 4), QPointF(c.x(), c.y() + 4))
        if self.snap is not None and self.snap[0] in ("ext", "par") and self.snap_from:
            p.setPen(QPen(col, 1, Qt.DotLine))
            p.drawLine(self.to_screen(self.snap_from), self.to_screen(self.snap[1]))

    def command_menu_items(self):
        """[(label, key)] a right-click offers in a command that has a menu (right_menu: Bus):
        Enter first, as a plain right-click is elsewhere, then the options the command line
        offers now, then Cancel; key "" is Enter, None Cancel, else what typing it does."""
        opts = list(self._prompt[1]) if getattr(self, "_prompt", None) else []
        return [("Enter", "")] + [("%s  (%s)" % (label, key), key) for label, key in opts] + \
            [("Cancel", None)]

    def command_menu_pick(self, key):
        """A right-click menu's item picked (command_menu_items)."""
        if self.cmd is None:
            return
        if key is None:
            self.escape()
        elif key == "":
            self.enter()
        else:
            self.input_text(key)
        self.update()

    def _command_menu(self, global_pos):
        """A right-click in a command with a menu (AutoCAD's shortcut menu in a command): its
        options, Enter at the top."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setAttribute(Qt.WA_NoMouseReplay)  # (a click off it isn't the next point)
        for i, (label, key) in enumerate(self.command_menu_items()):
            if key is None:
                menu.addSeparator()
            act = menu.addAction(label)
            act.setData(key if key is not None else "\x1b")
            if i == 0:
                menu.setDefaultAction(act)
                menu.addSeparator()
        got = menu.exec(global_pos)
        if got is not None:
            key = got.data()
            self.command_menu_pick(None if key == "\x1b" else key)

    def _snap_menu(self, global_pos):
        """Shift + right-click while picking points: a snap for the next point only."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setAttribute(Qt.WA_NoMouseReplay)  # (a click off it isn't the next point)
        for key, name, typed in OS.MODES:
            act = menu.addAction("%s  (%s)" % (name, typed))
            act.setData(key)
        menu.addSeparator()
        act = menu.addAction("None  (NON)")
        act.setData("none")
        menu.addSeparator()
        act = menu.addAction("Object snap settings...")
        act.setData("settings")
        got = menu.exec(global_pos)
        if got is None:
            return
        key = got.data()
        if key == "settings":
            host = getattr(self, "host", None)
            if host is not None and hasattr(host, "drafting_settings"):
                host.drafting_settings()
            return
        self.osnap_once = key
        self.message("Next point: %s" % ("no snap" if key == "none" else OS.NAMES[key]))
        self.update()

    def _paint_snap(self, p):
        """The snap marker, AutoCAD's shapes, and the snap's name beside the cursor."""
        if self.snap is None or self.cursor is None or self.cmd is None:
            return
        kind, q = self.snap
        c = self.to_screen(q)
        r = 6
        p.setPen(QPen(QColor("#e8c000"), 2))
        p.setBrush(Qt.NoBrush)
        x, y = c.x(), c.y()
        if kind == "end":
            p.drawRect(QRectF(x - r, y - r, 2 * r, 2 * r))
        elif kind == "mid":
            p.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y + r),
                                     QPointF(x - r, y + r)]))
        elif kind == "center":
            p.drawEllipse(c, r, r)
        elif kind == "gcen":
            p.drawEllipse(c, r, r)
            p.drawLine(QPointF(x - r * 0.6, y), QPointF(x + r * 0.6, y))
            p.drawLine(QPointF(x, y - r * 0.6), QPointF(x, y + r * 0.6))
        elif kind == "node":
            p.drawEllipse(c, r, r)
            k = r * 0.7
            p.drawLine(QPointF(x - k, y - k), QPointF(x + k, y + k))
            p.drawLine(QPointF(x - k, y + k), QPointF(x + k, y - k))
        elif kind == "quad":
            p.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y), QPointF(x, y + r),
                                     QPointF(x - r, y)]))
        elif kind == "int":
            p.drawLine(QPointF(x - r, y - r), QPointF(x + r, y + r))
            p.drawLine(QPointF(x - r, y + r), QPointF(x + r, y - r))
        elif kind == "perp":                        # the right-angle mark
            p.drawLine(QPointF(x - r, y + r), QPointF(x + r, y + r))
            p.drawLine(QPointF(x - r, y + r), QPointF(x - r, y - r))
            p.drawPolyline(QPolygonF([QPointF(x - r, y), QPointF(x, y), QPointF(x, y + r)]))
        elif kind == "tan":                         # a circle with a line on top
            p.drawEllipse(c, r * 0.8, r * 0.8)
            p.drawLine(QPointF(x - r, y - r * 0.8), QPointF(x + r, y - r * 0.8))
        elif kind == "ext":                         # a small plus on the dotted line
            p.drawLine(QPointF(x - r, y), QPointF(x + r, y))
            p.drawLine(QPointF(x, y - r), QPointF(x, y + r))
        elif kind == "app":                         # an X in a box
            p.drawRect(QRectF(x - r, y - r, 2 * r, 2 * r))
            p.drawLine(QPointF(x - r, y - r), QPointF(x + r, y + r))
            p.drawLine(QPointF(x - r, y + r), QPointF(x + r, y - r))
        elif kind == "par":                         # two slanted strokes
            p.drawLine(QPointF(x - r, y + r * 0.6), QPointF(x - r * 0.2, y - r))
            p.drawLine(QPointF(x + r * 0.2, y + r), QPointF(x + r, y - r * 0.6))
        elif kind == "near":                        # the hourglass
            p.drawPolygon(QPolygonF([QPointF(x - r, y - r), QPointF(x + r, y - r),
                                     QPointF(x - r, y + r), QPointF(x + r, y + r)]))
        else:
            p.drawRect(QRectF(x - r, y - r, 2 * r, 2 * r))
            p.drawLine(QPointF(x - r, y), QPointF(x + r, y))
        name = OS.NAMES.get(kind, kind)
        fm = p.fontMetrics()
        box = QRectF(x + r + 6, y + r + 4, fm.horizontalAdvance(name) + 8, fm.height() + 2)
        p.setPen(QPen(QColor(90, 90, 90)))
        p.setBrush(QColor(255, 255, 225) if not self.dark else QColor(40, 40, 40))
        p.drawRect(box)
        p.setPen(QColor(0, 0, 0) if not self.dark else QColor(230, 230, 230))
        p.drawText(box, Qt.AlignCenter, name)

    def _paint_rail(self, p):
        """The rail magnet's marker: the footprint's rail point on the rail's centerline, a
        short stretch of the centerline through it, and what it did beside it."""
        hit = getattr(self, "_rail_hit", None)
        if hit is None or self.cursor is None:
            return
        rail = hit["rail"]
        (ux, uy), _n = rail.axes()
        c = self.to_screen(hit["point"])
        k = 14.0
        a = QPointF(c.x() - ux * k, c.y() + uy * k)       # (screen y runs down)
        b = QPointF(c.x() + ux * k, c.y() - uy * k)
        p.setPen(QPen(QColor("#e8c000"), 2))
        p.setBrush(Qt.NoBrush)
        p.drawLine(a, b)
        p.drawEllipse(c, 4, 4)
        name = "On DIN rail, against the next one" if hit["butted"] else "On DIN rail"
        fm = p.fontMetrics()
        box = QRectF(c.x() + 12, c.y() + 10, fm.horizontalAdvance(name) + 8, fm.height() + 2)
        p.setPen(QPen(QColor(90, 90, 90)))
        p.setBrush(QColor(255, 255, 225) if not self.dark else QColor(40, 40, 40))
        p.drawRect(box)
        p.setPen(QColor(0, 0, 0) if not self.dark else QColor(230, 230, 230))
        p.drawText(box, Qt.AlignCenter, name)

    def _paint_crosshair(self, p, pal):
        if self.cursor is None or self._pan is not None:
            return
        cmd = self.cmd
        pt = self.resolve(self.cursor) if cmd is not None else self.cursor
        c = self.to_screen(pt)
        col = QColor("#ffffff") if self.dark else QColor("#000000")
        col.setAlpha(170)
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setPen(QPen(col, 1))
        if self.crosshair_full:
            p.drawLine(QPointF(0, c.y()), QPointF(self.width(), c.y()))
            p.drawLine(QPointF(c.x(), 0), QPointF(c.x(), self.height()))
        else:
            arm = max(8.0, self.crosshair_arm())
            p.drawLine(QPointF(c.x() - arm, c.y()), QPointF(c.x() + arm, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - arm), QPointF(c.x(), c.y() + arm))
        wants_point = cmd is not None and not cmd.selecting() and not cmd.picking
        if wants_point:
            return
        hint = self.cursor_hint()
        if hint == "grip":
            # the square jumps onto the grip: a click there stretches it
            g = self._hot_grip
            c = self.to_screen(g[0].grips()[g[1]])
        box = QRectF(c.x() - PICKBOX, c.y() - PICKBOX, 2 * PICKBOX, 2 * PICKBOX)
        if hint is None:
            p.setBrush(Qt.NoBrush)
            p.drawRect(box)
            return
        # over something a click would act on: a filled, larger square
        big = box.adjusted(-2, -2, 2, 2)
        p.setPen(QPen(QColor(150, 210, 255), 1.5))
        p.setBrush(QColor(80, 170, 255, 150))
        p.drawRect(big)
        if hint in ("move", "grip"):
            self._paint_move_badge(p, QPointF(big.right() + 11, big.bottom() + 11),
                                   copy=hint == "move" and self._drag is not None
                                   and bool(QGuiApplication.keyboardModifiers()
                                            & Qt.ControlModifier))

    def crosshair_arm(self):
        """Half the crosshair's length in pixels: crosshair_size % of the view's larger side,
        as AutoCAD measures CURSORSIZE (a whole line is twice this)."""
        return max(self.width(), self.height()) * self.crosshair_size / 200.0

    def _paint_move_badge(self, p, c, copy=False):
        """A four-way arrow (and a + when Ctrl makes it a copy) beside the cursor."""
        p.setRenderHint(QPainter.Antialiasing, True)
        col = QColor(150, 210, 255)
        p.setPen(QPen(col, 1.6))
        r, h = 7.0, 3.0
        x, y = c.x(), c.y()
        p.drawLine(QPointF(x - r, y), QPointF(x + r, y))
        p.drawLine(QPointF(x, y - r), QPointF(x, y + r))
        p.setBrush(col)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            tip = QPointF(x + dx * r, y + dy * r)
            nx, ny = -dy, dx
            p.drawPolygon(QPolygonF([tip, QPointF(tip.x() - dx * h + nx * h, tip.y() - dy * h + ny * h),
                                     QPointF(tip.x() - dx * h - nx * h, tip.y() - dy * h - ny * h)]))
        if copy:
            p.setPen(QPen(QColor(120, 230, 120), 2))
            p.drawLine(QPointF(x + 10, y - 9), QPointF(x + 18, y - 9))
            p.drawLine(QPointF(x + 14, y - 13), QPointF(x + 14, y - 5))
