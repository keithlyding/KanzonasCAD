"""An exhaustive battery of tests, run by hand before a release (too long for every build):

    QT_QPA_PLATFORM=offscreen python tests/battery.py [OUT_FOLDER] [--ops N] [--seed S]
        [--drawing YOUR.dwg]

1. Random editing: thousands of commands (drawing, wiring, symbols, editing, wire tools,
   panel objects) with undo and redo mixed in, checking after every step that the model holds
   together (spatial index, wires, ids, JSON), every so often that a save and open gives the
   same project, and at the end that undo all the way back gives the empty project and redo
   all the way forward gives the final one.
2. Every menu command, with a project open (on a sheet and on the title block) and with none,
   any dialog it opens closed by itself: no command may raise.
3. Files: a project with every kind of object saved and opened, exported to DXF and read back,
   exported to PDF, made into a template and a new project made from it.
4. Speed on big sheets, beyond the self-test's budget: the wire tools, cleanup, Delete
   component, crossings and wire numbers at scale.
5. Pictures: PDF pages of the mixed project rendered to PNG for a person to look at.
6. A drawing as AutoCAD Electrical writes it (made here; or yours, --drawing PATH): opened,
   placed, Fit, hidden attributes, every snap and selection checked, saved, DXF out and in.
7. Windows paths: the recent files list under Windows' path rules.
8. Speed on an imported drawing: hover, snaps, a lasso and a window within the mouse budget.

Random editing also draws on sheets of every size, turn and scale, on several sheets, far from
the origin and big; drives the mouse (windows, crossings, lassos, drags, panning, the wheel);
and checks what each of those must do against every object (not the index): what a window or
lasso selects, where a snap lands, that Fit fits and the next scale doesn't, that zooming out
shows the whole sheet (tests/battery_checks.py).

How much runs (the owner, Nov 2026): every build runs it short (the Linux job: 1,000 steps);
a release that bumps the middle number (0.16, 0.17...) runs it long (3,000 steps, three seeds)
before it is published.

A seed gives the same random editing on any computer (same_everywhere); its line in the log
ends with a digest of the project it made, to compare two runs by.

Writes OUT_FOLDER/battery.log (and the pictures) and exits 1 if anything failed.
"""

import json
import math
import os
import random
import re
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tests  # noqa: E402,F401  (settings, library and recovery in scratch folders)
from tests.util import APP, window, type_in  # noqa: E402

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QFileDialog  # noqa: E402

from kanzonascad import block_editor as BE  # noqa: E402
from kanzonascad import commands as C  # noqa: E402
from kanzonascad import model as M  # noqa: E402
from kanzonascad import geometry as G  # noqa: E402
from kanzonascad import view as V  # noqa: E402

# a tap's ending on the number it taps: -1, a or -a, and off a tap more of the other kind
# (2007-1a, 2007a1, 2007-a1a; 0.22.4), lowercase (a distribution outlet's 1006A isn't one, nor
# an outlet fed from a tap, 102-1A: a family of its own in Terminal count)
TAP_END = re.compile(r"(?:-\d+|-?[a-z]+)[a-z0-9]*$")
# (the tap ending of a whole wire number, stripped to its base: only after the base's own digit
# or letter, so a panel page's Roman numerals, iii71, aren't taken for a tap ending, 0.31.8;
# with a distribution outlet's letter after it, the outlet fed from a tap, 21008aA: its root is
# 21008, the long battery, 0.32, seed 6409)
TAP_TAIL = re.compile(r"(?<=[0-9A-Z])(?:-\d+|-?[a-z]+)[A-Za-z0-9]*$")
from kanzonascad import wires, crossings, wirenums, wirelayers, fileio, templates  # noqa: E402
from kanzonascad import nearmiss  # noqa: E402
from kanzonascad import tags as tags_mod  # noqa: E402
from kanzonascad import strips as strips_mod  # noqa: E402
from kanzonascad import xrefs as XR  # noqa: E402
from kanzonascad import udts as UDT  # noqa: E402
from kanzonascad import fans  # noqa: E402
from kanzonascad import details as details_mod  # noqa: E402
from kanzonascad.stripgroups import GROUP as STRIPGRP  # noqa: E402
from tests import battery_checks as BC  # noqa: E402


# An error raised while a view paints is reported here, with its traceback (an error in a paint
# run from the event loop has no Python caller to see it; with a painter left open on a picture
# it crashed the run with no word of what it was: 0.16's long battery, twice, under load)
PAINT_ERRORS = []


def _watch_paints():
    from kanzonascad.view import CadView
    if getattr(CadView, "_battery_watched", False):
        return
    real = CadView.paintEvent

    def paint(self, e):
        try:
            return real(self, e)
        except Exception:
            PAINT_ERRORS.append(traceback.format_exc())
            raise
    CadView.paintEvent = paint
    real_input = CadView.input_text

    def typed(self, text):
        # the mouse first where a typed point goes (when on screen) and the view painted
        # there: the command's preview and the crosshair drawn on its way, as a user sees them
        # (0.16.1: Bus failed every paint, and the mouse vanished over the page; typed points
        # never painted a command on its way)
        if self.cmd is not None and isinstance(text, str) and "," in text and "@" not in text:
            try:
                q = self.to_screen(tuple(float(c) for c in text.split(",")[:2]))
            except ValueError:
                q = None
            if q is not None and 0 <= q.x() < self.width() and 0 <= q.y() < self.height():
                from PySide6.QtCore import QPoint
                _move(self, QPoint(round(q.x()), round(q.y())))
                self.repaint()
        return real_input(self, text)
    CadView.input_text = typed
    CadView._battery_watched = True


# ---- one run for a seed, on any computer -----------------------------------------------------
# A seed is to give the same run on the build's Windows and Linux computers and a developer's
# (0.30: one replayed differently here and on the Linux build). What changed it: the widths of
# texts (render.measure reads them from whatever font Qt finds: Liberation Sans on one
# computer, DejaVu Sans on another, none at all on the Windows test runner, which measures by
# the model's estimate), the view's size (the window's own text, menus, ribbon and command
# line, in the computer's font, take a few pixels more or less of it) and the new devices',
# parts' and UDTs' ids (uuid4). So the run measures texts by the widths of Arial's letters
# (Liberation Sans's: the font Windows users get; no font file), gives the view one size, and
# takes its ids from the seed. What users get is unchanged: only the battery's run does this.
# And it starts from a library, settings and recovery folder of its own, empty, wherever it
# runs: after other tests in the unit tests, or after another seed, as in a process of its
# own (a circuit or UDT saved by one run was offered to the next: the same seed, other steps).
VIEW_SIZE = (994, 532)          # (the view in tests.util.window's 1200 x 800 window, as here)
# Arial's (and Helvetica's, Liberation Sans's) advance widths, thousandths of its em, " " to "~"
_ARIAL = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
          556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
          1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
          667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
          333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
          556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_ARIAL_CAP = 716                # its capital letters' height (a Text's height is theirs)


def fixed_measure(text, height, style=""):
    """A text's width (drawing units) as Arial sets it, whatever fonts the computer has
    (no kerning; a letter past "~" as wide as a digit); bold M.BOLD_WIDER times as wide
    (italic Arial is as wide as plain)."""
    w = 0
    for ch in text:
        k = ord(ch) - 32
        w += _ARIAL[k] if 0 <= k < len(_ARIAL) else 556
    w = w * height / _ARIAL_CAP
    return w * M.BOLD_WIDER if "b" in style else w


class same_everywhere:
    """For a battery run of one seed: texts measured by fixed_measure, ids from the seed, and
    an empty library, settings and recovery folder (see above), put back as they were after
    it. The view's size: fix_view."""
    FOLDERS = ("KANZONASCAD_LIBRARY", "KANZONASCAD_SETTINGS", "KANZONASCAD_RECOVERY")

    def __init__(self, seed):
        self.seed = seed

    def __enter__(self):
        import uuid
        from unittest import mock
        from kanzonascad import render
        ids = random.Random("ids %d" % self.seed)   # (of its own: the steps' numbers stay)
        self.env = {k: os.environ.get(k) for k in self.FOLDERS}
        top = tempfile.mkdtemp(prefix="kanzonascad-battery-run-")
        os.environ["KANZONASCAD_LIBRARY"] = os.path.join(top, "library")
        os.environ["KANZONASCAD_SETTINGS"] = os.path.join(top, "KanzonasCAD.ini")
        os.environ["KANZONASCAD_RECOVERY"] = os.path.join(top, "recovery")
        self.was = M.TEXT_MEASURE
        M.TEXT_MEASURE = fixed_measure
        self.patches = [
            # (a window opened during the run installs render.measure again: this one)
            mock.patch.object(render, "measure", fixed_measure),
            mock.patch.object(uuid, "uuid4",
                              lambda: uuid.UUID(int=ids.getrandbits(128), version=4))]
        for x in self.patches:
            x.start()
        return self

    def __exit__(self, *exc):
        for x in reversed(self.patches):
            x.stop()
        M.TEXT_MEASURE = self.was
        for k, val in self.env.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val
        return False


def fix_view(v):
    """The view's size the same on every computer (see above)."""
    v.setFixedSize(*VIEW_SIZE)
    APP.processEvents()
    assert (v.width(), v.height()) == VIEW_SIZE, (v.width(), v.height())


class Log:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.failures = 0

    def say(self, text):
        print(text)
        self.f.write(text + "\n")
        self.f.flush()

    def check(self, name, fn):
        t = time.perf_counter()
        seen = len(PAINT_ERRORS)
        try:
            note = fn()
            if len(PAINT_ERRORS) > seen:
                raise AssertionError("%d error(s) while painting:\n%s" % (
                    len(PAINT_ERRORS) - seen, "\n".join(PAINT_ERRORS[seen:seen + 3])))
        except Exception:                       # (a battery reports every failure, then goes on)
            self.failures += 1
            self.say("FAIL  %s (%.1f s)\n%s" % (name, time.perf_counter() - t,
                                                traceback.format_exc()))
            return
        self.say("PASS  %s (%.1f s)%s" % (name, time.perf_counter() - t,
                                         "  " + note if note else ""))


# ---- invariants ------------------------------------------------------------------------------
def blocks_known(project, sheet):
    """Every block copy on the sheet has its block in the project (saved with it): Import I/O
    list put modules on new sheets without theirs, gone once the project was opened again (the
    battery, 0.22.4, seed 44)."""
    for e in sheet.inserts():
        assert e.block in project.blocks, \
            "%s on sheet %s isn't one of the project's blocks" % (e.block, sheet.id)
    BC.CHECKED["block copies' blocks in the project"] += 1


def check_sheet(sheet):
    """The model holds together: every entity is found by the spatial index where it is, ids
    are unique and numeric, wires have two or more distinct finite points, and everything
    turns into JSON."""
    ids = list(sheet.entities)
    assert len(ids) == len(set(ids))
    for eid, e in sheet.entities.items():
        assert e.id == eid, (eid, e.id)
        x0, y0, x1, y1 = e.bbox()
        for v in (x0, y0, x1, y1):
            assert math.isfinite(v), (e.kind, e.bbox())
        found = {o.id for o in sheet.query((x0 - 1e-6, y0 - 1e-6, x1 + 1e-6, y1 + 1e-6))}
        assert eid in found, "entity %s (%s) missing from the index" % (eid, e.kind)
        if M.caps_tagged(e):
            # (tags are always in capitals, an arrow's name excepted: the owner, Dec 10 2026)
            tag = e.attrs.get("TAG", "")
            assert tag == tag.upper(), "the tag %r isn't in capitals" % tag
            if tag:
                BC.CHECKED["tags in capitals"] += 1
        if isinstance(e, M.MText):
            BC.note_marks_right(e)
        if isinstance(e, M.Wire):
            assert len(e.points) >= 2, e.points
            for a, b in zip(e.points, e.points[1:]):
                assert abs(a[0] - b[0]) > 1e-9 or abs(a[1] - b[1]) > 1e-9, e.points
    json.dumps(sheet.to_dict())
    check_groups(sheet)
    # (drawing slop: wire ends and pins that look joined but aren't, and the program doesn't
    # mark on the drawing; and no mark where there is none)
    near, odd, false = BC.near_misses_unflagged(sheet)

    def said(got):
        return ["%s %s %.2g from a %s" % (k[0], tuple(round(c, 4) for c in p), d, kind)
                for k, p, kind, d in got[:3]]
    assert not near, "%d wire end(s) or pin(s) almost meet something without joining it, " \
        "not marked: %s" % (len(near), said(near))
    assert not odd, "%d wire end(s) or pin(s) almost meet something without joining it, " \
        "marked, but no turned symbol explains it: %s" % (len(odd), said(odd))
    assert not false, "%d near miss mark(s) where nothing almost meets: %s" % (
        len(false), [(k, tuple(round(c, 4) for c in p)) for k, p in false[:3]])
    kept = nearmiss.found_keyed(sheet)
    saved = sheet._near, sheet._near_state
    sheet._near = sheet._near_state = None
    fresh = nearmiss.found_keyed(sheet)
    sheet._near, sheet._near_state = saved
    assert kept == fresh, "near misses kept up to date differ from a fresh count: %s" % (
        [(k, kept.get(k), fresh.get(k)) for k in sorted(set(kept) | set(fresh), key=str)
         if kept.get(k) != fresh.get(k)][:4],)
    BC.CHECKED["near misses kept up to date"] += 1
    back = BC.folds(sheet)
    assert not back, "%d wire(s) double back over themselves: %s" % (
        len(back), [tuple(round(c, 4) for c in q) for _i, q in back[:3]])


def _partition(groups):
    by = {}
    for i, r in groups.items():
        by.setdefault(r, set()).add(i)
    return sorted(sorted(g) for g in by.values())


def _number_state(p, s, w):
    """What numbering knew of wire w, for a failure's message."""
    g = wirenums.group_of(p, s, w)
    other = wirenums.taps(s, w)
    return "taps %s; tap numbers %s; own %s, same %s; its group %s" % (
        other.num if other is not None else None, wirenums.tap_mode(p), w.own_num, w.same_num,
        [(x.id, x.num, x.num_lock) for _s, x in (g[1] if g else [])][:6])


def _tap_pairs(sheet):
    return sorted((k, tuple(q)) for k, q in sheet._wire_adj_split[2].items())


def check_groups(sheet):
    """The wire groups kept up to date edit by edit are the ones worked out from scratch."""
    kept = _partition(wirenums._sheet_groups(sheet))
    saved = sheet._wire_groups, sheet._wire_adj
    sheet._wire_groups = sheet._wire_adj = None
    fresh = _partition(wirenums._sheet_groups(sheet))
    sheet._wire_groups, sheet._wire_adj = saved
    assert kept == fresh, "wire groups kept up to date differ from a fresh count"
    # (taps numbered apart, 0.18.3: their groups and the taps found, kept edit by edit too)
    kept = (_partition(wirenums._sheet_groups(sheet, True)), _tap_pairs(sheet))
    saved = sheet._wire_groups_split, sheet._wire_adj_split
    sheet._wire_groups_split = sheet._wire_adj_split = None
    fresh = (_partition(wirenums._sheet_groups(sheet, True)), _tap_pairs(sheet))
    sheet._wire_groups_split, sheet._wire_adj_split = saved
    assert kept == fresh, "taps kept up to date differ from a fresh count: %s" % (
        sorted(set(kept[1]) ^ set(fresh[1]))[:4],)
    BC.CHECKED["taps kept up to date"] += 1
    kept = (wires.junctions(sheet), sorted(crossings.found(sheet)))
    saved = (sheet._junctions, sheet._junction_state, sheet._crossings,
             sheet._crossing_state)
    sheet._junctions = sheet._junction_state = sheet._crossings = sheet._crossing_state = None
    fresh = (wires.junctions(sheet), sorted(crossings.found(sheet)))
    (sheet._junctions, sheet._junction_state, sheet._crossings,
     sheet._crossing_state) = saved
    assert kept == fresh, "junction dots or crossings kept up to date differ from a fresh count"


RANDOM_ID = re.compile(r"[0-9a-f]{12}(?:[0-9a-f]{20})?")      # (uuid4().hex, or its first 12)


def fingerprint(state):
    """A short digest of a project's state (norm): two runs of a seed that end alike, on any
    computer, show the same one. Devices', parts' and UDTs' ids are left out (as "#"): they
    come from the seed (same_everywhere), but which device gets which can follow the order
    of a set of objects in memory (another order in another run, even in one process)."""
    import hashlib

    def plain(x):
        if isinstance(x, dict):
            items = [("#" if RANDOM_ID.fullmatch(k) else k, plain(v)) for k, v in x.items()]
            return sorted(items, key=lambda kv: json.dumps(kv, sort_keys=True))
        if isinstance(x, list):
            return [plain(v) for v in x]
        if isinstance(x, str) and RANDOM_ID.fullmatch(x):
            return "#"
        return x
    if isinstance(state.get("printed"), dict) and "digest" in state["printed"]:
        # (the last print's digest is a hash of the whole project, those ids in it: left out
        # like them; its revision and date are compared, and the digest itself is checked
        # against the project in tests/test_print_revision.py)
        state = dict(state, printed=dict(state["printed"], digest="#"))
    text = json.dumps(plain(state), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def norm(d):
    """A project's dict, for comparing two states: each sheet's entities in id order (undo
    puts a restored entity back at the end of the sheet's list: the same drawing)."""
    d = json.loads(json.dumps(d, sort_keys=True))
    for s in d.get("sheets", []) + ([d["title_block"]] if isinstance(d.get("title_block"),
                                                                   dict) else []):
        if isinstance(s.get("entities"), list):
            s["entities"].sort(key=lambda e: e.get("id", 0))
    # the title block is kept as a plain list of its entities: the same rule (seed 214 of the
    # per-build run: Use as title block undone and redone gave the same entities in another
    # order)
    if isinstance(d.get("title_block"), list):
        d["title_block"].sort(key=lambda e: e.get("id", 0) if isinstance(e, dict) else 0)
    return d


def sample_dxf(out):
    """A small DXF as another program writes it, with what imports must keep: a block with
    AutoCAD Electrical attributes (TAG1, MFG, CAT, DESC1), a linear dimension, multi-line
    text, a leader and a solid hatch. Made once per folder."""
    path = os.path.join(out, "sample.dxf")
    if os.path.exists(path):
        return path
    import ezdxf
    doc = ezdxf.new("R2013", setup=True)
    doc.header["$INSUNITS"] = 1
    blk = doc.blocks.new("RELAY_K")
    blk.add_lwpolyline([(0, 0), (1, 0), (1, 0.6), (0, 0.6)], close=True)
    blk.add_circle((0.5, 0.3), 0.15)
    for i, tag in enumerate(("TAG1", "MFG", "CAT", "DESC1")):
        blk.add_attdef(tag, (0, -0.15 * (i + 1)), dxfattribs={"height": 0.1})
    msp = doc.modelspace()
    ref = msp.add_blockref("RELAY_K", (1, 1))
    ref.add_auto_attribs({"TAG1": "CR9", "MFG": "AB", "CAT": "700-HA32A1", "DESC1": "RELAY"})
    ref = msp.add_blockref("RELAY_K", (3, 1), dxfattribs={"rotation": 90})
    ref.add_auto_attribs({"TAG1": "CR8", "MFG": "AB", "CAT": "700-HA32A1"})
    msp.add_linear_dim(base=(1, 2.5), p1=(1, 2), p2=(4, 2)).render()
    msp.add_mtext("FIRST LINE\\PSECOND LINE", dxfattribs={"insert": (5, 3),
                                                           "char_height": 0.12})
    msp.add_leader([(5, 1), (6, 2), (6.5, 2)])
    h = msp.add_hatch(color=1)
    h.paths.add_polyline_path([(7, 0), (8, 0), (8, 1), (7, 1)], is_closed=True)
    doc.saveas(path)
    return path


def first_difference(a, b, path="project"):
    """Where two JSON-like values first differ, for a failure message."""
    if type(a) is not type(b):
        return "%s: %r != %r" % (path, a, b)
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                return "%s.%s: %s" % (path, k, "only after" if k not in a else "only before")
            if a[k] != b[k]:
                return first_difference(a[k], b[k], "%s.%s" % (path, k))
        return "%s: the same" % path
    if isinstance(a, list):
        if len(a) != len(b):
            ids = lambda xs: [x.get("id") for x in xs if isinstance(x, dict)]
            return "%s: %d items != %d (ids only before: %s, only after: %s)" % (
                path, len(a), len(b), sorted(set(ids(a)) - set(ids(b)), key=str)[:5],
                sorted(set(ids(b)) - set(ids(a)), key=str)[:5])
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return first_difference(x, y, "%s[%d]" % (path, i))
        return "%s: the same" % path
    return "%s: %r != %r" % (path, a, b)


def place_of(e):
    """Where an object is, for comparing a copy with its original: a block reference by its
    insertion point (its box changes with a new tag), a ladder by its rails (its box takes in
    its rung numbers, which start with its sheet's number: wider on sheet 17 than on sheet 8,
    the long battery, 0.26, seed 4982), anything else by its box."""
    if isinstance(e, M.Insert):
        return tuple(e.pos)
    if isinstance(e, M.Ladder):
        return tuple(e.a) + tuple(e.b)
    if isinstance(e, M.Callout):
        return tuple(e.box)
    if isinstance(e, M.Detail):
        # (by where it is put: its box takes in its title, whose letter a copy changes)
        return tuple(e.at)
    return tuple(e.bbox())


def lone_views(ents):
    """The ids of the callouts and details among ents whose other half isn't: a copy of one
    alone isn't made (0.33, details.sync: a detail shows one callout's window)."""
    have = {(type(e), e.link) for e in ents if isinstance(e, (M.Callout, M.Detail))}
    out = set()
    for e in ents:
        if isinstance(e, (M.Callout, M.Detail)):
            other = M.Detail if isinstance(e, M.Callout) else M.Callout
            if (other, e.link) not in have:
                out.add(e.id)
    return out


# ---- the mouse, as a person uses it -------------------------------------------------------------
def _qt():
    from PySide6.QtCore import Qt, QPoint, QPointF
    from PySide6.QtTest import QTest
    return Qt, QPoint, QPointF, QTest


def _empty_spot(v, rnd, tries=40):
    """A pixel where a press starts a window (no object, no grip under it), or None."""
    Qt, QPoint, QPointF, QTest = _qt()
    for _i in range(tries):
        q = QPoint(rnd.randint(5, v.width() - 5), rnd.randint(5, v.height() - 5))
        if v.pick_entity(v.to_world(QPointF(q))) is None and v.grip_at(QPointF(q)) is None:
            return q
    return None


def _send(v, kind, pos, button, buttons, mods=None):
    """A mouse event as the system sends one (with the buttons held: QTest's moves don't
    always say); mods: the keys held (none)."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    kinds = {"press": QEvent.MouseButtonPress, "move": QEvent.MouseMove,
             "release": QEvent.MouseButtonRelease}
    pos = QPointF(pos)
    APP.sendEvent(v, QMouseEvent(kinds[kind], pos, v.mapToGlobal(pos), button, buttons,
                                 _qt()[0].NoModifier if mods is None else mods))


def _click(v, q, mods=None):
    """A left click at pixel q, keys mods held (Shift: taken out of the selection)."""
    Qt = _qt()[0]
    _send(v, "move", q, Qt.NoButton, Qt.NoButton, mods)
    _send(v, "press", q, Qt.LeftButton, Qt.LeftButton, mods)
    _send(v, "release", q, Qt.LeftButton, Qt.NoButton, mods)
    APP.processEvents()


def _spot(v, e):
    """A pixel on the screen where a click picks e (no grip there), or None."""
    Qt, QPoint, QPointF, QTest = _qt()
    bb = e.bbox()
    a, b = v.to_screen((bb[0], bb[3])), v.to_screen((bb[2], bb[1]))
    for i in range(1, 12):
        for j in range(1, 12):
            q = QPointF(a.x() + (b.x() - a.x()) * i / 12, a.y() + (b.y() - a.y()) * j / 12)
            if not (2 <= q.x() <= v.width() - 2 and 2 <= q.y() <= v.height() - 2):
                continue
            got = v.pick_entity(v.to_world(q))
            if got is not None and got.id == e.id and v.grip_at(q) is None:
                return q
    return None


def trace_last_picked(p, s, sel, picks):
    """What Trace must list for the selection sel made by picks (the ids each pick added,
    oldest first), as the owner chose (Nov 2026, "Last one picked"): in the newest pick holding
    a device or a wire (still selected), its device, or else its wire, nearest the top left
    corner of all that pick added; with no device or wire selected, the same among the rest
    of what stands for something. A device is a symbol whose subject isn't a wire (an arrow on
    a wire is the wire)."""
    from kanzonascad import where_used as WU
    rest = None
    for ids in reversed(picks):
        mine = [s.entities[i] for i in sorted(ids) if i in sel and i in s.entities]
        ranked = []
        for x in mine:
            sub = WU.subject_of(p, s, x)
            if sub is not None:
                ranked.append((1 if sub[0] == "wire" else 0 if isinstance(x, M.Insert)
                               else 2, x))
        if not ranked:
            continue
        r0 = min(r for r, _x in ranked)
        left = min(x.bbox()[0] for x in mine)
        top = max(x.bbox()[3] for x in mine)
        best = min((x for r, x in ranked if r == r0), key=lambda x: (
            math.hypot(x.bbox()[0] - left, x.bbox()[3] - top), x.id))
        if r0 < 2:
            return best
        if rest is None:
            rest = best
    return rest


def _press(v, q, button=None):
    Qt = _qt()[0]
    button = Qt.LeftButton if button is None else button
    _send(v, "move", q, Qt.NoButton, Qt.NoButton)
    _send(v, "press", q, button, button)


def _move(v, q, held=None):
    Qt = _qt()[0]
    _send(v, "move", q, Qt.NoButton, Qt.NoButton if held is None else held)
    APP.processEvents()


def _release(v, q, button=None):
    Qt = _qt()[0]
    button = Qt.LeftButton if button is None else button
    _send(v, "release", q, button, Qt.NoButton)
    APP.processEvents()


def _click_window(v, a, b, before_click=None):
    """A window clicked corner to corner, at pixels a and b (a drag from an empty spot is a
    lasso at once: the owner, Dec 9 2026); before_click() with the cursor at b."""
    _click(v, a)
    _move(v, b)
    if before_click is not None:
        before_click()
    _click(v, b)


def _drag_path(v, a, b, steps=24, button=None, before_release=None):
    Qt, QPoint, QPointF, QTest = _qt()
    button = Qt.LeftButton if button is None else button
    _press(v, a, button)
    for i in range(1, steps + 1):
        _move(v, QPoint(round(a.x() + (b.x() - a.x()) * i / steps),
                        round(a.y() + (b.y() - a.y()) * i / steps)), button)
    if before_release is not None:
        before_release()
    _release(v, b, button)


def lights_what_it_selects(v, want):
    """With the window or lasso at its last corner, what it lights is what it then selects
    (0.34.12: past 3,000 objects in its reach it lit nothing, the owner, Dec 8 2026), as long
    as no more than view.PREVIEW_LIMIT objects are in its reach (past that it waits)."""
    w = v._window
    if w is None:
        return
    if w.get("pending"):
        v._preview_due()                    # (a slow preview, worked out a moment later)
    if v._window_ids(v.cursor, limit=V.PREVIEW_LIMIT) is None:
        BC.CHECKED["a window past the preview limit: not lit"] += 1
        return
    assert set(v._preview) == set(want), "the window lights %d, selects %d" % (
        len(v._preview), len(want))
    BC.CHECKED["a window lights what it selects"] += 1


def mouse_window(v, rnd, click_click=False):
    """A window or crossing dragged (or clicked corner to corner) with the mouse selects what
    every object, checked one by one, says it must."""
    Qt, QPoint, QPointF, QTest = _qt()
    if v.cmd is not None:
        v.cancel()
    v.set_selection(set())
    APP.processEvents()
    a = _empty_spot(v, rnd)
    if a is None:
        return
    b = QPoint(rnd.randint(5, v.width() - 5), rnd.randint(5, v.height() - 5))
    if abs(b.x() - a.x()) < 8:
        return
    wa, wb = v.to_world(QPointF(a)), v.to_world(QPointF(b))
    want = BC.expected_window(v, wa, wb)
    if click_click:
        _press(v, a)
        _release(v, a)
        _move(v, b)
        assert v._window is not None, "a click on an empty spot didn't start a window"
        lights_what_it_selects(v, want)
        _press(v, b)
        _release(v, b)
    else:
        # (dragged from an empty spot, however straight: a lasso at once, the owner, Dec 9
        # 2026, "it should automatically go to lasso mode"; what it selects worked out from
        # the lasso's own points, a few nearly on a line: the window between its ends only
        # while it has fewer than three)
        def lasso_now():
            w = v._window
            assert w is not None and w.get("bent"), \
                "a drag from an empty spot is a window, not a lasso"
            lasso = list(w["lasso"] or [])
            if len(lasso) >= 3:
                want.clear()
                want.update(BC.expected_lasso(v, lasso + [wb], w["crossing"]))
            lights_what_it_selects(v, want)
        _drag_path(v, a, b, before_release=lasso_now)
    got = v.selection()
    assert got == want, "%s %s selected %d, not %d (extra %s, missing %s)" % (
        "click-click" if click_click else "dragged",
        "crossing" if wb[0] < wa[0] else "window", len(got), len(want),
        sorted(got - want)[:5], sorted(want - got)[:5])
    BC.CHECKED["click-click window" if click_click else "a straight drag from an empty spot: "
               "a lasso"] += 1
    v.set_selection(set())


def mouse_blank_press(v, rnd):
    """A press where nothing is drawn (no pixel of any object within the pickbox) starts a
    window, as in AutoCAD; only a text's box picks the text (the owner: "I was clicking in a
    hatch... in Autocad, it let me draw a select rectangle from the same spot")."""
    Qt, QPoint, QPointF, QTest = _qt()
    if v.cmd is not None:
        v.cancel()
    v.set_selection(set())
    APP.processEvents()
    grid = v.grid_on
    v.grid_on = False
    hatches = [e for e in v.sheet().entities.values() if isinstance(e, M.Hatch)
               and not e.solid() and BC.selectable(v, e)]
    if hatches and rnd.random() < 0.5:
        # (inside a hatch, zoomed in until the gaps between its lines are wider than the pickbox
        # each side: where the owner pressed)
        h = rnd.choice(hatches)
        b = h.bbox()
        v.scale = max(v.scale, 40.0 / max(h.spacing, 1e-6))
        v.center = (rnd.uniform(b[0], b[2]), rnd.uniform(b[1], b[3]))
        v.update()
    try:
        q = BC.blank_spot(v, rnd)
        if q is None:
            return
        _blank_press_at(v, q)
    finally:
        v.grid_on = grid
        v.update()


def _blank_press_at(v, q):
    Qt, QPoint, QPointF, QTest = _qt()
    from kanzonascad.view import PICKBOX
    wp = v.to_world(QPointF(q))
    _press(v, q)
    started = v._window is not None
    picked = set(v.sel)
    _release(v, q)
    if v._window is not None:
        v._window = None                    # (the click's window: let it go)
        v._preview = set()
    if not started:
        r = PICKBOX / v.scale
        s = v.sheet()
        bad = [s.entities[i] for i in picked if i in s.entities
               and not BC.text_under(v, s.entities[i], wp, r)]
        assert not bad, "a press where nothing is drawn picked %s instead of starting a " \
            "window" % [e.kind + (" " + e.pattern if isinstance(e, M.Hatch) else "")
                        for e in bad[:3]]
    BC.CHECKED["press on blank"] += 1
    v.set_selection(set())
    v.update()


def mouse_lasso(v, rnd):
    """A lasso dragged round a loop selects what every object says it must (window lasso
    dragged to the right first, crossing lasso to the left)."""
    Qt, QPoint, QPointF, QTest = _qt()
    if v.cmd is not None:
        v.cancel()
    v.set_selection(set())
    a = _empty_spot(v, rnd)
    if a is None:
        return
    cx = rnd.randint(v.width() // 4, 3 * v.width() // 4)
    cy = rnd.randint(v.height() // 4, 3 * v.height() // 4)
    rx, ry = rnd.randint(60, v.width() // 3), rnd.randint(60, v.height() // 3)
    way = rnd.choice([1, -1])
    path = [a]
    for i in range(1, 25):
        t = way * 2 * math.pi * i / 24
        path.append(QPoint(int(cx + rx * math.cos(t)), int(cy + ry * math.sin(t))))
    _press(v, a)
    for q in path[1:]:
        _move(v, q, Qt.LeftButton)
    w = v._window
    if w is None:
        return
    lasso, crossing, bent = list(w["lasso"] or []), w["crossing"], w.get("bent")
    end = path[-1]
    we = v.to_world(QPointF(end))
    if lasso and len(lasso) >= 3 and bent:
        want = BC.expected_lasso(v, lasso + [we], crossing)
    else:
        want = BC.expected_window(v, v.to_world(QPointF(a)), we)
    _release(v, end)
    got = v.selection()
    assert got == want, "lasso (%s) selected %d, not %d (extra %s, missing %s)" % (
        "crossing" if crossing else "window", len(got), len(want), sorted(got - want)[:5],
        sorted(want - got)[:5])
    BC.CHECKED["lasso" if lasso and bent else "lasso as window"] += 1
    v.set_selection(set())


def moved_through_pin(s, before, d):
    """Worked out from the objects: True when a wire of before ({id: the object before a
    Move or drag of them by d}) moved by d runs through a symbol's pin (one moved with it, or
    left) that it didn't touch before, not at its own ends."""
    k = s.k()
    pins = []
    for x in s.inserts():
        dd = d if x.id in before else (0.0, 0.0)
        pins += [((q[0] + dd[0], q[1] + dd[1]), q) for _n, q in x.pin_points()]

    def lies_on(pts, q, ends=True):
        return any(G.dist_to_segment(q, a, b) <= 1e-6 * max(1.0, k) for a, b in
                   zip(pts, pts[1:])) and (ends or all(
                       G.dist(q, y) > 1e-6 * max(1.0, k) for y in (pts[0], pts[-1])))
    for w in before.values():
        if isinstance(w, M.Wire):
            moved = [(x + d[0], y + d[1]) for x, y in w.points]
            if any(lies_on(moved, q, False) and not lies_on(w.points, q0) for q, q0 in pins):
                return True
    return False


def mouse_drag(v, rnd):
    """Selected objects dragged by one of them move exactly as far as the mouse did (with Snap
    on, that rounded to whole snap steps)."""
    Qt, QPoint, QPointF, QTest = _qt()
    if v.cmd is not None:
        v.cancel()
    s = v.sheet()
    ents = [e for e in s.entities.values() if BC.selectable(v, e)
            and not isinstance(e, (M.WireCross,))]
    if not ents:
        return
    sel = rnd.sample(ents, min(len(ents), rnd.randint(1, 4)))
    v.set_selection({e.id for e in sel})
    APP.processEvents()
    start = None
    for e in sel:
        for line in e.outline()[:3]:
            for p0, p1 in zip(line, line[1:]):
                q = (p0[0] + (p1[0] - p0[0]) / 3, p0[1] + (p1[1] - p0[1]) / 3)
                px = v.to_screen(q)
                if not (5 < px.x() < v.width() - 5 and 5 < px.y() < v.height() - 5):
                    continue
                pp = QPoint(round(px.x()), round(px.y()))
                hit = v.pick_entity(v.to_world(QPointF(pp)))
                if hit is not None and hit.id in v.sel and v.grip_at(QPointF(pp)) is None:
                    start = pp
                    break
            if start:
                break
        if start:
            break
    if start is None:
        v.set_selection(set())
        return
    end = QPoint(min(max(5, start.x() + rnd.randint(-120, 120)), v.width() - 5),
                 min(max(5, start.y() + rnd.randint(-120, 120)), v.height() - 5))
    if abs(end.x() - start.x()) + abs(end.y() - start.y()) < 12:
        v.set_selection(set())
        return
    before = {i: s.entities[i].bbox() for i in v.sel}
    # (a contact block dragged onto or off its operator's dashed line hides or shows its tag,
    # 0.19.10, so its box changes size: its place is checked instead)
    was_at = {i: (s.entities[i].pos, s.entities[i].hidden, s.entities[i].attrs.get(STRIPGRP),
                  (s.entities[i].angle, s.entities[i].mirror, s.entities[i].scale))
              for i in v.sel if isinstance(s.entities[i], M.Insert)}
    # (a ladder dragged past another is numbered on from it, and its box takes the numbers'
    # widths: its rails are checked instead, as Move's check, seed 4401)
    rails = {i: (s.entities[i].a, s.entities[i].b) for i in v.sel
             if isinstance(s.entities[i], M.Ladder)}
    w0, w1 = v.to_world(QPointF(start)), v.to_world(QPointF(end))
    d = (w1[0] - w0[0], w1[1] - w0[1])
    # wires and symbols with pins are dragged with Snap on, as they are drawn (a freehand drag
    # can leave a wire end a hair from another: the user's doing, not the program's, and the
    # near-miss check would blame the program): then they go whole snap steps; anything else
    # freehand half the time, exactly as far as the mouse
    joins = any(isinstance(e, M.Wire) or (isinstance(e, M.Insert) and e.defn is not None and
                                          e.defn.pins) for e in sel)
    snap = joins or rnd.random() < 0.5
    was = v.snap_on
    v.snap_on = snap
    if snap:
        k = v.snap_spacing
        d = (round(d[0] / k) * k, round(d[1] / k) * k)
        if d == (0.0, 0.0):
            v.snap_on = was
            v.set_selection(set())
            return
    ents_before = {i: s.entities[i] for i in v.sel}
    crosses = moved_through_pin(s, ents_before, d)
    doc = norm(v.project.to_dict())
    msgs = []
    v.messaged.connect(msgs.append)
    try:
        _drag_path(v, start, end, steps=10)
    finally:
        v.snap_on = was
        v.messaged.disconnect(msgs.append)
    # (a plain drag refuses a wire's run through a pin, as Move does: the owner, Dec 9 2026;
    # worked out here from the objects, not from the program's answer)
    refused = any("would pass through pin" in m for m in msgs)
    assert refused == crosses, "a drag %s, yet a dragged wire %s through a pin" % (
        "refused" if refused else "made", "runs" if crosses else "doesn't run")
    if refused:
        assert norm(v.project.to_dict()) == doc, "a drag refused, yet the drawing changed"
        BC.CHECKED["drag refused: a wire's run through a pin"] += 1
        v.set_selection(set())
        return
    tol = 1e-6 * max(1.0, max(abs(c) for b in before.values() for c in b))
    regrouped = False
    for i, b in before.items():
        e = s.entities.get(i)
        assert e is not None, "a dragged object is gone"
        nb = e.bbox()
        if i in was_at and isinstance(e, M.Insert) and e.hidden != was_at[i][1]:
            pos, hid = was_at[i][:2]
            assert set(e.hidden) ^ set(hid) == {"TAG"} and e.defn is not None and \
                e.defn.prefix in XR.LINKED, \
                "dragging %s changed what it shows: %r to %r" % (e.block, hid, e.hidden)
            assert all(abs(e.pos[k] - pos[k] - d[k]) <= tol + 1e-9 for k in range(2)), \
                "dragged %s by %s, it moved %s" % (e.block, d, (e.pos[0] - pos[0],
                                                                e.pos[1] - pos[1]))
            BC.CHECKED["drag: a contact block's tag on or off its dashed line"] += 1
            continue
        if i in was_at and isinstance(e, M.Insert) and e.attrs.get(STRIPGRP) != was_at[i][2]:
            # (0.31.1: a terminal dragged into or out of a group of its strip shows the strip's
            # tag or only its number, so its box changes size (the battery, seed 604, step 185:
            # TB102-29 dragged out of its row showed TB102 again, its box 0.40" wide to 1.47"):
            # its place is checked instead, and what it shows by strip_groups_right)
            pos, _hid, _grp, how = was_at[i]
            assert all(abs(e.pos[k] - pos[k] - d[k]) <= tol + 1e-9 for k in range(2)) and \
                (e.angle, e.mirror, e.scale) == how, "dragged %s by %s, it moved %s" % (
                    e.block, d, (e.pos[0] - pos[0], e.pos[1] - pos[1]))
            regrouped = True
            BC.CHECKED["drag: a terminal into or out of its strip's group"] += 1
            continue
        if i in rails:
            for q0, q1 in zip(rails[i], (e.a, e.b)):
                assert all(abs(q1[k] - q0[k] - d[k]) <= tol + 1e-9 for k in range(2)), \
                    "dragged a ladder by %s, its rails moved %s" % (d, (q1[0] - q0[0],
                                                                       q1[1] - q0[1]))
            continue
        assert all(abs(nb[k] - b[k] - d[k % 2]) <= tol + 1e-9 for k in range(4)), \
            "dragged %s by %s, it moved %s (its box %s to %s)" % (
                e.kind, d, (nb[0] - b[0], nb[1] - b[1]), b, nb)
    if regrouped:
        BC.strip_groups_right(v.project)
    BC.CHECKED["drag"] += 1
    v.set_selection(set())


def mouse_pan(v, rnd):
    """Dragging with the middle button keeps the point grabbed under the mouse."""
    Qt, QPoint, QPointF, QTest = _qt()
    a = QPoint(rnd.randint(5, v.width() - 5), rnd.randint(5, v.height() - 5))
    b = QPoint(rnd.randint(5, v.width() - 5), rnd.randint(5, v.height() - 5))
    grabbed = v.to_world(QPointF(a))
    _drag_path(v, a, b, steps=8, button=Qt.MiddleButton)
    now = v.to_world(QPointF(b))
    tol = 1e-6 * max(1.0, abs(grabbed[0]) + abs(grabbed[1]))
    assert G.dist(grabbed, now) <= tol + 2.0 / v.scale, \
        "panning lost the point grabbed: %s now under %s" % (grabbed, now)
    BC.CHECKED["pan"] += 1


# ---- 1. random editing -------------------------------------------------------------------------
# Drawings kept to a realistic size (the owner's choice, Nov 2026, asked: "cap to realistic
# drawings"): sheets no bigger than 1:100 (MAX_K) and drawing within about 10,000 inches of the
# origin (FAR). Before, Fit's scale grew with the drawing and each clear spot went 20 scales
# past it, until sheets of 1:68,593 had wires 500,000 inches out, where a slanted wire's chance
# crossing left 0.001" gaps that no real drawing has. Every check is as strict as before.
FAR = 1e4
UNREAD = object()       # (a Properties panel field the battery doesn't read from the model)
MAX_K = 100.0


def fan_lines(new, ms, q, u, k, cable=None, jacket=True):
    """Checks the lines Fan in/out drew from its markers ms ({number: point}) to the cable's
    point q (u: the way toward it, along x or y), worked out from the markers and q, not from
    fans.py (the owner, Dec 12 2026, from a harness drawing: "the wires are kind of wavy going
    in, and then there's a rectangle with a hatch inside that looks like cable insulation, and
    then it would go to just one wire"): one line from each marker to q, never going back,
    straight on from its marker, then curving in: all starting to curve level with each other,
    each bending one way and then the other at most (an S, no wiggles), turning less than 30
    degrees at any corner (a curve, not corners), closing on q from one side only and
    arriving on the way toward q. When q isn't ahead of the markers, straight lines. Then the
    jacket from q on the way u, upright, with the cable's name, and the cable's one line on
    from its far end. Returns "curved" or "straight"."""
    A = lambda p: p[0] * u[0] + p[1] * u[1]
    B = lambda p: -p[0] * u[1] + p[1] * u[0]
    paths, tails = {}, []
    for e in new:
        if isinstance(e, M.Wire) or not isinstance(e, (M.Line, M.Polyline)):
            continue
        pts = [e.p1, e.p2] if isinstance(e, M.Line) else list(e.points)
        n = next((n for n, m in ms.items() if G.dist(m, pts[0]) < 1e-9), None)
        if n is None:
            tails.append(pts)
            continue
        assert n not in paths, "two lines from marker %s" % n
        assert G.dist(pts[-1], q) < 1e-6, "marker %s's line ends off the cable's point" % n
        paths[n] = pts
    assert set(paths) == set(ms), "markers without a line: %s" % sorted(set(ms) - set(paths))
    how = "straight"
    if A(q) <= max(A(m) for m in ms.values()) + 1e-6 * k:
        assert all(len(ps) == 2 for ps in paths.values()), \
            "q isn't ahead of the markers, yet not straight lines"
    else:
        how = "curved"
        starts = set()
        for n, ps in paths.items():
            m, eps = ms[n], 1e-9 * k
            for a, b in zip(ps, ps[1:]):
                assert A(b) - A(a) > -eps, "marker %s's line goes back" % n
                # (closing on q from one side: never past it, never away from it)
                assert abs(B(b) - B(q)) <= abs(B(a) - B(q)) + eps and \
                    (B(b) - B(q)) * (B(a) - B(q)) >= -eps * eps, \
                    "marker %s's line wanders off q's side" % n
            if abs(B(m) - B(q)) <= eps:
                continue                # (level with q: straight in)
            assert abs(B(ps[1]) - B(m)) < eps, "marker %s's line doesn't start straight" % n
            starts.add(round(A(ps[1]) / k, 6))
            turns = []
            for a, b, c in zip(ps, ps[1:], ps[2:]):
                d1 = (b[0] - a[0], b[1] - a[1])
                d2 = (c[0] - b[0], c[1] - b[1])
                cross = d1[0] * d2[1] - d1[1] * d2[0]
                dot = d1[0] * d2[0] + d1[1] * d2[1]
                assert dot > math.cos(math.radians(30.0)) * math.hypot(*d1) * math.hypot(*d2), \
                    "marker %s's line has a corner (a turn of 30 degrees or more)" % n
                if abs(cross) > 1e-12 * k * k:
                    turns.append(cross > 0)
            assert sum(1 for x, y in zip(turns, turns[1:]) if x != y) <= 1, \
                "marker %s's line wiggles" % n
            # (arriving on the way toward q: its last piece at most half as steep as its
            # steepest, flattening out into q)
            slope = [abs(B(b) - B(a)) / max(A(b) - A(a), 1e-300) for a, b in zip(ps, ps[1:])]
            assert slope[-1] <= 0.5 * max(slope), "marker %s's line comes in sideways" % n
        assert len(starts) <= 1, "the lines don't start curving level: %s" % sorted(starts)
    jk = [e for e in new if fans.is_jacket(e)]
    if not jacket:
        # (0.37.7: one jacket of a cable a sheet: on a sheet with one already, the lines only)
        assert not jk and not tails, "a second jacket of the cable on a sheet: %d, %d lines" % (
            len(jk), len(tails))
        return how
    assert len(jk) == 1, "%d cable jackets" % len(jk)
    j = jk[0]
    ang = math.radians(j.angle % 360.0)
    ends = [j.pos, (j.pos[0] + math.cos(ang) * fans.JACKET_L,
                    j.pos[1] + math.sin(ang) * fans.JACKET_L)]
    want = [q, (q[0] + u[0] * fans.JACKET_L, q[1] + u[1] * fans.JACKET_L)]
    assert any(G.dist(ends[0], a) < 1e-6 and G.dist(ends[1], b) < 1e-6
               for a, b in (want, want[::-1])), "the jacket isn't from q on the way in"
    # (its texts upright: across, or reading up)
    assert j.angle % 360.0 in (0.0, 90.0), "the jacket turned %r" % j.angle
    if cable is not None:
        assert j.attrs.get("CABLE") == cable, "the jacket of %r" % j.attrs.get("CABLE")
    far = (q[0] + u[0] * fans.JACKET_L, q[1] + u[1] * fans.JACKET_L)
    assert len(tails) == 1 and G.dist(tails[0][0], far) < 1e-6 and \
        A(tails[0][-1]) > A(far) and abs(B(tails[0][-1]) - B(far)) < 1e-6, \
        "no cable line on from the jacket's far end: %r" % tails
    return how


def random_editing(log, out, ops, seed, drawing=None):
    """drawing: a DXF, DWG or project to start from (the owner's own drawings, on their
    computer: they never go in the repository) instead of an empty project. The same seed
    gives the same run on any computer (same_everywhere)."""
    from kanzonascad.main_window import MainWindow
    # (the questions it answers at random are put on the window's class: put back after, so
    # tests run after it in the same process ask as the program does)
    asks = {k: MainWindow.__dict__[k] for k in ("ask_tag_digits", "ask_wire_digits",
                                                "ask_convert_dashed")}
    try:
        with same_everywhere(seed):
            return _random_editing(log, out, ops, seed, drawing)
    finally:
        for k, f in asks.items():
            setattr(MainWindow, k, f)


def _kept_asked_outside_a_step(win):
    """MainWindow.ask_terminal_taken answering "keep", checking it is never asked with a step
    open: the box waits for an answer, and a step left half done while it does is how the
    owner's program may have closed on him twice (0.36.9: the Properties panel asked from
    inside its step)."""
    def ask(_name, _where, _free):
        v = win.view()
        assert v is None or not v.project._edits_open, \
            "asked whether to keep terminal number %s with a step open" % _name
        BC.CHECKED["a used terminal number asked with no step open"] += 1
        return "keep"
    return ask


def _random_editing(log, out, ops, seed, drawing=None):
    rnd = random.Random(seed)
    crnd = random.Random(seed * 7919 + 1)
    BC.CHECKED.clear()           # (the checks' own: the steps stay the same)
    win, v = window()
    # (0.36.10: Number tags automatically, on for File > New, off for a project from before:
    # half the seeds start with it on, by a number of their own so the steps stay as they
    # were; op_tags_auto turns it off and on)
    v.project.settings["tags_auto"] = random.Random(seed * 13 + 5).random() < 0.5
    # (0.34.6: a terminal number typed that its strip holds asks whether to take the lowest
    # free one instead; kept, as before, outside op_terminal_taken, which answers each way)
    win.ask_terminal_taken = _kept_asked_outside_a_step(win)
    # (0.30.x: numbering past 99 devices of a letter on a page asks whether to switch the
    # project to three-digit tag counts; answered at random, with numbers of its own so the
    # steps stay as they were, and its outcome checked in op_tag_digits and as it comes)
    asked_digits = []
    drnd = random.Random(seed * 31 + 7)

    def ask_digits(_win, _project, full, _width):
        yes = drnd.random() < 0.5
        asked_digits.append((sorted(full), yes))
        return yes
    # (0.31: and past 99 (999) wires on a page whether to switch to three (four) digit wire
    # numbers; answered at random with numbers of its own too, checked in op_wire_digits)
    asked_wires = []
    wrnd = random.Random(seed * 37 + 11)

    def ask_wire_digits(_win, _project, pages, width):
        yes = wrnd.random() < 0.5
        asked_wires.append((sorted(pages), width, yes))
        return yes
    # (on the class: every window the battery opens on the project asks this way)
    type(win).ask_tag_digits = ask_digits
    type(win).ask_wire_digits = ask_wire_digits

    def asked_mark():
        return (len(asked_wires), len(asked_digits))

    def yes_since(mark):
        """How many Yes to more digits (wire numbers or tags) since mark (asked_mark()): each
        a step of Undo of its own after the edit that asked (0.31; the long battery, seed
        5482: a UDT placed, a field set in Properties)."""
        return sum(1 for a in asked_wires[mark[0]:] if a[2]) + \
            sum(1 for a in asked_digits[mark[1]:] if a[1])
    # (0.31.1: Update numbers asks whether to read terminals tagged TB901-1 as strip and
    # number; answered at random, its own numbers, checked in op_update_numbers)
    asked_dashed = []
    arnd = random.Random(seed * 41 + 13)

    def ask_dashed(_win, found):
        yes = arnd.random() < 0.6
        asked_dashed.append(yes)
        return yes
    type(win).ask_convert_dashed = ask_dashed
    digit_sheets = set()                # (the sheets op_tag_digits made)
    wire_sheets = set()                 # (and op_wire_digits)
    if drawing:
        closer = DialogCloser() if CLOSER is None else None
        try:
            win.open_path(drawing)
        finally:
            if closer is not None:
                closer.stop()
        APP.processEvents()
        v = win.view()
    fix_view(v)
    v.osnap_on = v.snap_on = v.polar_on = v.ortho_on = False
    p = v.project
    s = v.sheet()
    # where and how big the steps draw: near the origin at first; Far drawing moves it (an
    # imported drawing is far from the origin and big: up to 0.15.6 a window around one found
    # only its lower left 32", and the battery, drawing within 15" of the origin, never saw it)
    world = {"o": (0.0, 0.0), "k": 1.0}
    dump_at = int(os.environ["BATTERY_DUMP_AT"]) if os.environ.get("BATTERY_DUMP_AT") else None
    lib = win.library
    syms = ["Contact NO", "Contact NC", "Relay coil", "Pushbutton NO", "Pushbutton NC",
            # (0.28: numbered 17-18 and x5-x6 on their device; a pushbutton's contact block)
            "Contact NO timed close", "Contact NC timed open", "Pushbutton contact NC",
            "Pilot light", "Fuse", "Circuit breaker 1-pole", "Terminal", "Overload contact NC",
            "Disconnect 3-pole", "Fuses 3-pole", "Circuit breaker 3-pole",
            "Fused disconnect 3-pole", "Starter 3-pole", "Drive control terminals",
            # (0.19: PLC I/O modules drawn whole, a terminal a rung)
            "1734-IB8 module", "1734-OE4C module", "PLC digital output module, 16 points",
            # (0.19.1: IN/RTN channels; a module over two sheets, its continued piece a part
            # of it as a contact of its coil)
            "PLC analog input module, 4 channels IN/RTN",
            "PLC digital input module, 16 points, points 0-7",
            "PLC digital input module, points 8-15 continued",
            # (0.29: IEC symbols, and the Allen-Bradley ones)
            "Relay coil (IEC)", "Contact NO (IEC)", "Contact NC (IEC)",
            "Circuit breaker 3-pole (IEC)", "Motor protection circuit breaker 3-pole",
            "Overload relay, electronic 3-pole", "Selector switch 3-position",
            "Selector switch 3-position contact, closed right", "1769-IF4 module",
            # (0.31.1: the M12 connectors, their footprints among the built-in ones below)
            "M12 connector 5-pin A-coded", "M12 connector 4-pin D-coded"]
    syms = [n for n in syms if lib.get("symbol", n) is not None]
    start = norm(p.to_dict())
    counts = {}
    errors = []
    sample = sample_dxf(out)
    kinds = set()

    def pt():
        # on a 1/4" grid, mostly on a few rungs so things meet (moved and spread by `world`)
        if rnd.random() < 0.6:
            q = (rnd.randint(4, 60) * 0.25, rnd.choice([2, 3, 4, 5, 6, 7, 8]) * 1.0)
        else:
            q = (rnd.randint(4, 60) * 0.25, rnd.randint(4, 40) * 0.25)
        o, k = world["o"], world["k"]
        return (o[0] + q[0] * k, o[1] + q[1] * k)

    def fmt(q):
        return "%.12g,%.12g" % q       # (%g kept 6 digits: 12010.25 typed as 12010.2)

    def some(n=None):
        ents = list(s.entities.values())
        if not ents:
            return []
        k = n or rnd.randint(1, min(6, len(ents)))
        return rnd.sample(ents, min(k, len(ents)))

    def finish():
        if v.cmd is not None:
            v.cmd.enter()
        if v.cmd is not None:
            v.cancel()

    def op_wire():
        # (0.16: on the wire layer picked, else the sheet's default; 0.21: the default is the
        # sheet's own or the project's, and picking a layer that isn't a wire layer goes back
        # to it; worked out here from the names, not from wirelayers)
        if rnd.random() < 0.1:
            name = rnd.choice(["WIRE BROWN", "WIRE BLACK", None])
            if name is not None and name not in p.layers:
                with p.edit("layer") as ed:
                    ed.layer(name, None, M.Layer(name).to_dict())
            with p.edit("sheet wire layer") as ed:
                ed.sheet_meta(s, wire_layer=name)
            C.clear_wire_picks(v, s)
        if rnd.random() < 0.1:
            # (0.34.7: a sheet starts on the layer most of its wires are on, or its default)
            with p.edit("wire layer start") as ed:
                ed.project_settings({"wire_layer_start": rnd.choice(["most", "default"])})
        default = s.wire_layer if s.wire_layer in p.layers else (
            p.settings.get("wire_layer") or "WIRES")
        if p.settings.get("wire_layer_start") == "most":
            # (counted here: most wires on it, of as many the first in the layers' order; a
            # sheet with none on a wire layer starts on its default)
            from kanzonascad import wirelayers
            count = {}
            for w in s.wires():
                if wirelayers.is_wire_layer(p, w.layer):
                    count[w.layer] = count.get(w.layer, 0) + 1
            order = list(p.layers)
            if count:
                default = min(count, key=lambda n: (-count[n], order.index(n), n))
                BC.CHECKED["a sheet starts on the wire layer most of its wires are on"] += 1
        want = default
        if rnd.random() < 0.2:
            name = rnd.choice(["WIRE BROWN", "WIRE BLACK", "0"])
            if name not in p.layers:
                with p.edit("layer") as ed:
                    ed.layer(name, None, M.Layer(name).to_dict())
            v.current_layer = name
            C.set_wire_layer(v, name)
            want = name if name.startswith("WIRE") else default
            BC.CHECKED["wire layer picked, or back to the sheet's default"] += 1
        assert C.wire_layer(v) == want, (want, C.wire_layer(v))
        before = set(s.entities)
        old_wires = [list(map(tuple, w.points)) for w in s.wires()]
        v.run(C.WireCmd)
        a = pt()
        type_in(v, fmt(a))
        for _i in range(rnd.randint(1, 3)):
            if v.cmd is None:
                break
            b = pt()
            if b != a:
                v.input_text(fmt(b))
                a = b
        finish()
        v.current_layer = "0"
        C.set_wire_layer(v, "0")
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
        # (0.21: a wire, as a bus, ends on pins but never runs through one)
        bus_clear_of_pins(new, old_wires, "wire")
        if len(new) == 1 and not wires.pins_on(s, new[0].points[0]):
            # (a wire joined to another keeps the older's layer: only a wire on its own)
            if not any(wires.connects_at(s, q, exclude=new[0].id)
                       for q in (new[0].points[0], new[0].points[-1])):
                assert new[0].layer == want, "a wire drawn on %s went on %s" % (want,
                                                                              new[0].layer)
                BC.CHECKED["wire on the current layer"] += 1
        if len(new) == 1:
            # (0.19.7: a wire starting or ending on wires of one layer takes that layer,
            # whatever the current one; worked out from the wires touching its ends now)
            w = new[0]
            touched = set()
            for q in (w.points[0], w.points[-1]):
                for o in s.wires():
                    if o.id != w.id and o.touches(q, wires.TOL):
                        touched.add(o.layer)
            if len(touched) == 1:
                assert w.layer in touched, "a wire joined to %s went on %s" % (
                    touched.pop(), w.layer)
                BC.CHECKED["wire joined takes its layer"] += 1

    def clear_of_drawing(k):
        # a spot off on its own: just past the right of what is drawn (not hundreds of times
        # the scale away: on a 1:2000 sheet that was a million inches, and the wires later
        # steps drew out to it made every step crawl, the Linux build's seed 306)
        # None when that spot is past FAR inches: each spot is 20 scales past the drawing, a Fit
        # makes the scale bigger, and the next spot farther, until (CI's long run of 0.17, seed
        # 3151: a 1:259,482,614 sheet) the spot was 13 billion inches out, where doubles are
        # 2e-6" apart, coarser than the program's tolerance, and a pin can't be put exactly on a
        # wire: no drawing is that big, and these steps, which check exact places, skip it)
        bb = s.extents()
        x = (bb[2] if bb is not None else world["o"][0]) + 20.0 * k
        got = (round((x + rnd.randint(0, 40) * k) / 0.25) * 0.25,
               round((world["o"][1] + rnd.randint(0, 40) * k) / 0.25) * 0.25)
        if max(abs(got[0]), abs(got[1])) + 100.0 * k > FAR:
            BC.CHECKED["clear spot too far out to be exact: skipped"] += 1
            return None
        return got

    def op_wire_around():
        # (0.16.7: a wire to a pin on the far side of a symbol goes round it, not through it,
        # and arrives straight out of the pin's side; off on its own, far from everything)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        name = rnd.choice(["Drive control terminals", "Disconnect 3-pole", "Relay coil",
                           "Fuses 3-pole", "Variable frequency drive", "Motor 3-phase",
                           "1734-IB8 module"])
        if rnd.random() < 0.3:
            # (0.22.1: the preset's layers in, so a wire to a drive's, motor's or PLC point's pin
            # takes its voltage's layer)
            with p.edit("preset") as ed:
                wirelayers.add_preset(ed, p)
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", name), {})
        for _i in range(rnd.randint(0, 3)):
            v.input_text("R")
        v.input_text(fmt(o))
        finish()
        got = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(got) != 1:
            return
        e = got[0]
        bb = wires.body_box(e)
        pin_name, pin = rnd.choice(e.pin_points())
        # from beyond the edge across from the pin's side, a fair way off (outside the
        # symbol: turned, a point worked out across its middle was inside it, seed 31)
        sides = [(abs(pin[0] - bb[0]), "left"), (abs(pin[0] - bb[2]), "right"),
                 (abs(pin[1] - bb[1]), "bottom"), (abs(pin[1] - bb[3]), "top")]
        side = min(sides)[1]
        off = rnd.choice([-1, 1]) * 0.5 * k
        a = {"left": (bb[2] + 2.0 * k, pin[1] + off), "right": (bb[0] - 2.0 * k, pin[1] + off),
             "bottom": (pin[0] + off, bb[3] + 2.0 * k),
             "top": (pin[0] + off, bb[1] - 2.0 * k)}[side]
        # (the far end on the quarter-inch grid, as clicked with Snap on: the outline's edge
        # isn't on it, as Bus around's seed 4421)
        g = 0.25 * k
        a = (round(a[0] / g) * g, round(a[1] / g) * g)
        before = set(s.entities)
        v.run(C.WireCmd)
        type_in(v, fmt(a), fmt(pin))
        finish()
        new = [w for i, w in s.entities.items() if i not in before and isinstance(w, M.Wire)]
        # (on it as the program joins: within TOL; the point is typed with 12 digits, so a
        # pin at 6.000000000000001 is typed 6, seed 8)
        mine = [w for w in new if min(G.dist(pin, w.points[0]), G.dist(pin, w.points[-1]))
                <= wires.TOL]
        assert mine, "the wire to %s's pin %s didn't end on it" % (name, pin_name)
        w = mine[0]
        assert not wires._crosses(w.points, [(e, bb)]), \
            "a wire to %s's pin %s ran through it: %s" % (name, pin_name, w.points)
        BC.CHECKED["wire goes around a symbol"] += 1
        # (0.22.1: a wire on its own ending on a pin takes the layer the pin's kind gives,
        # when the project has it; worked out here from the symbol's name and the pin's, not
        # from autolayer)
        far = w.points[0] if G.dist(pin, w.points[-1]) <= wires.TOL else w.points[-1]
        if len(new) == 1 and not wires.connects_at(s, far, exclude=w.id) and \
                not wires.pins_on(s, far):
            want = None
            if name in ("Variable frequency drive", "Motor 3-phase"):
                want = "480V GRN" if pin_name.startswith("PE") else (
                    "480V BLK" if pin_name[:1] in "LT" else None)
            elif name == "1734-IB8 module":
                want = "24VDC BLU"                  # (every terminal an input point)
            if want is None or want not in p.layers or \
                    not p.settings.get("wire_layer_auto", True):
                assert w.layer == C.wire_layer(v), \
                    "a wire to %s's pin %s went on %s" % (name, pin_name, w.layer)
            else:
                assert w.layer == want, "a wire to %s's pin %s went on %s, not %s" % (
                    name, pin_name, w.layer, want)
                BC.CHECKED["a wire to a drive's, motor's or PLC point's pin takes its layer"] += 1

    def op_wire_through():
        # (0.36.1, Benji: a wire drawn out of a pin takes the layer of the wire on the pin
        # across, on a symbol the current passes straight through; never a transformer's.
        # Worked out here from the symbol's and pins' names, not from autolayer)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        name = rnd.choice(["Disconnect 3-pole", "Fuses 3-pole", "Circuit breaker 3-pole",
                           "Contact NO", "Control transformer"])
        if rnd.random() < 0.5:
            with p.edit("preset") as ed:
                wirelayers.add_preset(ed, p)
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", name), {})
        for _i in range(rnd.randint(0, 3)):
            v.input_text("R")
        v.input_text(fmt(o))
        finish()
        got = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(got) != 1:
            return
        e = got[0]
        pairs = {"Contact NO": [("1", "2")],
                 "Control transformer": [("H1", "H2"), ("X1", "X2")]}.get(
            name, [("L%d" % i, "T%d" % i) for i in (1, 2, 3)])
        a, b = rnd.choice(pairs)
        if rnd.random() < 0.5:
            a, b = b, a
        pins = dict(e.pin_points())
        bb = wires.body_box(e)

        def out_of(q):
            sides = [(abs(q[0] - bb[0]), (-1, 0)), (abs(q[0] - bb[2]), (1, 0)),
                     (abs(q[1] - bb[1]), (0, -1)), (abs(q[1] - bb[3]), (0, 1))]
            d = min(sides)[1]
            g = 0.25 * k
            return (round((q[0] + d[0] * 1.5 * k) / g) * g, round((q[1] + d[1] * 1.5 * k) / g) * g)

        lays = [n for n in p.layers if wirelayers.is_wire_layer(p, n)]
        if not lays:
            return
        before = set(s.entities)
        v.run(C.WireCmd)
        type_in(v, fmt(out_of(pins[a])), fmt(pins[a]))
        finish()
        new = [w for i, w in s.entities.items() if i not in before and isinstance(w, M.Wire)]
        ins = [w for w in new if min(G.dist(pins[a], w.points[0]),
                                     G.dist(pins[a], w.points[-1])) <= wires.TOL]
        if len(new) != 1 or not ins:
            BC.CHECKED["wire layer through a symbol: the wire in didn't land alone: skipped"] += 1
            return
        lay = rnd.choice(lays)
        with p.edit("Properties") as ed:
            ed.change(s, ins[0].copy(layer=lay))
        before = set(s.entities)
        far = out_of(pins[b])
        v.run(C.WireCmd)
        type_in(v, fmt(pins[b]), fmt(far))
        finish()
        new = [w for i, w in s.entities.items() if i not in before and isinstance(w, M.Wire)]
        if len(new) != 1 or wires.connects_at(s, new[0].points[-1], exclude=new[0].id) or \
                wires.pins_on(s, new[0].points[-1]) or \
                G.dist(new[0].points[0], pins[b]) > wires.TOL:
            BC.CHECKED["wire layer through a symbol: the wire out ran into something: "
                       "skipped"] += 1
            return
        auto = p.settings.get("wire_layer_auto", True)
        if name == "Control transformer":
            want = {"H1": "480V BLK", "H2": "480V BLK", "X1": "120V RED",
                    "X2": "120V WHT"}[b]
            if not auto or want not in p.layers:
                want = C.wire_layer(v)
        else:
            want = lay if auto else C.wire_layer(v)
        assert new[0].layer == want, "a wire out of %s's pin %s (the wire on %s on %s) went " \
            "on %s, not %s" % (name, b, a, lay, new[0].layer, want)
        BC.CHECKED["a wire out of a pin takes the layer of the wire across (never a "
                   "transformer's)"] += 1

    def op_bus_around():
        # (0.16.7: a bus clicked across a symbol off on its own goes round it: none of its
        # wires runs through it)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        name = rnd.choice(["Drive control terminals", "Disconnect 3-pole", "Variable frequency drive"])
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", name), {})
        v.input_text(fmt(o))
        finish()
        got = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(got) != 1:
            return
        e = got[0]
        bb = wires.body_box(e)
        cy = (bb[1] + bb[3]) / 2
        # (clicked on the quarter-inch grid, as with Snap on: worked out from the symbol's
        # outline, the bus started at x.19444, and a wire moved later passed 0.0087" from it,
        # the near-miss check's seed 4421: that slop was the battery's, not the program's)
        g = 0.25 * k
        a = (round((bb[0] - 3.0 * k) / g) * g, round((cy + rnd.choice([-1, 1]) * 0.25 * k) / g) * g)
        b = (round((bb[2] + 3.0 * k) / g) * g, a[1])
        before = set(s.entities)
        said = []
        v.message = lambda text: said.append(text)
        try:
            v.run(C.BusCmd)
            width = max(0, v.cmd.count - 1) * v.cmd.spacing
            if rnd.random() < 0.5:
                v.input_text("F")
            v.input_text(fmt(a))
            if v.cmd is not None:
                v.input_text(fmt(b))
            finish()
        finally:
            del v.message
        new = [w for i, w in s.entities.items() if i not in before and isinstance(w, M.Wire)]
        through = [w.points for w in new if wires._crosses(w.points, [(e, bb)])]
        assert not through, "a bus across %s ran through it: %s" % (name, through[:1])
        if not new:
            # (0.21.3: a bus far wider than the 3" clicked beside the symbol, its other wires
            # already past it, has no way round: it says so and draws nothing, not through it,
            # seed 433; a bus that fits must go round)
            assert width >= 3.0 * k, "a %g\" wide bus didn't go round %s" % (width, name)
            assert any("can't go round" in t for t in said), \
                "a bus too wide to go round %s drew nothing and said nothing" % name
            BC.CHECKED["bus too wide to go round says so"] += 1
            return
        BC.CHECKED["bus goes around a symbol"] += 1

    def op_wire_run():
        # (0.16.7: a run of wire dragged sideways by its middle grip: it is where it was
        # dragged, and every pin that had a wire on it still has one)
        cands = []
        for w in s.wires():
            for i, (a, b) in enumerate(zip(w.points, w.points[1:])):
                if (abs(a[0] - b[0]) < 1e-9) != (abs(a[1] - b[1]) < 1e-9):
                    cands.append((w, i))
        if not cands:
            return
        w, i = rnd.choice(cands)
        a, b = w.points[i], w.points[i + 1]
        wired = {q for e in s.inserts() for _n, q in e.pin_points() if wires.pins_on(s, q) and
                 any(x.touches(q) for x in s.wires())}
        to = pt()
        # (a pin on the run's middle or a corner of it: refused, the wire left as it was;
        # worked out here from the pins, seeds 11 and 23)
        # (or a pin or a wire's end on the part of a run beside it that gets shorter: seed 31,
        # a run dragged past the end of the long run beside it, which had two pins on it)
        horiz0 = abs(a[1] - b[1]) < 1e-9
        dd = (0.0, to[1] - a[1]) if horiz0 else (to[0] - a[0], 0.0)
        pins_all = [q for e in s.inserts() for _n, q in e.pin_points()]

        def held(x, k, seen):
            """Is run k of wire x kept from moving: a pin on it (not x's own end), a pin or a
            wire's end on the part of a run beside it that the move shortens, or the same on
            a wire carrying it straight on, which moves with it (seed 8: a pin on the wire
            carrying the run on)."""
            p0, p1 = x.points[k], x.points[k + 1]
            n = len(x.points) - 1
            if any(G.dist_to_segment(q, p0, p1) <= 1e-6 and
                   not (k == 0 and G.dist(q, p0) <= 1e-6) and
                   not (k + 1 == n and G.dist(q, p1) <= 1e-6) for q in pins_all):
                return True
            for j, c in ((k - 1, k), (k + 2, k + 1)):
                if not 0 <= j <= n:
                    continue
                f, old = x.points[j], x.points[c]
                nw = (old[0] + dd[0], old[1] + dd[1])
                spots = pins_all + [q for y in s.wires() if y.id != x.id
                                    for q in (y.points[0], y.points[-1])]
                if any(G.dist(q, old) > 1e-6 and G.dist_to_segment(q, f, old) <= 1e-6 and
                       G.dist_to_segment(q, f, nw) > 1e-6 for q in spots):
                    return True
            for y in s.wires():
                if y.id in seen:
                    continue
                for end in (0, -1):
                    e = y.points[end]
                    nb = y.points[1] if end == 0 else y.points[-2]
                    if (G.dist(e, p0) <= 1e-6 or G.dist(e, p1) <= 1e-6) and \
                            G.dist_to_segment(nb, p0, p1) > 1e-6 and \
                            ((abs(nb[0] - e[0]) < 1e-6) if dd[0] != 0.0 else
                             (abs(nb[1] - e[1]) < 1e-6)):
                        if held(y, 0 if end == 0 else len(y.points) - 2, seen | {x.id}):
                            return True
                        break
            return False
        pinned = held(w, i, {w.id})
        v.set_selection(set())
        v.run(C.GripCmd, w, len(w.points) + i)
        v.input_text(fmt(to))
        finish()
        if w.id not in s.entities:
            return                      # (cleaned up into another wire)
        if pinned:
            if s.entities[w.id].points == w.points:
                BC.CHECKED["wire run with a pin on it left"] += 1
                return
            # (a wire carrying it on may have had the pin: then nothing moved either)
            assert False, "a run with a pin on it was moved: %s" % s.entities[w.id].points
        if s.entities[w.id].points == w.points:
            # (refused, as it must be when the drag would leave a pin with no wire: a wire
            # tapping the run, a pin on its middle, followed past its other end, seed 6006;
            # worked out here from the drag the run would make and every pin by it)
            got = wires.segment_drag(s, w, i, to)
            if got is not None and any(wires.doubles_back(q) for q in got.values()):
                # (refused, as it must be: onto its own run beside it, the other way, the
                # wire would run back over itself, seed 704)
                BC.CHECKED["wire run that would fold the wire refused"] += 1
                return
            if got is not None:
                after_w = [M.Wire(pts) if x.id in got else x for x in s.wires()
                           for pts in [got.get(x.id)]]
                lost = [q for q in wired if not any(x.touches(q) for x in after_w)]
                if lost:
                    BC.CHECKED["wire run that would leave a pin refused"] += 1
                    return
                # (refused, as it must be when the run's new place, along the line through
                # to, would lie across a pin its wire didn't touch before (not at a wire's
                # end): it would wire that pin in, the owner, Dec 2026; worked out here from
                # every pin)
                c = 1 if horiz0 else 0
                across = []
                for x in s.wires():
                    if x.id not in got:
                        continue
                    q1 = got[x.id]
                    for u, v_ in zip(q1, q1[1:]):
                        if abs(u[c] - to[c]) > 1e-6 or abs(v_[c] - to[c]) > 1e-6:
                            continue
                        across += [q for q in pins_all
                                   if G.dist_to_segment(q, u, v_) <= 1e-6 and
                                   G.dist(q, q1[0]) > 1e-6 and G.dist(q, q1[-1]) > 1e-6 and
                                   not x.touches(q)]
                if across:
                    BC.CHECKED["wire run across a pin refused"] += 1
                    return
                # (refused, as it may be, when a leg the drag makes (a jog, a run beside it
                # stretched) would pass a pin its wire didn't touch before and no way round
                # it was found: the sweep, 0.32, seeds 5903 and 5909, runs dragged far, a leg
                # through a terminal's other pin; worked out here from every pin)
                legs = [q for x in s.wires() if x.id in got
                        for u, v_ in zip(got[x.id], got[x.id][1:]) for q in pins_all
                        if G.dist_to_segment(q, u, v_) <= 1e-6 and
                        G.dist(q, got[x.id][0]) > 1e-6 and G.dist(q, got[x.id][-1]) > 1e-6
                        and not x.touches(q)]
                if legs:
                    BC.CHECKED["wire run whose legs would cross a pin refused"] += 1
                    return
        horiz = abs(a[1] - b[1]) < 1e-9
        moved = any((abs(p[1] - to[1]) < 1e-9 and abs(q[1] - to[1]) < 1e-9) if horiz else
                    (abs(p[0] - to[0]) < 1e-9 and abs(q[0] - to[0]) < 1e-9)
                    for p, q in zip(s.entities[w.id].points, s.entities[w.id].points[1:]))
        assert moved, "a run dragged to %s isn't there: %s" % (to, s.entities[w.id].points)
        after = {q for e in s.inserts() for _n, q in e.pin_points() if
                 any(x.touches(q) for x in s.wires())}
        lost = wired - after
        assert not lost, "dragging a run left pins %s without their wire" % sorted(lost)[:3]
        BC.CHECKED["wire run dragged"] += 1

    def op_bus():
        # (0.16: started on a symbol's pins it takes them; S straight; L layers)
        if rnd.random() < 0.15:
            # (0.18.5: now and then with 45-degree leads at pins that already have a wire)
            with p.edit("leads") as ed:
                ed.project_settings({"wire_lead": not p.settings.get("wire_lead", False)})
        sides = []
        for e in s.inserts():
            for _n, q in e.pin_points():
                got = C.pin_side(s, q)
                if got is not None:
                    sides.append(got)
                    break
        ends, taps = [], []

        def end_or_pin_near(m, r=0.02):
            # (nor a click a hair from a wire's end or a pin, in the middle of a piece 1/64"
            # long: the tap 1/128" from that end, a near miss no user makes; seed 5808)
            box = (m[0] - r, m[1] - r, m[0] + r, m[1] + r)
            for e in s.query(box):
                qs = [e.points[0], e.points[-1]] if isinstance(e, M.Wire) else \
                    [q for _n, q in e.pin_points()] if isinstance(e, M.Insert) else []
                if any(G.dist(q, m) <= r for q in qs):
                    return True
            return False
        for w in s.wires():
            for q in (w.points[0], w.points[-1]):
                got = C.end_side(s, q)
                if got is not None:
                    ends.append((q, got))
            for a, b in zip(w.points, w.points[1:]):
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                got = C.tap_lines(s, m)
                # (a symbol's pin or a bus's end there too is what a click takes first: seed
                # 2793, a pin on the middle of a wire)
                if got is not None and C.pin_side(s, m) is None and C.end_side(s, m) is None \
                        and not end_or_pin_near(m):
                    taps.append((m, got))
            if len(ends) > 8 and len(taps) > 8:
                break
        before = set(s.entities)
        old_wires = [list(w.points) for w in s.wires()]
        before_dots = set(wires.junctions(s))
        cmd = v.run(C.BusCmd)
        side = None
        from_ends = from_taps = None
        what = rnd.random()
        if ends and what < 0.2:
            from_ends = rnd.choice(ends)
            a = from_ends[0]
        elif taps and what < 0.4:
            from_taps = rnd.choice(taps)
            a = from_taps[0]
        elif sides and rnd.random() < 0.5:
            a = rnd.choice(rnd.choice(sides)[0])
            # (the side of the pin clicked: two symbols overlapping can share a pin, and the
            # bus takes one of theirs)
            side = C.pin_side(s, a)
        else:
            # (the spacing 1/2" on paper, as a user types it: 0.5 on a 1:87 sheet is 0.0057" on
            # paper, and carried to the next bus, the same on paper, made a 1:1 one's wires
            # 0.0057" apart, the near-miss check's seed 4442: the battery's own slop)
            for t in (str(rnd.randint(2, 4)), "%r" % (0.5 * s.k())):
                if v.cmd is not None:
                    v.input_text(t)
            a = pt()
        if v.cmd is not None and rnd.random() < 0.3:
            v.input_text("S")
        if v.cmd is not None and rnd.random() < 0.3 and from_ends is None:
            cmd.layers = rnd.choice([ls for _t, ls in C.BUS_LAYERS])
        for q in (a, (a[0] + rnd.choice([-3, 3]), a[1] + rnd.choice([0, 0, -2, 2]))):
            if v.cmd is not None:
                v.input_text(fmt(q))
        finish()
        if from_ends is not None and len(s.wires()) and \
                not any(i in before and i not in s.entities for i in before):
            # a bus carried on from its open end: every old end carried on (joined, no dot)
            for q in from_ends[1][0]:
                assert wires.connects_at(s, q), "a carried-on bus left %s loose" % (q,)
                if tuple(q) not in before_dots:
                    assert tuple(q) not in set(wires.junctions(s)), \
                        "carrying a bus on put a dot at %s" % (q,)
                # (and no wire leaves an end straight back over the wire it carries on: two
                # wires from that end the same way, one drawn over the other; seed 43)
                legs = []
                for w in s.wires():
                    for e0, e1 in ((w.points[0], w.points[1]), (w.points[-1], w.points[-2])):
                        if G.dist(e0, q) <= 1e-9:
                            L = G.dist(e0, e1)
                            legs.append(((e1[0] - e0[0]) / L, (e1[1] - e0[1]) / L))
                for i in range(len(legs)):
                    for j in range(i + 1, len(legs)):
                        assert legs[i][0] * legs[j][0] + legs[i][1] * legs[j][1] < 1 - 1e-9, \
                            "carrying a bus on drew a wire back over its own at %s" % (q,)
            BC.CHECKED["bus carried on"] += 1
        if from_taps is not None:
            # one off each of the wires side by side: each new wire starts on a different one
            across, lines, _gap = from_taps[1]
            new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
            k = 1 if across else 0
            got = sorted(round(w.points[0][k], 6) for w in new)
            if len(new) == len(lines):
                assert got == sorted(round(c, 6) for c in lines), \
                    "a bus off wires side by side started at %s, not %s" % (got, lines)
                BC.CHECKED["bus off wires side by side"] += 1
        if side is not None:
            # each wire from its own pin of the side started on: worked out from the pins
            new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
            starts = {tuple(w.points[0]) for w in new} | {tuple(w.points[-1]) for w in new}
            if len(new) == len(side[0]):
                missing = [q for q in side[0] if tuple(q) not in starts]
                # (but not a pin a wire from before already leaves the way the bus goes: a leg
                # there would lie on that wire, and the count only matched because cleanup gave
                # wires it cut new ids; the sweep, 0.33, seed 7606, step 743: two pins of 26
                # with wires running through them along the bus)
                heads = [(w.points[1][0] - w.points[0][0], w.points[1][1] - w.points[0][1])
                         for w in new if tuple(w.points[0]) in set(map(tuple, side[0]))]
                if heads and missing:
                    hx, hy = heads[0]
                    L = (hx * hx + hy * hy) ** 0.5
                    step = 1e-3 * s.k()
                    def along(q):
                        r = (q[0] + hx / L * step, q[1] + hy / L * step)
                        return any(G.dist_to_segment(q, c, d) <= 1e-9 and
                                   G.dist_to_segment(r, c, d) <= 1e-9
                                   for pts in old_wires for c, d in zip(pts, pts[1:]))
                    lying = [q for q in missing if along(q)]
                    if lying:
                        BC.CHECKED["bus from pins: none on a wire already going its way"] += 1
                    missing = [q for q in missing if q not in lying]
                assert not missing, "bus from a symbol's pins missed %s" % missing
                BC.CHECKED["bus from pins"] += 1
        bus_clear_of_pins([e for i, e in s.entities.items()
                           if i not in before and isinstance(e, M.Wire)], old_wires)

    def bus_clear_of_pins(new, old=(), what="bus"):
        # (0.19.11: no wire of a bus runs through a symbol's pin, only ends on it; worked out
        # from every pin near the wires, the battery's seed 152; a piece of a wire that was
        # there before, cut by the bus's cleanup and so a new id, is not the bus's: seed 163)
        def was_there(a, b):
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            return any(all(any(G.dist_to_segment(q, *seg) <= 1e-6
                               for seg in zip(o, o[1:])) for q in (a, b, m)) for o in old)
        for w in new:
            ends = (w.points[0], w.points[-1])
            for a, b in zip(w.points, w.points[1:]):
                if was_there(a, b):
                    continue
                bb = (min(a[0], b[0]) - 1e-6, min(a[1], b[1]) - 1e-6,
                      max(a[0], b[0]) + 1e-6, max(a[1], b[1]) + 1e-6)
                for e in s.query(bb):
                    if isinstance(e, M.Insert):
                        pins = [q for _n, q in e.pin_points()]
                        if strips_mod.is_terminal(e) and len(pins) == 2 and \
                                BC.terminal_on_junction(s, e, (
                                    (pins[0][0] + pins[1][0]) / 2.0,
                                    (pins[0][1] + pins[1][1]) / 2.0)):
                            # (a strip's terminal on a junction leaves every wire there whole,
                            # running through its pins: the owner, Dec 1 2026; 0.36.13 offers
                            # one on a tee as the wire is drawn, seed 37003 step 251)
                            BC.CHECKED["%s through a terminal on its junction" % what] += 1
                            continue
                        for n, q in e.pin_points():
                            assert any(G.dist(q, x) <= 1e-6 for x in ends) or \
                                G.dist_to_segment(q, a, b) > 1e-6, \
                                "a %s wire runs through %s's pin %s: %r" % (what, e.block, n,
                                                                             w.points)
        if new:
            BC.CHECKED["%s clear of pins" % what] += 1
        if what == "bus":
            # (nor does one lie along another circuit's wire that was there, for any length:
            # worked out from each pair of runs and the wires as they were before; seed 8362,
            # a drive's T1-T3 bused out along their motor leads, one over another pole's lead.
            # A wire whose circuit then reached no pin but those the bus wire's did, its own
            # lead or a stub joined to nothing, may be: Clean up takes it in, 0.30's off-grid
            # bus onto a stub)
            def on_old(q, pts):
                return any(G.dist_to_segment(q, c, d) <= 1e-6 for c, d in zip(pts, pts[1:]))

            def old_circuit(points):
                got = {k for k, pts in enumerate(old) if any(on_old(q, pts) for q in points)}
                todo = list(got)
                while todo:
                    pts = old[todo.pop()]
                    for k, o in enumerate(old):
                        if k not in got and (on_old(o[0], pts) or on_old(o[-1], pts) or
                                             on_old(pts[0], o) or on_old(pts[-1], o)):
                            got.add(k)
                            todo.append(k)
                return got

            def pins_at(points):
                out = set()
                for q in points:
                    for e in s.query((q[0] - 1e-6, q[1] - 1e-6, q[0] + 1e-6, q[1] + 1e-6)):
                        if isinstance(e, M.Insert):
                            out |= {(e.id, n) for n, x in e.pin_points() if G.dist(x, q) <= 1e-6}
                return out

            def circuit_pins(ks, points=()):
                return pins_at(list(points) + [q for k in ks for q in (old[k][0], old[k][-1])])

            for w in new:
                if w.id not in s.entities:
                    continue
                mine = None
                for a, b in zip(w.points, w.points[1:]):
                    L = G.dist(a, b)
                    if L <= 1e-9 or was_there(a, b):
                        continue
                    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                    for k, o in enumerate(old):
                        for c, d in zip(o, o[1:]):
                            off = [abs((q[0] - a[0]) * uy - (q[1] - a[1]) * ux) for q in (c, d)]
                            if max(off) > 1e-6:
                                continue
                            t = sorted((q[0] - a[0]) * ux + (q[1] - a[1]) * uy for q in (c, d))
                            if min(t[1], L) - max(t[0], 0.0) <= 1e-6:
                                continue
                            if mine is None:
                                ends = (w.points[0], w.points[-1])
                                mine = circuit_pins(old_circuit(ends), ends)
                            theirs = circuit_pins(old_circuit([o[0]]))
                            assert theirs <= mine, \
                                "a bus wire %r lies along a wire of another circuit %r " \
                                "(its pins %s)" % (w.points, o, sorted(theirs - mine))
                            BC.CHECKED["bus along a wire of its own circuit only"] += 1
            if new:
                BC.CHECKED["bus lies along no wire"] += 1

    def op_bus_land():
        # (0.16.3: a bus from one symbol's pins ended on another's lands wire for wire, each
        # wire on its own pin in order and none crossing another, taking a Z when it must; or
        # it doesn't claim to and says why)
        sides = []
        for e in s.inserts():
            for _n, q in e.pin_points():
                got = C.pin_side(s, q)
                if got is not None and len(got[0]) == 3 and abs(got[1] - 0.5) < 1e-9:
                    sides.append((e.id, got[0]))
        if len(sides) < 2:
            return
        (ia, a), (ib, b) = rnd.sample(sides, 2)
        if ia == ib:
            return
        before = set(s.entities)
        old_wires = [list(w.points) for w in s.wires()]
        cmd = v.run(C.BusCmd)
        start = rnd.choice(a)
        # (symbols overlapping can share a pin: the side the start takes is the one the bus
        # leaves from, as at its end below; seed 5 and CI's long run, seeds 3121 and 3123: the
        # other disconnect's side was taken, and its pins were counted as left without wires)
        a = C.pin_side(s, start)[0]
        v.input_text(fmt(start))
        if v.cmd is None:
            return
        click = rnd.choice(b)
        # (symbols overlapping can share a pin: the side the click takes is the one it lands
        # on, seed 11)
        b = C.pin_side(s, click)[0]
        why = cmd._why_not_landed(s, click)
        landed = cmd._landing(s, click) is not None
        v.input_text(fmt(click))
        done = v.cmd is None
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
        bus_clear_of_pins(new, old_wires)
        if landed:
            assert done, "a bus that lands on a symbol's pins didn't end there"
            # (cleanup may join a new wire to an old one: the pins are checked on every wire)
            every = {tuple(q) for w in s.wires() for q in (w.points[0], w.points[-1])}
            missing = [q for q in list(a) + list(b) if tuple(q) not in every]
            assert not missing, "a landed bus left pins %s without their wire" % missing
            def on(w, q):
                return any(G.dist_to_segment(q, *seg) < 1e-9
                           for seg in zip(w.points, w.points[1:]))
            mine = [x[0] for x in crossings.found(s) if sum(1 for w in new if on(w, x[0])) >= 2]
            assert not mine, "a landed bus's own wires cross at %s" % mine
            BC.CHECKED["bus lands wire for wire"] += 1
        else:
            assert why, "a bus ended on a symbol's pins without landing, and said nothing"
            BC.CHECKED["bus says why it didn't land"] += 1

    def op_symbol():
        name = rnd.choice(syms)
        before = set(s.entities)
        cmd = v.run(C.InsertCmd, lib.get("symbol", name), {})
        for k in rnd.sample(["R", "F", "V", "B"], rnd.randint(0, 3)):
            v.input_text(k)
        held = cmd.holds[cmd.hold][0]
        at = pt()
        if v.cmd is not None:
            v.input_text(fmt(at))
        # (a contact asking which device: the one offered as the nearest, or Enter, which
        # places it on its own since 0.17: linked to that device, or to none)
        linked = None
        c = v.cmd
        if c is not None and c.pending is not None and c.cands and not c.footprint_of and \
                c.link_name is None:
            dev = c.cands[0][1]
            # (a device left blank by a copy of a typed tag, 0.30.8, has no tag to type: Enter)
            if dev.attrs.get("TAG") and rnd.random() < 0.5:
                v.input_text(dev.attrs["TAG"])
                linked = tags_mod.find_tag(p, dev.attrs["TAG"])[1].attrs["DEV"]
            else:
                linked = ""
        finish()
        # (held by a pin, that pin is exactly where the point was given: 0.16)
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if held is not None and len(new) == 1:
            got = dict(new[0].pin_points())[held]
            if got != at and strips_mod.is_terminal(new[0]) and BC.terminal_on_junction(
                    s, new[0], at):
                BC.CHECKED["terminal near a junction: its middle put on it"] += 1
            else:
                assert got == at, "%s held by pin %s: the pin went to %s, not %s" % (
                    name, held, got, at)
                BC.CHECKED["insert by its pin"] += 1
        if len(new) == 1 and tags_mod.is_device(new[0]) and not tags_mod.locked(new[0]):
            # (0.29: tagged with the project's prefix: an IEC project's 81346-2 letter, K for
            # a relay, Q for a contactor, X for a terminal strip; worked out from the table)
            d = new[0].defn
            want = d.prefix
            if p.settings.get("symbol_standard") == "iec":
                want = tags_mod.IEC_ROLE_LETTERS.get((d.prefix, d.role)) or \
                    tags_mod.IEC_LETTERS.get(d.prefix, d.prefix)
            tag = new[0].attrs.get("TAG", "")
            # (none when its page has no count left: page_full)
            assert tags_mod.split(tag, want, tags_mod.digits(p)) is not None or (
                not tag and BC.page_full(p, want, BC.tag_page(p, s))), \
                "%s placed tagged %s, not %s..." % (name, tag, want)
            BC.CHECKED["a new device tagged with the project's letters"] += 1
        if linked is not None and len(new) == 1:
            got = new[0].attrs.get("PARENT", "")
            assert got == linked, "%s's device: %r, not %r" % (name, got, linked)
            BC.CHECKED["contact linked as asked" if linked else "contact on its own"] += 1
        if len(new) == 1:
            BC.contact_numbers_placed(p, new[0])          # (0.28: 13-14, 21-22...)
        if v.cmd is None and rnd.random() < 0.25:
            # Enter: the same symbol again (0.16), held by its first pin
            before = set(s.entities)
            v.enter()
            assert isinstance(v.cmd, C.InsertCmd) and v.cmd.defn.name == name, \
                "Enter didn't insert %s again" % name
            at = pt()
            v.input_text(fmt(at))
            finish()
            again = [e for i, e in s.entities.items() if i not in before and
                     isinstance(e, M.Insert)]
            assert len(again) == 1 and again[0].block == name, "Enter inserted %s" % again
            first = again[0].defn.pins[0]["name"] if again[0].defn.pins else None
            if first is not None:
                got = dict(again[0].pin_points())[first]
                if got != at and strips_mod.is_terminal(again[0]) and \
                        BC.terminal_on_junction(s, again[0], at):
                    # (a terminal given a point near a junction: its middle put on it, as for
                    # the first; the sweep, 0.33, seed 7310: a tee picked, pin 1 1/32" off)
                    BC.CHECKED["terminal near a junction: its middle put on it"] += 1
                else:
                    assert got == at, "%s again with Enter: pin %s went to %s, not %s" % (
                        name, first, got, at)
            BC.CHECKED["insert again with Enter"] += 1

    def op_symbol_on_bus():
        # (0.16.2: a 3-pole symbol clicked onto three wires lands every pole on its own wire,
        # however it is turned and flipped: it flips itself when that lands more of its pins)
        name = rnd.choice([n for n in syms if lib.get("symbol", n).pins and
                           len(lib.get("symbol", n).pins) == 6])
        turns = rnd.randint(0, 3)
        # (in a clear spot: laid over other wires, which pin ends on which wire isn't defined,
        # seed 306)
        a = clear_of_drawing(s.k())
        if a is None:
            return
        up = turns % 2 == 1                     # (turned sideways: the bus runs up and down)
        L = 3.0
        with p.edit("bus to land on") as ed:
            side = rnd.choice([1, -1])
            for i in range(3):
                off = side * i * 0.5
                pts = [(a[0] + off, a[1] + L), (a[0] + off, a[1] - L)] if up else \
                    [(a[0] - L, a[1] + off), (a[0] + L, a[1] + off)]
                ed.add(s, M.Wire(pts))
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", name), {})
        for _i in range(turns):
            v.input_text("R")
        if rnd.random() < 0.5:
            v.input_text("F")
        v.input_text(fmt(a))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        assert len(new) == 1, "%s not placed on the bus" % name
        ends = {(round(q[0], 9), round(q[1], 9)) for w in s.wires()
                for q in (w.points[0], w.points[-1])}
        off = [n for n, q in new[0].pin_points() if (round(q[0], 9), round(q[1], 9)) not in ends]
        assert not off, "%s turned %d times on a bus: pins %s on no wire" % (name, turns, off)
        BC.CHECKED["3-pole lands on a bus"] += 1

    def op_tag_grip():
        # (0.16.2: a symbol's tag dragged by its grip goes exactly there, the symbol and its
        # pins staying; it follows the symbol)
        got = [e for e in s.inserts() if e.text_grips()]
        if not got:
            return
        e = rnd.choice(got)
        names = [n for n, _q in e.text_grips()]
        i = rnd.randrange(len(names))
        pins = e.pin_points()
        to = pt()
        v.set_selection(set())
        v.run(C.GripCmd, e, i + 1)
        v.input_text(fmt(to))
        finish()
        e2 = s.entities[e.id]
        q = dict(e2.text_grips())[names[i]]
        assert G.dist(q, to) < 1e-9, "%s of %s dragged to %s went to %s" % (
            names[i], e.block, to, q)
        assert e2.pin_points() == pins and e2.pos == e.pos, "dragging %s moved %s" % (
            names[i], e.block)
        BC.CHECKED["text grip"] += 1

    def ladder_numbers_expected():
        """{ladder id: [numbers]} of the sheet's ladders, worked out from the page, the
        numbering style and each ladder's place (left to right, then top down), not from
        ladders.py."""
        how = p.settings.get("ladder_numbers") or "hundreds"
        page = p.sheet_number(s)
        try:
            base = int(page) * 100
        except ValueError:
            base = (p.sheets.index(s) + 1) * 100
        # (a lowercase Roman page, ii, numbers its rungs as its wires: the page, then the rung
        # from 00, ii00, ii01...; 0.32)
        roman = how != "prefix" and p.roman_page(s)
        nxt = 1 if how == "prefix" else 0 if roman else base
        out = {}
        for lad in sorted((e for e in s.entities.values() if isinstance(e, M.Ladder)),
                          key=lambda e: (round(e.a[0], 6), -e.a[1])):
            start = lad.first if lad.first is not None else nxt
            if how == "prefix":
                out[lad.id] = ["%s-%02d" % (page, start + i) for i in range(lad.rungs)]
            elif roman:
                out[lad.id] = ["%s%02d" % (page, start + i) for i in range(lad.rungs)]
            else:
                out[lad.id] = [str(start + i) for i in range(lad.rungs)]
            nxt = start + lad.rungs
        return out

    def op_trace():
        # (0.23: Trace, Ctrl+E: a device or a wire picked as a user would, every place it is
        # listed, worked out here from the objects themselves: the inserts sharing its hidden
        # id or its tag, the wires carrying its number and the arrows on them; then a row gone
        # to: its sheet shown, its object selected and in the middle of the view)
        nonlocal s
        from kanzonascad import where_used as WU
        devs = [(sh, e) for sh in p.sheets for e in sh.inserts()
                if tags_mod.is_device(e) and e.attrs.get("DEV")]
        ws = [(sh, w) for sh in p.sheets for w in sh.wires() if w.num]
        # (half the time a wire with an arrow on it, when there is one)
        arrowed = [(sh, w) for sh in p.sheets for c in sh.inserts()
                   if c.defn is not None and c.defn.wiring == "link"
                   for _n, q in c.pin_points() for w in sh.query_point(q, 1e-6)
                   if isinstance(w, M.Wire) and w.num and w.touches(q, 1e-6)]
        if arrowed and rnd.random() < 0.5:
            ws = arrowed
        if not devs and not ws:
            return
        pick = rnd.choice(devs if devs and (not ws or rnd.random() < 0.5) else ws)
        sh, e = pick
        v.show_sheet(sh.id)
        s = v.sheet()
        dock, btn = win.trace_dock, win.acts["trace_panel"]

        def settle():
            APP.processEvents()
            t0 = time.perf_counter()
            while win.trace_busy():                     # (it works in the event loop's turns)
                APP.processEvents()
                assert time.perf_counter() - t0 < 60, "Trace never finished"

        def in_sight():
            return dock.isVisible() and not dock.visibleRegion().isEmpty()

        def toggle():
            # (0.23.2: the button closes the panel when it is open and in sight, else opens
            # or raises it and lists what is selected; checked while the panel is open)
            was_open, seen = not dock.isHidden(), in_sight()
            btn.trigger()
            settle()
            if was_open and seen:
                assert dock.isHidden() and not btn.isChecked(), "the button didn't close it"
            else:
                assert not dock.isHidden() and in_sight() and btn.isChecked(), \
                    "the button didn't open it"
            BC.CHECKED["trace: the button toggles the panel"] += 1

        assert btn.isChecked() == (not dock.isHidden()), "the Trace button's check is wrong"
        if rnd.random() < 0.3:
            toggle()
        # several picked (0.23.2): the step's own record of what each pick added
        v.set_selection({e.id})
        picks = [{e.id}]
        how = rnd.random()
        if how < 0.4:                                   # (e in sight, with room around it)
            k = s.k()
            v.zoom_to(e.bbox(), (rnd.uniform(4.0, 12.0) * k, rnd.uniform(3.0, 8.0) * k))
            APP.processEvents()
        clicked = []
        if how < 0.25:                                  # (clicks: each adds one)
            Qt, QPoint, QPointF, QTest = _qt()
            c0, c1 = v.to_world(QPointF(0, v.height())), v.to_world(QPointF(v.width(), 0))
            others = [x for x in s.query((c0[0], c0[1], c1[0], c1[1])) if x.id != e.id]
            for x in rnd.sample(others, min(len(others), rnd.randint(1, 4))):
                q = _spot(v, x)
                if q is None or x.id in v.sel:
                    continue
                had = set(v.sel)
                _click(v, q)
                assert x.id in v.sel, "a click on %r didn't add it" % (x,)
                # (with its group, 0.37: a click takes a whole group)
                assert v.sel - had == BC.with_groups(v, {x.id}) - had, \
                    "a click on %r added %s, not its group" % (x, sorted(v.sel - had))
                picks.append(v.sel - had)
                clicked.append(x)
        elif how < 0.4:                                 # (a window around e: many at once)
            Qt, QPoint, QPointF, QTest = _qt()
            bb, k = e.bbox(), s.k()
            wa = (bb[0] - rnd.uniform(0.2, 3.0) * k, bb[3] + rnd.uniform(0.2, 3.0) * k)
            wb = (bb[2] + rnd.uniform(0.2, 3.0) * k, bb[1] - rnd.uniform(0.2, 3.0) * k)
            a_px, b_px = v.to_screen(wa), v.to_screen(wb)
            inside = all(2 <= q.x() <= v.width() - 2 and 2 <= q.y() <= v.height() - 2
                         for q in (a_px, b_px))
            # (the corners as clicked, whole pixels: the first must be an empty spot there,
            # not only before rounding; seed 9011 step 1094 picked a symbol by its edge)
            a_px = QPoint(round(a_px.x()), round(a_px.y()))
            b_px = QPoint(round(b_px.x()), round(b_px.y()))
            wa, wb = v.to_world(QPointF(a_px)), v.to_world(QPointF(b_px))
            if inside and v.pick_entity(wa) is None and v.grip_at(QPointF(a_px)) is None:
                before = set(v.sel)
                _click_window(v, a_px, b_px)
                caught = BC.expected_window(v, wa, wb)
                assert v.sel == before | caught, "the window around %r selected %d, not %d" % (
                    e, len(v.sel), len(before | caught))
                picks.append(caught - before)
                BC.CHECKED["trace: a window's pick"] += 1
        if dock.isHidden() and rnd.random() < 0.3:
            toggle()                                    # (the button: opens and lists)
        else:
            win.acts["trace"].trigger()                 # (Ctrl+E: opens, never closes)
            settle()
        assert not dock.isHidden() and in_sight() and btn.isChecked(), "Ctrl+E didn't open it"

        def traced_right():
            want = trace_last_picked(p, s, v.sel, picks)
            got = win._trace_subject[1] if win._trace_subject else None
            assert want is not None and got == WU.subject_of(p, s, want), \
                "Trace listed %r, the last picked is %r (%r)" % (got, want, picks)
            n = len(v.sel) - 1
            note = "" if n < 1 else " (and %d other%s selected)" % (n, "" if n == 1 else "s")
            head = win.trace_panel.header.text()
            assert head.endswith(note), (head, note)
            if n:
                BC.CHECKED["trace: the last one picked of several"] += 1
            return want, head[:len(head) - len(note)]

        want, head = traced_right()
        if clicked and rnd.random() < 0.5:
            # (the last click taken out, Shift+click: the one picked before it, live)
            q = _spot(v, clicked[-1])
            if q is not None:
                _click(v, q, _qt()[0].ShiftModifier)
                assert clicked[-1].id not in v.sel, "Shift+click didn't take it out"
                settle()
                want, head = traced_right()
                BC.CHECKED["trace: the one picked before the last, taken out"] += 1
        sel_e = (sh, want)
        if sel_e not in devs and sel_e not in ws:
            # (something else picked last, a contact, a PLC point, a wire with no number:
            # listed for it, its places checked by the steps above for devices and wires)
            e = None
        else:
            e = want
        rows = win.trace_panel.rows()
        assert rows, "Trace listed nothing for %r: %s" % (want, head)
        assert head.endswith("%d place%s" % (len(rows), "" if len(rows) == 1 else "s")), head
        # (0.35.6: each row's Role in its kind's color, the kind worked out from the row's
        # objects: wires and arrows, footprints, PLC points and modules, terminals, the rest of
        # the schematic; the owner: "trying to determine between a footprint, a wire, and a
        # schematic")
        from kanzonascad import trace_panel as TP
        table = win.trace_panel.table
        for i in range(table.topLevelItemCount()):
            it = table.topLevelItem(i)
            r = it.data(0, _qt()[0].UserRole)
            xs = [p.sheet_by_id(r.sheet_id).entities[j] for j in r.ids]
            x = xs[0]
            if all(isinstance(y, M.Wire) for y in xs) or isinstance(x, M.Insert) and \
                    x.defn is not None and x.defn.wiring == "link":
                kind = "Wire"
            elif isinstance(x, M.DashBox) or not isinstance(x, M.Insert) or x.defn is None:
                kind = "Other"
            elif x.defn.kind == "footprint":
                kind = "Footprint"
            elif x.defn.prefix == "PLC" or wirenums.is_io_point_symbol(x.defn) or \
                    r.name.endswith(tuple(" pin %s" % q for q in wirenums.io_points(x.defn))):
                kind = "PLC"
            elif x.defn.prefix == "TB" or tags_mod.number_attr(x) == "TERM":
                kind = "Terminal"
            else:
                kind = "Schematic"
            assert it.foreground(2).color() == TP.kind_color(kind), \
                "Trace: %s's row (%s) in %s, not %s's color" % (
                    r.name, r.role, it.foreground(2).color().name(), kind)
            BC.CHECKED["trace: a row in its kind's color (%s)" % kind] += 1
        got = {(r.sheet_id, i) for r in rows for i in r.ids}
        if isinstance(e, M.Insert):
            dev, tag = e.attrs["DEV"], (e.attrs.get("TAG", "") or "").strip().upper()
            want = set()
            for o in p.sheets:
                for x in list(o.inserts()) + [b for b in o.entities.values()
                                              if isinstance(b, M.DashBox)]:
                    if isinstance(x, M.Insert) and (x.defn is None or x.defn.wiring == "link"):
                        continue
                    if isinstance(x, M.DashBox) and not (x.attrs.get("PARENT") or
                                                         x.attrs.get("TAG")):
                        continue
                    if dev in (x.attrs.get("DEV"), x.attrs.get("PARENT")) or (
                            tag and (x.attrs.get("TAG", "") or "").strip().upper() == tag):
                        want.add((o.id, x.id))
            assert got == want, "Trace of %s: listed %s, there are %s" % (
                tag, sorted(got - want), sorted(want - got))
            BC.CHECKED["trace: a device's places"] += 1
        elif e is not None:
            num = e.num
            want = {(o.id, w.id) for o in p.sheets for w in o.wires() if w.num == num}
            wires_got = {(r.sheet_id, i) for r in rows if r.role == "Wire" for i in r.ids}
            assert want <= wires_got, "Trace of wire %s: left out %s" % (
                num, sorted(want - wires_got))
            for o_id, i in wires_got - want:        # (only wires joined to one of that number)
                o = p.sheet_by_id(o_id)
                assert o.entities[i].num != num and any(
                    o2.entities[j].num == num for o2_id, j in wires_got
                    for o2 in [p.sheet_by_id(o2_id)]), (o_id, i)
            ends = {}
            for o_id, i in wires_got:
                ends.setdefault(o_id, []).append(p.sheet_by_id(o_id).entities[i])
            for o_id, mine in ends.items():
                o = p.sheet_by_id(o_id)
                for c in o.inserts():
                    if c.defn is None or c.defn.wiring != "link":
                        continue
                    if any(w.touches(q, 1e-6) for _n, q in c.pin_points() for w in mine):
                        assert (o_id, c.id) in got, "Trace of wire %s: arrow %s left out" % (
                            num, c.attrs.get("TAG"))
                        BC.CHECKED["trace: an arrow on the wire"] += 1
            BC.CHECKED["trace: a wire's places"] += 1
        r = rnd.choice(rows)
        assert win.trace_go(r), "couldn't go to %r" % (r,)
        s = v.sheet()
        assert v.sheet_id == r.sheet_id and v.sel == set(r.ids), (v.sheet_id, v.sel, r)
        o = p.sheet_by_id(r.sheet_id)
        bb = None
        for i in r.ids:
            bb = G.bbox_union(bb, o.entities[i].bbox())
        tol = 1e-6 * max(1.0, abs(v.center[0]), abs(v.center[1]))
        assert bb[0] - tol <= v.center[0] <= bb[2] + tol and \
            bb[1] - tol <= v.center[1] <= bb[3] + tol, ("not centered on it", v.center, bb)
        BC.CHECKED["trace: gone to a row"] += 1
        r = rnd.random()
        if r < 0.25:
            toggle()                                    # (the button: in sight, so closed)
            assert dock.isHidden()
        elif r < 0.5:
            dock.close()                                # (its X)
            APP.processEvents()
            assert not btn.isChecked(), "the Trace button stayed checked after its X"
            BC.CHECKED["trace: its X unchecks the button"] += 1

    def op_ladder():
        # (0.22: a ladder through its command, as the owner would: its rungs numbered from the
        # page and the ladders to its left; on a sheet by ladder, a point on a rung reads its
        # number)
        k = s.k()
        a = pt()
        w = rnd.choice([3.0, 4.0, 6.0]) * k
        rungs = rnd.randint(2, 12)
        first = rnd.randint(100, 900) if rnd.random() < 0.2 else None
        before = set(s.entities)
        v.run(C.LadderCmd)
        if first is not None:
            v.input_text("F")
            v.input_text(str(first))
        v.input_text(fmt(a))
        if v.cmd is not None:
            v.input_text(fmt((a[0] + w, a[1])))
        if v.cmd is not None:
            v.input_text(str(rungs))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Ladder)]
        assert len(new) == 1, "the ladder command drew %d ladders" % len(new)
        lad = new[0]
        assert lad.rungs == rungs and lad.first == first, (lad.rungs, rungs, lad.first, first)
        if rnd.random() < 0.3:
            with p.edit("Rung numbers") as ed:
                ed.project_settings({"ladder_numbers": rnd.choice(["hundreds", "prefix"])})
        want = ladder_numbers_expected()
        for e in s.entities.values():
            if isinstance(e, M.Ladder):
                assert e.numbers() == want[e.id], "ladder rungs numbered %s, not %s" % (
                    e.numbers()[:3], want[e.id][:3])
        BC.CHECKED["ladder rungs numbered from the page"] += 1
        if rnd.random() < 0.5:
            with p.edit("References") as ed:
                ed.sheet_meta(s, referencing="ladder")
            lad = s.entities[lad.id]
            i = rnd.randrange(lad.rungs)
            q = (lad.a[0] + lad.width() / 2, lad.a[1] - i * lad.spacing)
            # (the first ladder, left to right then top down, that q is on: within a third of
            # its width past its rails and half a rung past its ends, measured along its own
            # rungs and rails: a ladder turned by an earlier step runs up or sideways, the
            # long battery's seed 4791, where this read only ladders running down)
            hit = None
            for e in sorted((e for e in s.entities.values() if isinstance(e, M.Ladder)),
                            key=lambda e: (round(e.a[0], 6), -e.a[1])):
                wd = G.dist(e.a, e.b)
                ux, uy = (e.b[0] - e.a[0]) / wd, (e.b[1] - e.a[1]) / wd
                along = (q[0] - e.a[0]) * ux + (q[1] - e.a[1]) * uy
                down = ((q[0] - e.a[0]) * uy - (q[1] - e.a[1]) * ux) / e.spacing
                m = wd / 3.0
                if -m <= along <= wd + m and -0.5 <= down <= e.rungs - 0.5:
                    # (exactly half a rung past the last: Python rounds 9.5 to 10, a rung the
                    # ladder hasn't got; the program keeps such a point to its last rung,
                    # Ladder.rung_at since 0.25: the battery's seed 41 of 0.30, step 961)
                    hit = e.numbers()[min(int(round(down)), e.rungs - 1)]
                    break
            assert p.zone_text(s, *q) == hit, "a point on rung %s reads %s" % (
                hit, p.zone_text(s, *q))
            BC.CHECKED["a place on a ladder reads its rung"] += 1

    def op_dash_box():
        # (0.16.4: a dashed box through its command and window: a note, belonging to nothing,
        # to a device from the list, or to one picked on the drawing on another sheet)
        from kanzonascad import tags, xrefs
        a, b = pt(), pt()
        if abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9:
            return
        devs = tags.device_choices(p)
        how = rnd.choice(["none", "list", "pick"]) if devs else "none"
        dev = rnd.choice(devs) if devs else None
        text = rnd.choice(["", "FIELD WIRING", "BY OTHERS\nSEE DWG E-2"])
        just = rnd.choice(M.NOTE_JUSTIFY)
        here = s
        win.ask_dash_box = lambda box: {"text": text, "device": dev[1] if how == "list" else None,
                                        "pick": how == "pick", "just": just}
        try:
            before = set(here.entities)
            v.run(C.DashBoxCmd)
            v.input_text(fmt(a))
            v.input_text("#" + fmt(b))             # (a point: a plain x,y is the size)
            if how == "pick":
                assert isinstance(v.cmd, C.PickDeviceCmd), "Pick on drawing didn't start"
                v.show_sheet(dev[0].id)
                APP.processEvents()
                assert isinstance(v.cmd, C.PickDeviceCmd), "picking stopped on another sheet"
                got = dict(dev[1].pin_points())
                q = next(iter(got.values())) if got else dev[1].pos
                hit = v.pick_entity(q, M.Insert)
                if hit is None or not tags.is_device(hit):
                    # (another symbol over that pin is what a click there picks, seeds 23 and
                    # 292: the program says it isn't a device and waits; Esc stops, no box)
                    v.escape()
                    how = "esc"
                else:
                    v.cmd.point(q)
                for _i in range(3):
                    APP.processEvents()
                assert v.sheet() is here, "picking didn't come back to the box's sheet"
        finally:
            del win.ask_dash_box
            finish()
        new = [e for i, e in here.entities.items() if i not in before and isinstance(e, M.DashBox)]
        if how == "esc":
            assert not new, "Esc while picking made a box"
            BC.CHECKED["dashed box: Esc while picking"] += 1
            return
        assert len(new) == 1, "Dashed box made %d boxes" % len(new)
        box = new[0]
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        assert box.points == [(x0, y1), (x1, y1), (x1, y0), (x0, y0)], \
            "the box isn't between its corners: %s" % box.points
        assert box.text == text
        # (0.36.6: its note where its justification says, worked out from its corners: in
        # from its sides by 0.6 of its height, or at its middle)
        m = box.height * 0.6
        want = ({"L": x0 + m, "C": (x0 + x1) / 2.0, "R": x1 - m}[just[1]],
                {"T": y1 - m, "M": (y0 + y1) / 2.0, "B": y0 + m}[just[0]])
        got = box.note_point()
        assert box.just == just and G.dist(got, want) <= 1e-9 * max(1.0, abs(x0), abs(y0)), \
            "a box %s has its note at %r, not %r" % (just, got, want)
        notes = [t for t in box.parts() if isinstance(t, M.Text) and t.text != box.tag()]
        assert all(t.align == {"L": "left", "C": "center", "R": "right"}[just[1]]
                   for t in notes), "a box %s's note is aligned %s" % (
                       just, sorted({t.align for t in notes}))
        BC.CHECKED["dashed box: its note justified"] += 1
        if how == "none":
            assert not box.tag(), "a box belonging to nothing shows %s" % box.tag()
        else:
            # (a pick may click another device overlapping it: it belongs to the one clicked)
            parent = tags.devices(p).get(box.attrs.get("PARENT"))
            assert parent is not None, "the box belongs to no device"
            # (a device with no tag, left CR? on a page with no count left: the box shows none)
            assert box.tag() == parent[1].attrs.get("TAG", ""), "the box shows %s, not %s" % (
                box.tag(), parent[1].attrs.get("TAG"))
            assert xrefs.live(p, parent[0]), "the device lists nothing"
            BC.CHECKED["dashed box belongs to a device"] += 1
        BC.CHECKED["dashed box"] += 1

    def op_dash_props():
        # (the owner, Dec 8 2026: "the size of the text for dashed boxes and dashed
        # polylines", "the thickness of the dashed lines both poly and rectangle") dashed
        # boxes and polygons selected together, their Text height and Line thickness set in
        # the Properties panel, in inches on paper (a thickness left blank: thin): each one's
        # note and tag that tall and its dashes that thick in the sheet's units, its dashes
        # where they were, each a step of its own
        from kanzonascad import props_panel
        boxes = [e for e in s.entities.values() if isinstance(e, M.DashBox) and
                 not v.layer_locked(e.layer)]
        if not boxes:
            return
        picked = rnd.sample(boxes, min(len(boxes), rnd.randint(1, 3)))
        k = 1.0 if all(e.fixed for e in picked) else (s.k() or 1.0)
        if any(e.fixed for e in picked) and not all(e.fixed for e in picked):
            return
        th = rnd.choice([0.06, 0.1, 0.15, 0.25])
        wt = rnd.choice([None, 0.01, 0.02, 0.04])
        dashes = {e.id: e.dash_pieces() for e in picked}
        v.set_selection({e.id for e in picked})
        win.props_fill()
        by_key = {fl.key: fl for _t, fls in props_panel.fields_for(win, p, s, picked)
                  for fl, _v, _x in fls}
        assert "dash_text_h" in by_key and "dash_weight" in by_key, \
            "no text height or thickness offered for %d dashed boxes" % len(picked)
        n = len(p.undo_stack)
        win.props_apply(by_key["dash_text_h"], th)
        win.props_apply(by_key["dash_weight"], wt)
        just = rnd.choice(M.NOTE_JUSTIFY)
        assert "dash_just" in by_key, "no justification offered for dashed boxes"
        win.props_apply(by_key["dash_just"], just)
        v.set_selection(set())
        assert len(p.undo_stack) <= n + 3, "more than a step each"
        for e in picked:
            now = s.entities[e.id]
            hs = {t.height for t in now.parts() if isinstance(t, M.Text)}
            assert all(abs(h - th * k) <= 1e-9 * max(1.0, th * k) for h in hs), \
                "its text %r tall, set to %r on paper at %r" % (sorted(hs), th, k)
            want = (wt or 0.0) * k
            assert abs(now.weight - want) <= 1e-9 * max(1.0, want), \
                "its dashes %r thick, set to %r on paper at %r" % (now.weight, wt, k)
            assert now.dash_pieces() == dashes[e.id], "its dashes moved"
            assert now.just == just, "justified %s, it is %s" % (just, now.just)
            BC.CHECKED["dashed box: text height and thickness set"] += 1

    def op_line_type():
        # (0.36: Line type, found by Benji drawing a 4th pole, Dec 9 2026: "I don't see any way
        # to make a line dashed"; the owner: "Both wires and lines need to be able to be
        # dashed... like auto cad where I set the layer but can override the color and line
        # type") wires, lines, polylines, arcs and circles set ByLayer, Continuous or Dashed in
        # the Properties panel, in one step; or a layer's Line type switched in Layers, as a
        # user clicks it. Worked out here from the objects and layers: dashes 1/16" on paper
        # (the sheet's units; a DXF's own as they were), nothing else about them changed (a
        # wire's number, its ends), and every dash on the object, the first starting where it
        # starts and the last ending where it ends
        from kanzonascad import props_panel
        k = s.k() or 1.0
        if rnd.random() < 0.3:
            from kanzonascad import dialogs
            # (a layer with ByLayer objects on this sheet when there is one, so what they do is
            # checked; else any)
            used = sorted({e.layer for e in s.entities.values() if M.can_dash(e) and
                           e.dash is None and e.layer in p.layers})
            names = used or [n for n in p.layers if n != "0"] or ["0"]
            name = rnd.choice(names)
            old = p.layers[name].linetype
            ents = {sh.id: dict(sh.entities) for sh in p.sheets}
            dlg = dialogs.LayersDialog(win, p, "0")
            row = next(r for r in range(dlg.table.rowCount())
                       if dlg.table.item(r, 0).data(0x0100) == name)
            n = len(p.undo_stack)
            dlg._clicked(row, dlg.COLS.index("Line type"))
            dlg.close()
            want = "continuous" if old == "dashed" else "dashed"
            assert p.layers[name].linetype == want, "layer %s's line type %s, not %s" % (
                name, p.layers[name].linetype, want)
            assert len(p.undo_stack) == n + 1, "a layer's line type: not one step"
            assert {sh.id: dict(sh.entities) for sh in p.sheets} == ents, \
                "a layer's line type changed its objects"
            for e in s.entities.values():
                if M.can_dash(e) and e.layer == name and e.dash is None:
                    d = M.dash_length(e, p.layers, k)
                    assert (d > 0) == (want == "dashed"), \
                        "a ByLayer %s on %s drawn %s" % (e.kind, name, "dashed" if d else "whole")
                    if d:
                        check_dashes(e, d)
                    BC.CHECKED["a layer's line type: its ByLayer objects follow"] += 1
            BC.CHECKED["Line type of a layer switched"] += 1
            return
        ents = [e for e in s.entities.values() if M.can_dash(e) and
                not v.layer_locked(e.layer)]
        if not ents:
            return
        picked = rnd.sample(ents, min(len(ents), rnd.randint(1, 4)))
        want = rnd.choice(["dashed", "continuous", "bylayer"])
        before = {e.id: e for e in picked}
        v.set_selection({e.id for e in picked})
        win.props_fill()
        f = next((fl for _t, fls in props_panel.fields_for(win, p, s, picked)
                  for fl, _v, _x in fls if fl.key == "linetype"), None)
        assert f is not None, "no Line type offered for %s" % sorted(e.kind for e in picked)
        n = len(p.undo_stack)
        win.props_apply(f, want)
        v.set_selection(set())
        assert len(p.undo_stack) <= n + 1, "more than one step"
        for i, old in before.items():
            now = s.entities[i]
            if want == "continuous":
                assert now.dash == 0.0, "set Continuous, its dashes %r long" % now.dash
                assert M.dash_length(now, p.layers, k) == 0.0, "set Continuous, drawn dashed"
            elif want == "bylayer":
                assert now.dash is None, "set ByLayer, its own %r kept" % now.dash
                lay = p.layers.get(now.layer)
                assert (M.dash_length(now, p.layers, k) > 0) == (
                    lay is not None and lay.linetype == "dashed"), "ByLayer not its layer's"
            else:
                d = old.dash or M.DASH_PAPER * (1.0 if old.fixed else k)
                assert abs(now.dash - d) <= 1e-9 * max(1.0, d), \
                    "set Dashed, its dashes %r long, not %r" % (now.dash, d)
                check_dashes(now, now.dash)
            a, b = now.to_dict(), old.to_dict()
            a.pop("dash", None)
            b.pop("dash", None)
            assert a == b, "Line type changed more than its dashes: %r" % now.kind
            if isinstance(now, M.Wire):
                BC.CHECKED["Line type of a wire set, its number and ends kept"] += 1
        BC.CHECKED["Line type set"] += 1

    def op_layer_where_used():
        # (0.38.2: Layers' Where used, the owner, Dec 2026: "I have a layer that's used
        # somewhere but I can't find it") a layer's places worked out here from every object:
        # the sheets holding any, in order, with their objects; then one gone to as Go does:
        # that sheet shown, those objects selected (none when the layer is locked) and all in
        # view; a layer that was off turned on in one step, nothing else changed
        nonlocal s
        from PySide6.QtCore import QPointF
        from kanzonascad import dialogs
        used = sorted({e.layer for sh in p.sheets for e in sh.entities.values()
                       if e.layer in p.layers})
        if not used:
            return
        name = rnd.choice(used)
        want = [(sh, sorted(e.id for e in sh.entities.values() if e.layer == name))
                for sh in p.sheets + [p.title_block]]
        want = [(sh, ids) for sh, ids in want if ids]
        got = [(sh, sorted(ids)) for sh, ids in dialogs.layer_places(p, name)]
        assert got == want, "Where used for %s: %s, not %s" % (
            name, [(sh.title, ids) for sh, ids in got], [(sh.title, ids) for sh, ids in want])
        BC.CHECKED["Where used lists a layer's sheets"] += 1
        sh, ids = rnd.choice([w for w in want if w[0] is not p.title_block])
        if rnd.random() < 0.25:
            lay = p.layers[name].to_dict()
            with p.edit("Layer") as ed:
                ed.layer(name, lay, dict(lay, visible=False))
        was = p.layers[name]
        ents = {x.id: {k: e.to_dict() for k, e in x.entities.items()} for x in p.sheets}
        n = len(p.undo_stack)
        win.go_to_layer(sh.id, name)
        s = v.sheet()
        assert s is sh, "Where used went to %r, not %r" % (s.title, sh.title)
        assert p.layers[name].visible, "Where used left %s off" % name
        assert len(p.undo_stack) == n + (0 if was.visible else 1), \
            "Where used: %d steps" % (len(p.undo_stack) - n)
        assert dict(p.layers[name].to_dict(), visible=True) == \
            dict(was.to_dict(), visible=True), "Where used changed more of the layer"
        assert {x.id: {k: e.to_dict() for k, e in x.entities.items()}
                for x in p.sheets} == ents, "Where used changed objects"
        assert v.sel == (set() if was.locked else set(ids)), \
            "Where used selected %d, not %d" % (len(v.sel), 0 if was.locked else len(ids))
        c0, c1 = v.to_world(QPointF(0, v.height())), v.to_world(QPointF(v.width(), 0))
        tol = 1e-6 * max(1.0, abs(c0[0]), abs(c0[1]), abs(c1[0]), abs(c1[1]))
        for i in ids:
            b = s.entities[i].bbox()
            assert (b[0] >= c0[0] - tol and b[1] >= c0[1] - tol and b[2] <= c1[0] + tol
                    and b[3] <= c1[1] + tol), \
                "Where used: %r on %s not in view" % (s.entities[i], name)
        BC.CHECKED["Where used shows a layer's objects"] += 1

    def op_import_layers():
        # (0.38.4: Layers' Import, the owner, Dec 15 2026: the wire layers of one project
        # wanted in the next ones) another project's layers, some of this project's names
        # with other settings and some new, imported as Import layers does with some ticked:
        # worked out here from what Import means, not layer_import's code: a ticked new layer
        # as the file has it, a ticked one of this project's with the file's settings but its
        # own On and Locked, every other layer and every object as it was; one step, undone
        # and redone exactly
        import json
        from kanzonascad import dialogs
        colors = ["#ff8c00", "#9040ff", "#3070ff", "7", "#00b050"]
        theirs = []
        mine = [n for n in p.layers if n != "0"]
        for name in rnd.sample(mine, min(len(mine), rnd.randint(0, 3))):
            theirs.append(dict(p.layers[name].to_dict(), color=rnd.choice(colors),
                               awg=rnd.choice(["", "14", "16"]), plot=rnd.random() < 0.7,
                               visible=rnd.random() < 0.5, locked=rnd.random() < 0.5))
        for i in range(rnd.randint(1, 3)):
            theirs.append(M.Layer("BATTERY IMPORT %d" % rnd.randint(1, 6),
                                  rnd.choice(colors), awg=rnd.choice(["", "18"]),
                                  wire_color=rnd.choice(["", "VIO"]),
                                  linetype=rnd.choice(["continuous", "dashed"]),
                                  plot=rnd.random() < 0.7).to_dict())
        theirs.append(M.Layer("0", "#ff0000").to_dict())      # (layer 0: never imported)
        src = M.Project()
        d = src.to_dict()
        d["layers"] = theirs
        path = os.path.join(tempfile.mkdtemp(dir=out, prefix="layers-"), "Other.kzcad")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)
        file_layers = {}
        for ld in theirs:
            if ld["name"] != "0":
                file_layers[ld["name"]] = ld        # (the last of a name, as a dict would)
        before = {n: lay.to_dict() for n, lay in p.layers.items()}
        ents = {x.id: {k: e.to_dict() for k, e in x.entities.items()} for x in p.sheets}
        picked = [n for n in file_layers if rnd.random() < 0.7]
        want = dict(before)
        for n in picked:
            lay = dict(file_layers[n])
            if n in before:
                lay["visible"], lay["locked"] = before[n]["visible"], before[n]["locked"]
            want[n] = M.Layer.from_dict(lay).to_dict()
        dlg = dialogs.LayersDialog(win, p, "0")
        seen = []

        def ask(_parent, _source, rows):
            seen.extend(r[0] for r in rows)
            return picked
        n0 = len(p.undo_stack)
        dlg.import_from(path, ask)
        dlg.close()
        assert sorted(seen) == sorted(file_layers), "Import layers listed %s, not %s" % (
            sorted(seen), sorted(file_layers))
        got = {n: lay.to_dict() for n, lay in p.layers.items()}
        assert got == want, "Import layers: %s, not %s" % (
            {n: got.get(n) for n in set(got) | set(want) if got.get(n) != want.get(n)},
            {n: want.get(n) for n in set(got) | set(want) if got.get(n) != want.get(n)})
        assert {x.id: {k: e.to_dict() for k, e in x.entities.items()}
                for x in p.sheets} == ents, "Import layers changed objects"
        BC.CHECKED["Import layers: the ticked ones as the file has them, On and Locked kept"] += 1
        if got != before:
            assert len(p.undo_stack) == n0 + 1, "Import layers: %d steps" % (
                len(p.undo_stack) - n0)
            p.undo()
            assert {n: lay.to_dict() for n, lay in p.layers.items()} == before, \
                "Import layers undone: the layers aren't as they were"
            p.redo()
            assert {n: lay.to_dict() for n, lay in p.layers.items()} == want, \
                "Import layers redone: not as imported"
            BC.CHECKED["Import layers undone and redone in one step"] += 1

    def op_layer_print():
        # (0.36.7: a layer shown but not printed, the owner, Dec 10 2026: "Am I able to make a
        # layer visible but not printable?") a layer's Print switched, as a user clicks it in
        # Layers... or the layer list. Worked out from what the switch means, not the renderer's
        # code: the screen is drawn exactly as before; a print of the sheet is exactly the
        # print with that layer hidden when it is off (and, when on, as it was before it went
        # off), and leaving a layer out adds no ink anywhere; one step, nothing else changed
        from unittest import mock
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter
        from kanzonascad import dialogs, print_out
        from kanzonascad import render as R
        used = sorted({e.layer for e in s.entities.values() if e.layer in p.layers})
        names = used or [n for n in p.layers if n != "0"] or ["0"]
        name = rnd.choice(names)
        old = p.layers[name]
        # (the pictures at 24 pixels a paper inch: on a sheet of 1:97, 24 a drawing inch made
        # them 39,576 x 25,608 pixels, 4 GB each, the run killed for its memory: seed 9508,
        # step 2031)
        w, h = s.paper_inches()
        kk = s.k() or 1.0
        dpi = 24

        def picture(screen):
            img = QImage(int(w * dpi), int(h * dpi), QImage.Format_ARGB32)
            img.fill(Qt.white)
            qp = QPainter(img)
            if screen:
                qp.scale(dpi / kk, -dpi / kk)
                qp.translate(0, -h * kk)
                R.SheetRenderer(p, s, False, False).paint(qp)
            else:
                with mock.patch("kanzonascad.sheetframe.stamp_now", lambda: "12/10/2026"):
                    print_out.paint_sheet(qp, p, s, w, h, dpi, mono=False)
            qp.end()
            return img

        def hidden_print():
            # (the layer hidden for a moment, outside any edit, as it would print hidden)
            keep = p.layers[name]
            p.layers[name] = M.Layer.from_dict(dict(keep.to_dict(), visible=False))
            try:
                return picture(False)
            finally:
                p.layers[name] = keep

        screen0, print0 = picture(True), picture(False)
        ents = {sh.id: {k: e.to_dict() for k, e in sh.entities.items()} for sh in p.sheets}
        n = len(p.undo_stack)
        if rnd.random() < 0.5:
            dlg = dialogs.LayersDialog(win, p, "0")
            row = next(r for r in range(dlg.table.rowCount())
                       if dlg.table.item(r, 0).data(0x0100) == name)
            dlg._clicked(row, dlg.COLS.index("Print"))
            dlg.close()
        else:
            win._set_layer_state(name, plot=not old.plot)
        now = p.layers[name]
        assert now.plot == (not old.plot), "layer %s's Print not switched" % name
        assert dict(now.to_dict(), plot=True) == dict(old.to_dict(), plot=True), \
            "a layer's Print changed more of the layer"
        assert len(p.undo_stack) == n + 1, "a layer's Print: not one step"
        assert {sh.id: {k: e.to_dict() for k, e in sh.entities.items()}
                for sh in p.sheets} == ents, "a layer's Print changed its objects"
        # (a rail drawn behind parts is hidden only by their pieces that print (0.39.8,
        # railhide): a layer's Print switched on such a part brings the rail back or hides it,
        # on the screen too, and a layer left out of the print can add the rail's ink: the
        # sweep, 0.40, seed 13910, step 2436)
        from kanzonascad import railhide
        on_rail = any(any(w.layer == name for w in f.world_entities())
                      for r in s.entities.values() if railhide.hides(r)
                      for f in railhide.covering(s, r))
        if on_rail:
            BC.CHECKED["a layer's Print on a part over a rail behind parts"] += 1
        else:
            assert picture(True) == screen0, "layer %s's Print changed the screen" % name
        print1 = picture(False)
        if now.visible:
            # (the print with the layer left out is the print with it hidden, and has ink only
            # where the print with it in has)
            out, full = (print1, print0) if old.plot else (print0, print1)
            assert out == hidden_print(), \
                "layer %s not printed, but its print isn't the print with it hidden" % name
            for y in range(0, 0 if on_rail else out.height(), 2):
                for x in range(0, out.width(), 2):
                    if full.pixel(x, y) == 0xFFFFFFFF and out.pixel(x, y) != 0xFFFFFFFF:
                        raise AssertionError("layer %s left out of the print: ink at %d, %d "
                                             "where its print has none" % (name, x, y))
            BC.CHECKED["a layer not printed: printed as if hidden"] += 1
        else:
            assert print1 == print0, "a hidden layer's Print changed the print"
        # (undone and redone: each print exactly as it was)
        win.undo()
        assert p.layers[name].plot == old.plot and picture(False) == print0, \
            "a layer's Print undone: not printed as before"
        win.redo()
        assert p.layers[name].plot == now.plot and picture(False) == print1, \
            "a layer's Print redone: not printed as after"
        BC.CHECKED["Print of a layer switched"] += 1

    def check_dashes(e, d):
        runs = M.dash_runs(e, d)
        assert runs, "a dashed %s drawn with no dash" % e.kind
        tol = 1e-6 * max(1.0, max(abs(c) for c in e.bbox()))
        for r in runs:
            if r[0] == "seg":
                for q in r[1:]:
                    assert e.distance(q) <= tol, "a dash off the %s by %g" % (
                        e.kind, e.distance(q))
            else:
                _k, c, rad, a0, a1 = r
                assert G.dist(c, e.center) <= tol and abs(rad - e.radius) <= tol, \
                    "a dash off the %s's circle" % e.kind
                if isinstance(e, M.Arc):
                    sw = G.sweep(e.start, e.end)
                    for a in (a0, a1):
                        assert G.sweep(e.start, a % 360.0) <= sw + 1e-6 or \
                            abs((a - e.start) % 360.0) < 1e-6 or \
                            abs((a - e.end) % 360.0) < 1e-6, "a dash off the arc's ends"
        if isinstance(e, M.Line):
            assert G.dist(runs[0][1], e.p1) <= tol and G.dist(runs[-1][2], e.p2) <= tol, \
                "a dashed line doesn't start and end with a dash"
        elif isinstance(e, M.Arc):
            assert abs((runs[0][3] - e.start + 180.0) % 360.0 - 180.0) < 1e-6 and \
                abs((runs[-1][4] - e.end + 180.0) % 360.0 - 180.0) < 1e-6, \
                "a dashed arc doesn't start and end with a dash"
        BC.CHECKED["a dashed object's dashes on it"] += 1

    def own_snap_check():
        # (0.36.13: a dashed polygon being drawn snaps to its own corners and the middles of
        # its sides, before it is on the sheet, the owner: "it doesn't snap to itself"). Near
        # a random one of them, Endpoint or Midpoint lands within the aperture on a point of
        # that kind: one of its own, or of an object on the sheet
        from kanzonascad.view import APERTURE
        cmd = v.cmd
        if cmd is None or len(cmd.points) < 2:
            return
        sides = [(a, b) for a, b in zip(cmd.points, cmd.points[1:]) if G.dist(a, b) > 1e-9]
        if not sides:
            return
        kind = rnd.choice(["end", "mid"])
        own = []
        for a, b in sides:
            own += [a, b] if kind == "end" else [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
        q = rnd.choice(own)
        r = APERTURE / v.scale
        ang = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(0, 0.6) * r
        at = (q[0] + d * math.cos(ang), q[1] + d * math.sin(ang))
        got = v.object_snap(at, {kind})
        assert got is not None, "a polygon being drawn: no %s snap on its own %r" % (kind, q)
        assert got[0] == kind and G.dist(got[1], at) <= r + 1e-9, got
        cands = own + BC.snap_candidates(v, at, r, kind)
        assert any(G.dist(got[1], c) <= 1e-9 * max(1.0, abs(c[0]), abs(c[1])) for c in cands), \
            "a polygon being drawn: %s snap at %r is no %s point" % (kind, got[1], kind)
        BC.CHECKED["a polygon being drawn snaps to its own corners and sides"] += 1

    def op_dash_poly_side():
        # (0.37.8, the owner: "a middle grabber on the dashed polygon, instead of just
        # corners") the grip in the middle of a side dragged: that side's two corners move
        # straight across it as far as the grip went across it, every other corner, its note
        # and tag as they were; worked out from its corners, not from DashPolygon
        polys = [e for e in s.entities.values() if isinstance(e, M.DashPolygon)]
        if not polys:
            op_dash_poly()
            polys = [e for e in s.entities.values() if isinstance(e, M.DashPolygon)]
            if not polys:
                return
        e = rnd.choice(polys)
        n = len(e.points)
        k = rnd.randrange(n)
        a, b = e.points[k], e.points[(k + 1) % n]
        L = G.dist(a, b)
        if L < 1e-6:
            return
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        assert G.dist(e.grips()[n + k], mid) < 1e-9, "no grip in the middle of a side"
        to = (round((mid[0] + rnd.uniform(-1, 1) * s.k()) / 0.125) * 0.125,
              round((mid[1] + rnd.uniform(-1, 1) * s.k()) / 0.125) * 0.125)
        v.set_selection({e.id})
        v.run(C.GripCmd, e, n + k)
        type_in(v, fmt(to))
        finish()
        got = s.entities.get(e.id)
        assert got is not None, "a dashed polygon's side dragged erased it"
        u = tuple(float(c) for c in fmt(to).split(","))
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        d = (u[0] - mid[0]) * nx + (u[1] - mid[1]) * ny
        want = list(e.points)
        want[k] = (a[0] + nx * d, a[1] + ny * d)
        want[(k + 1) % n] = (b[0] + nx * d, b[1] + ny * d)
        tol = 1e-9 * max(1.0, abs(a[0]) + abs(a[1]), s.k())
        assert len(got.points) == n and all(G.dist(p_, q_) < tol
                                            for p_, q_ in zip(got.points, want)), \
            "a dashed polygon's side dragged: %r, not %r" % (got.points, want)
        assert (got.text, got.note_at, got.tag_at) == (e.text, e.note_at, e.tag_at), \
            "a dashed polygon's side dragged moved its note or tag"
        BC.CHECKED["dashed polygon: a side's middle grip moves that side"] += 1

    def op_dash_poly():
        # (0.26: a dashed polygon through its command and window: its corners clicked one by
        # one, closed with C or Enter; a note, belonging to nothing or to a device from the
        # list). Worked out here from the corners typed: its corners are those typed (one in
        # a straight run with its neighbors is no corner), every dash lies on its outline, and
        # three corners in a line make none (the command waits)
        from kanzonascad import tags
        pts = []
        for _i in range(rnd.randint(3, 6)):
            q = pt()
            if not pts or G.dist(q, pts[-1]) > 1e-9:
                pts.append(q)
        devs = tags.device_choices(p)
        dev = rnd.choice(devs)[1] if devs and rnd.random() < 0.4 else None
        text = rnd.choice(["", "BY OTHERS", "FIELD\nDEVICES"])
        here = s
        win.ask_dash_box = lambda box: {"text": text, "device": dev, "pick": False}
        try:
            before = set(here.entities)
            v.run(C.DashPolygonCmd)
            for q in pts:
                v.input_text("#" + fmt(q))
            own_snap_check()
            v.input_text(rnd.choice(["C", ""]))
            waiting = v.cmd is not None
        finally:
            del win.ask_dash_box
            if v.cmd is not None:
                v.escape()
        new = [e for i, e in here.entities.items() if i not in before]
        ring = [q for i, q in enumerate(pts) if i == 0 or G.dist(q, pts[i - 1]) > 1e-9]
        while len(ring) > 1 and G.dist(ring[0], ring[-1]) <= 1e-9:
            ring.pop()
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])))
        scale = max(1.0, max(abs(c) for q in ring for c in q)) ** 2
        if len(ring) < 3 or area <= 1e-9 * scale:
            assert not new and waiting, "a dashed polygon with no area: %r" % new
            BC.CHECKED["dashed polygon: none without area"] += 1
            return
        assert len(new) == 1 and isinstance(new[0], M.DashPolygon), \
            "Dashed polygon made %r" % new
        e = new[0]
        sides = list(zip(e.points, e.points[1:] + e.points[:1]))
        for q in e.points:
            assert any(G.dist(q, r) <= 1e-9 for r in ring), "a corner %r not clicked" % (q,)
        for q in ring:
            assert any(G.dist_to_segment(q, a, b) <= 1e-6 for a, b in sides), \
                "a corner clicked, %r, not on its outline" % (q,)
        for a, b in e.dash_pieces():
            assert any(G.dist_to_segment(a, c, d) <= 1e-6 and G.dist_to_segment(b, c, d) <= 1e-6
                       for c, d in sides), "a dash off its outline"
        assert e.text == text
        if dev is not None:
            # (a device with no tag, a copy of a typed one left CR?, 0.30.8: none shown)
            assert e.tag() == (dev.attrs.get("TAG") or ""), "the polygon shows %r, not %r" % (
                e.tag(), dev.attrs.get("TAG"))
            BC.CHECKED["dashed polygon belongs to a device"] += 1
        BC.CHECKED["dashed polygon"] += 1

    def op_symbol_extras():
        # (0.37: a symbol shows any other attribute ticked under its tag, none to start; the
        # owner, Dec 12 2026. Worked out from the copy's values: each ticked one with a value
        # is drawn once, below its tag unless dragged; one not ticked isn't drawn)
        syms = [e for e in s.inserts() if e.defn is not None and e.defn.kind == "symbol" and
                e.defn.tag_pos is not None and "TAG" not in e.hidden and
                not v.layer_locked(e.layer)]
        if not syms:
            return
        e = rnd.choice(syms)
        spots = {a["attr"] for a in e.defn.attr_texts}
        value = rnd.choice(["ACME", "700-X%d" % rnd.randint(1, 99), "10"])
        name = rnd.choice(["MFR", "CAT", "IPA"])
        if name in spots or name in e.extra_keys():
            return
        before = [t.text for t in e.world_entities() if isinstance(t, M.Text)]
        with p.edit("an attribute") as ed:
            ed.change(s, e.copy(attrs=dict(e.attrs, **{name: value})))
        e = s.entities[e.id]
        if name not in e.extra_keys():
            got = [t.text for t in e.world_entities() if isinstance(t, M.Text)]
            assert got.count(value) == before.count(value), \
                "%s typed on %s, not ticked, drawn anyway" % (name, e.block)
        keys = [k for k in e.extra_keys() if k != name] + [name]
        with p.edit("show it") as ed:
            ed.change(s, e.copy(label=",".join(keys)))
        e = s.entities[e.id]
        got = [t for t in e.world_entities() if isinstance(t, M.Text) and t.text == value]
        assert len(got) == before.count(value) + 1, "%s ticked on %s: %r drawn %d times" % (
            name, e.block, value, len(got) - before.count(value))
        tag = e.tag_text()
        if tag is not None and name not in e.attr_at and abs(tag.angle) < 1e-9:
            assert any(t.pos[1] < tag.pos[1] - 1e-9 for t in got), \
                "%s ticked on %s: not under its tag" % (name, e.block)
            BC.CHECKED["a symbol's other attribute ticked: under its tag"] += 1
        BC.CHECKED["a symbol's other attribute: drawn only when ticked"] += 1

    def op_group():
        # (0.37: GROUP and UNGROUP through their commands, as a user would). What they must
        # do, worked out from the objects: GROUP puts what was selected in one new group and
        # changes nothing else, in one step of Undo; a click on one of them then picks the
        # whole group (but what is on a layer turned off or locked); UNGROUP of one object
        # takes all of its group out of it
        if rnd.random() < 0.3:
            inside = [e for e in s.entities.values() if e.group]
            if inside:
                x = rnd.choice(inside)
                was = {i for i, e in s.entities.items() if e.group == x.group}
                v.set_selection({x.id})
                n = len(p.undo_stack)
                v.run(C.UngroupCmd)
                finish()
                assert all(s.entities[i].group is None for i in was), \
                    "UNGROUP left objects of the group in it"
                assert len(p.undo_stack) == n + 1, "UNGROUP took %d steps" % (
                    len(p.undo_stack) - n)
                BC.CHECKED["UNGROUP takes the whole group apart"] += 1
                return
        cand = [e for e in some(rnd.randint(2, 5)) if not isinstance(e, M.WireCross) and
                BC.selectable(v, e)]
        if len(cand) < 2:
            return
        ids = {e.id for e in cand}
        had = {e.group for e in s.entities.values() if e.group}
        rest = {i: e.to_dict() for i, e in s.entities.items() if i not in ids}
        v.set_selection(ids)
        n = len(p.undo_stack)
        v.run(C.GroupCmd)
        finish()
        names = {s.entities[i].group for i in ids}
        assert len(names) == 1 and None not in names, "GROUP made groups %s" % names
        assert names.isdisjoint(had), "GROUP used a group's name already taken"
        assert len(p.undo_stack) == n + 1, "GROUP took %d steps" % (len(p.undo_stack) - n)
        assert {i: e.to_dict() for i, e in s.entities.items() if i not in ids} == rest, \
            "GROUP changed an object not selected"
        BC.CHECKED["GROUP makes one new group"] += 1
        v.set_selection(set())
        x = s.entities[rnd.choice(sorted(ids))]
        q = _spot(v, x)
        if q is not None:
            _click(v, q)
            assert ids <= v.sel and v.sel == BC.with_groups(v, {x.id}), \
                "a click on an object of a group picked %d of its %d" % (
                    len(v.sel & ids), len(ids))
            BC.CHECKED["a click picks the whole group"] += 1
        v.set_selection(set())

    def op_join():
        # (0.26: Join, through its command, as a user would: lines drawn end to end with LINE
        # (and a polyline or an arc carried on from them, an end a hair off now and then),
        # then those and a few others selected and joined). What Join must do, worked out
        # from the objects: nothing else changes; the joinable ones selected (lines, arcs,
        # open polylines) cover the same as before, as long in all; and of what is left no
        # two straight ones meet end to end alone there (no third end) without one lying back
        # over the other, nor two arcs of one circle end to start: those should have joined
        from kanzonascad import join as J
        before = set(s.entities)
        q = pt()
        k = world["k"]
        v.run(C.LineCmd)
        type_in(v, fmt(q))
        for _i in range(rnd.randint(1, 3)):
            if v.cmd is None:
                break
            q = (q[0] + rnd.choice([-1, 0, 1, 2]) * 0.5 * k, q[1] + rnd.choice([-1, 0, 1]) *
                 0.5 * k)
            v.input_text(fmt(q))
        finish()
        if rnd.random() < 0.4:
            off = (rnd.choice([0.0, 0.0, 0.003]) * k, 0.0)
            a = (q[0] + off[0], q[1])
            v.run(C.PolylineCmd)
            type_in(v, fmt(a), fmt((a[0] + 0.5 * k, a[1])), fmt((a[0] + 0.5 * k, a[1] + 0.5 * k)))
            finish()
        elif rnd.random() < 0.3:
            v.run(C.ArcCmd)
            type_in(v, fmt(q), fmt((q[0] + 0.5 * k, q[1] + 0.5 * k)), fmt((q[0] + k, q[1])))
            finish()
        drawn = [i for i in s.entities if i not in before]
        others = [e.id for e in some(rnd.randint(0, 3))]
        picked = {i for i in drawn + others if i in s.entities and
                  not v.layer_locked(s.entities[i].layer)}
        if not picked:
            return
        was = {i: e for i, e in s.entities.items()}
        v.set_selection(picked)
        n = len(p.undo_stack)
        v.run(C.JoinCmd)
        finish()
        assert len(p.undo_stack) <= n + 1, "Join took more than one step"
        gone = [i for i in was if i not in s.entities]
        for i, e in was.items():
            if i in s.entities and i not in picked:
                assert s.entities[i].to_dict() == e.to_dict(), "Join changed an object not picked"
        assert all(i in picked and J.joinable(was[i]) for i in gone), \
            "Join took away an object it can't join"
        new = [e for i, e in s.entities.items() if i not in was]
        olds = [was[i] for i in gone]

        def samples(e):
            if isinstance(e, M.Arc):
                sw = G.sweep(e.start, e.end)
                return [G.polar(e.center, e.radius, e.start + sw * t) for t in (0, .3, .5, 1)]
            if isinstance(e, M.Circle):
                return [G.polar(e.center, e.radius, a) for a in (0, 90, 200)]
            pts_ = [e.p1, e.p2] if isinstance(e, M.Line) else list(e.points)
            out = list(pts_)
            for a, b in zip(pts_, pts_[1:]):
                out.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            return out

        def length(e):
            if isinstance(e, M.Arc):
                return math.radians(G.sweep(e.start, e.end)) * e.radius
            if isinstance(e, M.Circle):
                return 2 * math.pi * e.radius
            pts_ = [e.p1, e.p2] if isinstance(e, M.Line) else list(e.points)
            if isinstance(e, M.Polyline) and e.closed:
                pts_ = pts_ + pts_[:1]
            return sum(G.dist(a, b) for a, b in zip(pts_, pts_[1:]))
        tol = 1e-6 * max(1.0, k)
        for a in olds:
            for q in samples(a):
                assert min((b.distance(q) for b in new), default=1.0) <= tol, \
                    "Join lost a piece at %r" % (q,)
        for b in new:
            for q in samples(b):
                assert min((a.distance(q) for a in olds), default=1.0) <= tol, \
                    "Join drew something new at %r" % (q,)
        assert abs(sum(map(length, olds)) - sum(map(length, new))) <= tol * (len(olds) + 1), \
            "joined, not as long in all"
        if gone:
            BC.CHECKED["Join covers what it joined"] += 1
        left = [s.entities[i] for i in picked if i in s.entities] + new
        ends = []
        for e in left:
            if not J.joinable(e):
                continue
            if isinstance(e, M.Arc):
                ends += [(e.start_point(), e, 0), (e.end_point(), e, 1)]
            elif isinstance(e, M.Line):
                ends += [(e.p1, e, 0), (e.p2, e, 1)]
            else:
                ends += [(e.points[0], e, 0), (e.points[-1], e, 1)]
        for qa, a, ea in ends:
            here_ = [(qb, b, eb) for qb, b, eb in ends if G.dist(qa, qb) <= 1e-6]
            if len(here_) != 2:
                continue
            (_q1, x, ex), (_q2, y, ey) = here_
            if x is y:
                continue
            if isinstance(x, M.Arc) != isinstance(y, M.Arc):
                continue
            if isinstance(x, M.Arc):
                same = G.dist(x.center, y.center) <= 1e-6 and abs(x.radius - y.radius) <= 1e-6
                assert not (same and ex != ey and G.sweep(x.start, x.end) +
                            G.sweep(y.start, y.end) <= 360.0 + 1e-9), \
                    "two arcs of one circle left end to start at %r" % (qa,)
                continue

            def leg(e, end):
                pts_ = [e.p1, e.p2] if isinstance(e, M.Line) else list(e.points)
                a_, b_ = (pts_[0], pts_[1]) if end == 0 else (pts_[-1], pts_[-2])
                L = G.dist(a_, b_)
                return ((b_[0] - a_[0]) / L, (b_[1] - a_[1]) / L)
            u, w = leg(x, ex), leg(y, ey)
            back = abs(u[0] * w[1] - u[1] * w[0]) <= 1e-9 and u[0] * w[0] + u[1] * w[1] > 0
            assert back, "two lines or polylines left end to end alone at %r: not joined" % (qa,)
        BC.CHECKED["Join leaves nothing it could join"] += 1

    def op_simplify():
        # (0.35: Simplify, through its command, as a user would, on a part drawn with LINE and
        # CIRCLE off on its own: a 4 x 2 outline, a line drawn again over part of its bottom
        # edge, a line inside it, a hole near a corner and a speck beside it; then those picked
        # and simplified with random options.) What Simplify must do, worked out from the
        # objects: one step; nothing not picked changes; only lines, polylines, arcs and circles
        # go; what remains covers every outline edge and keeps the hole; with duplicates only,
        # every piece taken away lies on what is left; with small details, only pieces smaller
        # than the size go (or duplicates); with the outline, the line inside goes; and Undo
        # puts back exactly what was there
        k = world["k"]
        q = clear_of_drawing(k)
        if q is None:
            return
        before = set(s.entities)
        w, h = 4.0 * k, 2.0 * k
        corners = [q, (q[0] + w, q[1]), (q[0] + w, q[1] + h), (q[0], q[1] + h), q]
        v.run(C.LineCmd)
        type_in(v, *[fmt(c) for c in corners])
        finish()
        v.run(C.LineCmd)
        type_in(v, fmt((q[0] + 0.5 * k, q[1])), fmt((q[0] + 2.0 * k, q[1])))
        finish()
        inner = (q[0] + 1.0 * k, q[1] + 1.0 * k), (q[0] + 3.0 * k, q[1] + 1.0 * k)
        v.run(C.LineCmd)
        type_in(v, fmt(inner[0]), fmt(inner[1]))
        finish()
        hole = (q[0] + 0.3 * k, q[1] + 0.3 * k)
        v.run(C.CircleCmd)
        type_in(v, fmt(hole), "%.12g" % (0.1 * k))
        finish()
        speck = (q[0] + w + 1.0 * k, q[1])
        v.run(C.LineCmd)
        type_in(v, fmt(speck), fmt((speck[0] + 0.03 * k, speck[1])))
        finish()
        drawn = [i for i in s.entities if i not in before]
        picked = {i for i in drawn if not v.layer_locked(s.entities[i].layer)}
        if len(picked) != len(drawn) or len(drawn) < 8:
            BC.CHECKED["Simplify part not drawn whole: skipped"] += 1
            return
        opts = {"dupes": rnd.random() < 0.7, "small": rnd.choice([None, 0.1 * k]),
                "outline": rnd.random() < 0.5}
        was = {i: e for i, e in s.entities.items()}
        v.set_selection(picked)
        n = len(p.undo_stack)
        win.ask_simplify = lambda _count, _show: dict(opts)
        try:
            v.run(C.SimplifyCmd)
            finish()
        finally:
            del win.ask_simplify
        assert len(p.undo_stack) <= n + 1, "Simplify took more than one step"
        gone = [i for i in was if i not in s.entities]
        for i, e in was.items():
            if i in s.entities:
                assert s.entities[i].to_dict() == e.to_dict(), "Simplify changed an object"
        assert all(i in picked and was[i].kind in ("line", "polyline", "arc", "circle")
                   for i in gone), "Simplify took away an object it must keep"
        left = [s.entities[i] for i in picked if i in s.entities] + \
            [e for i, e in s.entities.items() if i not in was]
        tol = 1e-6 * max(1.0, k)

        def on_left(pt_):
            return min((e.distance(pt_) for e in left), default=1.0) <= tol
        for a, b in zip(corners, corners[1:]):
            for t in (0.0, 0.1, 0.5, 0.9):
                at = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                assert on_left(at), "Simplify lost the outline at %r" % (at,)
        assert any(e.kind == "circle" and G.dist(e.center, hole) <= tol for e in left), \
            "Simplify took away a hole"
        BC.CHECKED["Simplify keeps the outline and its holes"] += 1
        if opts["dupes"] and not opts["small"] and not opts["outline"]:
            for i in gone:
                e = was[i]
                ps = [e.p1, e.p2] if e.kind == "line" else []
                for a in ps + [((ps[0][0] + ps[1][0]) / 2, (ps[0][1] + ps[1][1]) / 2)] * bool(ps):
                    assert on_left(a), "Simplify took away a piece that wasn't a duplicate"
            BC.CHECKED["Simplify (duplicates) takes only what is drawn twice"] += 1
        if opts["small"] and not opts["outline"]:
            for i in gone:
                bb = was[i].bbox()
                small_ = max(bb[2] - bb[0], bb[3] - bb[1]) < opts["small"]
                assert small_ or opts["dupes"], "Simplify took away a piece not small"
            assert not any(G.dist(was[i].p1, speck) <= tol for i in picked
                           if i in s.entities and s.entities[i].kind == "line"), \
                "Simplify left a small detail"
            BC.CHECKED["Simplify (small details) takes the small ones"] += 1
        if opts["outline"]:
            assert not any(e.kind == "line" and e.distance(((inner[0][0] + inner[1][0]) / 2,
                                                             inner[0][1])) <= tol for e in left), \
                "Simplify (outline) left a line inside"
            BC.CHECKED["Simplify (outline) takes what is inside"] += 1
        if gone and rnd.random() < 0.5:
            v.undo()
            assert {i: e.to_dict() for i, e in s.entities.items()} == \
                {i: e.to_dict() for i, e in was.items()}, "Undo of Simplify didn't put it back"
            BC.CHECKED["Undo of Simplify puts it back"] += 1

    def op_bus_swap():
        # (0.26: a bus from one symbol's three pins to another's with W, phases 1 and 3
        # swapped). The same bus without W first, undone: then with W the first wire lands
        # where the plain bus's third did and the third where its first did, the second as
        # it did; every pin has its wire; the bus's wires cross only in plain crosses (no end
        # on another, none lying on another). Or, with no room to cross over, it says so and
        # draws nothing
        sides = []
        for e in s.inserts():
            for _n, q in e.pin_points():
                got = C.pin_side(s, q)
                if got is not None and len(got[0]) == 3 and abs(got[1] - 0.5) < 1e-9:
                    sides.append((e.id, got[0]))
        if len(sides) < 2:
            return
        (ia, a), (ib, b) = rnd.sample(sides, 2)
        if ia == ib:
            return
        start = rnd.choice(a)
        a = C.pin_side(s, start)[0]
        click = rnd.choice(b)
        b = C.pin_side(s, click)[0]

        def run(swap):
            before = set(s.entities)
            n = len(p.undo_stack)
            msgs = []
            v.messaged.connect(msgs.append)
            try:
                v.run(C.BusCmd)
                v.input_text(fmt(start))
                if v.cmd is None:
                    return None, msgs, False
                if swap:
                    v.input_text("W")
                v.input_text(fmt(click))
                done = v.cmd is None
                if not done:
                    v.escape()
            finally:
                v.messaged.disconnect(msgs.append)
            new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
            if not done or len(p.undo_stack) != n + 1 or len(new) != 3:
                return None, msgs, done
            got = {}
            for w in new:
                ends = (w.points[0], w.points[-1])
                fa = [i for i, q in enumerate(a) for r in ends if G.dist(q, r) <= 1e-9]
                fb = [i for i, q in enumerate(b) for r in ends if G.dist(q, r) <= 1e-9]
                if len(fa) != 1 or len(fb) != 1:
                    return None, msgs, done     # (cleanup joined it to another: not checked)
                got[fa[0]] = fb[0]
            return (got, new), msgs, done
        plain, _m, _done = run(False)
        if plain is None:
            return
        p.undo()
        swapped, msgs, done = run(True)
        if swapped is None and done:
            BC.CHECKED["bus swap joined by cleanup: skipped"] += 1
            return
        if swapped is None:
            # (a refusal that says why counts: the swapped wires cross on the way, and one
            # would run through a pin or pass one without joining it; the long battery,
            # 0.32, seed 6603, step 240: "The bus would run through M102's pin T1"; or one
            # would lie along another circuit's wire, 0.35.7's BUS_ALONG_WHY, seed 9555, step
            # 55: "Not drawn: a wire of it would lie along wire 1009")
            assert any("Swap 1 and 3" in m or "Not landed" in m or "can't" in m or
                       "would run through" in m or "without joining it" in m or
                       "would lie along wire" in m
                       for m in msgs), "a swapped bus didn't land and said nothing: %r" % msgs
            BC.CHECKED["bus swap: no room, said"] += 1
            return
        got, new = swapped
        want = {i: plain[0][{0: 2, 2: 0}.get(i, i)] for i in range(3)}
        assert got == want, "phases 1 and 3 swapped landed %r, the plain bus %r" % (
            got, plain[0])
        for w in new:
            for o in new:
                if o is w:
                    continue
                for q in (w.points[0], w.points[-1]):
                    assert min(G.dist_to_segment(q, c, d) for c, d in zip(o.points, o.points[1:])) \
                        > 1e-6, "a swapped bus's wire ends on another at %r" % (q,)
                for c, d in zip(w.points, w.points[1:]):
                    for e_, f_ in zip(o.points, o.points[1:]):
                        u = (d[0] - c[0], d[1] - c[1])
                        x = (f_[0] - e_[0], f_[1] - e_[1])
                        if abs(u[0] * x[1] - u[1] * x[0]) > 1e-9 * (1 + abs(u[0]) + abs(u[1])) \
                                * (1 + abs(x[0]) + abs(x[1])):
                            continue
                        if G.dist_to_segment(e_, c, d) > 1e-9 and \
                                G.dist_to_segment(f_, c, d) > 1e-9 and \
                                G.dist_to_segment(c, e_, f_) > 1e-9:
                            continue
                        uu = u[0] ** 2 + u[1] ** 2
                        t = sorted(((r[0] - c[0]) * u[0] + (r[1] - c[1]) * u[1]) / uu
                                   for r in (e_, f_))
                        assert t[1] <= 1e-9 or t[0] >= 1 - 1e-9, \
                            "two wires of a swapped bus lie on each other"
        BC.CHECKED["bus swaps phases 1 and 3"] += 1

    def op_fp_label_hidden():
        # (0.26: "Footprint tag sizing not consistent when showing/hiding") a footprint's
        # label lines all hidden (the Footprint label menu's none), Footprint label height or
        # the sheet's scale changed meanwhile (text kept its size on paper, or not), then
        # shown again as its attributes window and the Properties panel show them: each line
        # the height it was; with Footprint label height changed, as that change puts every
        # footprint's label (on paper, its sheet's scale times its size, else the new height),
        # worked out here from the heights before and the sizes
        from kanzonascad import scalefit
        from kanzonascad import tags
        fs = [e for e in s.inserts() if tags.is_footprint(e) and not v.layer_locked(e.layer)
              and e.label_texts() and not e.fixed]
        if not fs:
            return
        f = rnd.choice(fs)
        label = f.label
        had = {k: t.height for k, t in f.label_texts()}
        sizes = {k: f.label_size(k)[0] for k in had}
        k0 = s.k()
        v.set_selection({f.id})
        win.acts["fp_label_none"].trigger()
        assert not s.entities[f.id].label, "Footprint label, none: still %r" % (
            s.entities[f.id].label)
        ho = float(p.settings.get("fp_label_height", 0.08))
        hn = ho
        if rnd.random() < 0.5:
            hn = rnd.choice([0.06, 0.08, 0.1, 0.125])
            with p.edit("Project properties") as ed:
                ed.project_settings({"fp_label_height": hn})
        tk0 = s.text_scale_k or k0
        scaled = False
        if rnd.random() < 0.4 and s is not p.title_block:
            name, val = rnd.choice(scalefit.presets_like(s.scale_name))
            if 1.0 / val <= MAX_K:
                scalefit.apply(p, s, name, val, paper_text=False)
                scaled = abs(s.k() - k0) > 1e-12
        cur = s.entities[f.id]
        with p.edit("Attributes") as ed:
            for sh, e in win.attribute_changes(p, s, cur, dict(cur.attrs), {"label": label}):
                ed.change(sh, e)
        now = {k: t.height for k, t in s.entities[f.id].label_texts()}
        # (0.38.1: the label is sized as the footprint's rule says, worked out from it, its
        # block and the sheet: its own choice, else drawing-sized if imported, else its
        # block's; keeping its printed size, at the sheet's scale now; keeping its size in the
        # drawing, at the scale its drawing text was sized for; else as the sheet's text, kept
        # in the drawing by the scale change here; seed 38101, step 985: a footprint whose
        # block keeps its printed size, shown again at 1:1 after 1:3)
        rule = cur.keep if cur.keep is not None else False if cur.fixed else \
            cur.defn.keep_text if cur.defn is not None else None
        fac = s.k() if rule else (s.drawing_text_k or s.k()) if rule is False else tk0
        want = dict(had) if hn == ho and not (scaled and rule is not None) else \
            {k: (sizes[k] or hn) * fac for k in had}
        assert set(now) == set(want), "shown again: lines %r, not %r" % (sorted(now),
                                                                        sorted(want))
        for k in want:
            assert abs(now[k] - want[k]) <= 1e-9 * max(1.0, want[k]), \
                "footprint label line %s shown again %r tall, not %r" % (k, now[k], want[k])
        BC.CHECKED["footprint label lines hidden and shown again"] += 1

    def op_array():
        # (0.16.5: copies in rows and columns, or round a center: exactly where they go)
        sel = [e for e in some(rnd.randint(1, 3)) if not isinstance(e, (M.Wire, M.WireCross))]
        if not sel:
            return
        before = set(s.entities)
        v.set_selection({e.id for e in sel})
        v.run(C.ArrayCmd)
        if rnd.random() < 0.7:
            rows, cols = rnd.randint(1, 3), rnd.randint(1, 3)
            dr, dc = rnd.choice([-1, 1]) * rnd.randint(1, 8) * 0.25, \
                rnd.choice([-1, 1]) * rnd.randint(1, 8) * 0.25
            type_in(v, "R", str(rows), str(cols), "%.12g" % dr, "%.12g" % dc)
            shifts = [(c * dc, r * dr) for r in range(rows) for c in range(cols) if r or c]
        else:
            n = rnd.randint(2, 5)
            type_in(v, "P", fmt(pt()), str(n), "360")
            shifts = None
        finish()
        assert v.cmd is None and not v.selection(), \
            "Array ended with %d object(s) still selected" % len(v.selection())
        BC.CHECKED["Array lets go of what it copied"] += 1
        # (what the step drew on a list's page of its own, a bill of materials drawn again for
        # the parts it copied, isn't a copy; nor is a callout or detail copied without its
        # other half made: the sweep, 0.33, seeds 6802, 6804, 6808 and 6809)
        drew = set(s.report_ids)
        new = [e for i, e in s.entities.items() if i not in before and i not in drew]
        lone = lone_views(sel)
        sel = [e for e in sel if e.id not in lone]
        want = (len(shifts) if shifts is not None else n - 1) * len(sel)
        assert len(new) == want, "Array made %d objects, not %d" % (len(new), want)
        if shifts:
            def key(e):
                # (a ladder by its left rail's top: its copies are numbered on, their numbers
                # other widths; a callout or detail by where it is, place_of)
                if isinstance(e, M.Ladder):
                    return e.a
                if isinstance(e, (M.Callout, M.Detail)):
                    return place_of(e)[:2]
                return e.pos if isinstance(e, M.Insert) else e.bbox()[:2]
            # (matched within a millionth, not rounded to six places: 0.1666625 and a hair
            # under it round apart, a copy's place a trillionth off was taken as wrong, CI
            # seed 334)
            got = sorted((e.kind, key(e)[0], key(e)[1]) for e in new)
            exp = sorted((e.kind, key(e)[0] + dx, key(e)[1] + dy)
                         for dx, dy in shifts for e in sel)
            left = list(got)
            for k, x, y in exp:
                hit = next((g for g in left if g[0] == k and abs(g[1] - x) <= 1e-6 and
                            abs(g[2] - y) <= 1e-6), None)
                assert hit is not None, "Array put no %s copy at %s (copies at %s)" % (
                    k, (x, y), [g[1:] for g in got if g[0] == k][:4])
                left.remove(hit)
            BC.CHECKED["array where they go"] += 1

    def op_array_edit():
        # (0.21: an array changed with Edit array as the owner would: a copy picked, a new
        # spacing typed, the rest kept with Enter: every copy still the array's lands where its
        # place in rows and columns puts it from the source as it is now, those that had left
        # the array stay where they were; worked out from the array's record and the sheet)
        from kanzonascad import arrays
        live = [aid for aid in s.arrays if arrays.alive(s, aid) and
                s.arrays[aid]["mode"] == "R" and arrays.members(s, aid)]
        if not live:
            return
        aid = rnd.choice(live)
        a = s.arrays[aid]
        have = arrays.members(s, aid)
        def kept(e):
            # (but its strip group mark, worked out again from where the terminals are: the
            # copies beside one moved away, it is in a row no longer; checked after every
            # step, strip_groups_right; the sweep, 0.33, seed 7002, step 1235)
            d = e.to_dict()
            if "attrs" in d:
                d["attrs"] = {x: y for x, y in d["attrs"].items() if x != STRIPGRP}
                if p.settings.get("tags_auto") and not tags_mod.locked(e):
                    # (nor its tag with Number tags automatically on: the copies moved, the
                    # page's order changed and a device that left the array renumbered,
                    # CR802 to CR805, as tags_in_order checks after every step; the sweep,
                    # 0.37, seed 10107, step 1409)
                    d["attrs"].pop("TAG", None)
            return d
        left = {j: kept(s.entities[j]) for k, ids in a["items"].items()
                if int(k) not in have for j in ids if j in s.entities}
        pick = rnd.choice([j for ids in have.values() for j in ids])
        rows, cols = int(a["vals"][0]), int(a["vals"][1])
        dr = rnd.choice([-1, 1]) * rnd.randint(1, 8) * 0.25 * s.k()
        dc = rnd.choice([-1, 1]) * rnd.randint(1, 8) * 0.25 * s.k()
        v.set_selection({pick})
        v.run(C.ArrayEditCmd)
        if v.cmd is None:
            return
        v.enter()
        v.enter()
        v.input_text("%.12g" % dr)
        if v.cmd is not None:
            v.input_text("%.12g" % dc)
        finish()
        src = [s.entities[i] for i in a["source"]]
        now = s.arrays.get(aid)
        assert now is not None, "Edit array lost the array"
        offs = arrays.offsets("R", [rows, cols, dr, dc])
        for k, ids in now["items"].items():
            for e, j in zip(src, ids):
                want = arrays.place(e, offs[int(k)])
                assert j in s.entities and arrays._same(s.entities[j], want), \
                    "Edit array left copy %s of %s elsewhere" % (k, e.kind)
        for j, d in left.items():
            assert j in s.entities and kept(s.entities[j]) == d, \
                "Edit array moved a copy that had left the array"
        BC.CHECKED["array edited where they go"] += 1

    def op_offset():
        # (0.16.5: a copy a set distance away, smaller or bigger)
        a = pt()
        w, h = rnd.randint(2, 8) * 0.25, rnd.randint(2, 8) * 0.25
        kind = rnd.choice(["rect", "line", "circle"])
        with p.edit("to offset") as ed:
            if kind == "rect":
                e = ed.add(s, M.Polyline([a, (a[0] + w, a[1]), (a[0] + w, a[1] + h),
                                          (a[0], a[1] + h)], True))
                on, inside = (a[0] + w / 2, a[1]), (a[0] + w / 2, a[1] + h / 2)
                outside = (a[0] + w / 2, a[1] - 1)
            elif kind == "line":
                e = ed.add(s, M.Line(a, (a[0] + w, a[1])))
                on, inside, outside = (a[0] + w / 2, a[1]), (a[0] + w / 2, a[1] + 1), \
                    (a[0] + w / 2, a[1] - 1)
            else:
                e = ed.add(s, M.Circle(a, w))
                on, inside, outside = (a[0] + w, a[1]), a, (a[0] + 3 * w, a[1])
        d = rnd.randint(1, 3) * 0.125
        side = rnd.choice([inside, outside])
        before = set(s.entities)
        v.set_selection(set())
        v.run(C.OffsetCmd)
        type_in(v, "%.12g" % d)
        v.cmd.pick(on)
        if v.cmd is not None and v.cmd.ent is not None and v.cmd.ent.id == e.id:
            v.cmd.point(side)
        else:
            finish()
            return                      # (another object nearer the pick)
        finish()
        new = [x for i, x in s.entities.items() if i not in before]
        out = side is outside
        if kind == "rect":
            if not out and (2 * d >= min(w, h) - 1e-9):
                assert not new, "a rectangle offset past its middle was made"
                return
            k = d if out else -d
            exp = (a[0] - k, a[1] - k, a[0] + w + k, a[1] + h + k)
            assert len(new) == 1 and all(abs(x - y) < 1e-9 for x, y in zip(new[0].bbox(), exp)), \
                "offset rectangle %s, not %s" % (new and new[0].bbox(), exp)
        elif kind == "line":
            exp = a[1] + (-d if out else d)
            assert len(new) == 1 and abs(new[0].p1[1] - exp) < 1e-9 and \
                abs(new[0].p2[1] - exp) < 1e-9, "offset line not %s away" % d
        else:
            exp = w + d if out else w - d
            assert len(new) == 1 and abs(new[0].radius - exp) < 1e-9, \
                "offset circle radius %s, not %s" % (new and new[0].radius, exp)
        BC.CHECKED["offset where it goes"] += 1

    def op_mid_grip():
        # (0.16.5: a rectangle's side dragged by its middle grip: still a rectangle, that side
        # moved straight out or in by how far the grip went across it)
        rects = [e for e in s.entities.values() if type(e) is M.Polyline and e.closed and
                 len(e.points) == 4 and all((abs(q[0] - r[0]) < 1e-9 or abs(q[1] - r[1]) < 1e-9)
                                            and G.dist(q, r) > 1e-6
                                            for q, r in zip(e.points, e.points[1:] + e.points[:1]))]
        # (four sides of some length: a rectangle squashed flat, a side dragged onto the one
        # across, has sides of none, and no way across them to move, seed 31)
        if not rects:
            return
        e = rnd.choice(rects)
        k = rnd.randrange(4)
        to = pt()
        v.set_selection(set())
        v.run(C.GripCmd, e, 4 + k)
        v.input_text(fmt(to))
        finish()
        got = s.entities[e.id]
        a, b = e.points[k], e.points[(k + 1) % 4]
        horiz = abs(a[1] - b[1]) < 1e-9
        for i, q in enumerate(got.points):
            if i in (k, (k + 1) % 4):
                assert (abs(q[1] - to[1]) < 1e-9) if horiz else (abs(q[0] - to[0]) < 1e-9), \
                    "a side dragged to %s went to %s" % (to, q)
            else:
                assert q == e.points[i], "a middle grip moved another corner"
        BC.CHECKED["middle grip"] += 1

    def op_number():
        # (0.16.6: texts on a grid of rows and columns, numbered: each takes the number its
        # place in the order gives it, worked out from the grid the battery made; Dec 8 2026:
        # or an attribute of blocks on such a grid, two blocks of different sizes and base
        # points mixed, lined up by the middles of their boxes, the owner's drives' IP
        # addresses)
        from kanzonascad import numbering as N
        rows, cols = rnd.randint(1, 4), rnd.randint(1, 3)
        a = pt()
        on_blocks = rnd.random() < 0.4
        dx, dy = rnd.choice([1.0, 1.5, 2.0]), rnd.choice([0.25, 0.5])
        if on_blocks:
            dy = rnd.choice([0.75, 1.0])
        grid = {}
        with p.edit("texts to number") as ed:
            if on_blocks:
                for name, x0, y0, w, h in (("Battery numbered big", 0.0, 0.0, 0.6, 0.45),
                                           ("Battery numbered small", -0.2, -0.15, 0.4, 0.3)):
                    if name not in p.blocks:
                        ed.block(M.BlockDef(name, "symbol", [M.Polyline(
                            [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], True)],
                            attr_texts=[{"attr": "BATN", "pos": (x0, y0 - 0.1),
                                         "height": 0.05}], role="parent"))
            for r in range(rows):
                for c in range(cols):
                    word = rnd.choice(["X", "TERM", "Relay 1 Common", "1"])
                    mid = (a[0] + c * dx, a[1] - r * dy)
                    if on_blocks:
                        big = rnd.random() < 0.5
                        d = p.blocks["Battery numbered big" if big else "Battery numbered small"]
                        at_ = (mid[0] - 0.3, mid[1] - 0.225) if big else mid
                        t = ed.add(s, M.Insert(d.name, at_, defn=d, attrs={"BATN": word}))
                    else:
                        t = ed.add(s, M.Text(mid, word, 0.1))
                    grid[t.id] = (r, c, word)
        how = {"sequence": rnd.choice(N.SEQUENCES), "prefix": rnd.choice(["", "S", "TB1-"]),
               "suffix": rnd.choice(["", "A"]), "start": "1", "step": rnd.choice([1, 2]),
               "digits": rnd.choice([0, 2]), "letter_start": "A",
               "order": rnd.choice(N.ORDERS), "mode": rnd.choice(N.MODES)}
        if how["sequence"] in ("letter", "lower"):
            how["start"] = "A" if how["sequence"] == "letter" else "a"
        if on_blocks:
            how["attr"] = "BATN"
        win.ask_numbering = lambda n, attrs=None: dict(how)
        try:
            v.set_selection(set(grid))
            v.run(C.NumberCmd)
        finally:
            del win.ask_numbering
            finish()
        names = N.labels(rows * cols, how["sequence"], how["start"], how["step"],
                         how["digits"], how["prefix"], how["suffix"], how["letter_start"])
        for i, (r, c, word) in grid.items():
            k = c * rows + r if how["order"] == "down" else r * cols + c
            want = N.apply_to(word, names[k], how["mode"])
            got = s.entities[i].attrs.get("BATN") if on_blocks else s.entities[i].text
            assert got == want, "Number %s gave row %d column %d %r, not %r (%s)" % (
                "BATN" if on_blocks else "texts", r, c, got, want, how["order"])
        BC.CHECKED["number an attribute of blocks" if on_blocks else "number texts"] += 1

    def op_number_tags():
        # (0.35.6, the owner: "automatically number those devices in order... for tag names")
        # devices on this sheet, or footprints standing for their devices, selected and their
        # tags numbered as a user does it, through Number texts or attributes: worked out here,
        # from the objects, not from numbering.py: each device (a footprint's, once) given one
        # of the tags asked for, locked, its contacts and footprints showing it; refused,
        # nothing changed, when one of those tags is another device's; and in the order asked
        # when the picks are clearly apart up and down
        from kanzonascad import numbering as N
        if s is p.title_block:
            return
        devs = tags_mod.devices(p)
        mine = [e for e in s.inserts() if tags_mod.is_device(e) and e.attrs.get("DEV") or
                tags_mod.is_footprint(e)]
        if not mine:
            return
        pick = rnd.sample(mine, min(len(mine), rnd.randint(1, 4)))
        targets, key_of = {}, {}
        for e in pick:
            got = tags_mod.parent_of(p, e, devs) if tags_mod.is_footprint(e) else None
            sh, t = got if got is not None else (s, e)
            key_of[e.id] = t.attrs.get("DEV") or ("block", t.id)
            targets.setdefault(key_of[e.id], (sh, t))
        others = {x.attrs.get("TAG", "").upper(): (o, x) for o in p.sheets for x in o.inserts()
                  if tags_mod.is_device(x) and x.attrs.get("DEV") not in targets
                  and x.attrs.get("TAG")}
        prefix = "NT%d-" % rnd.randint(100, 999)
        start = rnd.randint(1, 9)
        clash = others and rnd.random() < 0.2
        if clash:
            # (one of the tags asked for is another device's: refused)
            name = rnd.choice(sorted(others))
            m = re.fullmatch(r"(.*?)(\d+)", name)
            if m is None or int(m.group(2)) < 1:
                return
            prefix, start = m.group(1), max(1, int(m.group(2)) - rnd.randint(0, len(targets) - 1))
        how = {"attr": "TAG", "sequence": "number", "start": str(start), "step": 1,
               "digits": 0, "prefix": prefix, "suffix": "", "letter_start": "A",
               "order": rnd.choice(N.ORDERS), "mode": "replace"}
        names = ["%s%d" % (prefix, start + i) for i in range(len(targets))]
        refused = any(n.upper() in others for n in names)
        before = {k: sh.entities[t.id].to_dict() for k, (sh, t) in targets.items()}
        n_steps = len(p.undo_stack)
        win.ask_numbering = lambda n, attrs=None: dict(how)
        try:
            v.set_selection({e.id for e in pick})
            v.run(C.NumberCmd)
        finally:
            del win.ask_numbering
            finish()
        if refused:
            assert len(p.undo_stack) == n_steps and all(
                sh.entities[t.id].to_dict() == before[k] for k, (sh, t) in targets.items()), \
                "Number tags: %s asked for, another device's, but something changed" % names
            assert "Tags not numbered" in win.cmdline.history.toPlainText()
            BC.CHECKED["number tags: another device's tag refused, said"] += 1
            return
        assert len(p.undo_stack) == n_steps + 1, "Number tags took %d steps" % (
            len(p.undo_stack) - n_steps)
        now = {k: sh.entities[t.id] for k, (sh, t) in targets.items()}

        def given(x):
            # (a terminal given NT878-8 is strip NT878's terminal 8, as typing it is:
            # strips.typed_terminal; seed 9101, step 117)
            tag, term = x.attrs.get("TAG") or "", (x.attrs.get("TERM") or "").strip()
            if tag in names or not term:
                return tag
            BC.CHECKED["number tags: a terminal's as its strip and number"] += 1
            return "%s-%s" % (tag, term)
        assert sorted(given(x) for x in now.values()) == sorted(names), \
            "Number tags gave %s, not %s" % (sorted(given(x) for x in now.values()),
                                             sorted(names))
        for k, x in now.items():
            if tags_mod.is_device(x):
                assert tags_mod.locked(x), "a tag numbered isn't locked: %s" % x.attrs["TAG"]
                for o in p.sheets:
                    for c in o.inserts():
                        if c.attrs.get("PARENT") == x.attrs["DEV"]:
                            assert c.attrs.get("TAG") == x.attrs["TAG"], \
                                "%s's %s shows %r" % (x.attrs["TAG"], c.block, c.attrs.get("TAG"))
                            BC.CHECKED["number tags: a contact or footprint follows"] += 1
        # (the order: rows first, so picks clearly apart up and down, one a target each, go
        # top to bottom)
        tops = sorted(pick, key=lambda e: -e.bbox()[3])
        apart = all(x.bbox()[1] > y.bbox()[3] + 0.01 for x, y in zip(tops, tops[1:]))
        if how["order"] == "across" and apart and len(tops) > 1 and \
                len({key_of[e.id] for e in pick}) == len(pick):
            # (a terminal's as its strip and number, as above: NT949 terminal 10 is NT949-10;
            # main's sweep, Dec 9 2026, seeds 8801, 8806, 8810)
            got = [given(now[key_of[e.id]]) for e in tops]
            assert got == names, "Number tags top to bottom gave %s, not %s (boxes %s)" % (
                got, names, [(e.block, tuple(round(c, 3) for c in e.bbox())) for e in tops])
            BC.CHECKED["number tags: in order down the sheet"] += 1
        BC.CHECKED["number tags%s" % (" (footprints)" if any(
            tags_mod.is_footprint(e) for e in pick) else "")] += 1

    def op_line():
        v.run(C.LineCmd)
        type_in(v, fmt(pt()), fmt(pt()))
        finish()

    def op_text():
        v.run(C.TextCmd)
        type_in(v, fmt(pt()))
        if v.cmd is not None:
            v.input_text("T%d" % rnd.randint(1, 99))
        finish()

    def op_field_text():
        # (0.32.3, the owner: fields in braces in a sheet's texts and notes) a text typed
        # through its command with fields in it, a field of the project's changed now and then:
        # what it shows worked out here from the project's fields, the page number, the sheet
        # count and title (a name that isn't a field as typed), not from sheetframe; the text
        # keeps its braces
        job = "J%d" % rnd.randint(1000, 9999)
        if rnd.random() < 0.5 or "Job" not in p.fields:
            fields = dict(p.fields)
            fields["Job"] = job
            with p.edit("Project properties") as ed:
                ed.project_fields(fields)
        # (one name, no space: the command line takes a space as Enter)
        typed = rnd.choice(["{Job}", "{JOB}", "{Scale}", "{Nope}", "{Sheet}", "{Sheets}"])
        before = set(s.entities)
        v.run(C.TextCmd)
        type_in(v, fmt(pt()))
        if v.cmd is not None:
            v.input_text(typed)
        finish()
        mine = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Text)]
        if not mine:
            return
        assert [e.text for e in mine] == [typed], "the text command made %r, not %r" % (
            [e.text for e in mine], typed)
        vals = {k.lower(): str(val) for k, val in p.fields.items()}
        vals.update({"sheet": p.sheet_number(s), "sheets": str(len(p.sheets)),
                     "scale": s.scale_text()})
        vals.update({k.lower(): str(val) for k, val in s.fields.items() if str(val).strip()})
        want = vals.get(typed[1:-1].lower(), typed)
        ren = v.renderer()
        ren._refresh()
        e = mine[0]
        assert ren.shown(e).text == want, "a text typed %r shows %r, not %r" % (
            typed, ren.shown(e).text, want)
        assert s.entities[e.id].text == typed, "a text with fields lost its braces"
        BC.CHECKED["fields in a sheet's text filled as they are now"] += 1

    def op_move(cls=C.MoveCmd):
        sel = some()
        if not sel:
            return
        before = {i: e.points for i, e in s.entities.items() if isinstance(e, M.Wire)}
        from kanzonascad import panelwiring

        def fp_tags(sheet_ents):
            # (nor an end plate or end stop, no device's since 0.39.3: a copy of one keeps
            # the tag typed on it, as Check project allows; the sweep, 0.40, seed 13710, step
            # 1172, an end plate tagged NT179-5 copied)
            return [(e.attrs.get("TAG") or "").strip().upper() for e in sheet_ents
                    if tags_mod.is_footprint(e) and not panelwiring.terminal_block(e.defn)
                    and not panelwiring.end_piece(e.defn)]
        had = set(s.entities)
        fps_before = {(sh.id, e.id) for sh in p.sheets for e in sh.inserts()
                      if tags_mod.is_footprint(e)}
        tags_before = {t for sh in p.sheets for t in fp_tags(sh.inserts())}

        def by_tag(e):
            # (0.36.9: a terminal of a strip known by its tag alone, one pole, numbered: a copy
            # of it takes the strip's lowest free number, the owner, Dec 10 2026)
            return isinstance(e, M.Insert) and tags_mod.number_attr(e) == "TERM" and \
                not e.attrs.get("PARENT") and (e.attrs.get("TAG") or "").strip() and \
                tags_mod.pole_count(e, "TERM") == 1

        def strip_key(e):
            return (e.defn.kind == "footprint", e.attrs["TAG"].strip().upper())
        want_nums, blank, poles = {}, {}, set()
        for e in sel:
            if by_tag(e) and (e.attrs.get("TERM") or "").strip():
                want_nums[strip_key(e)] = want_nums.get(strip_key(e), 0) + 1
            elif by_tag(e):
                blank[strip_key(e)] = blank.get(strip_key(e), 0) + 1   # (copied blank)
            elif isinstance(e, M.Insert) and tags_mod.number_attr(e) == "TERM" and \
                    (e.attrs.get("TAG") or "").strip():
                poles.add(strip_key(e))     # (a block of several poles: a run, left out)
        for k in poles:
            want_nums.pop(k, None)
        nums_before = {k: {int(n) for n in strips_mod.held(p, k[0], k[1]) if n.isdigit()}
                       for k in want_nums}
        msgs = []
        v.messaged.connect(msgs.append)
        try:
            v.set_selection({e.id for e in sel})
            v.run(cls)
            if v.cmd is not None:
                a = pt()
                v.input_text(fmt(a))
                if v.cmd is not None:
                    v.input_text(fmt((a[0] + rnd.choice([-1, 0, 1]) * 0.5,
                                      a[1] + rnd.choice([-1, 0, 1]) * 0.5)))
            finish()
        finally:
            v.messaged.disconnect(msgs.append)
        if cls is C.CopyCmd:
            # (0.37.1, the owner, Dec 12 2026: "after copying, the object being copied needs to
            # get unselected automatically": Copy ended, nothing is selected)
            assert v.cmd is None and not v.selection(), \
                "Copy ended with %d object(s) still selected" % len(v.selection())
            BC.CHECKED["Copy lets go of what it copied"] += 1
        else:
            # (Move too, and Rotate and Array below: the owner, Dec 12 2026, "Yes, all of them")
            assert v.cmd is None and not v.selection(), \
                "Move ended with %d object(s) still selected" % len(v.selection())
            BC.CHECKED["Move lets go of what it moved"] += 1
        if cls is C.CopyCmd:
            # (a copied wire runs through no pin of a symbol that was there, anywhere but its
            # own ends: the Wire command refuses that, and Copy does too; worked out here from
            # every pin, not from the program's own test. Seed 8421: a motor lead copied half
            # an inch over, across a terminal's pin, numbered a tap of the wire beyond it)
            olds = [e for i, e in s.entities.items() if i in had and isinstance(e, M.Insert)
                    and e.defn is not None]

            def ran_through(q):
                # (a wire there before ran through that point: a piece of it the copy split
                # off is no copy, seed 9202 step 166: a fuse's pin on a wire's run, the wire
                # cut where a copied end landed on it)
                return any(G.dist(q, pts[0]) > 1e-6 and G.dist(q, pts[-1]) > 1e-6 and
                           any(G.dist_to_segment(q, a, b) <= 1e-6
                               for a, b in zip(pts, pts[1:])) for pts in before.values())
            for w in s.wires():
                if w.id in had:
                    continue
                x0, y0, x1, y1 = w.bbox()
                for e in olds:
                    for n, q in e.pin_points():
                        if not (x0 - 1e-6 <= q[0] <= x1 + 1e-6 and y0 - 1e-6 <= q[1] <= y1 + 1e-6):
                            continue
                        if ran_through(q):
                            BC.CHECKED["a pin a wire already ran through, left to it"] += 1
                            continue
                        assert not (w.distance(q) <= 1e-6 and
                                    G.dist(q, w.points[0]) > 1e-6 and
                                    G.dist(q, w.points[-1]) > 1e-6), \
                            "a copied wire %r runs through pin %s of %s" % (
                                w.points, n, e.attrs.get("TAG") or e.block)
                BC.CHECKED["a copied wire runs through no pin"] += 1
            if any("would pass through pin" in m for m in msgs):
                assert not [i for i in s.entities if i not in had], \
                    "a copy refused across a pin left something copied"
                BC.CHECKED["a copy across a pin refused whole"] += 1
            # (no copied wire lies along a wire that was there, drawn over it as one: the
            # owner, Dec 10 2026, "Refuse and say why"; seed 36901, 15.5" along another)
            def piece_of(w):
                # (the points of a wire there before, along all its length: a wire the copy
                # cut, where a copied symbol landed on it, is no copy; seed 9507 step 146, a
                # bus wire along its own pin's lead, as Bus leaves them, cut by a copied fuse)
                return [pts for pts in before.values()
                        if all(any(G.dist_to_segment(q, a, b) <= 1e-6
                                   for a, b in zip(pts, pts[1:])) for q in w.points)]
            for w in s.wires():
                if w.id in had:
                    continue
                for o in s.wires():
                    if o.id in had and BC.runs_along(w.points, o.points):
                        if any(BC.runs_along(pts, before.get(o.id, o.points))
                               for pts in piece_of(w)):
                            BC.CHECKED["a cut wire along another as it was before"] += 1
                            continue
                        raise AssertionError("a copied wire %r lies along wire %s %r" % (
                            w.points, o.num, o.points))
            BC.CHECKED["a copied wire lies along no wire"] += 1
            if any("would lie on top of" in m for m in msgs):
                assert not [i for i in s.entities if i not in had], \
                    "a copy refused along a wire left something copied"
                BC.CHECKED["a copy along a wire refused whole"] += 1
            copied = [e for i, e in s.entities.items() if i not in had and by_tag(e)]
            for k, n in want_nums.items():
                got = sorted(int(e.attrs.get("TERM") or 0) for e in copied
                             if strip_key(e) == k)
                if not got:
                    continue                        # (nothing copied: refused)
                free, x = [0] * blank.get(k, 0), 1
                while len(free) < n + blank.get(k, 0):
                    if x not in nums_before[k]:
                        free.append(x)
                    x += 1
                assert got == sorted(free), "terminals of %s copied numbered %s, not %s" % (
                    k[1], got, free)
                BC.CHECKED["a copied terminal by its strip's tag: the lowest free numbers"] += 1
            # (the owner, Dec 8 2026: a footprint copied kept its device's tag, two footprints
            # of one device): each copy is a device with no footprint before, or none's
            new = fp_tags(e for i, e in s.entities.items() if i not in had and
                          (s.id, i) not in fps_before)
            named = [t for t in new if t and "?" not in t]
            assert not set(named) & tags_before and len(set(named)) == len(named), \
                "a footprint copied is a device that has one: %r (before %r)" % (
                    named, sorted(tags_before)[:6])
            if new:
                BC.CHECKED["a footprint copied is a device with no footprint yet"] += 1
        # (Move and Copy put a wire end they leave a hair from a pin or another wire on it, as
        # Stretch does: the long battery, seed 5052 at step 1723, a copied end 0.0037" from a
        # wire; such a near miss is the program's doing whatever geometry it is near)
        ends = [q for w in s.wires() for q in (w.points[0], w.points[-1])
                if w.id not in before or q not in before[w.id]]
        bad = BC.ends_left_short(s, ends)
        assert not bad, "%s left %d wire end(s) a hair from a pin or wire, not put on it: %s" % (
            cls.__name__[:-3], len(bad), [(tuple(round(c, 4) for c in q), round(d, 5))
                                          for q, d in bad[:3]])

    def op_move_area():
        # (0.18.2: a crossing box over a part of the drawing, then Move typed, every object
        # snap on, as the owner moves part of a panel: "one of my vfds disappeared"): every
        # object selected is still there, moved exactly as typed (a wire may be joined into
        # another by the cleanup, so only the rest is checked one by one)
        from kanzonascad import osnap as OS
        ents = [e for e in s.entities.values() if BC.selectable(v, e)]
        if len(ents) < 4:
            return
        a, b = rnd.choice(ents).bbox(), rnd.choice(ents).bbox()
        box = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
        sel = {e.id for e in s.query(box) if BC.selectable(v, e) and e.crosses(box)}
        if not sel:
            return
        before = {i: s.entities[i] for i in sel}
        k = s.k()
        d = (rnd.choice([-1, 0, 1]) * 0.5 * k, rnd.choice([-1, 1]) * 0.5 * k)
        modes, on = v.osnap_modes, v.osnap_on
        v.osnap_modes, v.osnap_on = {m for m, _n, _t in OS.MODES}, True
        msgs = []
        v.messaged.connect(msgs.append)
        doc = norm(p.to_dict())
        try:
            v.set_selection(sel)
            v.run(C.MoveCmd)
            if v.cmd is None:
                return
            base = rnd.choice(list(before.values())).bbox()[:2]
            v.input_text(fmt(base))
            if v.cmd is not None:
                v.input_text("@%r,%r" % d)
            finish()
        finally:
            v.osnap_modes, v.osnap_on = modes, on
            v.messaged.disconnect(msgs.append)
        if any("would pass through pin" in m for m in msgs):
            # (refused: the owner, Dec 4 2026, "B", Move leaves no wire's run through a pin;
            # seed 32302, step 897. Worked out here: a selected wire moved as typed runs
            # through a pin it didn't touch, of a symbol moved with it or left, not at its
            # ends; and nothing changed)
            assert norm(p.to_dict()) == doc, "Move refused, yet the drawing changed"
            assert moved_through_pin(s, before, d), \
                "Move refused through a pin, yet no wire moved as typed runs through one"
            BC.CHECKED["Move refused: a wire's run through a pin"] += 1
            return
        for i, e in before.items():
            if isinstance(e, (M.Wire, M.WireCross)):
                continue
            now = s.entities.get(i)
            assert now is not None, "moving %d objects, %s %d went" % (
                len(sel), type(e).__name__, i)
            if isinstance(e, M.Insert):
                # (a symbol by where it is: a contact block moved off its operator shows its
                # tag again, and its box grows, the battery's seed 386, as the drag check's
                # seed 379: its position moved as typed, not turned, flipped or scaled)
                assert all(abs(now.pos[j] - e.pos[j] - d[j]) <= 1e-6 * max(1.0, abs(e.pos[j]))
                           for j in range(2)), "%s %d (%s) moved %s, not %s" % (
                    type(e).__name__, i, e.block, (now.pos[0] - e.pos[0],
                                                   now.pos[1] - e.pos[1]), d)
                assert (now.angle, now.mirror, now.scale, now.block) == \
                    (e.angle, e.mirror, e.scale, e.block), "moving %s %d turned or changed it" % (
                        e.block, i)
                continue
            if isinstance(e, M.Ladder):
                # (a ladder by its rails: moved past another, it is numbered on from that one,
                # and numbers of other widths make its box another width, seed 4401; its rails
                # moved as typed, its rungs and spacing as they were)
                for q0, q1 in ((e.a, now.a), (e.b, now.b)):
                    assert all(abs(q1[j] - q0[j] - d[j]) <= 1e-6 * max(1.0, abs(q0[j]))
                               for j in range(2)), "Ladder %d moved %s, not %s" % (
                        i, (q1[0] - q0[0], q1[1] - q0[1]), d)
                assert (now.rungs, now.spacing) == (e.rungs, e.spacing), \
                    "moving Ladder %d changed its rungs" % i
                if now.numbers() != e.numbers():
                    BC.CHECKED["a ladder moved past another numbered on from it"] += 1
                continue
            b0, b1 = e.bbox(), now.bbox()
            assert all(abs(b1[j] - b0[j] - d[j % 2]) <= 1e-6 * max(1.0, abs(b0[j]))
                       for j in range(4)), "%s %d moved %s, not %s" % (
                type(e).__name__, i, (b1[0] - b0[0], b1[1] - b0[1]), d)
        BC.CHECKED["an area moved, everything in it"] += 1

    def op_copy():
        op_move(C.CopyCmd)

    def op_rotate():
        sel = some(2)
        if not sel:
            return
        v.set_selection({e.id for e in sel})
        v.run(C.RotateCmd)
        if v.cmd is not None:
            v.input_text(fmt(pt()))
            if v.cmd is not None:
                v.input_text(rnd.choice(["90", "180", "270"]))
        finish()
        assert v.cmd is None and not v.selection(), \
            "Rotate ended with %d object(s) still selected" % len(v.selection())
        BC.CHECKED["Rotate lets go of what it turned"] += 1

    def op_erase():
        sel = some(2)
        if sel:
            v.set_selection({e.id for e in sel})
            v.run(C.EraseCmd)
        finish()

    def op_trim():
        ws = s.wires()
        if not ws:
            return
        w = rnd.choice(ws)
        a, b = w.points[0], w.points[1]
        crossed = BC.only_crossed(s, w)
        v.run(C.TrimWireCmd)
        v.cmd.pick(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        finish()
        if crossed:
            BC.check_trim_left_no_join(s, crossed, "Trim wire")

    def length(e):
        import math
        if isinstance(e, M.Line):
            return G.dist(e.p1, e.p2)
        if isinstance(e, M.Polyline):
            return sum(G.dist(a, b) for a, b in e.segments())
        if isinstance(e, M.Arc):
            return math.radians(G.sweep(e.start, e.end)) * e.radius
        if isinstance(e, M.Circle):
            return 2 * math.pi * e.radius
        return 0.0

    def op_trim_plain():
        ents = list(s.entities.values())
        if not ents:
            return
        e = rnd.choice(ents)
        x0, y0, x1, y1 = e.bbox()
        q = ((x0 + x1) / 2, (y0 + y1) / 2)
        if isinstance(e, (M.Line, M.Polyline)) and not isinstance(e, M.Wire):
            # (on it: the middle of one of its pieces)
            a, b = e.segments()[0] if isinstance(e, M.Polyline) else (e.p1, e.p2)
            q = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        v.run(C.TrimCmd)
        hit = v.pick_entity(q)
        lit = v.cmd.hover_parts(hit, q) if hit is not None else None
        crossed = BC.only_crossed(s, hit) if isinstance(hit, M.Wire) else []
        before = set(s.entities)
        v.cmd.pick(q)
        finish()
        if crossed:
            BC.check_trim_left_no_join(s, crossed, "Trim")
        if hit is not None and lit and isinstance(hit, (M.Line, M.Polyline, M.Arc, M.Circle)) \
                and hit.id not in s.entities:
            # (0.16.5: what lights up as the cursor goes over it is what is cut away: the rest
            # is what is left)
            kept = sum(length(x) for i, x in s.entities.items() if i not in before)
            whole, cut = length(hit), sum(length(x) for x in lit)
            assert abs(kept + cut - whole) <= 1e-6 * max(1.0, whole), \
                "Trim lit %.6g of %.6g and left %.6g: %r at %r, lit %r, left %r" % (
                    cut, whole, kept, hit, q, lit,
                    [x for i, x in s.entities.items() if i not in before])
            BC.CHECKED["trim lights what it cuts"] += 1

    def op_wire_xref():
        # (0.17.5) a wire's number typed in the Wire number window, as a double-click opens it:
        # one another wire has (a cross-reference: Source, Destination or just the same
        # number) or a new one, locked or not. Source or Destination: a pair of off-sheet
        # connectors of one new name on the two open ends (out where it leaves, in where it
        # arrives) and one number on both; the same number: as typed; the lock as ticked
        if not wirenums.enabled(p):
            return
        from kanzonascad import wires as W
        ws = [w for w in s.wires() if w.num and any(
            not W.connects_at(s, q, exclude=w.id) for q in (w.points[0], w.points[-1]))]
        if len(ws) < 2:
            return
        a, b = rnd.sample(ws, 2)
        if wirenums.group_of(p, s, a)[0] == wirenums.group_of(p, s, b)[0]:
            return
        num = rnd.choice([b.num, b.num, "9%03d" % rnd.randint(0, 999)])
        if num != b.num and any(w.num == num for sh in p.sheets for w in sh.wires()):
            # (a "new" number some wire has already: it is another wire's number, and is asked
            # about as one, seed 2509 step 1138)
            return
        lock = rnd.random() < 0.7
        if num == a.num:
            # (it has that number already: two groups kept with one number on purpose, "just
            # the same number" earlier; typing it again changes nothing and asks nothing,
            # seed 3262)
            return
        how = rnd.choice(["source", "destination", "same", None])
        # (by sheet and id: ids are a sheet's own, seed 4103)
        links = {(sh.id, e.id) for sh in p.sheets for e in sh.inserts()
                 if e.defn is not None and e.defn.wiring == "link"}
        # (a wire has one source arrow: worked out here from the arrows on each wire's group)
        def sources_on(nodes):
            ids = {(sh.id, w.id) for sh, w in nodes}
            return [(sh, e) for sh in p.sheets for e in sh.inserts()
                    if e.block == wirenums.ARROWS[0] and any(
                        (sh.id, w.id) in ids for _n, q in e.pin_points()
                        for w in sh.query_point(q, W.TOL)
                        if isinstance(w, M.Wire) and w.touches(q, W.TOL))]
        gs0, _d = wirenums.groups(p)
        ka = wirenums.group_of(p, s, a)
        src_a = sources_on(ka[1]) if ka else []
        theirs = [ws for k, ws in gs0.items() if (ka is None or k != ka[0])
                  and any(w.num == num for _sh, w in ws)]
        src_b = sources_on(theirs[0]) if len(theirs) == 1 else None
        win.ask_wire_number = lambda n, tap_of=None, own=False, locked=False: (num, own, lock)
        asked = []
        win.ask_cross_reference = lambda n, where: asked.append(n) or how
        try:
            win.edit_wire_number(s.entities[a.id])
        finally:
            win.__dict__.pop("ask_wire_number", None)
            win.__dict__.pop("ask_cross_reference", None)
        new = [e for sh in p.sheets for e in sh.inserts()
               if e.defn is not None and e.defn.wiring == "link" and (sh.id, e.id) not in links]
        got = s.entities.get(a.id)
        if num != b.num or got is None:
            assert not new, "connectors placed for a number no other wire had"
            return
        assert asked == [num], "a number another wire has wasn't asked about: %r" % asked
        if how in ("source", "destination") and src_b is None and not new and \
                got.num == a.num and (src_a or any(sources_on(ws) for ws in theirs)):
            # (several wires with that number already, one with a source arrow: the one the
            # program joins to is its choice; refused, nothing changed)
            BC.CHECKED["cross-reference refused: a wire has one source"] += 1
            return
        if how in ("source", "destination") and src_b is not None and \
                (src_a or how == "source" and src_b):
            # (a second source arrow on a wire: refused, nothing placed or changed)
            assert not new and got.num == a.num, "a second source arrow on wire %s: %r" % (
                num, [(e.block, e.attrs.get("TAG")) for e in new])
            BC.CHECKED["cross-reference refused: a wire has one source"] += 1
            return
        if how in ("source", "destination"):
            ka2 = wirenums.group_of(p, s, got)
            assert ka2 is None or len(sources_on(ka2[1])) <= 1, \
                "wire %s has %d source arrows" % (num, len(sources_on(ka2[1])))
        if how == "destination" and src_b is None and len(new) == 1 and len(theirs) > 1:
            # (several wires with that number, not joined, one leaving through a source arrow:
            # the program may join the wire to that one, with one destination of its name,
            # seed 7452 step 529)
            src_b = [x for ws_ in theirs for x in sources_on(ws_)] or None
        if how == "destination" and src_b:
            # (the other wire leaves through its source already: one destination of its name)
            assert len(new) == 1 and new[0].block == wirenums.ARROWS[1] and \
                new[0].attrs["TAG"] in {e.attrs["TAG"] for _sh, e in src_b} and \
                any(G.dist(q, r) < 1e-9 for _n, q in new[0].pin_points()
                    for r in (got.points[0], got.points[-1])), \
                "a destination of %s's source: %r" % (num, [(e.block, e.attrs.get("TAG"))
                                                          for e in new])
            other = s.entities.get(b.id)
            assert other is not None and got.num == other.num == num, \
                "a destination left two numbers: %s, %s" % (got.num, other and other.num)
            BC.CHECKED["cross-reference: a destination of a source there already"] += 1
        elif how in ("source", "destination"):
            assert len(new) == 2 and new[0].attrs["TAG"] == new[1].attrs["TAG"], \
                "a cross-reference didn't place one pair of connectors: %r" % (
                    [(e.block, e.attrs.get("TAG")) for e in new])
            mine = [e for e in new if e.id in s.entities and
                    any(G.dist(q, r) < 1e-9 for _n, q in e.pin_points()
                        for r in (got.points[0], got.points[-1]))]
            want = "Source arrow" if how == "source" else "Destination arrow"
            assert any(e.block == want for e in mine), "%s: no %s on the wire" % (how, want)
            other = s.entities.get(b.id)
            assert other is not None and got.num == other.num == num, \
                "a cross-reference left two numbers: %s, %s" % (got.num, other and other.num)
            # (unticked, it is locked when numbering would change it: the typed number stays)
            assert got.num_lock or not lock, "the lock wasn't as ticked"
            BC.CHECKED["cross-reference by a number typed"] += 1
        elif how == "same":
            # (locked whatever was ticked: an unlocked duplicate would be numbered again)
            assert not new and got.num == num and got.num_lock, \
                "just the same number %s (locked %s): the wire has %s, locked %s; %d new " \
                "connector(s)" % (num, lock, got.num, got.num_lock, len(new))
            BC.CHECKED["the same number, as typed"] += 1
        else:
            assert not new and got.num == a.num, "cancelled, yet the number changed"

    def op_sig_arrows():
        # (0.18) Source/destination arrows through the command: a click near one wire's open
        # end, then another's: a Source arrow and a Destination arrow of one name on those
        # ends, one wire with the source's number
        from kanzonascad import wires as W
        def opens(w):
            return [q for q in (w.points[0], w.points[-1])
                    if not W.connects_at(s, q, exclude=w.id)]
        # (a wire on a hidden or locked layer can't be clicked: the visible one beside it
        # is taken, as it should be; seed 39201 step 4779)
        ws = [w for w in s.wires() if opens(w) and G.dist(w.points[0], w.points[-1]) > 0.5
              and v.layer_visible(w.layer) and not v.layer_locked(w.layer)]
        if len(ws) < 2:
            return
        a, b = rnd.sample(ws, 2)
        if wirenums.group_of(p, s, a)[0] == wirenums.group_of(p, s, b)[0]:
            return
        # (a wire has one source, 0.30.8: one a destination arrow already feeds from another
        # source isn't given a second; its new source would be a second source of that wire's
        # name, numbered as its own wire instead)
        fed = {(sh.id, w.id) for sh, w in wirenums.group_of(p, s, b)[1]}
        if any(e.block == wirenums.ARROWS[1] and any(
                (sh.id, w.id) in fed for _n, q in e.pin_points()
                for w in sh.query_point(q, W.TOL) if isinstance(w, M.Wire))
               for sh in p.sheets for e in sh.inserts()):
            return
        qa, qb = rnd.choice(opens(a)), rnd.choice(opens(b))
        num = a.num
        before = {e.id for e in s.inserts()}
        v.run(C.SignalArrowsCmd)
        for q in (qa, qb):
            if v.cmd is not None and getattr(v.cmd, "pick", None):
                v.cmd.pick(q)
        finish()
        new = [e for e in s.inserts() if e.id not in before and e.block in wirenums.ARROWS]
        if not new:
            return                  # (a pick took another wire there: nothing placed, checked)
        assert len(new) == 2 and new[0].attrs["TAG"] == new[1].attrs["TAG"], \
            "arrows not a pair: %r" % [(e.block, e.attrs.get("TAG")) for e in new]
        at = {e.block: e.pin_points()[0][1] for e in new}
        assert G.dist(at["Source arrow"], qa) < 1e-9 and \
            G.dist(at["Destination arrow"], qb) < 1e-9, \
            "arrows not on the ends clicked: %r, %r %r" % (at, qa, qb)
        if num and wirenums.enabled(p):
            nb = [w.num for w in s.wires() if w.touches(qb)]
            assert nb and nb[0] == num, "the destination took %r, not the source's %s" % (
                nb, num)
        # (0.18: their text outside them, off their wires)
        from kanzonascad import xrefs as X
        texts = X.texts(p, s)
        num_now = (s.entities[a.id].num if a.id in s.entities else None) \
            if wirenums.enabled(p) else None
        for e in new:
            pin = e.pin_points()[0][1]
            ws = [w for w in s.wires() if w.touches(pin)]
            if not ws:
                continue
            # (its own text: the arrow pair's two texts can be alike and big on a scaled
            # sheet, where the other's may be the nearer one: any text of the arrow's kind
            # beside it, clear of the arrow and of its wire, will do)
            eb = e.bbox()
            # (its text can go a few heights farther out, clear of a wire that wraps round
            # it: xrefs._outside)
            reach = 8.0 * float(p.settings.get("xref_height", 0.065)) * (s.text_scale_k or s.k())

            def beside(box):
                return box[0] <= eb[2] + reach and box[2] >= eb[0] - reach and \
                    box[1] <= eb[3] + reach and box[3] >= eb[1] - reach

            def clear(box):
                if box[0] < eb[2] and box[2] > eb[0] and box[1] < eb[3] and box[3] > eb[1]:
                    return False
                return not any(G.segment_hits_rect(q, r, box)
                               for q, r in zip(ws[0].points, ws[0].points[1:]))
            mine = [t for t in texts if beside(t.bbox()) and
                    (not num_now or t.text.startswith("%s / " % num_now))]
            assert mine, "no text beside the %s at %r" % (e.block, pin)
            assert any(clear(t.bbox()) for t in mine), \
                "the text of a %s lies on it or on its wire: %r, the arrow %r, its wire %r" % (
                    e.block, [(t.text, t.bbox()) for t in mine], eb, ws[0].points)
        BC.CHECKED["source and destination arrows"] += 1

    def plant_dashed():
        # (an old project's: terminals and terminal footprints tagged TB901-1, typed so before
        # 0.31.1, unlinked and with no number; some numbers already on their strips) ->
        # [(sheet id, id, strip tag, number, kind)] of every terminal so tagged, in page order
        from kanzonascad import panelwiring
        pool = [(sh, e) for sh in p.sheets for e in sh.inserts()
                if strips_mod.is_terminal(e) or (e.defn is not None and
                                                 panelwiring.terminal_block(e.defn))]
        if not pool:
            return []
        picked = rnd.sample(pool, min(len(pool), rnd.randint(1, 4)))
        with p.edit("an old project's dashed tags") as ed:
            for sh, e in picked:
                attrs = {k: x for k, x in e.attrs.items() if k not in ("PARENT", "TERM")}
                attrs["TAG"] = "TB%d-%d" % (rnd.choice([907, 908]), rnd.randint(1, 4))
                ed.change(sh, e.copy(attrs=attrs))
        # (and those planted by an earlier step and answered No then, still tagged so: Update
        # numbers reads them all, in page order, the first footprint of two alike taking the
        # number; the long battery, 0.31.1, seed 6011, step 449: one left from before, TB908-1
        # like one planted now, both read as TB908 1, and the check, counting only those
        # planted now, took the earlier one's 1 as on the strip before)
        whole = {(e.attrs.get("TAG") or "").strip().upper()
                 for _s, e in tags_mod.devices(p).values()}
        out = []
        for sh in p.sheets:
            for e in sh.inserts():
                if e.defn is None or (e.attrs.get("TERM") or "").strip() or not (
                        strips_mod.is_terminal(e) if e.defn.kind == "symbol" else
                        e.defn.kind == "footprint" and panelwiring.terminal_block(e.defn)):
                    continue
                tag = (e.attrs.get("TAG") or "").strip().upper()
                head, dash, num = tag.rpartition("-")
                if dash and head.strip() and num.strip().isdigit() and tag not in whole:
                    out.append((sh.id, e.id, head.strip(), num.strip(), e.defn.kind))
        return out

    def dashed_right(planted, yes):
        # worked out from the drawing: No, each as it was; Yes, each its strip's terminal of
        # that number, unless that number was on its strip already for another terminal of
        # its kind (a schematic one; for a footprint, another footprint, the first of two
        # planted alike) and it is left as it was
        from kanzonascad import panelwiring
        mine = {(sid, eid) for sid, eid, *_r in planted}

        def held(head, kind):
            out = set()
            for sh in p.sheets:
                for e in sh.inserts():
                    if (sh.id, e.id) in mine or e.defn is None or e.defn.kind != kind:
                        continue
                    if kind == "symbol" and not strips_mod.is_terminal(e):
                        continue
                    # (a strip's footprints are those on panel sheets, as numbering counts them)
                    if kind == "footprint" and (sh.kind != "panel" or
                                                not panelwiring.terminal_block(e.defn)):
                        continue
                    num = (e.attrs.get("TERM") or "").strip()
                    par = e.attrs.get("PARENT")
                    dev = tags_mod.devices(p).get(par) if par else None
                    tag = (dev[1] if dev is not None and strips_mod.is_strip_device(dev[1])
                           else e).attrs.get("TAG", "").strip().upper()
                    if tag != head:
                        continue
                    # (a terminal block of several poles: each pole's number, 0.34.3)
                    poles = BC.block_poles(e) if kind == "symbol" else []
                    typed = [x.strip() for x in (e.attrs.get("TERMS") or "").split(",")]
                    if poles and (num or all(typed)):
                        out.update(BC.block_pole_numbers(e, len(poles)))
                    elif num:
                        out.add(num)
            return out
        given = {}
        # (numbers given in this run to schematic terminals: a block's poles clash with any,
        # single terminals only with a block's, as fpnumber.convert_dashed; the long battery,
        # 0.36, seed 7961, step 852)
        given_poles, given_one = {}, {}
        for sid, eid, head, num, kind in planted:
            sh = p.sheet_by_id(sid)
            e = sh.entities.get(eid) if sh is not None else None
            if e is None:
                continue
            tag = e.attrs.get("TAG", "").strip().upper()
            term = (e.attrs.get("TERM") or "").strip()
            if not yes:
                assert tag == "%s-%s" % (head, num) and not term, \
                    "answered No, %s-%s became %s / %s" % (head, num, tag, term)
                continue
            # (a terminal block of several poles needs a number for each pole from num on)
            k = len(BC.block_poles(e)) if kind == "symbol" else 0
            before = held(head, kind) | (given.get((head, kind), set()) if kind == "footprint"
                                         else given_poles.get(head, set()) |
                                         (given_one.get(head, set()) if k > 1 else set()))
            if any(str(int(num) + i) in before for i in range(max(k, 1))):
                assert tag == "%s-%s" % (head, num) and not term, \
                    "%s-%s converted, though %s was on its strip" % (head, num, num)
                BC.CHECKED["TB901-1 tags: a number on its strip left as it was"] += 1
            else:
                assert tag == head and term == num, \
                    "%s-%s read as %s / %s" % (head, num, tag, term)
                given.setdefault((head, kind), set()).add(num)
                if kind == "symbol":
                    (given_poles if k > 1 else given_one).setdefault(head, set()).update(
                        str(int(num) + i) for i in range(max(k, 1)))
        BC.CHECKED["TB901-1 tags read as strip and number (Yes)" if yes else
                   "TB901-1 tags left (No)"] += 1

    def op_update_numbers():
        # (0.18) Update numbers and cross-references, as the window answers: tags, wires,
        # cross-references, renumbered or kept, on this sheet or every sheet, one step; then
        # every unlocked device on those sheets has a tag of its sheet's page, none twice
        o = {"tags": rnd.random() < 0.8, "wires": rnd.random() < 0.8,
             "xrefs": rnd.random() < 0.8, "renumber": rnd.random() < 0.5,
             "sheets": [s] if rnd.random() < 0.5 else list(p.sheets)}
        planted = plant_dashed() if rnd.random() < 0.3 else []
        win.ask_update_numbers = lambda project, sheet: o
        n0 = len(p.undo_stack)
        asked = len(asked_dashed)
        try:
            win.update_numbers()
        finally:
            win.__dict__.pop("ask_update_numbers", None)
        # (and, when its counts ran out on a page and the question was answered Yes, the switch
        # to more digits: a step of its own, as main_window.tags_full and wires_full make it;
        # the sweep, 0.33, seed 7611, step 1367: Three-digit tag counts)
        extra = [e.name for e in p.undo_stack[n0 + 1:]]
        if extra and all(re.fullmatch(r"(Three|Four)-digit (tag counts|wire numbers)", x)
                         for x in extra):
            BC.CHECKED["Update numbers, then the switch to more digits"] += 1
            extra = []
        assert not extra, "Update numbers took more than one step: %s" % extra
        if planted and o["tags"]:
            assert len(asked_dashed) == asked + 1, "terminals tagged TB901-1: not asked"
            dashed_right(planted, asked_dashed[-1])
        if o["tags"]:
            seen = {}
            for sh in o["sheets"]:
                # (a report's page the step took away, the list drawn again shorter: the
                # sweep, 0.33, seed 7610)
                if sh is p.title_block or sh not in p.sheets:
                    continue
                page = BC.tag_page(p, sh)
                for e in sh.entities.values():
                    if tags_mod.is_device(e) and not tags_mod.locked(e):
                        # (a tag of the other standard's letters is kept: its own)
                        got = tags_mod.split(e.attrs.get("TAG", ""),
                                             tags_mod.tag_prefix(p, e), tags_mod.digits(p))
                        if not e.attrs.get("TAG") and \
                                BC.page_full(p, tags_mod.tag_prefix(p, e), page):
                            continue            # (no count left there: left with no tag)
                        assert got is not None and got[0] == page, \
                            "%s on sheet %s after Update numbers" % (e.attrs.get("TAG"), page)
                        k = e.attrs["TAG"]
                        assert k not in seen, "%s twice after Update numbers" % k
                        seen[k] = 1
            BC.CHECKED["Update numbers: tags of their page, none twice"] += 1
        if o["tags"] and o["renumber"]:
            # renumbered, each page's unlocked devices of a prefix hold the lowest counts no
            # other device has (worked out here from the devices alone: a footprint or a
            # power section carrying a device's tag holds no number)
            for sh in o["sheets"]:
                if sh is p.title_block or sh not in p.sheets:
                    continue
                page = BC.tag_page(p, sh)
                mine = [e for e in sh.entities.values()
                        if tags_mod.is_device(e) and not tags_mod.locked(e)]
                # (by the project's prefixes: an IEC project's letters, K for its relays,
                # timers and PLC modules alike; a count held by any device whose tag is made
                # of the prefix)
                for prefix in {tags_mod.prefix_for(p, e.defn) for e in mine}:
                    held = set()
                    # (and a count held by a leftover: a contact or terminal with a tag and no
                    # device, or a footprint whose device is gone; numbering skips those, 0.30.1,
                    # the battery, seed 533)
                    devs = {e.attrs.get("DEV") for sx in p.sheets for e in sx.inserts()
                            if tags_mod.is_device(e) and e.attrs.get("DEV")}
                    for sx in p.sheets:
                        for e in sx.inserts():
                            if tags_mod.is_device(e) or not e.attrs.get("TAG"):
                                continue
                            if tags_mod.is_child(e) or (tags_mod.is_footprint(e) and
                                                        e.attrs.get("PARENT")):
                                if e.attrs.get("PARENT") not in devs:
                                    got = tags_mod.split(e.attrs["TAG"].strip().upper(),
                                                         prefix.upper(), tags_mod.digits(p))
                                    if got and got[0] == page:
                                        held.add(got[1])
                    # (and one of another prefix whose tag is locked as one of these: an
                    # IO-Link master locked as CR905 holds 5 from the relays; the long battery,
                    # 0.37, seed 8761, step 2706)
                    for sx in p.sheets:
                        for e in sx.entities.values():
                            if not tags_mod.is_device(e) or \
                                    tags_mod.tag_prefix(p, e) != prefix and \
                                    not tags_mod.locked(e) or \
                                    (sx is sh and not tags_mod.locked(e)):
                                continue
                            got = tags_mod.split(e.attrs.get("TAG", ""), prefix,
                                                 tags_mod.digits(p))
                            if got and got[0] == page:
                                held.add(got[1])
                    group = [e for e in mine if tags_mod.prefix_for(p, e.defn) == prefix]
                    # (as many as the project's digits hold: the rest left with no tag)
                    want, n, top = [], 0, 10 ** tags_mod.digits(p)
                    while len(want) < len(group) and n + 1 < top:
                        n += 1
                        if n not in held:
                            want.append(n)
                    got = sorted(tags_mod.split(e.attrs["TAG"], prefix, tags_mod.digits(p))[1]
                                 for e in group if e.attrs.get("TAG"))
                    assert got == want, "renumbered %s on sheet %s: %s, not %s" % (
                        prefix, page, got, want)
            BC.CHECKED["renumbered: the lowest free numbers"] += 1
            # renumbered again, the same tags: a footprint carrying its device's tag held the
            # number as if a device of its own, so a page went 204, 205, then back to 201
            # (the owner, Nov 2026, "I never know what they're going to do")
            def device_tags():
                return {(sh.id, e.id): e.attrs.get("TAG") for sh in o["sheets"]
                        if sh in p.sheets
                        for e in sh.entities.values() if tags_mod.is_device(e)}
            before = device_tags()
            win.ask_update_numbers = lambda project, sheet: o
            try:
                win.update_numbers()
            finally:
                win.__dict__.pop("ask_update_numbers", None)
            after = device_tags()
            moved = {k: (before[k], after.get(k)) for k in before if before[k] != after.get(k)}
            assert not moved, "renumbered again, tags changed: %r" % sorted(moved.values())[:6]
            BC.CHECKED["renumbered again, the same tags"] += 1

    def op_stretch():
        # (0.18) STRETCH through the command: a crossing window over some wire ends, moved;
        # every wire end inside (of a wire not wholly inside) moved by exactly that, one step
        ws = s.wires()
        if not ws:
            return
        w = rnd.choice(ws)
        q = rnd.choice([w.points[0], w.points[-1]])
        k = s.k()
        h = rnd.choice([0.3, 1.0, 2.5]) * k
        rect = (q[0] - h, q[1] - h, q[0] + h, q[1] + h)
        d = rnd.choice([(0.5, 0.0), (-0.5, 0.0), (0.0, 0.5), (0.0, -1.0), (1.0, 0.5)])
        d = (d[0] * k, d[1] * k)
        before = {x.id: x for x in s.query(rect) if isinstance(x, M.Wire)}
        syms = {x.id: x for x in s.query(rect) if isinstance(x, M.Insert)}
        n0 = len(p.undo_stack)
        v.run(C.StretchCmd)
        type_in(v, fmt(rect[:2]), fmt(rect[2:]), fmt(q), fmt((q[0] + d[0], q[1] + d[1])))
        finish()
        if len(p.undo_stack) == n0:
            return
        assert len(p.undo_stack) == n0 + 1, "Stretch took more than one step"

        # (the window as typed: fmt keeps 12 digits, so far out a corner moves by a few
        # billionths, and an end on the window's edge as worked out here can be just outside
        # it as typed; the long battery, 0.31, seed 5472, step 1035: x 7410.024189944134
        # typed as 7410.02418994)
        typed = [float(c) for c in fmt(rect[:2]).split(",") + fmt(rect[2:]).split(",")]

        def inside(r):
            return typed[0] - 1e-9 <= r[0] <= typed[2] + 1e-9 and \
                typed[1] - 1e-9 <= r[1] <= typed[3] + 1e-9
        for x in before.values():
            got = s.entities.get(x.id)
            if got is None or all(inside(r) for r in x.points):
                continue
            for i in (0, -1):
                if inside(x.points[i]):
                    want = (x.points[i][0] + d[0], x.points[i][1] + d[1])
                    # (a wire may be joined to another after: its end is still a wire end
                    # there, or on a pin it was taken to)
                    assert any(G.dist(r, want) < 1e-6 for y in s.wires()
                               for r in (y.points[0], y.points[-1])) or \
                        wires.pins_on(s, want) or pulled_on(want), \
                        "Stretch: an end at %s didn't go to %s" % (
                            x.points[i], want)
        BC.CHECKED["stretch moves the ends in the window"] += 1
        # (0.36.11, the owner: "I'm trying to stretch these two wires and it's moving cr1601
        # with it": a symbol moves only when the window takes all of it)
        for x in syms.values():
            bb = x.bbox()
            got = s.entities.get(x.id)
            if got is None or (inside(bb[:2]) and inside(bb[2:])):
                continue
            assert G.dist(got.pos, x.pos) < 1e-9, \
                "Stretch moved %s (%s), not wholly in its window" % (
                    x.attrs.get("TAG") or x.block, x.id)
            BC.CHECKED["stretch leaves a symbol not wholly in its window"] += 1

    def pulled_on(want):
        # (0.18.3, the owner's choice: an end left less than wires.PULL from a pin or another
        # wire is put on it, the battery sweep, seed 1803; so an end may sit that near where
        # it was sent, but only joined there: on a pin, or on another wire)
        for y in s.wires():
            for r in (y.points[0], y.points[-1]):
                if G.dist(r, want) < wires.PULL and (wires.pins_on(s, r) or any(
                        o.id != y.id and o.distance(r) <= wires.TOL
                        for o in s.query((r[0] - 1e-6, r[1] - 1e-6, r[0] + 1e-6, r[1] + 1e-6))
                        if isinstance(o, M.Wire))):
                    BC.CHECKED["an end pulled on, joined"] += 1
                    return True
        return False

    def op_grips():
        # (0.18) several grips picked with Shift (the view's picked grips), one of them
        # dragged: every picked grip moves the same way
        ws = s.wires()
        if len(ws) < 2:
            return
        pick = rnd.sample(ws, min(len(ws), rnd.randint(2, 3)))
        grips = [(w, rnd.choice([0, len(w.points) - 1])) for w in pick]
        start = {(w.id, i): w.grips()[i] for w, i in grips}
        k = s.k()
        d = (rnd.choice([-1, 1]) * 0.5 * k, rnd.choice([0, 1]) * 0.5 * k)
        v.set_selection({w.id for w in pick})
        v.picked_grips = {(w.id, i) for w, i in grips}
        w0, i0 = grips[0]
        v.run(C.GripCmd, w0, i0, [(w, i) for w, i in grips])
        g = start[(w0.id, i0)]
        type_in(v, fmt((g[0] + d[0], g[1] + d[1])))
        finish()
        for (wid, i), g in start.items():
            want = (g[0] + d[0], g[1] + d[1])
            assert any(G.dist(r, want) < 1e-6 for y in s.wires() for r in y.points) or \
                wires.pins_on(s, want) or pulled_on(want), \
                "a picked grip at %s didn't go to %s" % (g, want)
        BC.CHECKED["picked grips move together"] += 1

    def op_lock_numbers():
        # (0.18) Lock numbers..., as the window answers: on the selected wires, or this sheet
        o = {"lock": rnd.random() < 0.6, "wires": True, "tags": rnd.random() < 0.7,
             "sheets": None if rnd.random() < 0.5 else [s]}
        ws = s.wires()
        if not ws:
            return
        chosen = rnd.sample(ws, min(len(ws), rnd.randint(1, 4)))
        v.set_selection({w.id for w in chosen})
        win.ask_lock_numbers = lambda project, sheet, n: o
        try:
            win.lock_numbers()
        finally:
            win.__dict__.pop("ask_lock_numbers", None)
        target = chosen if o["sheets"] is None else s.wires()
        for w in target:
            got = s.entities.get(w.id)
            if got is not None and got.num:
                assert got.num_lock == o["lock"], "wire %s %slocked after %s (%s)" % (
                    got.num, "" if got.num_lock else "un", "Lock" if o["lock"] else "Unlock",
                    _number_state(p, s, got))
        BC.CHECKED["Lock numbers as asked"] += 1

    def op_number_bus():
        # (0.18) numbering along the wires: a disconnect and a bus off on its own, three
        # breakers dropped off it, the bus running right or left from the disconnect; Numbering
        # source on the disconnect, Renumber sheet: the breakers count away from it along the
        # bus, whichever way it runs
        o = clear_of_drawing(s.k())
        if o is None:
            return
        lib_ds, lib_cb = lib.get("symbol", "Disconnect 3-pole"), lib.get("symbol",
                                                                        "Circuit breaker 3-pole")
        way = rnd.choice([1, -1])
        with p.edit("a bus to number") as ed:
            for d in (lib_ds, lib_cb):
                if d.name not in p.blocks:
                    ed.block(d)
            ds = M.Insert(lib_ds.name, o, 0.0 if way > 0 else 180.0, defn=p.blocks[lib_ds.name])
            ds = ed.add(s, ds.copy(attrs=tags_mod.new_attrs(p, s, ds.defn, {})))
            ends = sorted((q for n, q in ds.pin_points() if n.startswith("T")),
                          key=lambda q: -q[1])
            for q in ends:
                ed.add(s, M.Wire([q, (q[0] + way * 9.0, q[1])]))
            cbs = []
            for j in range(3):
                x = ends[0][0] + way * (2.0 + 2.5 * j)
                e = M.Insert(lib_cb.name, (0.0, 0.0), 270.0, defn=p.blocks[lib_cb.name])
                q = dict(e.pin_points())
                e = e.moved(x - q["L1"][0], ends[-1][1] - 2.0 - q["L1"][1])
                # (tagged as Insert tags a device: CB? of this page, its own id)
                e = ed.add(s, e.copy(attrs=tags_mod.new_attrs(p, s, e.defn, {})))
                q = dict(e.pin_points())
                for i in range(3):
                    lq = q["L%d" % (i + 1)]
                    ed.add(s, M.Wire([(lq[0], ends[i][1]), lq]))      # (a drop)
                cbs.append(e)
        if any(len(dict(e.pin_points())) < 6 for e in cbs):
            return
        v.center, v.scale = ds.pos, max(v.scale, 40.0 / s.k())
        was = (s.number_order, s.number_from)
        v.run(C.NumberSourceCmd)
        if v.cmd is not None:
            v.cmd.pick(ds.pos)
        finish()
        if s.number_from != ds.id:
            return                      # (a pick there took another symbol: not checked)
        assert p.number_order(s) == "wires", "Numbering source: the sheet numbered %s" % (
            p.number_order(s))
        with p.edit("Renumber sheet") as ed:
            tags_mod.renumber_sheet(ed, p, s)
        got = [tags_mod.split(s.entities[e.id].attrs.get("TAG", ""), "CB", tags_mod.digits(p))
               for e in cbs]
        if all(g is not None for g in got) and all(not tags_mod.locked(s.entities[e.id])
                                                   for e in cbs):
            counts = [g[1] for g in got]
            assert counts == sorted(counts), \
                "along the bus (running %s) the breakers got %s" % (
                    "right" if way > 0 else "left", [s.entities[e.id].attrs["TAG"] for e in cbs])
            BC.CHECKED["numbering follows the bus"] += 1
        with p.edit("order back") as ed:
            ed.sheet_meta(s, number_order=was[0], number_from=was[1])

    def op_number_order():
        # (the owner, Nov 30 2026) the numbering order set for the project (Project
        # properties, Schematic) or a sheet (Sheet properties: as the project or its own),
        # through the windows as a user would; changing it renumbers nothing; Renumber sheet
        # then numbers the sheet's devices in the order in effect, worked out here from the
        # two settings and the devices' zones
        from PySide6.QtWidgets import QComboBox
        from kanzonascad import dialogs
        if s is p.title_block:
            return
        level = rnd.choice(["project", "sheet"])
        pick = rnd.choice(["across", "down", "wires"] + ([None] if level == "sheet" else []))
        real = dialogs.QDialog.exec

        def answer(dlg):
            box = dlg.findChild(QComboBox, "number_order")
            box.setCurrentIndex(box.findData(pick))
            return QDialog.Accepted
        tags_before = {(sh.id, e.id): e.attrs.get("TAG") for sh in p.sheets
                       for e in sh.inserts() if tags_mod.is_device(e)}
        dialogs.QDialog.exec = answer
        try:
            if level == "project":
                win.project_properties(1)
            else:
                win.sheet_properties()
        finally:
            dialogs.QDialog.exec = real
        if level == "project":
            assert p.settings["number_order"] == pick, "Project properties: numbering order " \
                "%r, not %r" % (p.settings["number_order"], pick)
        else:
            assert s.number_order == pick, "Sheet properties: numbering order %r, not %r" % (
                s.number_order, pick)
        tags_after = {(sh.id, e.id): e.attrs.get("TAG") for sh in p.sheets
                      for e in sh.inserts() if tags_mod.is_device(e)}
        if p.settings.get("tags_auto"):
            # (Number tags automatically: the tags follow the new order, in the same step;
            # BC.tags_in_order checks them after the step)
            BC.CHECKED["numbering order set, automatic tags follow it"] += 1
        else:
            assert tags_after == tags_before, "the numbering order changed, tags renumbered: " \
                "%r" % (sorted((k, tags_before[k], tags_after.get(k)) for k in tags_before
                               if tags_before[k] != tags_after.get(k))[:4],)
            BC.CHECKED["numbering order set, nothing renumbered"] += 1
        # the order in effect: the sheet's own, else the project's; wire numbers in it, or
        # across and down when they don't follow the tags along the wires
        # (on every sheet)
        for sh in p.sheets:
            want = sh.number_order or p.settings["number_order"]
            follow = sh.wire_order_tags if sh.wire_order_tags is not None else \
                p.settings.get("wire_order_tags", True)
            assert p.number_order(sh) == want and wirenums.wire_order(p, sh) == (
                want if follow or want != "wires" else "across"), \
                "numbering order in effect %r, wires %r; set: sheet %r, project %r" % (
                    p.number_order(sh), wirenums.wire_order(p, sh), sh.number_order,
                    p.settings["number_order"])
        BC.CHECKED["numbering order in effect: the sheet's, else the project's"] += 1
        want = s.number_order or p.settings["number_order"]
        if rnd.random() < 0.3 or (want == "wires" and tags_mod.wire_walk(s) is not None):
            return                      # (along the wires from a source: op_number_bus)
        win.renumber_sheet()
        # (since 0.37.5, as AutoCAD Electrical: across then down line by line on the sheet as
        # laid out, zones not counted; down then across down each ladder rung by rung, the
        # ladders by the zone column they start in, then what is on no ladder down each zone
        # column; along the wires with no source picked, across then down)
        cols = {n: i for i, n in enumerate(s.col_labels())}
        ladders = s.ladders()

        def place(e):
            x, y = s.unturn(e.pos[0], e.pos[1])
            line = (round(-y, 6), round(x, 6))
            if want != "down":
                return line
            for i, lad in enumerate(ladders):
                rung = lad.rung_at(e.pos)
                if rung is not None:
                    z = s.zone_at(lad.a[0], lad.a[1])
                    (ux, uy), _d = lad._axes()
                    along = (e.pos[0] - lad.a[0]) * ux + (e.pos[1] - lad.a[1]) * uy
                    return (cols.get(z[1], 0) if z else 0, 0, i, rung, round(along, 6))
            z = s.zone_at(e.pos[0], e.pos[1])
            return (cols.get(z[1], 0) if z else 0, 1, 0) + line
        by = {}
        for e in s.inserts():
            if tags_mod.is_device(e) and not tags_mod.locked(e):
                pre = tags_mod.prefix_for(p, e.defn)
                got = tags_mod.split(e.attrs.get("TAG", ""), pre, tags_mod.digits(p))
                if got is not None:
                    by.setdefault(pre, []).append((place(e), got[1], e.attrs["TAG"]))
        for pre, items in by.items():
            items.sort()
            counts = [n for _k, n, _t in items]
            assert counts == sorted(counts), "Renumber sheet, %s: %s not in the order %s" % (
                pre, [t for _k, _n, t in items][:8], want)
        BC.CHECKED["Renumber sheet in the numbering order in effect"] += 1

    def op_tap():
        # (0.17.2: a wire drawn off the middle of another asks; 0.18.3: Enter numbers it as
        # the project's tap numbers say (the same, the wire's with -1, or its own), S keeps
        # the wire's number, N gives it one of its own; worked out from the numbers after. On
        # a wire of its own, just past the drawing: what the tap means is then known)
        if not wirenums.enabled(p):
            return
        if rnd.random() < 0.2:
            with p.edit("tap numbers") as ed:
                ed.project_settings({"tap_numbers": rnd.choice(["same", "suffix", "own"])})
        if rnd.random() < 0.2:
            # (0.22.4: how a tap's number ends, the project's and now and then a sheet's own)
            with p.edit("tap style") as ed:
                ed.project_settings({"tap_style": rnd.choice(M.TAP_STYLES)})
                if rnd.random() < 0.4:
                    ed.sheet_meta(s, tap_style=rnd.choice(M.TAP_STYLES + (None,)))
        mode = wirenums.tap_mode(p)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        a, b = o, (o[0] + 4.0 * k, o[1])
        with p.edit("a wire to tap") as ed:
            w = ed.add(s, M.Wire([a, b]))
        m = (o[0] + 2.0 * k, o[1])
        to = (m[0], m[1] + rnd.choice([-1, 1]) * 1.5 * k)
        v.run(C.WireCmd)
        v.input_text(fmt(m))
        if v.cmd is not None:
            v.input_text(fmt(to))
        if v.cmd is not None and v.cmd.tapped is None and v.cmd.tee is None:
            v.cmd.enter()
        if v.cmd is not None and v.cmd.tee is not None:
            v.input_text("N")           # (no terminal on it: op_bare_tap answers otherwise)
        asked = v.cmd is not None and v.cmd.tapped is not None
        assert asked, "a wire drawn off another's middle didn't ask about its number"
        said = rnd.choice(["N", "S", ""])
        if said:
            v.input_text(said)
        else:
            v.enter()
        finish()
        tap = [x for x in s.wires() if x.touches(to) and x.touches(m)]
        main = s.entities.get(w.id)
        assert len(tap) == 1 and main is not None, "the tap or the wire it taps is gone"
        if not said and rnd.random() < 0.3:
            # (0.22.4: the tap's own style, chosen in its Wire number window)
            pick = rnd.choice(M.TAP_STYLES + ("",))
            win.ask_wire_number = lambda n, tap_of=None, own="", locked=False: (
                n, own, locked, pick)
            try:
                win.edit_wire_number(tap[0])
            finally:
                win.__dict__.pop("ask_wire_number", None)
            tap = [x for x in s.wires() if x.touches(to) and x.touches(m)]
            assert len(tap) == 1 and tap[0].tap_style == pick, \
                "a tap's style not kept: %r, not %r" % (tap and tap[0].tap_style, pick)
            BC.CHECKED["tap style chosen for one wire"] += 1
        how = {"N": "own", "S": "same"}.get(said, mode)
        if main.num and tap[0].num:
            # (the wire just drawn taps nothing: its tap is one level down, the first: -1, a
            # or -a as the tap's own style says, else its sheet's, else the project's)
            style = tap[0].tap_style or s.tap_style or p.settings.get("tap_style") or "-1"
            # (the first ending no other wire holds: the sweep, 0.39, seed 12808, step 2858,
            # 2004a locked on two wires of page 2, the tap off a new 2004 was 2004b)
            held = {x.num for sh in p.sheets for x in sh.wires()
                    if x.num and x.num_lock and x.id != tap[0].id}
            i = 0
            while main.num + wirenums.tap_suffix(style, i) in held:
                i += 1
            if i:
                BC.CHECKED["tap numbered past an ending another wire holds"] += 1
            want = {"same": main.num, "suffix": main.num + wirenums.tap_suffix(style, i)}
            if how == "own":
                assert tap[0].num != main.num, "a tap with its own number: %s, %s" % (
                    tap[0].num, main.num)
            else:
                assert tap[0].num == want[how], "a tap (%s, %r typed) numbered %s off %s" % (
                    mode, said, tap[0].num, main.num)
            BC.CHECKED["tap numbered as asked"] += 1
            if how == "suffix":
                BC.CHECKED["tap numbered -1, a or -a off the wire"] += 1

    def op_bare_tap():
        # (0.36.13: a wire drawn off the middle of another, with no terminal or device there,
        # offers a strip's terminal on the tap, as it is drawn; the owner: a tap "should always
        # be a terminal block or some sort of device". Enter puts one of the strip offered, a
        # strip's tag typed one of that strip, N none: Check project then lists it; with that
        # check turned off nothing is asked). Worked out from the wires and terminals after
        from kanzonascad import checks, strips
        from kanzonascad import wires as W
        from kanzonascad.wires import bare_taps
        if rnd.random() < 0.15:
            with p.edit("bare taps check") as ed:
                off = checks.checks_off(p) ^ {"bare_taps"}
                ed.project_settings({"checks_off": sorted(off)})
        asks = "bare_taps" not in checks.checks_off(p)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        a, b = o, (o[0] + 4.0 * k, o[1])
        with p.edit("a wire to tap") as ed:
            w = ed.add(s, M.Wire([a, b]))
        m = (o[0] + 2.0 * k, o[1])
        to = (m[0], m[1] + rnd.choice([-1, 1]) * 1.5 * k)
        have = sorted({st.tag for st in strips.find(p, wires=False, jumpers=False)
                       if not strips.unassigned(st)}, key=strips.natural_order)
        offered = getattr(v, "tee_tag", None) or (have[0] if have else "TB1")
        first, last = (m, to) if rnd.random() < 0.5 else (to, m)   # (off it, or onto it)
        v.run(C.WireCmd)
        v.input_text(fmt(first))
        if v.cmd is not None:
            v.input_text(fmt(last))
        if v.cmd is not None and v.cmd.tee is None and v.cmd.tapped is None:
            v.cmd.enter()
        asked = v.cmd is not None and v.cmd.tee is not None
        assert asked == asks, "a tap with no terminal: offered %s, the check %s" % (
            asked, "on" if asks else "off")
        if not asked:
            finish()
            BC.CHECKED["bare tap: nothing offered with its check off"] += 1
            return
        assert G.dist(v.cmd.tee, m) <= 1e-9, "a terminal offered at %r, not the tap" % (
            v.cmd.tee,)
        said = rnd.choice(["", "", "N", "TB9%d" % rnd.randint(0, 9), "esc"])
        n = len(p.undo_stack)
        before = set(s.entities)
        if said == "esc":
            v.escape()
        elif said:
            v.input_text(said)
        else:
            v.enter()
        finish()
        new = [e for i, e in s.entities.items() if i not in before]
        terms = [e for e in new if isinstance(e, M.Insert)]
        tag = {"": offered, "N": None, "esc": None}.get(said, said)
        assert s.entities.get(w.id) is not None or not any(
            x.touches(m) for x in s.wires()), "the wire tapped is gone"
        if tag is None:
            assert not terms, "no terminal asked for, %r put" % terms
            assert any(G.dist(q, m) <= 1e-9 for q, _ids in bare_taps(s)), \
                "a bare tap not found by bare_taps"
            got = [x for x in checks.run(p, only={"bare_taps"}) if x.sheet is s and
                   x.box[0] <= m[0] <= x.box[2] and x.box[1] <= m[1] <= x.box[3]]
            assert got, "Check project doesn't list a bare tap at %r" % (m,)
            BC.CHECKED["bare tap: none put, Check project lists it"] += 1
            return
        assert len(terms) == 1 and terms[0].attrs.get("TAG") == tag.upper(), \
            "a terminal on a tap: %r, %r asked" % ([t.attrs for t in terms], tag)
        # (its middle on the junction, no wire cut, as Insert puts a terminal on one)
        on = W.on_junction(s, terms[0])
        assert on is not None and G.dist(on, m) <= 1e-9, \
            "the terminal put on a tap isn't on it (on %r)" % (on,)
        assert not any(G.dist(q, m) <= 1e-9 for q, _ids in bare_taps(s)), \
            "a tap with a terminal on it still bare"
        assert len(p.undo_stack) == n + 1, "a terminal on a tap took %d steps" % (
            len(p.undo_stack) - n)
        BC.CHECKED["bare tap: a terminal put on it (%s)" % ("typed" if said else "Enter")] += 1

    def op_wire_size():
        # (0.18.2: Wire size: a wire clicked given a gauge of its own, or the layer's again;
        # the wire layer preset added now and then, and a layer of it made current, so wires
        # are drawn on it, two-color ones striped)
        if rnd.random() < 0.15:
            from kanzonascad import wirelayers
            win.ask_wire_layer_groups = lambda: rnd.sample(wirelayers.preset_groups(),
                                                           rnd.randint(1, 4))
            win.acts["wire_layers"].trigger()
            have = [n for n in p.layers if wirelayers.is_preset(n)]
            if have:
                pick = rnd.choice(have + ["WIRES"])
                C.set_wire_layer(v, pick)
                assert C.wire_layer(v) == pick, (pick, C.wire_layer(v))
                C.set_wire_layer(v, "0")
                BC.CHECKED["wire layers added, wires go on them"] += 1
            return
        ws = [w for w in s.wires() if w.length() > 0.5]
        if not ws:
            return
        w = rnd.choice(ws)
        q, _i = w.at_length(rnd.uniform(0.1, w.length() - 0.1))
        under = C._pick_wire(v, q)
        if under is None or under.id != w.id:
            return                      # (another wire there first: not this one)
        v.set_selection(set())
        v.run(C.WireSizeCmd)
        v.cmd.pick(q)
        v.cmd.enter()
        typed = rnd.choice(["14", "10", "1/0", "250 kcmil", "L", "6 AWG"])
        v.input_text(typed)
        finish()
        now = s.entities.get(w.id)
        want = "" if typed == "L" else C.wire_gauge(typed)
        assert now is not None and now.awg == want, (typed, now and now.awg)
        lay = p.layers.get(now.layer)
        g = now.awg or (lay.awg if lay is not None else "")
        if p.settings.get("wire_gauge_shown", True) and g and now.show_gauge is not False:
            # (its gauge shown: the label of its run, or of the wires side by side with it of
            # that gauge, starts with it; the color only where asked, 0.18.3, the owner: "I
            # don't think we need to include the wire color")
            text = M.gauge_text(g)
            got = [t.text for t in wirenums.gauge_labels(p, s)]
            assert any(t == text or t.startswith(text + " ") for t in got), (text, now.layer)
        BC.CHECKED["wire size as typed"] += 1
        BC.gauge_label_choices(p, s)

    def op_wire_label():
        # (0.17.2: Wire number label: a click on a wire shows its number there too, its
        # current number; R takes the nearest off)
        ws = [w for w in s.wires() if w.length() > 0.5]
        if not ws:
            return
        w = rnd.choice(ws)
        t = rnd.uniform(0.1, w.length() - 0.1)
        q, _i = w.at_length(t)
        v.run(C.WireLabelCmd)
        removing = bool(w.labels) and rnd.random() < 0.3
        if removing:
            v.input_text("R")
        if v.cmd is None:
            return
        under = C._pick_wire(v, q)
        if under is None or under.id != w.id:
            v.cancel()
            return                      # (another wire there first: not this one)
        # (Benji, Dec 14 2026: a click where its number already shows lays no second copy
        # over it; one placed by hand there is moved to the click; worked out from the
        # numbers shown before the click)
        owners = wirenums.number_owners(p, s)
        parts = {o[1] for o in owners if o[2] == w.id}
        hit = None
        for o in owners:
            bb, g = o[0].bbox(), o[0].height
            if o[1] in parts and bb[0] - g <= q[0] <= bb[2] + g and \
                    bb[1] - g <= q[1] <= bb[3] + g:
                hit = o
                break
        v.cmd.pick(q)
        finish()
        now = s.entities.get(w.id)
        if now is None:
            return
        if removing:
            assert len(now.labels) == len(w.labels) - 1, (w.labels, now.labels)
        elif hit is not None and not (hit[3] == "placed" and hit[2] == w.id):
            assert now.labels == w.labels, "a second number laid over %r: %s, %s" % (
                hit[0].text, w.labels, now.labels)
            BC.CHECKED["wire label: none laid over its number"] += 1
        elif hit is not None:
            assert len(now.labels) == len(w.labels), "a hand-placed number stacked: %s, %s" % (
                w.labels, now.labels)
            assert any(abs(x - t) < 1e-6 or G.dist(now.at_length(x)[0], q) < 1e-6
                       for x in now.labels), (t, now.labels, q)
            BC.CHECKED["wire label: one placed there moved"] += 1
        else:
            assert len(now.labels) == len(w.labels) + 1, (w.labels, now.labels)
            # (where it was clicked, on the drawing: a wire that crosses itself has that point
            # at two distances along it, and the label may go at the first, seed 105)
            assert any(abs(x - t) < 1e-6 or G.dist(now.at_length(x)[0], q) < 1e-6
                       for x in now.labels), (t, now.labels, q)
        if wirenums.enabled(p) and now.num:
            shown = {(round(x.pos[0], 6), round(x.pos[1], 6)): x.text
                     for x in wirenums.labels(p, s)}
            h = BC.label_h(p, s, "wire_number_height", 0.08)
            for x in now.labels:
                spot, _k = now.at_length(x)
                near = [txt for (px, py), txt in shown.items()
                        if abs(px - spot[0]) <= h and abs(py - spot[1]) <= h]
                assert now.num in near, "a label at %s doesn't show %s: %s" % (
                    spot, now.num, near)
        BC.CHECKED["wire label placed by hand"] += 1

    def op_delwire():
        ws = s.wires()
        if ws:
            v.set_selection({w.id for w in rnd.sample(ws, min(2, len(ws)))})
            v.run(C.DeleteWireCmd)
        finish()

    def op_delcomp():
        ins = s.inserts()
        if ins:
            v.set_selection({rnd.choice(ins).id})
            v.run(C.DeleteComponentCmd)
        finish()

    def op_clean():
        v.set_selection(set())
        v.run(C.CleanWiresCmd)
        finish()

    def op_scoot():
        ins = [e for e in s.inserts() if len(e.pin_points()) >= 2]
        if not ins:
            return
        e = rnd.choice(ins)
        v.set_selection({e.id})
        cmd = v.run(C.ScootCmd)
        # (0.17.3: with everything attached, the pins that had wires keep them; O: only it,
        # along its wire, as before)
        only = rnd.random() < 0.5
        wired = {q for x in s.inserts() for _n, q in x.pin_points()
                 if any(w.touches(q) for w in s.wires())}
        if v.cmd is not None and cmd.devs and only:
            v.input_text("O")
        d = (rnd.choice([-1, 1]) * 0.5, 0.0) if rnd.random() < 0.5 else \
            (0.0, rnd.choice([-1, 1]) * 0.5)
        moved = []
        if v.cmd is not None:
            type_in(v, fmt(e.pos))
            if v.cmd is not None and cmd.devs and not only:
                got = cmd.result((e.pos[0] + d[0], e.pos[1] + d[1]))
                moved = {x.id for x in got or () if isinstance(x, M.Insert)}
            if v.cmd is not None:
                v.input_text(fmt((e.pos[0] + d[0], e.pos[1] + d[1])))
        finish()
        if moved:
            # each pin that had a wire still has one, where it is now (moved with the branch)
            after = {q for x in s.inserts() for _n, q in x.pin_points()
                     if any(w.touches(q) for w in s.wires())}
            gone = [q for q in wired if q not in after and not any(
                (abs(q[0] + d[0] - r[0]) < 1e-9 and abs(q[1] + d[1] - r[1]) < 1e-9)
                for r in after)]
            assert not gone, "scooting %s with what's attached left pins %s without a wire" % (
                e.block, gone[:3])
            BC.CHECKED["scoot with everything attached"] += 1

    def op_gauge_scoot():
        # (0.32, the owner: Scoot slides a wire's gauge and color label along its own wire)
        # as a user does it: nothing selected, Scoot, a click on the label (or its oval), a
        # click where it goes; worked out here: a wire of that label's run now holds the label
        # at the distance along it nearest the click, the label is drawn by that point, and
        # every wire of the run that doesn't hold it holds nothing; or R puts them all back
        owned = [(t, m, runs) for t, m, runs in wirenums.gauge_owners(p, s) if any(runs)]
        if rnd.random() < 0.15:
            v.set_selection(set())
            v.run(C.ScootCmd)
            if v.cmd is not None:
                v.input_text("R")
            finish()
            assert not any(w.gauge_at for w in s.wires()), "R left gauge labels moved"
            BC.CHECKED["gauge labels put back"] += 1
            return
        if not owned:
            return
        t, m, runs = rnd.choice(owned)
        if m is not None:
            at = m[0]
        else:
            b = t.bbox()
            at = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        if C.ScootCmd(v)._gauge_at(at) != runs:
            return                      # (another label there first: not this one)
        ws = [s.entities[i] for r in runs for i in r if i in s.entities]
        w = rnd.choice(ws)
        q, _i = w.at_length(rnd.uniform(0.0, w.length()))
        held_before = {x.id: list(x.gauge_at) for x in s.wires()}
        # (the point as typed, to 12 digits, is the one Scoot is given: the sweep, 0.32,
        # seed 6343, 4.7e-9 off, its distance along rounded to the next millionth)
        q = tuple(float(c) for c in fmt(q).split(","))
        v.set_selection(set())
        v.run(C.ScootCmd)
        assert v.cmd is not None and v.cmd.select_click(at), "Scoot didn't take its label"
        v.input_text(fmt(q))
        finish()
        if len(runs) > 1 and {x.id: list(x.gauge_at) for x in s.wires()} == held_before:
            # (a label shared by several runs, put where they don't run side by side: refused,
            # nothing changed, still one label)
            assert any(sorted(map(sorted, r2)) == sorted(map(sorted, runs))
                       for _t, _m, r2 in wirenums.gauge_owners(p, s)), \
                "a shared label refused and gone"
            BC.CHECKED["gauge label scooted: refused off its bundle"] += 1
            return
        nearest = min(ws, key=lambda x: x.distance(q))
        a0, b0 = min(zip(nearest.points, nearest.points[1:]),
                     key=lambda ab: G.dist_to_segment(q, *ab))
        q0, _t = G.closest_on_segment(q, a0, b0)
        up0 = abs(a0[1] - b0[1]) > abs(a0[0] - b0[0])
        for r in runs:
            got = [s.entities[i] for i in r if i in s.entities]
            held = [x for x in got if x.gauge_at]
            assert len(held) == 1, "the label held by %s in a run" % [x.id for x in held]
            if nearest in got or len(runs) == 1:
                d0 = min(x.distance(q) for x in got)
                # (wires of a run lying over each other there: any of them may hold it; 5802)
                tied = [x for x in got if x.distance(q) <= d0 + 1e-9]
                assert held[0] in tied, "the label held by %s, not %s" % (
                    [x.id for x in held], [x.id for x in tied])
                near = held[0]
                if len(tied) > 1:
                    BC.CHECKED["gauge label scooted: onto wires lying over each other"] += 1
                want = near.length_at(q)
                assert abs(near.gauge_at[0] - round(want, 6)) < 1e-6, (near.gauge_at, want)
            else:
                # (another run of the bundle: beside it, level with the spot, close by)
                h0 = held[0]
                spot, kk = h0.at_length(h0.gauge_at[0])
                c, d = h0.points[kk], h0.points[kk + 1]
                assert (abs(c[1] - d[1]) > abs(c[0] - d[0])) == up0, \
                    "a bundle's run held on a piece across the others"
                i_along = 1 if up0 else 0
                assert abs(spot[i_along] - q0[i_along]) < 1e-5, \
                    "a bundle's run held at %r, not level with %r" % (spot, q0)
                assert abs(spot[1 - i_along] - q0[1 - i_along]) <= \
                    wirenums.BUNDLE_GAP * s.k() * len(runs) + 1e-9, "a bundle's run far off"
        # (a label of one run alone, no oval: its middle level with that spot along the wire)
        mid = s.entities[next(i for r in runs for i in r if s.entities[i].gauge_at)]
        spot, k = mid.at_length(mid.gauge_at[0])
        a, b = mid.points[k], mid.points[k + 1]
        found = False
        # (the runs of a label in any order: an oval lists them across from its new spot)
        same = lambda r2: sorted(map(sorted, r2)) == sorted(map(sorted, runs))
        for t2, m2, runs2 in wirenums.gauge_owners(p, s):
            if not same(runs2):
                if all(sorted(r) in map(sorted, runs2) for r in runs):
                    # (put level with a side-by-side run's own label of the same text: the
                    # two now drawn as one oval; 6321)
                    found = True
                    BC.CHECKED["gauge label scooted: joined a bundle's label"] += 1
                continue
            found = True
            if m2 is None and len(runs) == 1 and t2.bbox():
                bb = t2.bbox()
                up = abs(a[1] - b[1]) > abs(a[0] - b[0])
                c = (bb[1] + bb[3]) / 2 if up else (bb[0] + bb[2]) / 2
                assert abs(c - (spot[1] if up else spot[0])) < 1e-6, (
                    "the label %r at %s along, not by %s (its wire's piece %s-%s, angle %g)"
                    % (t2.text, c, spot, a, b, t2.angle))
                BC.CHECKED["a scooted label is level with its spot"] += 1
        assert found, "the label went missing after Scoot"
        BC.CHECKED["gauge label scooted"] += 1

    def op_number_scoot():
        # (Benji, Dec 14 2026: Scoot slides a wire number along its own wire, as a gauge
        # label) as a user does it: nothing selected, Scoot, a click on the number, a click
        # where it goes; worked out here: its wire now keeps it at the distance along nearest
        # the click (in its labels when placed by hand, else in num_at, its part's other
        # numbers kept), and the number is drawn there; or R puts the program's back
        if not wirenums.enabled(p):
            return
        if rnd.random() < 0.15:
            v.set_selection(set())
            v.run(C.ScootCmd)
            if v.cmd is not None:
                v.input_text("R")
            finish()
            assert not any(w.num_at for w in s.wires()), "R left wire numbers moved"
            BC.CHECKED["wire numbers put back"] += 1
            return
        owned = wirenums.number_owners(p, s)
        if not owned:
            return
        n = rnd.randrange(len(owned))
        t, part, wid, kind, idx = owned[n]
        b = t.bbox()
        at = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        sc = C.ScootCmd(v)
        got = sc._number_at(at)
        if sc._gauge_at(at) is not None or got is None or got[0] != n:
            return                      # (a label or another number there first: not this)
        w = s.entities[wid]
        q, _i = w.at_length(rnd.uniform(0.0, w.length()))
        q = tuple(float(c) for c in fmt(q).split(","))
        autos = sum(1 for o in owned if o[1] == part and o[3] == "auto")
        before = {x.id: (list(x.labels), list(x.num_at)) for x in s.wires()}
        v.set_selection(set())
        v.run(C.ScootCmd)
        assert v.cmd is not None and v.cmd.select_click(at), "Scoot didn't take the number"
        v.input_text(fmt(q))
        finish()
        now = s.entities.get(wid)
        assert now is not None, "Scoot took the number's wire away"
        want = round(now.length_at(q), 6)
        near = lambda xs: any(abs(x - want) < 1e-6 or G.dist(now.at_length(x)[0], q) < 1e-6
                              for x in xs)
        if kind == "placed":
            assert len(now.labels) == len(before[wid][0]) and near(now.labels), (
                before[wid], now.labels, want)
            assert now.num_at == before[wid][1], "a hand-placed number moved the program's"
            BC.CHECKED["wire number scooted: placed by hand"] += 1
        else:
            assert near(now.num_at), (now.num_at, want)
            after = [o for o in wirenums.number_owners(p, s) if o[1] == part and o[3] == "auto"]
            if after:
                assert len(after) == autos, "the part's numbers %d, were %d" % (len(after), autos)
            BC.CHECKED["wire number scooted"] += 1
        # (drawn there: its number by the spot)
        if now.num:
            h = BC.label_h(p, s, "wire_number_height", 0.08)
            xs = now.labels if kind == "placed" else now.num_at
            x = min(xs, key=lambda x: abs(x - want))
            spot = now.at_length(x)[0]
            mids = [((u.bbox()[0] + u.bbox()[2]) / 2, (u.bbox()[1] + u.bbox()[3]) / 2)
                    for u in wirenums.labels(p, s) if u.text == now.num]
            assert any(G.dist(m, spot) <= 1.5 * h for m in mids), \
                "the number %s not drawn by %s" % (now.num, spot)
            BC.CHECKED["a scooted number is drawn at its spot"] += 1

    def op_align():
        ins = [e for e in s.inserts() if len(e.pin_points()) >= 2]
        if len(ins) < 2:
            return
        a, b = rnd.sample(ins, 2)
        v.run(C.AlignDevicesCmd)
        v.cmd.pick(a.pos)
        if v.cmd is not None:
            v.cmd.pick(b.pos)
        finish()

    def op_crossing():
        ws = s.wires()
        if not ws:
            return
        w = rnd.choice(ws)
        a, b = w.points[0], w.points[1]
        v.run(C.WireCrossCmd)
        v.input_text(rnd.choice(["G", "L", "N"]))
        v.cmd.point(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        finish()

    def op_rail():
        v.run(rnd.choice([C.RailCmd, C.DuctCmd]))
        a = pt()
        type_in(v, fmt(a))
        if v.cmd is not None:
            v.input_text(fmt((a[0] + 3, a[1])))
        finish()

    def op_rail_behind():
        # (0.39.8, Benji: DIN rail hidden behind the parts on it) a footprint moved with MOVE
        # onto a rail drawn behind parts, somewhere along it, or off it again; then the rail
        # is checked as drawn (BC.rails_behind_right, after every step)
        from kanzonascad import railhide
        rails = [e for e in s.entities.values() if railhide.hides(e)]
        fps_here = [e for e in s.entities.values() if isinstance(e, M.Insert) and
                    e.defn is not None and e.defn.kind == "footprint"]
        if not rails or not fps_here:
            return
        r, f = rnd.choice(rails), rnd.choice(fps_here)
        if rnd.random() < 0.75:
            t = rnd.random()
            to = (r.p1[0] + (r.p2[0] - r.p1[0]) * t, r.p1[1] + (r.p2[1] - r.p1[1]) * t)
        else:
            to = pt()
        v.set_selection({f.id})
        v.run(C.MoveCmd)
        type_in(v, fmt(f.pos), fmt(to))
        finish()

    def op_jumper():
        # (0.37: a jumper across terminal blocks, through JUMPER as a user would: a pitch typed
        # now and then, the first pole's center, then the last's or how many poles). What it
        # must be, worked out from what was typed: as many poles as typed (or the nearest
        # whole count to the point clicked), its first pole's center where clicked, the bar
        # half a pitch past its first and last poles; and the bill of materials counts every
        # jumper of the project
        from kanzonascad import bom as bom_mod
        before = set(s.entities)
        v.run(C.JumperCmd)
        pitch = float(p.settings.get("jumper_pitch", 5.2 / 25.4))
        if rnd.random() < 0.5:
            # (kept in the project once the jumper is placed, in its step: until then the
            # jumper drawn is the pitch typed)
            mm = rnd.choice(["5.2", "6.2", "8.2", "10.2"])
            type_in(v, "P%smm" % mm)
            pitch = float(mm) / 25.4
        a = pt()
        type_in(v, fmt(a))
        n = rnd.randint(2, 12)
        u = rnd.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        if rnd.random() < 0.5:
            off = rnd.uniform(-0.45, 0.45) * pitch
            b = (a[0] + u[0] * ((n - 1) * pitch + off), a[1] + u[1] * ((n - 1) * pitch + off))
            type_in(v, fmt(b))
        else:
            v.cursor = (a[0] + u[0] * 5.0, a[1] + u[1] * 5.0)
            type_in(v, str(n))
        finish()
        # (on a report sheet, a bill of materials say, the jumper joins the list and the sheet's
        # table is drawn again on its layer REPORT: those pieces aren't what JUMPER made)
        new = [e for i, e in s.entities.items() if i not in before and
               not (s.report and e.layer == "REPORT")]
        assert len(new) == 1 and isinstance(new[0], M.Jumper), "JUMPER made %r" % (new,)
        j = new[0]
        assert j.poles() == n, "a jumper of %d poles, not %d" % (j.poles(), n)
        c = j.centers()
        tol = 1e-9 * max(1.0, abs(a[0]) + abs(a[1]))
        assert G.dist(c[0], a) < tol, "its first pole at %r, clicked %r" % (c[0], a)
        last = (a[0] + u[0] * (n - 1) * pitch, a[1] + u[1] * (n - 1) * pitch)
        assert G.dist(c[-1], last) < tol * 10, "its last pole at %r, not %r" % (c[-1], last)
        assert abs(j.length() - n * pitch) < tol * 10, "a jumper %r long" % j.length()
        BC.CHECKED["a jumper as typed"] += 1
        assert abs(float(p.settings.get("jumper_pitch", 5.2 / 25.4)) - pitch) < 1e-12, \
            "the pitch typed for a jumper isn't kept in the project"
        every = sum(1 for sh in p.sheets for e in sh.entities.values()
                    if isinstance(e, M.Jumper))
        listed = sum(r["qty"] for r in bom_mod.rows(p) if r["kind"] == "jumper")
        assert listed == every, "the bill of materials lists %d jumpers of %d" % (listed, every)
        BC.CHECKED["jumpers on the bill of materials"] += 1

    def op_cable_mark():
        # (0.38: a cable marked across wires, through CABLEMARK as a user would: two points
        # across a wire's straight piece, then a name typed or the one offered, then a type
        # typed or not). What it must be, worked out from every wire of the sheet and not from
        # cablemarks.py: its points as typed; the wires it crosses, each wire whose pieces the
        # line meets; its name the one typed, else W, the page and the first two digits no
        # cable of the project has; the bill of materials counting every named cable
        from kanzonascad import bom as bom_mod
        from kanzonascad import cablemarks, fans
        wires = [e for e in s.entities.values() if isinstance(e, M.Wire)]
        if not wires:
            return
        w = rnd.choice(wires)
        i = rnd.randrange(len(w.points) - 1)
        a0, b0 = w.points[i], w.points[i + 1]
        L = G.dist(a0, b0)
        if L < 1e-6:
            return
        t = rnd.uniform(0.2, 0.8)
        mid = (a0[0] + (b0[0] - a0[0]) * t, a0[1] + (b0[1] - a0[1]) * t)
        nx, ny = -(b0[1] - a0[1]) / L, (b0[0] - a0[0]) / L
        k = s.k()
        r1, r2 = rnd.uniform(0.1, 2.0) * k, rnd.uniform(0.1, 2.0) * k
        p1 = (mid[0] - nx * r1, mid[1] - ny * r1)
        p2 = (mid[0] + nx * r2, mid[1] + ny * r2)
        typed = [tuple(float(c) for c in fmt(q).split(",")) for q in (p1, p2)]

        def meets(a, b, c, d):
            r = (b[0] - a[0], b[1] - a[1])
            q = (d[0] - c[0], d[1] - c[1])
            den = r[0] * q[1] - r[1] * q[0]
            if abs(den) < 1e-12:
                return False
            e = (c[0] - a[0], c[1] - a[1])
            u = (e[0] * q[1] - e[1] * q[0]) / den
            v_ = (e[0] * r[1] - e[1] * r[0]) / den
            return -1e-9 <= u <= 1 + 1e-9 and -1e-9 <= v_ <= 1 + 1e-9
        want = {x.id for x in wires
                if any(meets(typed[0], typed[1], x.points[j], x.points[j + 1])
                       for j in range(len(x.points) - 1))}
        names = {e.cable for sh in p.sheets for e in sh.entities.values()
                 if isinstance(e, M.CableMark) and e.cable}
        taken = names | set(fans.markers(p)) | {
            str(c.get("tag", "")).strip().upper()
            for c in (p.settings.get("cables") or {}).values() if isinstance(c, dict)}
        page = p.sheet_number(s) or "1"
        n = 1
        while ("W%s%02d" % (page, n)).upper() in taken:
            n += 1
        if rnd.random() < 0.5 or not names:
            name, typed_name = ("W%s%02d" % (page, n)).upper(), ""
        else:
            name = typed_name = rnd.choice(sorted(names))
        ctype = rnd.choice(["", "4C 12AWG", "3C 14AWG"])
        before = set(s.entities)
        v.run(C.CableMarkCmd)
        type_in(v, fmt(typed[0]), fmt(typed[1]))
        if not want:
            # (a line across no wire is refused: the command waits for another point)
            assert v.cmd is not None and v.cmd.step == "p2", "CABLEMARK took a line across " \
                "no wire"
            v.cancel()
            BC.CHECKED["cable mark across no wire refused"] += 1
            return
        type_in(v, typed_name, ctype)
        finish()
        new = [e for i_, e in s.entities.items() if i_ not in before and
               not (s.report and e.layer == "REPORT")]
        assert len(new) == 1 and isinstance(new[0], M.CableMark), "CABLEMARK made %r" % (new,)
        m = new[0]
        assert (m.p1, m.p2) == (typed[0], typed[1]), "a cable mark at %r, not %r" % (
            (m.p1, m.p2), typed)
        assert m.cable == name, "a cable mark named %r, not %r" % (m.cable, name)
        got = {x.id for x in cablemarks.crossed(s, m)}
        assert got == want, "a cable mark crosses wires %r, not %r" % (sorted(got), sorted(want))
        BC.CHECKED["a cable mark as typed, across the wires it crosses"] += 1
        every = {e.cable for sh in p.sheets for e in sh.entities.values()
                 if isinstance(e, M.CableMark) and e.cable}
        listed = sum(r["qty"] for r in bom_mod.rows(p) if r["kind"] == "cable")
        assert listed == len(every), "the bill of materials lists %d cables of %d" % (
            listed, len(every))
        BC.CHECKED["marked cables on the bill of materials"] += 1

    def op_dim():
        # (0.34.10: now and then with its layer off, as the owner's drawing had it: placed, the
        # dimension turns it on, or it vanished as it was placed)
        off = rnd.random() < 0.4 and "DIMENSIONS" in p.layers and not \
            p.layers["DIMENSIONS"].locked
        if off:
            before = p.layers["DIMENSIONS"].to_dict()
            if before.get("visible", True):
                with p.edit("layer off") as ed:
                    ed.layer("DIMENSIONS", before, dict(before, visible=False))
        had = {e.id for e in s.entities.values() if e.kind == "dimension"}
        v.run(C.DimLinearCmd)
        a = pt()
        if rnd.random() < 0.5 and v.cmd is not None:
            # (0.17.4: the second point follows Ortho, with the snaps off: the mouse a little
            # off level is held level from the first point)
            v.input_text(fmt(a))
            flags = (v.osnap_on, v.snap_on, v.ortho_on, v.polar_on)
            v.osnap_on, v.snap_on, v.ortho_on, v.polar_on = False, False, True, False
            try:
                got = v.resolve((a[0] + 2.0, a[1] + 0.3))
            finally:
                v.osnap_on, v.snap_on, v.ortho_on, v.polar_on = flags
            assert abs(got[1] - a[1]) < 1e-9, "a dimension's second point off Ortho: %r from %r" % (
                got, a)
            BC.CHECKED["dimension follows Ortho"] += 1
            pts = [(a[0] + 2, a[1]), (a[0] + 1, a[1] - 0.5)]
        else:
            pts = [a, (a[0] + 2, a[1]), (a[0] + 1, a[1] - 0.5)]
        for q in pts:
            if v.cmd is not None:
                v.input_text(fmt(q))
        finish()
        if off and any(e.kind == "dimension" and e.id not in had for e in s.entities.values()):
            assert p.layers["DIMENSIONS"].visible, "a dimension placed on its layer left off"
            BC.CHECKED["a dimension placed turns its layer on"] += 1
        for d in [e for e in s.entities.values() if e.kind == "dimension" and e.id not in had]:
            # (0.34.11: text couldn't be put at a dimension, only its definition points
            # snapped) its text's spot snaps, and so do both ends and the middle of the line
            # it draws through its spot (worked out from its pieces): every snap on it
            snaps = d.snap_points()
            texts = [e for e in d.parts() if e.kind == "text"]
            assert texts and all(("insert", e.pos) in snaps for e in texts), \
                "a dimension's text doesn't snap"
            lines = [e for e in d.parts() if e.kind == "line"]
            through = [e for e in lines if e.distance(d.loc) <= 1e-9 * max(1.0, world["k"])]
            for e in through[:1]:
                for q in (e.p1, e.p2, ((e.p1[0] + e.p2[0]) / 2, (e.p1[1] + e.p2[1]) / 2)):
                    assert any(G.dist(q, r) <= 1e-9 for _k, r in snaps), \
                        "a dimension's line doesn't snap at %r" % (q,)
            assert all(d.distance(q) <= 1e-6 * max(1.0, world["k"]) or kind == "node"
                       for kind, q in snaps), "a dimension snaps off itself"
            BC.CHECKED["a dimension snaps at its line and text"] += 1

    def op_arrow_pair():
        # (0.18.5: a destination arrow paired with a chosen source from the list: it takes
        # that one's name, and its text shows that one's place)
        from kanzonascad import wirenums as WN
        srcs = [(sh, c) for sh in p.sheets for c in sh.inserts()
                if c.block == WN.ARROWS[0] and c.attrs.get("TAG")]
        k = s.k()
        o = clear_of_drawing(k)
        if not srcs or o is None:
            return
        with p.edit("a wire to land on") as ed:
            ed.add(s, M.Wire([o, (o[0] + 3.0 * k, o[1])]))
        want = rnd.choice(srcs)
        # (by its sheet and id: adding the wire can renumber the source arrow's, which
        # replaces it, 158-1 then 1058-1, the build's seed 836, step 119; ids are a sheet's
        # own, two sources 136 on pages 1 and 3, seed 11242, step 364)
        win.pick_connector = lambda cands: next(
            ((sh, c) for sh, c in cands if sh is want[0] and c.id == want[1].id), None)
        try:
            v.run(C.InsertCmd, lib.get("symbol", WN.ARROWS[1]), {})
            v.input_text(fmt(o))
            if v.cmd is not None:
                v.input_text(C.PAIR_LIST)
            finish()
        finally:
            win.__dict__.pop("pick_connector", None)
        got = [c for c in s.inserts() if c.block == WN.ARROWS[1] and
               G.dist(c.pin_points()[0][1], o) < 1e-6]
        if not got:
            return                      # (not placed there: another pin took it, say)
        # (the source as it is now: it follows its wire's number, 0.18.6, and pairing can
        # renumber that wire)
        # (in capitals, as destinations named after a source in Properties are: a source
        # arrow's name is its wire's number as typed, Cr966, the nightly, seed 202612091)
        now = want[0].entities.get(want[1].id)
        assert now is not None and got[0].attrs.get("TAG") == now.attrs["TAG"].strip().upper(), (
            "a destination paired from the list took %r, not %r (was %r)" % (
                got[0].attrs.get("TAG"), now and now.attrs["TAG"], want[1].attrs["TAG"]))
        BC.CHECKED["arrow paired as chosen"] += 1
        # (0.19.11: linked to that very source arrow, and its cross-reference shows that one
        # whatever the order of the others of its name)
        cur = s.entities[got[0].id]
        linked = WN.linked_source(p, cur)
        assert linked is not None and linked[1] is now, \
            "a destination paired from the list isn't linked to that source arrow"
        pairs = XR.arrow_pairs(p, WN.connectors(p).get(cur.attrs["TAG"].strip().upper(), []))
        assert [oc for _os, oc in pairs.get(id(cur), [])] == [now], \
            "a linked destination is paired with another source"
        BC.CHECKED["linked destination shows its source"] += 1

    def op_source_master():
        # (0.19.11: a destination placed on a wire whose number is locked on its own page (a
        # foreign number) doesn't take its source's wire over: the source's wire keeps a number
        # of its own page, worked out from the source's sheet, and the destination follows)
        from kanzonascad import wirenums as WN
        if not WN.enabled(p) or len(p.sheets) < 2:
            return
        srcs = [(sh, c) for sh in p.sheets for c in sh.inserts()
                if c.block == WN.ARROWS[0] and c.attrs.get("TAG")]
        if not srcs:
            return
        sh, src = rnd.choice(srcs)
        home = [w for w in sh.wires() if w.touches(src.pin_points()[0][1])]
        # (a number typed on the source's page holds: not this; nor one typed on any page, a
        # second source of the same name carrying it from the first's page: the long battery,
        # seed 6903, step 2504, page 9's source 161 on a wire typed 161, page 16's of the same
        # name with it)
        if not home or s is sh or any(w.num_lock and w.num == home[0].num
                                      for x in p.sheets for w in x.wires()):
            return
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        # (a count not numbering's next: 700-899, 70-89 with two digits)
        wd = WN.digits(p)
        foreign = WN.make(p.sheet_number(s), rnd.randint(700, 899) // (10 if wd == 2 else 1),
                          "", wd)
        with p.edit("a wire numbered by hand") as ed:
            ed.add(s, M.Wire([o, (o[0] + 3.0 * k, o[1])], num=foreign, num_lock=True))
        win.pick_connector = lambda cands: next(
            ((x, c) for x, c in cands if c is src), None)
        try:
            v.run(C.InsertCmd, lib.get("symbol", WN.ARROWS[1]), {})
            v.input_text(fmt(o))
            if v.cmd is not None:
                v.input_text(C.PAIR_LIST)
            finish()
        finally:
            win.__dict__.pop("pick_connector", None)
        now = [w for w in sh.wires() if w.touches(src.pin_points()[0][1])]
        if not now or not now[0].num or now[0].num_lock:
            return
        # (never the number typed on the destination's wire, nor a tap of it)
        assert now[0].num != foreign and not (now[0].num.startswith(foreign) and TAP_END.fullmatch(
            now[0].num[len(foreign):])), \
            "a source arrow's wire on page %s took %s, typed on the destination's page" % (
                p.sheet_number(sh), now[0].num)
        # (a wire of its own: a number of its page. A tap is numbered from the wire it taps,
        # 1006-1, 1006-1a, 1006a..., and that wire may be carried from another page by arrows,
        # page 1's 1001 tapped on page 2 is 1001-1 there: the long battery's seed 4793)
        base = TAP_TAIL.sub("", now[0].num)
        # (a wire leaving a terminal, terminal_numbers "suffix": its feeder's number, a dash and
        # the terminal's, numbered from the feeder as a tap is; the feeder a tap itself, 4002-a
        # through terminal 6 is 4002-a-6: the sweep, 0.39, seed 11912, step 1767)
        thru = re.fullmatch(r"(.+?[0-9A-Za-z])-([A-Za-z0-9]+)", now[0].num) \
            if base == now[0].num and WN.split(base, WN.digits(p)) is None else None
        if thru is not None and WN.split(TAP_TAIL.sub("", thru.group(1)), WN.digits(p)):
            base = TAP_TAIL.sub("", thru.group(1))
            BC.CHECKED["a source's wire leaving a terminal: numbered from its feeder"] += 1
        got = WN.split(base, WN.digits(p))
        if got is None and WN.by_io_address(p):
            return                          # (numbered by a PLC point's address, O:3/0)
        if base == now[0].num:
            # (of the first page with a source arrow of its name: a sheet duplicated with its
            # arrows has a second source of one name, and the wires they join are one group,
            # numbered from the first sheet in order; seed 2901, 0.29: page 51's source 29009,
            # a copy of page 29's)
            # (a source on no wire carries nothing: not counted; the sweep, 0.33, seed 7808,
            # step 2463: page 14's source VII16 on no wire, the wire numbered on page vii)
            # (by the source's name now: it follows its wire, renumbered when a Yes to more
            # digits came in this step; the sweep, seed 9906, step 1387: page vi full at the
            # number typed, three digits taken, page 19's source 1901 now 19001)
            name = (sh.entities.get(src.id) or src).attrs.get("TAG")
            first = next(p.sheet_number(x) for x in p.sheets if any(
                c.block == WN.ARROWS[0] and c.attrs.get("TAG") == name and
                any(w.touches(c.pin_points()[0][1]) for w in x.wires())
                for c in x.inserts()))
            why = BC.own_wire_number_wrong(p, sh, now[0], WN.split, first)
            assert why is None, why
        BC.CHECKED["a source's wire keeps its page's number"] += 1

    def op_gauge_label():
        # (0.36.11: Gauge in its label set in the Properties panel for one to three wires, as
        # the owner would: As its layer, Shown or Off; now and then the project's colors or a
        # wire's own color turned on too, so a label of the color alone is seen. Each wire's
        # label then as its choices say, one Undo step)
        from kanzonascad import props_panel as PP
        ws = s.wires()
        if not ws:
            return
        if rnd.random() < 0.3:
            with p.edit("wire colors") as ed:
                ed.project_settings({"wire_color_shown": not p.settings.get("wire_color_shown")})
        want = rnd.choice([None, True, False])
        # (Off on wires that show a label now, where there are some: else it would change
        # nothing on screen and catch nothing; with it put back, seed 11203 picked Off six
        # times on unlabeled wires and passed)
        wirenums.gauge_labels(p, s)
        owned = {i for _t, _m, runs in (getattr(s, "_gauge_owners", None) or (None, []))[1]
                 for run in runs for i in run}
        pool = [w for w in ws if w.id in owned] if want is False else ws
        pick = rnd.sample(pool or ws, min(len(pool or ws), rnd.randint(1, 3)))
        if rnd.random() < 0.3:
            with p.edit("a wire's color in its label") as ed:
                w0 = s.entities[pick[0].id]
                ed.change(s, w0.copy(show_color=not w0.show_color))
        props_fill([w.id for w in pick])
        if "gauge_label" not in win.props_panel.widgets:
            return
        if all(s.entities[w.id].show_gauge == want for w in pick):
            return
        n_undo = len(p.undo_stack)
        props_set("gauge_label", want)
        got = [s.entities[w.id].show_gauge for w in pick]
        assert all(g == want for g in got), "Gauge in its label %r left %r" % (want, got)
        assert len(p.undo_stack) == n_undo + 1, "Gauge in its label: not one step"
        BC.CHECKED["gauge in its label as picked (%s)" % {None: "as its layer", True: "shown",
                                                          False: "off"}[want]] += 1
        BC.gauge_label_choices(p, s)

    def op_num_spot():
        # (0.37.14: wire numbers in line, as AutoCAD Electrical's: the project's Wire numbers
        # placed, a sheet's own, or a wire's own in the Properties panel, as the owner would;
        # then every in-line number centered on an in-line wire of its number, in a gap round
        # it inside the wire's piece, and none for a sheet of numbers above)
        from kanzonascad import model as MM
        what = rnd.random()
        want = rnd.choice([None, "above", "inline"])
        if what < 0.25:
            with p.edit("Project properties") as ed:
                ed.project_settings({"wire_num_spot": want or "above"})
        elif what < 0.5:
            with p.edit("Sheet properties") as ed:
                ed.sheet_meta(s, num_spot=want)
        else:
            ws = [w for w in s.wires() if w.num]
            if not ws:
                return
            w = rnd.choice(ws)
            props_fill([w.id])
            if "num_spot" not in win.props_panel.widgets:
                return
            if s.entities[w.id].num_spot == want:
                return
            got = wirenums.group_of(p, s, s.entities[w.id])
            group = [(sh, x.id) for sh, x in got[1]] if got is not None else [(s, w.id)]
            n_undo = len(p.undo_stack)
            props_set("num_spot", want)
            left = [sh.entities[i].num_spot for sh, i in group if i in sh.entities]
            assert all(x == want for x in left), "Number placed %r left %r" % (want, left)
            assert len(p.undo_stack) == n_undo + 1, "Number placed: not one step"
            BC.CHECKED["Number placed set on every wire of its number"] += 1
        assert p.num_spot(s) in MM.NUM_SPOTS
        BC.inline_numbers(p, s)

    def op_wire_color():
        # (0.18.4: Wire color label on the selected wires: on when any is off, else off;
        # worked out from the wires before)
        ws = s.wires()
        if not ws:
            return
        if rnd.random() < 0.2:
            # (0.22.4: the project's "...and its color" turned on or off: every wire without a
            # choice of its own follows it)
            with p.edit("wire colors") as ed:
                ed.project_settings({"wire_color_shown": not p.settings.get("wire_color_shown")})
        pick = rnd.sample(ws, min(len(ws), rnd.randint(1, 3)))
        dflt = bool(p.settings.get("wire_color_shown"))
        want = any(not (w.show_color if w.show_color is not None else dflt) for w in pick)
        v.set_selection({w.id for w in pick})
        v.run(C.WireColorLabelCmd)
        finish()
        for w in pick:
            got = s.entities.get(w.id)
            if got is not None:
                assert got.show_color == want, "Wire color label left a wire %s" % (
                    "showing" if got.show_color else "hiding")
        BC.CHECKED["wire color label as asked"] += 1
        BC.gauge_label_choices(p, s)

    def op_fp_label_color():
        # (0.18.7: Panel settings, Footprint label color: every footprint's labels take it, or
        # their footprint's color again when it's off; undone with the rest)
        want = rnd.choice(["", "#00ffff", "#ffff00"])
        with p.edit("Footprint label color") as ed:
            ed.project_settings({"fp_label_color": want})
        for sh in p.sheets:
            for e in sh.inserts():
                if e.defn is not None and e.defn.kind == "footprint":
                    assert (e.label_color or "") == want, \
                        "a footprint's labels are %r, the setting %r" % (e.label_color, want)
                    if want and e.label_texts():
                        # (the label's own lines, by text and place: a terminal's number can
                        # read as its tag, seed 9008, and keeps its own color)
                        lines = {(t.text, tuple(round(c, 9) for c in t.pos))
                                 for _k, t in e.label_texts()}
                        got = {w.color for w in e.world_entities() if isinstance(w, M.Text)
                               and (w.text, tuple(round(c, 9) for c in w.pos)) in lines}
                        assert got == {want}, "a footprint's label lines are %r, the setting " \
                            "%r" % (sorted(map(str, got)), want)
                    BC.CHECKED["footprint label color as set"] += 1

    def op_xref_device():
        # (0.19.3: arrows show the device at their wire's other end on a second line, set for
        # the project, a sheet or one arrow, each overriding the one before; worked out here
        # from the three settings, the reference lines counted before and after)
        from kanzonascad import wirenums as WN

        def on(sh, c):
            own = c.attrs.get("XDEV")
            if own in ("1", "0"):
                return own == "1"
            if sh.xref_device is not None:
                return bool(sh.xref_device)
            return bool(p.settings.get("xref_device", True))

        def second_lines():
            n = 0
            for name, ends in WN.connectors(p).items():
                pairs = XR.arrow_pairs(p, ends)
                for sh, c in ends:
                    if c.block not in WN.ARROWS or not on(sh, c):
                        continue
                    pair = pairs.get(id(c), [])
                    if any(XR.far_device(os_, oc) for os_, oc in pair):
                        n += 1
            return n

        def shown():
            return sum(len(XR.live(p, sh)) for sh in p.sheets)
        before, lines = shown(), second_lines()
        level = rnd.choice(["project", "sheet", "arrow"])
        arrows = [c for c in s.inserts() if c.block in WN.ARROWS]
        if level == "arrow" and not arrows:
            level = "sheet"
        with p.edit("Arrows show the far device") as ed:
            if level == "project":
                ed.project_settings({"xref_device": not p.settings.get("xref_device", True)})
            elif level == "sheet":
                ed.sheet_meta(s, xref_device=rnd.choice([None, True, False]))
            else:
                c = rnd.choice(arrows)
                attrs = dict(c.attrs)
                got = rnd.choice([None, "1", "0"])
                if got is None:
                    attrs.pop("XDEV", None)
                else:
                    attrs["XDEV"] = got
                ed.change(s, c.copy(attrs=attrs))
        after = shown()
        assert after - before == second_lines() - lines, (
            "arrows' far-device lines went from %d to %d shown, %d to %d set (%s)" % (
                before, after, lines, second_lines(), level))
        BC.CHECKED["arrow far device as set"] += 1

    def op_dim_units():
        # (0.18.4: Dimension units on the selected dimensions, D, F or a precision typed; new
        # dimensions as the project says, now and then changed; each reads its true length in
        # its format, worked out here from its two points)
        if rnd.random() < 0.2:
            with p.edit("dim units") as ed:
                ed.project_settings({"dim_units": rnd.choice(M.DIM_UNITS)})
        ds = [e for e in s.entities.values() if isinstance(e, M.Dimension)]
        if not ds:
            return
        pick = rnd.sample(ds, min(len(ds), rnd.randint(1, 3)))
        v.set_selection({d.id for d in pick})
        v.run(C.DimUnitsCmd)
        typed = rnd.choice(["D", "F", "1/8", "1/16", "1/32", "1/64"])
        v.input_text(typed)
        finish()
        proj = M.dim_units(p.settings.get("dim_units"))
        want = {"D": "decimal", "F": proj if proj != "decimal" else "1/16"}.get(typed, typed)
        for d in pick:
            got = s.entities.get(d.id)
            if got is None or got.text:
                continue
            a, b = got.p1, got.p2
            u, val = got.direction()
            true = abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1])
            assert got.units == want, "Dimension units %r gave %s, not %s" % (typed, got.units,
                                                                                 want)
            if want == "decimal":
                expect = "%.2f\"" % true
            else:
                den = int(want.split("/")[1])
                n = int(round(true * den))
                w_, r_ = divmod(n, den)
                if r_:
                    import math as _m
                    g = _m.gcd(r_, den)
                    expect = "%s%d/%d\"" % ("%d-" % w_ if w_ else "", r_ // g, den // g)
                else:
                    expect = "%d\"" % w_
            assert got.label() == expect, "a dimension of %r reads %s, not %s" % (
                true, got.label(), expect)
            BC.CHECKED["dimension reads in its units"] += 1

    def op_frame():
        # (0.18.4: border and zones, title block, off and on for the project or a sheet: what
        # is drawn is what the sheet's say, else the project's)
        what = rnd.choice(["show_border", "show_title_block"])
        with p.edit("frame") as ed:
            if rnd.random() < 0.5:
                ed.project_settings({what: rnd.random() < 0.6})
            else:
                ed.sheet_meta(s, **{what: rnd.choice([None, True, False])})
        on = {}
        for k in ("show_border", "show_title_block"):
            own = getattr(s, k)
            on[k] = bool(p.settings.get(k, True)) if own is None else own
        ents = sheetframe.frame_entities(p, s)
        n_b = len(sheetframe.border_entities(s)) if on["show_border"] else 0
        assert (len(ents) > n_b) == (on["show_title_block"] and bool(
            p.title_block.entities)), "the title block %s drawn, the sheet says %s" % (
                "is" if len(ents) > n_b else "isn't", on["show_title_block"])
        assert sum(1 for e in ents if e.layer == sheetframe.FRAME_LAYER) >= (
            1 if on["show_border"] else 0), "the border isn't drawn"
        BC.CHECKED["border and title block as set"] += 1

    texts = ["NOTE", "SEE DETAIL A", "LINE ONE\nLINE TWO", "A LONGER NOTE THAT WRAPS"]
    win.ask_mtext = lambda text="": rnd.choice(texts + [""])
    from kanzonascad import bom, sheetframe, pull

    def op_leader():
        v.run(C.LeaderCmd)
        a = pt()
        pts = [a, (a[0] + rnd.choice([-1, 1]) * 0.75, a[1] + 0.5)]
        if rnd.random() < 0.4:
            pts.append((pts[1][0] + rnd.choice([-0.5, 0.5]), pts[1][1]))
        type_in(v, *[fmt(q) for q in pts])
        if v.cmd is not None:
            v.cmd.enter()
        if v.cmd is not None:
            if rnd.random() < 0.4:
                v.input_text("B")
                if v.cmd is not None:
                    v.input_text(rnd.choice(["", str(rnd.randint(1, 30))]))
            else:
                v.input_text(rnd.choice(texts))
        finish()

    def op_leader_arms():
        # (0.37.8, the owner: "I need to be able to add additional leaders, and I need to be
        # able to wrap and justify the text") as a user does: a leader selected, Add leader,
        # clicks where the new arrows point, Enter; then, half the time, its note's width grip
        # dragged. Worked out here, not from Leader: each new arrow kept as clicked, the rest of
        # it as it was; the note's lines no wider than the width it wraps to, its words in order
        lds = [e for e in s.entities.values() if isinstance(e, M.Leader) and len(e.points) >= 2]
        if not lds:
            op_leader()
            lds = [e for e in s.entities.values()
                   if isinstance(e, M.Leader) and len(e.points) >= 2]
            if not lds:
                return
        e = rnd.choice(lds)
        end = e.points[-1]
        tips = []
        for _i in range(rnd.randint(1, 3)):
            q = (round((end[0] + rnd.choice([-1, 1]) * rnd.uniform(0.5, 2) * s.k()) / 0.125)
                 * 0.125, round((end[1] + rnd.uniform(-2, 2) * s.k()) / 0.125) * 0.125)
            if G.dist(q, end) > 1e-6:
                tips.append(q)
        if not tips:
            return
        v.set_selection({e.id})
        v.run(C.LeaderAddCmd)
        type_in(v, *[fmt(q) for q in tips])
        finish()
        got = s.entities.get(e.id)
        assert got is not None, "Add leader erased the leader"
        typed = [tuple(float(c) for c in fmt(q).split(",")) for q in tips]
        assert got.extra == [list(arm) for arm in e.extra] + [[q] for q in typed], \
            "Add leader: arrows %r, not %r added to %r" % (got.extra, typed, e.extra)
        assert (got.points, got.text, got.balloon, got.height) == \
            (e.points, e.text, e.balloon, e.height), "Add leader changed more than its arrows"
        heads = [q for q in got.parts() if isinstance(q, M.Hatch)]
        for q in typed:
            assert any(G.dist(h.loops[0][0], q) < 1e-9 for h in heads), \
                "no arrowhead at the added arrow's point %r" % (q,)
        BC.CHECKED["Add leader: an arrow at each point clicked, the rest as it was"] += 1
        if not got.wraps() or rnd.random() < 0.3:
            return
        g = got.grips()
        near = BC.leader_note_edge(got)
        to = (near + got.side() * rnd.uniform(0.3, 3) * got.height * 10, g[-1][1])
        v.set_selection({got.id})
        v.run(C.GripCmd, got, len(g) - 1)
        type_in(v, fmt(to))
        finish()
        w = s.entities[got.id]
        u = tuple(float(c) for c in fmt(to).split(","))
        want = max((u[0] - near) * got.side(), got.height)
        assert abs(w.width - want) < 1e-6 * max(1.0, abs(near), s.k()), \
            "a leader's width grip: %r, not %r" % (w.width, want)
        lines = [t for t in w.parts() if isinstance(t, M.Text)]
        for t in lines:
            # (a word longer than the width stands alone on its line)
            assert M.text_width(t.text, w.height, w.style) <= w.width + 1e-9 or " " not in t.text, \
                "a leader's line %r wider than %r" % (t.text, w.width)
        assert " ".join(t.text for t in lines).split() == w.text.split(), \
            "a leader's wrapped words out of order"
        BC.CHECKED["leader note wrapped to the width dragged"] += 1

    def op_mtext():
        v.run(C.MTextCmd)
        a = pt()
        type_in(v, fmt(a))
        if v.cmd is not None:
            if rnd.random() < 0.7:
                v.input_text(fmt((a[0] + rnd.choice([1, 2, 3]), a[1] - 1)))
            else:
                v.cmd.enter()
        finish()

    def op_mtext_box():
        # (0.32.3, the owner: "handles on multi line text, so I can reshape and resize its
        # box") a note's side grip dragged, as a user would: the side goes to the point along
        # the text's baseline (no nearer than its height to the other side), the other side
        # stays, the text, its height, turn and attach as they were; worked out from the grips
        # before, not from MText
        notes = [e for e in s.entities.values() if isinstance(e, M.MText) and e.text.strip()]
        if not notes:
            op_mtext()                      # (one drawn first, through its command)
            notes = [e for e in s.entities.values()
                     if isinstance(e, M.MText) and e.text.strip()]
            if not notes:
                return
        e = rnd.choice(notes)
        side = rnd.choice([1, 2])
        g = e.grips()
        a = math.radians(e.angle)
        along = lambda q: (q[0] - e.pos[0]) * math.cos(a) + (q[1] - e.pos[1]) * math.sin(a)
        left, right = along(g[1]), along(g[2])
        to = (g[side][0] + rnd.uniform(-2, 3) * s.k(), g[side][1] + rnd.uniform(-1, 1) * s.k())
        v.set_selection({e.id})
        v.run(C.GripCmd, e, side)
        type_in(v, fmt(to))
        finish()
        got = s.entities.get(e.id)
        assert got is not None, "a note's side dragged erased it"
        assert (got.text, got.height, got.angle, got.attach) == (e.text, e.height, e.angle,
                                                                 e.attach), \
            "a note's side dragged changed more than its box"
        # (the point as typed, to 12 digits)
        u = along(tuple(float(c) for c in fmt(to).split(",")))
        if side == 1:
            want = (min(u, right - e.height), right)
        else:
            want = (left, max(u, left + e.height))
        now = got.grips()
        # (its sides along the baseline from the old pos: sides' places, to 1e-6 of the sheet)
        tol = 1e-6 * max(1.0, abs(e.pos[0]) + abs(e.pos[1]), s.k())
        assert abs(along(now[1]) - want[0]) < tol and abs(along(now[2]) - want[1]) < tol, \
            "a note's side dragged: sides %s, not %s" % ((along(now[1]), along(now[2])), want)
        assert abs(got.width - (want[1] - want[0])) < tol, (got.width, want)
        BC.CHECKED["multi-line text: a side grip resizes its box"] += 1

    def op_hatch():
        a = pt()
        b = (a[0] + rnd.choice([0.5, 1, 2]), a[1] + rnd.choice([0.5, 1]))
        if rnd.random() < 0.7:
            v.run(C.RectangleCmd)
            # (the second corner typed as a size, as a user would, or as a point with #)
            type_in(v, fmt(a), fmt((b[0] - a[0], b[1] - a[1])) if rnd.random() < 0.5
                    else "#" + fmt(b))
            finish()
        v.run(C.HatchCmd)
        if v.cmd is not None and rnd.random() < 0.6:
            v.input_text(rnd.choice(["SOLID", "ANSI31", "ANSI37", "LINES"]))
        if v.cmd is not None and rnd.random() < 0.2:
            v.input_text("AN")
            if v.cmd is not None:
                v.input_text(rnd.choice(["0", "30", "45", "135"]))
        if v.cmd is not None:
            v.input_text(fmt(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
        finish()

    ace = BC.ace_like_dxf(os.path.join(out, "ace_like.dxf"), devices=24)

    def op_import():
        # the small sample, or a drawing as AutoCAD Electrical writes one (hidden and moved
        # attributes, a frame bigger than the sheet, far from the origin)
        fileio.import_dxf(p, s, sample if rnd.random() < 0.6 else ace, at=pt())

    def op_explode():
        ins = [e for e in s.entities.values() if isinstance(e, M.Insert)]
        if ins:
            v.set_selection({rnd.choice(ins).id})
            v.run(C.ExplodeCmd)
        finish()

    def op_usetb():
        imp = [e for e in s.entities.values() if isinstance(e, M.Insert)
               and e.defn is not None and e.defn.category == "Imported"]
        if not imp:
            return
        # (through the command, as a person does: on a turned sheet it says to turn it
        # upright first)
        v.set_selection({rnd.choice(imp).id})
        v.run(C.UseTitleBlockCmd)
        finish()

    def op_title_block():
        # (0.22.4) Edit title block in a tab of its own: a line drawn there, then Save title
        # block (in the project, one step, back to the drawing) or Close title block and
        # Discard (the project's as it was)
        from unittest import mock
        from PySide6.QtWidgets import QMessageBox
        src, sheet_id = win.doc(), v.sheet_id
        lines = lambda pr: sorted(tuple(map(tuple, (e.p1, e.p2))) for e in
                                  pr.title_block.entities.values() if isinstance(e, M.Line))
        before = lines(p)
        win.acts["edit_tb"].trigger()
        d = win.doc()
        assert d is not src and d.view.sheet() is d.project.title_block, \
            "Edit title block didn't open a tab of its own"
        # (inside the title block's outline, as anyone draws in one: a line far from it made
        # it, and a strip title block, span the sheet, the room left for the drawing a sliver;
        # seed 469's report and I/O sheets)
        bb = None
        for e in d.project.title_block.entities.values():
            bb = G.bbox_union(bb, e.bbox())
        if bb is None or bb[2] - bb[0] < 1.0:
            bb = (0.5, 0.1, 4.5, 1.0)
        a = (round(rnd.uniform(bb[0], bb[2] - 0.6), 3), round(rnd.uniform(bb[1], bb[3]), 3))
        b = (round(a[0] + 0.5, 3), a[1])
        t = d.view
        t.snap_on = t.osnap_on = t.ortho_on = t.polar_on = False
        t.run(C.LineCmd)
        for q in (a, b):
            if t.cmd is not None:
                t.input_text(fmt(q))
        while t.cmd is not None:
            t.cmd.enter()
            if t.cmd is not None:
                t.cancel()
        drawn = lines(d.project) != before
        if rnd.random() < 0.3:
            # (0.22.4: Save as title block: kept in the library by name, the tab still open)
            from kanzonascad import titleblocks as TBL
            name = "Battery %d" % rnd.randint(1, 3)
            with mock.patch.object(win, "ask_title_block_name", return_value=name), \
                    mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                win.acts["save_tb_as"].trigger()
            assert (name, False) in TBL.names(win.library) and win.doc() is d, \
                "Save as title block didn't keep %s in the library" % name
            BC.CHECKED["title block saved in the library"] += 1
        save = rnd.random() < 0.6
        if save:
            win.acts["save_tb"].trigger()
        else:
            with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Discard):
                win.acts["close_tb"].trigger()
        assert win.doc() is src and v.sheet_id == sheet_id and win.tabs.indexOf(d) < 0, \
            "Save or Close title block didn't go back to the drawing"
        if save and drawn:
            assert (a, b) in lines(p) or (b, a) in lines(p), \
                "the line drawn in the title block's tab isn't in the project's"
            BC.CHECKED["title block saved from its tab"] += 1
        elif not save:
            assert lines(p) == before, "a title block closed without saving changed"
            BC.CHECKED["title block closed without saving"] += 1
        if rnd.random() < 0.3:
            # (0.22.4: Title blocks...: a ready-made one or one of the library's put in the
            # project, where it sits; checked against the library's own copy)
            from kanzonascad import titleblocks as TBL
            name = rnd.choice([n for n, _b in TBL.names(win.library)])
            with mock.patch.object(win, "ask_title_block", return_value=name):
                win.acts["title_blocks"].trigger()
            pos, ents, _lays, _blocks = TBL.load(win.library, name, p)
            texts = lambda es: sorted(e.text for e in es if isinstance(e, M.Text))
            assert texts(p.title_block.entities.values()) == texts(ents) and \
                p.settings.get("tb_position") == pos, "Title blocks... didn't put %s in" % name
            BC.CHECKED["title block from the library"] += 1

    fps = sorted(n for n, d in lib.blocks("footprint")[0].items() if d.builtin)

    def op_footprint():
        # a built-in generic footprint, placed as Insert footprint does (0.16: asked which
        # device it is; Enter: the next one with no footprint)
        from kanzonascad import strips, tags
        before = set(s.entities)
        offered = tags.footprint_candidates(p)
        block = lib.get("footprint", rnd.choice(fps))
        # (Dec 1 2026: the owner's footprints got no catalog number when it was set on the
        # project's copy of the block, Block properties, and not on the library's: sometimes
        # the project's copy is given a part number, maker and description first)
        pc = M.project_block(p, block.name, "footprint")
        if rnd.random() < 0.5:
            with p.edit("Block properties") as ed:
                pc = M.ensure_block(ed, p, block)
                ed.block(M.BlockDef.from_dict(dict(
                    pc.to_dict(), catalog="BAT-%d" % rnd.randint(1, 9),
                    manufacturer="Maker %d" % rnd.randint(1, 3), description="Part")))
            pc = M.project_block(p, block.name, "footprint")
        v.run(C.InsertCmd, block, {})
        if v.cmd is not None:
            v.input_text(fmt(pt()))
        if v.cmd is not None and rnd.random() < 0.2:
            v.input_text("N")
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        own = (pc.catalog if pc is not None and pc.catalog else block.catalog).strip()
        if len(new) == 1 and own:
            # the placed copy's catalog number: its block's, or a linked device's other one
            f = new[0]
            got = tags.devices(p).get(f.attrs.get("PARENT") or "")
            dcat = (got[1].attrs.get("CAT") or "").strip() if got is not None and \
                not strips.is_strip_device(got[1]) else ""
            want = dcat if dcat and dcat.upper() != own.upper() else own
            assert (f.attrs.get("CAT") or "").upper() == want.upper(), \
                "a footprint placed with catalog number %r, its block's %r, its device's %r" % (
                    f.attrs.get("CAT"), own, dcat)
            BC.CHECKED["a placed footprint's catalog number: its block's, or its device's "
                       "other one"] += 1
        if offered and len(new) == 1 and new[0].attrs.get("PARENT"):
            # some device's footprint now, with its tag, and the only footprint with it
            f = new[0]
            dev = tags.devices(p).get(f.attrs["PARENT"])
            assert dev is not None, "a footprint linked to no device"
            # (a device with no tag, a copy of a typed one left CR?, 0.30.8: its footprint
            # shows none, TAG "" where the device has no TAG, and two such footprints aren't
            # two of one tag; the long battery, 0.31, seed 5533)
            assert (f.attrs.get("TAG") or "") == (dev[1].attrs.get("TAG") or ""), \
                "a footprint's tag isn't its device's"
            tag = (f.attrs.get("TAG") or "").upper()
            if tag:
                same = [e for sh in p.sheets for e in sh.inserts() if tags.is_footprint(e)
                        and (e.attrs.get("TAG") or "").upper() == tag]
                assert len(same) == 1, "two footprints tagged %s" % tag
                BC.CHECKED["footprint takes a device"] += 1
            else:
                BC.CHECKED["footprint takes a device with no tag yet"] += 1

    def op_prefix_asked():
        # (0.36.10, the owner, Dec 10 2026: an IO Link Master placed with no tag; "Ask once,
        # remember it") a device of a block with no tag prefix placed through Insert: asked
        # once; a prefix typed is kept in the project's copy of the block and tags it (its
        # page's next count), Enter places it with no tag; one step
        import string
        if s.kind == "panel" or s.report:
            return
        name = "Gadget %d" % rnd.randint(1, 3)
        have = p.blocks.get(name)
        base = lib.get("symbol", rnd.choice(["Relay coil", "Pilot light"]))
        d = have or M.BlockDef.from_dict(dict(base.to_dict(), name=name, prefix="",
                                              role="device", category="Generic/Test"))
        asked = not d.prefix
        answer = rnd.choice(["", "".join(rnd.choice(string.ascii_uppercase)
                                         for _ in range(rnd.randint(1, 3)))])
        prompts = []

        def heard(text, *_rest):
            prompts.append(text)
        before, n = set(s.entities), len(p.undo_stack)
        k = s.k()
        bb = s.extents()
        at = (round(((bb[0] if bb is not None else 0.0) - 6.0 * k) / 0.25) * 0.25,
              round((bb[1] if bb is not None else 0.0) / 0.25) * 0.25)
        v.promptChanged.connect(heard)
        try:
            v.run(C.InsertCmd, d, {})
            if v.cmd is not None:
                v.input_text(fmt(at))
            if v.cmd is not None and any("has no tag prefix" in t for t in prompts):
                if answer:
                    v.input_text(answer)
                else:
                    v.cmd.enter()
            finish()
        finally:
            v.promptChanged.disconnect(heard)
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)
               and e.block == name]
        if not new:
            return
        e = new[0]
        said = [t for t in prompts if "has no tag prefix" in t]
        assert bool(said) == asked, "a block with%s a prefix %sasked for one" % (
            "out" if asked else "", "not " if asked else "")
        assert len(p.undo_stack) == n + 1, "a device placed and its prefix kept: not one step"
        pre = p.blocks[name].prefix
        if asked:
            assert pre == answer, "prefix %r typed, the block's is %r" % (answer, pre)
        tag = (e.attrs.get("TAG") or "").strip().upper()
        if pre:
            from kanzonascad import tags as T
            assert tag.startswith(T.prefix_for(p, p.blocks[name])) or not tag, \
                "a device of prefix %s tagged %r" % (pre, tag)
        else:
            assert not tag, "a device of a block with no prefix tagged %r" % tag
        BC.CHECKED["a block with no tag prefix asks once (%s)" % (
            "not asked" if not asked else "typed" if answer else "Enter")] += 1

    def op_tags_auto():
        # (0.36.10, the owner, Dec 10 2026: "tag names need to auto create just like wire
        # numbers", a setting on for new projects) Number tags automatically turned off or on,
        # as Project properties does, in one step: turned on, every page's tags in order
        # (BC.tags_in_order after the step); Undo gives every tag back
        on = not p.settings.get("tags_auto", False)
        before = {(sh.id, e.id): e.attrs.get("TAG") for sh in p.sheets for e in sh.inserts()}
        n = len(p.undo_stack)
        with p.edit("Project properties") as ed:
            ed.project_settings({"tags_auto": on})
        # (turned on, a page's 100th tag asks to switch to more digits: Yes is a step of its
        # own, as after Update numbers; seed 38401, step 826: Three-digit tag counts)
        extra = [e.name for e in p.undo_stack[n + 1:]]
        if extra and on and all(re.fullmatch(r"(Three|Four)-digit tag counts", x)
                                for x in extra):
            BC.CHECKED["Number tags automatically, then the switch to more digits"] += 1
            extra = []
        assert len(p.undo_stack) >= n + 1 and not extra, \
            "Number tags automatically: not one step (%s)" % extra
        BC.CHECKED["Number tags automatically turned %s" % ("on" if on else "off")] += 1
        if rnd.random() < 0.3:
            steps = len(p.undo_stack) - n          # (the digit switch undone first)
            for _i in range(steps):
                win.undo()
            got = {(sh.id, e.id): e.attrs.get("TAG") for sh in p.sheets for e in sh.inserts()}
            assert got == before, "Undo of Number tags automatically didn't give the tags back"
            for _i in range(steps):
                win.redo()

    def op_plc_slot():
        # (0.36.9, the owner, Dec 10 2026: "When I place a plc io card footprint, it needs to
        # prompt me for what slot number it is") a footprint placed for a PLC I/O module (a
        # module drawn first when the project has none) asks its slot: Enter the module's own
        # or else the lowest whole number from 1 no other module has, worked out here; a
        # number typed; N the module as it was; set in the footprint's step, undone with it
        from kanzonascad import tags
        sch = [sh for sh in p.sheets if sh.kind != "panel" and not sh.report]
        panels = [sh for sh in p.sheets if sh.kind == "panel"]
        if not sch or not panels:
            return

        def has_slot(e):
            return e.defn is not None and e.defn.kind == "symbol" and \
                any(a.get("attr") == "SLOT" for a in e.defn.attr_texts)
        linked = {e.attrs.get("PARENT") for sh in p.sheets for e in sh.inserts()
                  if e.defn is not None and e.defn.kind == "footprint"}
        mods = [(sh, e) for sh in sch for e in sh.inserts() if has_slot(e) and
                (e.attrs.get("TAG") or "").strip() and e.attrs.get("DEV") not in linked and
                tags.find_tag(p, e.attrs["TAG"]) is not None and
                tags.find_tag(p, e.attrs["TAG"])[1].id == e.id]
        if not mods:
            sh = rnd.choice(sch)
            bb = sh.extents()
            at = (round(((bb[2] if bb is not None else 0.0) + 10.0 * sh.k()) / 0.25) * 0.25,
                  round((bb[1] if bb is not None else 0.0) / 0.25) * 0.25)
            with p.edit("PLC module") as ed:
                d = M.ensure_block(ed, p, lib.get("symbol", rnd.choice(
                    ["1734-IB8 module", "1734-OB8 module"])))
                e = ed.add(sh, M.Insert(d.name, at, defn=d, attrs=tags.new_attrs(p, sh, d, {})))
            # (as the step left it: automatic tags can renumber it in its page's order; the
            # sweep, 0.36.10, seed 9411, step 553: K106 given, then K103)
            e = sh.entities[e.id]
            if not (e.attrs.get("TAG") or "").strip():
                return
            mods = [(sh, e)]
        ms, m = rnd.choice(mods)
        own = (m.attrs.get("SLOT") or "").strip()
        used = {int(x.attrs["SLOT"]) for sh in p.sheets for x in sh.inserts()
                if x.id != m.id and x.defn is not None and x.defn.kind == "symbol" and
                (x.attrs.get("SLOT") or "").strip().isdigit()}
        lowest = next(n for n in range(1, len(used) + 2) if n not in used)
        answer = rnd.choice(["", "N", str(rnd.randint(0, 9))])
        want = own if answer == "N" else (own or str(lowest)) if not answer else answer
        ps = rnd.choice(panels)
        v.show_sheet(ps.id)
        bb = ps.extents()
        a = (round(((bb[2] if bb is not None else 0.0) + 20.0 * ps.k()) / 0.25) * 0.25,
             round((bb[1] if bb is not None else 0.0) / 0.25) * 0.25)
        before, n, was = set(ps.entities), len(p.undo_stack), m.to_dict()
        v.run(C.InsertCmd, lib.get("footprint",
                                   "1734 POINT I/O module on its base (approximate)"), {})
        prompts = []

        def heard(text, *_rest):
            prompts.append(text)
        v.promptChanged.connect(heard)
        try:
            if v.cmd is not None:
                v.input_text(fmt(a))
            if v.cmd is not None:
                v.input_text(m.attrs["TAG"])
            if v.cmd is not None:
                if answer:
                    v.input_text(answer)
                else:
                    v.cmd.enter()
        finally:
            v.promptChanged.disconnect(heard)
        finish()
        asked = [t for t in prompts if t.startswith("Slot of %s:" % m.attrs["TAG"])]
        new = [e for i, e in ps.entities.items() if i not in before and isinstance(e, M.Insert)]
        assert len(new) == 1 and new[0].attrs.get("PARENT") == m.attrs.get("DEV"), \
            "a footprint placed for %s not linked to it" % m.attrs["TAG"]
        assert asked, "a footprint of PLC module %s placed without asking its slot" % \
            m.attrs["TAG"]
        got = (ms.entities[m.id].attrs.get("SLOT") or "").strip()
        assert got == want, "PLC module %s answered %r (its slot %r, others %s): slot %r, " \
            "not %r" % (m.attrs["TAG"], answer, own, sorted(used), got, want)
        assert len(p.undo_stack) == n + 1, "a footprint and its module's slot not one step"
        BC.CHECKED["a PLC module's footprint asks its slot (%s)" % (
            "Enter" if not answer else "N" if answer == "N" else "typed")] += 1
        if rnd.random() < 0.3:
            win.undo()
            assert ms.entities[m.id].to_dict() == was, "Undo didn't put the module's slot back"
            win.redo()

    def op_fp_before_device():
        # (0.36.9, the owner, Dec 10 2026: fuse blocks FU908 to FU911 placed before their
        # fuses were drawn stayed footprints of their own, without the fuses' ratings; "Yes
        # absolutely" to linking them) a footprint placed as one of its own (N), given a tag no
        # device has, as its window takes it; then a fuse drawn on a schematic sheet with that
        # tag: the footprint is the fuse's, with its rating, in the same step; Undo leaves it
        # its own again
        from kanzonascad import tags
        sch = [sh for sh in p.sheets if sh.kind != "panel" and not sh.report]
        if not sch:
            return
        panels = [sh for sh in p.sheets if sh.kind == "panel"]
        if not panels:
            # (a panel sheet added, as New sheet with its kind Panel)
            ps = p.make_sheet("Panel")
            ps.kind = "panel"
            with p.edit("New sheet") as ed:
                ed.add_sheet(ps)
            panels = [ps]

        def spot(sh):
            # (off on its own, past the right of what the sheet has drawn)
            bb = sh.extents()
            return (round(((bb[2] if bb is not None else 0.0) + 20.0 * sh.k()) / 0.25) * 0.25,
                    round((bb[1] if bb is not None else 0.0) / 0.25) * 0.25)
        ps = rnd.choice(panels)
        v.show_sheet(ps.id)
        a = spot(ps)
        used = {(e.attrs.get("TAG") or "").strip().upper() for sh in p.sheets
                for e in sh.inserts()}
        tag = next((t for t in ("FU9%02d" % n for n in rnd.sample(range(100), 100))
                    if t not in used), None)
        if tag is None:
            return
        from kanzonascad.panelwiring import end_piece, terminal_block
        # (not a terminal block's: it carries its strip's tag, never linked to a device so; nor
        # a strip's end plate or end stop, no device's since 0.39.3: seed 1048, step 774)
        plain = [n for n in fps if not terminal_block(lib.get("footprint", n))
                 and not end_piece(lib.get("footprint", n))]
        before = set(ps.entities)
        v.run(C.InsertCmd, lib.get("footprint", rnd.choice(plain)), {})
        if v.cmd is not None:
            v.input_text(fmt(a))
        if v.cmd is not None:
            v.input_text("N")
        finish()
        new = [e for i, e in ps.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1 or new[0].attrs.get("PARENT"):
            return
        f = new[0]
        with p.edit("Attributes") as ed:
            for sh, e in win.attribute_changes(p, ps, f, dict(f.attrs, TAG=tag), {}):
                ed.change(sh, e)
        assert not ps.entities[f.id].attrs.get("PARENT"), \
            "footprint %s linked to a device though none has its tag" % tag
        sh = rnd.choice(sch)
        fuse = lib.get("symbol", "Fuse")
        rating = rnd.choice(["4A", "10A", ""])
        n = len(p.undo_stack)
        with p.edit("Fuse") as ed:
            d = M.ensure_block(ed, p, fuse)
            dev = ed.add(sh, M.Insert(d.name, spot(sh), defn=d, attrs=tags.new_attrs(
                p, sh, d, dict({"TAG": tag, "TAG_LOCK": "1"}, **(
                    {"RATING": rating} if rating else {})))))
        got = ps.entities[f.id].attrs
        assert got.get("PARENT") == dev.attrs["DEV"], \
            "footprint %s not linked to fuse %s drawn after it" % (tag, tag)
        assert (got.get("RATING") or "") == rating, \
            "footprint %s linked with rating %r, its fuse's %r" % (tag, got.get("RATING"), rating)
        assert len(p.undo_stack) == n + 1, "the link not in the fuse's step"
        BC.CHECKED["a footprint placed first: its device's when one takes its tag"] += 1
        if rnd.random() < 0.3:
            win.undo()
            assert not ps.entities[f.id].attrs.get("PARENT"), \
                "Undo of the fuse left footprint %s linked" % tag
            BC.CHECKED["a footprint placed first: Undo leaves it its own"] += 1

    def op_fp_labels():
        # (0.18.1) a footprint's label as the Footprint label menu and grips change it: a line
        # shown or not (several at once), or one dragged; then what it shows is what it says
        # it shows, a dragged line is where it was put and the others stay; and a linked
        # footprint has its device's ratings
        from kanzonascad import tags
        fs = [e for e in s.inserts() if tags.is_footprint(e) and not v.layer_locked(e.layer)]
        if not fs:
            return
        f = rnd.choice(fs)
        if rnd.random() < 0.6 or not f.label_texts():
            key = rnd.choice(list(M.LABELS) + [""])
            v.set_selection({f.id})
            had = M.label_keys(f.label)
            win.acts["fp_label_" + (key or "none")].trigger()
            now = M.label_keys(s.entities[f.id].label)
            want = [] if not key else ([k for k in had if k != key] if key in had
                                       else had + [key])
            assert now == want, "Footprint label %r: %r became %r, not %r" % (key, had, now,
                                                                             want)
            BC.CHECKED["footprint label lines"] += 1
        else:
            grips = f.text_grips()
            i = rnd.randrange(len(grips))
            q = (grips[i][1][0] + rnd.uniform(-1, 1), grips[i][1][1] + rnd.uniform(-1, 1))
            with p.edit("Grip") as ed:
                ed.change(s, f.with_grip(i + 1, q))
            now = s.entities[f.id].text_grips()
            assert G.dist(now[i][1], q) < 1e-6, "a label line dragged to %r is at %r" % (
                q, now[i][1])
            for j, (n, at) in enumerate(grips):
                if j != i:
                    assert G.dist(dict(now)[n], at) < 1e-6, "dragging one label line moved %s" % n
            BC.CHECKED["footprint label grips"] += 1
        f = s.entities[f.id]
        got = tags.parent_of(p, f)
        if got is not None:
            for k in tags.linked_keys(got[1]):
                assert f.attrs.get(k, "") == got[1].attrs.get(k, ""), \
                    "a linked footprint's %s is %r, its device's %r" % (
                        k, f.attrs.get(k), got[1].attrs.get(k))
            BC.CHECKED["linked footprint ratings"] += 1

    def fp_line_readable(e, kk):
        """Whether a footprint's label line is kept readable, from what is stored: the copy's
        Keep readable for a line turned on it, its block's for one taking its block's angle."""
        if "@" + kk not in e.attr_rot and e.defn.label_rot.get(kk):
            return kk not in e.defn.label_as_set
        return kk not in e.label_as_set

    def fp_label_angles_check(g):
        """Each label line drawn at the angle worked out here from what is stored: turned on
        the copy, else in its block (both from the footprint's own direction, flipped with
        it), else read across or upward as the footprint is turned; kept readable (90 < a <=
        270 drawn 180 less) unless unticked."""
        for k, t in g.label_texts():
            kk = M.label_size_key(k)
            r = g.attr_rot.get("@" + kk)
            if r is None:
                r = g.defn.label_rot.get(kk)
            if r is None:
                a = 90.0 if 45.0 <= g.angle % 180.0 < 135.0 else 0.0
            else:
                a = (g.angle + (-r if g.mirror else r)) % 360.0
                if fp_line_readable(g, kk) and 90.0 + 1e-9 < a <= 270.0 + 1e-9:
                    a -= 180.0
            assert abs((t.angle - a + 180.0) % 360.0 - 180.0) < 1e-6, \
                "label line %s drawn at %r, not %r" % (k, t.angle, a)
            BC.CHECKED["footprint label line height and angle"] += 1

    def op_fp_label_sizes():
        # (0.24.1) a footprint's label lines' text sizes and turns, as a user sets them: sizes
        # in its block (Block properties, Label text sizes: saved to the library and the
        # copies updated), and on a copy (its attributes window: a size, an angle and Keep
        # readable per line; with other footprints selected, the sizes changed go to them).
        # Each line's height and angle are worked out here from what was stored: the copy's
        # size, else the block's, else the project's (tag_h); a line turned on its own at its
        # angle with the footprint, kept readable (90 < a <= 270 drawn 180 less) unless unticked
        # (0.31.1) and its block's angles and Keep readable (Block properties, Label lines):
        # taken by every copy with no angle of its own, a copy's own turn kept
        from unittest import mock
        from PySide6.QtWidgets import QDoubleSpinBox, QCheckBox
        from kanzonascad import library_panel
        from kanzonascad import tags
        fs = [e for e in s.inserts() if tags.is_footprint(e) and not v.layer_locked(e.layer)
              and e.label]
        if not fs:
            return
        f = rnd.choice(fs)
        keys = [M.label_size_key(k) for k in M.label_keys(f.label)]
        real = library_panel.QDialog.exec
        if rnd.random() < 0.35 and lib.get("footprint", M.library_block_name(
                f.block, "footprint")) is not None:
            want = {k: rnd.choice([0.0, 0.05, 0.1, 0.15, 0.2]) for k in rnd.sample(
                keys, rnd.randint(1, len(keys)))}
            turns = {k: (rnd.choice([0.0, 90.0, 90.0, 180.0, 270.0, 45.0]), rnd.random() < 0.7)
                     for k in rnd.sample(keys, rnd.randint(1, len(keys)))}
            # (the copies of its block, each line's angle on its own before)
            mates = {(sh.id, e.id): dict(e.attr_rot) for sh in p.sheets
                     for e in sh.inserts() if e.block == f.block}

            def answer(dlg):
                for k, x in want.items():
                    b = dlg.findChild(QDoubleSpinBox, "label_size_" + k)
                    assert b is not None and b.isEnabled(), "Block properties: no size for " + k
                    b.setValue(x)
                for k, (a, keep) in turns.items():
                    b = dlg.findChild(QDoubleSpinBox, "label_angle_" + k)
                    assert b is not None and b.isEnabled(), "Block properties: no angle for " + k
                    b.setValue(a)
                    dlg.findChild(QCheckBox, "label_readable_" + k).setChecked(keep)
                return QDialog.Accepted
            library_panel.QDialog.exec = answer
            try:
                with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                    new = win.block_properties("footprint", M.library_block_name(
                        f.block, "footprint"))
            finally:
                library_panel.QDialog.exec = real
            if new is None:
                return
            got = p.blocks[f.block].label_sizes
            for k, x in want.items():
                assert got.get(k) == (x or None), "Block properties: %s's size %r, typed %r" % (
                    k, got.get(k), x)
            BC.CHECKED["footprint label sizes in its block"] += 1
            blk = p.blocks[f.block]
            for k, (a, keep) in turns.items():
                assert blk.label_rot.get(k, 0.0) == a, "Block properties: %s's angle %r, " \
                    "typed %r" % (k, blk.label_rot.get(k), a)
                assert (k in blk.label_as_set) == (not keep), "Block properties: %s's Keep " \
                    "readable not kept" % k
            if turns:
                BC.CHECKED["footprint label angles in its block"] += 1
            for sh in p.sheets:
                for e in sh.inserts():
                    if (sh.id, e.id) not in mates:
                        continue
                    assert e.attr_rot == mates[(sh.id, e.id)], "Block properties changed a " \
                        "copy's own angles: %r, was %r" % (e.attr_rot, mates[(sh.id, e.id)])
                    for k, (a, keep) in turns.items():
                        if "@" + k in e.attr_rot:
                            BC.CHECKED["a copy's own label angle kept over its block's"] += 1
                        elif a and e.label_value(k.lower() if k.lower() in M.LABELS else k):
                            BC.CHECKED["copies taking their block's label angle"] += 1
                    fp_label_angles_check(e)
        else:
            f = s.entities[f.id]
            others = [e for e in fs if e.id != f.id][:rnd.randint(0, 2)]
            v.set_selection({f.id} | {o.id for o in others})
            sizes = {k: rnd.choice([0.0, 0.06, 0.12, 0.25]) for k in rnd.sample(
                keys, rnd.randint(0, len(keys)))}
            turn = rnd.choice(keys)
            ang = rnd.choice([0.0, 45.0, 90.0, 180.0, 270.0])
            keep = rnd.random() < 0.6
            before = {o.id: dict(o.label_sizes) for o in others}

            def answer(dlg):
                for k, x in sizes.items():
                    dlg.findChild(QDoubleSpinBox, "label_size_" + k).setValue(x)
                dlg.findChild(QDoubleSpinBox, "label_angle_" + turn).setValue(ang)
                dlg.findChild(QCheckBox, "label_readable_" + turn).setChecked(keep)
                return QDialog.Accepted
            had = dict(f.label_sizes)
            library_panel.QDialog.exec = answer
            try:
                win.edit_attributes(f)
            finally:
                library_panel.QDialog.exec = real
            g = s.entities[f.id]
            want = dict(had)
            for k, x in sizes.items():
                if x:
                    want[k] = x
                else:
                    want.pop(k, None)
            assert g.label_sizes == want, "a copy's sizes %r, typed %r over %r" % (
                g.label_sizes, sizes, had)
            assert fp_line_readable(g, turn) == keep, "Keep readable not kept"
            for o in others:
                ow = dict(before[o.id])
                for k in set(had) | set(want):
                    if had.get(k) != want.get(k):
                        if k in want:
                            ow[k] = want[k]
                        else:
                            ow.pop(k, None)
                assert s.entities[o.id].label_sizes == ow, "the other selected footprint's " \
                    "sizes %r, not %r" % (s.entities[o.id].label_sizes, ow)
                BC.CHECKED["footprint label sizes to the selected"] += 1
            BC.CHECKED["footprint label sizes on a copy"] += 1
        g = s.entities[f.id]
        if not g.label_texts():
            return
        assert g.label_k is not None, "a labeled footprint with no label_k"
        blk = g.defn.label_sizes
        for k, t in g.label_texts():
            kk = M.label_size_key(k)
            size = g.label_sizes.get(kk) or blk.get(kk)
            h = size * g.label_k if size else (g.tag_h or 0.125)
            assert abs(t.height - h) < 1e-9, "label line %s %r tall, not %r" % (k, t.height, h)
        fp_label_angles_check(g)
        shown = [(k, t.text, t.pos, t.height, t.angle) for k, t in g.label_texts()]
        # (saved and opened, the same; undone and redone, the same)
        q = M.Project.from_dict(json.loads(json.dumps(p.to_dict())))
        e2 = q.sheet_by_id(s.id).entities[g.id]
        assert [(k, t.text, t.pos, t.height, t.angle) for k, t in e2.label_texts()] == shown, \
            "a footprint's label lines changed through save and open"
        if p.undo_stack and p.undo_stack[-1].name in ("Attributes", "Update %s" % g.block):
            p.undo()
            p.redo()
            e3 = s.entities.get(g.id)
            assert e3 is not None and [(k, t.text, t.pos, t.height, t.angle)
                                       for k, t in e3.label_texts()] == shown, \
                "a footprint's label lines not the same undone and redone"
            BC.CHECKED["footprint label sizes undone and redone"] += 1

    def props_widget(key):
        """A Properties panel field's widget, found by its name as a test would."""
        from PySide6.QtWidgets import QWidget
        body = win.props_panel.body
        return body.findChild(QWidget, "prop_" + key) if body is not None else None

    def props_fill(ids):
        """The selection set and the Properties panel open and filled with it (as after the
        panel's short wait)."""
        if win.props_dock.isHidden():
            win.properties()
        v.set_selection(set(ids))
        win._props_wait.stop()
        win.props_fill()

    def props_set(key, value):
        """A field of the Properties panel set as a user does: typed and Enter, a number box
        left, a tick clicked, a list item picked."""
        from kanzonascad import props_panel as PP
        w = props_widget(key)
        assert w is not None, "the Properties panel has no %s (it has %s)" % (
            key, sorted(win.props_panel.widgets))
        if isinstance(w, PP._Text):
            w.setText(value)
            w.setModified(True)
            w.editingFinished.emit()
        elif isinstance(w, PP._Number):
            w.setValue(value)
            w.editingFinished.emit()
        elif isinstance(w, PP._Check):
            if w.checkState() != (Qt.Checked if value else Qt.Unchecked):
                w.click()
                assert w.checkState() == (Qt.Checked if value else Qt.Unchecked), \
                    "%s: a click left it %r" % (key, w.checkState())
        else:
            i = next(j for j, d in enumerate(w.datas) if PP._same(d, value))
            w.setCurrentIndex(i)
            w.activated.emit(i)

    def model_value(key, e, sh):
        """A Properties panel field's value read from the object itself (not the panel's
        code): what the field must show, and what setting it must leave."""
        from kanzonascad import missing_fp
        if key == "layer":
            return e.layer
        if key == "color":
            return e.color
        if key == "keep":
            # (0.38.1: what its text does when the sheet's scale changes, its own choice)
            return {None: "auto", True: "print", False: "drawing"}[e.keep]
        if key in ("TAG", "DESC", "MFR", "CAT", "LOC", "EXT"):
            return e.attrs.get(key, "")
        if key.startswith("attr_"):
            return e.attrs.get(key[5:], "")
        if key == "pin_numbers":
            # (0.28: a contact's own, TERM01 and TERM02; none: blank)
            got = [e.attrs.get("TERM01", ""), e.attrs.get("TERM02", "")]
            return "-".join(got) if all(got) else ""
        if key == "nofp":
            return missing_fp.not_needed(e)
        if key == "lock":
            return e.attrs.get("TAG_LOCK") == "1"
        if key.startswith("shown_"):
            return key[6:] not in e.hidden
        if key.startswith("angle_"):
            return round(e.attr_angle(key[6:]), 2) % 360.0
        if key.startswith("dwg_size_") or key.startswith("dwg_label_size_"):
            # (0.38.1: a size of its own on the drawing, the sheet's inches: on paper times
            # its copy's drawing inches per paper inch, label_k, else the sheet's)
            n_ = key[9:] if key.startswith("dwg_size_") else key[15:]
            if key.startswith("dwg_size_") and n_ not in e.shown_names():
                return UNREAD
            own = e.label_sizes.get(M.label_size_key(n_))
            return round(own * (e.label_k or sh.k()), 4) if own else None
        if key == "dwg_height":
            return round(e.height, 4)
        if key == "dash_text_h":
            return round(e.note_height() / sh.k(), 4)
        if key == "dwg_dash_text_h":
            return round(e.note_height(), 4)
        if key.startswith("label_size_"):
            return e.label_sizes.get(key[11:])
        if key.startswith("size_"):
            # (0.36.8: a symbol's tag's or attribute's own size; one it can't show: none)
            return e.label_sizes.get(M.label_size_key(key[5:])) \
                if key[5:] in e.shown_names() else UNREAD
        if key.startswith("label_angle_"):
            return round(e.attr_angle("@" + key[12:]), 2) % 360.0
        if key.startswith("label_readable_"):
            return fp_line_readable(e, key[15:])
        if key == "label_TERMNUM":
            # (a terminal footprint's Terminal number on its tag line, TB1-4: its TERM not
            # hidden; not a label line of that name. The nightly, seed 202612164, step 565:
            # ticked on an end stop, the number shown, read as no label line TERMNUM)
            return "TERM" not in e.hidden
        if key.startswith("label_"):
            return key[6:] in M.label_keys(e.label)
        if key == "gauge":
            return M.gauge_text(e.awg)
        if key == "color_label":
            return e.show_color
        if key == "gauge_label":
            return e.show_gauge
        if key == "num_spot":
            return e.num_spot
        if key == "wire_num":
            return e.num or ""
        if key == "wire_lock":
            return e.num_lock
        if key == "text":
            return e.text
        if key == "height":
            # (on paper, a drawing-sized one too: 0.38.1)
            return round(e.height / sh.k(), 4)
        if key == "length":
            return round(G.dist(e.p1, e.p2), 6)
        if key == "radius":
            return e.radius
        if key in ("x", "y"):
            q = e.center if isinstance(e, M.Circle) else e.pos
            return q[0 if key == "x" else 1]
        if key == "rotation":
            return e.angle
        if key in ("bold", "italic"):
            # (Dec 14 2026: a text's, multi-line text's or leader's note's)
            # (the whole text: a note's words of their own style too, every one of them)
            if getattr(e, "marks", None):
                return all(key[0] in st for st in BC.note_styles(e))
            return key[0] in e.style
        return UNREAD

    def op_text_style():
        # (Dec 14 2026: "Bold and italic for whole texts and notes") texts, notes and leaders
        # made bold or italic through the Properties panel's ticks, as a user does, one or
        # several at once: each holds the style set and keeps its words, one step that undoes
        # and redoes exactly
        styled = [e for e in s.entities.values() if isinstance(e, (M.Text, M.MText, M.Leader))]
        if not styled:
            return
        pick = rnd.sample(styled, min(len(styled), rnd.randint(1, 3)))
        props_fill([e.id for e in pick])
        key = rnd.choice(["bold", "italic"])
        letter = key[0]
        def whole(e):
            # (the whole text: every character, a note's words of their own style too, as the
            # tick shows it; the sweep, 0.40, seed 14003, step 106: a note's every word made
            # italic one by one, its own style plain, showed Italic ticked)
            if getattr(e, "marks", None):
                return all(letter in st for st in BC.note_styles(e))
            return letter in e.style
        want = not all(whole(e) for e in pick)
        before = {e.id: s.entities[e.id].to_dict() for e in pick}
        n_undo = len(p.undo_stack)
        props_set(key, want)
        for e in pick:
            got = s.entities[e.id]
            assert (letter in got.style) == want, "%s: %r after %s set %s" % (
                got.kind, got.style, key, want)
            assert (("i" if letter == "b" else "b") in got.style) == \
                (("i" if letter == "b" else "b") in e.style), "%s changed the other style" % key
            assert got.text == e.text, "%s changed the words" % key
            if isinstance(got, M.MText):
                # (#77: a note with words of their own styles: every word follows, the
                # other style of each kept)
                other = "i" if letter == "b" else "b"
                was, now = BC.note_styles(e), BC.note_styles(got)
                assert all((letter in st) == want for st in now) and \
                    [other in st for st in now] == [other in st for st in was], \
                    "%s set on a note: its words' styles %r" % (key, BC.note_words(got))
        if any(s.entities[e.id].to_dict() != before[e.id] for e in pick):
            assert len(p.undo_stack) == n_undo + 1, "Bold or Italic: not one step"
            p.undo()
            assert {e.id: s.entities[e.id].to_dict() for e in pick} == before, \
                "Bold or Italic undone isn't as before"
            if rnd.random() < 0.7:
                p.redo()
                assert all((letter in s.entities[e.id].style) == want for e in pick), \
                    "Bold or Italic redone isn't as set"
        BC.CHECKED["bold or italic set through Properties"] += 1

    def op_note_words():
        # (the owner's list, #77: "then part of a note") words chosen in a note's edit box on
        # the drawing made bold or italic, by Ctrl+B or Ctrl+I or the B and I over it, as a user
        # does: those characters and only those change, the words stay; one step that undoes
        # and redoes exactly; Esc leaves it as it was
        from PySide6.QtGui import QTextCursor
        from PySide6.QtTest import QTest
        notes = [e for e in s.entities.values() if isinstance(e, M.MText) and
                 e.text.strip() and v.layer_visible(e.layer) and not v.layer_locked(e.layer)]
        if not notes:
            return
        e = rnd.choice(notes)
        a = rnd.randrange(len(e.text))
        z = rnd.randint(a + 1, min(len(e.text), a + 14))
        key = rnd.choice("bi")
        was = BC.note_styles(e)
        # (worked out here: toggled on the chosen characters, off when they all have it; a
        # line's end has no style of its own, the note's)
        on = not all(key in st for st, ch in zip(was[a:z], e.text[a:z]) if ch != "\n")
        want = list(was)
        for i in range(a, z):
            if e.text[i] == "\n":
                continue
            st = set(want[i]) | {key} if on else set(want[i]) - {key}
            want[i] = ("b" if "b" in st else "") + ("i" if "i" in st else "")
        before = e.to_dict()
        n_undo = len(p.undo_stack)
        win.edit_text(e)
        box = v.in_place.box
        c = box.textCursor()
        c.setPosition(a)
        c.setPosition(z, QTextCursor.KeepAnchor)
        box.setTextCursor(c)
        how = rnd.random()
        if how < 0.4:
            QTest.keyClick(box, Qt.Key_B if key == "b" else Qt.Key_I, Qt.ControlModifier)
        else:
            v.in_place.toggle(key)          # (its B or I over the box)
        if rnd.random() < 0.15:
            QTest.keyClick(box, Qt.Key_Escape)
            assert s.entities[e.id].to_dict() == before, "Esc changed the note"
            assert len(p.undo_stack) == n_undo, "Esc made a step"
            BC.CHECKED["note words: Esc leaves it"] += 1
            return
        v.in_place.finish(True)
        got = s.entities[e.id]
        assert got.text == e.text, "the note's words changed: %r to %r" % (e.text, got.text)
        assert BC.note_styles(got) == want, "words %d-%d %s %s: %r, not %r" % (
            a, z, key, "on" if on else "off", BC.note_words(got),
            BC.note_words(e.copy(marks=BC.marks_of(want, e.style))))
        if want == was:
            assert len(p.undo_stack) == n_undo, "nothing changed, but a step"
            return
        assert len(p.undo_stack) == n_undo + 1, "Bold or Italic on words: not one step"
        p.undo()
        assert s.entities[e.id].to_dict() == before, "words' Bold or Italic undone isn't as before"
        if rnd.random() < 0.7:
            p.redo()
            assert BC.note_styles(s.entities[e.id]) == want, "redone isn't as set"
        BC.CHECKED["note words made bold or italic in the edit box"] += 1

    def op_outside():
        # (the owner, Dec 8 2026: an arrow to or from outside the project, "Ethernet from a
        # different cabinet or power coming in from plant power") its Comes from / Goes to
        # typed in the Properties panel: kept as typed; an arrow of a name no other arrow has
        # shows it where its other half's place would be, and Check project doesn't ask for
        # its other half; one Undo puts it back
        from kanzonascad import checks, outside, xrefs
        arrows = [e for e in s.inserts() if e.block in wirenums.ARROWS]
        if not arrows:
            return
        a = rnd.choice(arrows)
        was = a.attrs.get(outside.KEY, "")
        value = rnd.choice(["PLANT POWER MDP-%d CKT %d" % (rnd.randint(1, 9),
                                                            rnd.randint(1, 42)),
                            "CABINET %s SW1 PORT %d" % (rnd.choice("BCD"), rnd.randint(1, 24)),
                            ""])
        if value == was:
            return
        props_fill([a.id])
        n_undo = len(p.undo_stack)
        props_set(outside.KEY, value)
        got = s.entities[a.id]
        assert got.attrs.get(outside.KEY, "") == value, "Comes from / Goes to: %r kept, not " \
            "%r" % (got.attrs.get(outside.KEY), value)
        assert len(p.undo_stack) == n_undo + 1, "Comes from / Goes to: not one step"
        name = (got.attrs.get("TAG") or "").strip().upper()
        alone = not name or not any(
            (e.attrs.get("TAG") or "").strip().upper() == name and e.defn is not None and
            e.defn.wiring == "link" for sh in p.sheets for e in sh.inserts()
            if (sh.id, e.id) != (s.id, a.id))
        if value and alone:
            bb = got.bbox()
            k = 3.0 * s.k()
            # (by the text as drawn, not its middle: a long one turned up a wire running up
            # and down starts past the arrow's tip and is centered far up it; the sweep,
            # 0.39, seed 13010, step 2806)
            near = [t[2] for t in xrefs.shown(p, s)
                    for tb in [xrefs.text_item(t).bbox()]
                    if tb[0] <= bb[2] + k and tb[2] >= bb[0] - k and
                    tb[1] <= bb[3] + k and tb[3] >= bb[1] - k]
            assert any(value in t for t in near), "an arrow going outside doesn't show %r " \
                "(%r beside it)" % (value, near)
            lost = [x for x in checks.run(p, only={"lost_source"}) if x.sheet is s and
                    a.id in x.ids]
            assert not lost, "Check project asks for the other half of an arrow going " \
                "outside: %s" % lost[0].text
            BC.CHECKED["an arrow going outside shows where, and needs no other half"] += 1
        p.undo()
        assert s.entities[a.id].attrs.get(outside.KEY, "") == was, \
            "Undo didn't put Comes from / Goes to back"
        if rnd.random() < 0.5:
            p.redo()

    def op_props_panel():
        # (0.25) the Properties panel as a user works it: objects selected (one, a few of a
        # kind, or of mixed kinds), what it shows checked against the objects themselves
        # (*varies* where they differ), then a field set through its widget by name; every one
        # of them must hold what was set, in one step that undoes and redoes exactly
        from PySide6.QtWidgets import QComboBox, QGroupBox
        from kanzonascad import props_panel as PP
        from kanzonascad import wirenums
        ents = list(s.entities.values())
        if not ents:
            return
        # (now and then an arrow, its name typed: kept, or its wire renumbered; the
        # battery, 0.26, seed 202611263)
        arrows = [e for e in ents if isinstance(e, M.Insert) and e.block in wirenums.ARROWS]
        aim = bool(arrows) and rnd.random() < 0.25
        first = rnd.choice(arrows if aim else ents)
        same = [e for e in ents if PP.kind_of(e) == PP.kind_of(first) and e.id != first.id]
        r = rnd.random()
        if r < 0.5 or not same:
            pick = [first]
        elif r < 0.85:
            pick = [first] + rnd.sample(same, min(len(same), rnd.randint(1, 3)))
        else:
            pick = [first] + rnd.sample(ents, min(len(ents), 2))
            pick = list({e.id: e for e in pick}.values())
        props_fill([e.id for e in pick])
        pick = [s.entities[e.id] for e in pick]
        picked_as_was = {e.id: e for e in pick}
        kinds = {PP.kind_of(e) for e in pick}
        groups = [g.title() for g in win.props_panel.body.findChildren(QGroupBox)]
        if len(kinds) > 1 and not kinds <= {"text", "mtext", "leader"}:
            assert groups == ["General"], "mixed kinds show %s" % groups
            BC.CHECKED["properties: mixed kinds show General"] += 1
        # what it shows, against the objects
        for key, w in win.props_panel.widgets.items():
            vals = [model_value(key, e, s) for e in pick]
            if any(x is UNREAD for x in vals):
                continue
            varies = any(x != vals[0] for x in vals[1:])
            if isinstance(w, PP._Text):
                if varies:
                    assert w.text() == "" and w.placeholderText() == PP.VARIES, \
                        "%s: %r shown for %r" % (key, w.text(), vals)
                elif not w.size:
                    assert w.text() == str(vals[0]), "%s shows %r, not %r" % (
                        key, w.text(), vals[0])
            elif isinstance(w, PP._Check):
                want = Qt.PartiallyChecked if varies else (Qt.Checked if vals[0] else
                                                           Qt.Unchecked)
                assert w.checkState() == want, "%s ticked %r for %r" % (key, w.checkState(),
                                                                        vals)
            elif isinstance(w, QComboBox):
                if varies:
                    assert w.currentText() == PP.VARIES, "%s shows %r for %r" % (
                        key, w.currentText(), vals)
                else:
                    assert PP._same(w.value(), vals[0]), "%s shows %r, not %r" % (
                        key, w.value(), vals[0])
            elif isinstance(w, PP._Number):
                if varies:
                    assert w.text() == PP.VARIES, "%s shows %r for %r" % (key, w.text(), vals)
                else:
                    assert abs(w.value() - vals[0]) < 10 ** -w.decimals(), \
                        "%s shows %r, not %r" % (key, w.value(), vals[0])
            if varies:
                BC.CHECKED["properties: *varies*"] += 1
        BC.CHECKED["properties shown"] += 1
        # a field set
        keys = [k for k, w in win.props_panel.widgets.items() if hasattr(w, "committed")
                and model_value(k, pick[0], s) is not UNREAD]
        if not keys:
            return
        key = "TAG" if aim and "TAG" in keys else rnd.choice(keys)
        w = props_widget(key)
        if isinstance(w, PP._Text) and w.size:
            value = rnd.choice(["", "0.06", "0.15"])
            want = float(value) if value else None
        elif isinstance(w, PP._Text):
            # (a terminal's number: half the time one its strip already holds, which asks, as
            # the owner typed it, kept as typed; asked with no step open, 0.36.9)
            tag = (pick[0].attrs.get("TAG") or "").strip().upper() \
                if isinstance(pick[0], M.Insert) else ""
            held = sorted({(c.attrs.get("TERM") or "").strip() for sh in p.sheets
                           for c in sh.inserts() if c.id != pick[0].id and
                           (c.attrs.get("TAG") or "").strip().upper() == tag and
                           c.defn is not None and c.defn.kind == pick[0].defn.kind} - {""}) \
                if key in ("TERM", "attr_TERM") and tag and isinstance(pick[0], M.Insert) and \
                pick[0].defn is not None else []
            value = {"TAG": rnd.choice(["CR", "cr", "Cr"]) + str(rnd.randint(900, 999)),
                     "attr_TERM": rnd.choice(held) if held and rnd.random() < 0.5 else
                     rnd.choice(["", "5", "12"]),
                     "LOC": rnd.choice(
                         ["", "FIELD", "MCP", "JB-1"]),
                     "gauge": rnd.choice(["", "12", "14", "1/0"]),
                     "wire_num": "9%03d" % rnd.randint(0, 999),
                     "text": "T%d" % rnd.randint(1, 99),
                     # (typed pin numbers: kept as typed; never a pair the program gives,
                     # nor one typed before, so a number twice on a device is the program's)
                     "pin_numbers": rnd.choice(["", "X%dA-X%dB" % ((rnd.randint(100, 10 ** 6),)
                                                                * 2)])}.get(key, rnd.choice(
                         ["", "PUMP", "5", "480V"]))
            if key == "wire_num":
                if len(pick) > 1 or wirenums.others_numbered(p, s, pick[0], value) or \
                        not wirenums.enabled(p):
                    return
            if key == "text" and not value:
                return
            want = M.gauge_text(value) if key == "gauge" else value
            if key == "TAG" and PP.kind_of(pick[0]) == "footprint":
                return                  # (linking a footprint: op_missing_fp)
            names = sorted({c.attrs["TAG"].upper() for sh in p.sheets for c in sh.inserts()
                            if c.block == wirenums.ARROWS[0] and c.attrs.get("TAG")}) \
                if key == "TAG" and aim else []
            if names and rnd.random() < 0.3:
                value = want = rnd.choice(names)        # (another source's: paired with it)
        elif isinstance(w, PP._Number):
            if key in ("x", "y"):
                value = round(model_value(key, pick[0], s) + rnd.choice([-1.0, 0.5, 2.0]), 4)
            elif "angle" in key or key == "rotation":
                value = rnd.choice([0.0, 45.0, 90.0, 180.0, 270.0])
            elif key == "height":
                value = rnd.choice([0.08, 0.125, 0.2])
            else:
                value = rnd.choice([0.25, 1.0, 2.5])
            want = value
        elif isinstance(w, PP._Check):
            # (half ticked, *varies*: a click ticks it on all of them)
            value = w.checkState() == Qt.PartiallyChecked or rnd.random() < 0.5
            want = value
        else:
            choices = [d for d in w.datas if d is not PP.NA and d != PP.OTHER]
            value = rnd.choice(choices)
            want = value
        before = {e.id: e.to_dict() for e in pick}
        n = len(p.undo_stack)
        mark = asked_mark()
        # (a name typed for a source arrow on a numbered wire numbers the wire, as typed on
        # the wire: the owner, Nov 27 2026, "Renumber the wire"; with several selected it is
        # refused, said; a destination arrow linked by hand takes it, no longer linked: never
        # put back silently, the battery, 0.26, seed 202611263)
        renum = wirenums.renumbers(p, s, pick[0], value) if key == "TAG" and \
            len(pick) == 1 else None
        several = key == "TAG" and len(pick) > 1 and any(
            wirenums.renumbers(p, s, e, value) is not None for e in pick)
        asked, told = [], []
        how = rnd.choice([None, "same", "source", "destination"])
        if renum is not None:
            old = (pick[0].attrs.get("TAG") or "").strip().upper()
            link = wirenums.link_to(s, pick[0])
            # (paired by name only while it is that name's one source: another source of the
            # name keeps them; the sweep, 0.33, seed 6806, 209 on two sources, one on no wire)
            alone = not any(c.block == wirenums.ARROWS[0] and c.id != pick[0].id and
                            (c.attrs.get("TAG") or "").strip().upper() == old
                            for sh in p.sheets for c in sh.inserts())
            # (a source with no name pairs no destination by name, unnamed ones included;
            # the sweep, 0.38, seed 11705, step 1322: a source on Roman page i with no name,
            # three unnamed destinations elsewhere expected to take 1916)
            dests = [(sh, c.id) for sh in p.sheets for c in sh.inserts()
                     if c.block == wirenums.ARROWS[1] and (
                         c.attrs.get("FROM") == link or alone and old and
                         not c.attrs.get("FROM") and
                         (c.attrs.get("TAG") or "").strip().upper() == old)]
            others = wirenums.others_numbered(p, s, renum, value) if value.strip() else []
            win.ask_cross_reference = lambda num, where: asked.append(num) or how
        win.statusBar().clearMessage()
        real_info = QMessageBox.information
        QMessageBox.information = staticmethod(lambda *a, **k: told.append(a[2]))
        try:
            props_set(key, value)
        finally:
            QMessageBox.information = real_info
            win.__dict__.pop("ask_cross_reference", None)
        said = win.statusBar().currentMessage()
        if key in ("gauge_label", "color_label", "gauge"):
            BC.gauge_label_choices(p, s)
        if renum is not None:
            # (as the number typed on the wire: asked only when another wire has it; not
            # taken only when that question is cancelled or the wire has no open end for a
            # connector, said in a message, and then nothing changes)
            assert bool(asked) == bool(others), "Properties: %r for a source arrow asked %r" % (
                value, asked)
            if asked and how is None or told:
                assert all(s.entities[e.id].to_dict() == before[e.id] for e in pick) and \
                    len(p.undo_stack) == n, "Properties: %r not taken, but something " \
                    "changed (%r)" % (value, told)
                BC.CHECKED["properties: a source arrow's name not taken, as on its wire"] += 1
                return
            wire = s.entities[renum.id]
            assert (wire.num, wire.num_lock) == (value, True), \
                "Properties: source arrow named %r; its wire is %r (locked %r)" % (
                    value, wire.num, wire.num_lock)
            got = [sh.entities[i].attrs.get("TAG") for sh, i in dests if i in sh.entities]
            # (arrows' names are in capitals, as tags are; its wire's number as typed)
            assert all(t == value.strip().upper() for t in got), \
                "Properties: source arrow named %r; its destinations show %r" % (value, got)
            assert len(p.undo_stack) == n + 1 + yes_since(mark), \
                "Properties: a source arrow's name took %d steps" % (len(p.undo_stack) - n)
            BC.CHECKED["properties: a source arrow's name numbered its wire%s" % (
                " (asked: %s)" % how if asked else "")] += 1
        elif several:
            assert "select it alone" in said, "Properties: %r for several with a source " \
                "arrow: %r said" % (value, said)
            assert all(s.entities[e.id].to_dict() == before[e.id] for e in pick) and \
                len(p.undo_stack) == n, "Properties: %r refused, but something changed" % value
            BC.CHECKED["properties: a source arrow's name with others, refused, said"] += 1
            return
        if key == "TAG" and said.startswith("Tag: numbering names it "):
            # (a name for an arrow that numbering would put back is refused and the step
            # undone, with the reason: never put back silently. A destination arrow given
            # another source's name, its wire also carried on by an arrow of its own name:
            # the two names on one wire, the source arrows follow its number and so would
            # this one; the long battery, 0.31, seed 5512, step 1515. The name it says is the
            # number of the wire at one of the arrows picked, and nothing changed)
            back = said[len("Tag: numbering names it "):].strip()
            assert all(s.entities[e.id].to_dict() == before[e.id] for e in pick) and \
                len(p.undo_stack) == n, "Properties: %r refused, but something changed" % value
            # (or a number numbering would give afresh on the arrow's page: the name typed
            # pairs it with a source on another wire, the two wires made one with two
            # sources, numbered anew; seed 5809, 2202 to IX59 named 2204B)
            # (any connector picked, a Fan in/out marker too: named by numbering as an arrow
            # is, it takes the wire's number back; the sweep, 0.38, seed 11603, step 1193: a
            # destination arrow and a marker on wire 9012 picked, 16012 typed, refused for
            # the marker as 9012)
            mine = any(isinstance(e, M.Insert) and e.defn is not None and
                       e.defn.wiring == "link" and
                       (wirenums.number_at(s, e) or "").upper() == back.upper() for e in pick)
            # (its root: a wire leaving a terminal, terminal_numbers "suffix", is the feeder's
            # number, a dash and the terminal's, 930-B, and a tap's adds -1, a or -a; the
            # short battery, 0.35.3, seed 775, step 932: 933 named 233 refused as 930-B)
            root = re.match(r"[^-a-z]*", back).group(0)
            got = wirenums.split(root, wirenums.digits(p))
            # (a source picked with other arrows takes the name too and pairs them: main's
            # sweep, Dec 9 2026, seed 8811, step 2165: source 2360-1 and destination 9015
            # picked, 2360-1 typed, the destination's wire and the source's numbered anew)
            lone_pick = {e.id for e in pick} if len(pick) == 1 else set()
            fresh = got is not None and \
                got[0] == wirenums.page_of(p.sheet_number(s)) and any(
                    (x.attrs.get("TAG") or "").strip().upper() == value.strip().upper()
                    for sh in p.sheets for x in sh.inserts()
                    if x.block == wirenums.ARROWS[0] and x.id not in lone_pick)
            # (or, numbered by PLC address, the address of a point on the arrow's own wire:
            # the name typed parts it from the wire it was joined to by its old name, whose
            # point named the two, and its own point names it now; the sweep, 0.40, seed
            # 14202, step 1136: destination I:3/6 on the wire of point I:3/1, 1617 typed,
            # refused as I:3/1)
            plc = False
            if not (mine or fresh) and wirenums.by_io_address(p):
                want, gs = io_wanted()
                for e in pick:
                    w = wirenums.numbered_wire(s, e) if isinstance(e, M.Insert) else None
                    k = next((k for k, ws in gs.items() for x, y in ws
                              if w is not None and (x.id, y.id) == (s.id, w.id)), None)
                    addrs = (want.get(k) or (None, None))[0] or ()
                    if any(a.upper() == back.upper() for a in addrs):
                        plc = True
                        BC.CHECKED["properties: an arrow's name refused, its wire's PLC "
                                   "point names it"] += 1
            # (or a tap's number: the arrow on a wire tapped off a numbered wire of its sheet
            # (a tee on it), the name typed pairing it with a source elsewhere; that source's
            # wire joins the tap and numbering names them the tap's number, the wire tapped
            # and a tap's suffix in any of the tap styles; the nightly, Dec 24 2026, seed
            # 202612241, step 2440: destination 203A on a tap of 203a, typed on its wires,
            # 916 typed, refused as 203AA)
            tap = False
            if not (mine or fresh or plc) and any(
                    x.block == wirenums.ARROWS[0] and x.id not in lone_pick and
                    (x.attrs.get("TAG") or "").strip().upper() == value.strip().upper()
                    for sh in p.sheets for x in sh.inserts()):
                for e in pick:
                    w = wirenums.numbered_wire(s, e) if isinstance(e, M.Insert) else None
                    if w is None:
                        continue
                    for x in s.wires():
                        if x.id == w.id or not x.num or not any(
                                G.dist_to_segment(q, a, b) < 1e-9 and
                                G.dist(q, x.points[0]) > 1e-9 and G.dist(q, x.points[-1]) > 1e-9
                                for q in (w.points[0], w.points[-1])
                                for a, b in zip(x.points, x.points[1:])):
                            continue
                        if re.fullmatch(re.escape(x.num.upper()) + r"-?(\d+|[A-Z]+)",
                                        back.upper()):
                            tap = True
                if tap:
                    BC.CHECKED["properties: an arrow's name refused, the tap's number names "
                               "it"] += 1
            assert mine or fresh or plc or tap, "Properties: %r refused as %r, no arrow's " \
                "wire" % (value, back)
            if not mine:
                BC.CHECKED["properties: an arrow's name refused, two wires numbered anew%s" % (
                    " (a tap or terminal's)" if root != back else "")] += 1
            BC.CHECKED["properties: an arrow's name numbering puts back, refused, said"] += 1
            return
        now = [s.entities.get(e.id) for e in pick]
        for old, e in zip(pick, now):
            assert e is not None, "setting %s took an object away" % key
            got = model_value(key, e, s)
            if key in ("x", "y"):
                # (moved by what was changed from the 4 decimals shown: the part finer than
                # that kept, the circuit it is drawn with off the grid by it; seed 5223)
                was = model_value(key, old, s)
                want = value + (was - round(was, 4))
            if key == "wire_lock" and not e.num:
                continue
            if key.startswith(("size_", "dwg_size_")) and got is UNREAD:
                continue                # (a symbol that can't show that line: left alone)
            if key[5:] in tags_mod.NUMBER_ATTRS and key.startswith("attr_") and not value:
                continue                # (left blank: numbered on its strip by itself)
            if isinstance(want, float) and isinstance(got, float):
                ok = abs((got - want + 180.0) % 360.0 - 180.0) < 1e-6 if "angle" in key or \
                    key == "rotation" else abs(got - want) < 1e-6
            elif key == "TAG" and strips_mod.is_terminal(e) and isinstance(want, str) and \
                    re.fullmatch(r"(.*[^\s-].*?)\s*-\s*(\d+)", want.strip()) and \
                    not any((picked_as_was.get(x.id, x).attrs.get("TAG") or "").strip().upper() ==
                            want.strip().upper()
                            for sh in p.sheets for x in sh.inserts()
                            if x.defn is not None and x.defn.kind == "symbol" and
                            x.defn.role in ("device", "parent") and x.defn.prefix):
                # (the devices' tags as they were before it was typed (picked_as_was): a device picked
                # with the terminal takes the tag too, and is no device that had it; the long
                # battery, 0.41, seed 10841, step 588: a fuse, a relay and a terminal, 824-1
                # typed)
                # (a schematic terminal's Tag typed as a strip's tag and number, TB901-1, is
                # that strip's terminal 1 (the owner, Nov 30 2026), its number the strip's
                # lowest free one when another terminal has it; unless a device (a symbol tagged
                # by its own prefix: not an arrow) has that very tag. Worked out from the text: the part after the last dash all digits. A pick
                # of arrows and a terminal, 134-1 typed: 0.36.13's build, seed 857, step 280)
                head, _d, num = want.strip().upper().rpartition("-")
                ok = got == head.strip() and bool((e.attrs.get("TERM") or "").strip())
                if ok:
                    BC.CHECKED["properties: a terminal's tag typed as strip and number%s" % (
                        "" if e.attrs.get("TERM", "").strip() == num.strip() else
                        " (number taken: another)")] += 1
            elif key == "TAG" and M.caps_tagged(e) and isinstance(want, str):
                # (tags are always in capitals, the owner, Dec 10 2026; each object of a
                # mixed pick by its own kind: the sweep, 0.36, seeds 9103, 9106: a device and
                # arrows picked, cr980 typed)
                ok = got == want.upper()
            elif key == "TAG" and isinstance(e, M.Insert) and e.defn is not None and \
                    e.defn.wiring == "link" and isinstance(got, str) and isinstance(want, str):
                # (an arrow's name: kept as typed but for its case, wire numbering naming
                # arrows in capitals; the sweep, 0.36, seeds 9008 and 8808: cr988 typed on a
                # source arrow, CR988 kept)
                ok = got.upper() == want.upper()
            elif key == "attr_CABLE" and isinstance(e, M.Insert) and \
                    e.block == "Fan in/out marker" and BC.marker_jacket(s, e) is not None:
                # (0.39.1: a marker whose line leads into a jacket carries that jacket's cable;
                # its Cable typed renames the cable, its jacket's with it, and left blank can't
                # take it out: the ultra battery, seed 39201 step 28, two such markers' Cable
                # typed blank, WP43915 kept)
                theirs = (BC.marker_jacket(s, e).attrs.get("CABLE") or "").strip().upper()
                typed = str(want).strip().upper()
                ok = got == theirs and (not typed or theirs == typed)
                if ok:
                    BC.CHECKED["properties: a marker's Cable in a jacket: the jacket's%s" % (
                        "" if str(want).strip() else " (left blank)")] += 1
            else:
                ok = got == want
            assert ok, "Properties: %s set to %r on %d object(s); %s holds %r" % (
                key, value, len(pick), PP.kind_name(e), got)
            if key.startswith("dwg_") and got not in (None, UNREAD):
                # (0.38.1: typed on the drawing, the size on paper is it over the sheet's
                # drawing inches per paper inch, its copy's for a symbol's or footprint's line)
                paper = model_value(key[4:], e, s)
                per = (e.label_k or s.k()) if "size_" in key else s.k()
                # (the paper size read back rounded to 4 places, as the panel shows it: off
                # by up to half of 0.0001 times the scale; battery-long, 0.39, seed 10211:
                # 0.25 typed at 1:37 read back 0.0068 on paper, 0.2516)
                assert paper is not None and abs(paper * per - got) < 1e-3 + 5e-5 * per, \
                    "%s set to %r on the drawing: %r on paper (x %g)" % (key, value, paper, per)
                BC.CHECKED["properties: a height typed on the drawing, on paper follows"] += 1
            if key.startswith(("size_", "dwg_size_")) and got is not UNREAD:
                # (0.36.8: drawn at it, worked out from the copy: the size on paper times its
                # sheet units (label_k), else the project's tag height or its block's spot,
                # times its scale; 0.38.1, typed on the drawing: drawn at just that)
                n_ = key.split("size_", 1)[1]
                if n_ == "TAG":
                    t = e.tag_text()
                    hs = [t.height] if t is not None else []
                    plain = (e.tag_h or e.defn.tag_height) * e.scale
                else:
                    hs = [a["height"] * e.scale for nm, _q, _g, a in e.attr_spots()
                          if nm == n_]
                    plain = [a["height"] for a in e.defn.attr_texts if a["attr"] == n_]
                    plain = plain[0] * e.scale if plain else None
                    if plain is not None and e.paper_attrs() and e.label_k:
                        # (paper-sized, as its tag: its block's size times the sheet's units,
                        # Insert.attr_spots; the sweep, 0.38, seed 10607, step 2455: 0.07 at
                        # 1:8 drawn 0.56)
                        plain *= e.label_k
                must = (want if key.startswith("dwg_") else want * e.label_k) if want else plain
                assert not want or e.label_k, "a symbol's own size without its sheet units"
                for h in hs:
                    assert must is not None and abs(h - must) < 1e-9, \
                        "%s's %s drawn %r high, not %r (size %r)" % (
                            e.attrs.get("TAG"), n_, h, must, want)
                    BC.CHECKED["properties: a symbol's text at its own size, or as before"] += 1
        for e in pick:
            if key == "TAG" and isinstance(e, M.Insert) and e.block in wirenums.ARROWS:
                BC.CHECKED["properties: a %s renamed" % (
                    "linked destination arrow" if e.attrs.get("FROM") else e.block.lower())] += 1
        if any(s.entities[e.id].to_dict() != before[e.id] for e in pick):
            # (and one more for each Yes to more digits it asked: their own steps)
            assert len(p.undo_stack) == n + 1 + yes_since(mark), \
                "Properties: %s took %d steps" % (key, len(p.undo_stack) - n)
            after = {e.id: s.entities[e.id].to_dict() for e in pick}
            if len(p.undo_stack) == n + 1:
                p.undo()
                assert {e.id: s.entities[e.id].to_dict() for e in pick} == before, \
                    "Properties: %s undone isn't as before" % key
                p.redo()
                assert {e.id: s.entities[e.id].to_dict() for e in pick} == after, \
                    "Properties: %s redone isn't as after" % key
                BC.CHECKED["properties: one step, undone and redone"] += 1
            # (the panel shows it, filled again after the change)
            win._props_wait.stop()
            win.props_fill()
            if len(pick) == 1 and isinstance(props_widget(key), PP._Text) and \
                    not props_widget(key).size:
                assert props_widget(key).text() == str(model_value(key, s.entities[pick[0].id],
                                                                   s)), \
                    "the panel shows %r after the change" % props_widget(key).text()
        BC.CHECKED["properties: a field set"] += 1
        if key in ("bold", "italic"):
            BC.CHECKED["properties: bold or italic set"] += 1
        BC.missing_right(win, p)

    def op_missing_fp():
        # (0.25) devices without a footprint, as a user changes what the check reads: a
        # sheet's type and location (Sheet properties), a device's No footprint needed (its
        # attributes window, or the Properties panel) or Location (the panel), a footprint
        # given a device's tag (linked) or another (unlinked) in the panel, a footprint
        # placed for a device; then the devices listed, counted and marked are those worked
        # out from the rules (battery_checks.missing_footprints)
        from unittest import mock
        from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit
        from kanzonascad import dialogs, library_panel
        from kanzonascad import tags
        r = rnd.random()
        devs = [e for e in s.inserts() if tags.is_device(e)]
        fps_here = [e for e in s.inserts() if tags.is_footprint(e)]

        def no_fp_of(e):
            # (ticked on it, else as its symbol says unless unticked on it: 0.31.1)
            return e.attrs.get("NO_FP", "1" if e.defn.no_fp else "") == "1"
        name = M.library_block_name(devs[0].block, "symbol") if devs else None
        if r < 0.08 and devs and lib.get("symbol", name) is not None:
            # (0.31.1) the symbol ticked No footprint needed in the library (Block properties,
            # the drawing's copies updated): its devices without a choice of their own follow
            on = not p.blocks[devs[0].block].no_fp
            # (by sheet and id: a sheet copied keeps its objects' ids)
            own = {(sh.id, e.id): e.attrs.get("NO_FP") for sh in p.sheets
                   for e in sh.inserts() if e.block == devs[0].block}
            real = library_panel.QDialog.exec

            def answer(dlg):
                dlg.findChild(QCheckBox, "block_no_footprint").setChecked(on)
                return QDialog.Accepted
            library_panel.QDialog.exec = answer
            try:
                with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                    new = win.block_properties("symbol", name)
            finally:
                library_panel.QDialog.exec = real
            if new is None:
                return
            assert new.no_fp == on and lib.get("symbol", name).no_fp == on, \
                "Block properties: No footprint needed not kept"
            # (the drawing offered the update is the one Block properties works for: another
            # window's, its own copies stay as they were)
            doc = win._drawing_doc()
            here = doc is not None and doc.project is p
            if not here:
                on = not on
                BC.CHECKED["No footprint needed in the library, another drawing updated"] += 1
            for sh in p.sheets:
                for e in sh.inserts():
                    if (sh.id, e.id) in own:
                        assert e.attrs.get("NO_FP") == own[(sh.id, e.id)], "a device's own " \
                            "No footprint needed changed with its symbol's"
                        if own[(sh.id, e.id)] is None:
                            assert no_fp_of(e) == on, \
                                "%s (%s) not following its symbol's No footprint needed " \
                                "%r: its block's %r, the project's %r" % (
                                    e.attrs.get("TAG"), e.block, on, e.defn.no_fp,
                                    p.blocks[e.block].no_fp)
                            BC.CHECKED["devices following their symbol's No footprint " \
                                       "needed"] += 1
        elif r < 0.25:
            kind = rnd.choice(["panel", "schematic", s.kind])
            loc = rnd.choice(["", "MCP", "JB-1", "FIELD", s.location])
            real = dialogs.QDialog.exec

            def answer(dlg):
                k = dlg.findChild(QComboBox, "kind")
                k.setCurrentIndex(k.findData(kind))
                dlg.findChild(QLineEdit, "location").setText(loc)
                return QDialog.Accepted
            # (0.32: several sheets picked in the Sheets panel, the shown one among them, are
            # all changed; a location they differ in shows *varies*, and left blank each
            # keeps its own)
            picked = win.picked_sheets(v)
            locs = {sh.id: sh.location for sh in picked}
            keep = len(set(locs.values())) > 1 and not loc
            dialogs.QDialog.exec = answer
            try:
                win.sheet_properties()
            finally:
                dialogs.QDialog.exec = real
            for sh in picked:
                want = (kind, locs[sh.id] if keep else loc)
                assert (sh.kind, sh.location) == want, "Sheet properties: %r, not %r (%d sheets)" \
                    % ((sh.kind, sh.location), want, len(picked))
            if len(picked) > 1:
                BC.CHECKED["Sheet properties of several sheets"] += 1
        elif r < 0.45 and devs:
            d = rnd.choice(devs)
            on = rnd.random() < 0.5
            real = library_panel.QDialog.exec

            def answer(dlg):
                dlg.findChild(QCheckBox, "no_footprint").setChecked(on)
                return QDialog.Accepted
            library_panel.QDialog.exec = answer
            try:
                win.edit_attributes(d)
            finally:
                library_panel.QDialog.exec = real
            assert no_fp_of(s.entities[d.id]) == on, "No footprint needed"
        elif r < 0.65 and devs:
            pick = rnd.sample(devs, min(len(devs), rnd.randint(1, 3)))
            props_fill([e.id for e in pick])
            if rnd.random() < 0.5:
                # (half ticked, *varies*: a click ticks it on all of them)
                on = props_widget("nofp").checkState() == Qt.PartiallyChecked or \
                    rnd.random() < 0.5
                props_set("nofp", on)
                assert all(no_fp_of(s.entities[e.id]) == on for e in pick), \
                    "No footprint needed set %r in the Properties panel: %r" % (on, [
                        s.entities[e.id].attrs.get("NO_FP") for e in pick])
            else:
                loc = rnd.choice(["", "FIELD", "JB-1", "MCP"])
                props_set("LOC", loc)
                assert all(s.entities[e.id].attrs.get("LOC", "") == loc for e in pick), \
                    "Location set %r in the Properties panel: %r" % (loc, [
                        s.entities[e.id].attrs.get("LOC") for e in pick])
        elif r < 0.85 and fps_here:
            f = rnd.choice(fps_here)
            alld = [e for sh in p.sheets for e in sh.inserts() if tags.is_device(e)
                    and e.attrs.get("TAG")]
            props_fill([f.id])
            if alld and rnd.random() < 0.7:
                d = rnd.choice(alld)
                # (linked to a device of that tag as it was, by its id: a footprint given a
                # tag draws the bill of materials again, whose pages coming in can renumber the
                # device's page and its tag with it, seed 6804, step 221; several devices can
                # have the tag, a strip's terminals, any of them, seeds 7105 and 7106)
                had = {e.attrs.get("DEV") for e in alld if e.attrs.get("DEV") and
                       e.attrs["TAG"].strip().upper() == d.attrs["TAG"].strip().upper()}
                props_set("TAG", d.attrs["TAG"])
                assert s.entities[f.id].attrs.get("PARENT") in had, \
                    "a footprint given %s's tag isn't linked to it" % d.attrs["TAG"]
            else:
                props_set("TAG", "ZZ%d" % rnd.randint(1, 99))
                assert not s.entities[f.id].attrs.get("PARENT"), "a footprint given a tag " \
                    "no device has is still linked"
        else:
            op_footprint()
        BC.missing_right(win, p)

    def op_location():
        # as Sheet properties and a device's Location do: the sheet's location, or a device's
        # own (LOC), set or cleared
        with p.edit("Location") as ed:
            if rnd.random() < 0.3 or not s.location:
                ed.sheet_meta(s, location=rnd.choice(["MCP", "MCP", "MCP", "", "PNL-2"]))
            else:
                ins = [e for e in s.entities.values() if isinstance(e, M.Insert)
                       and e.defn is not None and e.defn.kind == "symbol"]
                if ins:
                    e = rnd.choice(ins)
                    attrs = dict(e.attrs)
                    loc = rnd.choice(["FIELD", "JB-1", ""])
                    if loc:
                        attrs["LOC"] = loc
                    else:
                        attrs.pop("LOC", None)
                    ed.change(s, e.copy(attrs=attrs))

    def op_cable():
        # as Cables between locations' OK does: a run's cable, type, marking and a color
        rs = pull.runs(p)[0]
        if not rs:
            return
        r = rnd.choice(rs)
        c = pull.cable(p, r["key"])
        c.update(tag="W%d" % rnd.randint(100, 120), type=rnd.choice(["4C #14 TC", ""]),
                 marking=rnd.choice(list(pull.MARKINGS)))
        c["colors"][rnd.choice(r["conductors"])["num"]] = rnd.choice(["RED", "WHT/BLK", ""])
        new = dict(p.settings.get("cables") or {})
        new[r["key"]] = pull.clean_cable(c)
        with p.edit("Cables between locations") as ed:
            ed.project_settings({"cables": new})

    def op_attr_vis():
        # as Show or hide attributes does: on a few blocks, an attribute they show hidden or
        # shown again, in one step
        ins = [e for e in s.entities.values() if isinstance(e, M.Insert) and e.shown_names()]
        if not ins:
            return
        pick = rnd.sample(ins, min(len(ins), rnd.randint(1, 4)))
        name = rnd.choice(pick[0].shown_names())
        hide = rnd.random() < 0.6
        with p.edit("Show or hide attributes") as ed:
            for e in pick:
                if name in e.shown_names():
                    h = set(e.hidden)
                    (h.add if hide else h.discard)(name)
                    ed.change(s, e.copy(hidden=sorted(h)))

    def op_fp_device_attr():
        # (the owner, Dec 8 2026: "I added IPA to the VFDs, but I can't make it displayable")
        # an attribute added to a footprinted device's block or to the footprint's own (as
        # Save block brings it in), typed in that one's attributes window, then ticked or
        # unticked under the footprint's Shown on it: the footprint has the value, shown on
        # its label when ticked
        from PySide6.QtWidgets import QDialog, QCheckBox, QLineEdit
        from kanzonascad import library_panel, tags
        pairs = []
        for fs in p.sheets:
            for f in fs.inserts():
                got = tags.parent_of(p, f) if tags.is_footprint(f) else None
                if got is not None and got[1].defn is not None:
                    pairs.append((fs, f, got[0], got[1]))
        if not pairs:
            return
        fs, f, ds, dev = rnd.choice(pairs)
        # (on the device's block, or the footprint's own: the owner's IPA was on the drive's
        # footprint block, shown only at its spot at the block's size)
        own = rnd.random() < 0.5
        name = "BATOWN" if own else "BATIPA"
        holder = f if own else dev
        if name not in [a["attr"] for a in holder.defn.attr_texts]:
            d = M.BlockDef.from_dict(holder.defn.to_dict())
            d.attr_texts = list(d.attr_texts) + [{"attr": name, "pos": (0.0, -0.4),
                                                  "height": 0.08}]
            with p.edit("Save block") as ed:
                ed.block(d)
        typed = rnd.choice(["13.2", "25A", ""])
        tick = rnd.random() < 0.6
        real = library_panel.QDialog.exec
        try:
            hs = fs if own else ds
            v.show_sheet(hs.id)

            def type_it(dlg):
                dlg.findChild(QLineEdit, "attr_" + name).setText(typed)
                return QDialog.Accepted
            library_panel.QDialog.exec = type_it
            win.edit_attributes(hs.entities[holder.id])
            v.show_sheet(fs.id)

            def tick_it(dlg):
                box = dlg.findChild(QCheckBox, "label_" + name)
                if typed:
                    assert box is not None, "%s typed on %s: not offered on its footprint" % (
                        name, dev.attrs.get("TAG"))
                if box is not None:
                    box.setChecked(tick)
                return QDialog.Accepted
            library_panel.QDialog.exec = tick_it
            win.edit_attributes(fs.entities[f.id])
        finally:
            library_panel.QDialog.exec = real
            v.show_sheet(s.id)
        f2, d2 = fs.entities[f.id], ds.entities[dev.id]
        if own:
            assert f2.attrs.get(name, "") == typed, "%s typed %r: the footprint has %r" % (
                name, typed, f2.attrs.get(name))
        else:
            assert f2.attrs.get(name, "") == d2.attrs.get(name, "") == typed, \
                "%s typed %r on %s: the device has %r, its footprint %r" % (
                    name, typed, d2.attrs.get("TAG"), d2.attrs.get(name), f2.attrs.get(name))
        shown = [t.text for k, t in f2.label_texts() if k == name]
        assert shown == ([typed] if typed and tick else []), \
            "%s %r %s on the footprint: it shows %r" % (
                name, typed, "ticked" if tick else "unticked", shown)
        # (shown on its label: not also at its spot)
        spot = [n for n, *_x in f2.attr_spots() if n == name]
        assert not (shown and spot), "%s shown on the label and at its spot too" % name
        BC.CHECKED["an added attribute on a footprint" + (" (its own)" if own else "")] += 1

    def op_fp_joined_line():
        # (the owner, Dec 8 2026: an IP address "first three octets as one attribute, then the
        # address as another but mash them together", typed with "all the footprints" selected)
        # a joined line on a footprint block, both its attributes typed in the Properties
        # panel on all its copies on a sheet selected together, then the line ticked or not on
        # one: shown as the pattern with each copy's own values, its parts not also at their
        # spots
        from PySide6.QtWidgets import QDialog, QCheckBox
        from kanzonascad import library_panel, props_panel
        fps = [(fs, f) for fs in p.sheets for f in fs.inserts()
               if f.defn is not None and f.defn.kind == "footprint"]
        if not fps:
            return
        fs, f = rnd.choice(fps)
        if "BATIP" not in f.defn.label_joins:
            d = M.BlockDef.from_dict(f.defn.to_dict())
            have = [a["attr"] for a in d.attr_texts]
            d.attr_texts = list(d.attr_texts) + [
                {"attr": n, "pos": (0.0, -0.2 * (i + 2)), "height": 0.08}
                for i, n in enumerate(("BATNET", "BATHOST")) if n not in have]
            d.label_joins = dict(d.label_joins, BATIP="{BATNET}.{BATHOST}")
            with p.edit("Block properties") as ed:
                ed.block(d)
        same = [x for x in fs.inserts() if x.defn is not None and x.defn.name == f.defn.name]
        net = rnd.choice(["192.168.10", "10.0.0", ""])
        tick = rnd.random() < 0.6
        real = library_panel.QDialog.exec
        try:
            v.show_sheet(fs.id)
            v.set_selection({x.id for x in same})
            win.props_fill()
            ents = [fs.entities[x.id] for x in same]
            by_key = {fl.key: fl for _t, fls in props_panel.fields_for(win, p, fs, ents)
                      for fl, _v, _x in fls}
            assert "attr_BATNET" in by_key, "BATNET not offered for %d footprints" % len(ents)
            win.props_apply(by_key["attr_BATNET"], net)
            for i, x in enumerate(same):
                with p.edit("host") as ed:
                    cur = fs.entities[x.id]
                    ed.change(fs, cur.copy(attrs=dict(cur.attrs, BATHOST=str(21 + i))))

            def tick_it(dlg):
                box = dlg.findChild(QCheckBox, "label_BATIP")
                assert box is not None, "the joined line BATIP not offered on %s" % (
                    f.attrs.get("TAG"),)
                box.setChecked(tick)
                return QDialog.Accepted
            library_panel.QDialog.exec = tick_it
            win.edit_attributes(fs.entities[f.id])
        finally:
            library_panel.QDialog.exec = real
            v.set_selection(set())
            v.show_sheet(s.id)
        got = [fs.entities[x.id].attrs.get("BATNET", "") for x in same]
        assert got == [net] * len(same), "BATNET typed %r on %d at once: %r" % (
            net, len(same), got)
        f2 = fs.entities[f.id]
        host = f2.attrs.get("BATHOST", "")
        want = "%s.%s" % (net or "?", host) if tick else None
        shown = [t.text for k, t in f2.label_texts() if k == "BATIP"]
        assert shown == ([want] if want else []), "BATIP %s: shows %r, want %r" % (
            "ticked" if tick else "unticked", shown, want)
        spots = {n for n, *_x in f2.attr_spots()}
        assert not (shown and spots & {"BATNET", "BATHOST"}), \
            "BATIP shown, its parts at their spots too: %r" % sorted(spots)
        BC.CHECKED["a joined line on footprints typed on all at once"] += 1

    def op_fp_label_spot():
        # (the owner, Dec 8 2026: "For each label line in block editing, I would like the
        # attributes placed separately so all copies follow") a footprint's label line marker
        # moved in Edit block (or erased, or left), saved, its copies updated or not: on each
        # copy updated, a shown line it hasn't dragged is at the block's new spot, turned,
        # flipped and sized with the copy (worked out here from the copy's place, angle,
        # mirror and scale); with No, no copy's line moved
        from unittest import mock
        names = sorted({e.defn.name for _sh, e in
                        ((sh, e) for sh in p.sheets for e in sh.inserts())
                        if e.defn is not None and e.defn.kind == "footprint" and
                        lib.get("footprint", M.library_block_name(e.defn.name, "footprint"))})
        if not names:
            return
        name = rnd.choice(names)
        shown = M.library_block_name(name, "footprint")
        d = win.edit_block("footprint", shown)
        if d is None:
            return
        bs = d.view.sheet()
        marks = [e for e in bs.entities.values() if e.layer == BE.LAYER_LINES]
        assert any(m.text == "TAG" for m in marks), "no TAG line marker for %s" % shown
        m = rnd.choice(marks)
        key = m.text
        how = rnd.choice(["move", "move", "move", "erase", "keep"])
        with d.project.edit("label line") as ed:
            if how == "move":
                ed.change(bs, m.moved(rnd.choice([-0.5, 0.0, 0.25, 1.0]),
                                      rnd.choice([-0.75, 0.5, 1.5])))
            elif how == "erase":
                ed.remove(bs, m.id)
        ox, oy = d.block_session.offset
        after = bs.entities.get(m.id)
        update = QMessageBox.Yes if rnd.random() < 0.8 else QMessageBox.No
        was = {(sh.id, e.id): {k: t.pos for k, t in e.label_texts()}
               for sh, e in BE.copies(p, name)}
        # (the library's block is the one edited: a save answered No left the project's copy
        # as it was, so the marker left in place keeps the library's spot; the sweep, 0.38,
        # seeds 9891 and 10610)
        old_at = lib.get("footprint", shown).label_at.get(key)
        with mock.patch.object(QMessageBox, "question", return_value=update):
            assert win.save_block(), "Save block failed"
        if how == "move":
            want = (after.pos[0] - ox, after.pos[1] - oy)
        elif how == "erase":
            want = None
        else:
            want = old_at
        got = lib.get("footprint", shown).label_at.get(key)
        assert (got is None) == (want is None) and (want is None or G.dist(got, want) < 1e-9), \
            "%s's %s line saved at %r, its marker at %r" % (shown, key, got, want)
        for sh, e in BE.copies(p, name):
            now = {k: t.pos for k, t in e.label_texts()}
            if update == QMessageBox.No:
                assert now == was.get((sh.id, e.id), now), \
                    "a copy of %s not updated moved its label lines" % shown
                BC.CHECKED["label line spots: copies not updated stay"] += 1
                continue
            line = next((k for k in now if M.label_size_key(k) == key), None)
            if want is None or line is None or "@" + key in e.attr_at:
                continue
            x, y = want[0] * e.scale, want[1] * e.scale
            if e.mirror:
                y = -y
            a = math.radians(e.angle)
            q = (e.pos[0] + x * math.cos(a) - y * math.sin(a),
                 e.pos[1] + x * math.sin(a) + y * math.cos(a))
            assert G.dist(now[line], q) <= 1e-6 * max(1.0, abs(q[0]), abs(q[1])), \
                "%s's %s line at %r on a copy, the block places it at %r" % (
                    shown, key, now[line], q)
            BC.CHECKED["label line spots: every copy follows its block"] += 1

    def op_fp_shown_to_start():
        # (the owner, Dec 8 2026: "so I can specify which attributes are shown by default")
        # a footprint's Shown to start lines ticked at random in Block properties, saved, its
        # copies updated or not and offered the lines or not: the library keeps the lines
        # ticked, in the table's order; the copies show them after Yes to both, keep their own
        # otherwise; a copy then placed shows them (none ticked: the project's New
        # footprints show)
        from unittest import mock
        from PySide6.QtWidgets import QCheckBox, QDialog, QTableWidget
        from kanzonascad import library_panel
        names = sorted(n for n, d in lib.blocks("footprint")[0].items())
        if not names:
            return
        # (mostly one with copies in the project, to offer them the lines)
        placed_names = [n for n in names if BE.copies(p, M.project_block_name(
            p, n, "footprint"))]
        shown = rnd.choice(placed_names if placed_names and rnd.random() < 0.8 else names)
        ticked = []

        def tick(dlg):
            t = dlg.findChild(QTableWidget, "label_sizes")
            for r in range(t.rowCount()):
                k = t.item(r, 0).data(library_panel.Qt.UserRole)
                box = dlg.findChild(QCheckBox, "label_shown_" + k)
                box.setChecked(rnd.random() < 0.3)
                if box.isChecked():
                    ticked.append(k.lower() if k.lower() in M.LABELS else k)
            return QDialog.Accepted
        update = QMessageBox.Yes if rnd.random() < 0.8 else QMessageBox.No
        offer = rnd.choice([QMessageBox.Yes, QMessageBox.No])
        asked = []

        def answer(_parent, _title, text, *a, **k):
            asked.append(text)
            return offer if text.startswith("Show ") else update
        pname = M.project_block_name(p, shown, "footprint")
        had = pname in p.blocks
        was = {(sh.id, e.id): e.label for sh, e in BE.copies(p, pname)} if had else {}
        old = p.blocks[pname].label_show if pname in p.blocks else None
        with mock.patch.object(QDialog, "exec", tick), \
                mock.patch.object(QMessageBox, "question", side_effect=answer):
            new = win.block_properties("footprint", shown)
        if new is None:
            return
        want = ",".join(ticked)
        assert lib.get("footprint", shown).label_show == want, \
            "%s's Shown to start %r, ticked %r" % (shown, lib.get("footprint", shown).label_show,
                                                  want)
        # (a copy placed takes the project's block: the library's when it had none, else the
        # one Update gave it)
        take = not had or (was and update == QMessageBox.Yes)
        offered = [q for q in asked if q.startswith("Show ")]
        if not take:
            assert not offered, "the copies offered lines with no update"
            return
        assert bool(offered) == bool(was and want and want != old), \
            "the copies %s offered %r (was %r)" % ("were" if offered else "weren't", want, old)
        for sh, e in BE.copies(p, pname):
            got = e.label
            if offered and offer == QMessageBox.Yes:
                assert got == want, "a copy of %s shows %r after Yes, not %r" % (shown, got,
                                                                                 want)
                BC.CHECKED["Shown to start: the copies placed take it"] += 1
            elif (sh.id, e.id) in was:
                assert got == was[(sh.id, e.id)], "a copy of %s changed its lines: %r to %r" % (
                    shown, was[(sh.id, e.id)], got)
                BC.CHECKED["Shown to start: the copies keep their own"] += 1
        o = clear_of_drawing(s.k())
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("footprint", shown), {})
        if v.cmd is not None:
            v.input_text(fmt(o))
        finish()
        placed = [e for i, e in s.entities.items() if i not in before and
                  isinstance(e, M.Insert) and e.defn is not None and
                  e.defn.kind == "footprint"]
        if len(placed) == 1:
            exp = want or p.settings.get("footprint_label", "tag")
            assert (placed[0].label or "") == exp, "a copy of %s placed shows %r, not %r" % (
                shown, placed[0].label, exp)
            BC.CHECKED["Shown to start: a copy placed shows it"] += 1

    def op_ratings():
        # (0.17.5) a symbol's attributes window, as a double-click opens it: its ratings typed
        # (a plain number or words), one hidden or shown, one turned; the drawing shows each
        # shown value (a plain number with its unit) at the angle asked, one step
        from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QLineEdit, QCheckBox
        from kanzonascad import library_panel
        ins = [e for e in s.entities.values() if isinstance(e, M.Insert) and e.defn is not None
               and any(a["attr"] in M.RATING_FIELDS for a in e.defn.attr_texts)]
        if not ins:
            return
        e = rnd.choice(ins)
        fields = [a["attr"] for a in e.defn.attr_texts if a["attr"] in M.RATING_FIELDS]
        typed = {f: rnd.choice(["", "5", "460", "7.6", "1/2", "3 PH"]) for f in fields}
        turn = rnd.choice([n for n in e.shown_names() if n != "PINS"])
        ang = rnd.choice([0.0, 90.0, 270.0, 45.0])
        hide = rnd.choice(fields)
        hidden = rnd.random() < 0.3

        def answer(dlg):
            for f, t in typed.items():
                dlg.findChild(QLineEdit, "attr_" + f).setText(t)
            dlg.findChild(QDoubleSpinBox, "angle_" + turn).setValue(ang)
            dlg.findChild(QCheckBox, "show_" + hide).setChecked(not hidden)
            return QDialog.Accepted
        real = library_panel.QDialog.exec
        library_panel.QDialog.exec = answer
        try:
            win.edit_attributes(e)
        finally:
            library_panel.QDialog.exec = real
        got = s.entities[e.id]
        texts = [t for t in got.world_entities() if isinstance(t, M.Text)]
        for f, t in typed.items():
            want = M.attr_display(f, t)
            shown = [x for x in texts if x.text == want]
            if t and f not in got.hidden:
                assert shown, "%s typed %r: not shown on %s" % (f, t, got.block)
                if f == turn:
                    assert any(abs((x.angle - ang + 180.0) % 360.0 - 180.0) < 1e-6
                               for x in shown), "%s turned to %r: drawn at %r" % (
                        f, ang, [x.angle for x in shown])
                    BC.CHECKED["attribute turned"] += 1
            BC.CHECKED["rating shown as typed"] += 1
        assert (hide in got.hidden) == hidden, "%s %s, asked %s" % (
            hide, "hidden" if hide in got.hidden else "shown", "hidden" if hidden else "shown")
        assert abs((got.attr_angle(turn) - ang + 180.0) % 360.0 - 180.0) < 1e-6, \
            "%s's angle %r, asked %r (%s)" % (turn, got.attr_angle(turn), ang, got.block)

    # (0.17.5, the owner's drive with two pins named GND: moved, the wire on one stayed behind)
    two_gnd = M.BlockDef("Battery drive two grounds", "symbol",
                         [M.Polyline([(0.0, -0.75), (1.0, -0.75), (1.0, 0.75), (0.0, 0.75)],
                                     True)],
                         pins=[{"name": "L1", "pos": (0.0, 0.5)},
                               {"name": "GND", "pos": (0.0, -0.5)},
                               {"name": "T1", "pos": (1.0, 0.5)},
                               {"name": "GND", "pos": (1.0, -0.5)}],
                         prefix="VFD", tag_pos=(0.5, 0.9), role="device")

    # (0.32.1: an IO-Link master's two M12 ports, pins 1-4 at a square's corners and 5 in its
    # middle, the same names on both ports, fanned out by clicking a pin)
    m12 = M.BlockDef("Battery IO-Link master", "symbol",
                     [M.Polyline([(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)], True)],
                     pins=[{"name": n, "pos": (cx + dx, 0.5 + dy)} for cx in (0.5, 1.5)
                           for n, (dx, dy) in zip("12345", [(-0.1, 0.1), (0.1, 0.1),
                                                            (0.1, -0.1), (-0.1, -0.1),
                                                            (0.0, 0.0)])],
                     prefix="IOL", tag_pos=(1.0, 1.2), role="device")

    # (0.34.3: a terminal block of several poles, the owner's "Terminal 3 phase w PE": pins in
    # two columns, a pole a row, PE last; a terminal per pole on its strip)
    tb_poles = M.BlockDef("Battery terminal 3 phase w PE", "symbol",
                          [M.Polyline([(-0.3, 0.2), (0.3, 0.2), (0.3, -1.7), (-0.3, -1.7)],
                                      True)],
                          pins=[{"name": n, "pos": (x, -0.5 * k)} for k, pair in enumerate(
                              [("1", "2"), ("3", "4"), ("5", "6"), ("PE1", "PE2")])
                                for n, x in zip(pair, (-0.5, 0.5))],
                          prefix="TB", tag_pos=(0.0, 0.5), role="child",
                          attr_texts=[{"attr": "TERM", "pos": (0.0, 0.3), "height": 0.07}])

    # (0.19.8: a safety relay's column of pins, some of them picked one at a time for a bus)
    relay = M.BlockDef("Battery safety relay", "symbol",
                       [M.Polyline([(0.0, 1.0), (3.0, 1.0), (3.0, 4.5), (0.0, 4.5)], True)],
                       pins=[{"name": n, "pos": (0.0, 4.0 - 0.5 * i)} for i, n in enumerate(
                           ["S11", "S52", "S12", "S21", "S22", "13"])] +
                       [{"name": "A2", "pos": (3.0, 4.0)}],
                       prefix="SR", tag_pos=(1.5, 4.7), role="device")

    def op_bus_pick():
        # Bus, Pick pins: an evenly spaced few of a symbol's column clicked in any order; a
        # wire leaves each of them and none leaves the others (worked out from the pins)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, relay, {})
        v.input_text(fmt((o[0] + 4.0 * k, o[1])))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1:
            return
        e = new[0]
        col = [(n, q) for n, q in e.pin_points() if n != "A2"]
        step = rnd.choice([1, 2])
        start = rnd.randrange(0, len(col) - step)
        chosen = col[start::step][:rnd.randint(2, 4)]
        if len(chosen) < 2:
            return
        clicks = [q for _n, q in chosen]
        rnd.shuffle(clicks)
        far = min(q[0] for _n, q in col) - 2.0 * k
        v.run(C.BusCmd)
        type_in(v, "P", *(fmt(q) for q in clicks))
        type_in(v, "")
        if v.cmd is None or getattr(v.cmd, "step", "") != "path" or len(v.cmd.points) != 1:
            finish()
            return
        type_in(v, fmt((far, v.cmd.points[0][1])))
        finish()
        made = [w for i, w in s.entities.items() if i not in before and isinstance(w, M.Wire)]
        ends = {tuple(q) for w in made for q in (w.points[0], w.points[-1])}
        for n, q in col:
            want = any(G.dist(q, c) <= 1e-9 for c in clicks)
            assert (tuple(q) in ends) == want, "Bus from picked pins: %s %s a wire" % (
                n, "has no" if want else "got")
        BC.CHECKED["bus from picked pins"] += 1

    def op_column_feed():
        # (0.19.11: drops fed down a column, each drawn on from the corner of the one before,
        # as the owner's page 12: with taps numbered apart, each drop but the last has a
        # number of its own, off the run's)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        n = rnd.randint(2, 4)
        x0, x1, top = o[0] + 2.0 * k, o[0] + 4.0 * k, o[1] + (2.0 * n + 1.0) * k
        paths = [[(o[0], top + k), (x0, top + k), (x0, top), (x1, top)]]
        for i in range(1, n):
            y = top - 2.0 * i * k
            paths.append([(x1, y), (x0, y), (x0, y + 2.0 * k)])
        for pts in paths:
            v.run(C.WireCmd)
            type_in(v, *(fmt(q) for q in pts))
            finish()
        if not wirenums.enabled(p) or wirenums.tap_mode(p) == "same":
            return
        made = [w for i, w in s.entities.items() if i not in before and isinstance(w, M.Wire)]
        tol = 1e-6 * max(1.0, k)

        def num_at(q):
            got = {w.num for w in made if w.num and any(G.dist(q, r) <= tol for r in w.points)}
            return got.pop() if len(got) == 1 else None
        drops = [num_at((x1, top - 2.0 * i * k)) for i in range(n)]
        if None in drops or any(w.own_num or w.same_num for w in made):
            return                      # (a drop not drawn as asked: a snap took it elsewhere)
        assert len(set(drops[:-1])) == n - 1 and drops[-1] not in drops[:-1], \
            "a column of drops shares a number: %r" % drops
        BC.CHECKED["column of drops numbered apart"] += 1

    def op_pdb():
        # (0.21: a power distribution block and its outlets: each outlet's wire on phase j
        # takes the block's phase j number with the outlet's letter; worked out from the block
        # and the outlets' numbers, not the numbering)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None or not wirenums.enabled(p):
            return
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Distribution block 3-pole"), {})
        v.input_text(fmt((o[0] + 3.0 * k, o[1] + 6.0 * k)))
        finish()
        pdb = [e for i, e in s.entities.items() if i not in before and
               isinstance(e, M.Insert) and e.defn is not None and e.defn.wiring == "pdb"]
        if len(pdb) != 1 or not pdb[0].attrs.get("TAG"):
            return
        pdb = pdb[0]
        for _n, q in pdb.pin_points():
            v.run(C.WireCmd)
            type_in(v, fmt(q), fmt((q[0] - 2.0 * k, q[1])))
            finish()
        outs = []
        for i in range(rnd.randint(1, 3)):
            got = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", "Distribution block outlet 3-pole"), {})
            v.input_text(fmt((o[0] + (1.0 + 3.0 * i) * k, o[1] + 2.0 * k)))
            if v.cmd is not None:
                v.input_text(pdb.attrs["TAG"])
            finish()
            new = [e for j, e in s.entities.items() if j not in got and isinstance(e, M.Insert)]
            if len(new) == 1:
                outs.append(new[0].id)
                for _n, q in new[0].pin_points():
                    v.run(C.WireCmd)
                    type_in(v, fmt(q), fmt((q[0] + 1.0 * k, q[1])))
                    finish()
        tol = 1e-6 * max(1.0, k)

        def num_at(q):
            got = {w.num for w in s.wires() if w.num and w.touches(q, tol)}
            return got.pop() if len(got) == 1 else None
        pdb = s.entities.get(pdb.id)
        if pdb is None:
            return
        base = {n: num_at(q) for n, q in pdb.pin_points()}
        if None in base.values():
            return
        # (drawn on a wire layer whose cables are named by device, ETHERNET: numbered by the
        # devices' tags, as that layer asks, not by phase; the sweep, 0.36.10, seed 9409, step
        # 2137: PDB1401-4)
        if any(wirenums.tag_named(p, w) for w in s.wires()
               if any(w.touches(q, tol) for _n, q in pdb.pin_points())):
            BC.CHECKED["distribution block on a layer named by device: left out"] += 1
            return
        assert len(set(base.values())) == 3, "a distribution block's phases share a number: %r" \
            % base
        for oid in outs:
            e = s.entities.get(oid)
            if e is None or e.attrs.get("PARENT") != pdb.attrs.get("DEV") or \
                    not (e.attrs.get("OUTLET") or "").isdigit():
                continue
            letter = wirenums.letters(int(e.attrs["OUTLET"]) - 1)
            for n, q in e.pin_points():
                got = num_at(q)
                if got is None:
                    continue
                want = base["L" + n[1:]] + letter
                assert got == want, "outlet %s's %s took %s, not %s" % (
                    e.tag_text().text, n, got, want)
                BC.CHECKED["distribution block outlets numbered by phase"] += 1

    def op_picture():
        # (0.21: a picture or a simple SVG brought in as the owner would, with Import picture
        # or SVG (or dropped): the picture kept in the project, 2" wide on paper, its middle
        # where it was put; the SVG's lines there, as many as it has; then edited, saved and
        # undone with everything else)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        at = (o[0] + 3.0 * k, o[1] + 3.0 * k)
        before = set(s.entities)
        if rnd.random() < 0.5:
            got = win.import_picture(picture_file(out), at)
            new = [e for i, e in s.entities.items() if i not in before]
            assert len(new) == 1 and isinstance(new[0], M.Picture) and got == [new[0].id], \
                "a picture didn't come in as one: %r" % new
            e = new[0]
            assert abs(e.width - 2.0 * k) <= 1e-9 * k and \
                G.dist(e.center(), at) <= 1e-6 * max(1.0, k), \
                "a picture came in %.4g wide at %r, not %.4g at %r" % (e.width, e.center(),
                                                                       2.0 * k, at)
            BC.CHECKED["picture in as put"] += 1
        else:
            got = win.import_picture(svg_file(out), at)
            new = [e for i, e in s.entities.items() if i not in before]
            assert len(new) == SVG_PIECES and sorted(got) == sorted(e.id for e in new), \
                "an SVG brought in %d objects, not %d" % (len(new), SVG_PIECES)
            bb = None
            for e in new:
                bb = G.bbox_union(bb, e.bbox())
            mid = ((bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0)
            assert G.dist(mid, at) <= 1e-6 * max(1.0, k), "an SVG landed at %r, not %r" % (
                mid, at)
            BC.CHECKED["SVG in as lines"] += 1

    def op_assign_part():
        # (0.21: Assign part on a random handful of devices, as the owner would: every one
        # using the part's symbol takes its maker, catalog number and description, keeps its
        # tag, and the project keeps a copy of the part; worked out from the devices before)
        from kanzonascad import partsassign as PA
        from kanzonascad.library import Part
        devs = PA.devices(s, set(s.entities))
        if not devs:
            return
        pick = rnd.sample(devs, min(len(devs), rnd.randint(1, 4)))
        # (a part names its symbol as the library does: a symbol kept as "name (symbol)"
        # beside a footprint of its name is "name", Insert.block_name; 0.25, seed 4902)
        block = rnd.choice(pick).block_name
        # (with torque specs half the time, 0.40: each device takes the part's)
        from kanzonascad import torque as TQ
        specs = [{"pins": rnd.choice(["", "1-4"]), "min": round(rnd.uniform(0.3, 5), 2),
                  "unit": rnd.choice(["Nm", "lbin"])}] if rnd.random() < 0.5 else []
        part = Part(manufacturer=rnd.choice(["Allen-Bradley", "Siemens", "ABB"]),
                    catalog="BAT-%d" % rnd.randint(1, 10 ** 6), description="battery part",
                    symbol=block, torque=TQ.text(specs))
        win.library.save_part(part)
        before = {e.id: dict(e.attrs) for e in pick}
        page = p.sheet_number(s)
        v.set_selection(set(before))
        win.ask_part = lambda parts, brand: (part.id, brand)
        try:
            n = win.assign_part()
        finally:
            win.__dict__.pop("ask_part", None)
        want = [i for i in before if s.entities[i].block_name == block]
        assert n == len(want), "Assign part put the part on %d devices, not %d" % (n, len(want))
        now = p.sheet_number(s)
        if now != page:
            # (a catalog number given draws the bill of materials again, and its pages coming
            # in renumber the sheets after them: a tag of the sheet's page follows it, as
            # every tag does, CRxxxv03 to CRxxxvi03; the long battery, 0.32.3, seed 32305,
            # step 2586; nothing else about it changes)
            for old in before.values():
                m = re.match(r"^(.*)%s(\d+)$" % re.escape(page), old.get("TAG") or "")
                if m and old.get("TAG_LOCK") != "1":
                    old["TAG"] = m.group(1) + now + m.group(2)
            BC.CHECKED["part assigned: tags follow their page renumbered"] += 1
        for i, old in before.items():
            a = s.entities[i].attrs
            if i in want:
                assert (a.get("CAT"), a.get("PART"), a.get("TAG")) == \
                    (part.catalog, part.id, old.get("TAG")), \
                    "Assign part left %s with %r" % (old.get("TAG"), a)
                assert TQ.read(a) == (TQ.read({"TORQUE": part.torque}) if specs else
                                      TQ.read(old)), \
                    "Assign part gave %s the torque specs %s" % (old.get("TAG"), TQ.read(a))
            else:
                assert a == old, "Assign part changed a device of another symbol"
        assert p.settings["parts"][part.id]["catalog"] == part.catalog
        BC.CHECKED["part assigned to the devices of its symbol"] += 1

    def op_arrow_copy():
        # (0.30.8) a source arrow with its wire copied, as the owner copied a rung (Copy, two
        # points), or its wire renumbered at the source (a number typed, or given back to
        # numbering); BC.copies_blank and BC.arrows_follow_sources check what must follow,
        # worked out from the arrows and wires
        from kanzonascad.wires import TOL
        from kanzonascad import wirenums
        srcs = [e for e in s.inserts() if e.block == wirenums.ARROWS[0] and
                not v.layer_locked(e.layer)]
        if not srcs:
            return
        a = rnd.choice(srcs)
        ws = [w for _n, q in a.pin_points() for w in s.query_point(q, TOL)
              if isinstance(w, M.Wire) and w.touches(q, TOL) and not v.layer_locked(w.layer)]
        if not ws:
            return
        if rnd.random() < 0.4 and wirenums.enabled(p):
            num = rnd.choice(["", "%d" % rnd.randint(9000, 9050)])
            with p.edit("Wire number") as ed:
                wirenums.set_number(ed, p, s, s.entities[ws[0].id], num)
            BC.CHECKED["a source's wire renumbered"] += 1
            return
        v.set_selection({a.id, ws[0].id})
        v.run(C.CopyCmd)
        k = s.k()
        q = pt()
        type_in(v, fmt(a.pos), fmt((q[0], q[1] + rnd.choice([-1, 1]) * 0.5 * k)))
        finish()
        BC.CHECKED["a source arrow copied with its wire"] += 1

    def op_strips():
        # (0.27) terminal strips as a user makes and edits them: a Terminal strip and terminals
        # placed on it through Insert (typing the strip's tag when asked which), wires to them;
        # then the Terminal strips window: rows picked and moved, spares added and removed,
        # jumpers added and removed, a number typed, the strip renumbered; OK. What the window
        # showed is what the drawing and the project then hold, in one step that Undo takes
        # back whole and Redo puts back; or the terminal plan shown through its menu command
        from kanzonascad import dialogs, strip_window, strips
        here = [e for e in s.inserts() if strips.is_terminal(e)]
        if len(here) < 3 or rnd.random() < 0.15:
            sd = lib.get("symbol", "Terminal strip")
            td = lib.get("symbol", "Terminal")
            tbs = [e for sh in p.sheets for e in sh.inserts() if strips.is_strip_device(e)
                   and e.attrs.get("TAG")]
            if not tbs or rnd.random() < 0.3:
                v.run(C.InsertCmd, sd, {})
                v.input_text(fmt(pt()))
                finish()
                tbs = [e for sh in p.sheets for e in sh.inserts()
                       if strips.is_strip_device(e) and e.attrs.get("TAG")]
                if not tbs:
                    return
            tb = rnd.choice(tbs)
            for _k in range(rnd.randint(1, 4)):
                before = set(s.entities)
                # (now and then a terminal block of several poles: a terminal per pole)
                block = tb_poles if rnd.random() < 0.2 else td
                v.run(C.InsertCmd, block, {})
                at = pt()
                v.input_text(fmt(at))
                c = v.cmd
                if c is not None and c.pending is not None and c.cands:
                    v.input_text(tb.attrs["TAG"])
                finish()
                new = [e for i, e in s.entities.items() if i not in before and
                       strips.is_terminal(e)]
                if len(new) == 1 and block is tb_poles:
                    kinds.add("terminal block of several poles")
                if len(new) == 1 and rnd.random() < 0.7:
                    # (a wire from one of its pins to somewhere on the rungs)
                    q = dict(new[0].pin_points())[rnd.choice(
                        [pp["name"] for pp in new[0].defn.pins])]
                    v.run(C.WireCmd)
                    v.input_text(fmt(q))
                    v.input_text(fmt((q[0] + rnd.choice([-1, 1]) * rnd.randint(2, 8) * 0.25,
                                      q[1])))
                    finish()
            return
        if rnd.random() < 0.2:
            seen = {}
            real = dialogs.report_dialog
            dialogs.report_dialog = lambda _w, title, h, rows, *a: seen.update(rows=rows)
            try:
                win.acts["terminal_plan"].trigger()
            finally:
                dialogs.report_dialog = real
            assert seen["rows"] == strips.plan_rows(p), "the Terminal plan window's rows"
            BC.CHECKED["terminal plan as worked out"] += 1
            return
        shown = {}
        before = norm(p.to_dict())
        n_before = len(p.undo_stack)

        def answer(dlg):
            t = dlg.table
            for _k in range(rnd.randint(1, 6)):
                n = t.rowCount()
                if not n:
                    break
                dlg.pick(sorted(rnd.sample(range(n), min(n, rnd.randint(1, 3)))))
                b = rnd.choice(["up", "down", "spare", "unspare", "jumper", "unjumper",
                                "renumber", "type"])
                if b == "type":
                    i = rnd.randrange(n)
                    num = "X%d" % rnd.randint(1, 999)
                    if num not in [t.item(j, 0).text() for j in range(n)]:
                        # (the row typed on, wherever it is shown after: one that had no
                        # number goes up to the numbered ones, 0.30)
                        lay = dlg.layout_of(dlg.cur)
                        row = lay.rows[i]
                        t.item(i, 0).setText(num)
                        j = next(k for k, r in enumerate(lay.rows) if r is row)
                        assert t.item(j, 0).text() == num, "a typed number not taken"
                    continue
                if b == "renumber":
                    dlg.start.setValue(rnd.choice([1, 1, 10, 101]))
                if dlg.buttons[b].isEnabled():
                    dlg.buttons[b].click()
            shown["key"] = dlg.found[dlg.cur].key if dlg.cur is not None else None
            shown["nums"] = [t.item(i, 0).text() for i in range(t.rowCount())]
            shown["spare"] = [t.item(i, 6).text() == "spare" for i in range(t.rowCount())]
            shown["jumper"] = [t.item(i, 5).text() for i in range(t.rowCount())]
            lay = dlg.layouts.get(shown["key"])
            shown["places"] = [list(r["places"]) for r in lay.rows] if lay else []
            shown["poles"] = [dict(r["poles"]) for r in lay.rows] if lay else []
            shown["changed"] = bool(dlg.changed())
            return QDialog.Accepted
        real = strip_window.StripEditorDialog.exec
        strip_window.StripEditorDialog.exec = answer
        try:
            win.terminal_strips()
        finally:
            strip_window.StripEditorDialog.exec = real
        if shown.get("key") is None:
            return
        after = norm(p.to_dict())
        assert len(p.undo_stack) == n_before + (1 if shown["changed"] else 0), \
            "Terminal strips: %d steps to undo" % (len(p.undo_stack) - n_before)
        st = next((x for x in strips.find(p, wires=False) if x.key == shown["key"]), None)
        assert st is not None, "the strip edited is gone"
        assert [r.num or "?" for r in st.rows] == shown["nums"], \
            "Terminal strips showed %r, the strip is %r" % (shown["nums"],
                                                            [r.num for r in st.rows])
        assert [r.spare for r in st.rows] == shown["spare"], "spares as shown"
        names = {}
        for r, j in zip(st.rows, shown["jumper"]):
            if j:
                names.setdefault(j, []).append(r.num)
        # (each the terminals it bridges, in any order: a jumper kept merged with one the
        # drawing makes lists the kept one's first, the long battery, 0.38, seed 10912)
        assert sorted(sorted(g) for g in names.values()) == \
            sorted(sorted(g) for g in st.jumpers), \
            "jumpers shown %r, kept %r" % (names, st.jumpers)
        sheets = {sh.id: sh for sh in p.sheets}
        for places, poles, num in zip(shown["places"], shown["poles"], shown["nums"]):
            for sid, eid in places:
                e = sheets[sid].entities.get(eid)
                assert e is not None, "terminal %s gone" % eid
                if eid in poles:
                    # (a pole of a terminal block of several: its number in the block's)
                    got = BC.block_pole_numbers(e, len(BC.block_poles(e)))[poles[eid]]
                    BC.CHECKED["a pole of a terminal block numbered as shown"] += 1
                else:
                    got = e.attrs.get("TERM") or "?"
                assert got == num, "terminal %s numbered %r on the drawing, %r in the window" % (
                    eid, got, num)
        if shown["changed"]:
            p.undo()
            assert norm(p.to_dict()) == before, "Undo of Terminal strips: " + \
                first_difference(before, norm(p.to_dict()))
            p.redo()
            assert norm(p.to_dict()) == after, "Redo of Terminal strips"
            BC.CHECKED["terminal strips edited in one step"] += 1
        if st.jumpers:
            kinds.add("jumper")

    def op_strip_group():
        # (0.31.1) terminals of a strip placed side by side on a panel sheet through Insert, as
        # a user lays out a strip (each typed as its terminal, TB1-4), sometimes with Panel
        # settings' "tag once" turned off or on; battery_checks.strip_groups_right works out
        # from each terminal's drawing which show their number alone and the strip's tag once
        from PySide6.QtWidgets import QCheckBox
        from kanzonascad import dialogs, panelwiring, strips
        from kanzonascad.stripgroups import SETTING
        if s is p.title_block or s.kind != "panel":
            return
        if rnd.random() < 0.15:
            want = not p.settings.get(SETTING, True)
            real = dialogs.QDialog.exec

            def answer(dlg):
                dlg.findChild(QCheckBox, "fp_strip_tag_once").setChecked(want)
                return QDialog.Accepted
            dialogs.QDialog.exec = answer
            try:
                win.project_properties()
            finally:
                dialogs.QDialog.exec = real
            assert bool(p.settings.get(SETTING)) == want, "Panel settings: tag once not kept"
            BC.strip_groups_right(p)
            return
        tbs = [e for sh in p.sheets for e in sh.inserts() if strips.is_strip_device(e)
               and e.attrs.get("TAG")]
        names = [n for n in lib.blocks("footprint")[0]
                 if panelwiring.terminal_block(lib.get("footprint", n)) and
                 lib.get("footprint", n).pins]
        if not tbs or not names:
            return
        tb = rnd.choice(tbs)
        defn = lib.get("footprint", rnd.choice(names))
        bb = defn.entities[0].bbox()
        step = bb[2] - bb[0]
        start = pt()
        n = rnd.randint(2, 5)
        made = []
        for i in range(n):
            before = set(s.entities)
            v.run(C.InsertCmd, defn, {})
            if v.cmd is not None:
                v.input_text(fmt((start[0] + i * step, start[1])))
            c = v.cmd
            if c is not None and c.pending is not None:
                v.input_text("%s-%d" % (tb.attrs["TAG"], rnd.randint(1, 40)))
            finish()
            # (blocks only: on a bill of materials page, a part put down draws its table
            # again there; the battery, 0.32.3, seed 7101)
            made += [e for k, e in s.entities.items() if k not in before and
                     isinstance(e, M.Insert) and panelwiring.terminal_block(e.defn)]
        if len(made) == n and all(e.attrs.get("TERM") and "tag" in M.label_keys(e.label)
                                  for e in made) and p.settings.get(SETTING, True):
            BC.CHECKED["a row of terminals placed, grouped"] += 1
        BC.strip_groups_right(p)

    def op_panel_wiring():
        # (0.28) panel wiring as a user works with it: a sheet made a panel sheet (Sheet
        # properties' Kind); footprints with terminal positions placed for devices through
        # Insert (a terminal block's typed as a strip's terminal, TB1-4); Terminal wire labels
        # turned on or off through its command (one step, Undo and Redo take it back and put
        # it back); or the Device wiring list shown through its menu command, its rows those
        # worked out (battery_checks.panel_wiring_right checks both against the drawing)
        from PySide6.QtWidgets import QComboBox
        from kanzonascad import dialogs, panelwiring, strips
        r = rnd.random()
        if r < 0.2:
            seen = {}
            real = dialogs.report_dialog
            dialogs.report_dialog = lambda _w, title, h, rows, *a: seen.update(rows=rows)
            try:
                win.acts["wiring_list"].trigger()
            finally:
                dialogs.report_dialog = real
            assert seen["rows"] == panelwiring.rows(p), "the Device wiring list window's rows"
            BC.CHECKED["device wiring list as worked out"] += 1
            return
        if s is p.title_block:
            return
        if s.kind != "panel":
            if r < 0.4:
                real = dialogs.QDialog.exec

                def answer(dlg):
                    k = dlg.findChild(QComboBox, "kind")
                    k.setCurrentIndex(k.findData("panel"))
                    return QDialog.Accepted
                dialogs.QDialog.exec = answer
                try:
                    win.sheet_properties()
                finally:
                    dialogs.QDialog.exec = real
                assert s.kind == "panel", "Sheet properties: Kind %r" % s.kind
            return
        # (labels on more often than off: what they show is checked while they are on)
        if r < 0.7 and not (not s.terminal_labels and r < 0.4):
            pinned = [n for n in fps if lib.get("footprint", n).pins]
            tbs = [e for sh in p.sheets for e in sh.inserts() if strips.is_strip_device(e)
                   and e.attrs.get("TAG")]
            target = None
            if tbs and rnd.random() < 0.35:
                pinned = [n for n in pinned if panelwiring.terminal_block(lib.get("footprint",
                                                                                   n))]
            else:
                # (for a device of the drawing, wired or not, its tag typed when asked: one
                # that fits it, a pin named as one of its pins, its contacts' included)
                devs = [e for sh in p.sheets for e in sh.inserts() if tags_mod.is_device(e)
                        and e.defn.wiring != "link" and e.attrs.get("TAG") and
                        not strips.is_strip_device(e)]
                if devs:
                    target = rnd.choice(devs)
                    dev = target.attrs.get("DEV")
                    names = {n for sh in p.sheets for e in sh.inserts()
                             if e is target or (dev and e.attrs.get("PARENT") == dev)
                             for n, _q in e.pin_points()}
                    pinned = [n for n in pinned if names & {q["name"] for q in lib.get(
                        "footprint", n).pins}] or pinned
            defn = lib.get("footprint", rnd.choice(pinned))
            before = set(s.entities)
            v.run(C.InsertCmd, defn, {})
            if v.cmd is not None:
                v.input_text(fmt(pt()))
            typed = None
            c = v.cmd
            if c is not None and c.pending is not None:
                if tbs and panelwiring.terminal_block(defn) and rnd.random() < 0.8:
                    tb = rnd.choice(tbs)
                    typed = (tb, str(rnd.randint(1, 6)))
                    v.input_text("%s-%s" % (tb.attrs["TAG"], typed[1]))
                elif target is not None and rnd.random() < 0.8:
                    v.input_text(target.attrs["TAG"])
            finish()
            new = [e for i, e in s.entities.items() if i not in before and tags_mod.is_footprint(e)]
            if typed is not None:
                # (on a strip of the tag typed: a strip's tag typed and locked is kept by its
                # copies, so two strips can share it, and the tag names either; the long
                # battery, 0.30, seed 5202)
                devs = {e.attrs["DEV"] for e in tbs if e.attrs.get("DEV") and
                        e.attrs["TAG"].strip().upper() == typed[0].attrs["TAG"].strip().upper()}
                assert len(new) == 1 and new[0].attrs.get("PARENT") in devs \
                    and new[0].attrs.get("TERM") == typed[1], \
                    "a terminal block placed as %s-%s: %r" % (
                        typed[0].attrs["TAG"], typed[1], new and new[0].attrs)
                BC.CHECKED["terminal block placed as a strip's terminal"] += 1
            BC.panel_wiring_right(p)
            return
        if s.terminal_labels and rnd.random() < 0.5:
            return
        win._update_ui()
        act = win.acts["terminal_labels"]
        assert act.isEnabled() and act.isChecked() == s.terminal_labels, \
            "Terminal wire labels shows %r for a sheet %s" % (act.isChecked(), s.terminal_labels)
        on = not s.terminal_labels
        n = len(p.undo_stack)
        before = norm(p.to_dict())
        act.trigger()
        assert s.terminal_labels == on and act.isChecked() == on, "Terminal wire labels"
        assert len(p.undo_stack) == n + 1, "Terminal wire labels: %d steps" % (
            len(p.undo_stack) - n)
        if rnd.random() < 0.3:
            after = norm(p.to_dict())
            p.undo()
            assert norm(p.to_dict()) == before, "Undo of Terminal wire labels"
            p.redo()
            assert norm(p.to_dict()) == after, "Redo of Terminal wire labels"
        if on and panelwiring.labels(p, s):
            kinds.add("terminal wire label")
        BC.CHECKED["terminal wire labels turned on or off"] += 1
        BC.panel_wiring_right(p)

    def op_report_sheet():
        # (0.21: a report drawn on sheets of the project, as the owner would: every page in
        # its frame and clear of the title block, and every row's first cell on one of them,
        # worked out from the report itself)
        from kanzonascad import report_sheets as RS
        from kanzonascad.scalefit import outside
        key = rnd.choice(list(RS.kinds()))
        head, rows = RS.table(p, key)
        if len(rows) > 400:
            return                          # (a long report is many pages: kept quick)
        made = win.report_sheet(key)
        assert made and all(m.report == key for m in made), "Report sheet made no sheet"
        # (what the report gives once its sheet is in: a sheet put in before others renumbers
        # them, and their device tags with them; the battery, 0.32.3, seed 7101)
        head, rows = RS.table(p, key)
        texts = set()
        from kanzonascad.scalefit import room
        for m in made:
            if key in ("contents", "bom"):
                # (a contents or bill of materials page keeps what else is drawn on it: its
                # table within the room its frame and title block leave, seed 91220; the bill
                # of materials since 0.32.3, seed 7101): the pieces it drew, by their ids (a copy
                # of one pasted on its page is on its layer too, and stays where it was put,
                # since 0.32.3, seed 32305, step 2614)
                area, _tb = room(p, m)
                k = m.k()
                drew = set(m.report_ids)
                assert drew and drew <= set(m.entities), \
                    "the %s page keeps no ids of what it drew, or ids of what isn't there" % key
                for e in m.entities.values():
                    if e.id in drew:
                        assert e.layer == "REPORT", "the %s table drawn off its layer" % key
                        bb = e.bbox()
                        tol = 1e-6 * max(1.0, *(abs(c) for c in bb))
                        assert area[0] * k - tol <= bb[0] and bb[2] <= area[2] * k + tol and \
                            area[1] * k - tol <= bb[1] and bb[3] <= area[3] * k + tol, \
                            "the %s table drawn past its frame: %r, room %r" % (
                                key, bb, [c * k for c in area])
                BC.CHECKED["%s: its table in its frame" % (
                    "table of contents" if key == "contents" else "bill of materials")] += 1
            else:
                why = outside(p, m)
                assert why is None, "a %s sheet is drawn %s" % (key, why)
            texts |= {e.text.rstrip("\u2026") for e in m.entities.values()
                      if isinstance(e, M.Text)}
        for r in rows:
            first = str(r[0]) if r else ""
            if first:
                assert any(first.startswith(t) and t for t in texts), \
                    "the %s sheets left out %r" % (key, first)
        v.show_sheet(s.id)                  # (back to the sheet the steps are on)
        BC.CHECKED["report sheets hold their report"] += 1

    def op_io_list():
        # (0.21: an I/O list brought in as the owner would, with Import I/O list...: every
        # point of the list written beside its module's terminal, worked out from the module's
        # pins, nothing past its frame)
        from kanzonascad.scalefit import outside
        pts = sorted(rnd.sample(range(8), rnd.randint(1, 8)))
        path = os.path.join(out, "battery-io.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("Slot,Catalog,Point,Tag,Description\n")
            for n in pts:
                f.write("%d,1734-IB8,%d,BAT%d,POINT %d\n" % (rnd.randint(1, 9), n, n, n))
        made = win.import_io_list(path)
        v.show_sheet(s.id)                  # (back to the sheet the steps are on)
        assert made, "Import I/O list made no sheet"
        texts = {}
        for sh in made:
            assert outside(p, sh) is None, "an I/O sheet is drawn past its frame"
            for e in sh.entities.values():
                if isinstance(e, M.Text):
                    texts[e.text] = (sh, e)
        for n in pts:
            got = texts.get("BAT%d  POINT %d" % (n, n))
            assert got is not None, "point %d of the I/O list is missing" % n
            sh, t = got
            mod = next(e for e in sh.inserts() if e.block == "1734-IB8 module")
            pin = dict(mod.pin_points())[str(n)]
            # (0.15" left of it and 0.03" up on paper: in the sheet's scale, the project's for
            # new sheets, which a step can change: seed 43 step 154)
            k = sh.k()
            assert G.dist((t.pos[0] + 0.15 * k, t.pos[1] - 0.03 * k), pin) < 1e-9, \
                "point %d's text isn't beside its terminal" % n
        BC.CHECKED["I/O list points beside their terminals"] += 1

    def io_wanted():
        """({group key: (addresses, locked)} of every wire group on a PLC module's input or
        output point, worked out from the modules' terminal texts, SLOT and ADDRn (and a PLC
        point symbol's ADDR), not from wirenums' own reading of them; addresses None for a
        group on a continued piece (its module's slot: not worked out here), the groups)."""
        gs, _dist = wirenums.groups(p)
        group = {(sh.id, w.id): k for k, members in gs.items() for sh, w in members}
        got = {}
        for sh in p.sheets:
            for e in sh.inserts():
                d = e.defn
                if d is None or d.prefix != "PLC":
                    continue
                pts, vi = {}, {}
                for t in d.entities:
                    # (0.29: Rockwell's point labels, of any case, an analog channel's V or I
                    # terminal too: "IN-0", "In 0", "V in 0+", "IOUT-2"; never a return)
                    m = isinstance(t, M.Text) and re.match(
                        r"(\S+)\s+(?:([VI]) ?)?(IN|OUT)[ -](\d+)\+?$", t.text.strip(), re.I)
                    if m and m.group(1) not in pts:
                        pts[m.group(1)] = (m.group(3)[0].upper(), int(m.group(4)))
                        if m.group(2):
                            vi.setdefault(pts[m.group(1)], {})[m.group(2).upper()] = m.group(1)
                # (0.36.10, the owner: a channel with its V and I terminals both wired, the
                # address and V or I; the page of the module's point in front, 6-O:7/4, with
                # "...with the page in front" on)
                pins_at = dict(e.pin_points())
                wired = {nm for nm, q in pins_at.items() if any(
                    getattr(w, "kind", "") == "wire" and w.touches(q, 1e-6)
                    for w in sh.query_point(q, 1e-6))}
                letter = {pin: v for both in vi.values() if len(both) == 2 and
                          set(both.values()) <= wired for v, pin in both.items()}
                front = "%s-" % p.sheet_number(sh) if \
                    p.settings.get("wire_numbers_io_page", True) else ""
                addr_sym = any(a["attr"] == "ADDR" for a in d.attr_texts)
                for name, q in e.pin_points():
                    if addr_sym:
                        a = (e.attrs.get("ADDR") or "").strip()
                    elif name not in pts:
                        continue
                    elif d.role == "child":
                        a = None
                    else:
                        kind, n = pts[name]
                        slot = (e.attrs.get("SLOT") or "").strip()
                        a = (e.attrs.get("ADDR%d" % n) or "").strip() or (
                            "%s:%s/%d" % (kind, slot, n) if slot else "")
                        if letter.get(name):
                            BC.CHECKED["wire on an analog channel's V or I terminal, its "
                                       "letter"] += 1
                    if a:
                        a = front + a + letter.get(name, "")
                    for w in sh.query_point(q, 1e-6):
                        if getattr(w, "kind", "") == "wire" and w.touches(q, 1e-6):
                            g = group[(sh.id, w.id)]
                            cur = got.setdefault(g, set())
                            if cur is not None:
                                got[g] = None if a is None else cur | ({a} if a else set())
        return {g: (a, any(w.num_lock for _s, w in gs[g])) for g, a in got.items()}, gs

    def io_apart():
        """(0.30.1) Wires on PLC points share an address only when they have no other to
        take: of the groups numbered by one address, all but the first to take it have every
        address of theirs held by other groups (a wire on I:7/2 and I:7/3 beside one on I:7/2
        alone is I:7/3; the battery, seed 30: two wires, each on I:7/2 and another free
        point, both took I:7/2). Worked out from io_wanted(), not wirenums' reading."""
        if not wirenums.enabled(p) or not wirenums.by_io_address(p):
            return
        want, gs = io_wanted()
        holders = {}
        for g, ws in gs.items():
            for n in {w.num for _s, w in ws if w.num}:
                holders.setdefault(n, set()).add(g)
        free, seen = {}, False
        for g, (addrs, locked) in want.items():
            if addrs is None or locked or not addrs:
                continue
            seen = True
            nums = {w.num for _s, w in gs[g]}
            n = next(iter(nums)) if len(nums) == 1 else None
            if n not in addrs or len(holders[n]) < 2:
                continue
            free.setdefault(n, []).append(any(not holders.get(a, set()) - {g} for a in addrs))
        for n, got in free.items():
            assert sum(got) <= 1, "wires on PLC points numbered %s %d times, %d of them " \
                "with an address of their own free" % (n, len(holders[n]), sum(got))
            BC.CHECKED["wires on one PLC address: none had another free"] += 1
        if seen:
            BC.CHECKED["wires on PLC points apart where they can be"] += 1

    def off_terminal_number(g, n, gs):
        """Is n, group g's number, a wire leaving a terminal (terminal_numbers "suffix"): a
        number of numbering's, a tap's ending or not, then a dash and the number of a terminal
        one of g's wires reaches, at a pin or at the terminal's point on a junction? Worked out
        from the drawing (nightly 20261216, seed 202612161, step 2288: 712-X417 off terminal
        X417 on 712's wire, a PLC point's wire, I/O numbering turned off)."""
        feeder, dash, term = n.rpartition("-")
        if not dash or not term or not feeder or \
                wirenums.split(TAP_TAIL.sub("", feeder), wirenums.digits(p)) is None:
            return False
        tol = 1e-6 * max(1.0, s.k())
        for sh, a in gs[g]:
            for e in sh.inserts():
                if (e.attrs.get("TERM") or "").strip() != term or e.defn is None or \
                        not any(t.get("attr") == "TERM" for t in e.defn.attr_texts):
                    continue
                if any(a.touches(q, tol) for q in [e.pos] + [q for _n, q in e.pin_points()]):
                    BC.CHECKED["a wire on a PLC point leaving a terminal, numbering by "
                               "address off"] += 1
                    return True
        return False

    def off_device_named(g, n, gs):
        """Is n, group g's number, a name by device: g a cable named by device
        (wirenums.cable_named: its layer's Number by device tag, or its own), n the tags of
        devices it lands on (VFD201, or VFD201 / VFD202), each a tag placed in the project,
        with -1, -2 after it when two cables have the same name? Worked out from the drawing
        (PR #304's long battery, seed 10622, step 1495: a wire out of PLC K107's point on
        the ETHERNET layer is K107 once numbering by address is off, as the manual says)."""
        if not wirenums.cable_named(p, [w for _sh, w in gs[g]]):
            return False
        placed = {(e.attrs.get("TAG") or "").strip() for sh in p.sheets for e in sh.inserts()}
        name = re.sub(r"-\d+$", "", n)
        if all(t in placed for t in name.split(wirenums.TAG_SEP)):
            BC.CHECKED["a wire on a PLC point named by device, numbering by address off"] += 1
            return True
        return False

    def off_typed_number(g, n, gs):
        """Is n, group g's number, a tap's number off a wire with a number typed by hand,
        worked out from the drawing: a wire of another group touching an end of one of g's
        on its sheet (or g touching one of its ends), numbered m, with n m and a tap's ending
        (-1, a, -a, 1a...), and n a locked number with a tap's ending after it? A tap
        is numbered from the wire it taps, whatever that number is (manual: Taps): a tap off
        a source arrow's wire, renumbered CR995 by the name typed for the arrow, is CR995-1
        (the long battery, 0.30, seed 5252, step 465: the tap on a PLC point, numbering by
        address turned off)."""
        # (a locked number with tap endings after it: TAP_TAIL takes none off after a
        # lowercase letter, so a tap of a typed ii56-a, ii56-a-a, read as no tap at all; the
        # long battery, 0.39, seed 10263, step 1518)
        if not any(w.num_lock and w.num and n.startswith(w.num) and
                   TAP_END.fullmatch(n[len(w.num):]) for sh in p.sheets for w in sh.wires()):
            return False
        mine = {(sh.id, w.id) for sh, w in gs[g]}
        tol = 1e-6 * max(1.0, s.k())
        for sh, a in gs[g]:
            for b in sh.wires():
                if (sh.id, b.id) in mine or not b.num or not n.startswith(b.num) or \
                        not TAP_END.fullmatch(n[len(b.num):]):
                    continue
                if any(b.touches(q, tol) for q in (a.points[0], a.points[-1])) or \
                        any(a.touches(q, tol) for q in (b.points[0], b.points[-1])):
                    BC.CHECKED["a tap on a PLC point off a number typed"] += 1
                    return True
        return False

    def op_by_device():
        # (0.36.4: a wire layer's Named by device, the owner's Ethernet cables, Dec 10 2026:
        # a cable drawn between two new devices, neither a switch, is named by both tags, in
        # order, each end showing its own device first; a device renamed, it follows; the
        # setting off, the cable takes a page number, and on again, the tags; worked out here
        # from the two devices drawn)
        from kanzonascad.pull import _natural as pull_natural
        k = s.k()
        o = clear_of_drawing(k)
        if o is None or not wirenums.enabled(p):
            return
        if "ETHERNET" not in p.layers:
            with p.edit("preset") as ed:
                wirelayers.add_preset(ed, p, ["Ethernet"])
        lay = p.layers["ETHERNET"]
        if not lay.tag_numbers:
            with p.edit("Layer") as ed:
                ed.layer("ETHERNET", lay.to_dict(), dict(lay.to_dict(), tag_numbers=True))
        made = []
        for i in range(2):
            before = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", "Relay coil"), {})
            v.input_text(fmt((o[0] + 4.0 * i * k, o[1] + 6.0 * k)))
            finish()
            made += [e for j, e in s.entities.items() if j not in before and
                     isinstance(e, M.Insert)]
        if len(made) != 2 or not all(e.attrs.get("TAG") for e in made):
            return
        a = max(made[0].pin_points(), key=lambda t: t[1][0])[1]
        b = min(made[1].pin_points(), key=lambda t: t[1][0])[1]
        if abs(a[1] - b[1]) > 1e-9:
            return
        before = set(s.entities)
        with p.edit("cable") as ed:
            w = ed.add(s, M.Wire([a, b], layer="ETHERNET"))
        tags = [e.attrs["TAG"].strip() for e in made]
        if not all(tags) or tags[0] == tags[1] or wirenums.TAG_SEP in "".join(tags):
            return

        def named(want):
            got = s.entities[w.id].num if w.id in s.entities else None
            assert got is not None and (got == want or re.match(
                r"^%s-\d+$" % re.escape(want), got)), \
                "a cable between %s on Named by device is %r, not %r" % (tags, got, want)
            return got

        def want_for(t):
            return wirenums.TAG_SEP.join(sorted(t, key=pull_natural))
        got = named(want_for(tags))
        texts = {t.text for t in wirenums.labels(p, s)}
        a_end = got if got.startswith(tags[0] + wirenums.TAG_SEP) else \
            wirenums.end_label(got, tags[0])
        assert a_end in texts and wirenums.end_label(got, tags[1]) in texts, \
            "the ends of cable %s show %s" % (got, sorted(t for t in texts if tags[0] in t))
        BC.CHECKED["Named by device: a cable between two devices, from and to"] += 1
        # (one of them renamed: the cable follows. To a tag no device has: K806X taken twice
        # before by this step, each with a cable, made the renamed K806X a hub of three
        # cables, named apart from them; the sweep, 0.37, seed 10108, step 1682)
        new_tag = tags[1] + "X"
        while tags_mod.find_tag(p, new_tag) is not None:
            new_tag += "X"
        e = s.entities[made[1].id]
        with p.edit("Properties") as ed:
            ed.change(s, e.copy(attrs=dict(e.attrs, TAG=new_tag, TAG_LOCK="1")))
        if w.id not in s.entities:
            return
        named(want_for([tags[0], new_tag]))
        BC.CHECKED["Named by device: a renamed device's cable follows"] += 1
        # (off: a page number; on: the tags again)
        lay = p.layers["ETHERNET"]
        with p.edit("Layer") as ed:
            ed.layer("ETHERNET", lay.to_dict(), dict(lay.to_dict(), tag_numbers=False))
        n = s.entities[w.id].num
        full = BC.wire_page_full(p, p.sheet_number(s))
        assert (n and wirenums.split(TAP_TAIL.sub("", n), wirenums.digits(p))) or \
            (n is None and full), "Named by device off, the cable is %r" % n
        lay = p.layers["ETHERNET"]
        with p.edit("Layer") as ed:
            ed.layer("ETHERNET", lay.to_dict(), dict(lay.to_dict(), tag_numbers=True))
        named(want_for([tags[0], new_tag]))
        BC.CHECKED["Named by device: switched off and on"] += 1
        # (0.36.5, the owner: "individually overwrittable": this cable's own No, a page
        # number with its layer still on; As its layer, the tags again)
        with p.edit("Properties") as ed:
            ed.change(s, s.entities[w.id].copy(by_device=False))
        n = s.entities[w.id].num
        assert (n and wirenums.split(TAP_TAIL.sub("", n), wirenums.digits(p))) or \
            (n is None and full), "a cable set to No is %r" % n
        with p.edit("Properties") as ed:
            ed.change(s, s.entities[w.id].copy(by_device=None))
        got = named(want_for([tags[0], new_tag]))
        BC.CHECKED["Named by device: one cable's own No"] += 1
        # (its own text at one end: shown there, the other end as before)
        mine = "%s PORT %d" % (tags[0], rnd.randint(1, 9))
        with p.edit("Properties") as ed:
            ed.change(s, s.entities[w.id].copy(end_texts={str(made[0].id): mine}))
        texts = [t.text for t in wirenums.labels(p, s)]
        assert mine in texts and wirenums.end_label(got, new_tag) in texts, \
            "cable %s with %r at %s's end shows %s" % (got, mine, tags[0],
                                                    sorted(t for t in texts if tags[0] in t))
        assert s.entities[w.id].num == got, "an end's own text changed the cable's name"
        BC.CHECKED["Named by device: an end's own text"] += 1
        if rnd.random() < 0.5:
            # (or left on, for the edits after to cut, join, copy, save and undo)
            with p.edit("Properties") as ed:
                ed.change(s, s.entities[w.id].copy(end_texts={}))

    def op_io_numbers():
        # (0.21: Number wires on PLC I/O points by their address, turned on and off as the
        # owner would in Schematic settings, on a module with wires on some of its points:
        # on, each such wire is numbered by its point's address, worked out from the module;
        # off, they take page numbers again)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None or not wirenums.enabled(p):
            return
        # (0.29: Rockwell's modules by their terminal numbers, the points not in pin order,
        # an analog channel's V and I terminals both its point)
        block = rnd.choice(["1734-OB8E module", "1734-IB8 module", "1734-OE4C module",
                            "PLC digital output module, 16 points", "1769-IQ16 module",
                            "1756-OF8 module", "5069-OB16 module"])
        slot = rnd.choice(["", "1", "3", "7", "12"])
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", block), {"SLOT": slot} if slot else {})
        v.input_text(fmt((o[0] + 3.0 * k, o[1] + 6.0 * k)))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1:
            return
        mod = new[0]
        pins = mod.pin_points()
        if rnd.random() < 0.4:
            # (an address kept on the module, as Import I/O list keeps it)
            n = rnd.randrange(4)
            with p.edit("Attributes") as ed:
                ed.change(s, mod.copy(attrs=dict(mod.attrs, **{"ADDR%d" % n:
                                                               "Local:9:O.Data.%d" % n})))
        for _name, q in rnd.sample(pins, rnd.randint(1, min(4, len(pins)))):
            v.run(C.WireCmd)
            v.input_text(fmt(q))
            if v.cmd is not None:
                v.input_text(fmt((q[0] - 2.0 * k, q[1])))
            finish()
        if rnd.random() < 0.3:
            # (0.36.10: the page in front of an address, 6-O:7/4, turned off or on again)
            with p.edit("Schematic settings") as ed:
                ed.project_settings({"wire_numbers_io_page": not p.settings.get(
                    "wire_numbers_io_page", True)})
            BC.CHECKED["wire numbers by address: the page in front switched"] += 1
        for on in (True, False):
            with p.edit("Schematic settings") as ed:
                ed.project_settings({"wire_numbers_io": on})
            want, gs = io_wanted()
            for g, (addrs, locked) in want.items():
                if addrs is None or locked or not addrs:
                    continue
                nums = {w.num for _s, w in gs[g]}
                if on:
                    assert len(nums) == 1 and nums <= addrs, \
                        "a wire on PLC point %s is numbered %s" % (sorted(addrs), nums)
                    BC.CHECKED["wire on a PLC point numbered by its address"] += 1
                else:
                    # (or none, on a page with every count taken: No said to more
                    # digits, 0.31)
                    full = any(BC.wire_page_full(p, p.sheet_number(sh)) for sh, _w in gs[g])
                    assert not nums & addrs and all(
                        (n and (wirenums.split(TAP_TAIL.sub("", n), wirenums.digits(p)) or
                                off_typed_number(g, n, gs) or off_terminal_number(g, n, gs) or
                                off_device_named(g, n, gs)))
                        or (n is None and full)
                        for n in nums), \
                        "with I/O numbering off, a wire on PLC point %s is %s" % (
                            sorted(addrs), nums)
                    BC.CHECKED["wire on a PLC point numbered again when turned off"] += 1
            if on:
                io_apart()
        if rnd.random() < 0.5:
            # (left on for the steps after: everything else works with it too)
            with p.edit("Schematic settings") as ed:
                ed.project_settings({"wire_numbers_io": True})

    def op_contact_blocks():
        # (0.19.10: an emergency stop with contact blocks in its column: joined by a dashed
        # line from it through the farthest, worked out from where they are; none of them
        # listed under it nor showing a reference of their own; 0.31.16: an illuminated one's
        # lamp among them, taking its tag as they do)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Emergency stop NC"), {})
        v.input_text(fmt((o[0] + 2.0 * k, o[1] + 3.0 * k)))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1 or not new[0].attrs.get("DEV"):
            return
        es = new[0]
        first_pin = es.pin_points()[0][1]
        blocks = []
        for i in range(rnd.randint(1, 3)):
            name = rnd.choice(["Pushbutton contact NO", "Pushbutton contact NC",
                               "Pushbutton lamp", "Pushbutton lamp with color letter"])
            got = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", name), {})
            v.input_text(fmt((first_pin[0], first_pin[1] - (i + 1) * k)))
            while v.cmd is not None:
                v.input_text("")
            made = [e for j, e in s.entities.items() if j not in got and isinstance(e, M.Insert)]
            if len(made) != 1:
                return
            with p.edit("belongs") as ed:
                ed.change(s, made[0].copy(attrs=tags_mod.link_attrs(dict(made[0].attrs),
                                                                     s.entities[es.id])))
            blocks.append(made[0].id)
        es = s.entities[es.id]
        for b in blocks:
            got = s.entities[b]
            assert got.attrs.get("TAG") == es.attrs.get("TAG") and \
                got.attrs.get("PARENT") == es.attrs.get("DEV"), \
                "%s under %s doesn't carry its tag: %r" % (got.block, es.attrs.get("TAG"),
                                                         got.attrs.get("TAG"))
            if got.defn.contact == "LAMP":
                BC.CHECKED["a pushbutton's lamp takes its tag"] += 1
        ys = [s.entities[b].pos[1] for b in blocks] + [es.pos[1]]
        tol = 1e-6 * max(1.0, k)
        mine = [(a, b) for a, b in XR.links(p, s) if abs(a[0] - es.pos[0]) <= tol and
                abs(b[0] - es.pos[0]) <= tol]
        assert mine and abs(min(a[1] for a, _b in mine) - min(ys)) <= tol and \
            abs(max(b[1] for _a, b in mine) - max(ys)) <= tol, \
            "contact blocks under %s not joined from it to the farthest: %r, blocks at %r" % (
                es.attrs.get("TAG"), mine, ys)
        boxes = [s.entities[b].bbox() for b in blocks]
        for x, y, *_r in XR.live(p, s):
            assert not any(bb[0] - k <= x <= bb[2] + k and bb[1] - 0.5 * k <= y <= bb[1]
                           for bb in boxes), "a joined contact block shows a reference"
        BC.CHECKED["contact blocks joined"] += 1

    def op_contact_parts():
        # (0.38.3, the owner, Dec 15 2026: "If I have an e-stop with multiple contact blocks
        # attached to it, I need to know which ones I need to buy") an E-stop and contact blocks
        # placed as a user does, some from a part, some with none (they take the last one's
        # part), and a contactor's auxiliary contacts from a block of two; then the bill of
        # materials worked out here from every contact: per device and catalog number, one part
        # per so many contacts
        from kanzonascad.library import Part
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Emergency stop NC"), {})
        v.input_text(fmt((o[0] + 2.0 * k, o[1] + 3.0 * k)))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1 or not new[0].attrs.get("DEV"):
            return
        es = new[0]
        parts = {"Pushbutton contact NO": Part(manufacturer="Allen-Bradley", catalog="800F-X10"),
                 "Pushbutton contact NC": Part(manufacturer="Allen-Bradley", catalog="800F-X01"),
                 "Contact NO": Part(manufacturer="Allen-Bradley", catalog="100-FA11",
                                    contacts="2")}
        pin = es.pin_points()[0][1]
        for i in range(rnd.randint(1, 4)):
            name = rnd.choice(list(parts))
            attrs = parts[name].attrs() if rnd.random() < 0.5 else {}
            last = None
            if not attrs and name.startswith("Pushbutton"):
                newest = [e for x in p.sheets for e in x.inserts() if e.block_name == name and
                          (e.attrs.get("CAT") or "").strip()]
                last = max(newest, key=lambda e: e.id).attrs["CAT"] if newest else ""
            got = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", name), dict(attrs))
            v.input_text(fmt((pin[0] + (3 * k if name == "Contact NO" else 0),
                              pin[1] - (i + 1) * k)))
            while v.cmd is not None:
                v.input_text("")
            made = [e for j, e in s.entities.items() if j not in got and isinstance(e, M.Insert)]
            if len(made) != 1:
                return
            if last is not None:
                assert (made[0].attrs.get("CAT") or "") == last, \
                    "a %s placed with no part didn't take the last one's (%r): %r" % (
                        name, last, made[0].attrs.get("CAT"))
                BC.CHECKED["a contact block takes the last one's part"] += 1
            with p.edit("belongs") as ed:
                ed.change(s, made[0].copy(attrs=tags_mod.link_attrs(dict(made[0].attrs),
                                                                     s.entities[es.id])))
        es = s.entities.get(es.id)
        if es is not None and rnd.random() < 0.5 and \
                not ((es.attrs.get("CAT") or "").strip() or es.defn.catalog):
            # (its catalog number on its panel footprint only, as on the owner's E-stop, Dec 16
            # 2026: its blocks are "for" that number, as its own line is): a footprint placed
            # through Insert with the part, the E-stop's tag typed
            from kanzonascad.panelwiring import terminal_block
            panels = [x for x in p.sheets if x.kind == "panel"]
            plain = [nm for nm in fps if not terminal_block(lib.get("footprint", nm))]
            if panels and plain:
                ps = rnd.choice(panels)
                v.show_sheet(ps.id)
                bb = ps.extents()
                at = (round(((bb[2] if bb is not None else 0.0) + 20.0 * ps.k()) / 0.25) * 0.25,
                      round((bb[1] if bb is not None else 0.0) / 0.25) * 0.25)
                v.run(C.InsertCmd, lib.get("footprint", rnd.choice(plain)),
                      {"MFR": "Allen-Bradley", "CAT": "800FM-MT44"})
                if v.cmd is not None:
                    v.input_text(fmt(at))
                if v.cmd is not None:
                    v.input_text(es.attrs.get("TAG") or "")
                finish()
                v.show_sheet(s.id)
        devs = {}
        for x in p.sheets:
            for e in x.inserts():
                if e.defn is not None and e.defn.kind == "symbol" and \
                        e.defn.role in ("device", "parent") and e.attrs.get("DEV"):
                    devs[e.attrs["DEV"]] = e
        want = {}
        counts = {}
        for x in p.sheets:
            for e in x.inserts():
                d = e.defn
                # (a strip's terminal is one whose block has a TERM attribute, numbered or not:
                # TB908-1 carries its number in its tag; seed 11910, step 1481)
                if d is None or d.kind != "symbol" or d.role != "child" or \
                        any(t.get("attr") == "TERM" for t in d.attr_texts):
                    continue
                cat = (e.attrs.get("CAT") or "").strip() or d.catalog
                if not cat:
                    continue
                par = e.attrs.get("PARENT") if e.attrs.get("PARENT") in devs else \
                    "tag:" + (e.attrs.get("TAG") or "").strip().upper()
                n, _sep, of = (e.attrs.get("CONTACTS") or "").partition("|")
                per = int(n) if n.isdigit() and of.upper() == cat.upper() else 1
                # (and by its maker: one maker's block holds none of another's contacts; the
                # sweep, 0.39, seed 12704, step 812: S5003's six 100-FA11 contacts, one by ACME
                # and five by Allen-Bradley, 2 a block, are 1 + 3 blocks, not 3)
                mfr = ((e.attrs.get("MFR") or "").strip() or d.manufacturer or "").upper()
                c = counts.setdefault((par, cat.upper(), mfr), [0, 1])
                c[0] += 1
                c[1] = max(c[1], per)
        for (_par, cat, _mfr), (n, per) in counts.items():
            want[cat] = want.get(cat, 0) + -(-n // per)
        if not want:
            return
        rows = bom.rows(p)
        for cat, n in want.items():
            dev_parts = sum(1 for r in bom.parts(p) if r["cat"].upper() == cat)
            got = sum(r["qty"] for r in rows if r["kind"] == "part" and r["cat"].upper() == cat)
            assert got == n + dev_parts, \
                "the bill of materials lists %d of %s, the contacts need %d and the devices " \
                "%d" % (got, cat, n, dev_parts)
        BC.CHECKED["contact blocks bought: one part per so many contacts per device"] += 1
        # (and what they go on, "for" the catalog number on their device's own line: its
        # schematic copy and footprints together, the number on whichever has it; the owner's
        # E-stop, Dec 16 2026, 800T on its footprint only, its blocks were "for E-Stop").
        # Checked where every copy of the device has the one catalog number
        for par, cat in sorted({(par, cat) for par, cat, _mfr in counts}):
            if par.startswith("tag:"):
                continue
            tag = (devs[par].attrs.get("TAG") or "").strip().upper()
            if not tag or "?" in tag:
                continue
            cats = set()
            for x in p.sheets:
                for e in x.inserts():
                    d = e.defn
                    if d is None or (e.attrs.get("TAG") or "").strip().upper() != tag or \
                            (e.attrs.get("ADDON") or "").strip() or not (
                                d.kind == "footprint" or d.role in ("device", "parent")):
                        continue
                    c = (e.attrs.get("CAT") or "").strip() or d.catalog
                    if c:
                        cats.add(c.upper())
            if len(cats) != 1:
                continue
            # (its device's line: one of that catalog number by another maker is a line of
            # its own, for another device; the sweep, 0.39, seed 12405: ACME's 100-FA11 on
            # S17004 read for PB303's)
            line = [r for r in rows if r["kind"] == "part" and r["cat"].upper() == cat and
                    tag in {t.strip().upper() for t in r.get("tags", ())}]
            assert line and ("FOR " in line[0]["desc"].upper() and
                             next(iter(cats)) in line[0]["desc"].upper().partition("FOR ")[2]), \
                "contact blocks %s of %s: %r, not for its catalog number %s" % (
                    cat, tag, line[0]["desc"] if line else None, next(iter(cats)))
            BC.CHECKED["contact blocks: for the catalog number on their device's line"] += 1

    def op_add_part():
        # (0.39, Add part, the owner, Dec 15 2026, from Benji's disconnect: its 4th pole,
        # handle and fuses on the bill of materials, the 4th pole drawn by a footprint of its
        # own) a device given extra parts as its attributes window gives them, then, for one
        # ticked Footprint, its device's footprint (when it has none) and the part's placed
        # through Insert with the device's tag typed; worked out here from every device and
        # footprint: the footprint is the part's under the device's tag, no duplicate, no
        # part waiting; the bill of materials lists each extra part by its quantities
        from kanzonascad import addparts, dupes
        from kanzonascad.panelwiring import end_piece, terminal_block
        devs = [(sh, e) for sh in p.sheets if sh.kind != "panel" and not sh.report
                for e in sh.inserts() if tags_mod.is_device(e) and e.attrs.get("DEV")
                and (e.attrs.get("TAG") or "").strip() and "?" not in e.attrs["TAG"]
                and not strips_mod.is_strip_device(e)
                and tags_mod.find_tag(p, e.attrs["TAG"]) is not None
                and tags_mod.find_tag(p, e.attrs["TAG"])[1] is e]
        if not devs:
            return
        sh, dev = rnd.choice(devs)
        pool = ["BATTERY-X%d" % i for i in range(1, 6)]
        parts = [{"qty": rnd.randint(1, 4), "mfr": "Battery", "cat": c,
                  "desc": rnd.choice(["", "Handle", "4th pole"]), "fp": rnd.random() < 0.5}
                 for c in rnd.sample(pool, rnd.randint(1, 3))]
        n = len(p.undo_stack)
        same = addparts.read(addparts.written(dev.attrs, parts)) == addparts.read(dev.attrs)
        with p.edit("Attributes") as ed:
            for x, e in win.attribute_changes(p, sh, dev, addparts.written(dev.attrs, parts),
                                              {}):
                ed.change(x, e)
        if same:
            # (the parts it has drawn again: nothing to change, no step; the sweep, 0.40,
            # seed 13905, step 2320)
            assert len(p.undo_stack) == n, "Add part: the parts it had made a step"
            return
        assert len(p.undo_stack) == n + 1, "Add part: not one step"
        dev = sh.entities[dev.id]
        assert addparts.read(dev.attrs) == [addparts.clean(x) for x in parts], \
            "Add part kept %s, not %s" % (addparts.read(dev.attrs), parts)
        want = [x for x in parts if x["fp"]]
        dev_id = dev.attrs["DEV"]
        mine = [(x, e) for x in p.sheets for e in x.inserts() if tags_mod.is_footprint(e)
                and e.attrs.get("PARENT") == dev_id]
        if want and len([1 for _x, e in mine if not e.attrs.get("ADDON")]) <= 1 and not any(
                e.attrs.get("ADDON") == want[0]["cat"] for _x, e in mine):
            panels = [x for x in p.sheets if x.kind == "panel"]
            if not panels:
                ps = p.make_sheet("Panel")
                ps.kind = "panel"
                with p.edit("New sheet") as ed:
                    ed.add_sheet(ps)
                panels = [ps]
            ps = rnd.choice(panels)
            v.show_sheet(ps.id)
            # (nor an end plate or end stop: no device's since 0.39.3, so Insert asks it for
            # none and it came out with no tag, PR #302's build, seed 1054, step 165)
            plain = [nm for nm in fps if not terminal_block(lib.get("footprint", nm))
                     and not end_piece(lib.get("footprint", nm))]

            def place(attrs):
                bb = ps.extents()
                at = (round(((bb[2] if bb is not None else 0.0) + 20.0 * ps.k()) / 0.25) * 0.25,
                      round((bb[1] if bb is not None else 0.0) / 0.25) * 0.25)
                got = set(ps.entities)
                v.run(C.InsertCmd, lib.get("footprint", rnd.choice(plain)), attrs)
                if v.cmd is not None:
                    v.input_text(fmt(at))
                if v.cmd is not None:
                    # (its tag now: a panel sheet added before its page renumbers its tag,
                    # DS2402 to DS2502; the sweep, 0.39, seed 11912, step 1846)
                    v.input_text(tags_mod.devices(p)[dev_id][1].attrs["TAG"])
                finish()
                new = [e for i, e in ps.entities.items() if i not in got
                       and isinstance(e, M.Insert)]
                return new[0] if len(new) == 1 else None
            if not any(not e.attrs.get("ADDON") for _x, e in mine):
                own = place({})
                if own is None or own.attrs.get("PARENT") != dev_id:
                    return
                assert not own.attrs.get("ADDON"), \
                    "a device's first footprint placed as its part %s" % own.attrs["ADDON"]
            part = want[0]
            f = place({"MFR": part["mfr"], "CAT": part["cat"]})
            if f is None:
                return
            dev = tags_mod.devices(p)[dev_id][1]
            assert f.attrs.get("PARENT") == dev_id and f.attrs.get("ADDON") == \
                part["cat"].upper() and f.attrs.get("CAT") == part["cat"], \
                "%s's part %s placed as %s" % (dev.attrs["TAG"], part["cat"], {
                    k: f.attrs.get(k) for k in ("PARENT", "ADDON", "CAT", "TAG")})
            tag = dev.attrs["TAG"].strip().upper()
            assert "%s (%s)" % (tag, part["cat"].upper()) not in dupes.footprints(p) and \
                not (tag in dupes.footprints(p) and len(dupes.footprints(p)[tag]) == 2 and
                     any(e.id == f.id for _x, e in dupes.footprints(p)[tag])), \
                "the part's footprint called a duplicate: %s" % sorted(dupes.footprints(p))
            assert not any(e is dev and q["cat"] == part["cat"]
                           for _x, e, q in addparts.open_slots(p)), \
                "%s's %s still waiting for its footprint" % (tag, part["cat"])
            BC.CHECKED["Add part: a part's footprint placed under its device's tag"] += 1
        # the bill of materials, from every device's parts and the footprints of the pool's
        # catalog numbers (left alone when one isn't its part's: copied, its part taken off)
        fps_of = [e for x in p.sheets for e in x.inserts() if tags_mod.is_footprint(e) and
                  (e.attrs.get("CAT") or "").upper() in pool]
        if any(not e.attrs.get("ADDON") or e.attrs.get("PARENT") not in tags_mod.devices(p)
               or not any(q["cat"].upper() == e.attrs["ADDON"] for q in addparts.read(
                   tags_mod.devices(p)[e.attrs["PARENT"]][1].attrs)) for e in fps_of):
            return
        want_qty = {}
        for x in p.sheets:
            for e in x.inserts():
                if tags_mod.is_device(e):
                    for q in addparts.read(e.attrs):
                        if q["cat"] in pool:
                            want_qty[q["cat"]] = want_qty.get(q["cat"], 0) + q["qty"]
        got_qty = {r["cat"]: r["qty"] for r in bom.rows(p) if r["kind"] == "part" and
                   r["cat"] in pool}
        assert got_qty == want_qty, "bill of materials %s, the devices' parts %s" % (
            got_qty, want_qty)
        BC.CHECKED["Add part: each extra part on the bill of materials by its quantity"] += 1

    def op_torque():
        # (0.40, torque specs, the owner, Dec 18 2026: kept with the part, overridable on a
        # device, in N·m and lb-in at once) a device's, a strip terminal's or a panel part's
        # specs typed in its attributes window's table, in either unit, as a value or a range,
        # some rows taken off; worked out here: the other unit filled in, the rows kept as
        # typed, one Undo step, and the report listing every part's specs once
        # (BC.torque_report_right)
        from kanzonascad import torque as TQ
        from kanzonascad.torque_ui import TorqueTable
        devs = tags_mod.devices(p)
        cands = [(sh, e) for sh in p.sheets if not sh.report for e in sh.inserts()
                 if (e.attrs.get("TAG") or "").strip() and "?" not in e.attrs["TAG"]
                 and not e.attrs.get("ADDON") and (
                     tags_mod.is_device(e) or strips_mod.is_terminal(e) or
                     tags_mod.is_footprint(e) and (e.attrs.get("PARENT") or "") not in devs)]
        if not cands:
            return
        sh, e = rnd.choice(cands)
        tq = TorqueTable(TQ.read(e.attrs), None)
        try:
            want = list(TQ.read(e.attrs))
            if want and rnd.random() < 0.3:
                i = rnd.randrange(len(want))
                tq.table.selectRow(i)
                tq.remove()
                del want[i]
            for _i in range(rnd.randint(0, 3)):
                unit = rnd.choice(["Nm", "lbin"])
                lo = round(rnd.uniform(0.2, 40.0), rnd.randint(0, 2))
                if lo <= 0:                     # (0.2 to no places is 0: not a torque)
                    lo = 1.0
                hi = round(lo * rnd.uniform(1.05, 1.5), 2) if rnd.random() < 0.5 else None
                typed = ("%g" % lo) if hi is None else rnd.choice(["%g-%g", "%g to %g"]) % (
                    lo, hi)
                pins = rnd.choice(["", "L1-L3", "A1, A2", "1-4"])
                note = rnd.choice(["", "14-12 AWG", "with ferrule"])
                tq.add_blank()
                r = tq.table.rowCount() - 1
                tq.table.item(r, 0).setText(pins)
                tq.table.item(r, 1 if unit == "Nm" else 2).setText(typed)
                tq.table.item(r, 3).setText(note)
                row = {"pins": pins, "min": lo, "max": hi, "unit": unit, "note": note}
                other = tq.table.item(r, 2 if unit == "Nm" else 1).text()
                assert (other == BC._torque_cells(TQ.clean(row))[1 if unit == "Nm" else 0]), \
                    "torque %s %s showed %r in the other unit" % (typed, unit, other)
                want.append(TQ.clean(row))
            got = tq.rows()
        finally:
            tq.deleteLater()
        assert got == want, "the torque table gave %s, typed %s" % (got, want)
        BC.CHECKED["torque specs typed in either unit: the other filled in, kept as typed"] += 1
        n = len(p.undo_stack)
        with p.edit("Attributes") as ed:
            for x, c in win.attribute_changes(p, sh, e, TQ.written(e.attrs, got), {}):
                ed.change(x, c)
        if TQ.same(TQ.read(e.attrs), got):
            assert len(p.undo_stack) == n, "torque specs unchanged made an Undo step"
        else:
            assert len(p.undo_stack) == n + 1, "torque specs: not one step"
            assert TQ.read(sh.entities[e.id].attrs) == got, "the device kept %s, not %s" % (
                TQ.read(sh.entities[e.id].attrs), got)
        BC.torque_report_right(p)

    def op_copy_onto_wire():
        # (a symbol copied, moved or pasted onto a wire cuts it between its pins, as one
        # inserted does: the owner, "it didn't automatically break the wires and reattach on
        # both terminations"; worked out from the pins and the wire)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Relay coil"), {})
        v.input_text(fmt((o[0] + 2.0 * k, o[1] + 3.0 * k)))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1:
            return
        src = new[0]
        with p.edit("a wire") as ed:
            ed.add(s, M.Wire([o, (o[0] + 4.0 * k, o[1])]))
        how = rnd.choice(["copy", "move", "paste"])
        to = (src.pos[0], o[1])
        v.set_selection({src.id})
        if how == "paste":
            win.copy_clip()
            win.paste()
            if v.cmd is None:
                return
            b = v.cmd.base_pt
            type_in(v, fmt((b[0], b[1] - (src.pos[1] - o[1]))))
        else:
            v.run(C.CopyCmd if how == "copy" else C.MoveCmd)
            type_in(v, fmt(src.pos), fmt(to))
        finish()
        placed = [e for i, e in s.entities.items() if isinstance(e, M.Insert) and
                  e.block == "Relay coil" and G.dist(e.pos, to) <= 1e-6 * max(1.0, k)]
        if len(placed) != 1:
            return                      # (not placed there: snapped elsewhere, say)
        pins = [q for _n, q in placed[0].pin_points()]
        lo, hi = min(q[0] for q in pins), max(q[0] for q in pins)
        on = [x for x in s.wires() if all(abs(q[1] - o[1]) <= 1e-6 * max(1.0, k)
                                          for q in x.points) and
              min(q[0] for q in x.points) < hi and max(q[0] for q in x.points) > lo]
        assert not on, "a coil %s onto a wire left it running between its pins: %r" % (
            {"copy": "copied", "move": "moved", "paste": "pasted"}[how],
            [x.points for x in on])
        BC.CHECKED["symbol copied onto a wire cuts it"] += 1

    def op_move_off_wire():
        # (0.36.13, the owner, Dec 11 2026: "if I try to move schematic symbols to a different
        # wire, it doesn't detach from the wire. I have to cut and paste"; asked: when it lands
        # on a wire. A coil on one wire moved, or dragged, onto another: the first joined back
        # up whole, the second cut between its pins and on both, one Undo step; worked out from
        # the two wires as drawn)
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        tol = 1e-6 * max(1.0, k)
        top = o[1] + 3.0 * k
        with p.edit("two wires") as ed:
            ed.add(s, M.Wire([(o[0], top), (o[0] + 4.0 * k, top)]))
            ed.add(s, M.Wire([o, (o[0] + 4.0 * k, o[1])]))
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Relay coil"), {})
        v.input_text(fmt((o[0] + 2.0 * k, top)))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1 or abs(new[0].pos[1] - top) > tol:
            return
        coil = new[0]

        def runs():
            return sorted(tuple(tuple(q) for q in w.points) for w in s.wires())
        was = runs()
        n = len(p.undo_stack)
        to = (coil.pos[0], o[1])
        v.set_selection({coil.id})
        how = rnd.choice(["move", "drag"])
        if how == "move":
            v.run(C.MoveCmd)
            type_in(v, fmt(coil.pos), fmt(to))
            finish()
        else:
            from PySide6.QtCore import QEvent, QPointF, Qt
            from PySide6.QtGui import QMouseEvent
            v._drag = {"start": coil.pos, "moved": True, "ents": [s.entities[coil.id]]}
            at = v.to_screen(to)
            v.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPointF(at), QPointF(at),
                                            Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        now = s.entities.get(coil.id)
        if now is None or G.dist(now.pos, to) > tol:
            return                      # (not dropped there: a snap or the drag's step)
        pins = sorted(q for _n, q in now.pin_points())
        whole = [w for w in s.wires() if all(abs(q[1] - top) <= tol for q in w.points) and
                 min(q[0] for q in w.points) <= o[0] + tol and
                 max(q[0] for q in w.points) >= o[0] + 4.0 * k - tol]
        assert whole, "a coil %s off its wire left it in pieces: %r" % (
            how + "d" if how == "move" else "dragged", runs())
        on = [w for w in s.wires() if all(abs(q[1] - o[1]) <= tol for q in w.points)]
        assert not [w for w in on if min(q[0] for q in w.points) < pins[-1][0] - tol and
                    max(q[0] for q in w.points) > pins[0][0] + tol], \
            "a coil moved onto a wire left it running between its pins: %r" % runs()
        assert all(any(w.touches(q, tol) for w in on) for q in pins), \
            "a coil moved onto a wire is off it: %r, pins %r" % (runs(), pins)
        assert len(p.undo_stack) == n + 1, "moving a coil off its wire: %d Undo steps" % (
            len(p.undo_stack) - n)
        p.undo()
        assert runs() == was and G.dist(s.entities[coil.id].pos, coil.pos) <= tol, \
            "Undo of a coil moved off its wire: %r, was %r" % (runs(), was)
        BC.CHECKED["a symbol moved onto another wire: off its old one, joined back up "
                   "(%s)" % how] += 1

    # (a Paste that moved what Cut took, not a copy: BC.copies_blank is for copies, and
    # op_paste_same_place checks its names were kept; seed 371301, step 377: a cable's
    # marker cut and pasted kept its name, as 0.37.12 has it)
    pasted_cut = [False]
    # (the edits such pastes made: undone and redone, one comes back on top of the stack, and
    # is still a move, not a copy; the sweep, 0.38, seed 11112, step 2385: a marker cut and
    # pasted at step 2379 kept its name, and an undo after left that Paste on top)
    cut_pastes = []

    def op_paste_same_place():
        # (0.26, the owner: "pressing Enter instead of clicking drops the pasted objects at the
        # exact coordinates they were copied from": copied on this sheet, pasted with Enter on
        # another one, or on this one, as a user does it: select, Ctrl+C, the sheet, Ctrl+V,
        # Enter; each copy where its original is, worked out from the originals)
        QTest = _qt()[3]
        ents = [e for e in some() if not isinstance(e, (M.Wire, M.WireCross))]
        if not ents:
            return
        src = s
        # (a callout or detail copied without its other half isn't made: the sweep, 0.33,
        # seeds 6804, 6807 and 6812)
        lone = lone_views(ents)
        want = sorted((type(e).__name__, place_of(e)) for e in ents if e.id not in lone)
        v.set_selection({e.id for e in ents})
        # (0.37.12, the owner: "I cut and pasted the 3 cables so I could move them to the other
        # side, and now my cross references don't realign": Cut, then Paste moves, so a
        # connector's name, a typed tag and a device's identity are what they were)
        cut = rnd.random() < 0.3
        kept = sorted(BC.moved_names(ents)) if cut else None
        pasted_cut[0] = cut
        if cut:
            if not win.copy_clip(cut=True):
                return
            v.run(C.EraseCmd)
            finish()
        elif not win.copy_clip():
            return
        to = rnd.choice(p.sheets)
        if to is not src:
            v.show_sheet(to.id)
        before = set(to.entities)
        win.paste()
        assert isinstance(v.cmd, C.PasteCmd), "Ctrl+V didn't start pasting"
        assert "Enter" in v._prompt[0], "the paste prompt doesn't say what Enter does: %r" % (
            v._prompt[0],)
        QTest.keyClick(v, Qt.Key_Return)
        assert v.cmd is None, "Enter didn't paste"
        new = [to.entities[i] for i in v.sel if i in to.entities and i not in before]
        got = sorted((type(e).__name__, place_of(e)) for e in new
                     if not isinstance(e, (M.Wire, M.WireCross)))
        assert got == want, "pasted with Enter %s, copied from %s (sheet %s to %s)" % (
            got, want, p.sheet_number(src), p.sheet_number(to))
        BC.CHECKED["paste with Enter: where it was copied from" +
                   (" (another sheet)" if to is not src else "")] += 1
        if cut:
            now = sorted(BC.moved_names(new))
            assert now == kept, "a cut pasted lost what it had: %s, cut %s" % (
                [x for x in kept if x not in now][:4], len(kept))
            BC.CHECKED["Cut, then Paste: names, typed tags and devices kept"] += 1
            # (an automatic tag pasted on another page names that page at once; it kept page
            # 43's X4303 on page 12, the sweep, 0.38, seed 11103, step 2939)
            page = str(tags_mod.tag_page(p, to))
            w = tags_mod.digits(p)
            for e in new:
                if not isinstance(e, M.Insert) or not tags_mod.is_device(e) or \
                        tags_mod.locked(e):
                    continue
                got = tags_mod.split(e.attrs.get("TAG", ""), tags_mod.tag_prefix(p, e), w)
                if got is not None and got[0] != "" and page != "":
                    assert str(got[0]).lower() == page.lower(), \
                        "a device cut and pasted on page %s kept %s" % (
                        page, e.attrs.get("TAG"))
                    BC.CHECKED["Cut, then Paste on a page: an automatic tag names it"] += 1

    def op_circuit():
        # (0.29: Save circuit on a handful of objects, then Insert circuit, as the owner would:
        # select, Save circuit..., its base point (Enter: the lower left corner, or clicked),
        # a name; Insert circuit..., R and S as wanted, where it goes. What it must have done
        # worked out from the circuit and the project before: BC.circuit_placed)
        ents = some(rnd.randint(1, 8))
        kids = {e.attrs.get("PARENT") for e in s.inserts() if e.attrs.get("PARENT")}
        devs = [e for e in s.inserts() if tags_mod.is_device(e) and e.attrs.get("DEV") in kids]
        if devs and rnd.random() < 0.6:
            # (a device with its contacts on this sheet, as a rung is saved, and maybe one
            # contact without its device)
            dev = rnd.choice(devs)
            ents += [dev] + [e for e in s.inserts()
                             if e.attrs.get("PARENT") == dev.attrs["DEV"] and
                             rnd.random() < 0.8]
        ents = list({e.id: e for e in ents}.values())
        if not ents:
            return
        v.set_selection({e.id for e in ents})
        name = "Battery circuit %d" % rnd.randint(1, 4)
        win.ask_circuit_details = lambda name_="": (name, rnd.choice(["Control", ""]), "")
        # (a name the library has: Replace it? asked, and Yes, as the owner would; unanswered,
        # the question waited forever in the short run, which has no dialog closer, 0.30)
        from unittest import mock
        had = name in win.library.circuits()[0]
        asked = []
        try:
            with mock.patch.object(QMessageBox, "question", side_effect=lambda *a, **k: (
                    asked.append(a) or QMessageBox.Yes)):
                v.run(C.SaveCircuitCmd)
                if rnd.random() < 0.5:
                    v.input_text("")
                else:
                    v.input_text(fmt(pt()))
        finally:
            win.__dict__.pop("ask_circuit_details", None)
        assert bool(asked) == had, "Save circuit %s replacing one of its name" % (
            "asked before" if asked else "didn't ask before")
        BC.CHECKED["Save circuit asks before replacing one of its name"] += had
        finish()
        got = win.library.circuits()[0].get(name)
        assert got is not None, "Save circuit didn't keep %s" % name
        if rnd.random() < 0.3:
            to = rnd.choice(p.sheets)
            if to is not v.sheet():
                v.show_sheet(to.id)
        sh = v.sheet()
        v.set_selection(set())
        before = {"ids": set(sh.entities), "undo": len(p.undo_stack),
                  "devs": {e.attrs.get("DEV") for x in p.sheets for e in x.inserts()},
                  "links": set(wirenums.connectors(p))}
        win.ask_circuit = lambda: got
        mark = asked_mark()
        try:
            win.insert_circuit()
        finally:
            win.__dict__.pop("ask_circuit", None)
        assert isinstance(v.cmd, C.InsertCircuitCmd), "Insert circuit didn't start"
        angle, scale = 0.0, 1.0
        for _i in range(rnd.randint(0, 3)):
            v.input_text("R")
            angle = (angle + 90.0) % 360.0
        if rnd.random() < 0.3:
            scale = rnd.choice([0.5, 2.0, 1.5])
            v.input_text("S")
            v.input_text("%g" % scale)
        at = pt()
        v.input_text(fmt(at))
        assert v.cmd is None, "Insert circuit still running after its point"
        # (and a step of its own after it for each Yes to more digits it asked: its devices
        # past 99 of a letter on the page, as the window's tags_full makes it; 0.31.1, seed
        # 607, step 47: LT201-LT299 taken, Three-digit tag counts)
        before["yes"] = yes = yes_since(mark)
        BC.circuit_placed(p, sh, got, at, angle, scale, before)
        if yes:
            BC.CHECKED["circuit placed: Yes to more digits a step of its own"] += 1
        if rnd.random() < 0.2:
            for _i in range(yes):
                p.undo()
            p.undo()
            assert set(sh.entities) == before["ids"], "Undo left part of the circuit"
            BC.CHECKED["circuit undone in one step"] += 1

    def placed_udts(sh):
        # (a sheet's placed UDTs with a member left, in the order of their objects: their
        # group ids are random, and picking among them in that order made a seed's run
        # differ from one time to the next)
        return sorted((g for g in sh.udts if UDT.members(sh, g)),
                      key=lambda g: min(e.id for e in UDT.members(sh, g).values()))

    def udt_intact(sh, gid):
        # (a placed UDT as it was placed or rebuilt: every member there, none changed by hand,
        # nothing else in its box; random steps may have moved, erased or drawn over it since,
        # and then what it must be can't be worked out from its UDT alone)
        inst = sh.udts.get(gid)
        if inst is None:
            return False
        u = UDT.type_of(sh, inst)
        have = UDT.members(sh, gid)
        if set(have) != set(inst["members"]):
            return False
        # (a member of its choices erased or left by hand is kept as gone, not put back: a
        # copy of it has no such member at all, so all of its members are there, and still it
        # isn't as its UDT draws it; the long battery, 0.30, seed 5251: a copy of a copy
        # whose L3 wire from the disconnect had been erased)
        ch = u.choices(inst["choices"])
        if any(u.member(r) is not None and u.is_active(u.member(r), ch)
               for r in inst.get("gone", ())):
            return False
        bb = None
        for e in have.values():
            bb = G.bbox_union(bb, e.bbox())
        ids = set(inst["members"].values())
        if any(e.id not in ids for e in sh.query(bb)):
            return False
        names = UDT._names(p, u)
        for r, e in have.items():
            m = u.member(r)
            if m is None or UDT.hand_edited(e, UDT.expected(p, u, m, inst["at"], inst["angle"],
                                                           inst["scale"], names),
                                            {x["attr"] for x in inst["ratings"]}):
                return False
        return True

    def udt_place(sh, u, at, turns, scale):
        hp, volts = rnd.choice(sorted(BC.FLC_CHECK))
        choices = {x["name"]: rnd.choice(x["alternatives"]) for x in u.slots
                   if rnd.random() < 0.7}
        before = set(sh.udts)
        n_undo = len(p.undo_stack)
        asked = asked_mark()
        # (its terminals' strip, as the owner picks it in Insert UDT: none yet, one of the
        # project's, or a new one; 0.30, Nov 27 2026)
        strip = None
        if UDT.has_terminals(u):
            have = [t for t, _n in UDT.strip_tags(p)]
            strip = rnd.choice(["", UDT.new_strip_tag(p, sh)] + have[:3])
        strip_was = BC.strip_numbers(p, strip) if strip else None
        strip_devs = set(BC._strip_devices(p, strip)) if strip else set()
        win.ask_udt = lambda: (u, choices, {"HP": hp, "VOLTS": volts}, strip)
        try:
            win.insert_udt()
        finally:
            win.__dict__.pop("ask_udt", None)
        assert isinstance(v.cmd, C.InsertUdtCmd), "Insert UDT didn't start"
        for _i in range(turns):
            v.input_text("R")
        if scale != 1.0:
            v.input_text("S")
            v.input_text("%.12g" % scale)
        v.input_text(fmt(at))
        assert v.cmd is None, "Insert UDT still running after its point"
        new = set(sh.udts) - before
        # (and a step of its own for each Yes to more digits it asked: its wires past 99 on a
        # page, 0.31; the long battery, seed 5482, step 239: Three-digit wire numbers)
        yes = yes_since(asked)
        assert len(new) == 1 and len(p.undo_stack) == n_undo + 1 + yes, (new, n_undo)
        if yes:
            BC.CHECKED["UDT placed: Yes to more digits a step of its own"] += 1
        gid = new.pop()
        inst = sh.udts[gid]
        # (the scale as typed, to 12 digits: a sheet's 49.00000000000001 is typed 49; the
        # sweep, 0.32, seed 6005)
        assert (inst["angle"], inst["scale"]) == ((90.0 * turns) % 360.0,
                                                   float("%.12g" % scale)), inst
        if udt_intact(sh, gid):
            BC.udt_motor_circuit(p, sh, UDT.type_of(sh, inst), inst)
        if strip is not None:
            BC.udt_strip(p, sh, gid, strip, strip_was, strip_devs)
        BC.udt_standard(p, sh, gid, lib)
        return gid

    def udt_copy(sh, gid):
        # (the owner, Nov 27 2026: "Copy/paste of a placed UDT makes a new instance": the
        # Copy command, Ctrl+C and Ctrl+V to a point, or Ctrl+V and Enter on another sheet)
        from PySide6.QtCore import Qt
        QTest = _qt()[3]
        ids = {e.id for e in UDT.members(sh, gid).values()}
        if not ids:
            return
        was = BC.udt_snapshot(p, sh, gid)
        intact = udt_intact(sh, gid)
        how = rnd.choice(["copy", "paste", "paste in place"])
        k = sh.k()
        to = sh
        if how == "paste in place":
            to = rnd.choice(p.sheets)
        o = clear_of_drawing(k) if how != "paste in place" else None
        if how != "paste in place" and o is None:
            return
        v.set_selection(ids)
        if how == "copy":
            # (from a point of it a person snaps to, a symbol's insertion point, not the corner
            # of its extents: that corner, off the grid by its texts, put the copy off the
            # grid, and a run of its wire dragged across the sheet later passed 0.006" from an
            # unrelated terminal's pin, the long battery, 0.31, seed 5532, step 698)
            base = min((sh.entities[i].pos for i in ids
                        if isinstance(sh.entities[i], M.Insert)), default=None)
            if base is None:
                bb = None
                for i in ids:
                    bb = G.bbox_union(bb, sh.entities[i].bbox())
                base = (bb[0], bb[1])
            doc = norm(p.to_dict())
            msgs = []
            v.messaged.connect(msgs.append)
            try:
                v.run(C.CopyCmd)
                type_in(v, fmt(base), fmt(o))
                finish()
            finally:
                v.messaged.disconnect(msgs.append)
            if any("would pass through pin" in m for m in msgs):
                # (refused: a copy leaves no wire's run through a pin, as Move and paste do;
                # the long battery, 0.37, seed 8773, step 1463. Worked out here: a wire of the
                # copy, where it would go, runs through a pin of a symbol of the sheet or of the
                # copy, not at its ends; and nothing changed)
                assert norm(p.to_dict()) == doc, "copy refused, yet the drawing changed"
                tol = 1e-6 * max(1.0, k)
                dx, dy = o[0] - base[0], o[1] - base[1]
                pins = [q for x in sh.inserts() for _n, q in x.pin_points()] + [
                    (q[0] + dx, q[1] + dy) for i in ids if isinstance(sh.entities[i], M.Insert)
                    for _n, q in sh.entities[i].pin_points()]
                hit = any(G.dist_to_segment(q, a, b) <= tol and all(
                    G.dist(q, y) > tol for y in (pts[0], pts[-1]))
                    for i in ids if isinstance(sh.entities[i], M.Wire)
                    for pts in ([(x + dx, y + dy) for x, y in sh.entities[i].points],)
                    for a, b in zip(pts, pts[1:]) for q in pins)
                assert hit, "copy refused through a pin, yet no wire of it runs through one"
                BC.CHECKED["UDT copy refused: a wire's run through a pin"] += 1
                return
        else:
            if not win.copy_clip():
                return
            if to is not sh:
                v.show_sheet(to.id)
            doc = norm(p.to_dict())
            msgs = []
            v.messaged.connect(msgs.append)
            try:
                win.paste()
                assert isinstance(v.cmd, C.PasteCmd), "Ctrl+V didn't start pasting"
                if how == "paste":
                    type_in(v, fmt(o))
                else:
                    QTest.keyClick(v, Qt.Key_Return)
                finish()
            finally:
                v.messaged.disconnect(msgs.append)
            if how == "paste in place" and any("would lie on top of" in m for m in msgs):
                # (refused: a pasted wire would lie along a wire there, two wires drawn as one;
                # the owner, Dec 10 2026, "Refuse and say why". Pasted in place onto its own
                # sheet, its wires lie on the originals. Worked out here: a wire of it, where
                # it was, runs along a wire of that sheet; and nothing changed)
                assert norm(p.to_dict()) == doc, "paste in place refused, yet the drawing changed"
                tol = 1e-6 * max(1.0, k)
                hit = any(BC.runs_along(sh.entities[i].points, w.points, tol)
                          for i in ids if isinstance(sh.entities[i], M.Wire)
                          for w in to.wires())
                assert hit, "paste in place refused along a wire, yet none lies along one"
                BC.CHECKED["UDT paste in place refused: a wire along a wire"] += 1
                if to is not sh:
                    v.show_sheet(sh.id)
                return
            if how == "paste in place" and any("would pass through pin" in m for m in msgs):
                # (refused: a paste leaves no wire's run through a pin, as Move, the owner,
                # Dec 4 2026; main's sweep, Dec 9 2026, seed 8804, step 1321. Worked out
                # here: a wire of it, where it was, runs through a pin of a symbol on that
                # sheet or of its own, not at its ends; and nothing changed)
                assert norm(p.to_dict()) == doc, "paste in place refused, yet the drawing changed"
                tol = 1e-6 * max(1.0, k)
                pins = [q for x in list(to.inserts()) + [sh.entities[i] for i in ids
                                                          if isinstance(sh.entities[i], M.Insert)]
                        for _n, q in x.pin_points()]
                hit = any(G.dist_to_segment(q, a, b) <= tol and all(
                    G.dist(q, y) > tol for y in (w.points[0], w.points[-1]))
                    for i in ids if isinstance(sh.entities[i], M.Wire)
                    for w in (sh.entities[i],) for a, b in zip(w.points, w.points[1:])
                    for q in pins)
                assert hit, "paste in place refused through a pin, yet no wire runs through one"
                BC.CHECKED["UDT paste in place refused: a wire's run through a pin"] += 1
                return
        new = [g for g in to.udts if g not in was["gids"]]
        if not any(isinstance(sh.entities.get(i), M.Insert) for i in ids):
            # (its symbols all erased by hand, wires left: those copy as plain wires, as a
            # copy of part of its symbols does; seed 5807)
            assert not new, "%s of a placed UDT with no symbol made a placed UDT" % how
            BC.CHECKED["UDT copied: with no symbol left, plain wires"] += 1
            return
        assert len(new) == 1, "%s of a placed UDT made %d placed UDTs" % (how, len(new))
        BC.udt_copied(p, sh, was, to, new[0], intact)
        if intact and udt_intact(to, new[0]):
            inst = to.udts[new[0]]
            BC.udt_motor_circuit(p, to, UDT.type_of(to, inst), inst)
            BC.CHECKED["UDT copy: wired as its UDT draws it"] += 1
        if to is sh and how == "paste in place":
            # (pasted onto the original itself: two placed UDTs drawn one over the other, each
            # edit of one touching the other's wires; undone, as a user who did it would, so
            # the checks of the others left alone keep their meaning)
            p.undo()
            assert new[0] not in sh.udts and was["inst"]["id"] in sh.udts, \
                "Undo didn't take back the paste of a placed UDT"
            BC.CHECKED["UDT pasted onto itself, undone"] += 1
        if to is not sh:
            v.show_sheet(sh.id)

    def udt_answer(sh, gid, all_=False, replace=False):
        inst = sh.udts[gid]
        u = UDT.type_of(sh, inst)
        choices = {x["name"]: rnd.choice(x["alternatives"]) for x in u.slots}
        values = {}
        if rnd.random() < 0.6:
            values["HP"], values["VOLTS"] = rnd.choice(sorted(BC.FLC_CHECK))
        overrides = {}
        if rnd.random() < 0.3 and inst["ratings"]:
            r = rnd.choice(inst["ratings"])
            overrides[r["role"]] = {r["attr"]: rnd.choice(["", "7", "40A", "18.5"])}
        return {"choices": choices, "values": values, "overrides": overrides, "all": all_,
                "replace": replace}

    def op_udt():
        # (0.30: UDTs, as the owner would: Insert UDT... with its choices and values picked, R
        # turns and a scale, where it goes; then UDT properties... on a placed one (a choice,
        # a value, a rating typed over), applied to all of its UDT or not, Detach UDT, Update
        # from UDT... What each must have done worked out from the UDT's drawing and the NEC
        # values typed again in the checks: BC.udt_motor_circuit)
        sh = v.sheet()
        k = sh.k()
        mine = placed_udts(sh)
        if not mine or rnd.random() < 0.4:
            o = clear_of_drawing(k)
            if o is None:
                return
            u = rnd.choice(sorted(lib.udts()[0].values(), key=lambda x: x.name))
            udt_place(sh, u, o, rnd.randint(0, 3), 1.0 if rnd.random() < 0.7 else k)
            return
        gid = rnd.choice(mine)
        inst = sh.udts[gid]
        how = rnd.choice(["props", "props", "props", "all", "detach", "update", "copy"])
        if how == "copy":
            udt_copy(sh, gid)
            return
        if how == "detach":
            v.set_selection({rnd.choice(list(UDT.members(sh, gid).values())).id})
            ids = set(sh.entities)
            assert win.detach_udt() == 1
            assert gid not in sh.udts and set(sh.entities) == ids, "Detach UDT changed objects"
            BC.CHECKED["UDT detached, nothing else changed"] += 1
            return
        if how == "update":
            v.set_selection({rnd.choice(list(UDT.members(sh, gid).values())).id})
            win.confirm_udt_changes = lambda title, intro, plans, *a, **kw: (plans, {})
            try:
                win.update_from_udt()
            finally:
                win.__dict__.pop("confirm_udt_changes", None)
            # (in the project's symbols: an IEC project's IEC ones, as Insert UDT puts them)
            assert gid not in sh.udts or sh.udts[gid]["type"] == win.udt_for_project(
                p, lib.udts()[0][inst["udt"]]).key(), "Update from UDT left it as it was"
            return
        if how == "all":
            same = [g for g in mine if sh.udts[g]["udt"] == inst["udt"] and g != gid]
            if not same:
                o = clear_of_drawing(k)
                if o is None:
                    return
                same = [udt_place(sh, UDT.type_of(sh, inst), o, rnd.randint(0, 3), 1.0)]
        others = [g for g in placed_udts(sh) if g != gid]
        was = {g: {i: sh.entities[i].to_dict() for i in sh.udts[g]["members"].values()
                   if i in sh.entities} for g in others}
        intact = udt_intact(sh, gid)
        answer = udt_answer(sh, gid, how == "all", how == "all" and rnd.random() < 0.5)
        v.set_selection({rnd.choice(list(UDT.members(sh, gid).values())).id})
        win.ask_udt_properties = lambda *a: answer
        win.confirm_udt_changes = lambda title, intro, plans, *a, **kw: (plans, {})
        n_undo = len(p.undo_stack)
        mark = asked_mark()
        page = p.sheet_number(sh)
        try:
            win.udt_properties()
        finally:
            win.__dict__.pop("ask_udt_properties", None)
            win.__dict__.pop("confirm_udt_changes", None)
        # (a Yes to more digits it asked is a step of its own after it, 0.31: the checks
        # below that read its one step are then left out)
        assert len(p.undo_stack) <= n_undo + 1 + yes_since(mark), \
            "UDT properties took more than one step"
        inst = sh.udts.get(gid)
        if inst is None:
            return
        for sl, alt in answer["choices"].items():
            assert inst["choices"][sl] == alt, (sl, alt, inst["choices"])
        if intact and len(p.undo_stack) == n_undo + 1:
            BC.udt_motor_circuit(p, sh, UDT.type_of(sh, inst), inst)
            BC.CHECKED["UDT rebuilt in place"] += 1
        # (the owner's rule: values and ratings change the others only when asked)
        hp = answer["values"].get("HP")
        if p.sheet_number(sh) != page:
            # (the parts it put down grew the bill of materials, whose pages are before this
            # sheet: the sheet renumbered, every tag and wire number on it follows its page;
            # the battery, 0.32.3, seed 7101, step 1979)
            BC.CHECKED["UDT: its sheet renumbered by a report grown, the others not compared"] += 1
            return
        for g in others:
            if g not in sh.udts:
                continue
            now = {i: sh.entities[i].to_dict() for i in sh.udts[g]["members"].values()
                   if i in sh.entities}
            if not answer["all"] or sh.udts[g]["udt"] != sh.udts[gid]["udt"]:
                # (as they were; only a wire of theirs under a symbol the rebuild put down is
                # cut by it, as any symbol placed on a wire cuts it)
                if len(p.undo_stack) == n_undo + 1 and \
                        BC.udt_others_alone(sh, p.undo_stack[-1], was[g], now,
                                             auto=bool(p.settings.get("tags_auto")),
                                             project=p):
                    BC.CHECKED["UDT: another's wire under a symbol put down, cut"] += 1
                assert len(p.undo_stack) == n_undo + 1 or now == was[g], \
                    "UDT properties changed another placed UDT"
                BC.CHECKED["UDT: the others left alone"] += 1
            elif hp:
                assert sh.udts[g]["values"]["HP"] == hp, "applied to all: HP not given"
                BC.CHECKED["UDT: applied to all"] += 1

    def op_udt_copy():
        # (0.30) a placed UDT copied, as the owner would (udt_copy); one placed first when the
        # sheet has none
        sh = v.sheet()
        mine = placed_udts(sh)
        if not mine:
            o = clear_of_drawing(sh.k())
            if o is None:
                return
            u = rnd.choice(sorted(lib.udts()[0].values(), key=lambda x: x.name))
            mine = [udt_place(sh, u, o, rnd.randint(0, 3), 1.0)]
        udt_copy(sh, rnd.choice(mine))

    def op_same_name_pins():
        # a symbol with two pins of one name, a wire on each pin, off on its own; moved,
        # scooted or turned through the commands: every pin keeps its wire
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, two_gnd, {})
        v.input_text(fmt(o))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1:
            return
        e = new[0]
        for _n, q in e.pin_points():
            out = -1.0 if q[0] < e.pos[0] + 0.5 * k else 1.0
            v.run(C.WireCmd)
            type_in(v, fmt(q), fmt((q[0] + out * k, q[1])))
            finish()
        e = s.entities[e.id]
        if not all(any(w.touches(q) for w in s.wires()) for _n, q in e.pin_points()):
            return                              # (a wire refused: nothing to check)
        how = rnd.choice(["move", "scoot", "rotate"])
        v.set_selection({e.id})
        if how == "move":
            v.run(C.MoveCmd)
            type_in(v, fmt(e.pos), fmt((e.pos[0] + 0.5 * k, e.pos[1] + 1.0 * k)))
        elif how == "scoot":
            v.run(C.ScootCmd)
            q = e.pin_points()[0][1]
            type_in(v, fmt(q), fmt((q[0], q[1] + 0.5 * k)))
        else:
            v.run(C.RotateCmd)
            type_in(v, fmt(e.pos), "90")
        finish()
        e = s.entities.get(e.id)
        if e is None:
            return
        left = [(n, q) for n, q in e.pin_points() if not any(w.touches(q) for w in s.wires())]
        assert not left, "%s: pins left without their wire: %s" % (how, left)
        BC.CHECKED["two pins of one name keep their wires"] += 1

    def op_run_props():
        # a DIN rail's or wire duct's Properties window, as a double-click opens it (with other
        # pieces of its kind selected, all of them can take the size): a random width, depth,
        # profile, length and part
        from PySide6.QtWidgets import QDialog
        from kanzonascad import dialogs
        runs = [e for e in s.entities.values() if isinstance(e, M.Run)]
        if not runs:
            return
        e = rnd.choice(runs)
        same = [o for o in runs if type(o) is type(e)]
        v.set_selection({o.id for o in rnd.sample(same, min(len(same), rnd.randint(1, 3)))}
                        | {e.id})

        def answer(dlg):
            if dlg.rail:
                dlg.profile.setCurrentIndex(rnd.randrange(dlg.profile.count()))
                if rnd.random() < 0.3:
                    # (0.39.8: Hidden behind parts switched)
                    dlg.behind.setChecked(not dlg.behind.isChecked())
            else:
                dlg.width.setValue(rnd.choice([1.0, 1.5, 2.0, 3.0, 4.0, 0.75]))
                dlg.depth.setValue(rnd.choice([2.0, 3.0, 4.0, 5.0]))
            if rnd.random() < 0.3:
                dlg.length.setValue(rnd.choice([1.0, 6.0, 12.0, 30.0]))
            dlg.edits["CAT"].setText(rnd.choice(["", "F2X3LG6", "PN-%d" % rnd.randint(1, 9)]))
            if dlg.all is not None:
                dlg.all.setChecked(rnd.random() < 0.7)
            return QDialog.Accepted
        # (a panel jumper is a run too, with a window of its own: left unanswered it waited
        # for a click and the quick battery never ended, #261's seeds 11 and 12)
        typed = {}

        def answer_jumper(dlg):
            typed["poles"] = rnd.randint(2, 12)
            dlg.poles.setValue(typed["poles"])
            if rnd.random() < 0.3:
                dlg.pitch.setText(rnd.choice(["0.2", "5.2mm", "0.25"]))
            if rnd.random() < 0.3:
                dlg.width.setText(rnd.choice(["0.2", "0.15", "6mm"]))
            typed["CAT"] = rnd.choice(["", "FBS 2-5", "PN-%d" % rnd.randint(1, 9)])
            dlg.edits["CAT"].setText(typed["CAT"])
            if dlg.all is not None:
                dlg.all.setChecked(rnd.random() < 0.7)
            return QDialog.Accepted
        real = dialogs.RunPropertiesDialog.exec
        real_jumper = dialogs.JumperPropertiesDialog.exec
        dialogs.RunPropertiesDialog.exec = answer
        dialogs.JumperPropertiesDialog.exec = answer_jumper
        try:
            win.edit_attributes(e)
        finally:
            dialogs.RunPropertiesDialog.exec = real
            dialogs.JumperPropertiesDialog.exec = real_jumper
        if typed:
            got = s.entities.get(e.id)
            assert got is not None and got.poles() == typed["poles"], \
                "a jumper given %d poles in its Properties has %s" % (
                    typed["poles"], got.poles() if got is not None else "gone")
            if typed["CAT"]:
                assert got.attrs.get("CAT") == typed["CAT"], (got.attrs.get("CAT"), typed)
            BC.CHECKED["a jumper's Properties window: its poles and part"] += 1

    def op_round_trip():
        # drawing slop: drawn objects moved away and back, or turned 90 degrees four times
        # about one point, through the commands, end exactly where they were
        kinds = (M.Line, M.Polyline, M.Circle, M.Arc, M.Text, M.MText, M.Hatch, M.Dimension,
                 M.Leader)
        ents = [e for e in s.entities.values() if isinstance(e, kinds)]
        if not ents:
            return
        pick = rnd.sample(ents, min(len(ents), rnd.randint(1, 4)))
        before = {e.id: e for e in pick}
        pulled = {}
        if rnd.random() < 0.5:
            d = (rnd.choice([0.1, 1.1, -2.7, 0.3]), rnd.choice([0.7, -0.35, 1.9]))
            for n, (dx, dy) in enumerate((d, (-d[0], -d[1]))):
                msgs = []
                v.messaged.connect(msgs.append)
                doc = norm(p.to_dict())
                there = {i: s.entities.get(i) for i in before}
                try:
                    v.set_selection(set(before))
                    v.run(C.MoveCmd)
                    type_in(v, "0,0", fmt((dx, dy)))
                    finish()
                finally:
                    v.messaged.disconnect(msgs.append)
                if any("would pass through pin" in m for m in msgs):
                    # (refused: Move leaves no wire's run through a pin, the owner, Dec 4
                    # 2026, "B"; nor brings one back where it ran through one before, which
                    # the step away left behind: the sweep, 0.33, seed 6803, step 464, a wire
                    # ending on a terminal's pin 2 past its pin 1. Worked out here: a wire
                    # moved as typed runs through a pin it didn't touch where it was, and
                    # nothing changed)
                    assert norm(p.to_dict()) == doc, "Move refused, yet the drawing changed"
                    pins = [q for x in s.inserts() for _n, q in x.pin_points()]
                    tol = 1e-6 * max(1.0, s.k())

                    def through(pts, q, ends=True):
                        return any(G.dist_to_segment(q, a, b) <= tol
                                   for a, b in zip(pts, pts[1:])) and (
                            ends or all(G.dist(q, y) > tol for y in (pts[0], pts[-1])))
                    hit = False
                    for i, w in there.items():
                        if not isinstance(w, M.Wire):
                            continue
                        moved = [(x + dx, y + dy) for x, y in w.points]
                        hit = hit or any(through(moved, q, False) and not through(w.points, q)
                                         for q in pins)
                    assert hit, "Move refused through a pin, yet no wire moved runs through one"
                    BC.CHECKED["round trip: a move through a pin refused (%s)" % (
                        "back" if n else "away")] += 1
                    return
                if n == 0:
                    pulled = pulled_away(before, d)
            what = "moved %s and back" % (d,)
        else:
            c = pt()
            for _k in range(4):
                v.set_selection(set(before))
                v.run(C.RotateCmd)
                type_in(v, fmt(c), "90")
                finish()
            what = "turned 4 x 90 degrees about %s" % (c,)
        for i, e in before.items():
            assert i in s.entities, "%s gone after being %s" % (e.kind, what)
            if i in pulled and pulled[i].to_dict() != e.to_dict():
                # (an end pulled away onto a wire is pulled again on the way back, onto the
                # pin it was on: where it was is right too; the long battery, 0.34, seed 7071,
                # step 316: an end on a pin pulled 0.00625" onto a wire, then back onto its pin)
                try:
                    BC.same_place(e, s.entities[i], what)
                    BC.CHECKED["round trip: an end pulled away, pulled back where it was"] += 1
                    continue
                except AssertionError:
                    pass                # (not where it was: it must be its pulled shape)
            BC.same_place(pulled.get(i, e), s.entities[i], what)
        BC.CHECKED["round trip"] += 1

    def pulled_away(before, d):
        """{wire id: where it must come back to} for the wires of before (moved by d) whose
        end Move pulled onto a pin or wire under PULL away (wires.pull_on, the owner's rule: a
        gap of a few thousandths is never meant), its corner sliding with it: moved back, each
        lands where its pulled shape, moved back whole, is (the sweep, 0.33, seed 7911, step
        1570: an end moved 0.0044" from a slanted wire's run was put on it). Asserts that
        every other point moved exactly by d and that a pulled end is on something."""
        from kanzonascad.wires import PULL, near_misses
        tol = 1e-6 * max(1.0, s.k())
        out = {}
        for i, e in before.items():
            now = s.entities.get(i)
            if not isinstance(e, M.Wire) or not isinstance(now, M.Wire) or \
                    len(now.points) != len(e.points):
                continue
            want = [(x + d[0], y + d[1]) for x, y in e.points]
            off = [j for j, (a, b) in enumerate(zip(want, now.points)) if G.dist(a, b) > tol]
            if not off:
                continue
            ends = [j for j in (0, len(want) - 1) if j in off]
            assert ends and all(j in ends or j in (1, len(want) - 2) for j in off) and all(
                G.dist(want[j], now.points[j]) < PULL * s.k() + tol for j in off), \
                "wire %d moved by %s, yet its points %s aren't where they were moved: %s" % (
                    i, d, off, now.points)
            for j in ends:
                q = now.points[j]
                on = any(G.dist(q, x) <= tol for ins in s.inserts() for _n, x in ins.pin_points()) or \
                    any(o.id != i and o.touches(q) for o in s.query(
                        (q[0] - tol, q[1] - tol, q[0] + tol, q[1] + tol)) if isinstance(o, M.Wire))
                assert on and not near_misses(s, [q]), \
                    "wire %d's end %s moved off by %s, onto nothing" % (i, q, d)
            out[i] = e.copy(points=[(x - d[0], y - d[1]) for x, y in now.points])
            BC.CHECKED["round trip: a moved end pulled onto a pin or wire"] += 1
        return out

    def op_fit():
        # Fit (the status bar's Scale list: the biggest standard scale the drawing fits at,
        # moved to the middle if need be), or a scale picked from that list
        from kanzonascad import scalefit
        if rnd.random() < 0.3:
            name, val = rnd.choice(scalefit.presets_like(s.scale_name))
            win._set_scale(name, val)
        elif scalefit.fit_for(p, s) is not None:        # (else it opens the Sheet scale window)
            val = scalefit.fit_for(p, s)[1]
            if 1.0 / val > MAX_K:
                BC.CHECKED["Fit past 1:100 left out (drawings kept realistic)"] += 1
                return
            BC.fit_checked(p, s, val, win.fit_scale)

    # ---- sheets of every size, turn and scale, several of them -------------------------------
    def op_world():
        world["o"] = rnd.choice([(0.0, 0.0), (0.0, 0.0), (480.0, -250.0),
                                 (-2400.0, 1700.0), (4000.0, 3000.0)])
        world["k"] = rnd.choice([1.0, 1.0, 1.0, 4.0, 24.0])

    def op_sheet():
        from kanzonascad import scalefit
        what = rnd.random()
        if what < 0.4:
            with p.edit("Sheet size") as ed:
                # (as Sheet properties does: a size of its own marks the sheet as not
                # following the project's)
                ed.sheet_meta(s, size=rnd.choice(sorted(M.SHEET_SIZES)), own_layout=True)
        elif what < 0.7:
            scalefit.rotate(p, s, rnd.random() < 0.5)
        else:
            name, val = rnd.choice(scalefit.presets_like(s.scale_name) + [("", 1 / 24),
                                                                          ("", 1 / 48)])

            def printed():
                # (each paper-sized symbol attribute's height on paper, 0.37.3: the owner,
                # "Both (C)", attributes printed at their block's size on any sheet scale)
                k = s.k() or 1.0
                return {(e.id, n): a["height"] * e.scale / k
                        for e in s.inserts() if e.paper_attrs()
                        for n, _q, _ang, a in e.attr_spots() if n in
                        {b["attr"] for b in e.defn.attr_texts}}

            def block_sized():
                # (worked out from its block, not the drawing: printed at the block's height
                # times its own scale, for a copy placed on this sheet as it is now, with no
                # size of its own)
                k = s.k() or 1.0
                n_ok = 0
                for e in s.inserts():
                    if not e.paper_attrs() or abs((e.label_k or 0.0) - k) > 1e-9 * k:
                        continue
                    spots = {b["attr"]: b["height"] for b in e.defn.attr_texts}
                    for n, _q, _ang, a in e.attr_spots():
                        if n in spots and M.label_size_key(n) not in e.label_sizes:
                            got, want = a["height"] * e.scale / k, spots[n] * e.scale
                            assert abs(got - want) <= 1e-9 * max(1.0, want), \
                                "%s's %s prints %r tall, its block's %r" % (
                                    e.attrs.get("TAG"), n, got, want)
                            n_ok += 1
                return n_ok
            # (0.38.1: text keeps its size on paper or on the drawing, as the project says or
            # the sheet its own; the owner, Dec 15 2026: "a project setting and overridable on
            # a sheet")
            how = rnd.random()
            if how < 0.2:
                with p.edit("Project properties") as ed:
                    ed.project_settings({"paper_text": not p.settings.get("paper_text", True)})
            elif how < 0.4:
                with p.edit("Sheet properties") as ed:
                    ed.sheet_meta(s, paper_text=rnd.choice([True, False, None]))
            own = s.paper_text
            keeps = own if own is not None else bool(p.settings.get("paper_text", True))
            # (0.38.1: an object's own choice, Properties' "When the scale changes", or its
            # block's, Block properties: the owner, Dec 15 2026, "Properties, sheet
            # overridable, and block overridable"), set as a user does
            from kanzonascad import props_panel as PP_
            texty = [e for e in s.entities.values()
                     if isinstance(e, (M.Text, M.MText)) or
                     (isinstance(e, M.Insert) and e.tag_h)]
            if texty and rnd.random() < 0.4:
                pick_ = rnd.sample(texty, min(len(texty), rnd.randint(1, 3)))
                v.set_selection({e.id for e in pick_})
                win.props_fill()
                by_key = {fl.key: fl for _t, fls in PP_.fields_for(win, p, s, pick_)
                          for fl, _v, _x in fls}
                if "keep" in by_key:
                    choice = rnd.choice(["auto", "print", "drawing"])
                    win.props_apply(by_key["keep"], choice)
                    for e in pick_:
                        got_ = s.entities[e.id].keep
                        assert got_ is {"auto": None, "print": True, "drawing": False}[choice], \
                            "When the scale changes set to %s: keep %r" % (choice, got_)
                    BC.CHECKED["When the scale changes set in Properties"] += 1
                v.set_selection(set())
            if rnd.random() < 0.2:
                syms_ = sorted({e.block for e in s.inserts() if e.tag_h and e.defn is not None})
                if syms_:
                    from kanzonascad import library_panel as LP_
                    bn = rnd.choice(syms_)
                    with p.edit("Block properties") as ed:
                        ed.block(LP_.block_with_details(p.blocks[bn], {
                            "keep_text": rnd.choice([None, True, False])})[0])

            def rule_of(e):
                # (worked out from the object, its block and the sheet, not M.own_rule: its own
                # choice, else drawing-sized if imported, else its block's, else the sheet's)
                if e.keep is not None:
                    return e.keep
                if e.fixed:
                    return False
                if isinstance(e, M.Insert) and e.defn is not None and \
                        e.defn.keep_text is not None:
                    return e.defn.keep_text
                return keeps

            def number_hs():
                # (the wire numbers' heights shown: all one, as the sheet's height says)
                return {round(t.height, 9) for t in wirenums.labels(p, s)}
            if rnd.random() < 0.3:
                # (0.38.1: a sheet's own wire number height, the owner, Dec 15 2026: "Overridable
                # on each sheet": its numbers grow by what it grew by)
                before_hs = number_hs()
                paper0 = s.wire_number_height or float(p.settings.get("wire_number_height",
                                                                      0.08))
                b = rnd.choice([0.06, 0.1, 0.15])
                with p.edit("Sheet properties") as ed:
                    ed.sheet_meta(s, wire_number_height=b)
                after_hs = number_hs()
                if len(before_hs) == 1 and len(after_hs) == 1:
                    h0, h1 = next(iter(before_hs)), next(iter(after_hs))
                    assert abs(h1 - h0 * b / paper0) <= 1e-6 * max(1.0, h1), \
                        "wire numbers %r tall with the sheet's own %g, %r with %g before" % (
                            h1, b, h0, paper0)
                    BC.CHECKED["wire numbers at a sheet's own height"] += 1
            k0 = s.k()
            num_was = number_hs()
            was = printed()
            texts = {e.id: (e.height, rule_of(e)) for e in s.entities.values()
                     if isinstance(e, M.Text)}
            tagged = {e.id: (e.tag_h, rule_of(e)) for e in s.inserts() if e.tag_h}
            attr_rule = {e.id: rule_of(e) for e in s.inserts()}
            win._set_scale(name, val)
            f = s.k() / k0
            now = printed()
            num_now = number_hs()
            if len(num_was) == 1 and len(num_now) == 1:
                h0, h1 = next(iter(num_was)), next(iter(num_now))
                want = h0 * f if keeps else h0
                assert abs(h1 - want) <= 1e-6 * max(1.0, want), \
                    "wire numbers %r tall at the new scale, not %r (text keeps its size %s)" % (
                        h1, want, "on paper" if keeps else "on the drawing")
                BC.CHECKED["wire numbers at a new scale as its text (%s)" % (
                    "on paper" if keeps else "on the drawing")] += 1
            for key, h in was.items():
                if key in now:
                    r_ = attr_rule.get(key[0], keeps)
                    want = h if r_ else h / f
                    assert abs(now[key] - want) <= 1e-9 * max(1.0, want), \
                        "a symbol's attribute printed %r tall, %r before the new scale " \
                        "(keeps its size %s)" % (now[key], h, "on paper" if r_ else
                                                 "on the drawing")
            for i, (h, r_) in texts.items():
                e = s.entities.get(i)
                if e is not None:
                    want = h * f if r_ else h
                    assert abs(e.height - want) <= 1e-9 * max(1.0, want), \
                        "a text %r tall at the new scale, not %r (keeps its size %s; %s)" % (
                            e.height, want, "on paper" if r_ else "in the drawing",
                            "its own" if e.keep is not None else "the sheet's"
                            if own is not None else "the project's")
                    if r_ != keeps:
                        BC.CHECKED["text at a new scale as its own or its block's choice"] += 1
            for i, (h, r_) in tagged.items():
                e = s.entities.get(i)
                if e is not None and e.tag_h:
                    want = h * f if r_ else h
                    assert abs(e.tag_h - want) <= 1e-9 * max(1.0, want), \
                        "%s's tag %r tall at the new scale, not %r (keeps its size %s)" % (
                            e.attrs.get("TAG"), e.tag_h, want,
                            "printed" if r_ else "in the drawing")
                    if r_ != keeps:
                        BC.CHECKED["a tag at a new scale as its own or its block's choice"] += 1
            if was or texts:
                BC.CHECKED["text at a new scale as the %s says (%s)" % (
                    "sheet" if own is not None else "project",
                    "on paper" if keeps else "on the drawing")] += 1
            if was and keeps:
                BC.CHECKED["symbol attributes print the same size at a new scale"] += 1
            if block_sized():
                BC.CHECKED["symbol attributes print at their block's size"] += 1

    def op_tag_digits():
        # (0.30.x, the owner: past 99 devices of a letter on a page the project is asked to
        # switch to three-digit counts) a new sheet with 99 pilot lights, then the 100th placed
        # as a person does: asked once; Yes retags the project (pages and counts kept, locked
        # tags as typed, one Undo step), No leaves it LT? with no tag read as another page's.
        # In a project already switched, Project properties sets two digits again when every
        # count fits (else says so and keeps three)
        nonlocal s
        from unittest import mock
        from kanzonascad import dialogs
        if tags_mod.digits(p) == 3:
            over = tags_mod.digits_fit(p, 2)
            warned = []

            def exec_(dlg):
                from PySide6.QtWidgets import QComboBox
                box = dlg.findChild(QComboBox, "tag_digits")
                box.setCurrentIndex(box.findData(2))
                return QDialog.Accepted
            with mock.patch.object(dialogs.QDialog, "exec", exec_), \
                    mock.patch.object(QMessageBox, "warning",
                                      side_effect=lambda *a: warned.append(a)):
                win.project_properties(1)
            if over:
                assert warned and tags_mod.digits(p) == 3, "back to two digits past 99"
                BC.CHECKED["tag digits: kept at three past 99"] += 1
            else:
                assert not warned and tags_mod.digits(p) == 2, "not back to two digits"
                for sh in p.sheets:
                    if sh.id in digit_sheets:
                        BC.tag_digits_right(p, sh)
                BC.CHECKED["tag digits: back to two"] += 1
            return
        if len(p.sheets) < 8:
            win.add_sheet()
            s = v.sheet()
            digit_sheets.add(s.id)
        elif s is p.title_block or s.kind == "panel":
            return
        page = BC.tag_page(p, s)
        light = lib.get("symbol", "Pilot light")
        pre = tags_mod.prefix_for(p, light)
        with p.edit("99 pilot lights") as ed:
            d = M.ensure_block(ed, p, light)
            name = d.name
            for i in range(99 - len(tags_mod.used_counts(p, pre, page))):
                ed.add(s, M.Insert(d.name, (1.0 + (i % 11) * 1.2, 1.0 + (i // 11) * 0.9),
                                   defn=d, attrs=tags_mod.new_attrs(p, s, d, {})))
        mine = {e.id for e in s.inserts() if e.block == name}
        before = {(sh.id, e.id): (e.attrs.get("TAG"), tags_mod.locked(e),
                                  tags_mod.split(e.attrs.get("TAG", ""),
                                                 tags_mod.tag_prefix(p, e)))
                  for sh in p.sheets for e in sh.inserts() if tags_mod.is_device(e)}
        n_asked, steps = len(asked_digits), len(p.undo_stack)
        was_page = {sh.id: p.sheet_number(sh) for sh in p.sheets}
        # (No said before in this project: not asked again, said)
        declined = 3 in getattr(p, "tag_digits_declined", set())
        v.run(C.InsertCmd, light, {})
        v.input_text(fmt((14.5, 10.0)))
        finish()
        new = [e for e in s.inserts() if (s.id, e.id) not in before and tags_mod.is_device(e)]
        mine |= {e.id for e in new}
        # (its page now: the 100th device can grow a bill of materials before it by a page, and
        # the sheet's page with it; the sweep, 0.33, seed 7912, step 289: page 16 became 17)
        page = BC.tag_page(p, s)
        # (Number tags automatically: the page's devices numbered in its order, the 100th in
        # that order the one left out or given the next count, not always the one placed;
        # BC.tags_in_order checks the order after the step; the exhaustive battery, 0.36.10,
        # seed 3610001, steps 557 and 1930: LT301)
        auto = bool(p.settings.get("tags_auto"))

        def untagged():
            # (but one locked with no tag before the step: numbering leaves a locked tag as it
            # is, blank too; the sweep, 0.39, seed 12903, step 2609: a pilot light of the
            # page locked blank, two without a tag after No)
            return [eid for eid in mine if eid in s.entities and
                    "TAG" not in s.entities[eid].attrs and
                    not before.get((s.id, eid), (None, False))[1]]
        assert len(new) == 1 and len(asked_digits) == n_asked + (0 if declined else 1), \
            "the 100th %s: asked %d times" % (pre, len(asked_digits) - n_asked)
        BC.CHECKED["tag digits: the 100th asks once" if not declined else
                   "tag digits: No said before, not asked again"] += 1
        if not declined and asked_digits[-1][1]:
            assert tags_mod.digits(p) == 3 and len(p.undo_stack) == steps + 2, \
                "Yes didn't switch to three digits in a step of its own"
            # (the new device takes the lowest count of its page free in three digits, worked
            # out from every other tag on the project: past the 99, or one a tag typed in two
            # digits held and no longer does, P301 locked reads as no count in three; the
            # long battery, 0.31, seed 5513, step 732: P3001)
            mine_tag = s.entities[new[0].id].attrs.get("TAG", "")
            got = tags_mod.split(mine_tag, pre, 3)
            taken = set()
            for sh in p.sheets:
                for x in sh.inserts():
                    c = tags_mod.split(x.attrs.get("TAG", ""), pre, 3)
                    if x.id != new[0].id or sh is not s:
                        if c and c[0] == page:
                            taken.add(c[1])
            assert got is not None and got[0] == page and (auto or got[1] not in taken and
                                                          all(c in taken for c in range(1, got[1]))), \
                "the 100th is %s, not the lowest free count of page %s" % (mine_tag, page)
            assert not untagged(), "after Yes, %d of the 100 without a tag" % len(untagged())
            for (sid, eid), (tag, lock, got) in before.items():
                e = p.sheet_by_id(sid).entities[eid]
                here = p.sheet_number(p.sheet_by_id(sid))
                if lock or (not auto and tag and not tag.endswith("?") and
                            (got is None or got[0] != was_page.get(sid))):
                    assert e.attrs.get("TAG") == tag, "a typed tag %s changed" % tag
                elif got is not None:
                    # (a tag of its sheet's page follows the page; another keeps its own)
                    # (with automatic tags, every one its sheet's page now, none on a page
                    # numbered in Roman numerals, K3; the sweep, 0.36.10, seed 9401, step 651)
                    # (automatic tags number schematic pages only: a device on a panel
                    # or report sheet keeps its tag as without them; nightly, seed
                    # 202612172, step 1827: S7 on a bill of materials, page 8)
                    sh_ = p.sheet_by_id(sid)
                    numbered = sh_.kind != "panel" and not getattr(sh_, "report", None) and \
                        sh_ is not p.title_block
                    want = BC.tag_page(p, sh_) if auto and numbered else \
                        here if got[0] == was_page.get(sid) else got[0]
                    now = tags_mod.split(e.attrs.get("TAG", ""), tags_mod.tag_prefix(p, e), 3)
                    assert now is not None and now[0] == want, \
                        "%s became %s" % (tag, e.attrs.get("TAG"))
            BC.tag_digits_right(p, s, mine)
            p.undo()
            assert tags_mod.digits(p) == 2 and (
                len(untagged()) == 1 if auto else
                s.entities[new[0].id].attrs.get("TAG") is None), \
                "Undo didn't take the switch back"
            p.redo()
            BC.CHECKED["tag digits: Yes switched, one Undo step"] += 1
        else:
            assert tags_mod.digits(p) == 2 and (
                len(untagged()) == 1 if auto else "TAG" not in new[0].attrs), \
                (new[0].attrs, len(untagged()))
            said = win.cmdline.history.toPlainText()
            assert any("No tag left for page %s" % pg in said for pg in (page, was_page[s.id])), \
                said[-300:]
            BC.tag_digits_right(p, s, mine)
            BC.CHECKED["tag digits: No left it without a tag"] += 1
        # (the lights taken away, the 100th too: the sheet as light as the others, and the
        # project can go back to two digits)
        with p.edit("lights away") as ed:
            for eid in mine:
                ed.remove(s, eid)

    def op_wire_digits():
        # (0.31, the owner, Nov 30 2026: "Start at 2, ask for 3, then 4") a new sheet with every
        # count of the project's wire digits but one taken (99 wires, or 999), then one more
        # drawn as a person does: asked once whether to switch to the next digits; Yes gives
        # every number numbering gave the new digits, its page and count kept (locked numbers
        # as typed, one Undo step), No leaves the new wire unnumbered, never 6100 (page 61's).
        # Or Project properties sets fewer digits: refused while a page needs more
        nonlocal s
        from unittest import mock
        from PySide6.QtWidgets import QComboBox
        from kanzonascad import dialogs
        w = wirenums.digits(p)
        if not wirenums.enabled(p):
            return
        if w == 4 or (w == 3 and rnd.random() < 0.5):
            over = wirenums.over(p, w - 1)
            warned = []

            def exec_(dlg):
                box = dlg.findChild(QComboBox, "wire_digits")
                box.setCurrentIndex(box.findData(w - 1))
                return QDialog.Accepted
            with mock.patch.object(dialogs.QDialog, "exec", exec_), \
                    mock.patch.object(QMessageBox, "warning",
                                      side_effect=lambda *a: warned.append(a)):
                win.project_properties(1)
            if over:
                assert warned and wirenums.digits(p) == w, "fewer wire digits past their count"
                BC.CHECKED["wire digits: kept past what fewer count"] += 1
            else:
                assert not warned and wirenums.digits(p) == w - 1, "not down to %d" % (w - 1)
                BC.wire_digits_right(p)
                BC.CHECKED["wire digits: down to fewer"] += 1
            return
        # (a sheet this step made before, if it is still there with no wires on it; else a
        # new one, three at most)
        back = s.id
        again = [sh for sh in p.sheets if sh.id in wire_sheets and not sh.wires() and
                 sh.kind != "panel"]
        if again:
            v.show_sheet(again[0].id)
        elif len(wire_sheets) < 3:
            win.add_sheet()
            wire_sheets.add(v.sheet().id)
        else:
            return
        s = v.sheet()
        mine = set()
        try:
            # (the digits again: a sheet added moves the pages after it, and one of them past
            # its digits asks then; the sweep, 0.41, seed 14711, step 1630: page 8 asked and
            # Yes said as page 2 was added, 99 wires then no full page of three digits)
            w = wirenums.digits(p)
            if w == 4:
                return
            page = p.sheet_number(s)
            if any(p.sheet_number(sh) == page for sh in p.sheets if sh is not s):
                return                      # (a page number two sheets have: theirs shared)
            top = 10 ** w
            held = set()
            for sh in p.sheets:
                for x in sh.wires():
                    got = wirenums.split(x.num or "", w)
                    # (only a plain number holds its count, locked or not: a locked 4012B
                    # leaves 4012 to the wire it comes from, 0.39; the long battery, 0.39,
                    # seed 10212, step 1920: a locked 5xxA counted, 599 left free)
                    if got and got[0] == page and not got[2]:
                        held.add(got[1])
            k = s.k()
            with p.edit("full page of wires") as ed:
                for i in range(top - 1 - len(held - {0})):
                    x0, y0 = (0.5 + (i % 30) * 0.3) * k, (0.5 + (i // 30) * 0.2) * k
                    ed.add(s, M.Wire([(x0, y0), (x0 + 0.2 * k, y0)]))
            mine = set(s.entities)
            # (a wire joined to a locked one carries the locked number: its group's, typed;
            # the long battery, seed 5472, step 2047: 1149 on an unlocked piece)
            # A lock holds only on the group's home page when a source arrow carries it on:
            # the first sheet in order with a source arrow on it; one locked on a destination's
            # page is numbered as the source's (the owner, 0.19.11; the long battery, 0.31,
            # seed 5512, step 1071: 6035 locked on page 13, its source on page 6, became 60035)
            # and never one on a destination arrow's wire, on the source's page too (the owner,
            # 0.30.9: "Destination arrows and wire numbers need to always get their numbers
            # from their sources"; the long battery, 0.32, seed 6382: 101 locked on a
            # destination's wire beside its source on page 1)
            order = {sh.id: k for k, sh in enumerate(p.sheets)}

            at_source, at_dest = set(), set()   # ((sheet id, wire id) of wires on an arrow)
            for sh in p.sheets:
                for c in sh.inserts():
                    if c.block in wirenums.ARROWS[:2]:
                        into = at_source if c.block == wirenums.ARROWS[0] else at_dest
                        for _n, q in c.pin_points():
                            into |= {(sh.id, x.id) for x in sh.query_point(q, 1e-6)
                                     if isinstance(x, M.Wire) and x.touches(q, 1e-6)}

            def holding(members):
                srcs = [sh for sh, x in members if (sh.id, x.id) in at_source]
                home = min(srcs, key=lambda sh: order[sh.id]) if srcs else None
                return {(sh.id, y.id) for sh, y in members
                        if y.num_lock and (home is None or sh is home and (
                            (sh.id, y.id) in at_source or (sh.id, y.id) not in at_dest))}
            locked_group, held_lock = set(), set()
            for members in wirenums.groups(p)[0].values():
                hold = holding(members)
                held_lock |= hold
                if hold:
                    locked_group |= {(sh.id, x.id) for sh, x in members}
            before = {(sh.id, x.id): (x.num, (sh.id, x.id) in locked_group)
                      for sh in p.sheets for x in sh.wires()}
            locked_counts = {wirenums.split(x.num, w + 1)[:2] for sh in p.sheets
                             for x in sh.wires() if (sh.id, x.id) in held_lock and
                             wirenums.split(x.num, w + 1)}
            n_asked, steps = len(asked_wires), len(p.undo_stack)
            declined = w + 1 in getattr(p, "wire_digits_declined", set())
            v.run(C.WireCmd)
            v.input_text(fmt((10.0 * k, 9.0 * k)))
            if v.cmd is not None:
                v.input_text(fmt((11.0 * k, 9.0 * k)))
            finish()
            new = [x for x in s.wires() if x.id not in mine]
            if len(new) != 1:
                return                      # (drawn onto something: not a wire of its own)
            mine.add(new[0].id)
            assert len(asked_wires) == n_asked + (0 if declined else 1), \
                "the %dth wire on page %s: asked %d times" % (top, page, len(asked_wires) - n_asked)
            BC.CHECKED["wire digits: the next past the digits asks once" if not declined else
                       "wire digits: No said before, not asked again"] += 1
            if not declined and asked_wires[-1][2]:
                assert wirenums.digits(p) == w + 1 and len(p.undo_stack) == steps + 2, \
                    "Yes didn't switch to %d digits in a step of its own" % (w + 1)
                # (the new wire takes the lowest count of its page free in the new digits,
                # worked out from every other wire's number: past the filled ones, or one a
                # locked number of the old digits held and no longer does, 2001 typed reads
                # as no count with four; the long battery, seed 5472, step 894: 20001)
                mine_num = s.entities[new[0].id].num
                got = wirenums.split(mine_num or "", w + 1)
                taken = set()
                for sh in p.sheets:
                    for x in sh.wires():
                        c = wirenums.split(x.num or "", w + 1)
                        # (a plain number holds the count it reads as; one with an ending
                        # leaves it, locked too: 0.39)
                        if x.num != mine_num and c and c[0] == page and not c[2]:
                            taken.add(c[1])
                assert got is not None and got[0] == page and got[1] not in taken and \
                    all(c in taken for c in range(1, got[1])), \
                    "the new wire is %s, not the lowest free count of page %s" % (
                        s.entities[new[0].id].num, page)
                for (sid, wid), (num, lock) in before.items():
                    sh = p.sheet_by_id(sid)
                    x = sh.entities.get(wid)
                    if x is None:
                        continue
                    if lock:
                        assert x.num == num, "a typed number %s changed to %s" % (num, x.num)
                        continue
                    old = wirenums.split(num or "", w)
                    if old is None or old[2] or old[0] != p.sheet_number(sh) or \
                            old[:2] in locked_counts:
                        continue            # (a tap's, an outlet's, carried, or its count held)
                    assert wirenums.split(x.num or "", w + 1) is not None and \
                        wirenums.split(x.num, w + 1)[:2] == old[:2], "%s became %s" % (num, x.num)
                BC.wire_digits_right(p)
                p.undo()
                assert wirenums.digits(p) == w and s.entities[new[0].id].num is None, \
                    "Undo didn't take the switch back"
                p.redo()
                BC.CHECKED["wire digits: Yes switched, one Undo step"] += 1
            else:
                assert wirenums.digits(p) == w and s.entities[new[0].id].num is None, \
                    s.entities[new[0].id].num
                assert "No wire number left for page %s" % page in \
                    win.cmdline.history.toPlainText()
                BC.wire_digits_right(p)
                BC.CHECKED["wire digits: No left it unnumbered"] += 1
        finally:
            # (the wires taken away: the sheet as light as the others, the project can go
            # back to fewer digits, and the other steps go on drawing where they were)
            if mine:
                with p.edit("wires away") as ed:
                    for eid in mine:
                        if eid in s.entities and s.entities[eid].kind == "wire":
                            ed.remove(s, eid)
            if p.sheet_by_id(back) is not None:
                v.show_sheet(back)

    def op_panel_roman():
        # (the owner, Dec 1 2026) panel pages numbered i, ii, iii... apart from the others,
        # turned on or off as Project properties does; sometimes then a panel sheet added at
        # a random place. Worked out here from the sheets' kinds and places, not from the
        # model: every sheet without a number of its own is its place among the sheets of its
        # numbering (panel: Roman; the rest: digits), or its place among all of them with the
        # setting off; a panel sheet added changes no other kind of sheet's page, wire numbers
        # or tags
        def roman(n):
            out = ""
            for v_, t in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"),
                          (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"),
                          (4, "iv"), (1, "i")):
                while n >= v_:
                    out += t
                    n -= v_
            return out

        def want(sh):
            # (table of contents pages are Roman, counted with the Roman pages: panel, report
            # and other sheets when their kind is ticked; a sheet's own choice comes first)
            ticked = {k for k, key in (("panel", "panel_roman"), ("report", "report_roman"),
                                       ("other", "other_roman")) if p.settings.get(key)}

            def rom(x):
                if x.roman is not None:
                    return x.roman
                return x.report == "contents" or x.kind in ticked
            i = p.sheets.index(sh)
            k = 1 + sum(1 for x in p.sheets[:i] if rom(x) == rom(sh))
            return roman(k) if rom(sh) else str(k)
        key = rnd.choice(("panel_roman", "panel_roman", "report_roman", "other_roman"))
        with p.edit("Project properties") as ed:
            ed.project_settings({key: not p.settings.get(key)})
        if rnd.random() < 0.3:
            # (a sheet's own choice in Sheet properties: as the project, Roman or digits)
            sh = rnd.choice(p.sheets)
            with p.edit("Sheet properties") as ed:
                ed.sheet_meta(sh, roman=rnd.choice((None, True, False)))
            BC.CHECKED["panel pages: a sheet's own Roman or digits"] += 1
        for sh in p.sheets:
            if sh.number in (None, ""):
                assert p.sheet_number(sh) == want(sh), "sheet %s (%s) is page %s, not %s" % (
                    sh.title, sh.kind, p.sheet_number(sh), want(sh))
        BC.CHECKED["panel pages: each sheet's page as its numbering says"] += 1
        # (Dec 14 2026: {Last page}, the last page numbered as this one is, i, ii, iii or
        # 1, 2, 3, in the title block: front matter "ii OF iii", drawings "12 OF 40")
        from kanzonascad import sheetframe as SF
        ticked = {k for k, key in (("panel", "panel_roman"), ("report", "report_roman"),
                                   ("other", "other_roman")) if p.settings.get(key)}

        def rom(x):
            # (as want's: a sheet's own choice, else a contents page or a kind ticked)
            return x.roman if x.roman is not None else x.report == "contents" or \
                x.kind in ticked
        sh = rnd.choice(p.sheets)
        last = [x for x in p.sheets if rom(x) == rom(sh)][-1]
        got = SF.fill_fields("{Sheet} OF {Last page}", SF.field_values(p, sh))
        assert got == "%s OF %s" % (p.sheet_number(sh), p.sheet_number(last)), \
            "%s (page %s): {Sheet} OF {Last page} is %r, its last %s page %s" % (
                sh.title, p.sheet_number(sh), got, "Roman" if rom(sh) else "numbered",
                p.sheet_number(last))
        BC.CHECKED["title block: {Last page}, the last of its numbering"] += 1
        if p.settings.get("panel_roman") and len(p.sheets) < 40 and rnd.random() < 0.6:
            def nums():
                # (the 1, 2, 3 sheets' own: Roman pages after the new one, panel or contents,
                # do move up, ii to iii (the build's seed 604: a contents page with wires);
                # and a contact shows its device's tag, a device on a panel page moving up with
                # it, the build's seed 592: Kiii03 on page 2 became Kiv03 with its relay)
                # (nor a wire carrying a Roman page's number in, from a source arrow there to a
                # destination here: the build's seed 616, vi02 on page 5 became vii02 with its
                # source on contents page vi, as a destination takes its source's number)
                # (nor one left blank in a group numbered on a Roman page, no count left
                # there: that page moved up has another wire's count free, or none; the long
                # battery, 0.37, seed 8692, step 1999: 190 groups on page vii, two digits,
                # one carried to page 26 got viii03 once page vii was viii)
                from kanzonascad import tags as T, wirenums as WN
                gs, info = WN._assemble_all(p)[:2]
                blank = {(sh.id, w.id) for g, nodes in gs.items()
                         if g in info and p.roman_page(info[g][1])
                         for sh, ws in nodes for w in ws if w.num is None}
                return {sh.id: (p.sheet_number(sh),
                                sorted(str(w.num) for w in sh.wires()
                                       if not re.match(r"[ivxlcdm]+\d", str(w.num)) and
                                       (sh.id, w.id) not in blank),
                                sorted(str(e.attrs.get("TAG")) for e in sh.inserts()
                                       if T.is_device(e)))
                        for sh in p.sheets if not p.roman_page(sh)}
            before = nums()
            new = p.make_sheet("Panel %d" % rnd.randint(1, 99))
            new.kind = "panel"
            with p.edit("New sheet") as ed:
                ed.add_sheet(new, rnd.randint(0, len(p.sheets)))
            after = nums()
            for sid, got in before.items():
                assert after[sid] == got, "a panel page added changed sheet %s: %r -> %r" % (
                    sid, got, after[sid])
            for sh in p.sheets:
                if sh.number in (None, ""):
                    assert p.sheet_number(sh) == want(sh), "after a panel page added, %s" % (
                        sh.title)
            BC.CHECKED["panel pages: a panel page added shifts no other page's numbers"] += 1
    def op_tag_side():
        # (the owner, Dec 2026) Tag side on a few symbols as a user does it: selected, the
        # command, a side or J and a justification. Worked out here from each symbol's drawing
        # and its texts, not from tagside: on a side, the tag (and a terminal's number) lie
        # wholly past the symbol's drawing that way, read across; justified, the tag's text
        # covers the same span as before; Default: as a fresh copy of its block shows it
        syms = [e for e in s.inserts() if e.defn is not None and e.defn.kind == "symbol" and
                e.tag_text() is not None and not v.layer_locked(e.layer)]
        if not syms:
            return
        pick = rnd.sample(syms, min(len(syms), rnd.randint(1, 4)))
        before = {e.id: e for e in pick}
        key = rnd.choice(["L", "R", "A", "B", "D", "JL", "JC", "JR"])
        v.set_selection({e.id for e in pick})
        v.run(C.TagSideCmd)
        for k in key:
            if v.cmd is not None:
                v.input_text(k)
        finish()
        for old in before.values():
            e = s.entities.get(old.id)
            if e is None:
                continue
            tag = e.tag_text()
            body = wires.body_box(e)
            if body is None or tag is None:
                continue
            x0, y0, x1, y1 = tag.bbox()
            eps = 1e-6 * max(1.0, abs(x0), abs(y0))
            if key in ("L", "R", "A", "B"):
                assert abs(tag.angle % 360.0) < 1e-9, "a tag put on a side isn't read across"
                ok = {"L": x1 <= body[0] + eps, "R": x0 >= body[2] - eps,
                      "A": y0 >= body[3] - eps, "B": y1 <= body[1] + eps}[key]
                assert ok, "Tag side %s: %r's tag at %r, its drawing %r" % (
                    key, e.attrs.get("TAG"), (x0, y0, x1, y1), body)
                BC.CHECKED["tag side: the tag past the symbol that way"] += 1
            elif key == "D":
                plain = e.copy(attr_at={k: v_ for k, v_ in e.attr_at.items()
                                        if k not in ("TAG", "TERM")},
                               attr_align={}, attr_rot={k: v_ for k, v_ in e.attr_rot.items()
                                                        if k not in ("TAG", "TERM")})
                assert tag.pos == plain.tag_text().pos, "Tag side Default left a tag moved"
                BC.CHECKED["tag side: default as the block has it"] += 1
            else:
                # (the whole box, either way: an upright tag too, battery seed 6311)
                b0 = old.tag_text().bbox()
                assert all(abs(c - c0) <= 1e-6 * max(1.0, abs(c0))
                           for c, c0 in zip((x0, y0, x1, y1), b0)), \
                    "justified, a tag moved: %r -> %r" % (b0, (x0, y0, x1, y1))
                BC.CHECKED["tag side: justified where it was"] += 1

    def op_contents():
        # (the owner, Dec 1 2026) a table of contents page made through Report sheet (first
        # in the set, a Roman page), or one there already left alone; then a sheet added,
        # renamed or moved as a user does. Worked out here from the sheets themselves: its
        # rows are every sheet's page and title in order, its pages Roman, and no other
        # sheet's page or numbers moved by it
        if not any(x.report == "contents" for x in p.sheets):
            if len(p.sheets) >= 30:
                return
            # (the 1, 2, 3 pages: a Roman page, panel or, since 0.31.15, a report or other
            # sheet ticked or set Roman, counts on with the contents page, the build's seed
            # 618: a Roman Terminal plan i -> ii; nor a wire carrying a Roman page's number in
            # through an arrow, as in op_panel_roman)
            def mine(x):
                return (p.sheet_number(x), sorted(str(w.num) for w in x.wires()
                                                  if not re.match(r"[ivxlcdm]+\d", str(w.num))))
            before = {x.id: mine(x) for x in p.sheets
                      if x.number in (None, "") and not p.roman_page(x)}
            w0 = wirenums.digits(p)
            win.report_sheet("contents")
            w1 = wirenums.digits(p)

            def same_count(nums, w):
                # (a Roman page renumbered past its last two-digit count asks for more digits,
                # and Yes renumbers every page: 301 is 3001 then, the same count; the build's
                # seed 992)
                out = []
                for n_ in nums:
                    # (any page's: a wire keeps a number from another page too)
                    m_ = re.fullmatch(r"(\d+?)(\d{%d})(\D.*)?" % w, n_)
                    out.append((m_.group(1), int(m_.group(2)), m_.group(3) or "") if m_
                               else n_)
                return sorted(out, key=str)
            for x in p.sheets:
                if x.id in before:
                    got = mine(x)
                    if w1 != w0 and got[0] == before[x.id][0]:
                        got = (got[0], same_count(got[1], w1))
                        before[x.id] = (got[0], same_count(before[x.id][1], w0))
                        BC.CHECKED["table of contents: numbers kept through more digits"] += 1
                    assert got == before[x.id], "a table of contents moved sheet %s: %r -> %r" % (
                        x.title, before[x.id], got)
            BC.CHECKED["table of contents: no other page renumbered"] += 1
        x = rnd.choice(p.sheets)
        what = rnd.choice(["rename", "move", "add"])
        if what == "move" and len(p.sheets) < 2 or what == "add" and len(p.sheets) >= 30:
            # (a change of the sheets every time: with none, the table isn't drawn again,
            # and what earlier steps erased or moved of its texts by hand is still there to
            # be read; the sweep, 0.32, seed 5911: 43 sheets, nothing added)
            what = "rename"
        if what == "rename":
            with p.edit("Sheet properties") as ed:
                ed.sheet_meta(x, title="Sheet %d" % rnd.randint(1, 999))
        elif what == "move" and len(p.sheets) > 1:
            i = p.sheets.index(x)
            j = rnd.choice([k for k in range(len(p.sheets)) if k != i])
            with p.edit("Move sheet") as ed:
                ed.move_sheet(i, j)
        elif len(p.sheets) < 30:
            win.add_sheet()
        tocs = [y for y in p.sheets if y.report == "contents"]
        # (its table's rows, top to bottom, page by page; whatever else is drawn on its pages,
        # even copies of its texts (an array made there, seed 91218), may sit among them: each
        # sheet's page and title found in order, in rows of their own)
        # A page's table may run in columns side by side (0.37.18, the owner: "instead of
        # adding a new page, insert another column to the right"), each under a header of its
        # own: its rows read down one column, then the next to its right
        rows = []
        for y in tocs:
            ids = set(y.report_ids)
            lefts = sorted(e.pos[0] for e in y.entities.values()
                           if isinstance(e, M.Text) and e.id in ids and e.text == "Page")
            lefts = [lefts[0]] + [a for a, b in zip(lefts[1:], lefts) if a - b > 1e-6] \
                if lefts else [float("-inf")]
            by_y = {}
            for e in y.entities.values():
                if isinstance(e, M.Text) and e.layer == "REPORT":
                    col = max([i for i, a in enumerate(lefts) if a <= e.pos[0] + 1e-6] or [0])
                    by_y.setdefault((col, -round(e.pos[1], 6)), []).append(e.text)
            rows += [cells for _y, cells in sorted(by_y.items())]
            if len(lefts) > 1:
                BC.CHECKED["table of contents: read in columns"] += 1
        want = [(p.sheet_number(y), y.title) for y in p.sheets]

        def holds(cells, w):
            return w[0] in cells and any(c == w[1] or c.endswith("\u2026") and
                                         w[1].startswith(c[:-1]) for c in cells)
        k = 0
        for cells in rows:
            if k < len(want) and holds(cells, want[k]):
                k += 1
        assert k == len(want), "the table of contents lists no row %r in order: %r" % (
            want[k], rows[:8])
        for y in tocs:
            # (Roman unless its page number is typed, or its Sheet properties say 1, 2, 3:
            # a sheet's own choice comes first, 0.31.15)
            assert all(ch in "ivxlcdm" for ch in p.sheet_number(y)) or y.number or \
                y.roman is False, "a table of contents page numbered %s (its own choice %r)" % (
                    p.sheet_number(y), y.roman)
        BC.CHECKED["table of contents: every sheet's page and title, in order"] += 1

    def op_bom_sheet():
        # (0.32.3, the owner, Dec 3 2026: the bill of materials only tagged parts, its sheets
        # kept up to date like the table of contents) its sheets made if there are none, then
        # a part placed, retagged, untagged or erased as a user does; worked out here from the
        # drawing: every tagged footprint's tag on the BOM's pages, and no part without a tag
        from kanzonascad import report_sheets as RS
        if not any(x.report == "bom" for x in p.sheets):
            if len(p.sheets) >= 30 or len(RS.table(p, "bom")[1]) > 200:
                return
            win.report_sheet("bom")
        fps = [e for e in s.inserts() if e.defn is not None and e.defn.kind == "footprint"]
        what = rnd.choice(["retag", "untag", "erase", "copy"])
        if fps:
            e = rnd.choice(fps)
            with p.edit("BOM part") as ed:
                if what == "retag":
                    ed.change(s, e.copy(attrs=dict(e.attrs, TAG="BP%d" % rnd.randint(1, 99))))
                elif what == "untag":
                    ed.change(s, e.copy(attrs={k: x for k, x in e.attrs.items() if k != "TAG"}))
                elif what == "erase":
                    ed.remove(s, e.id)
                else:
                    ed.add(s, e.copy(id=None, pos=(e.pos[0] + 1.0, e.pos[1])))
        for r in bom.parts(p):
            assert r["tag"], "the bill of materials lists a part without a tag: %r" % (r,)
        listed = {r["tag"] for r in bom.parts(p)}
        for x in p.sheets:
            for e in x.inserts():
                tag = (e.attrs.get("TAG") or "").strip()
                if e.defn is None or e.defn.kind != "footprint" or not tag:
                    continue
                term = (e.attrs.get("TERM") or "").strip()
                want = "%s-%s" % (tag, term) if term and not tag.endswith("?") else tag
                assert want in listed, \
                    "tagged footprint %s isn't on the bill of materials" % want
        BC.CHECKED["bill of materials sheets: every tagged footprint, nothing untagged"] += 1

    def op_new_sheet():
        if len(p.sheets) >= 6:
            return
        # (0.19.4: a new sheet starts at the project's scale for its kind, Project properties;
        # the sheets already made keep theirs)
        if rnd.random() < 0.3:
            pick = rnd.choice(M.SCALE_PRESETS)
            with p.edit("New sheets' scale") as ed:
                ed.project_settings({rnd.choice(["scale_schematic", "scale_panel"]):
                                     [pick[1], pick[0]]})
        kept = {sh.id: (sh.scale, sh.scale_name) for sh in p.sheets}
        n = len(p.sheets)
        win.add_sheet()
        new = [sh for sh in p.sheets if sh.id not in kept]
        assert len(p.sheets) == n + 1 and len(new) == 1, "New sheet didn't add one sheet"
        sh = new[0]
        key = "scale_panel" if sh.kind == "panel" else "scale_schematic"
        want = tuple(p.settings.get(key) or (1.0, ""))
        assert (sh.scale, sh.scale_name) == (float(want[0]), want[1]), (
            "a new %s sheet is at %r, the project's %r" % (sh.kind, (sh.scale, sh.scale_name),
                                                           want))
        for other in p.sheets:
            if other.id in kept:
                assert (other.scale, other.scale_name) == kept[other.id], \
                    "a new sheet changed another sheet's scale"
        BC.CHECKED["new sheet at the project's scale"] += 1

    def op_switch_sheet():
        v.show_sheet(rnd.choice(p.sheets).id)

    def op_big():
        # a big outline far out (a cabinet at real size, an imported frame)
        o = world["o"]
        x, y = o[0] + rnd.uniform(-3000, 3000), o[1] + rnd.uniform(-3000, 3000)
        w, h = rnd.choice([40, 120, 600, 3000]), rnd.choice([30, 90, 400, 2200])
        v.run(C.LineCmd)
        type_in(v, fmt((x, y)), fmt((x + w, y)), fmt((x + w, y + h)))
        finish()

    # ---- what a command must do, from every object (not the index) --------------------------
    def op_snap():
        BC.snap_oracle(v, crnd)

    def op_zoom():
        BC.zoom_checks(v, crnd)

    def op_mouse_window():
        mouse_window(v, crnd, click_click=crnd.random() < 0.3)

    def op_blank_press():
        mouse_blank_press(v, crnd)

    def op_lasso():
        mouse_lasso(v, crnd)

    def op_drag():
        mouse_drag(v, crnd)

    def op_pan():
        mouse_pan(v, crnd)

    # ---- Print and a sheet in a window of its own (0.16) --------------------------------------
    printed_as = {}             # (op_print_revision: a print's record -> the project as printed)

    def op_print_revision():
        # (0.37.17: the owner, Dec 14 2026, "Before I print, if there were changes, can we have
        # a pop up ... do I want to update the revision number and date?") the question before
        # Print and Export to PDF, answered as a user would: asked only when the drawing
        # changed since it was printed and its revision is the one printed (worked out here
        # from the project as it was printed, not from the digest); Update sets the revision
        # and date (or adds a history row) in one step Undo takes back; Print as it is and
        # Cancel change nothing; printing remembers the drawing as it is
        import json
        from unittest import mock
        from kanzonascad import model as MM
        day = "12/14/2026"          # (a seed gives the same run any day)

        def plain(q):
            d = q.to_dict()
            for k in ("saved_by", "printed", "rev_marks"):
                d.pop(k, None)
            d["settings"] = {k: v for k, v in d["settings"].items()
                             if k not in ("checks_ok", "rev_highlight")}
            return json.dumps(norm(d), sort_keys=True, default=str)
        if p.read_only:
            return
        was = printed_as.get(p.printed.get("digest")) if p.printed else None
        rev = p.current_revision()[0]
        want = was is not None and was[1] == rev and was[0] != plain(p)
        assert (p.unprinted_changes() is not None) == bool(want), \
            "the question %s, but the drawing %s since it was printed" % (
                "is asked" if p.unprinted_changes() else "isn't asked",
                "changed" if was is not None and was[0] != plain(p) else "didn't change")
        before, steps = plain(p), len(p.undo_stack)
        answer = rnd.choice([None, ("keep",), ("update", MM.bump_revision(rev) or "X", day,
                                                "battery")])
        asked = []
        win.ask_print_revision = lambda q, record, what: asked.append(what) or answer
        try:
            go = win.revise_before_print(p, rnd.choice(["Print", "Export"]))
        finally:
            del win.ask_print_revision
        assert bool(asked) == bool(want), "asked %s, wanted %s" % (asked, want)
        if not want or answer == ("keep",):
            assert go and plain(p) == before and len(p.undo_stack) == steps
        elif answer is None:
            assert not go and plain(p) == before and len(p.undo_stack) == steps
        else:
            assert go and len(p.undo_stack) == steps + 1, "Update wasn't one step"
            assert p.current_revision() == (answer[1], answer[2]), p.current_revision()
            if rnd.random() < 0.3:
                p.undo()
                assert plain(p) == before, "Undo didn't take Update back"
        if go and rnd.random() < 0.7:
            with mock.patch("kanzonascad.model.today_text", lambda: day):
                win.note_printed(p)
            printed_as[p.printed["digest"]] = (plain(p), p.current_revision()[0])
            assert p.unprinted_changes() is None, "asked right after printing"
        if want:
            BC.CHECKED["the revision question before printing a changed drawing"] += 1

    rev_lit = {}                # (op_rev_highlight: (project, sheet id) -> revision lit)
    rev_color = {}              # (op_rev_highlight: (project, revision) -> its color)

    def op_rev_highlight():
        # (0.38.2: the owner, Dec 15 2026, "the first time a document prints after updating
        # the revision, can you highlight the revision in a new rotating color") a paper print
        # of some sheets, as Print does: worked out here from what this run printed before,
        # each sheet's revision lit only when it isn't the one last lit on it, one revision
        # one color, a revision new to the project in a color of the five; once printed, none
        # lit again; the setting off (sometimes switched, one step) lights none
        from kanzonascad import sheetframe as SFM
        for _round in range(2):     # (two prints: the second sees what the first lit)
            if rnd.random() < 0.15:
                on = not p.settings.get("rev_highlight", True)
                with p.edit("Project properties") as ed:
                    ed.project_settings(dict(p.settings, rev_highlight=on))
            if rnd.random() < 0.3:
                # (a new revision, as Revisions... or Project properties would give it)
                with p.edit("Revision") as ed:
                    ed.project_fields(dict(p.fields, Revision="R%d" % rnd.randint(1, 40)))
            chosen = rnd.sample(p.sheets, rnd.randint(1, min(4, len(p.sheets))))
            got = p.rev_highlights(chosen)
            on = p.settings.get("rev_highlight", True)
            revs = {sh.id: SFM.field_values(p, sh).get("Revision", "") for sh in chosen}
            if not on:
                assert got == {}, "highlights with the setting off: %s" % got
            for sh in chosen:
                key = (id(p), sh.id)
                if not on or key not in rev_lit:
                    continue
                assert (sh.id in got) == (rev_lit[key] != revs[sh.id]), \
                    "sheet %s at revision %r, last lit at %r: %s" % (
                        sh.id, revs[sh.id], rev_lit[key], "lit" if sh.id in got else "not lit")
                BC.CHECKED["a revision lit only on its first paper print"] += 1
            for sid, color in got.items():
                assert color in M.REV_HIGHLIGHTS, "highlight color %s" % color
                ck = (id(p), revs[sid])
                if ck in rev_color:
                    assert rev_color[ck] == color, "revision %r lit %s, before %s" % (
                        revs[sid], color, rev_color[ck])
                    BC.CHECKED["a revision keeps its highlight color"] += 1
                rev_color[ck] = color
            before, steps = norm(p.to_dict()), len(p.undo_stack)
            if got:
                p.note_rev_highlighted(chosen)
            for sh in chosen:
                if sh.id in got or (id(p), sh.id) not in rev_lit and on:
                    rev_lit[(id(p), sh.id)] = revs[sh.id]
            assert len(p.undo_stack) == steps, "a highlighted print made a step"
            d = norm(p.to_dict())
            d.pop("rev_marks", None)
            before.pop("rev_marks", None)
            assert d == before, "a highlighted print changed the drawing"
            assert p.rev_highlights(chosen) == {}, "lit again on the next print"
            BC.CHECKED["a printed revision isn't lit again"] += 1

    def op_export_dwg():
        # (0.41, the owner: "legitimate dwg ... full round trip") Export this sheet to DWG
        # through its command, as a user would: the DWG comes back through the DWG reader as
        # the DXF of the same sheet does through the DXF reader, each object as it was, but
        # for its group (a DWG written here keeps none); a group on the sheet is said in a
        # box, worked out from the sheet; the project isn't changed
        from unittest import mock
        sh = v.sheet()
        before, rev = norm(p.to_dict()), p.revision
        dwg, dxf = os.path.join(out, "export.dwg"), os.path.join(out, "export.dxf")
        shown = []
        with mock.patch("kanzonascad.sheetframe.stamp_now", lambda: "12/22/2026 9:41 AM"), \
                mock.patch("kanzonascad.main_window.QFileDialog.getSaveFileName",
                           return_value=(dwg, "DWG (*.dwg)")), \
                mock.patch("kanzonascad.main_window.QMessageBox.information",
                           side_effect=lambda *a: shown.append(a[2])), \
                mock.patch("kanzonascad.main_window.QMessageBox.warning",
                           side_effect=lambda *a: shown.append("failed: " + a[2])):
            win.acts["export_dwg"].trigger()
            fileio.export_dxf(p, sh, dxf, blocks=win.dxf_blocks())
        assert not any(t.startswith("failed: ") for t in shown), shown
        assert norm(p.to_dict()) == before and p.revision == rev, "Export to DWG changed it"
        a, _ra = fileio.read_dxf(dxf)
        b, rb = fileio.read_dwg(dwg)
        assert rb["reader"] == "KanzonasCAD" and not rb["skipped"], rb
        BC.same_as_dxf(a, b)
        grouped = any(e.group for e in sh.entities.values() if not isinstance(e, M.WireCross))
        assert grouped == any("ungrouped" in t for t in shown), \
            "groups on the sheet: %s; said: %r" % (grouped, shown)
        BC.CHECKED["Export to DWG: back as from DXF"] += 1

    def op_print():
        from PySide6.QtGui import QPageSize
        from kanzonascad import print_out
        chosen = rnd.sample(p.sheets, rnd.randint(1, min(4, len(p.sheets))))
        size = rnd.choice([(QPageSize.Letter, 8.5, 11), (QPageSize.Tabloid, 11, 17),
                           (QPageSize.AnsiD, 22, 34), (QPageSize.A4, 8.27, 11.69)])
        fit = rnd.random() < 0.7
        area = rnd.choice(print_out.AREAS)
        rect = None
        if area in ("display", "window"):
            chosen = [rnd.choice(chosen)]
            a, b = pt(), pt()
            rect = (a[0], a[1], b[0] + 0.25, b[1] + 0.25)
        turn_ok = rnd.random() < 0.7
        before, rev = norm(p.to_dict()), p.revision
        path = os.path.join(out, "print.pdf")
        n = print_out.print_sheets(p, print_out.pdf_printer(path, QPageSize(size[0]), 72),
                                   chosen, fit, rnd.random() < 0.8, area, rect, turn_ok)
        assert n == len(chosen)
        BC.printed(path, chosen)
        assert norm(p.to_dict()) == before and p.revision == rev, "printing changed the project"
        sheet = rnd.choice(chosen)
        page = (size[1], size[2]) if rnd.random() < 0.5 else (size[2], size[1])
        BC.print_lands(p, sheet, page[0], page[1], fit,
                       box=print_out.area_box(sheet, area, rect, p), turn_ok=turn_ok,
                       whole=area == "sheet")

    def op_window():
        listeners = len(p.listeners)
        w2 = win.new_window(rnd.choice(p.sheets).id)
        v2 = w2.view()
        assert v2.project is p, "the new window shows another project"
        v2.osnap_on = v2.snap_on = v2.polar_on = v2.ortho_on = False
        s2 = v2.sheet()
        n = len(s2.entities)
        a, b = pt(), pt()
        while b == a:                           # (a line of no length isn't drawn)
            b = pt()
        asked = []
        w2._maybe_save = lambda d: asked.append(d) or True
        try:
            v2.run(C.LineCmd)
            type_in(v2, fmt(a), fmt(b))
            if v2.cmd is not None:
                v2.cancel()
            assert len(s2.entities) == n + 1, \
                "a line drawn in the new window isn't in the project"
            if rnd.random() < 0.5:
                win.undo()                      # (Undo in the main window takes it back)
                assert len(s2.entities) == n
                w2.redo()
        finally:
            # (closed whatever happened: a window left open fails every later window step)
            assert w2.close(), "the new window didn't close"
            APP.processEvents()
        assert not asked, "closing a second window asked to save the project"
        BC.second_window(win, w2, p, listeners)

    def op_distribute():
        ents = [e for e in s.entities.values() if not isinstance(e, (M.Wire, M.WireCross))]
        if len(ents) < 3:
            return
        sel = rnd.sample(ents, min(len(ents), rnd.randint(3, 6)))
        axis = rnd.choice([0, 1])
        # (their order before: objects bigger than the room between the outermost two get a
        # gap below nothing and can change order by their middles)
        order = [e.id for e in sorted(sel, key=lambda e: ((e.bbox()[axis] + e.bbox()[axis + 2])
                                                         / 2, e.id))]
        # (symbols, which wires land on, with Snap on: with it off they move by whatever evens
        # the gaps and a pin can stop by chance 0.0092" from a wire end, seed 5: the user's
        # doing, as a mouse drag's; mouse_drag does the same)
        snap = rnd.random() < 0.5 or any(isinstance(e, M.Insert) for e in sel)
        was = v.snap_on
        v.snap_on = snap
        try:
            v.set_selection({e.id for e in sel})
            v.run(C.DistributeCmd)
            if v.cmd is not None:
                v.input_text("H" if axis == 0 else "V")
        finally:
            v.snap_on = was
        finish()
        if snap:
            return
        # equal gaps between neighbours, the outermost two where they were: worked out from
        # the boxes (an object whose box another of them moved, as a wire on a pin, aside)
        boxes = [s.entities[i].bbox() for i in order if i in s.entities]
        if len(boxes) == len(sel) and not any(isinstance(e, M.Insert) for e in sel):
            gaps = [b[axis] - a[axis + 2] for a, b in zip(boxes, boxes[1:])]
            tol = 1e-6 * max(1.0, max(abs(c) for b in boxes for c in b))
            assert max(gaps) - min(gaps) <= tol, "distributed unevenly: %s" % gaps
            BC.CHECKED["distribute"] += 1

    def op_del_dot():
        dots = wires.junctions(s)
        if not dots:
            return
        q = rnd.choice(dots)
        v.run(C.DeleteDotCmd)
        v.cmd.pick(q)
        assert q not in wires.junctions(s), "Delete dot left the dot at %s" % (q,)
        assert wires.connects_at(s, q), "Delete dot cut the wires at %s" % (q,)
        if rnd.random() < 0.3:
            v.cmd.pick(q)
            assert q in wires.junctions(s), "a second click didn't bring the dot back"
        finish()
        BC.CHECKED["delete dot"] += 1

    def op_update_blocks():
        # Library > Update blocks from library... on a project whose copy of a symbol is old
        # (its tag elsewhere, as 0.15's were): the copies take the library's, and keep their
        # places, tags and wires (the near-miss and index checks after the step see the wires)
        from unittest import mock
        from PySide6.QtWidgets import QTableWidget
        placed = [e for e in s.inserts() if e.defn is not None and e.defn.kind == "symbol"
                  and lib.get("symbol", e.block) is not None]
        if not placed:
            return
        name = rnd.choice(placed).block
        old = p.blocks[name]
        if old.tag_pos is not None:
            with p.edit("an old copy") as ed:
                ed.block(M.BlockDef.from_dict(dict(
                    old.to_dict(), tag_pos=[old.tag_pos[0], old.tag_pos[1] - 0.08])))
        keep = {e.id: (e.pos, e.attrs.get("TAG")) for e in s.inserts() if e.block == name}
        page = p.sheet_number(s)
        # its list: every block ticked, or (now and then) this one left unticked, the project
        # keeping its copy as it is
        skip = rnd.random() < 0.3
        had = p.blocks[name].to_dict()
        listed = []

        def choose(dlg):
            t = dlg.findChild(QTableWidget, "blocks")
            for i in range(t.rowCount()):
                listed.append(t.item(i, 0).text())
                if skip and t.item(i, 0).text() == p.blocks[name].shown_name:
                    t.item(i, 0).setCheckState(Qt.Unchecked)
            return QDialog.Accepted
        # ("the same as the library's", when nothing changed: a box nobody would close here)
        told = QMessageBox.information
        QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
        try:
            with mock.patch.object(QDialog, "exec", choose):
                win.update_blocks_from_library()
        finally:
            QMessageBox.information = told
        if skip and p.blocks[name].shown_name in listed:
            assert p.blocks[name].to_dict() == had, "%s updated though left unticked" % name
            BC.CHECKED["update blocks: one left unticked kept"] += 1
            return
        assert p.blocks[name].same_as(lib.get("symbol", name)), "%s not updated" % name
        now = {e.id: (e.pos, e.attrs.get("TAG")) for e in s.inserts() if e.block == name}
        was, num = page, p.sheet_number(s)
        if now != keep and was != num:
            # (the copies changed made a list grow a page before this sheet: the pages after
            # it renumbered, its tags and wire numbers follow, keeping their counts: CR1502
            # becomes CR1602, a source arrow's 1510 becomes 1610; the sweep, 0.33, seed 7208)
            for i, (pos, tag) in keep.items():
                m = re.match(r"^(.*)%s(\d+)$" % re.escape(was), tag or "")
                if m is not None and i in now and now[i] == (pos, m.group(1) + num +
                                                              m.group(2)):
                    now[i] = (pos, tag)
                    BC.CHECKED["update blocks: a tag followed its renumbered page"] += 1
        assert now == keep, "updating %s moved or retagged its copies" % name
        BC.CHECKED["update blocks"] += 1

    def op_pdf_import():
        # (0.17: Import PDF into this sheet... on a page written at random: lines, circles
        # and real text, turned any of four ways, at the sheet's scale or 1:1; every line,
        # circle and text comes in where the page put it, one undoable step, and goes on to
        # be moved, copied, undone and saved with everything else)
        from kanzonascad.pdf_samples import Page, write_pdf
        k = rnd.choice([1.0, s.k()])
        pg = Page(rnd.choice([8.5, 11.0, 17.0]) * 72, rnd.choice([8.5, 11.0]) * 72)
        lines, circles, texts = [], [], []
        for _i in range(rnd.randint(1, 12)):
            x, y = rnd.randint(1, 100) * 4.5, rnd.randint(1, 100) * 4.5
            q = (x + rnd.choice([0, 9, 18, 36]), y + rnd.choice([9, 18, 27]))
            pg.line((x, y), q)
            lines.append(((x, y), q))
        for _i in range(rnd.randint(0, 3)):
            c, r = (rnd.randint(10, 80) * 6.0, rnd.randint(10, 80) * 6.0), rnd.choice([3, 9, 18])
            pg.circle(c, r, fill=r == 3)
            circles.append((c, r))
        for i in range(rnd.randint(0, 4)):
            # (each on its own line, across and up and down: two words close on one line are
            # rightly read as one text, seed 306)
            at, a = (60.0 + i * 90.0, 500 + i * 60.0), rnd.choice([0, 90, 180, 270])
            word = rnd.choice(["CR", "M", "PB", "LT"]) + str(rnd.randint(1, 999))
            pg.text(at, word, 8, angle=a)
            texts.append((at, word, a))
        path = write_pdf(os.path.join(out, "page.pdf"), [pg])
        saved = win.__dict__.get("ask_pdf_import")
        win.ask_pdf_import = lambda *a: {"page": 1, "scale": k, "filled": False}
        try:
            steps = len(p.undo_stack)
            ids = win.import_pdf(path)
        finally:
            if saved is None:
                win.__dict__.pop("ask_pdf_import", None)
        assert len(p.undo_stack) == steps + 1, "Import PDF wasn't one step"
        got = [s.entities[i] for i in ids]

        def pt(q):
            return (round(q[0] / 72.0 * k, 6), round(q[1] / 72.0 * k, 6))

        def near(a, b):
            return abs(a[0] - b[0]) <= 1e-5 * max(1.0, k) and abs(a[1] - b[1]) <= 1e-5 * max(1.0, k)
        segs = [(e.p1, e.p2) for e in got if isinstance(e, M.Line)]
        for a, b in lines:
            assert any((near(pt(a), u) and near(pt(b), w)) or (near(pt(a), w) and near(pt(b), u))
                       for u, w in segs), "PDF line %s-%s didn't come in" % (a, b)
        rounds = [(e.center, e.radius) for e in got if isinstance(e, M.Circle)]
        for c, r in circles:
            assert any(near(pt(c), cc) and abs(rr - r / 72.0 * k) <= 1e-5 * max(1.0, k)
                       for cc, rr in rounds), "PDF circle at %s didn't come in" % (c,)
        words = [(e.text, e.pos, e.angle) for e in got if isinstance(e, M.Text)]
        for at, word, a in texts:
            assert any(w == word and near(pt(at), q) and abs(ang - a % 360) < 1e-6
                       for w, q, ang in words), "PDF text %s didn't come in: %s" % (word, words)
        BC.CHECKED["PDF import"] += 1

    def op_block_pins():
        # in a block's tab (Edit block...): pins added with Add pin, then renamed, moved,
        # reordered and deleted in Pins...; what Save block would make has exactly those pins
        # in that order; undone all the way, the tab is as it opened, and redone as it was
        # (closed without saving: the library stays as it is)
        name = rnd.choice(syms)
        d = win.edit_block("symbol", name)
        if d is None:
            return
        bp, sess, bs, bv = d.project, d.block_session, d.view.sheet(), d.view
        opened = norm({"sheets": [bs.to_dict()]})
        try:
            ox, oy = sess.offset
            bv.run(C.AddPinCmd)
            for _k in range(rnd.randint(1, 3)):
                q = (ox + rnd.randint(-8, 8) * 0.0625, oy + rnd.randint(-8, 8) * 0.0625)
                type_in(bv, "%r,%r" % q)
                offered = BE.next_pin_name(BE.pin_names(bp, sess))
                bv.enter()
                assert offered in BE.pin_names(bp, sess), "Add pin: %s not added" % offered
            bv.escape()
            rows = [(e.id, e.text.strip(), pos[0], pos[1])
                    for e, pos in BE.pin_markers(bp, sess)]
            rnd.shuffle(rows)
            if len(rows) > 1 and rnd.random() < 0.5:
                rows.pop(rnd.randrange(len(rows)))
            rows = [(eid, "P%d" % k if rnd.random() < 0.3 else n,
                     x + rnd.choice([0.0, 0.0625, -0.125]), y) for k, (eid, n, x, y)
                    in enumerate(rows)]
            names = [r[1] for r in rows]
            if len(set(names)) != len(names):
                assert BE.apply_pins(bp, sess, rows) is not None, "two pins, one name, taken"
            else:
                assert BE.apply_pins(bp, sess, rows) is None
                got = BE.to_block(bp, sess).defn.pins
                assert [(q["name"], q["pos"]) for q in got] == \
                    [(n, (BE._round(x), BE._round(y))) for _i, n, x, y in rows], \
                    "Pins...: %r, saved as %r" % (rows, got)
                BC.CHECKED["block pins arranged"] += 1
            after = norm({"sheets": [bs.to_dict()]})
            steps = len(bp.undo_stack)
            while bp.undo_stack:
                bp.undo()
            assert norm({"sheets": [bs.to_dict()]}) == opened, "block tab undone: not as it opened"
            for _k in range(steps):
                bp.redo()
            assert norm({"sheets": [bs.to_dict()]}) == after, "block tab redone: not as it was"
        finally:
            if bv.cmd is not None:
                bv.cancel()
            bp.saved_at = len(bp.undo_stack)
            win.close_tab(win.tabs.indexOf(d))
            APP.processEvents()

    def op_block_attrs():
        # in a block's tab: attributes added with Add attribute, clicked or stacked under the
        # ratings (S); what Save block would make has each one, where it went, a stacked one
        # in the stack after the others; undone all the way, the tab is as it opened, and
        # redone as it was (closed without saving)
        name = rnd.choice(syms)
        d = win.edit_block("symbol", name)
        if d is None:
            return
        bp, sess, bs, bv = d.project, d.block_session, d.view.sheet(), d.view
        opened = norm({"sheets": [bs.to_dict()]})
        try:
            ox, oy = sess.offset
            had = [a["attr"] for a in BE.to_block(bp, sess).defn.attr_texts if a.get("stack")]
            bv.run(C.AddAttrCmd)
            added = []
            for k in range(rnd.randint(1, 3)):
                attr = "BAT%d" % k
                assert bv.input_text(attr)
                if had and rnd.random() < 0.5:
                    assert bv.input_text("S")
                    added.append((attr, None))
                else:
                    q = (ox + rnd.randint(-8, 8) * 0.0625, oy + rnd.randint(-8, 8) * 0.0625)
                    type_in(bv, "%r,%r" % q)
                    added.append((attr, (BE._round(q[0] - ox), BE._round(q[1] - oy))))
            bv.input_text("")
            assert bv.cmd is None, "Add attribute: Enter didn't end it"
            got = {a["attr"]: a for a in BE.to_block(bp, sess).defn.attr_texts}
            for attr, at in added:
                assert attr in got, "Add attribute: %s not in the block" % attr
                if at is not None:
                    assert got[attr]["pos"] == at, "Add attribute: %s at %r, not %r" % (
                        attr, got[attr]["pos"], at)
            stack = [a["attr"] for a in BE.to_block(bp, sess).defn.attr_texts if a.get("stack")]
            want = [a for a, at in added if at is None]
            assert stack[:len(had)] == had and set(want) <= set(stack[len(had):]), \
                "Add attribute: stack %r, had %r, stacked %r" % (stack, had, want)
            BC.CHECKED["block attributes added"] += 1
            after = norm({"sheets": [bs.to_dict()]})
            steps = len(bp.undo_stack)
            while bp.undo_stack:
                bp.undo()
            assert norm({"sheets": [bs.to_dict()]}) == opened, "block tab undone: not as it opened"
            for _k in range(steps):
                bp.redo()
            assert norm({"sheets": [bs.to_dict()]}) == after, "block tab redone: not as it was"
        finally:
            if bv.cmd is not None:
                bv.cancel()
            bp.saved_at = len(bp.undo_stack)
            win.close_tab(win.tabs.indexOf(d))
            APP.processEvents()

    def terminal_count_check():
        # (0.22.2: Terminal count's totals worked out here from the wire numbers, not from
        # wirenums' taps: with taps numbered -1, -2 (and a tap off a tap -1a), a wire number
        # and each of its taps one terminal, one jumper fewer than terminals a tapped number)
        from kanzonascad import reports
        if wirenums.tap_mode(p) != "suffix" or not wirenums.enabled(p):
            return
        nums = {w.num for sh in p.sheets for w in sh.wires() if w.num}
        if any(w.num_lock or w.own_num for sh in p.sheets for w in sh.wires()):
            return                          # (a number typed: anything may be a "tap")
        # (0.34.4: a wire leaving a terminal numbered from the wire feeding it, 113 in and
        # 113-1 out, is not a tap: Terminal count leaves it out, and its own taps are a family
        # of their own, headed by it. Worked out here from the wires on each pole of each
        # terminal: a number there that is another's there with a tap's ending, its wires
        # nowhere touching that one's: one with an end on the other is its tap, the terminal
        # bridging one net, the battery's seed 34404; through a second numbered terminal the
        # first wire's number and that terminal's, 205 into TB9-1, 205-1 into TB6-101, 205-101
        # out: the build's seed 723)
        from kanzonascad.reports import terminal_poles, pole_numbers
        made = set()
        fed_by = {}         # (an output found: the number it was numbered from)

        def through(n, m, t):
            # (numbered: the first wire's number and the last terminal's, 2011-4 off TB903-4
            # fed by 2011-11, a letter after it when held; m the feeder: that number or one of
            # its taps or outputs)
            if not t or not re.fullmatch(r".+-" + re.escape(t) + r"[a-z]*", n):
                return False
            if deeper(m, n) and fed_by.get(m, n) == n:
                # (m numbered off n: n feeds it, never the other way; 106-1 into TB101-1,
                # 106-1-1 out, the terminal's number the tap's own: the build's seed 794,
                # step 24. Unless m is an output found already, numbered from another: 114
                # into TB6-11, 114-11 out into TB1-1, 114-1 out, "114-11" only reading as
                # 114-1's; the sweep, 0.39, seed 12507, step 49)
                return False
            base = n[:n.rindex("-" + t)]
            # (or an output of base already found, whatever its terminal's number: 219 into
            # TB4-X815, 219-X815 into TB6-30, 219-30 out, the build's seed 787, step 149)
            return m == base or (m.startswith(base) and TAP_END.fullmatch(m[len(base):])) or (
                m in made and m.startswith(base + "-"))

        def meet(sw, n, m, here):
            # (joined, directly or through other wires of the numbers on that pole: 106-11a2
            # off 106-11a, which shorts TB4-12 to 106-11, a tap of a tap, the build's seed 728)
            ws = [w for w in sw if w.num in here]
            reach = {i for i, w in enumerate(ws) if w.num == n}
            grow = True
            while grow:
                grow = False
                for i, y in enumerate(ws):
                    if i in reach:
                        continue
                    if any(x.touches(q, 1e-6) for x in (ws[k] for k in reach)
                           for q in (y.points[0], y.points[-1])) or any(
                            y.touches(q, 1e-6) for x in (ws[k] for k in reach)
                            for q in (x.points[0], x.points[-1])):
                        reach.add(i)
                        grow = True
            return any(ws[i].num == m for i in reach)
        def deeper(n, m):
            # (n numbered off m as a tap is: -1, a, -a...; or, off a number that already ends
            # in a tap's letter, a bare number, as the numbering marks the wire leaving a
            # terminal with no number of its own a second time: 2104, 2104-a out of TB2,
            # 2104-a1 out of TB7, seed 911, step 174; or off a terminal's output, one level
            # down whichever kind ends it: 103-6 out of TB3-6, 103-61 out of an unnumbered
            # TB9 in the "a" style, the long battery's seed 7601, step 24)
            rest = n[len(m):]
            return n.startswith(m) and bool(rest) and (
                bool(TAP_END.fullmatch(rest)) or
                (bool(re.fullmatch(r"\d+|[a-z]+", rest)) and bool(TAP_END.search(m))))
        def tap_on_net(n):
            # (a tap whose wires meet the wires of the number it is a tap of: on that net, not
            # out of a terminal, whatever terminal its end is on too. 202-2 off 202, its end on
            # TB3-2 as well, jumpered to TB3-3 where 202 lands, the bus having joined the two:
            # read as 202 out of TB3-2 fed by 202-1, or as an output of the jumper, it isn't;
            # the nightly's seed 202612213, step 357)
            for b in nums:
                if b != n and deeper(n, b) and any(
                        meet(list(sh.wires()), n, b, {n, b}) for sh in p.sheets):
                    BC.CHECKED["terminal count: a tap on its own net, its end on a "
                               "terminal"] += 1
                    return True
            return False
        if wirenums.terminal_mode(p) != "own" or any(
                w.from_term for sh in p.sheets for w in sh.wires()) or any(
                e.wire_nums in ("count", "suffix") for sh in p.sheets for e in sh.inserts()):
            # (again until nothing new: an output found feeds the next terminal's; 0.36.12, or
            # a wire numbered from its terminal whatever the project says)
            grown = True
            while grown:
                grown = False
                for sh in p.sheets:
                    sw = list(sh.wires())
                    for e in sh.inserts():
                        if not BC._has_term(e) or e.defn is None or e.defn.kind != "symbol":
                            continue
                        at = dict(e.pin_points())
                        for pole, t in zip(terminal_poles(e), pole_numbers(e)):
                            here = {w.num for w in sw if w.num for n in pole
                                    if n in at and w.touches(at[n], 1e-6)}
                            for n in here - made:
                                for m in here:
                                    if n != m and (deeper(n, m) or through(n, m, t)) \
                                            and not meet(sw, n, m, here) and not tap_on_net(n):
                                        made.add(n)
                                        if t and re.fullmatch(
                                                r".+-" + re.escape(t) + r"[a-z]*", n):
                                            fed_by[n] = n[:n.rindex("-" + t)]
                                        grown = True
                                        break
                # (0.36.12: terminals jumpered together counting off their feeder, 197 into
                # TB3-1, 197-a out of it and 197-b out of TB3-3 on its jumper: an output of
                # the jumper, though the feeder isn't on its terminal, seed 36125, step 99)
                jumps = wirenums.kept_jumpers(p)
                on_j = {}
                for sh in p.sheets:
                    sw = list(sh.wires())
                    for e in sh.inserts():
                        if not BC._has_term(e) or e.defn is None or e.defn.kind != "symbol" \
                                or wirenums.terminal_numbering(p, e) not in ("jumpered", "count"):
                            continue
                        t = (e.attrs.get("TERM") or "").strip()
                        keys = (strips_mod.key_of(e),
                                strips_mod.TAG_KEY + (e.attrs.get("TAG") or "").strip().upper())
                        j = next((jumps[(k_, t)] for k_ in keys if (k_, t) in jumps), None)
                        if j is None:
                            continue
                        at = dict(e.pin_points())
                        on_j.setdefault(j, []).append({w.num for w in sw if w.num for n in at
                                                       if w.touches(at[n], 1e-6)})
                for hs in on_j.values():
                    for i, here in enumerate(hs):
                        there = set().union(*(h for k, h in enumerate(hs) if k != i)) - here
                        for n in here - made:
                            if any(deeper(n, m) for m in there) and not tap_on_net(n):
                                made.add(n)
                                grown = True
                                BC.CHECKED["terminal count: an output of terminals jumpered "
                                           "together"] += 1
            if made:
                BC.CHECKED["terminal count: wires leaving a terminal aren't taps"] += 1
        # (0.34.4: a branch off a strip's terminal on a junction is numbered by the run and
        # the terminal, 6017-X897 off 6017 at TB5-X897: a tap of that run whatever the
        # terminal's number, which needn't end as a tap's does (the build's seed 729))
        jtap = {}
        for sh in p.sheets:
            sw = None
            for e in sh.inserts():
                t = (e.attrs.get("TERM") or "").strip()
                if not t or not BC._has_term(e) or e.defn is None or len(e.defn.pins) != 2:
                    continue
                sw = list(sh.wires()) if sw is None else sw
                j = BC._junction_under(sw, dict(e.pin_points()))
                if j is None:
                    # (0.36.11: or a run going on through one of its pins, ends elsewhere, a
                    # wire leaving its other pin: numbered so as off a junction, 113-29 off
                    # 113 run on through TB9-29's pin 1, seed 836, step 74)
                    pp = [q for _n, q in e.pin_points()]
                    for k, q in enumerate(pp):
                        run = {w.num for w in sw if w.num and w.touches(q, 1e-6) and not any(
                            G.dist(q, x) <= 1e-6 for x in (w.points[0], w.points[-1]))}
                        if run:
                            for w in sw:
                                if w.num and w.num not in run and w.touches(pp[1 - k], 1e-6):
                                    # (the run's number and the terminal's, or, the run
                                    # itself out of a terminal, the first feeder's: the
                                    # owner's "should follow the last tb", 1036-7 run on
                                    # through TB4-8 giving 1036-8, seed 11231, step 274)
                                    m = next((m for m in run for b in [m] + [
                                        m[:i] for i in range(len(m)) if m[i] == "-"]
                                        if re.fullmatch(re.escape(b) + "-" + re.escape(t) +
                                                        "[a-z]*", w.num)), None)
                                    if m is not None:
                                        # (a tap of the run, as off a junction: not a
                                        # wire leaving a terminal of its own family)
                                        jtap[w.num] = m
                                        made.discard(w.num)
                                        BC.CHECKED["terminal count: a branch off a run "
                                                   "through a terminal's pin"] += 1
                            break
                    continue
                run = BC.run_numbers_at(sw, j)
                for w in sw:
                    if w.num and w.num not in run and w.touches(j, 1e-6):
                        m = next((m for m in run if re.fullmatch(
                            re.escape(m) + "-" + re.escape(t) + "[a-z]*", w.num)), None)
                        if m is not None:
                            jtap[w.num] = m
        if jtap:
            BC.CHECKED["terminal count: a branch off a terminal on a junction"] += 1
        tapped = {}
        for n in nums:
            # (a number by its PLC address too: O:7/4 tapped is O:7/4-1, the quick battery's
            # seed 11; 0.22.4: or 2007a, 2007-a, and off those 2007a1...: the shortest number
            # it starts with that the rest is a tap's ending of, lowercase, so a distribution
            # outlet's 1006A is not a tap of 1006; past a wire leaving a terminal, the longest
            # such, the family it heads)
            if n in made:
                continue
            # (off a wire leaving a terminal, a tap a level down: the other kind bare, 103-31
            # off 103-3 out of TB15-3 in the "a" style, whose first tap of 103 is 103a; read
            # as the 31st tap of 103, the quick battery's seed 12, step 49, Dec 8 2026)
            pre = [n[:k] for k in range(1, len(n)) if n[:k] in nums and (
                TAP_END.fullmatch(n[k:]) or (n[:k] in made and re.fullmatch(
                    r"\d+[a-z0-9]*|[a-z]+[a-z0-9]*", n[k:])))]
            if jtap.get(n) in nums:
                pre = sorted(set(pre) | {jtap[n]}, key=len)
            if not pre:
                continue
            head = next((m for m in reversed(pre) if m in made), pre[0])
            tapped.setdefault(head, set()).add(n)
        rows, (got_t, got_j) = reports.terminal_count_rows(p)
        # (0.32: a row's terminals hold its wires two (its holes) to a terminal, the source in
        # the first: worked out here from its wires and holes; the checks below go by its
        # wires, one a terminal as they went before holes)
        for r in rows:
            n_w, n_h = int(r[6]), int(r[5])
            assert (r[2], r[3]) == (str(-(-n_w // n_h)), str(-(-n_w // n_h) - 1)), \
                "Terminal count: %s, %d wires in %d-hole terminals, reads %s, %s" % (
                    r[0], n_w, n_h, r[2], r[3])
            BC.CHECKED["terminal count: wires in the holes"] += 1
        rows = [r[:2] + [r[6], str(int(r[6]) - 1)] + r[4:] for r in rows]
        got_t = sum(int(r[2]) for r in rows)
        got_j = sum(int(r[3]) for r in rows)
        # (0.31: a page full at its digits, answered No to more, leaves its new wires without a
        # number: a family with one of them in it shows "?" for it, which the numbers can't
        # place. Only then; those families are left out of both sides, the rest checked as
        # ever: the long battery, 0.31.1, seed 6011, step 199, 101 to 199 on page 1 and a tap
        # drawn off an unnumbered wire)
        blank = [r for r in rows if "?" in {r[0]} | {t.strip() for t in r[1].split(",")}]
        if blank:
            assert any(not w.num for sh in p.sheets for w in sh.wires()), \
                "Terminal count: a family with no number, though every wire has one"
            BC.CHECKED["terminal count: a family with an unnumbered wire"] += 1
            names = set().union(*({r[0]} | {t.strip() for t in r[1].split(",")}
                                  for r in blank)) - {"?"}
            rows = [r for r in rows if r not in blank]
            got_t = sum(int(r[2]) for r in rows)
            got_j = sum(int(r[3]) for r in rows)
            for b in [b for b, v in tapped.items() if ({b} | v) & names]:
                del tapped[b]
        # (the owner, Dec 1 2026: a family with strips' terminals on its junctions counts
        # those, one jumper fewer. Worked out here from the terminals centered on a junction
        # and the numbers of the wires there; such a row is checked so, then counted in the
        # totals below as the numbers give it)
        on_j = []
        for sh in p.sheets:
            sw = None
            for e in sh.inserts():
                if BC._has_term(e) and e.defn is not None and len(e.defn.pins) == 2:
                    sw = list(sh.wires()) if sw is None else sw
                    j = BC._junction_under(sw, dict(e.pin_points()))
                    if j is not None:
                        on_j.append(BC.run_numbers_at(sw, j))
        placed_rows = []
        for r in rows:
            fam = {r[0]} | {t.strip() for t in r[1].split(",") if t.strip()}
            n = sum(1 for at in on_j if at & fam)
            if n:
                # (0.32: its wires the source and a drop at each)
                r[2], r[3] = str(int(r[2]) - 1), str(int(r[2]) - 2)
                got_t -= 1
                got_j -= 1
                assert (r[2], r[3]) == (str(n), str(n - 1)), \
                    "Terminal count: %s with %d terminals on its junctions reads %s, %s" % (
                        r[0], n, r[2], r[3])
                BC.CHECKED["terminal count: terminals placed on junctions"] += 1
                placed_rows.append((r, fam, n))
        for r, fam, n in placed_rows:
            got_t += len(fam) - n
            got_j += (len(fam) - 1) - (n - 1)
            if any(t.strip() == r[0] for t in r[1].split(",")):
                return                      # (a PLC address twin in it: not told apart)
        # (a tap that lands on a PLC point, numbered by its address, has no -1 to go by: the
        # seed 44's O:3/3 tapped by Local:9:O.Data.1. It counts only when it really is the
        # address of a PLC point on the project, and every other tap is a -1 of its own number)
        addrs = set()
        if wirenums.by_io_address(p):
            for got in wirenums._assemble_all(p)[5].values():
                addrs.update(got)
        # (one PLC address on two wires apart, an analog channel's V and I terminals both
        # wired, both tapped onto one net: two wires, two terminals, one number; the numbers
        # can't tell them apart: seed 9507, step 49, O:7/4 twice in O:7/1's row)
        in_rows = {t.strip() for r in rows for t in [r[0]] + r[1].split(",")}
        for sh in p.sheets:
            for n in addrs & in_rows:
                ws = [w for w in sh.wires() if w.num == n]
                group = {0} if ws else set()
                grow = True
                while grow:
                    grow = False
                    for i, y in enumerate(ws):
                        if i not in group and any(
                                ws[j].touches(q, 1e-6) or y.touches(r_, 1e-6)
                                for j in group for q in (y.points[0], y.points[-1])
                                for r_ in (ws[j].points[0], ws[j].points[-1])):
                            group.add(i)
                            grow = True
                if len(group) < len(ws):
                    BC.CHECKED["terminal count: one PLC address on two wires apart"] += 1
                    return
        # each row a family (its number and its taps), headed by the number the others are -1,
        # -2... of (two wires each tapping the other, an outlet's 1006A and 1006A-1: shown the
        # other way round up to 0.22.2, the seed 12)
        def meets_any(n, nums_):
            # (a wire numbered n has an end on a wire of one of nums_, or one of theirs on it)
            for sh in p.sheets:
                ws = [w for w in sh.wires() if w.num == n]
                if not ws:
                    continue
                os_ = [w for w in sh.wires() if w.num in nums_ and w.num != n]
                if any(x.touches(q, 1e-6) for x in ws for y in os_
                       for q in (y.points[0], y.points[-1])) or any(
                        y.touches(q, 1e-6) for x in ws for y in os_
                        for q in (x.points[0], x.points[-1])):
                    return True
            return False
        want_fams = [{b} | v for b, v in tapped.items()]
        heads = {frozenset({b} | v): b for b, v in tapped.items()}
        extra = 0
        bridges = 0                         # (jumpers joining families in one row)
        for r in rows:
            fam = {r[0]} | {t.strip() for t in r[1].split(",") if t.strip()}
            # (a tap on a PLC point of the same address as the wire it taps, both numbered by
            # it, O:1/7 tapped by O:1/7: a terminal and a jumper of its own, which the set of
            # numbers can't tell; only by a real PLC address: the long battery, 0.31, seed
            # 5494, step 174)
            twins = sum(1 for t in r[1].split(",") if t.strip() == r[0])
            if twins and r[0] in addrs:
                extra += twins
                BC.CHECKED["terminal count: a tap of the same PLC address"] += 1
            mine = [f for f in want_fams if f & fam]
            named = set().union(*mine) if mine else set()
            other = fam - named
            assert named <= fam, "Terminal count: %s's family %s left out" % (
                r[0], sorted(named - fam))
            # (with no -1 among them, all but one, whichever heads it, are addresses)
            odd = other - addrs if mine else (set() if len(fam - addrs) <= 1 else fam - addrs)
            hs = {heads[frozenset(f)] for f in mine}
            if mine and r[0] in other:
                # (a tap numbered by its PLC address, tapped in turn, off a wire with no -1 of
                # its own: 116 tapped by I:1/8, I:1/8-1 off that, one net headed by 116 (seed
                # 563, step 99). Only so: every family in the row headed by a real address)
                odd -= {r[0]}
                if r[0] in made and meets_any(r[0], named):
                    # (or headed by a wire leaving a terminal, wired straight onto another
                    # terminal's output and its taps: one net of two numbers, ii005-1 and
                    # ii004-1 joined at a drive's T2 and T3, seed 8702, step 174)
                    BC.CHECKED["terminal count: a terminal's output joining another's row"] += 1
                else:
                    assert hs <= addrs, "Terminal count: %s's row holds the families of %s" % (
                        r[0], sorted(hs))
                    BC.CHECKED["terminal count: a PLC address tap tapped in turn"] += 1
            # (a wire leaving a terminal, drawn on onto a wire of the row, joining it directly:
            # one net, numbered from the terminal it leaves; Terminal count puts it in the row
            # it joins: 226 into X205-2, 226-2 out, run on past X205-1 with 210 starting on
            # it, seed 911, step 49)
            joined = {n for n in odd & made if meets_any(n, named)}
            if joined:
                odd -= joined
                BC.CHECKED["terminal count: a terminal's output joining another's row"] += 1
            assert not odd, \
                "Terminal count: %s's taps %s neither -1, -2... nor a PLC address" % (
                    r[0], sorted(odd))
            if len(mine) == 1 and not other:
                assert r[0] == heads[frozenset(mine[0])], \
                    "Terminal count: the row of %s headed by %s" % (
                        heads[frozenset(mine[0])], r[0])
                BC.CHECKED["terminal count: headed by the tapped number"] += 1
            if len(mine) > 1 and r[0] not in other:
                # (the same off a wire with a -1 of its own: I:1/8 tapping 101 beside 101-2,
                # I:1/8-1 off it (seed 563, step 74): the row headed by 101, every other
                # family in it headed by a real address)
                # (or headed by a wire leaving a terminal, drawn on into another numbered
                # wire: 1016 into TB102-2, 1016-2 out ending on 1001, one net of two numbers
                # the drawing joins (the build's seed 729, step 99))
                assert r[0] in hs and hs - {r[0]} <= addrs | made, \
                    "Terminal count: %s's row joins the families of %s" % (r[0], sorted(hs))
                if hs - {r[0]} <= addrs:
                    BC.CHECKED["terminal count: a PLC address tap tapped in turn"] += 1
                else:
                    BC.CHECKED["terminal count: a terminal's output drawn into another"] += 1
            # (one row, one net: its families bridged by one jumper more each than the numbers
            # give them, 4 terminals and 3 jumpers for 101, 101-2, I:1/8, I:1/8-1)
            bridges += max(len(mine) - 1, 0)
            if other:
                extra += len(other) if mine else len(other) - 1
                BC.CHECKED["terminal count: a tap numbered by its PLC address"] += 1
            if not mine:
                want_fams.append(set())         # (a family of an address tap alone)
        for f in want_fams:
            if f and not any(f & ({r[0]} | {t.strip() for t in r[1].split(",")}) for r in rows):
                raise AssertionError("Terminal count: tapped %s left out" % sorted(f))
        want_t = sum(len(f) for f in want_fams if f) + extra + \
            sum(1 for f in want_fams if not f)
        want_j = sum(len(f) - 1 for f in want_fams if f) + extra + bridges
        assert (got_t, got_j) == (want_t, want_j), \
            "Terminal count: %d terminals, %d jumpers; from the numbers %d, %d" % (
                got_t, got_j, want_t, want_j)
        BC.CHECKED["terminal count from the tap numbers"] += 1

    # (0.25: a symbol and a footprint of one name, in the library from the start)
    lib.save_block(M.BlockDef(BC.TWIN, "symbol", [M.Circle((0.25, 0), 0.1)],
                              pins=[{"name": "A1", "pos": (0, 0)}, {"name": "A2",
                                                                    "pos": (0.5, 0)}],
                              role="device", prefix="M"))
    lib.save_block(M.BlockDef(BC.TWIN, "footprint",
                              [M.Polyline([(0, 0), (1.5, 0), (1.5, 2.5), (0, 2.5)], True)]))

    def op_same_name():
        # (0.25) the symbol or the footprint named BC.TWIN placed from the Library (its insert
        # signal, as a double-click), or made again with Make block, of the other kind than
        # the one holding the plain name in the project (up to 0.25 Make block went over it);
        # each copy marked with the kind it was placed as (TWIN), which BC.twins_apart holds
        # every copy to through moves, copies, undo, redo and save/open
        kind = rnd.choice(["symbol", "footprint", "footprint", "make"])
        held = p.blocks.get(BC.TWIN)
        if kind == "make" and held is None:
            kind = rnd.choice(["symbol", "footprint"])
        before = set(s.entities)
        if kind == "make":
            kind = "footprint" if held.kind == "symbol" else "symbol"
            q = pt()
            with p.edit("draw") as ed:
                r = ed.add(s, M.Polyline([q, (q[0] + 1.0, q[1]), (q[0] + 1.0, q[1] + 0.5)],
                                         True))
            v.set_selection({r.id})
            real = win.ask_block_details
            win.ask_block_details = lambda ents: {
                "kind": kind, "name": BC.TWIN, "category": "", "description": "",
                "role": "device", "contact": "", "prefix": "M" if kind == "symbol" else "",
                "pin_names": ["A1", "A2"] if kind == "symbol" else [], "replace": True}
            try:
                v.run(C.MakeBlockCmd)
                typed = [q] + ([q, (q[0] + 1.0, q[1]), "", (q[0] + 0.5, q[1] + 0.75)]
                               if kind == "symbol" else [])
                for t in typed:
                    if v.cmd is not None:
                        v.input_text(fmt(t) if t else "")
                finish()
            finally:
                win.ask_block_details = real
            made = [e for i, e in s.entities.items() if i not in before and
                    isinstance(e, M.Insert)]
            if kind == "footprint" and made:
                # (0.34.11) a footprint made is asked where its label goes (Enter: just above
                # its drawing, not in its middle), and its copy shows its tag to start
                top = made[0].defn.extents()[3]
                assert made[0].defn.label_point()[1] > top, "a footprint made: label not above"
                show = p.settings.get("footprint_label", "tag")
                assert not show or made[0].label == show, \
                    "a footprint made: its copy doesn't show its label"
                BC.CHECKED["a footprint made has its label above"] += 1
        else:
            win.library_panel.insertRequested.emit(lib.get(kind, BC.TWIN), {})
            if v.cmd is not None:
                v.input_text(fmt(pt()))
            if v.cmd is not None and rnd.random() < 0.5:
                v.input_text("N")
            finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) == 1:
            with p.edit("mark") as ed:
                ed.change(s, new[0].copy(attrs=dict(new[0].attrs, TWIN=kind)))
        BC.twins_apart(p)

    PIECES = "Battery piece color"
    lib.save_block(M.BlockDef(PIECES, "symbol", [M.Line((0, 0), (0.5, 0)),
                                                  M.Circle((0.25, 0), 0.1)],
                              pins=[{"name": "A1", "pos": (0, 0)}, {"name": "A2",
                                                                    "pos": (0.5, 0)}],
                              role="device", prefix="CR"))

    def op_block_piece_color():
        # (0.25) one piece of a block given a color of its own in the block's tab (Edit
        # block..., the Block tab's Color), saved (Save block, its copies updated): every copy
        # then draws that piece in that color and the other in the copy's own (the owner: "I
        # want to key it at the same layer but just change the color of ... a little
        # rectangle in the block"); ByLayer puts it back to the copy's
        from PySide6.QtGui import QColor
        from kanzonascad import no_wheel
        if not any(e.block_name == PIECES for sh in p.sheets for e in sh.inserts()) or \
                rnd.random() < 0.3:
            win.library_panel.insertRequested.emit(lib.get("symbol", PIECES), {})
            if v.cmd is not None:
                v.input_text(fmt(pt()))
            finish()
        d = win.edit_block("symbol", PIECES)
        if d is None:
            return
        circle = next(e for e in d.view.sheet().entities.values() if isinstance(e, M.Circle))
        color = rnd.choice(["#00ff00", "#ff00ff", None])
        d.view.set_selection({circle.id})
        pick = ("Choose a color...", True) if color else ("ByLayer (the layer's color)", True)
        real = (no_wheel.get_item, no_wheel.get_color)
        no_wheel.get_item = lambda *a, **k: pick
        no_wheel.get_color = lambda *a, **k: QColor(color or "#000000")
        try:
            win.acts["object_color"].trigger()
        finally:
            no_wheel.get_item, no_wheel.get_color = real
        got = d.view.sheet().entities[circle.id]
        assert (got.color, got.layer) == (color, circle.layer), "Color in the block's tab: %r" % (
            (got.color, got.layer),)
        from unittest import mock
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            assert win.save_block(), "Save block failed"
        for sh in p.sheets:
            for e in sh.inserts():
                if e.block_name != PIECES or e.defn is None:
                    continue
                cols = {type(w).__name__: w.color for w in e.world_entities()
                        if isinstance(w, (M.Line, M.Circle))}
                assert cols == {"Line": e.color, "Circle": color or e.color}, \
                    "a copy of %s draws its pieces %r (piece %r, copy %r)" % (
                        PIECES, cols, color, e.color)
                BC.CHECKED["a block piece's own color on its copies"] += 1

    def op_block_layers():
        # (0.38.4, Benji, Dec 15 2026: a non-printing Airgaps layer kept in the block) in a
        # block's tab a layer made (Print on or off at random) and a rectangle drawn on it,
        # saved with its copies updated: the block keeps the layer, the project has it (its
        # own settings when it had one), every copy draws the rectangle on that layer in its
        # color and its other pieces on the copy's layer; one Undo puts the block back
        from unittest import mock
        name = "BATTERY AIRGAPS"
        if not any(e.block_name == PIECES for sh in p.sheets for e in sh.inserts()) or \
                rnd.random() < 0.3:
            win.library_panel.insertRequested.emit(lib.get("symbol", PIECES), {})
            if v.cmd is not None:
                v.input_text(fmt(pt()))
            finish()
        had = p.layers[name].to_dict() if name in p.layers else None
        d = win.edit_block("symbol", PIECES)
        if d is None:
            return
        bp = d.view.project
        bs = d.view.sheet()
        plot = rnd.random() < 0.5
        with bp.edit("Layer") as ed:
            if name in bp.layers:
                ed.layer(name, bp.layers[name].to_dict(), M.Layer(name, "#00c000",
                                                                  plot=plot).to_dict())
            else:
                ed.layer(name, None, M.Layer(name, "#00c000", plot=plot).to_dict())
        old = [e for e in bs.entities.values() if e.layer == name]
        with bp.edit("Draw") as ed:
            for e in old:
                ed.remove(bs, e.id)
            c = next(e for e in bs.entities.values() if isinstance(e, M.Circle))
            r = c.radius * 2.0
            x, y = c.center
            ed.add(bs, M.Polyline([(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)],
                                  True, layer=name))
        steps = len(p.undo_stack)
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            assert win.save_block(), "Save block failed"
        if win.doc() is not None and win.doc().view.project is not p:
            return
        defn = p.blocks.get(M.project_block(p, PIECES, "symbol").name
                            if M.project_block(p, PIECES, "symbol") else PIECES)
        assert defn is not None and defn.layers.get(name, {}).get("plot", True) is plot, \
            "the block didn't keep its layer %s (Print %s): %r" % (
                name, plot, defn.layers if defn is not None else None)
        want = had if had is not None else M.Layer(name, "#00c000", plot=plot).to_dict()
        assert name in p.layers and p.layers[name].to_dict() == want, \
            "the project's layer %s: %r, wanted %r" % (
                name, p.layers[name].to_dict() if name in p.layers else None, want)
        for sh in p.sheets:
            for e in sh.inserts():
                if e.defn is not defn:
                    continue
                got = sorted((type(w).__name__, w.layer) for w in e.world_entities()
                             if isinstance(w, (M.Line, M.Circle, M.Polyline)))
                assert got == sorted([("Circle", e.layer), ("Line", e.layer),
                                      ("Polyline", name)]), \
                    "a copy of %s draws its pieces on %r (copy on %s)" % (PIECES, got, e.layer)
                assert next(w for w in e.world_entities()
                            if isinstance(w, M.Polyline)).color is None, \
                    "a piece on the block's layer isn't ByLayer"
                BC.CHECKED["a block's piece on a layer of its own, on its copies"] += 1
        if had is None and len(p.undo_stack) > steps:
            p.undo()
            assert name not in p.layers, "Undo left the block's layer in the project"
            p.redo()
            BC.CHECKED["a block's layer added with it, undone with it"] += 1

    RAILFP = "Battery rail point"
    lib.save_block(M.BlockDef(RAILFP, "footprint",
                              [M.Polyline([(0, 0), (1, 0), (1, 2), (0, 2)], True)],
                              pins=[{"name": "1", "pos": (0.5, 2.0)},
                                    {"name": "2", "pos": (0.5, 0.0)}]))

    def op_fp_rail_point():
        # (0.31.1) a footprint's DIN rail point changed in Edit block (its DIN RAIL text moved,
        # or erased) and saved; with its copies updated, "N copies of ... sit on a DIN rail.
        # Keep them on it?" is asked when the rail point moved and copies sit on a rail on any
        # sheet, answered at random: after Yes every copy that was on a rail has its new rail
        # point where its old one was (on the rail still), after No none moved; copies off a
        # rail never move; the update and the moves are one step
        from unittest import mock
        from kanzonascad import railsnap as RS
        if rnd.random() < 0.5 or not BE.copies(p, RAILFP):
            # a rail, and a copy turned any of four ways put on it (typed: exactly)
            o = clear_of_drawing(s.k())
            if o is None:
                return
            v.run(C.RailCmd)
            type_in(v, fmt(o))
            if v.cmd is not None:
                v.input_text(fmt((o[0] + 3.0, o[1])))
            finish()
            before = set(s.entities)
            v.run(C.InsertCmd, lib.get("footprint", RAILFP), {})
            for _i in range(rnd.randint(0, 3)):
                if v.cmd is not None:
                    v.input_text("R")
            if v.cmd is not None:
                v.input_text(fmt((o[0] + 1.5, o[1] + 4.0)))
            finish()
            new = [e for i, e in s.entities.items() if i not in before and RS.is_footprint(e)]
            if len(new) == 1:
                v.set_selection({new[0].id})
                v.run(C.MoveCmd)
                if v.cmd is not None:
                    v.input_text(fmt(RS.rail_point(new[0])))
                if v.cmd is not None:
                    v.input_text(fmt((o[0] + 1.5, o[1])))
                finish()
        was = [(sh, e.id, RS.rail_point(e), RS.on_rail(sh, e), e.pos)
               for sh, e in BE.copies(p, RAILFP) if e.defn is not None]
        if not was:
            return
        old_rp = p.blocks[RAILFP].rail_point()
        d = win.edit_block("footprint", RAILFP)
        if d is None:
            return
        bs = d.view.sheet()
        mark = next(e for e in bs.entities.values() if e.layer == BE.LAYER_RAIL)
        how = rnd.choice(["move", "move", "erase", "keep"])
        with d.project.edit("rail point") as ed:
            if how == "move":
                ed.change(bs, mark.moved(rnd.choice([-0.25, 0.0, 0.5]),
                                         rnd.choice([-0.5, 0.25, 0.75])))
            elif how == "erase":
                ed.remove(bs, mark.id)
        update = QMessageBox.Yes if rnd.random() < 0.8 else QMessageBox.No
        keep = rnd.choice([QMessageBox.Yes, QMessageBox.No])
        asked = []

        def answer(_parent, _title, text, *a, **k):
            asked.append(text)
            return keep if "on a DIN rail. Keep" in text else update
        steps = len(p.undo_stack)
        with mock.patch.object(QMessageBox, "question", side_effect=answer):
            assert win.save_block(), "Save block failed"
        new_rp = p.blocks[RAILFP].rail_point()
        moved_rp = update == QMessageBox.Yes and G.dist(old_rp, new_rp) > 1e-9
        on = [t for t in was if t[3]]
        rail_q = [q for q in asked if "on a DIN rail. Keep" in q]
        assert bool(rail_q) == bool(moved_rp and on), \
            "the DIN rail question %s (rail point %r to %r, %d of %d copies on a rail)" % (
                "asked" if rail_q else "not asked", old_rp, new_rp, len(on), len(was))
        if rail_q:
            assert rail_q[0].startswith("%d cop" % len(on)), rail_q[0]
        assert len(p.undo_stack) == steps + (update == QMessageBox.Yes), "not one step"
        for sh, eid, rp, on_rail, pos in was:
            e = sh.entities.get(eid)
            if e is None:
                continue
            if rail_q and keep == QMessageBox.Yes and on_rail:
                got = RS.rail_point(e)
                assert G.dist(got, rp) <= 1e-6 * max(1.0, abs(rp[0]), abs(rp[1])), \
                    "a copy kept on its rail: its rail point %r, was %r" % (got, rp)
                assert RS.on_rail(sh, e), "a copy kept on its rail is off it"
                BC.CHECKED["a footprint's new rail point: Yes kept its copies on the rail"] += 1
            else:
                assert e.pos == pos, "a copy of %s moved (on a rail: %s, answers %r)" % (
                    RAILFP, on_rail, asked)
                BC.CHECKED["a footprint's new rail point: the other copies stay"] += 1

    def op_lock_file():
        # (0.25) the battery's project saved and held open for editing by this copy, as Open
        # holds it; opened in a second copy (a window of its own, someone on another
        # computer, who picks the question's default, Open read-only): it comes up read-only,
        # its Save refused with the file left as it was (after an edit in it, some of the
        # time); closed, it leaves this copy's lock note; and this copy closing it leaves none
        from kanzonascad import filelock as FL
        path2 = os.path.join(out, "locked.kzcad")
        p.save(path2, backups=0)
        with open(path2, "rb") as f:
            raw = f.read()
        mine = FL.acquire(path2, FL.Who("battery", "BATTERY-PC"))
        w2, _v2 = window()
        w2.lock_who = FL.Who("someone", "OTHER-PC")
        asked = []
        w2.ask_locked = lambda path, info: asked.append(info) or "read_only"
        try:
            d2 = w2.open_path(path2)
            assert d2 is not None and d2.project.read_only, "not opened read-only"
            assert [a.get("computer") for a in asked] == ["BATTERY-PC"], asked
            assert "(read-only)" in w2.windowTitle(), w2.windowTitle()
            if rnd.random() < 0.5:
                with d2.project.edit("line") as ed:
                    ed.add(d2.project.sheets[0], M.Line(pt(), pt()))
            assert not w2.save(), "a read-only project saved"
            with open(path2, "rb") as f:
                assert f.read() == raw, "Save wrote over a read-only project's file"
            d2.project.saved_at = len(d2.project.undo_stack)
            w2.close_tab(w2.tabs.indexOf(d2))
            got = FL.read(path2)
            assert got is not None and got["id"] == mine.info["id"], \
                "closing the read-only copy took the lock note: %r" % (got,)
        finally:
            for _w, o in w2.documents():
                o.project.saved_at = len(o.project.undo_stack)
            w2.close()
            mine.release()
        assert FL.read(path2) is None, "the lock note stayed after the project closed"
        BC.CHECKED["a project open elsewhere opened read-only"] += 1

    imported = {"symbol": [], "footprint": []}    # (names op_import_blocks brought in)

    def op_import_blocks():
        # (0.24: Library > Import blocks from folder..., through its window as a user would: a
        # folder of 1-3 block files written here, some names already in the library (each
        # skipped, replaced or kept both, as picked in the window); the library then holds
        # what the files say, worked out from what was written: names, kinds, pins and where
        # they are; then one of the symbols placed, and a wire lands on its pin)
        from kanzonascad import import_blocks_window as IB
        folder = tempfile.mkdtemp(dir=out, prefix="blocks-")
        names = []
        for _i in range(rnd.randint(1, 3)):
            old = imported["symbol"] + imported["footprint"]
            if old and rnd.random() < 0.3:
                names.append(rnd.choice(old))
            else:
                names.append("BAT BLOCK %d" % rnd.randint(1, 10 ** 9))
        names = list(dict.fromkeys(names))     # (one row a name: a clash with the library)
        want = block_files(folder, rnd, names)
        before = {k: {n: b.to_dict() for n, b in lib.blocks(k)[0].items()}
                  for k in ("symbol", "footprint")}
        picks = {}

        def answer(dlg):
            from PySide6.QtWidgets import QComboBox, QPushButton, QTableWidget
            t = dlg.findChild(QTableWidget, "blocks")
            for i in range(t.rowCount()):
                name = t.item(i, 0).text()
                box = dlg.findChild(QComboBox, "taken_%d" % i)
                if box.isEnabled():
                    picks[name] = rnd.choice(["skip", "replace", "both"])
                    box.setCurrentIndex(box.findData(picks[name]))
            dlg.findChild(QPushButton, "import").click()
            return dlg.result()
        saved = (QFileDialog.getExistingDirectory, IB.ImportBlocksDialog.exec,
                 QMessageBox.information)
        told = []
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: folder)
        IB.ImportBlocksDialog.exec = answer
        QMessageBox.information = staticmethod(lambda *a, **k: told.append(a[2]))
        try:
            imp = win.import_blocks()
        finally:
            (QFileDialog.getExistingDirectory, IB.ImportBlocksDialog.exec,
             QMessageBox.information) = saved
            win.library_dialog.hide()
        after = {k: lib.blocks(k)[0] for k in ("symbol", "footprint")}
        if imp is None:
            # (the progress window cancelled: by the battery's dialog closer, on a slow run)
            assert told and told[-1].startswith("Cancelled"), told
            assert {k: {n: b.to_dict() for n, b in after[k].items()} for k in after} == \
                before, "Import blocks cancelled, the library changed"
            BC.CHECKED["import blocks cancelled: library as it was"] += 1
            return
        landed = {}
        for name, (kind, pins) in want.items():
            pick = picks.get(name)
            assert (pick is not None) == (name in before[kind]), \
                "%s: %s in the library, but %s offered" % (
                    name, "already" if name in before[kind] else "not", pick)
            if pick == "skip":
                assert after[kind][name].to_dict() == before[kind][name], \
                    "%s skipped, but changed in the library" % name
                BC.CHECKED["import blocks: a name taken, skipped"] += 1
                continue
            got_name = name
            if pick == "both":
                made = [n for n in after[kind] if n not in before[kind] and
                        re.fullmatch(re.escape(name) + r" \((\d+)\)", n)]
                assert len(made) == 1, "%s kept both: %r" % (name, made)
                got_name = made[0]
                assert after[kind][name].to_dict() == before[kind][name], \
                    "%s kept both, but the one in the library changed" % name
            b = after[kind].get(got_name)
            assert b is not None and b.kind == kind, "%s not in the library as a %s" % (
                got_name, kind)
            got = [(q["name"], q["pos"]) for q in b.pins]
            assert len(got) == len(pins) and all(
                g[0] == w[0] and G.dist(g[1], w[1]) <= 1e-9 for g, w in zip(got, pins)), \
                "%s's pins %r, written %r" % (got_name, got, pins)
            if pins:
                landed[got_name] = b
            if got_name not in imported[kind]:
                imported[kind].append(got_name)
            BC.CHECKED["import blocks: kind and pins as written"] += 1
        BC.CHECKED["import blocks: %s" % ("a name taken" if picks else "all new")] += 1
        if not landed:
            return
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        defn = landed[rnd.choice(sorted(landed))]
        before_ids = set(s.entities)
        v.run(C.InsertCmd, defn, {})
        v.input_text(fmt(o))
        finish()
        got = [e for i, e in s.entities.items() if i not in before_ids and isinstance(e, M.Insert)]
        assert len(got) == 1, "%s not placed: %r" % (defn.name, got)
        e = got[0]
        name, pin = rnd.choice(e.pin_points())
        # (straight out of the side of the symbol nearest the pin, past none of its other
        # pins: a wire never runs through a pin, so one that would isn't drawn at all)
        bb = wires.body_box(e)
        sides = sorted([(pin[0] - bb[0], (-1, 0)), (bb[2] - pin[0], (1, 0)),
                        (pin[1] - bb[1], (0, -1)), (bb[3] - pin[1], (0, 1))])
        others = [q for n, q in e.pin_points() if G.dist(q, pin) > wires.TOL]
        # (only out of a side the pin is on: a pin inside the symbol's drawing (an imported
        # block's pins go anywhere) is reached round the drawing, as Wire goes round symbols,
        # never straight through it; the long battery, seed 4902 step 2850: a pin half an
        # inch inside, the way round past another pin, refused as it should be)
        sides = [(m, d) for m, d in sides if m <= wires.TOL]
        if not sides:
            BC.CHECKED["imported symbol's pin inside its drawing: skipped"] += 1
            return
        ways = [(pin[0] + d[0] * 2.0 * k, pin[1] + d[1] * 2.0 * k) for _m, d in sides]
        ways = [a for a in ways if all(G.dist_to_segment(q, a, pin) > wires.TOL
                                       for q in others)]
        if not ways:
            BC.CHECKED["imported symbol's pin boxed in by its others: skipped"] += 1
            return
        a = ways[0]
        before_ids = set(s.entities)
        v.run(C.WireCmd)
        type_in(v, fmt(a), fmt(pin))
        finish()
        new = [w for i, w in s.entities.items() if i not in before_ids and isinstance(w, M.Wire)]
        ends = [q for w in new for q in (w.points[0], w.points[-1])
                if G.dist(q, pin) <= wires.TOL]
        assert ends, "a wire to %s's pin %s doesn't end on it" % (defn.name, name)
        assert any(n == name for x, n in wires.pins_on(s, ends[0]) if x.id == e.id), \
            "a wire on %s's pin %s isn't on it: %r" % (defn.name, name, wires.pins_on(s, ends[0]))
        BC.CHECKED["imported symbol takes a wire on its pin"] += 1

    def op_undo():
        for _i in range(rnd.randint(1, 4)):
            p.undo()

    def op_redo():
        for _i in range(rnd.randint(1, 4)):
            p.redo()

    def op_symbol_standard():
        # (0.29) the project's symbol standard changed (Project properties, Schematic): JIC
        # or IEC 60617, whose tags are made of IEC 81346-2 letters. With unlocked devices
        # tagged in the other standard's letters it asks "Retag the unlocked devices with the
        # <new> letters?" (the owner, Nov 27 2026), answered here at random: Yes retags them
        # all in the one Undo step (locked tags untouched, contacts following), No keeps every
        # tag, Cancel changes nothing; with none, it doesn't ask
        from unittest import mock
        from PySide6.QtWidgets import QComboBox
        from kanzonascad import dialogs

        def device_tags():
            return {(sh.id, e.id): (e.attrs.get("TAG"), tags_mod.locked(e)) for sh in p.sheets
                    for e in sh.entities.values() if tags_mod.is_device(e)}
        before, whole, steps = device_tags(), norm(p.to_dict()), len(p.undo_stack)
        pages = {sh.id: p.sheet_number(sh) for sh in p.sheets}
        now = p.settings.get("symbol_standard", "jic")
        new = "jic" if now == "iec" else "iec"
        auto = bool(p.settings.get("tags_auto"))
        retag = set() if auto else {(sh.id, e.id) for sh, e in tags_mod.to_retag(p, new)}
        answer = rnd.choice([QMessageBox.Yes, QMessageBox.No, QMessageBox.Cancel])
        asked = []

        def exec_(dlg):
            box = dlg.findChild(QComboBox, "symbol_standard")
            box.setCurrentIndex(box.findData(new))
            return QDialog.Accepted

        def question(_parent, _title, text, *_a):
            asked.append(text)
            return answer
        with mock.patch.object(dialogs.QDialog, "exec", exec_), \
                mock.patch.object(QMessageBox, "question", side_effect=question):
            win.project_properties(1)
        assert bool(asked) == bool(retag), "asked %r with %d to retag" % (asked, len(retag))
        if asked and answer == QMessageBox.Cancel:
            assert norm(p.to_dict()) == whole and len(p.undo_stack) == steps, \
                "Cancel changed the project"
            BC.CHECKED["the symbol standard: Cancel changed nothing"] += 1
            return
        assert p.settings.get("symbol_standard") == new, p.settings.get("symbol_standard")
        after = device_tags()
        if auto:
            # (Number tags automatically: not asked, the unlocked tags renumbered in the new
            # letters in the step, BC.tags_in_order checks them; a locked tag kept)
            for k, (tag, lock) in before.items():
                if lock:
                    assert after.get(k) == (tag, lock), "auto tags changed locked %r" % tag
            assert len(p.undo_stack) == steps + 1, "the standard change took %d steps" % (
                len(p.undo_stack) - steps)
            BC.CHECKED["the symbol standard: automatic tags followed it unasked"] += 1
            return
        for k, (tag, lock) in before.items():
            got = after.get(k)
            if k in retag and answer == QMessageBox.Yes:
                sh = p.sheet_by_id(k[0])
                e = sh.entities[k[1]]
                pre = tags_mod.prefix_for(p, e.defn)
                assert got[1] is False and (
                    tags_mod.split(got[0] or "", pre, tags_mod.digits(p)) is not None or
                    (not got[0] and BC.page_full(p, pre, BC.tag_page(p, sh)))), \
                    "%s not retagged with %s: %r" % (tag, pre, got)
            else:
                # (or its page's number, a list drawn again with the new tags grown by a page
                # before it, the pages after renumbered: a tag follows its page, its letters
                # and lock kept; the sweep, 0.33, seed 7006, Xv01 to Xvi02)
                was, num = pages.get(k[0]), p.sheet_number(p.sheet_by_id(k[0]))
                m = re.match(r"^(.*)%s(\d+)$" % re.escape(was or ""), tag or "") \
                    if was != num and not lock else None
                if m is not None and got is not None and got[1] == lock and \
                        re.match(r"^%s%s\d+$" % (re.escape(m.group(1)), re.escape(num)),
                                 got[0] or ""):
                    BC.CHECKED["the symbol standard: a tag followed its renumbered page"] += 1
                    continue
                assert got == (tag, lock), "the symbol standard changed %r to %r" % (tag, got)
        if retag and answer == QMessageBox.Yes:
            assert not tags_mod.to_retag(p), "left in the other letters: %r" % [
                e.attrs.get("TAG") for _s, e in tags_mod.to_retag(p)][:6]
            index = tags_mod.devices(p)
            for sh in p.sheets:
                for e in sh.inserts():
                    if tags_mod.is_child(e) and e.attrs.get("PARENT") in index:
                        par = index[e.attrs["PARENT"]][1]
                        # (no tag either way: TAG "" on a contact of a device with no TAG)
                        assert (e.attrs.get("TAG") or "") == (par.attrs.get("TAG") or ""), \
                            "contact %s of %s" % (e.attrs.get("TAG"), par.attrs.get("TAG"))
            BC.CHECKED["the symbol standard: Yes retagged the unlocked devices"] += 1
        elif retag:
            BC.CHECKED["the symbol standard: No kept the tags"] += 1
        else:
            BC.CHECKED["the symbol standard changed, nothing to ask, the tags kept"] += 1
        assert len(p.undo_stack) == steps + 1, "%d steps" % (len(p.undo_stack) - steps)
        done = norm(p.to_dict())
        p.undo()
        assert norm(p.to_dict()) == whole, "one Undo didn't restore the symbol standard's change"
        p.redo()
        assert norm(p.to_dict()) == done, "Redo didn't give the symbol standard's change back"
        BC.CHECKED["the symbol standard: one Undo restored everything"] += 1

    def op_terminal_taken():
        # (0.34.6, the owner, Dec 7 2026: "I would like terminal numbers to automatically
        # choose the next one available. If I manually choose one and it's duplicated, i need
        # to be able to ask or it automatically tell me what the next available terminal
        # available is"; the lowest free, asked) a Terminal placed through Insert, typed as a
        # strip's tag alone (TB5), its tag and a number it holds (TB5-3), or one it doesn't:
        # the tag alone takes the strip's lowest free number, a number held asks (the lowest
        # free one, as typed, or nothing placed), a free one is taken as typed. The numbers
        # worked out here from every schematic terminal tagged so, a block's poles each
        a = clear_of_drawing(s.k())
        if a is None:
            return
        tag = "TB" + str(rnd.randint(1, 9))

        def held():
            out = set()
            for sh in p.sheets:
                for e in sh.inserts():
                    if e.defn is None or e.defn.kind != "symbol" or not BC._has_term(e) or \
                            (e.attrs.get("TAG") or "").strip().upper() != tag:
                        continue
                    poles = BC.block_poles(e)
                    nums = BC.block_pole_numbers(e, len(poles)) if poles else \
                        [(e.attrs.get("TERM") or "").strip()]
                    out.update(n.upper() for n in nums if n)
            return out
        have = held()
        ints = {int(n) for n in have if n.isdigit()}
        lowest = str(min(n for n in range(1, len(ints) + 2) if n not in ints))
        how = rnd.choice(["alone", "taken", "taken", "free"])
        digits = sorted(n for n in have if n.isdigit())
        if how == "taken" and not digits:
            how = "alone"
        num = rnd.choice(digits) if how == "taken" else str(max(ints | {0}) + rnd.randint(1, 3))
        answer = rnd.choice(["free", "keep", None])
        asked = []
        win.ask_terminal_taken = lambda name, where, free: asked.append((name, free)) or answer
        from kanzonascad import tags
        dev = tags.find_tag(p, tag)
        try:
            before = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", "Terminal"), {})
            v.input_text(fmt(a))
            if v.cmd is None:
                return                  # (no device to offer: placed on its own, no prompt)
            v.input_text(tag if how == "alone" else "%s-%s" % (tag, num))
            if asked and answer is None:
                # (cancelled: still asking which strip it belongs to, for another number)
                assert v.cmd is not None, "Insert ended at a used terminal number cancelled"
                v.cancel()
            finish()
        finally:
            win.ask_terminal_taken = _kept_asked_outside_a_step(win)
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if how == "taken":
            assert asked == [("%s-%s" % (tag, num), lowest)], \
                "terminal %s-%s typed, held by the strip (%s): asked %r, the lowest free %s" % (
                    tag, num, sorted(have), asked, lowest)
            if answer is None:
                assert not new, "a terminal placed though its used number was cancelled"
                BC.CHECKED["a terminal number used: cancelled, nothing placed"] += 1
                return
            want = lowest if answer == "free" else num
        else:
            assert not asked, "asked about terminal %s, free on its strip %s" % (
                tag, sorted(have))
            want = lowest if how == "alone" else num
        assert len(new) == 1, "the terminal %s wasn't placed" % tag
        got = new[0].attrs.get("TERM")
        if how == "alone" and dev is not None:
            # (a device of that tag: a Terminal strip links it, numbered with its own
            # terminals, tags.number_terminals, those holding its tag alone not counted)
            if dev[1].defn is not None and dev[1].defn.prefix == "TB" and \
                    dev[1].defn.role == "parent":
                assert got and got.isdigit(), "a terminal of strip %s with no number" % tag
                BC.CHECKED["a terminal number: a strip's next, linked"] += 1
            return
        assert got == want, "terminal %s typed as %s (%s, %s; held %s): %s, not %s" % (
            tag, how, num, answer, sorted(have), got, want)
        BC.CHECKED["a terminal number: %s" % {
            "alone": "the strip's tag alone, its lowest free", "free": "a free one as typed",
            "taken": "a used one, %s" % ("the lowest free" if answer == "free" else
                                         "kept as typed")}[how]] += 1
    def op_props_terminal_strip():
        # (0.36.13, the owner, Dec 11 2026: "I need to mass change the TB, and I can only double
        # click on each one") schematic terminals of one pole selected, a strip's tag typed in
        # the Properties panel's Tag: worked out here from the terminals, every one on that
        # strip, linked to its Terminal strip symbol (none: no link), each keeping its number
        # unless the strip or another one moved holds it, no two holding one; one step, undone
        # exactly
        from kanzonascad import strips as ST
        terms = [e for e in s.inserts() if e.defn is not None and e.defn.kind == "symbol" and
                 BC._has_term(e) and not BC.block_poles(e) and
                 re.fullmatch(r"[A-Za-z]+[0-9]+", (e.attrs.get("TAG") or "").strip()) and
                 (e.attrs.get("TERM") or "").strip().isdigit() and not v.layer_locked(e.layer)]
        if not terms:
            return
        picked = rnd.sample(terms, min(len(terms), rnd.randint(1, 4)))
        ids = {e.id for e in picked}
        have = sorted({e.attrs["TAG"].strip().upper() for e in terms})
        target = rnd.choice(have + ["TB9%d" % rnd.randint(0, 9)])
        if ST.split_typed(p, target) is not None or (
                tags_mod.find_tag(p, target) is not None and ST.strip_named(p, target) is None):
            return                      # (a tag read as a strip's terminal, or a device's)
        if all(e.attrs["TAG"].strip().upper() == target for e in picked):
            return
        held = set()
        for sh in p.sheets:
            for e in sh.inserts():
                # (ids are a sheet's own: another sheet's terminal of the same id holds its
                # number; the long battery, 0.38, seed 11112, step 789)
                if (sh is s and e.id in ids) or e.defn is None or e.defn.kind != "symbol" or \
                        not BC._has_term(e) or (e.attrs.get("TAG") or "").strip().upper() != target:
                    continue
                poles = BC.block_poles(e)
                nums = BC.block_pole_numbers(e, len(poles)) if poles else \
                    [(e.attrs.get("TERM") or "").strip()]
                held.update(n.upper() for n in nums if n)
        props_fill(ids)
        if props_widget("TAG") is None:
            return
        was = {i: sh_e.to_dict() for sh in p.sheets for i, sh_e in sh.entities.items()}
        n = len(p.undo_stack)
        props_set("TAG", rnd.choice([target, target.lower()]))
        dev = ST.strip_named(p, target)
        got = [s.entities[e.id] for e in picked]
        nums = [(g.attrs.get("TERM") or "").strip() for g in got]
        for e, g, num in zip(picked, got, nums):
            assert g.attrs.get("TAG") == target, "a terminal's Tag typed %s: %s" % (
                target, g.attrs.get("TAG"))
            if e.attrs["TAG"].strip().upper() == target:
                # (one on that strip already is left as it is, a link kept from a strip symbol
                # since erased too: a leftover, as tags.py keeps them)
                assert g.to_dict() == e.to_dict(), "a terminal on %s already was changed" % target
                continue
            assert g.attrs.get("PARENT") == (dev.attrs.get("DEV") if dev is not None else None), \
                "a terminal moved to %s linked to %r" % (target, g.attrs.get("PARENT"))
            assert num not in held, "a terminal moved to %s took its number %s, held" % (
                target, num)
            old = e.attrs["TERM"].strip()
            if old not in held and sum(x.attrs["TERM"].strip() == old for x in picked) == 1:
                assert num == old, "a terminal moved to %s: %s, not its own free %s" % (
                    target, num, old)
        # (each one moved holds a number no other picked one holds: two already on that strip
        # sharing one, as they were, are left so)
        for e, num in zip(picked, nums):
            if e.attrs["TAG"].strip().upper() != target:
                assert nums.count(num) == 1, "terminals moved to %s share a number: %s" % (
                    target, nums)
        assert len(p.undo_stack) == n + 1, "moving terminals to a strip took %d steps" % (
            len(p.undo_stack) - n)
        p.undo()
        now = {i: sh_e.to_dict() for sh in p.sheets for i, sh_e in sh.entities.items()}
        assert now == was, "Undo of terminals moved to a strip didn't put them back"
        p.redo()
        BC.CHECKED["Properties panel: terminals moved to a strip by their Tag"] += 1

    def op_props_terminal_taken():
        # (0.36.9, the owner, Dec 10 2026: the program closed on him twice after typing, in the
        # Properties panel, a terminal number its strip held, and choosing the next free one)
        # a schematic terminal of one pole, its Terminal number typed in the panel as one
        # another terminal of its strip holds: asked once, before the step starts (no step
        # open), with the strip's lowest free number worked out here; the free one taken, the
        # number as typed kept, or nothing changed when cancelled; one step, undone exactly
        terms = [e for e in s.inserts() if e.defn is not None and e.defn.kind == "symbol" and
                 BC._has_term(e) and not BC.block_poles(e) and
                 re.fullmatch(r"[A-Za-z]+[0-9]+", (e.attrs.get("TAG") or "").strip()) and
                 not v.layer_locked(e.layer)]
        # (a strip's tag alone, TB907: a tag holding a number, TB907-3, is read as the strip
        # TB907's terminal 3 when that strip exists, a case of its own)
        if not terms:
            return
        t = rnd.choice(terms)
        tag = t.attrs["TAG"].strip().upper()
        others = set()
        for sh in p.sheets:
            for e in sh.inserts():
                # (the terminal itself only: ids are a sheet's own, and a terminal of the
                # strip with the same id on another sheet holds its number; the sweep, 0.38,
                # seed 11604, step 2373: TB6's 16 left out, 16 expected for 17)
                if (sh is s and e.id == t.id) or e.defn is None or \
                        e.defn.kind != "symbol" or \
                        not BC._has_term(e) or (e.attrs.get("TAG") or "").strip().upper() != tag:
                    continue
                poles = BC.block_poles(e)
                nums = BC.block_pole_numbers(e, len(poles)) if poles else \
                    [(e.attrs.get("TERM") or "").strip()]
                others.update(n.upper() for n in nums if n)
        mine = (t.attrs.get("TERM") or "").strip().upper()
        held = sorted(n for n in others if n.isdigit() and n != mine)
        if not held:
            return
        num = rnd.choice(held)
        ints = {int(n) for n in others if n.isdigit()}
        lowest = str(min(n for n in range(1, len(ints) + 2) if n not in ints))
        answer = rnd.choice(["free", "keep", None])
        asked = []

        def ask(name, _where, free):
            assert not p._edits_open, \
                "asked whether to keep terminal number %s with a step open" % name
            asked.append((name, free))
            return answer
        props_fill([t.id])
        if props_widget("attr_TERM") is None:
            return
        before, n = t.to_dict(), len(p.undo_stack)
        win.ask_terminal_taken = ask
        try:
            props_set("attr_TERM", num)
        finally:
            win.ask_terminal_taken = _kept_asked_outside_a_step(win)
        assert asked == [("%s-%s" % (tag, num), lowest)], \
            "terminal %s typed %s in the panel (the strip's others %s): asked %r, the " \
            "lowest free %s" % (tag, num, sorted(others), asked, lowest)
        got = s.entities[t.id]
        if answer is None:
            assert got.to_dict() == before and len(p.undo_stack) == n, \
                "a used terminal number cancelled in the panel changed something"
            BC.CHECKED["Properties panel: a used terminal number cancelled"] += 1
            return
        want = lowest if answer == "free" else num
        assert (got.attrs.get("TERM") or "").strip() == want, \
            "terminal %s typed %s, answered %s: %s, not %s" % (
                tag, num, answer, got.attrs.get("TERM"), want)
        if want != mine:
            assert len(p.undo_stack) == n + 1, "a terminal number set in more than one step"
            win.undo()
            assert s.entities[t.id].to_dict() == before, "Undo didn't give the terminal back"
            win.redo()
        BC.CHECKED["Properties panel: a used terminal number asked before the step (%s)" %
                   answer] += 1

    def op_terminal_numbers():
        # (0.34.4, the owner, Dec 7 2026: "come off a tb and the wires be the feeder wire -1,
        # -2, -3", then "whatever terminal it lands on needs to be the -wire number. For
        # example, tb902-11 needs to be 2011-11") a wire, a strip's Terminal, a wire, another
        # Terminal and a wire, drawn as a user does off on their own, the setting sometimes
        # changed first: with it on, the wires in a row X, X-t, X-u ("should follow the last
        # tb"; X-t and X-ta when t and u are one number), t and u the terminals'
        # numbers as they are after (from either end: the feeder is the one first in the
        # numbering order, whichever way the sheet's order runs); a terminal with no number,
        # -1 as taps end, off a tap the other kind; off, three numbers of their own
        if not wirenums.enabled(p):
            return
        a = clear_of_drawing(s.k())
        if a is None:
            return
        if rnd.random() < 0.3:
            with p.edit("Project properties") as ed:
                ed.project_settings({"terminal_numbers": rnd.choice(["jumpered", "suffix",
                                                                     "own"]),
                                     "hole_order": rnd.choice(["drawn", "order"])})
        k = s.k()
        ts, ids = [], []
        for x in (2.0, 4.0):
            before = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", "Terminal"),
                  {"TAG": "TB" + str(rnd.randint(1, 9))})
            v.input_text(fmt((a[0] + x * k, a[1])))
            finish()
            new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
            if len(new) != 1:
                return
            ts.append(sorted(q for _n, q in new[0].pin_points()))
            ids.append(new[0].id)
        if rnd.random() < 0.7:
            # (numbered as typed in their properties, now and then both alike: TB902-11 then
            # TB903-4, 2011-11 and 2011-4)
            same = rnd.random() < 0.2
            first = str(rnd.randint(1, 40))
            with p.edit("terminal numbers") as ed:
                for j, i in enumerate(ids):
                    if rnd.random() < 0.85:
                        e = s.entities[i]
                        ed.change(s, e.copy(attrs=dict(e.attrs, TERM=first if same or j == 0
                                                       else str(rnd.randint(1, 40)))))
        made = []
        for q0, q1 in ((a, ts[0][0]), (ts[0][-1], ts[1][0]), (ts[1][-1], (a[0] + 6.0 * k, a[1]))):
            before = set(s.entities)
            v.run(C.WireCmd)
            type_in(v, fmt(q0), fmt(q1))
            finish()
            got = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
            if len(got) != 1:
                return
            made.append(got[0].id)
        nums = [s.entities[i].num if i in s.entities else None for i in made]
        if not all(nums) or any(s.entities[i].num_lock for i in made):
            return                      # (a page full at its digits, or numbers typed)
        if any(wirenums.tag_named(p, s.entities[i]) for i in made):
            # (drawn on a wire layer whose cables are named by device: TB3, TB3 / TB4, TB4,
            # as that layer asks; the sweep, 0.36.10, seed 9811, step 11)
            BC.CHECKED["wires leaving a terminal on a layer named by device: left out"] += 1
            return
        st = p.tap_style(s)
        one = {"-1": r"-\d+", "a": r"[a-z]+", "-a": r"-[a-z]+"}[st]
        two = {"-1": r"[a-z]+", "a": r"\d+", "-a": r"\d+"}[st]

        def off(n, m, pat):
            return n.startswith(m) and re.fullmatch(pat, n[len(m):]) is not None
        terms = [(s.entities[i].attrs.get("TERM") or "").strip() if i in s.entities else ""
                 for i in ids]

        def after(n, m, t, pat):
            return n == m + "-" + t if t else off(n, m, pat)

        def row(x, b, c, t1, t2):
            if t1 and t2:
                # (both numbered: each the first wire's and its terminal's)
                if t1 == t2:
                    return {b, c} == {x + "-" + t1, x + "-" + t1 + "a"}
                return b == x + "-" + t1 and c == x + "-" + t2
            return after(b, x, t1, one) and after(c, b, t2, two)
        modes = {terminal_way(s.entities[i]) for i in ids}
        if modes == {"count"}:
            # (each off the wire feeding it, -1 as taps end: 0.36.12, a terminal's own Wires
            # leaving it)
            ok = any(row(*ns, "", "") for ns in (nums, nums[::-1]))
            assert ok, "wires through two terminals counting off their feeders: %s (%s " \
                "style)" % (nums, st)
            BC.CHECKED["wires leaving a terminal: counted off the feeder"] += 1
        elif modes - {"suffix", "own"}:
            # (on a jumper, or one counting and one not: the jumper's own step checks those)
            BC.CHECKED["wires through two terminals, one on a jumper: left to op_jumpered"] += 1
        elif modes != {"suffix"} and modes != {"own"}:
            BC.CHECKED["wires through two terminals of two ways: left out"] += 1
        elif modes == {"suffix"}:
            ok = any(row(*ns, *ts_) for ns, ts_ in ((nums, terms), (nums[::-1], terms[::-1])))
            assert ok, "wires through two terminals %s numbered %s (%s style), not X, X-t, " \
                "X-u" % (terms, nums, st)
            BC.CHECKED["wires leaving a terminal: the feeder's number and the terminal's%s" % (
                "" if all(terms) else " (one with no number: as taps end)")] += 1
        else:
            assert len(set(nums)) == 3 and not any(
                off(n, m, TAP_END.pattern) for n in nums for m in nums if n != m), \
                "wires through two terminals, numbers of their own: %s" % nums
            BC.CHECKED["wires leaving a terminal: numbers of their own"] += 1

    def op_terminal_through():
        # (0.36.11, the owner, Dec 11 2026: "I tried stretching the wire that was already going
        # to the tb. I would like to be able to go through, so I can continue my bus": a wire
        # coming down onto a terminal's pin, another leaving its other pin; the first one's end
        # grip dragged straight on down past the pin. It stays on the pin, straight, and the
        # terminal's other side is untouched; the bus keeps its number, the wire leaving the
        # terminal takes the bus's and the terminal's; one Undo step)
        a = clear_of_drawing(s.k())
        if a is None:
            return
        k = s.k()
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Terminal"), {"TAG": "TB" + str(rnd.randint(1, 9))})
        v.input_text(fmt((a[0] + 2.0 * k, a[1])))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1:
            return
        t = new[0]
        if rnd.random() < 0.7:
            with p.edit("terminal number") as ed:
                ed.change(s, t.copy(attrs=dict(t.attrs, TERM=str(rnd.randint(1, 40)))))
        t = s.entities[t.id]
        (n1, q1), (n2, q2) = sorted(t.pin_points(), key=lambda np_: np_[1])
        if abs(q1[1] - q2[1]) > 1e-6:
            return                      # (a terminal turned upright: not this step's shape)
        made = []
        for u, w_ in (((q1[0], q1[1] + 2.0 * k), q1), (q2, (q2[0] + 3.0 * k, q2[1]))):
            got_before = set(s.entities)
            v.run(C.WireCmd)
            type_in(v, fmt(u), fmt(w_))
            finish()
            got = [e for i, e in s.entities.items() if i not in got_before and
                   isinstance(e, M.Wire)]
            if len(got) != 1:
                return
            made.append(got[0].id)
        bus = s.entities[made[0]]
        if [tuple(q) for q in bus.points] != [(q1[0], q1[1] + 2.0 * k), tuple(q1)]:
            return                      # (drawn another way: a pin or wire in the way)
        end = (q1[0], q1[1] - rnd.choice([1.0, 2.0, 3.5]) * k)
        if any(isinstance(e, (M.Insert, M.Wire)) and e.id not in made and e.id != t.id
               for e in s.query((end[0] - 0.01, end[1] - 0.01, end[0] + 0.01, q1[1] - 0.01))):
            return                      # (something below: not a clear way down)
        n_undo = len(p.undo_stack)
        before_doc = norm(p.to_dict())
        v.set_selection({bus.id})
        j = len(bus.points) - 1
        v.run(C.GripCmd, bus, j, [])
        type_in(v, fmt(end))
        finish()
        got = s.entities.get(bus.id)
        assert got is not None and [tuple(q) for q in got.points] == [
            (q1[0], q1[1] + 2.0 * k), end], "a wire stretched on through terminal pin %s took " \
            "%s" % (n1, got and got.points)
        assert not any(G.dist_to_segment(q2, a_, b_) <= 1e-6
                       for a_, b_ in zip(got.points, got.points[1:])), \
            "a wire stretched through a terminal touches its other pin"
        BC.CHECKED["a wire stretched on through its terminal's pin: straight, stays on it"] += 1
        out = s.entities.get(made[1])
        term = (t.attrs.get("TERM") or "").strip()
        if wirenums.enabled(p) and wirenums.terminal_numbering(p, t) == "suffix" and term and \
                out is not None and got.num and out.num and not got.num_lock and \
                not out.num_lock and not out.own_num and not wirenums.tag_named(p, got) and \
                not wirenums.tag_named(p, out) and not wirenums.by_io_address(p):
            assert out.num == got.num + "-" + term, "through terminal %s: the bus %s, the wire " \
                "leaving it %s (not %s-%s)" % (term, got.num, out.num, got.num, term)
            BC.CHECKED["a bus through a terminal keeps its number, the wire leaving takes "
                       "it and the terminal's"] += 1
        assert len(p.undo_stack) == n_undo + 1, "stretched through a terminal: not one step"
        p.undo()
        assert norm(p.to_dict()) == before_doc, "Undo didn't put the stretch back"
        p.redo()

    def op_bus_heading():
        # (0.36.11, the owner, Dec 11 2026: "For bus wiring starting from nowhere, I want to be
        # able to specify whether it runs vertically or horizontally": V or H typed, before
        # the start or after a click; the next leg leaves that way though the click is
        # farther the other way, wire 1 on the left of an upright bus, on top of one across)
        a = clear_of_drawing(s.k())
        if a is None:
            return
        k = s.k()
        vert = rnd.random() < 0.5
        key = "V" if vert else "H"
        # (the click farther the other way than the way typed)
        far, near = rnd.choice([3.0, -3.0]) * k, rnd.choice([1.0, -1.0]) * k
        to = (a[0] + far, a[1] + near) if vert else (a[0] + near, a[1] + far)
        r = 2.0 * k
        if any(True for _e in s.query((min(a[0], to[0]) - r, min(a[1], to[1]) - r,
                                       max(a[0], to[0]) + r, max(a[1], to[1]) + r))):
            return                      # (nothing to go round: the way typed, plainly)
        before = set(s.entities)
        v.run(C.BusCmd)
        if v.cmd is None:
            return
        cmd = v.cmd
        if cmd.count != 3 and rnd.random() < 0.5:
            type_in(v, "3")
            if v.cmd is not None and getattr(v.cmd, "step", "") == "spacing":
                v.enter()
        before_start = rnd.random() < 0.5
        if before_start:
            type_in(v, key)
        type_in(v, fmt(a))
        if v.cmd is None or v.cmd.toward is not None or v.cmd.tap_start is not None or \
                v.cmd.from_wires:
            finish()
            return                      # (started on pins or wires after all)
        if not before_start:
            type_in(v, key)
        n = len(v.cmd.points)
        type_in(v, fmt(to))
        if v.cmd is not None and len(v.cmd.points) == n:
            finish()
            return                      # (the click wasn't taken: a symbol in the way)
        finish()
        made = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Wire)]
        if not made:
            return
        # (the wire from the start: its first leg)
        first = next((w for w in made if G.dist(w.points[0], a) < 1e-6 or
                      G.dist(w.points[-1], a) < 1e-6), None)
        if first is None:
            return                      # (joined to something at its start)
        pts = first.points if G.dist(first.points[0], a) < 1e-6 else first.points[::-1]
        lead = (pts[0], pts[1])
        upright = abs(lead[0][0] - lead[1][0]) < 1e-6
        across = abs(lead[0][1] - lead[1][1]) < 1e-6
        assert (upright if vert else across), \
            "Bus with %s typed left its start %s: %s" % (key, "across" if vert else "up or down",
                                                        pts)
        BC.CHECKED["Bus: V or H, the first leg that way"] += 1

    def terminal_way(e):
        # (how a terminal numbers the wires leaving it, worked out from its setting, the
        # project's and the jumpers Terminal strips keeps: "suffix", "count", "own", or
        # "jumper" for one numbered with the terminals jumpered to it)
        m = wirenums.terminal_numbering(p, e)
        if m in ("jumpered", "count"):
            t = (e.attrs.get("TERM") or "").strip()
            keys = (strips_mod.key_of(e),
                    strips_mod.TAG_KEY + (e.attrs.get("TAG") or "").strip().upper())
            kept = p.settings.get(strips_mod.SETTING) or {}
            on = t and any(t in [str(x) for x in g] for k_ in keys
                           for g in (kept.get(k_) or {}).get("jumpers") or ())
            if on:
                return "jumper"
            return "own" if m == "jumpered" else "count"
        return m

    def op_jumpered():
        # (0.36.12, the owner, Dec 11 2026: "the single level that are combined into 2 or three
        # or four, like for a motor, are still just single level terminal blocks. The ones that
        # need to have the -1, -2, etc are the ones that are jumpered together to make a bus":
        # terminals of a strip one under another, a wire into the top one, a wire out of each;
        # now and then jumpered together in the Terminal strips window. Jumpered, one of the
        # wires on them feeds them and every other one is its number with -1, -2... (as taps
        # end), all different; on no jumper, each takes a number of its own. Or the top
        # terminal set in the Properties panel's Wires leaving it: off its feeding wire, -1;
        # the feeding wire's and its number; or a number of its own)
        from kanzonascad import props_panel
        a = clear_of_drawing(s.k())
        if a is None or not wirenums.enabled(p):
            return
        if rnd.random() < 0.4:
            with p.edit("Project properties") as ed:
                ed.project_settings({"terminal_numbers": "jumpered"})
        if wirenums.terminal_mode(p) != "jumpered":
            return
        k = s.k()
        tag = "TB" + str(rnd.randint(1, 9))
        ts = []
        for y in range(rnd.randint(2, 4)):
            before = set(s.entities)
            v.run(C.InsertCmd, lib.get("symbol", "Terminal"), {"TAG": tag})
            v.input_text(fmt((a[0] + 3.0 * k, a[1] - 1.5 * y * k)))
            finish()
            new = [e for i, e in s.entities.items() if i not in before and
                   isinstance(e, M.Insert)]
            if len(new) != 1:
                return
            t = new[0]
            num = strips_mod.free_number(p, False, tag)
            with p.edit("terminal number") as ed:
                ed.change(s, t.copy(attrs=dict(t.attrs, TAG=tag, TERM=num)))
            ts.append(s.entities[t.id])
        made = []
        for j, t in enumerate(ts):
            (_n1, q1), (_n2, q2) = sorted(t.pin_points(), key=lambda np_: np_[1])
            if abs(q1[1] - q2[1]) > 1e-6:
                return                  # (a terminal turned upright: not this step's shape)
            legs = [(q2, (q2[0] + 3.0 * k, q2[1]))]
            if j == 0:
                legs.insert(0, ((q1[0] - 3.0 * k, q1[1]), q1))
            for u, w_ in legs:
                got_before = set(s.entities)
                v.run(C.WireCmd)
                type_in(v, fmt(u), fmt(w_))
                finish()
                got = [e for i, e in s.entities.items() if i not in got_before and
                       isinstance(e, M.Wire)]
                if len(got) != 1:
                    return
                made.append(got[0].id)
        if any(e.wire_nums for e in ts if e.id in s.entities) or any(
                wirenums.taps(s, s.entities[i]) is not None or
                wirenums.pin_partner(s, s.entities[i]) is not None for i in made):
            return                      # (landed on another wire too, or a copied setting)
        jumpered = rnd.random() < 0.6
        if jumpered:
            # (as the Terminal strips window does it: these terminals' rows picked, Add jumper,
            # OK)
            strip = next((x for x in strips_mod.find(p) if x.tag == tag), None)
            if strip is None:
                return
            lay = strips_mod.Layout(strip)
            want = {(e.attrs.get("TERM") or "").strip() for e in ts}
            rows = [i for i, r in enumerate(lay.rows) if r["num"] in want]
            if len(rows) != len(ts):
                return
            n_undo = len(p.undo_stack)
            # (the strip's jumper kept for numbers whose terminals were erased: new ones given
            # those numbers are on it already, and Add jumper has nothing to add, no step; the
            # long battery, 0.37, seed 8743, step 1476: TB5's 2-5 kept, the new 3, 4 and 5)
            already = len({lay.rows[i]["jumper"] for i in rows} - {None}) == 1 and \
                all(lay.rows[i]["jumper"] is not None for i in rows)
            lay.add_jumper(rows)
            # (Add jumper bridges the terminals already jumpered to those picked too: a
            # terminal of the same number elsewhere on the strip, its jumper fed by a wire of
            # its own, feeds these as well; the sweep, 0.37, seed 10105, step 1635)
            jid = lay.rows[rows[0]]["jumper"]
            joined = any(r["jumper"] == jid and i not in rows for i, r in enumerate(lay.rows))
            with p.edit("Terminal strips") as ed:
                strips_mod.apply(ed, p, [lay])
            assert len(p.undo_stack) == n_undo + (0 if already else 1), \
                "jumpering terminals: %s" % ("a step for terminals on one jumper already"
                                             if already else "not one step")
            if already:
                BC.CHECKED["terminals jumpered together: on a jumper the strip kept"] += 1
        own_way = None
        if not jumpered and rnd.random() < 0.5:
            own_way = rnd.choice(["count", "suffix", "own"])
            fields = {fl.key: fl for _t, fs in props_panel.fields_for(
                win, p, s, [s.entities[ts[0].id]]) for fl, _v, _vr in fs}
            assert "wire_nums" in fields, "a terminal has no Wires leaving it in Properties"
            n_undo = len(p.undo_stack)
            with p.edit("Properties") as ed:
                fields["wire_nums"].put(ed, s, s.entities[ts[0].id], own_way)
            assert len(p.undo_stack) == n_undo + 1, "Wires leaving it: not one step"
            assert s.entities[ts[0].id].wire_nums == own_way
        if any(terminal_way(s.entities[e.id]) != ("jumper" if jumpered else "own")
               for e in ts[1 if own_way else 0:]) or own_way and \
                terminal_way(s.entities[ts[0].id]) != own_way:
            return                      # (a terminal of that number elsewhere on another jumper)
        ws = [s.entities[i] for i in made]
        nums = [w.num for w in ws]
        if not all(nums) or any(w.num_lock or w.own_num or w.from_term for w in ws) or any(
                wirenums.tag_named(p, w) for w in ws) or wirenums.by_io_address(p):
            return
        assert len(set(nums)) == len(nums), "wires on terminals %s: numbers %s" % (
            [e.attrs.get("TERM") for e in ts], nums)
        st = p.tap_style(s)
        one = {"-1": r"-\d+", "a": r"[a-z]+", "-a": r"-[a-z]+"}[st]
        if jumpered:
            feeds = [m for m in nums if all(
                n == m or n.startswith(m) and re.fullmatch(one, n[len(m):]) for n in nums)]
            if not feeds and joined:
                # (fed from a terminal of the jumper outside these: every wire counted off
                # that one number)
                bases = {re.sub(one + "$", "", n) for n in nums}
                if len(bases) == 1 and all(n != b for n in nums for b in bases):
                    feeds = sorted(bases)
                    BC.CHECKED["terminals jumpered together: fed from a terminal already on "
                               "the jumper"] += 1
            assert len(feeds) == 1, "wires on %s jumpered together: %s, not one wire's " \
                "number and the others it with %s" % (
                    [tag + "-" + (e.attrs.get("TERM") or "") for e in ts], nums, st)
            BC.CHECKED["terminals jumpered together: one feeder, the rest counted off it"] += 1
        elif own_way in ("count", "suffix"):
            # (the top terminal's two wires: the one first in the numbering order feeds it,
            # read across then down on the sheet as laid out: on a sheet turned 180 or 270
            # degrees the right-hand one; the sweep, 0.38, seed 10607, step 697)
            def read_at(w):
                return min((-s.unturn(*q)[1], s.unturn(*q)[0]) for q in (w.points[0],
                                                                         w.points[-1]))
            first = 0 if read_at(ws[0]) < read_at(ws[1]) else 1
            f, o = nums[first], nums[1 - first]
            if s.rotation in (180, 270):
                BC.CHECKED["a terminal's own Wires leaving it, on a turned sheet"] += 1
            want = f + "-" + (ts[0].attrs.get("TERM") or "").strip()
            ok = o == want if own_way == "suffix" else \
                o.startswith(f) and re.fullmatch(one, o[len(f):]) is not None
            assert ok, "a terminal set to %s: in %s, out %s" % (own_way, f, o)
            BC.CHECKED["a terminal's own Wires leaving it: %s" % own_way] += 1
        else:
            assert not any(n.startswith(m) and TAP_END.fullmatch(n[len(m):]) for n in nums
                           for m in nums if n != m), "wires on terminals on no jumper " \
                "(each its own): %s" % nums
            BC.CHECKED["terminals on no jumper%s: numbers of their own" % (
                ", one set so" if own_way else "")] += 1

    def op_terminal_choice():
        # (0.36.12, the owner, Dec 11 2026: "Shouldn't I be able to select if I want this as a
        # new wire number or to be -1?": a wire on a terminal, its Wire number window asked
        # with the terminal's choice and answered From the terminal, A new number of its own
        # or As the project: from the terminal, the feeding wire's number and the terminal's
        # whatever the project says; a number of its own, not from the other wire, and that
        # one not from it; one Undo step)
        a = clear_of_drawing(s.k())
        if a is None or not wirenums.enabled(p):
            return
        k = s.k()
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Terminal"), {"TAG": "TB" + str(rnd.randint(1, 9))})
        v.input_text(fmt((a[0] + 3.0 * k, a[1])))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1:
            return
        t = new[0]
        with p.edit("terminal number") as ed:
            ed.change(s, t.copy(attrs=dict(t.attrs, TERM=str(rnd.randint(1, 40)))))
        t = s.entities[t.id]
        (_n1, q1), (_n2, q2) = sorted(t.pin_points(), key=lambda np_: np_[1])
        if abs(q1[1] - q2[1]) > 1e-6:
            return                      # (a terminal turned upright: not this step's shape)
        made = []
        for u, w_ in (((q1[0] - 3.0 * k, q1[1]), q1), (q2, (q2[0] + 3.0 * k, q2[1]))):
            got_before = set(s.entities)
            v.run(C.WireCmd)
            type_in(v, fmt(u), fmt(w_))
            finish()
            got = [e for i, e in s.entities.items() if i not in got_before and
                   isinstance(e, M.Wire)]
            if len(got) != 1 or len(got[0].points) != 2:
                return
            made.append(got[0].id)
        if any(wirenums.taps(s, s.entities[i]) is not None or
               wirenums.pin_partner(s, s.entities[i]) is not None for i in made):
            return                      # (landed on another wire too: a tap's window instead)
        pick = rnd.choice([1, 1, 0])
        other = made[1 - pick]
        choice = rnd.choice(["term", "own", ""])
        n_undo = len(p.undo_stack)
        before_doc = norm(p.to_dict())
        asked = []

        def ask(n, tap_of=None, own="", locked=False):
            asked.append(win._asking_term)
            return n, choice, locked
        win.ask_wire_number = ask
        try:
            win.edit_wire_number(s.entities[made[pick]])
        finally:
            win.__dict__.pop("ask_wire_number", None)
        assert asked and asked[0] is not None and asked[0][0].endswith(
            "-" + t.attrs["TERM"]), "a wire on terminal %s-%s: its window asked %r" % (
            t.attrs.get("TAG"), t.attrs.get("TERM"), asked)
        BC.CHECKED["a wire on a terminal: its window offers how it leaves it"] += 1
        me, it = s.entities[made[pick]], s.entities[other]
        assert wirenums.wire_choice(me) == choice, "chose %r for a wire leaving a terminal, " \
            "kept %r" % (choice, wirenums.wire_choice(me))
        plain = me.num and it.num and not me.num_lock and not it.num_lock and not (
            wirenums.tag_named(p, me) or wirenums.tag_named(p, it) or
            wirenums.by_io_address(p)) and terminal_way(s.entities[t.id]) != "jumper"
        # (a terminal on a jumper, its number one a jumpered terminal of that strip has
        # already: both its wires are counted off the jumper's feeder, 258-1 and 258-c, not
        # one from the other; the sweep, 0.37.7, seed 10411, step 1293)
        term = t.attrs["TERM"]
        if plain and choice == "term":
            assert me.num == it.num + "-" + term, "a wire numbered from terminal %s: %s, the " \
                "wire feeding it %s (%s)" % (term, me.num, it.num, choice or "the project's")
            BC.CHECKED["a wire leaving a terminal, from the terminal: the feeder's and the "
                       "terminal's"] += 1
        elif plain and choice == "own":
            assert not me.num.startswith(it.num + "-") and \
                not it.num.startswith(me.num + "-"), "a wire on terminal %s given a number of " \
                "its own: %s, the other %s" % (term, me.num, it.num)
            BC.CHECKED["a wire leaving a terminal, a number of its own: neither from the "
                       "other"] += 1
        if len(p.undo_stack) != n_undo:
            assert len(p.undo_stack) == n_undo + 1, "a terminal wire's choice: not one step"
            p.undo()
            assert norm(p.to_dict()) == before_doc, "Undo didn't put a terminal wire's " \
                "choice back"
            p.redo()

    def op_command_list():
        # (0.36.11, the owner, Dec 11 2026: "whichever option in the drop down that is
        # highlighted needs to be able to press enter to select it"): a CAD command's short name
        # typed, or two letters of one, in the command line as keys; its list highlights the
        # first row, a short name typed exactly being that row, and Enter runs it
        from PySide6.QtCore import QEvent, Qt as _Qt
        from PySide6.QtGui import QKeyEvent
        from kanzonascad import commandline as CL
        cl = win.cmdline
        if v.cmd is not None or cl.commands is None:
            return
        cads = [en for en in cl.commands() if en.cad and en.enabled()]
        shorts = [(x, en) for en in cads for x in en.shorts if len(x) >= 2 and x.isalpha()]
        if not shorts:
            return
        x, en = rnd.choice(shorts)
        typed = x.lower() if rnd.random() < 0.7 else x[:2].lower()
        cl.edit.setFocus()
        cl.edit.clear()
        for ch in typed:
            cl.edit.insert(ch)
            cl.edit.textEdited.emit(cl.edit.text())
        if not cl.list_shown():
            cl.edit.clear()
            return
        shown = list(cl._shown)
        assert cl._list.currentRow() == 0, "the command list: no row highlighted to start"
        t = CL.fold(typed).strip()
        exact = [e for e in shown if CL.fold(e.name).strip() == t or
                 any(CL.fold(y).strip() == t for y in e.shorts)]
        if exact:
            assert shown[0] is exact[0], "the command list: %r typed, %s first, not %s" % (
                typed, shown[0].name, exact[0].name)
            BC.CHECKED["command list: a short name typed exactly is the first row"] += 1
        top = shown[0]
        if not top.cad:
            cl.edit.clear()
            cl.hide_list()
            return                      # (a menu command: not run here)
        cl.eventFilter(cl.edit, QKeyEvent(QEvent.Type.KeyPress, _Qt.Key_Return,
                                          _Qt.KeyboardModifier.NoModifier))
        assert not cl.list_shown(), "the command list still open after Enter"
        assert cl.recent[:1] == [top.name], "Enter on %r ran %s, not the row highlighted, %s" % (
            typed, cl.recent[:1], top.name)
        BC.CHECKED["command list: Enter runs the row highlighted"] += 1
        if v.cmd is not None:
            v.cancel()

    def op_gauge_edge():
        # (0.36.11, the owner, Dec 11 2026: "the wire gauge and color label should avoid the
        # border. It should treat inside the title block as page bounds": two wires of a size
        # drawn in from the sheet's left edge, turning down a little way (the photo's, their
        # bundle's label out over the row letters), or along the title block's top; with
        # nothing else near, every label of theirs inside the zones and off the title block)
        k = s.k()
        page = s.zone_frame()
        tb = None
        if not s.reserve and s is not p.title_block:
            from kanzonascad.sheetframe import title_block_rect
            tb = title_block_rect(p, s)
        paths = []
        if tb is not None and rnd.random() < 0.4:
            area = (tb[0] - 4.5 * k, tb[3], tb[2], tb[3] + 1.0 * k)
            for j in range(2):
                y = tb[3] + (0.125 + 0.25 * j) * k
                paths.append([(tb[0] - 4.0 * k, y), (tb[2] - 0.2 * k, y)])
        else:
            y = page[1] + rnd.uniform(2.0, max(2.0, (page[3] - page[1]) / k - 1.5)) * k
            # (on the 1/8" grid, as the battery's other drawing: a wire at any y left a
            # symbol's pin, dropped on the grid later, a hair from it: seed 927, step 695)
            y = page[1] + round((y - page[1]) / (0.125 * k)) * 0.125 * k
            if tb is not None and y - 1.2 * k < tb[3] and page[0] + 2.0 * k > tb[0]:
                return
            area = (page[0], y - 1.2 * k, page[0] + 2.0 * k, y + 0.6 * k)
            for j, r in enumerate((1.3, 1.1)):
                yy = y - 0.25 * j * k
                paths.append([(page[0] + 0.25 * k, yy), (page[0] + r * k, yy),
                              (page[0] + r * k, yy - 0.6 * k)])
        if area[0] < page[0] or area[2] > page[2] or area[1] < page[1] or area[3] > page[3]:
            return
        if any(True for _e in s.query(area)):
            return                      # (only with the edge's room free)
        made = []
        for pts in paths:
            got_before = set(s.entities)
            v.run(C.WireCmd)
            type_in(v, *[fmt(q) for q in pts])
            finish()
            got = [e for i, e in s.entities.items() if i not in got_before and
                   isinstance(e, M.Wire)]
            if len(got) != 1:
                return
            made.append(got[0].id)
        # (as the photo's: on two layers of a gauge and a color each, the colors shown, the
        # label long enough to reach past the border: "14 AWG BLU/WHT, BLU")
        lays = (("EDGE 24VDC BLU-WHT", "BLU/WHT"), ("EDGE 24VDC BLU", "BLU"))
        with p.edit("wire size") as ed:
            for name, color in lays:
                if name not in p.layers:
                    ed.layer(name, None, M.Layer(name, "#0000ff", awg="14",
                                                 wire_color=color).to_dict())
            for j, i in enumerate(made):
                ed.change(s, s.entities[i].copy(awg=rnd.choice(["14", "16", "12"]),
                                                layer=lays[j % 2][0], show_color=True,
                                                show_gauge=None))
        if not p.settings.get("wire_gauge_shown", True) or any(
                not p.layers[n].visible for n, _c in lays if n in p.layers):
            return
        mine = [t for t, _m, runs in wirenums.gauge_owners(p, s)
                if any(i in made for run in runs for i in run)]
        assert mine, "wires of a size by the edge: no label"
        for t in mine:
            b = t.bbox()
            assert page[0] <= b[0] and page[1] <= b[1] and b[2] <= page[2] and \
                b[3] <= page[3], "gauge label %r at %s, outside the zones %s" % (t.text, b, page)
            assert tb is None or not (b[0] < tb[2] and b[2] > tb[0] and b[1] < tb[3] and
                                      b[3] > tb[1]), \
                "gauge label %r at %s, on the title block %s" % (t.text, b, tb)
        BC.CHECKED["gauge labels by the edge: inside the zones, off the title block"] += 1

    def junction_numbers(before_wires, after_wires, t, run, branch, shape, loose=(), others=()):
        """A terminal put on a junction: its wires as before, but the branch's number, worked
        out here from the project's settings and the run's number (0.34.4, the owner: "tb902-11
        needs to be 2011-11"; his TB902-31 on a junction of 2011, its branch 2011-31). The run
        and every wire away from it keep their numbers; numbered from the run, the branch is
        the run's number, a dash and the terminal's, a letter after it when that is taken;
        through the tap numbering instead (the project's taps numbered the same as the run,
        wires leaving a terminal numbered on their own, the terminal with no number yet, no
        numbering) it keeps its own. A + has no branch: each wire there keeps its number or
        takes another's, a dash and the terminal's. Drops left off the bus (loose) are taps
        still: numbered as the project numbers taps (448-1, 448a: the run's and more). Others: the branches of other terminals
        put on the same run at once, each checked with its own."""
        from kanzonascad import wirenums
        was = {x[0]: x[2] for x in before_wires}
        now = {x[0]: x[2] for x in after_wires}
        term = (t.attrs.get("TERM") or "").strip()
        st = p.settings
        on = (wirenums.enabled(p) and wirenums.terminal_numbering(p, t) == "suffix" and
              st.get("tap_numbers", "same") != "same" and term)
        for i in now:
            if i in run or i in loose or i in others or (i in branch and on):
                continue
            assert now[i] == was[i], "a terminal at a %s renumbered wire %r: %r -> %r" % (
                shape, i, was[i], now[i])
        runs = {now[i] for i in run}
        if shape == "plus":
            for i in run:
                assert now[i] == was[i] or on and any(
                    re.fullmatch(re.escape(x) + "-" + re.escape(term) + "[a-z]*", now[i] or "")
                    for x in runs if x and x != now[i]), \
                    "a terminal on a + renumbered %r -> %r" % (was[i], now[i])
            return
        # (a run with no number, its page's counts all taken, takes the one its branch gave
        # up becoming the run's and the terminal's: the sweep, 0.41, seed 14603, step 590: the
        # branch 299, the run none, then 299-34 and 299)
        freed = {was[i] for i in branch if was[i]}
        for i in run:
            if was[i] is None and now[i] is not None:
                assert now[i] in freed, "a run with no number took %r, not its branch's %r" % (
                    now[i], sorted(freed))
                BC.CHECKED["a terminal on a tee: a run with no number takes its branch's"] += 1
        assert all(now[i] == was[i] or was[i] is None and now[i] in freed for i in run), \
            "the run's number changed at a %s: %r" % (shape, [(was[i], now[i]) for i in run])
        r = next(iter(runs)) if len(runs) == 1 else None
        taps = st.get("tap_numbers", "same")
        for i in loose:
            assert not r or now[i] is None or taps == "own" or (
                now[i] == r if taps == "same" else now[i].startswith(r) and now[i] != r), \
                "a drop off %s numbered %r, taps numbered %s" % (r, now[i], taps)
        if not on or not r:
            return
        for i in branch:
            assert re.fullmatch(re.escape(r) + "-" + re.escape(term) + "[a-z]*", now[i] or ""), \
                "the branch off %s at %s-%s numbered %r, not %s-%s" % (
                    r, t.attrs.get("TAG"), term, now[i], r, term)
        BC.CHECKED["a terminal on a junction: its branch the run's number and the terminal's"] += 1

    def op_terminal_tee():
        # (the owner, Dec 1 2026, replacing 0.31.1's pin on the tee) a strip's Terminal
        # clicked through Insert onto a tee (a run with a drop off it: the run one wire or two
        # ending there) or a + of four wire ends, held by any pin or its middle, sometimes
        # turned by hand: its middle goes on the junction in place of the dot, no wire is
        # changed, and every wire there lands on it, the branch on its second side. Worked out
        # from the wires before and after, not from the code
        a = clear_of_drawing(s.k())
        if a is None:
            return
        L = 1.0 * s.k()
        u = rnd.choice([(1.0, 0.0), (0.0, 1.0)])
        d = rnd.choice([(-u[1], u[0]), (u[1], -u[0])])
        shape = rnd.choice(["through", "ends", "plus"])

        def at(v_, t):
            return (a[0] + v_[0] * t, a[1] + v_[1] * t)
        with p.edit("tee to land on") as ed:
            if shape == "through":
                ed.add(s, M.Wire([at(u, -L), at(u, L)]))
            else:
                ed.add(s, M.Wire([at(u, -L), a]))
                ed.add(s, M.Wire([a, at(u, L)]))
            ed.add(s, M.Wire([a, at(d, L)]))
            if shape == "plus":
                ed.add(s, M.Wire([a, at(d, -L)]))

        def ways(q):
            out = set()
            for w in s.wires():
                if w.touches(q, wires.TOL):
                    out |= wires._ways_out(w, q)
            return out
        before_ways = ways(a)
        before_wires = sorted((w.id, tuple(map(tuple, w.points)), w.num) for w in s.wires())
        before = set(s.entities)
        v.run(C.InsertCmd, lib.get("symbol", "Terminal"), {"TAG": "TB" + str(rnd.randint(1, 9))})
        for _b in range(rnd.choice([0, 0, 1, 2])):
            v.input_text("B")           # (held by pin 2, or by its middle: no matter)
        if rnd.random() < 0.2:
            v.input_text("R")           # (turned by hand: kept, still on the junction)
        v.input_text(fmt(a))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        assert len(new) == 1, "the terminal wasn't placed at the junction"
        t = new[0]
        (_n1, p1), (_n2, p2) = t.pin_points()
        mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        assert G.dist(mid, a) <= 1e-9, "the terminal at a %s isn't centered on it: %r, %r" % (
            shape, mid, a)
        if rnd.random() < 0.6:
            # (numbered, as typed in its properties: TB902-31's branch 2011-31, junction_numbers)
            with p.edit("terminal number") as ed:
                t = ed.change(s, t.copy(attrs=dict(t.attrs, TERM=str(rnd.randint(1, 40)))))
        after_wires = sorted((w.id, tuple(map(tuple, w.points)), w.num) for w in s.wires())
        assert [x[:2] for x in after_wires] == [x[:2] for x in before_wires], \
            "a terminal at a %s changed its wires: %r -> %r" % (shape, before_wires, after_wires)
        here = {w.id for w in s.wires() if w.touches(a, wires.TOL)}
        across = {w.id for w in s.wires() if w.id in here and
                  abs(G.dist(w.points[0], w.points[-1]) - abs(
                      (w.points[-1][0] - w.points[0][0]) * u[0] +
                      (w.points[-1][1] - w.points[0][1]) * u[1])) <= 1e-9}
        junction_numbers(before_wires, after_wires, t, across if shape != "plus" else here,
                         set() if shape == "plus" else here - across, shape)
        assert ways(a) == before_ways, "the junction's ways changed"
        assert not any(G.dist(q, a) <= 1e-6 for q in wires.junctions(s)), \
            "a dot still shows under the terminal at a %s" % shape
        # every wire at the junction lands on it: the branch (no way straight across) on its
        # second side, the run on its first
        from kanzonascad import strips, wirenums
        roots = wirenums._sheet_groups(s)
        land = strips._landings(s)
        names = strips._pins(t)
        for w in s.wires():
            if not w.touches(a, wires.TOL):
                continue
            ws = wires._ways_out(w, a)
            straight = any((round(-k[0], 6), round(-k[1], 6)) in before_ways for k in ws)
            assert any(x is t for x, _p in land.get(roots[w.id], ())), \
                "wire %r at the junction doesn't land on the terminal" % (w.points,)
            if shape != "plus" and not straight:
                assert any(x is t and q == names[1] for x, q in land.get(roots[w.id], ())), \
                    "the branch %r isn't on the terminal's second side" % (w.points,)
        BC.CHECKED["terminal on a %s, in place of its dot" % (
            "+" if shape == "plus" else "tee")] += 1

    def op_terminals_on_junctions():
        # (the owner, Dec 1 2026) Terminals on junctions as a user runs it: a bus at a spot of
        # its own with drops off it, some drops selected, the command, a strip's tag typed,
        # Enter or a first number typed. Worked out here, not from junction_terms: a terminal
        # of that tag centered on each picked drop's junction, numbered up along the bus from
        # its start (no source here: its own end first top to bottom, then left to right), none a
        # number the strip had; no wire changed; those on the bus jumpered
        from kanzonascad import strips
        if s is p.title_block or s.kind != "schematic":
            return
        a = clear_of_drawing(s.k())
        if a is None:
            return
        k = s.k()
        u = rnd.choice([(1.0, 0.0), (0.0, -1.0)])         # (across left to right, or down)
        side = (u[1], -u[0]) if rnd.random() < 0.5 else (-u[1], u[0])
        n = rnd.randint(2, 5)

        def at(t, off=0.0):
            return (a[0] + u[0] * t + side[0] * off, a[1] + u[1] * t + side[1] * off)
        drops = []
        with p.edit("bus with drops") as ed:
            ed.add(s, M.Wire([at(0.0), at((n + 1) * k)]))
            for i in range(n):
                drops.append(ed.add(s, M.Wire([at((i + 1) * k), at((i + 1) * k, k)])))
        picked = sorted(rnd.sample(range(n), rnd.randint(1, n)))
        # (where there is room, a drop with a terminal ends on a destination arrow whose source
        # is elsewhere, wired to a pilot light there: the owner's TB902-2, Dec 8 2026, its
        # branch from ETH101's page; the terminal's branch lands past the arrow,
        # _branch_past_arrows. Every time: this step finds a junction only now and then)
        far = clear_of_drawing(k)
        arrow_drop = past = None
        if far is not None:
            i = rnd.choice(picked)
            arrow_drop = i
            name = "BX%d" % rnd.randint(100, 999)

            def put(ed, sym, pin_at, low=True, tag=None):
                d = M.ensure_block(ed, p, M.project_block(p, sym, "symbol") or
                                   lib.get("symbol", sym))
                ins = M.Insert(d.name, (0.0, 0.0), 0.0, k, False, {"TAG": tag} if tag else {},
                               d)
                pts = sorted(q for _pn, q in ins.pin_points())
                q = pts[0] if low else pts[-1]
                return ed.add(s, ins.copy(pos=(pin_at[0] - q[0], pin_at[1] - q[1])))
            with p.edit("arrows") as ed:
                put(ed, "Destination arrow", at((i + 1) * k, k), tag=name)
                past = ed.add(s, M.Wire([far, (far[0] + 2 * k, far[1])])).id
                put(ed, "Source arrow", far, tag=name)
                put(ed, "Pilot light", (far[0] + 2 * k, far[1]))
        tag = "TB" + str(rnd.randint(10, 19))
        # (0.32: the terminal block's holes, set now and then as Block properties sets them)
        from kanzonascad import junction_terms as JT
        tb = JT.terminal_block(p, lib)
        if tb is not None and rnd.random() < 0.4:
            with p.edit("holes") as ed:
                d = M.ensure_block(ed, p, tb)
                ed.block(M.BlockDef.from_dict(dict(d.to_dict(), holes=rnd.choice([0, 1, 3, 4]))))
        # (the strip's schematic terminals: its footprints in the panel are numbered apart, a
        # footprint TB11-19 placed before a schematic terminal 19 exists is that terminal's
        # once drawn (strips.held, the owner, Dec 7 2026); seed 36962, step 1080)
        had = {(e.attrs.get("TERM") or "").strip() for sh in p.sheets for e in sh.inserts()
               if (e.attrs.get("TAG") or "").upper() == tag and e.attrs.get("TERM") and
               not (e.defn is not None and e.defn.kind == "footprint")}
        before_wires = sorted((w.id, tuple(map(tuple, w.points)), w.num) for w in s.wires())
        before = set(s.entities)
        v.set_selection({drops[i].id for i in picked})
        v.run(C.TerminalsOnJunctionsCmd)
        if v.cmd is None:
            raise AssertionError("Terminals on junctions found no junction to put terminals on")
        v.input_text(tag)
        start = None
        if rnd.random() < 0.3:
            start = rnd.randint(1, 6)
            v.input_text(str(start))
        else:
            v.cmd.enter()
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        assert len(new) == len(picked), "%d terminals for %d junctions" % (len(new), len(picked))
        at_ = {}
        for e in new:
            (_n1, p1), (_n2, p2) = e.pin_points()
            at_[(round((p1[0] + p2[0]) / 2, 6), round((p1[1] + p2[1]) / 2, 6))] = e
        # (the bus's start: with its own ends on nothing, the end of a drop on a symbol, the
        # source; here the destination arrow's drop, where its wire comes from another page
        # (0.35.4), else the bus's own first end: the junctions go by their distance from it
        # along the wires, those as far by reading order, here the drop nearer at(0) first)
        if arrow_drop is not None:
            along = sorted(picked, key=lambda j: (abs(j - arrow_drop), j))
        else:
            along = list(picked)
        nums = []
        for i in along:
            q = at((i + 1) * k)
            e = at_.get((round(q[0], 6), round(q[1], 6)))
            assert e is not None, "no terminal centered on junction %r" % (q,)
            assert (e.attrs.get("TAG") or "").upper() == tag or e.attrs.get("PARENT"), \
                "a terminal of %r, not %s" % (e.attrs.get("TAG"), tag)
            nums.append(int(e.attrs["TERM"]))
        if arrow_drop is not None and along != picked:
            BC.CHECKED["terminals on junctions: numbered from a drop's arrow"] += 1
        # (0.32: as many drops a terminal as its holes, the source in the first hole of the
        # first: the j-th drop along this new bus in terminal (j + 1) // holes)
        # (1 hole reads as 2: a terminal has a wire on each side at least)
        h = (new[0].defn.holes or 2) if new[0].defn is not None else 2
        assert h != 1, "a terminal block of 1 hole"
        ranks = sorted(set(nums))
        assert nums == sorted(nums) and \
            [ranks.index(x) for x in nums] == [(j + 1) // h for j in range(len(nums))], \
            "numbered %r along the bus, %d holes a terminal" % (nums, h)
        if h != 2:
            BC.CHECKED["terminals on junctions: %s holes a terminal" % (
                "1" if h == 1 else "3 or 4")] += 1
        assert not ({str(x) for x in nums} & had), "a number %s had: %r" % (tag, nums)
        if start is not None:
            assert nums[0] >= start, "numbered from %d, not %d" % (nums[0], start)
        after_wires = sorted((w.id, tuple(map(tuple, w.points)), w.num) for w in s.wires())
        assert [x[:2] for x in after_wires] == [x[:2] for x in before_wires], \
            "Terminals on junctions changed wires"
        bus_id = next(w.id for w in s.wires() if w.id not in {x.id for x in drops} and
                      w.touches(at(0.0), wires.TOL) and w.touches(at((n + 1) * k), wires.TOL))
        for i in picked:
            q = at((i + 1) * k)
            # (the wire past the arrow carries the branch's number on: the branch's, 0.35.5,
            # the short battery, seed 11, step 68)
            junction_numbers(before_wires, after_wires, at_[(round(q[0], 6), round(q[1], 6))],
                             {bus_id}, {drops[i].id} | ({past} if i == arrow_drop and past
                                                        else set()), "bus",
                             loose={x.id for j, x in enumerate(drops) if j not in picked},
                             others={x.id for j, x in enumerate(drops) if j in picked and j != i}
                             | ({past} if past and i != arrow_drop else set()))
        if len(set(nums)) > 1:
            st = next((x for x in strips.find(p) if x.tag.upper() == tag), None)
            assert st is not None and any({str(x) for x in nums} <= set(g)
                                          for g in st.jumpers), \
                "%s's terminals on one bus not jumpered: %r" % (
                    tag, st.jumpers if st is not None else None)
            # (its holes: the bus in the first, once, then each drop in turn, none past the
            # last: worked out here from the drops and the holes)
            from kanzonascad import holes as HO
            g = next(x for x in HO.groups(p) if x.strip.tag.upper() == tag and
                     {str(y) for y in nums} <= {r.num for r in x.rows})
            mine = [x for x in g.entries if x.place[1].id in {e.id for e in new}]
            want = [(str(ranks[0]), 1)] + [(str(nums[j]), (j + 1) % h + 1)
                                           for j in range(len(nums))]
            assert [x.hole for x in mine] == want and mine[0].source, \
                "holes of %s: %r, worked out %r" % (tag, [x.hole for x in mine], want)
            BC.CHECKED["jumpered terminals: the source and each drop in its hole"] += 1
        BC.CHECKED["terminals on junctions: centered, numbered along the bus, jumpered"] += 1
        if far is not None:
            # (its branch past the arrow, checked now, while what it reaches is there: later
            # steps move and erase it)
            BC.strips_right(p)

    def op_fan():
        # (the owner, Dec 2 2026) Fan in/out as a user runs it: parallel wires at a spot of
        # their own, selected, the command, the cable's point clicked past their ends, a cable
        # name typed (or Enter for the one offered); then, half the time, the other end the same
        # way with the same name. Worked out here, not from fans.py: a marker on each wire's
        # end nearer the point, numbered 1, 2... as they read (top or left first), a
        # line from each to the point, no wire changed; the markers of one number at the two
        # ends are one wire (one group across the project)
        if s is p.title_block or s.kind != "schematic":
            return
        k = s.k()
        u = rnd.choice([(1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)])  # (toward the point)
        n = rnd.randint(2, 5)
        cable = "WF%d" % rnd.randint(100, 999999)
        if cable in fans.markers(p):
            return

        def one_end():
            a = clear_of_drawing(k)
            if a is None:
                return None
            left = (-u[1], u[0])
            ws = []
            with p.edit("conductors") as ed:
                for i in range(n):
                    o = (a[0] + left[0] * i * k * 0.5, a[1] + left[1] * i * k * 0.5)
                    end = (o[0] + u[0] * 2 * k, o[1] + u[1] * 2 * k)
                    ws.append(ed.add(s, M.Wire([o, end])))
            ends = [w.points[-1] for w in ws]
            mid = ends[n // 2]
            q = (mid[0] + u[0] * 2 * k + left[0] * 0.3 * k, mid[1] + u[1] * 2 * k + left[1] * 0.3 * k)
            before_wires = sorted((w.id, tuple(map(tuple, w.points))) for w in s.wires())
            before = set(s.entities)
            had = any(sh is s for sh, _j in fans.jackets(p, cable))
            v.set_selection({w.id for w in ws})
            v.run(C.FanCmd)
            if v.cmd is None:
                raise AssertionError("Fan in/out took none of %d wires" % n)
            v.input_text(fmt(q))
            if v.cmd is not None and getattr(v.cmd, "offer", None) == cable and \
                    rnd.random() < 0.5:
                v.cmd.enter()                   # (offered: the cable waiting elsewhere)
            else:
                v.input_text(cable)
            finish()
            new = [e for i, e in s.entities.items() if i not in before]
            ms = [e for e in new if fans.is_marker(e)]
            assert len(ms) == n, "%d markers for %d wires" % (len(ms), n)
            # (numbered as they read, 0.37.9: the top one first for wires running across, the
            # left one for wires running up or down, whichever way the cable goes; the owner,
            # "the cable inverted my wire numbers on the destination side")
            order = sorted(ends, key=(lambda e: (-e[1], e[0])) if u[1] == 0.0 else
                           (lambda e: (e[0], -e[1])))
            want = {i + 1: order[i] for i in range(n)}
            for m in ms:
                assert m.attrs.get("CABLE") == cable, "a marker of %r" % m.attrs.get("CABLE")
                c = int(m.attrs["COND"])
                assert G.dist(m.pin_points()[0][1], want[c]) < 1e-6, \
                    "conductor %d at %r, not %r" % (c, m.pin_points()[0][1], want[c])
            typed = tuple(float(c) for c in fmt(q).split(","))
            how = fan_lines(new, {int(m.attrs["COND"]): m.pin_points()[0][1] for m in ms},
                            typed, u, k, cable, jacket=not had)
            BC.CHECKED["fan in/out: lines curving in, the jacket and its line (%s)" % how] += 1
            after = sorted((w.id, tuple(map(tuple, w.points))) for w in s.wires())
            assert after == before_wires, "Fan in/out changed wires"
            return ws
        first = one_end()
        if first is None:
            return
        BC.CHECKED["fan in/out: markers numbered from the left, lines to the cable's point"] += 1
        if rnd.random() < 0.5:
            return
        second = one_end()
        if second is None:
            return
        gs = wirenums._assemble(p)[0]
        group = {(sh.id, w.id): g for g, nodes in gs.items() for sh, ws in nodes for w in ws}
        got = fans.markers(p)[cable]
        for c, ms in got.items():
            assert len(ms) == 2, "conductor %s of %s has %d ends" % (c, cable, len(ms))
            on = set()
            for sh, m in ms:
                q0 = m.pin_points()[0][1]
                on |= {group.get((sh.id, w.id)) for w in sh.query_point(q0, 1e-6)
                       if isinstance(w, M.Wire) and w.touches(q0, 1e-6)}
            on.discard(None)
            assert len(on) == 1, "conductor %s of %s: the two ends are %d wires" % (
                c, cable, len(on))
        BC.CHECKED["fan in/out: one wire per conductor through the two ends"] += 1

    def op_cable_arrows():
        # (0.37.7, the owner: a cable carried to another sheet by source and destination
        # arrows) as a user does it: wires fanned in at a spot of their own, Source/destination
        # arrows, a click on the open end of the line past the cable's jacket, a sheet picked
        # in the Sheets panel (this one, or another), a click at a free spot there, Enter;
        # then, half the time, wires fanned out from the jacket the arrow brought. Worked out
        # here, not from fans.py: the pair named by the cable, the source on the line's end
        # pointing on, the destination at the spot pointing back, a line on from it and the
        # jacket past that; one jacket of the cable on each sheet; no wire on the cable's line
        # or the arrows; each arrow showing the cable and the other's place
        nonlocal s
        if s is p.title_block or s.kind != "schematic" or s.report:
            # (shown: the title block, a panel or a report: to a schematic sheet, as a user
            # would go)
            sch = [sh for sh in p.sheets if sh is not p.title_block and
                   sh.kind == "schematic" and not sh.report]
            if not sch:
                return
            v.show_sheet(rnd.choice(sch).id)
            s = v.sheet()
        k = s.k()
        n = rnd.randint(2, 4)
        cable = "WC%d" % rnd.randint(100, 999999)
        if cable in fans.markers(p):
            return
        a = clear_of_drawing(k)
        if a is None:
            return
        ws = []
        with p.edit("conductors") as ed:
            for i in range(n):
                ws.append(ed.add(s, M.Wire([(a[0], a[1] - i * 0.5 * k),
                                            (a[0] + 2 * k, a[1] - i * 0.5 * k)])))
        q = (a[0] + 4 * k, a[1] - (n - 1) * 0.25 * k)
        v.set_selection({w.id for w in ws})
        v.run(C.FanCmd)
        v.input_text(fmt(q))
        v.input_text(cable)
        finish()
        src_sheet = s
        typed = tuple(float(c) for c in fmt(q).split(","))
        end = (typed[0] + fans.JACKET_L + fans.TAIL, typed[1])
        targets = [sh for sh in p.sheets if sh is not p.title_block and
                   sh.kind == "schematic" and not sh.report]
        t = rnd.choice(targets)
        kt = t.k()
        bb = t.extents()
        if t is src_sheet:
            bb = (bb[0], bb[1], max(bb[2], end[0]), bb[3]) if bb else None
        # (clear of the drawing by more than a click's reach at the view's zoom: zoomed out
        # to 0.2, 10 inches past the cable's own end was within the pick's 6 pixels of it,
        # and the command rightly said that is the end the source arrow goes on; seed 10663,
        # step 1747)
        reach = 6.0 / max(v.scale, 1e-9)
        spot = ((bb[2] if bb else 0.0) + max(10.0 * kt, 3.0 * reach),
                (bb[1] + bb[3]) / 2.0 if bb else 0.0)
        if abs(spot[0]) > FAR or abs(spot[1]) > FAR:
            return
        v.run(C.SignalArrowsCmd)
        v.cmd.pick(end)
        assert getattr(v.cmd, "src_cable", None) is not None, \
            "the end of %s's line wasn't taken" % cable
        v.show_sheet(t.id)
        s = v.sheet()
        v.cmd.pick(spot)
        finish()
        arrows = [(sh, e) for sh in p.sheets for e in sh.inserts()
                  if e.defn is not None and e.defn.wiring == "link" and
                  e.attrs.get("TAG", "").strip().upper() == cable]
        kinds_ = sorted(e.block for _sh, e in arrows)
        assert kinds_ == ["Destination arrow", "Source arrow"], \
            "%s's arrows: %r" % (cable, kinds_)
        src = next((sh, e) for sh, e in arrows if e.block == "Source arrow")
        dst = next((sh, e) for sh, e in arrows if e.block == "Destination arrow")
        assert src[0] is src_sheet and G.dist(src[1].pos, end) < 1e-6 and \
            abs(src[1].angle % 360.0) < 1e-9, "the source arrow of %s off its line's end" % cable
        assert dst[0] is t and G.dist(dst[1].pos, spot) < 1e-6 and \
            abs(dst[1].angle % 360.0 - 180.0) < 1e-9, "the destination of %s off the spot" % cable
        a2 = (spot[0] + fans.TAIL, spot[1])
        assert any(isinstance(e, M.Line) and G.dist(e.p1, spot) < 1e-6 and
                   G.dist(e.p2, a2) < 1e-6 for e in t.entities.values()), \
            "no line on from %s's destination" % cable
        js = [e for e in t.inserts() if e.block == "Cable jacket" and
              e.attrs.get("CABLE", "").upper() == cable]
        assert len(js) == 1, "%d jackets of %s where it arrives" % (len(js), cable)
        if t is not src_sheet:
            j = js[0]
            ja = math.radians(j.angle)
            ends = {(round(j.pos[0], 6), round(j.pos[1], 6)),
                    (round(j.pos[0] + math.cos(ja) * fans.JACKET_L, 6),
                     round(j.pos[1] + math.sin(ja) * fans.JACKET_L, 6))}
            want = {(round(a2[0], 6), round(a2[1], 6)),
                    (round(a2[0] + fans.JACKET_L, 6), round(a2[1], 6))}
            assert ends == want, "the jacket of %s isn't past its line" % cable
        for sh, e in arrows:
            assert not any(isinstance(w, M.Wire) and w.touches(pp, 1e-6)
                           for _n, pp in e.pin_points() for w in sh.query_point(pp, 1e-6)), \
                "a wire on %s's arrow" % cable
        from kanzonascad import xrefs
        texts = [x[2] for x in xrefs.live(p, src[0])]
        # (a place off the sheet's zones: its page and "?", 3-?, as every arrow's)
        want_text = "%s / %s" % (cable, p.zone_text(dst[0], *dst[1].pos) or
                                 "%s-?" % p.sheet_number(dst[0]))
        assert want_text in texts, "the source of %s shows %r, not %r" % (
            cable, [x for x in texts if cable in x], want_text)
        BC.CHECKED["cable arrows: named by the cable, the line and jacket where it arrives"] += 1
        if t is src_sheet or rnd.random() < 0.5:
            return
        qa = (a2[0] + fans.JACKET_L, a2[1])
        ws2 = []
        with p.edit("conductors") as ed:
            for i in range(n):
                y = qa[1] + (i - (n - 1) / 2.0) * 0.5 * kt
                ws2.append(ed.add(t, M.Wire([(qa[0] + 4 * kt, y), (qa[0] + 2 * kt, y)])))
        v.set_selection({w.id for w in ws2})
        v.run(C.FanCmd)
        v.input_text(fmt(qa))
        v.input_text(cable)
        finish()
        assert len([e for e in t.inserts() if e.block == "Cable jacket" and
                    e.attrs.get("CABLE", "").upper() == cable]) == 1, \
            "a second jacket of %s where it arrives" % cable
        got = fans.markers(p)[cable]
        assert all(len(ms) == 2 for ms in got.values()) and len(got) == n, \
            "%s's conductors: %r" % (cable, {c: len(ms) for c, ms in got.items()})
        # (the top conductor at the source the top one where it arrives, and so on down: the
        # owner, 0.37.9, "the cable inverted my wire numbers on the destination side")
        for sh in (src_sheet, t):
            tops = sorted((m for _c, ms_ in got.items() for s_, m in ms_ if s_ is sh),
                          key=lambda m: -m.pin_points()[0][1][1])
            assert [m.attrs["COND"] for m in tops] == [str(i + 1) for i in range(n)], \
                "%s's conductors on sheet %s from the top: %r" % (
                    cable, p.sheet_number(sh), [m.attrs["COND"] for m in tops])
        BC.CHECKED["cable arrows: fanned out from the jacket it brought, one wire each"] += 1

    def op_conductor_number():
        # (0.37.9, the owner, Dec 13 2026: "I changed the conductor numbers (to letters) on the
        # source of a cable but they didn't change on the destination on another sheet") as a
        # user does it: a fan marker of a conductor with a marker at each end, its Conductor
        # typed in Properties. Worked out from the markers: both ends show the new number, named
        # by it when the cable has no conductor of that number yet, still a pair; one step;
        # Undo puts both back
        nonlocal s
        from kanzonascad import props_panel
        pairs = [(c, n, ms) for c, by in fans.markers(p).items() for n, ms in by.items()
                 if len(ms) == 2]
        if not pairs:
            return
        cable, n, ms = rnd.choice(pairs)
        sh, e = rnd.choice(ms)
        other = next(x for x in ms if x[1] is not e)
        taken = set(fans.markers(p)[cable])
        new = rnd.choice([c for c in "ABCDEFGHJK" if c not in taken] or ["Z9"])
        if rnd.random() < 0.2 and len(taken) > 1:
            new = rnd.choice(sorted(taken - {n}))       # (a number the cable has already)
        if new in taken and len(fans.markers(p)[cable][new]) != 2:
            return
        if v.sheet() is not sh:
            v.show_sheet(sh.id)
            s = v.sheet()
        fields = {fl.key: fl for _t, fs in props_panel.fields_for(win, p, sh, [e])
                  for fl, _v, _vr in fs}
        assert "attr_COND" in fields, "a fan marker has no Conductor in Properties"
        n_undo = len(p.undo_stack)
        before_doc = norm(p.to_dict())
        tags_were = [x[1].attrs["TAG"] for x in ((sh, e), other)]
        # (the new number's name on another marker, another conductor's: kept, still a pair;
        # seed 37134, step 745: B's pair named WF598947-D, 5 renumbered D kept WF598947-5)
        pair_ids = {(sh.id, e.id), (other[0].id, other[1].id)}
        named = {(x.attrs.get("TAG") or "").strip().upper() for sx in p.sheets
                 for x in sx.inserts()
                 if x.block == fans.MARKER and (sx.id, x.id) not in pair_ids}
        with p.edit("Properties") as ed:
            fields["attr_COND"].put(ed, sh, e, new)
        assert len(p.undo_stack) == n_undo + 1, "a conductor renumbered: not one step"
        now = [(x[0], x[0].entities.get(x[1].id)) for x in ((sh, e), other)]
        assert all(x is not None for _s, x in now), "a renumbered conductor's marker went away"
        conds = [x.attrs.get("COND") for _s, x in now]
        assert conds == [new, new], "conductor %s of %s renumbered %s at one end: the ends " \
            "show %r" % (n, cable, new, conds)
        # (a marker named by its number takes the new number's name, unless the cable has
        # that number already; a name typed instead, as seed 11's "A", stays)
        tags = [x.attrs.get("TAG") for _s, x in now]
        want = [fans.name_of(cable, new)
                if new not in taken and w.upper() == fans.name_of(cable, n).upper() and
                fans.name_of(cable, new).upper() not in named else w
                for w in tags_were]
        assert tags == want, "conductor %s of %s renumbered %s: named %r, not %r" % (
            n, cable, new, tags, want)
        BC.CHECKED["a cable's conductor renumbered at one end: the other end follows"] += 1
        if rnd.random() < 0.5:
            p.undo()
            assert norm(p.to_dict()) == before_doc, "Undo didn't put a conductor's number back"

    def op_cable_rename(sh=None, j=None, new=None, via=None):
        # (the owner, Dec 14 2026: renaming a cable's jacket renames its cable) as a user does
        # it: a jacket selected, its Cable typed in the Properties panel. Worked out here, not
        # from fans.py: every marker, jacket and cable arrow of the old name takes the new
        # one (a marker named by its cable and conductor, W101-3, renamed with it; one typed
        # kept), unless two cables share the name (a conductor of it with more than two
        # markers): then those on the jacket's sheet alone. via: markers in jacket j, their
        # Cable typed instead (op_marker_cable: since 0.39.1 that renames the jacket's)
        from kanzonascad import props_panel
        nonlocal s
        if j is None:
            js = [(sh, e) for sh in p.sheets for e in sh.inserts()
                  if e.block == "Cable jacket" and (e.attrs.get("CABLE") or "").strip()]
            if not js:
                return
            sh, j = rnd.choice(js)
            new = "WR%d" % rnd.randint(100, 999999)
        old = j.attrs["CABLE"].strip().upper()
        if any((e.attrs.get("CABLE") or "").strip().upper() == new or
               (e.attrs.get("TAG") or "").strip().upper().startswith(new)
               for x in p.sheets for e in x.inserts()):
            return
        ends = {}
        for x in p.sheets:
            for e in x.inserts():
                if e.block == "Fan in/out marker" and (e.attrs.get("TAG") or "").strip() and \
                        (e.attrs.get("CABLE") or "").strip().upper() == old:
                    c = (e.attrs.get("COND") or "").strip()
                    ends[c] = ends.get(c, 0) + 1
        shared = any(n > 2 for n in ends.values())

        def named(e):
            if e.block in ("Fan in/out marker", "Cable jacket"):
                return (e.attrs.get("CABLE") or "").strip().upper()
            if e.block in wirenums.ARROWS:
                return (e.attrs.get("TAG") or "").strip().upper()
            return None
        want = {}
        for x in p.sheets:
            for e in x.inserts():
                if named(e) == old:
                    renamed = not shared or x is sh
                    tag = (e.attrs.get("TAG") or "").strip()
                    if e.block == "Fan in/out marker":
                        c = (e.attrs.get("COND") or "").strip()
                        if renamed and tag.upper() == "%s-%s" % (old, c):
                            tag = "%s-%s" % (new, c)
                    elif e.block in wirenums.ARROWS and renamed:
                        tag = new
                    want[(x.id, e.id)] = (new if renamed else old, tag)
        # (a Destination arrow linked by hand to a Source arrow renamed, its Comes from:
        # "sheet id:id", takes the source's new name on any sheet: a linked destination
        # follows its source whatever it becomes, wirenums.follow_links)
        for x in p.sheets:
            for e in x.inserts():
                if e.block != wirenums.ARROWS[1]:
                    continue
                link = (e.attrs.get("FROM") or "").split(":")
                if len(link) == 2 and link[0].isdigit() and link[1].isdigit():
                    src = (int(link[0]), int(link[1]))
                    sx = p.sheet_by_id(src[0])
                    se = sx.entities.get(src[1]) if sx is not None else None
                    if se is not None and getattr(se, "block", None) == wirenums.ARROWS[0] \
                            and want.get(src, (None, None))[1] == new and \
                            want.get((x.id, e.id), (None, None))[1] != new:
                        want[(x.id, e.id)] = (new, new)
                        BC.CHECKED["a jacket renamed: a destination linked to its arrow "
                                   "follows"] += 1
                    elif se is not None and getattr(se, "block", None) == \
                            wirenums.ARROWS[0] and (x.id, e.id) in want and \
                            want.get(src, (None, None))[1] != new:
                        # (and one whose source keeps its name keeps showing it, though on
                        # the jacket's sheet: a name two cables share, renamed on the
                        # destination's sheet only; the sweep, 0.38, seed 11612, step 1119)
                        keep = (se.attrs.get("TAG") or "").strip()
                        want[(x.id, e.id)] = (keep.upper(), keep)
                        BC.CHECKED["a jacket renamed: a destination linked to an arrow "
                                   "not renamed keeps its name"] += 1
        if shared:
            # (and, as 0.38 pairs them, a conductor of the old cable whose markers on the
            # jacket's sheet took the new name, left on exactly two markers elsewhere, each
            # with no name or one of its own after the old cable, not one name already, and
            # its conductor's name on no third marker: both take that name; the long battery,
            # 0.38, seed 9981, step 294)
            names, left, moved = {}, {}, set()
            for x in p.sheets:
                for e in x.inserts():
                    if e.block != "Fan in/out marker":
                        continue
                    c = (e.attrs.get("COND") or "").strip()
                    cab, t = want.get((x.id, e.id), (
                        (e.attrs.get("CABLE") or "").strip().upper(),
                        (e.attrs.get("TAG") or "").strip()))
                    if t:
                        names[t.upper()] = names.get(t.upper(), 0) + 1
                    if cab == old:
                        left.setdefault(c, []).append(((x.id, e.id), t.upper()))
                    elif (x.id, e.id) in want:
                        moved.add(c)
            for c, got in left.items():
                tags_ = [t for _k, t in got]
                w = "%s-%s" % (old, c)
                if not c or c not in moved or len(got) != 2 or (
                        tags_[0] == tags_[1] and tags_[0]) or \
                        names.get(w.upper(), 0) > sum(1 for t in tags_ if t == w.upper()) or \
                        not all(not t or (names.get(t, 0) == 1 and t.startswith(old + "-"))
                                for t in tags_):
                    continue
                for k, _t in got:
                    want[k] = (old, w)
                BC.CHECKED["a jacket renamed: the old cable's ends left paired"] += 1
        v.show_sheet(sh.id)
        s = v.sheet()
        typed = [j] if via is None else via
        v.set_selection({e.id for e in typed})
        win.props_fill()
        by_key = {fl.key: fl for _t, fls in props_panel.fields_for(
            win, p, sh, [sh.entities[e.id] for e in typed]) for fl, _v, _x in fls}
        assert "attr_CABLE" in by_key, "a jacket's Cable not offered in Properties"
        win.props_apply(by_key["attr_CABLE"], new if via is None else new.lower())
        for (sid, eid), (name, tag) in want.items():
            e = p.sheet_by_id(sid).entities.get(eid)
            assert e is not None, "renaming %s took away one of its objects" % old
            assert named(e) == name and (e.attrs.get("TAG") or "").strip() == tag, \
                "%s renamed %s: %s has %s/%s, not %s/%s" % (
                    old, new, e.block, named(e), e.attrs.get("TAG"), name, tag)
        BC.CHECKED["a jacket renamed: its cable follows" +
                   (" (a name two cables share: its sheet only)" if shared else "") +
                   (" (typed on its markers)" if via is not None else "")] += 1

    def op_marker_cable():
        # (the owner, Dec 15 2026: "I still wasn't able to change the cable number": a
        # marker's Cable had no field) as a user does it: some of one cable's markers on a
        # sheet selected, their Cable typed in the Properties panel. Worked out here, not from
        # fans.py: each takes the new name in capitals, and its name follows when it was the
        # old cable's and its conductor's (W101-3 to W200-3; one typed stays); nothing else
        # on any sheet changes cable
        from kanzonascad import props_panel
        nonlocal s
        ms = {}
        for sh in p.sheets:
            for e in sh.inserts():
                c = (e.attrs.get("CABLE") or "").strip()
                if e.block == "Fan in/out marker" and c:
                    ms.setdefault((sh.id, c.upper()), []).append(e)
        if not ms:
            return
        (sid, old), got = rnd.choice(sorted(ms.items(), key=lambda kv: (kv[0], len(kv[1]))))
        sh = p.sheet_by_id(sid)
        pick = rnd.sample(got, rnd.randint(1, len(got)))
        new = "wm%d" % rnd.randint(100, 999999)
        if any((e.attrs.get("CABLE") or "").strip().upper() == new.upper()
               for x in p.sheets for e in x.inserts()):
            return
        inside = [j for j in (BC.marker_jacket(sh, e) for e in pick) if j is not None]
        if inside:
            # (a marker in a jacket carries its cable: typed, the jacket's is renamed, and
            # the whole cable with it, 0.39.1)
            op_cable_rename(sh, inside[0], new.upper(), via=pick)
            return
        before = {(x.id, e.id): (e.attrs.get("CABLE"), e.attrs.get("TAG"))
                  for x in p.sheets for e in x.inserts() if e.block == "Fan in/out marker"}
        want = {}
        for e in pick:
            c = (e.attrs.get("COND") or "").strip()
            tag = (e.attrs.get("TAG") or "").strip()
            want[(sh.id, e.id)] = (new.upper(), ("%s-%s" % (new.upper(), c))
                                   if tag.upper() == ("%s-%s" % (old, c)).upper() else tag)
        # (two ends of one conductor typed together stay as they were, paired or apart: they
        # came from one conductor together, and a marker left unnamed stays unnamed; 0.40,
        # seeds 10651 and 14007, and 0.40.1, the nightly 202612203, step 2491. Until 0.41 this
        # step still paired two apart, named and unnamed, on a new cable: the sweep, seed
        # 14402, step 1116)
        by_cond = {}
        for e in pick:
            by_cond.setdefault((e.attrs.get("COND") or "").strip(), []).append(e)
        for c, es in by_cond.items():
            tags_ = {(e.attrs.get("TAG") or "").strip().upper() for e in es}
            if c and len(es) == 2 and len(tags_) == 2:
                BC.CHECKED["a marker's Cable typed: two ends apart stay apart"] += 1
        v.show_sheet(sh.id)
        s = v.sheet()
        v.set_selection({e.id for e in pick})
        win.props_fill()
        by_key = {fl.key: fl for _t, fls in props_panel.fields_for(
            win, p, sh, [sh.entities[e.id] for e in pick]) for fl, _v, _x in fls}
        assert "attr_CABLE" in by_key, "a marker's Cable not offered in Properties"
        win.props_apply(by_key["attr_CABLE"], new)
        for x in p.sheets:
            for e in x.inserts():
                key = (x.id, e.id)
                if key in want:
                    got_ = ((e.attrs.get("CABLE") or "").strip(),
                            (e.attrs.get("TAG") or "").strip())
                    assert got_ == want[key], "a marker's Cable %s typed %r: %r, not %r" % (
                        old, new, got_, want[key])
                elif key in before and e.block == "Fan in/out marker":
                    assert e.attrs.get("CABLE") == before[key][0], \
                        "typing %s's Cable on %d marker(s) changed another's: %r to %r" % (
                            old, len(pick), before[key][0], e.attrs.get("CABLE"))
        BC.CHECKED["a marker's Cable typed in Properties"] += 1

    def op_sym_joined():
        # (the owner's PLC, Dec 15 2026: Joined lines typed in a symbol's Block properties
        # "didn't take", and its two addresses, each two texts, weren't centered) a symbol's
        # block given two attributes and a joined line of them through Block properties'
        # own step (block_with_details), the line at a spot of its own or under the tag; the
        # parts typed in the Properties panel, the network with its dot or without. Worked
        # out here: the line shows the network, one dot, the host; at its spot when it has one;
        # its parts not drawn as well; hidden, its parts are drawn again
        from kanzonascad import library_panel, props_panel
        nonlocal s
        syms_ = [(sh, e) for sh in p.sheets for e in sh.inserts()
                 if e.defn is not None and e.defn.kind == "symbol" and e.defn.tag_pos is not None
                 and e.defn.role == "device" and not e.defn.builtin]
        if not syms_:
            return
        sh, e = rnd.choice(syms_)
        d = e.defn
        at = rnd.random() < 0.5
        # (its spot clear of the block's other lines: lines laid over each other spread
        # apart as their text grows (0.39.1), as the owner's MTR201's do; seed 39201 step
        # 5853, a Fuses 3-pole's RATING at (0, -0.535))
        others = [a["pos"] for a in d.attr_texts
                  if not str(a["attr"]).startswith("BATJ")] + \
            ([d.tag_pos] if d.tag_pos is not None else [])
        spot = (0.0, min([-0.55] + [q[1] - 0.5 for q in others if abs(q[1] + 0.55) < 0.5]))
        if "BATJIP" not in d.label_joins:
            nd = M.BlockDef.from_dict(d.to_dict())
            have = {a["attr"] for a in nd.attr_texts}
            nd.attr_texts = list(nd.attr_texts) + [
                a for a in ({"attr": "BATJNET", "pos": spot, "height": 0.08, "align": "right"},
                            {"attr": "BATJHOST", "pos": spot, "height": 0.08, "align": "left"})
                if a["attr"] not in have]
            if at and "BATJIP" not in have:
                nd.attr_texts.append({"attr": "BATJIP", "pos": spot, "height": 0.08})
            nd, _pins = library_panel.block_with_details(nd, {"label_joins": dict(
                nd.label_joins, BATJIP="{BATJNET}.{BATJHOST}")})
            assert "BATJIP" in nd.label_joins, "Block properties dropped a symbol's joined line"
            with p.edit("Block properties") as ed:
                ed.block(nd)
        d = p.blocks[d.name]
        at = any(a["attr"] == "BATJIP" for a in d.attr_texts)
        if at:
            spot = next(tuple(a["pos"]) for a in d.attr_texts if a["attr"] == "BATJIP")
            # (a line added to the block since, or one at a spot of its own, can lie over
            # it: then it spreads, and its exact spot isn't checked)
            alone = not any(
                G.dist(tuple(a["pos"]), spot) < 1.2 * max(a["height"], 0.08)
                for a in d.attr_texts if not str(a["attr"]).startswith("BATJ"))
        net = rnd.choice(["192.168.1", "192.168.1.", "10.0.0"])
        host = str(rnd.randint(1, 254))
        v.show_sheet(sh.id)
        s = v.sheet()
        v.set_selection({e.id})
        win.props_fill()
        by_key = {fl.key: fl for _t, fls in props_panel.fields_for(win, p, sh, [sh.entities[e.id]])
                  for fl, _v, _x in fls}
        assert "attr_BATJNET" in by_key and "attr_BATJIP" not in by_key, \
            "a joined line's parts not offered, or the line itself offered to type: %r" % sorted(
                k for k in by_key if k.startswith("attr_"))
        win.props_apply(by_key["attr_BATJNET"], net)
        cur = sh.entities[e.id]
        with p.edit("host") as ed:
            cur = ed.change(sh, cur.copy(attrs=dict(cur.attrs, BATJHOST=host), hidden=sorted(
                set(cur.hidden) - {"BATJIP"}), label="" if at else "BATJIP"))
        cur = sh.entities[e.id]
        want = "%s.%s" % (net.rstrip("."), host)
        drawn = cur.attr_spots()
        spots = {n: q for n, q, _a, _x in drawn}
        # (texts grown for the sheet's scale, or to a copy's own size, spread apart where they
        # would lie over each other at their grown size, 0.39.1: then its exact spot isn't
        # checked either; seed 1048 step 771, a Motor 3-phase turned on a 1:16 sheet, its
        # ratings stacked across and BATJIP among them)
        base = {x["attr"]: x["height"] for x in d.attr_texts}
        grew = any(abs(x["height"] - base.get(n, x["height"])) > 1e-12 for n, _q, _a, x in drawn)
        assert "BATJIP" in spots and cur.shown_value("BATJIP") == want, \
            "joined line BATJIP %s: %r shown, want %r" % (
                "at its spot" if at else "under the tag", cur.shown_value("BATJIP")
                if "BATJIP" in spots else None, want)
        assert not {"BATJNET", "BATJHOST"} & set(spots), \
            "BATJIP shown, its parts drawn too: %r" % sorted(spots)
        exact = at and alone and not grew and not set(cur.attr_at) - {"BATJNET", "BATJHOST"}
        if exact:
            q = cur.to_world(spot)
            assert G.dist(spots["BATJIP"], q) < 1e-9, "BATJIP at %r, its spot %r" % (
                spots["BATJIP"], q)
        with p.edit("hide") as ed:
            ed.change(sh, cur.copy(hidden=sorted(set(cur.hidden) | {"BATJIP"})))
        spots = {n for n, *_x in sh.entities[e.id].attr_spots()}
        assert {"BATJNET", "BATJHOST"} <= spots and "BATJIP" not in spots, \
            "BATJIP hidden: %r drawn" % sorted(spots)
        BC.CHECKED["a symbol's joined line" + ((" at its spot" if exact else
                                                 " at its spot, beside other lines") if at
                                                else " under its tag")] += 1

    def op_fan_pins():
        # (0.32.1, the owner: Fan in/out from an M12 port's pins) as a user does it: the master
        # inserted off on its own, maybe a wire on one of its pins, nothing selected, Fan in/out,
        # a click on a pin, Enter, the cable's point anywhere round it, a name. Worked out here
        # from the block's pins: one marker on each pin of that port without a wire (not the
        # other port's), named by the pin, on a wire from its pin a stub long; the corner pins'
        # out away from the port's middle, the middle pin's between them, no two markers on
        # each other; a line from each to the point; the wires drawn before untouched
        if s is p.title_block or s.kind != "schematic":
            return
        k = s.k()
        o = clear_of_drawing(k)
        if o is None:
            return
        before = set(s.entities)
        v.run(C.InsertCmd, m12, {})
        v.input_text(fmt(o))
        finish()
        new = [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]
        if len(new) != 1 or len(new[0].pin_points()) != 10:
            return
        e = new[0]
        pins = e.pin_points()
        port = rnd.choice([0, 5])
        mid = (sum(pins[port + i][1][0] for i in range(5)) / 5,
               sum(pins[port + i][1][1] for i in range(5)) / 5)
        wired = set()
        if rnd.random() < 0.3:
            # (a corner pin's wire straight out from the port, clear of its other pins)
            j = port + rnd.randrange(4)
            a = pins[j][1]
            with p.edit("a wire on a pin") as ed:
                ed.add(s, M.Wire([a, (a[0] + 3 * (a[0] - mid[0]), a[1] + 3 * (a[1] - mid[1]))]))
            wired.add(j)
        ang = rnd.uniform(0, 2 * math.pi)
        q = (mid[0] + 4 * k * math.cos(ang), mid[1] + 4 * k * math.sin(ang))
        before_wires = sorted((w.id, tuple(map(tuple, w.points))) for w in s.wires())
        before = set(s.entities)
        cable = "WP%d" % rnd.randint(100, 999999)
        if cable in fans.markers(p):
            return
        v.set_selection(set())
        v.run(C.FanCmd)
        assert v.cmd is not None and v.cmd.select_click(pins[port + rnd.randrange(5)][1]), \
            "Fan in/out didn't take a click on a pin"
        v.cmd.enter()
        v.input_text(fmt(q))
        v.input_text(cable)
        finish()
        new = [x for i, x in s.entities.items() if i not in before]
        ms = {m.attrs["COND"]: m for m in new if fans.is_marker(m)}
        want = {pins[port + i][0] for i in range(5) if port + i not in wired}
        assert set(ms) == want, "markers %s for the port's free pins %s" % (
            sorted(ms), sorted(want))
        stubs = [w for w in new if isinstance(w, M.Wire)]
        # (the owner, Dec 4 2026: the markers in a column on the cable's side, each pin's wire
        # at 45 degrees then straight to its marker, none crossing, then the lines together)
        dx, dy = q[0] - mid[0], q[1] - mid[1]
        u = (1.0 if dx >= 0 else -1.0, 0.0) if abs(dx) >= abs(dy) else \
            (0.0, 1.0 if dy >= 0 else -1.0)
        A = lambda x: x[0] * u[0] + x[1] * u[1]
        B = lambda x: -x[0] * u[1] + x[1] * u[0]
        front = max(A(pins[port + i][1]) for i in range(5))
        at, segs = {}, {}
        for i in range(5):
            if port + i in wired:
                continue
            n, a = pins[port + i]
            m = ms[n]
            assert m.attrs["TAG"] == "%s-%s" % (cable, n)
            b = m.pin_points()[0][1]
            got = [w for w in stubs if G.dist(w.points[0], a) < 1e-9 and
                   G.dist(w.points[-1], b) < 1e-9]
            assert len(got) == 1, "no wire from pin %s to its marker" % n
            for x, y in zip(got[0].points, got[0].points[1:]):
                da, db = A(y) - A(x), B(y) - B(x)
                assert da > 1e-9 * k and (abs(db) < 1e-9 * k or abs(abs(db) - da) < 1e-9 * k), \
                    "pin %s's wire not out at 45 degrees and straight" % n
            at[n], segs[n] = b, list(zip(got[0].points, got[0].points[1:]))
        cols = {round(A(b), 6) for b in at.values()}
        assert len(cols) == 1, "the markers not in one column on the cable's side"
        need = max([front + fans.STUB * k] + [A(pins[port + i][1]) + abs(
            B(at[pins[port + i][0]]) - B(pins[port + i][1])) for i in range(5)
            if port + i not in wired])
        assert abs(min(A(b) for b in at.values()) - need) < 1e-6 * k, \
            "the markers' column not just past the pins (%g, not %g)" % (
                min(A(b) for b in at.values()), need)
        bs = sorted(B(b) for b in at.values())
        assert all(y - x > fans.APART * k - 1e-9 * k for x, y in zip(bs, bs[1:])), \
            "two markers closer than 1/4 inch"
        names = sorted(segs)
        for i, x in enumerate(names):
            for y in names[i + 1:]:
                assert not any(G.dist_to_segment(c, a0, b0) < 1e-9 * k or
                               G.dist_to_segment(d, a0, b0) < 1e-9 * k or
                               bool(G.segment_intersections(a0, b0, c, d))
                               for a0, b0 in segs[x] for c, d in segs[y]), \
                    "the wires of pins %s and %s meet" % (x, y)
        # (to the point as typed: fmt keeps 12 digits, 1711.02575258 for 1711.0257525787613;
        # the long battery, 0.32.1, seed 7203, step 948)
        typed = tuple(float(c) for c in fmt(q).split(","))
        how = fan_lines(new, at, typed, u, k)
        BC.CHECKED["fan in/out: lines curving in, the jacket and its line (%s)" % how] += 1
        after = sorted((w.id, tuple(map(tuple, w.points))) for w in s.wires()
                       if w.id not in {x.id for x in stubs})
        assert after == before_wires, "Fan in/out changed wires drawn before"
        BC.CHECKED["fan in/out from a connector's pins"] += 1

    def op_number_footprints():
        # (0.31.1) Number terminal footprints as a user does it: a DIN rail drawn (across or
        # up and down, from either end), terminal block footprints placed on it through
        # Insert at spots in any order (turned or not, answered None when asked which
        # terminal), selected, then the command: the strip's tag typed (a strip of the
        # drawing's or a new one), Renumber or Skip when some are numbered, the first number
        # typed or Enter. Worked out here, not from fpnumber: the numbers go up along the rail
        # (left to right, top to bottom), from the lowest no other footprint of the strip has
        # (or the one typed), passing over those; each linked to the strip's symbol when there
        # is one, and to the schematic terminal of its number when there is one; one Undo step
        from kanzonascad import panelwiring, strips
        if s is p.title_block or s.kind != "panel":
            return
        names = [n for n in lib.blocks("footprint")[0]
                 if panelwiring.terminal_block(lib.get("footprint", n))]
        o = clear_of_drawing(s.k())
        if not names or o is None:
            return
        across = rnd.random() < 0.6
        length = 6.0
        ends = [o, (o[0] + length, o[1])] if across else [o, (o[0], o[1] - length)]
        if rnd.random() < 0.5:
            ends.reverse()
        v.run(C.RailCmd)
        v.input_text(fmt(ends[0]))
        v.input_text(fmt(ends[1]))
        finish()
        defn = lib.get("footprint", rnd.choice(names))
        k = rnd.randint(2, 6)
        spots = rnd.sample(range(1, 11), k)             # (0.5" apart along the rail)
        turns = rnd.randint(0, 3)
        made = []
        for j in spots:
            q = (o[0] + j * 0.5, o[1]) if across else (o[0], o[1] - j * 0.5)
            off = M.Insert(defn.name, (0.0, 0.0), 90.0 * turns, 1.0, False, {},
                           defn).to_world(defn.rail_point())
            before = set(s.entities)
            v.run(C.InsertCmd, defn, {})
            for _t in range(turns):
                v.input_text("R")
            v.input_text(fmt((q[0] - off[0], q[1] - off[1])))
            if v.cmd is not None and v.cmd.pending is not None:
                v.input_text("N")
            finish()
            made += [e for i, e in s.entities.items() if i not in before and
                     panelwiring.terminal_block(e.defn)]
        if len(made) != k:
            return
        # (some numbered already, by the strip's terminal number typed in Properties)
        tbs = [e for sh in p.sheets for e in sh.inserts() if strips.is_strip_device(e)
               and e.attrs.get("TAG")]
        tag = rnd.choice(tbs).attrs["TAG"].strip().upper() if tbs and rnd.random() < 0.6 \
            else "TB%d" % rnd.randint(901, 905)
        with p.edit("some numbered") as ed:
            for e in made:
                if rnd.random() < 0.25:
                    ed.change(s, s.entities[e.id].copy(attrs=dict(
                        s.entities[e.id].attrs, TAG=tag, TERM=str(rnd.randint(1, 30)))))
        made = [s.entities[e.id] for e in made]
        dev = next((e for e in tbs if e.attrs["TAG"].strip().upper() == tag), None)
        dev_id = dev.attrs.get("DEV") if dev is not None else None
        if dev_id:
            # (the strip as it is now: the edit above can move its page, the bill of
            # materials growing by a page, and its tag with it, seed 32301, X2402 -> X2502;
            # the footprints typed with its tag follow it, tags.sync_pages)
            dev = tags_mod.devices(p)[dev_id][1]
            tag = dev.attrs["TAG"].strip().upper()
        ids = {e.id for e in made}

        def of_strip(e):
            par = (e.attrs.get("PARENT") or "").strip()
            if par:
                return par == dev_id
            return (e.attrs.get("TAG") or "").strip().upper() == tag
        renumber = rnd.random() < 0.5
        todo = [e for e in made if renumber or not e.attrs.get("TERM")]
        keep = {e.id for e in todo}
        others = {(e.attrs.get("TERM") or "").strip() for sh in p.sheets if sh.kind == "panel"
                  for e in sh.inserts() if e.id not in keep and panelwiring.terminal_block(
                      e.defn) and (e.attrs.get("TERM") or "").strip() and of_strip(e)}
        typed = rnd.choice([None, None, rnd.randint(1, 20)])
        first = typed
        if first is None:
            first = 1
            while str(first) in others:
                first += 1
        mine_numbered = any(e.attrs.get("TERM") for e in made)
        tagged = any((e.attrs.get("TAG") or "").strip() for e in made)
        before_doc = norm(p.to_dict())
        n_undo = len(p.undo_stack)
        v.set_selection(ids)
        v.run(C.NumberFootprintsCmd)
        if not tagged:
            v.input_text(tag)
        if mine_numbered:
            v.input_text("R" if renumber else "S")
        if v.cmd is not None:
            v.input_text(str(typed) if typed is not None else "")
        assert v.cmd is None, "Number terminal footprints still asking"
        if not todo:
            assert norm(p.to_dict()) == before_doc, "nothing to number, yet something changed"
            return
        # (along the rail: rightward or downward, by each one's rail point)
        axis = (lambda q: q[0]) if across else (lambda q: -q[1])
        order = sorted(todo, key=lambda e: axis(e.to_world(e.defn.rail_point())))
        want, n = [], first
        for _e in order:
            while str(n) in others:
                n += 1
            want.append(str(n))
            n += 1
        got = [s.entities[e.id].attrs.get("TERM") for e in order]
        assert got == want, "footprints numbered %s along the rail, not %s (others %s)" % (
            got, want, sorted(others))
        sch = set()
        for sh in p.sheets:
            for e in sh.inserts():
                # (a terminal block of several poles with no number of its own: its poles are
                # 1, 2, 3..., linked as such; the Linux build, seed 832, step 549: TB303's
                # three-phase block with no TERM, footprint TB303-1 on its first pole)
                if strips.is_terminal(e) and ((e.attrs.get("TERM") or "").strip() or
                                              BC.block_poles(e)):
                    par = (e.attrs.get("PARENT") or "").strip()
                    if (dev_id and par == dev_id) or (
                            not par and (e.attrs.get("TAG") or "").strip().upper() == tag):
                        # (a terminal block of several poles: a number for each pole, 0.34.3)
                        poles = BC.block_poles(e)
                        sch.update(BC.block_pole_numbers(e, len(poles)) if poles else
                                   [e.attrs["TERM"].strip()])
        w = panelwiring.wiring(p)
        for e in order:
            now = s.entities[e.id]
            if dev_id:
                assert now.attrs.get("PARENT") == dev_id, "a numbered footprint not linked " \
                    "to its strip %s" % tag
            else:
                assert now.attrs.get("TAG", "").upper() == tag and not now.attrs.get("PARENT")
            u = w.fp_unit.get((s.id, e.id))
            has = u is not None and any(strips.is_terminal(x) for _sh, x in u.symbols)
            assert has == (now.attrs["TERM"] in sch), \
                "%s-%s linked to a schematic terminal: %s, drawn: %s" % (
                    tag, now.attrs["TERM"], has, now.attrs["TERM"] in sch)
        BC.CHECKED["terminal footprints numbered along the rail"] += 1
        assert len(p.undo_stack) == n_undo + 1, "Number terminal footprints: not one step"
        after = norm(p.to_dict())
        p.undo()
        assert norm(p.to_dict()) == before_doc, "Undo didn't take the numbering back whole"
        p.redo()
        assert norm(p.to_dict()) == after, "Redo didn't put the numbering back"
        BC.CHECKED["terminal footprints numbered: one Undo step"] += 1

    def op_check_project():
        # (0.34: Check project through its command, as a user would: what it lists worked out
        # here from every object, not from checks.py: the wire ends no other wire runs through
        # and no pin is on, and the tags two devices have; then a row clicked goes to it, and a
        # check turned off lists none of its own, one Undo step)
        from kanzonascad import checks
        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QPainterPath, QPolygonF
        panels = [sh for sh in p.sheets if sh.kind == "panel" and any(
            tags_mod.is_footprint(e) for e in sh.inserts())]
        if not panels and rnd.random() < 0.5:
            # (a panel sheet with a few footprints on it, placed as Insert footprint does, on
            # no device, for the enclosure to hold or not)
            sh = p.make_sheet("Panel %d" % rnd.randint(1, 99))
            sh.kind = "panel"
            with p.edit("New sheet") as ed:
                ed.add_sheet(sh, rnd.randint(0, len(p.sheets)))
            was_sheet = v.sheet_id
            v.show_sheet(sh.id)
            k = sh.k()
            for _i in range(rnd.randint(1, 3)):
                v.run(C.InsertCmd, lib.get("footprint", rnd.choice(fps)), {})
                type_in(v, fmt((rnd.uniform(2, 30) * k, rnd.uniform(2, 18) * k)))
                if v.cmd is not None:
                    v.input_text("N")
                finish()
            v.show_sheet(was_sheet)
            panels = [sh]
        if panels and rnd.random() < 0.6:
            # (an enclosure drawn as a user does: Rectangle on a layer PANEL, ENCLOSURE or
            # BACKPANEL, round the footprints with a margin that may leave some outside)
            sh = rnd.choice(panels)
            boxes = [checks.fp_box(e) for e in sh.inserts() if tags_mod.is_footprint(e)]
            boxes = [b for b in boxes if b is not None]
            if boxes:
                name = rnd.choice(["PANEL", "Enclosure", "backpanel"])
                if name not in p.layers:
                    with p.edit("layer") as ed:
                        ed.layer(name, None, M.Layer(name).to_dict())
                k = sh.k()
                was_sheet, was_layer = v.sheet_id, v.current_layer
                v.show_sheet(sh.id)
                v.current_layer = name
                m = [rnd.choice([-0.5, 0.25, 1.0]) * k for _i in range(4)]
                v.run(C.RectangleCmd)
                type_in(v, fmt((min(b[0] for b in boxes) - m[0], min(b[1] for b in boxes) - m[1])),
                        fmt((max(b[2] for b in boxes) + m[2], max(b[3] for b in boxes) + m[3])))
                finish()
                v.current_layer = was_layer
                v.show_sheet(was_sheet)
        win.acts["check_project"].trigger()
        APP.processEvents()
        assert not win.checks_dock.isHidden(), "Check project didn't open its panel"
        got = win.checks_panel.table
        rows = [got.topLevelItem(i).data(0, Qt.UserRole) for i in range(got.topLevelItemCount())]
        off = checks.checks_off(p)
        if "open_ends" not in off and sum(len(sh.wires()) for sh in p.sheets) <= 600:
            want = set()
            for sh in p.sheets:
                ws, pins = sh.wires(), [q for e in sh.inserts() for _n, q in e.pin_points()]
                for w in ws:
                    if G.dist(w.points[0], w.points[-1]) <= 1e-6:
                        continue
                    for q in (w.points[0], w.points[-1]):
                        on = any(o.id != w.id and any(
                            G.dist_to_segment(q, a, b) <= 1e-6
                            for a, b in zip(o.points, o.points[1:])) for o in ws) or \
                            any(G.dist(q, r) <= 1e-6 for r in pins)
                        if not on:
                            want.add((sh.id, w.id, round(q[0], 6), round(q[1], 6)))
            listed = {(x.sheet.id, x.ids[0], round((x.box[0] + x.box[2]) / 2, 6),
                       round((x.box[1] + x.box[3]) / 2, 6)) for x in rows if x.check == "open_ends"}
            assert listed == want, "Check project's open wire ends: listed %s, not listed %s" % (
                sorted(listed - want)[:3], sorted(want - listed)[:3])
            BC.CHECKED["check project: open wire ends as the wires and pins say"] += 1
        if "dup_tags" not in off:
            by = {}
            for sh in p.sheets:
                for e in sh.inserts():
                    t = (e.attrs.get("TAG") or "").strip().upper()
                    if t and "?" not in t and tags_mod.is_device(e):
                        # (by sheet and id: an id is a sheet's own, and two devices of one tag
                        # on two sheets may have the same one, P1248 both 4 on sheets 11 and
                        # 12, the nightly's seed 202612081, step 1299)
                        by.setdefault(t, set()).add((sh.id, e.id))
            want = {i for ids in by.values() if len(ids) > 1 for i in ids}
            listed = {(x.sheet.id, i) for x in rows if x.check == "dup_tags" for i in x.ids}
            assert listed == want, "Check project's duplicate tags: %s listed, %s not" % (
                sorted(listed - want)[:3], sorted(want - listed)[:3])
            BC.CHECKED["check project: duplicate tags as the devices say"] += 1
        if "dup_footprints" not in off:
            from kanzonascad import panelwiring
            by = {}
            for sh in p.sheets:
                for e in sh.inserts():
                    t = (e.attrs.get("TAG") or "").strip().upper()
                    if t and "?" not in t and tags_mod.is_footprint(e) and \
                            not panelwiring.terminal_block(e.defn) and \
                            not panelwiring.end_piece(e.defn):
                        # (an end plate or end stop is no device's since 0.39.3: two with a
                        # tag typed on them are no device's two footprints; the sweep, 0.40,
                        # seed 13710, step 1175)
                        # (0.39: a device's footprint and each of its extra parts' are one
                        # each, Add part: two of the device, or two of one part, are two)
                        by.setdefault((t, (e.attrs.get("ADDON") or "").strip().upper()),
                                      set()).add((sh.id, e.id))
            want = {i for ids in by.values() if len(ids) > 1 for i in ids}
            listed = {(x.sheet.id, i) for x in rows if x.check == "dup_footprints"
                      for i in x.ids}
            assert listed == want, "Check project's two footprints of a device: %s listed, " \
                "%s not" % (sorted(listed - want)[:3], sorted(want - listed)[:3])
            BC.CHECKED["check project: two footprints of a device, as the footprints say"] += 1
        if "lost_device" not in off:
            # (a footprint tagged as no schematic device or strip, the owner, Dec 8 2026: also
            # framed orange on the drawing, with the orange marks on)
            devs = {e.attrs["DEV"]: e for sh in p.sheets for e in sh.inserts()
                    if tags_mod.is_device(e) and e.attrs.get("DEV")}
            names = {(e.attrs.get("TAG") or "").strip().upper() or e.block
                     for e in devs.values()}
            names |= {(e.attrs.get("TAG") or "").strip().upper() or e.block
                      for sh in p.sheets if sh.kind != "panel" for e in sh.inserts()
                      if strips_mod.is_terminal(e)}
            from kanzonascad.panelwiring import end_piece
            want = set()
            for sh in p.sheets:
                if sh.kind != "panel":
                    continue
                for e in sh.inserts():
                    t = (e.attrs.get("TAG") or "").strip().upper()
                    # (a strip's end plate or end stop is no device's, 0.39.3: never one of
                    # no device, whatever tag it carries; seed 1051 step 741, an End stop
                    # tagged NT326-4)
                    if tags_mod.is_footprint(e) and t and "?" not in t and t not in names and \
                            e.attrs.get("PARENT") not in devs and \
                            not end_piece(e.defn):
                        want.add((sh.id, e.id))
            # (0.39, Add part: and an extra part's footprint its device no longer has)
            lost_parts = BC.lost_part_footprints(p)
            want |= lost_parts
            BC.CHECKED["check project: an extra part's footprint its device no longer "
                       "has"] += len(lost_parts)
            listed = {(x.sheet.id, i) for x in rows if x.check == "lost_device" for i in x.ids}
            assert listed == want, "Check project's footprints of no device: %s listed, %s " \
                "not" % (sorted(listed - want)[:3], sorted(want - listed)[:3])
            from kanzonascad import missing_fp
            for sh in p.sheets:
                boxes = set(missing_fp.marks(p, sh))
                assert not missing_fp.marks_on(p) or all(
                    sh.entities[i].bbox() in boxes for sid, i in want if sid == sh.id), \
                    "a footprint of no device not framed orange"
            if want:
                BC.CHECKED["check project: footprints of no device, framed orange"] += 1
        if "outside" not in off:
            # (worked out with Qt's own path: the largest closed outline on those layers, by
            # its area, and each footprint's box, 0.01" on paper in from its edges, wholly in it)
            want = set()
            for sh in p.sheets:
                if sh.kind != "panel":
                    continue
                best, most = None, 0.0
                for e in sh.entities.values():
                    if type(e) is not M.Polyline or not e.closed or \
                            (e.layer or "").upper() not in ("PANEL", "ENCLOSURE", "BACKPANEL"):
                        continue
                    poly = QPolygonF([QPointF(*q) for q in e.points])
                    path = QPainterPath()
                    path.addPolygon(poly)
                    path.closeSubpath()
                    pts = e.points
                    area = abs(sum(a[0] * b[1] - b[0] * a[1]
                                   for a, b in zip(pts, pts[1:] + pts[:1]))) / 2
                    if area > most:
                        best, most = path, area
                if best is None:
                    continue
                eps = 0.01 * sh.k()
                for e in sh.inserts():
                    b = checks.fp_box(e) if tags_mod.is_footprint(e) else None
                    if b is None:
                        continue
                    # (a footprint narrower than the two margins is its middle: main's sweep,
                    # Dec 9 2026, seed 8801, step 730, a 0.4" terminal on a 1:73 sheet, the
                    # margin 0.73", its box shrunk past itself and off the enclosure)
                    x0, x1 = (b[0] + eps, b[2] - eps) if b[2] - b[0] > 2 * eps else \
                        ((b[0] + b[2]) / 2,) * 2
                    y0, y1 = (b[1] + eps, b[3] - eps) if b[3] - b[1] > 2 * eps else \
                        ((b[1] + b[3]) / 2,) * 2
                    r = QRectF(x0, y0, max(x1 - x0, 1e-9), max(y1 - y0, 1e-9))
                    if not best.contains(r):
                        want.add((sh.id, e.id))     # (an id is its sheet's own)
                BC.CHECKED["check project: footprints outside the enclosure, by Qt's path"] += 1
            listed = {(x.sheet.id, i) for x in rows if x.check == "outside" for i in x.ids}
            assert listed == want, "Check project's footprints outside: %s listed, %s not" % (
                sorted(listed - want)[:3], sorted(want - listed)[:3])
        on_sheet = [(i, x) for i, x in enumerate(rows) if x.sheet is not None]
        if on_sheet:
            i, x = rnd.choice(on_sheet)
            got.itemClicked.emit(got.topLevelItem(i), 0)
            APP.processEvents()
            assert v.sheet_id == x.sheet.id, "a row clicked didn't show its sheet"
            assert v.sel == {j for j in x.ids if j in v.sheet().entities}, \
                "a row clicked didn't select what it is about"
            BC.CHECKED["check project: a row clicked goes to it"] += 1
        if rows:
            # (a row marked OK: no longer listed, one step; Undo lists it again)
            x = rnd.choice(rows)
            n_undo = len(p.undo_stack)
            assert win.mark_ok([x], True), "a row marked OK changed nothing"
            assert len(p.undo_stack) == n_undo + 1, "marked OK: not one step"
            assert x.ok_key() not in [y.ok_key() for y in checks.run(p)], \
                "a row marked OK still listed: %s" % x.text
            assert x.ok_key() in [y.ok_key() for y in checks.run(p, marked=True) if y.ok], \
                "a row marked OK not among those marked"
            p.undo()
            assert x.ok_key() in [y.ok_key() for y in checks.run(p)], \
                "Undo of Mark as OK didn't list it again: %s" % x.text
            BC.CHECKED["check project: a row marked OK, one Undo step"] += 1
        key = rnd.choice([k for k, _t, _l in checks.CHECKS])
        n_undo = len(p.undo_stack)
        if win.set_check(key, key in off):
            assert len(p.undo_stack) == n_undo + 1, "a check turned on or off: not one step"
            now = [x for x in checks.run(p) if x.check == key]
            if key not in off:
                assert now == [], "a check turned off still lists"
            else:
                # (on, it lists what it finds by itself: maybe nothing, seed 8212 at step 2799)
                level = next(lv for k, _t, lv in checks.CHECKS if k == key)
                alone = [x for x in checks._FIND[key](p, level) if not checks.is_ok(p, x)]
                assert len(now) == len(alone), "a check turned on lists %d of its %d" % (
                    len(now), len(alone))
            p.undo()
            assert checks.checks_off(p) == off, "Undo didn't put the checks back"
            BC.CHECKED["check project: a check turned on or off, one Undo step"] += 1
        win.checks_dock.hide()

    def op_detail():
        # (0.33: Detail view through its command: a window, a rectangle or a circle, on the
        # sheet shown; a scale typed or Enter; placed on this sheet or another, gone to while
        # the command goes on. The pair worked out from what was typed; then each half
        # double-clicked goes to the other)
        nonlocal s
        from kanzonascad import details
        src = s
        shape = rnd.choice(["rect", "circle"])
        a, b = pt(), pt()
        typed_a = tuple(float(c) for c in fmt(a).split(","))
        typed_b = tuple(float(c) for c in fmt(b).split(","))
        if shape == "rect" and (abs(typed_a[0] - typed_b[0]) < 1e-9 or
                                abs(typed_a[1] - typed_b[1]) < 1e-9):
            return
        if shape == "circle" and G.dist(typed_a, typed_b) < 1e-9:
            return
        v.run(C.DetailCmd)
        if src not in p.sheets:
            assert v.cmd is None, "Detail view started on the title block"
            BC.CHECKED["detail view: refused on the title block"] += 1
            return
        target = rnd.choice(p.sheets)
        how = rnd.choice(["enter", "2:1", "1:2", "3x", "1.5"])
        # (0.33.2: a scale typed again while it waits for its place, the owner, Dec 5 2026)
        again = rnd.choice([None, None, "2:1", "1:2", "3x", "1.5"])
        used = {e.letter for _sh, e in details.views(p)}
        before = {sh.id: set(sh.entities) for sh in p.sheets}
        try:
            if shape == "circle":
                v.input_text("C")
                v.input_text(fmt(a))
                v.input_text(fmt(b))
            else:
                v.input_text(fmt(a))
                v.input_text("#" + fmt(b))      # (a point: a plain x,y is the size)
            if how == "enter":
                v.cmd.enter()
            else:
                v.input_text(how)
            if target is not src:
                v.show_sheet(target.id)
                APP.processEvents()
                assert isinstance(v.cmd, C.DetailCmd), "Detail view stopped on another sheet"
            if again:
                v.input_text(again)
                assert isinstance(v.cmd, C.DetailCmd), "a scale typed again placed the detail"
            q = pt()
            v.input_text(fmt(q))
        finally:
            finish()
        typed_q = tuple(float(c) for c in fmt(q).split(","))
        new = {sh.id: [sh.entities[i] for i in sh.entities if i not in before[sh.id]]
               for sh in p.sheets}
        got_c = [e for e in new[src.id] if isinstance(e, M.Callout)]
        got_d = [e for e in new[target.id] if isinstance(e, M.Detail)]
        assert len(got_c) == 1 and len(got_d) == 1, \
            "Detail view made %d callouts and %d details" % (len(got_c), len(got_d))
        c, d = got_c[0], got_d[0]
        # (on its own sheet only the detail: nothing it shows is an object there)
        assert len(new[target.id]) == (2 if target is src else 1), \
            "the detail's sheet got %d objects" % len(new[target.id])
        if shape == "rect":
            want = (min(typed_a[0], typed_b[0]), min(typed_a[1], typed_b[1]),
                    max(typed_a[0], typed_b[0]), max(typed_a[1], typed_b[1]))
        else:
            r = G.dist(typed_a, typed_b)
            want = (typed_a[0] - r, typed_a[1] - r, typed_a[0] + r, typed_a[1] + r)
        assert c.shape == shape and all(abs(x - y) <= 1e-9 * max(1.0, abs(y))
                                        for x, y in zip(c.box, want)), \
            "the callout's window is %s, not %s %s" % (c.box, shape, want)
        ratio = {"enter": 2 * src.scale, "2:1": 2.0, "1:2": 0.5, "3x": 3 * src.scale,
                 "1.5": 1.5}[again or how]
        assert abs(d.factor * target.scale - ratio) <= 1e-9 * ratio, \
            "the detail is at %g, not %g (typed %s)" % (d.factor * target.scale, ratio,
                                                        again or how)
        if again:
            BC.CHECKED["detail view: a scale typed again before its place"] += 1
        assert d.at == typed_q, "the detail is at %s, not %s" % (d.at, typed_q)
        assert c.link == d.link, "the callout and its detail aren't linked"
        n = 0
        while details.letter(n) in used:
            n += 1
        assert c.letter == details.letter(n), "letter %s, not the next free %s" % (
            c.letter, details.letter(n))
        # (as a DXF has it: every line inside the frame)
        fx0, fy0, fx1, fy1 = d.frame()
        eps = 1e-6 * max(1.0, abs(fx0), abs(fx1), abs(fy0), abs(fy1))
        for e in details.plain_entities(p, d):
            if isinstance(e, M.Line):
                for x, y in (e.p1, e.p2):
                    if shape == "circle":
                        assert G.dist((x, y), d.at) <= (fx1 - fx0) / 2 + eps, \
                            "a line of detail %s out of its circle" % d.letter
                    else:
                        assert fx0 - eps <= x <= fx1 + eps and fy0 - eps <= y <= fy1 + eps, \
                            "a line of detail %s out of its frame" % d.letter
        BC.CHECKED["detail view: as typed, its lines inside its frame"] += 1
        if rnd.random() < 0.5:
            win.go_to_partner(src.entities[c.id])
            assert v.sheet() is target and v.selection() == {d.id}, \
                "double-clicking the callout didn't go to its detail"
            win.go_to_partner(target.entities[d.id])
            assert v.sheet() is src and v.selection() == {c.id}, \
                "double-clicking the detail didn't go to its callout"
            BC.CHECKED["detail view: double-click goes to the other half"] += 1
        s = v.sheet()

    table = [(op_wire, 18), (op_bus, 3), (op_symbol, 14), (op_line, 4), (op_text, 3),
             (op_move, 6), (op_copy, 4), (op_rotate, 3), (op_erase, 4), (op_trim, 6),
             (op_trim_plain, 2), (op_delwire, 3), (op_delcomp, 4), (op_clean, 2),
             (op_scoot, 4), (op_gauge_scoot, 2), (op_number_scoot, 2), (op_align, 2), (op_crossing, 2), (op_rail, 2), (op_rail_behind, 2), (op_dim, 2),
             (op_leader, 3), (op_leader_arms, 2), (op_mtext, 2), (op_mtext_box, 2), (op_field_text, 1), (op_hatch, 3), (op_import, 1), (op_explode, 1),
             (op_usetb, 1), (op_title_block, 1), (op_footprint, 2), (op_fp_before_device, 2), (op_plc_slot, 2), (op_tags_auto, 2), (op_prefix_asked, 2), (op_location, 4), (op_cable, 2), (op_attr_vis, 2), (op_ratings, 2), (op_same_name_pins, 1), (op_wire_xref, 2), (op_sig_arrows, 2), (op_outside, 2), (op_update_numbers, 2), (op_stretch, 2), (op_grips, 2), (op_lock_numbers, 2), (op_number_bus, 2), (op_number_order, 2),
             (op_fit, 2), (op_run_props, 2), (op_round_trip, 2), (op_world, 1), (op_sheet, 1), (op_new_sheet, 1), (op_panel_roman, 1), (op_contents, 1), (op_bom_sheet, 1), (op_tag_side, 2),
             (op_switch_sheet, 2), (op_big, 1), (op_snap, 3), (op_zoom, 1),
             (op_mouse_window, 3), (op_blank_press, 2), (op_lasso, 2), (op_drag, 2), (op_pan, 1), (op_undo, 6),
             (op_redo, 4), (op_print, 2), (op_export_dwg, 1), (op_print_revision, 2), (op_rev_highlight, 2), (op_window, 2), (op_update_blocks, 1),
             (op_distribute, 2), (op_del_dot, 1), (op_symbol_on_bus, 2), (op_tag_grip, 2), (op_bus_land, 2), (op_dash_box, 2), (op_dash_props, 3), (op_line_type, 3), (op_layer_print, 1), (op_layer_where_used, 1), (op_import_layers, 1), (op_array, 2), (op_offset, 2), (op_mid_grip, 2), (op_number, 2), (op_number_tags, 2), (op_wire_around, 2), (op_wire_through, 2), (op_bus_around, 2), (op_wire_run, 2), (op_block_pins, 1), (op_block_attrs, 1), (op_fp_device_attr, 1), (op_fp_joined_line, 1), (op_sym_joined, 1), (op_marker_cable, 1), (op_fp_label_spot, 1), (op_fp_shown_to_start, 1), (op_pdf_import, 2), (op_tap, 2), (op_bare_tap, 1), (op_wire_label, 2), (op_fp_labels, 2), (op_wire_size, 2), (op_move_area, 2), (op_dim_units, 2), (op_frame, 1), (op_wire_color, 1), (op_gauge_label, 2), (op_num_spot, 2), (op_terminal_through, 2), (op_gauge_edge, 2), (op_bus_heading, 2), (op_command_list, 1), (op_terminal_choice, 2), (op_jumpered, 2), (op_arrow_pair, 1), (op_fp_label_color, 1), (op_fp_label_sizes, 2), (op_xref_device, 1), (op_bus_pick, 1), (op_copy_onto_wire, 1), (op_move_off_wire, 1), (op_contact_blocks, 1), (op_contact_parts, 2), (op_add_part, 2), (op_torque, 2), (op_column_feed, 1), (op_source_master, 1), (op_pdb, 1), (op_picture, 1), (op_array_edit, 2), (op_assign_part, 1), (op_report_sheet, 1), (op_io_list, 1), (op_io_numbers, 1), (op_by_device, 1), (op_ladder, 2), (op_trace, 2), (op_check_project, 1),
             (op_import_blocks, 1), (op_props_panel, 3), (op_text_style, 2), (op_note_words, 3), (op_props_terminal_strip, 1), (op_props_terminal_taken, 2), (op_missing_fp, 2),
             (op_same_name, 3), (op_lock_file, 1), (op_block_layers, 1), (op_block_piece_color, 1), (op_fp_rail_point, 1),
             (op_paste_same_place, 2),
             (op_dash_poly, 2), (op_dash_poly_side, 2), (op_join, 3), (op_group, 2), (op_symbol_extras, 2), (op_jumper, 2), (op_cable_mark, 2), (op_simplify, 2), (op_bus_swap, 2), (op_fp_label_hidden, 2),
             (op_circuit, 3), (op_symbol_standard, 2), (op_strips, 4), (op_panel_wiring, 6),
             (op_udt, 4), (op_udt_copy, 2), (op_tag_digits, 1), (op_wire_digits, 1),
             (op_arrow_copy, 2), (op_strip_group, 2), (op_terminal_tee, 2), (op_terminal_numbers, 2),
             (op_terminal_taken, 2),
             (op_terminals_on_junctions, 2),
             (op_fan, 2),
             (op_cable_arrows, 2),
             (op_cable_rename, 2),
             (op_conductor_number, 2),
             (op_fan_pins, 2),
             (op_number_footprints, 2),
             (op_detail, 2)]
    fns = [f for f, w in table for _i in range(w)]
    roundtrips = 0
    path = os.path.join(out, "random.kzcad")
    for i in range(ops):
        fn = rnd.choice(fns)
        name = fn.__name__[3:]
        counts[name] = counts.get(name, 0) + 1
        try:
            s = v.sheet()               # (an undo can take away the sheet shown: the view moves)
            if dump_at is not None and i == dump_at:
                # (BATTERY_DUMP_AT=N: the project as it is before step N, to look into a failure)
                p.save(os.path.join(out, "before-step-%d.kzcad" % i), backups=0)
            top = p.undo_stack[-1] if p.undo_stack else None
            pasted_cut[0] = False
            fn()
            s = v.sheet()
            v.set_selection(set())
            if p.undo_stack and p.undo_stack[-1] is not top:
                BC.leftovers_not_taken(p, p.undo_stack[-1])
                if name == "paste_same_place" and pasted_cut[0]:
                    cut_pastes.append(p.undo_stack[-1])
                if not any(e is p.undo_stack[-1] for e in cut_pastes):
                    BC.copies_blank(p, p.undo_stack[-1])
                BC.stretched_clear_of_pins(p, p.undo_stack[-1],
                                           drag=name in ("wire_run", "grips", "stretch"))
            BC.arrows_follow_sources(p)
            BC.bom_sheets_current(p)
            BC.sheets_follow_project(p)
            BC.footprints_linked(p)
            BC.tags_in_order(p)
            BC.numbers_clear_of_xrefs(p, v.sheet())
            BC.details_whole(p)
            BC.rails_behind_right(v)
            check_sheet(s)
            blocks_known(p, s)
            BC.check_index(s, crnd)
            BC.misfit_agrees(p, s)
            if i % 25 == 24:
                for other in p.sheets:
                    check_sheet(other)
                    blocks_known(p, other)
                BC.footprints_follow(p)
                BC.footprint_label_heights(p)
                BC.strip_groups_right(p)
                BC.holes_right(p)
                BC.arrows_follow(p)
                BC.markers_follow_jackets(p)
                BC.missing_right(win, p)
                BC.twins_apart(p)
                BC.strips_right(p)
                BC.panel_wiring_right(p)
                BC.placeholders_follow(p)
                BC.contact_numbers_apart(p)
                BC.wire_digits_right(p)
                BC.jackets_agree(p)
                BC.cable_ends_paired(p)
                io_apart()
            if i % 50 == 49:
                v.repaint()
                APP.processEvents()
            if i % 25 == 24:
                kinds.update(type(e).__name__ for e in s.entities.values())
                for e in s.entities.values():
                    d = M.dash_length(e, p.layers, s.k() or 1.0)
                    if d:
                        kinds.add("dashed wire" if isinstance(e, M.Wire) else "dashed line")
                        check_dashes(e, d)
                terminal_count_check()
                bom.table(p)
                bom.write_csv(p, os.path.join(out, "bom.csv"))
                runs_now = pull.runs(p)[0]
                pull.write_csv(p, os.path.join(out, "pull.csv"))
                for r in runs_now:
                    assert len(r["locs"]) >= 2 and r["conductors"], r
                if runs_now:
                    kinds.add("pull list")
                if any(x.rows for x in strips_mod.find(p, wires=False)):
                    kinds.add("terminal strip")
            if i % 200 == 199:
                p.save(path, backups=0)
                q = M.Project.load(path)
                assert norm(q.to_dict()) == norm(p.to_dict()), "save and open differ"
                roundtrips += 1
                # (0.23.1: the sheets, or some of them, to PDF: its cross-references links)
                # (picked with the checks' own random numbers: the steps stay as they were)
                chosen = [sh for sh in p.sheets if crnd.random() < 0.7] or p.sheets[:1]
                pdf = os.path.join(out, "random.pdf")
                fileio.export_pdf(p, pdf, sheets=chosen)
                BC.pdf_links_right(p, pdf, chosen)
        except Exception:
            errors.append("step %d (%s):\n%s" % (i, name, traceback.format_exc()))
            if v.cmd is not None:
                v.cancel()
            if len(errors) >= 5:
                break
    final = norm(p.to_dict())
    n_undo = 0
    while p.undo_stack:
        p.undo()
        n_undo += 1
    back = norm(p.to_dict())
    for _i in range(n_undo):                # (redo what was undone: no further, the run may
        p.redo()                            # have ended on an undo, leaving steps to redo)
    again = norm(p.to_dict())
    p.saved_at = len(p.undo_stack)
    stats = "%d steps (%s); %d entities, %d wires, %d symbols at the end; %d save/open " \
            "round trips; %d undone; kinds seen: %s; checked to the end: %s; sheets %d; " \
            "the final project %s" % (
                ops, ", ".join("%s %d" % kv for kv in sorted(counts.items())), len(s.entities),
                len(s.wires()), len(s.inserts()), roundtrips, n_undo, ", ".join(sorted(kinds)),
                ", ".join("%s %d" % kv for kv in sorted(BC.CHECKED.items())), len(p.sheets),
                fingerprint(final))
    win.close()
    if errors:
        raise AssertionError("%d step(s) failed (seed %d):\n%s" % (len(errors), seed,
                                                                 "\n".join(errors)))
    assert back["sheets"] == start["sheets"], "undo all the way didn't give the empty sheet: " \
        + first_difference(start["sheets"], back["sheets"])
    assert again == final, "redo all the way didn't give the final project: " + \
        first_difference(final, again)
    return stats


# ---- 2. every menu command ---------------------------------------------------------------------
CLOSER = None


class DialogCloser:
    """Closes any dialog or message box that opens (rejects it), and answers file dialogs
    with nothing chosen."""

    def __init__(self):
        self.closed = []
        self.timer = QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.tick)
        self.saved = (QFileDialog.getOpenFileName, QFileDialog.getSaveFileName,
                      QFileDialog.getExistingDirectory, QFileDialog.getOpenFileNames)
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
        self.timer.start()

    def tick(self):
        w = QApplication.activeModalWidget()
        if w is not None:
            self.closed.append(w.windowTitle())
            if isinstance(w, QMessageBox):
                b = w.button(QMessageBox.No) or w.button(QMessageBox.Cancel) or \
                    w.button(QMessageBox.Ok)
                (b.click() if b is not None else w.reject())
            elif isinstance(w, QDialog):
                w.reject()

    def stop(self):
        self.timer.stop()
        (QFileDialog.getOpenFileName, QFileDialog.getSaveFileName,
         QFileDialog.getExistingDirectory, QFileDialog.getOpenFileNames) = self.saved


def every_command(log, out):
    errors = []
    hook = sys.excepthook
    sys.excepthook = lambda *a: errors.append("".join(traceback.format_exception(*a)))
    closer = CLOSER
    seen = len(closer.closed)
    skip = {"quit", "close", "close_window"}    # (they end the run; Close is checked last)
    done = 0
    try:
        win, v = window()
        v.osnap_on = v.snap_on = False
        # something to act on
        type_in_cmds(v, win)
        for phase in ("sheet", "title block", "no project"):
            if phase == "title block":
                win.acts["edit_title_block"].trigger() if "edit_title_block" in win.acts \
                    else None
            if phase == "no project":
                for i in reversed(range(win.tabs.count())):
                    d = win.tabs.widget(i)
                    if hasattr(d, "project"):
                        d.project.saved_at = len(d.project.undo_stack)
                    win.close_tab(i)
            for key, act in sorted(win.acts.items()):
                if key in skip or not act.isEnabled():
                    continue
                before = len(errors)
                try:
                    act.trigger()
                    for _i in range(5):
                        APP.processEvents()
                    view = win.view()
                    if view is not None and view.cmd is not None:
                        view.cancel()
                    if act.isCheckable():
                        act.trigger()           # (and back)
                    APP.processEvents()
                except Exception:
                    errors.append("%s (%s): %s" % (key, phase, traceback.format_exc()))
                if len(errors) > before:
                    errors[-1] = "[%s, %s] %s" % (key, phase, errors[-1])
                done += 1
            # a project for the next phase
            if phase == "sheet" and win.view() is None:
                win.new_project()
        # Check for updates (manual) asked GitHub: its answer, arriving after this window is
        # done with, opened a message box no one closed (the next test hung). Cancel it: a
        # cancelled check says nothing
        checker = getattr(win, "_update_checker", None)
        if checker is not None and getattr(checker, "_reply", None) is not None:
            checker._reply.abort()
        win.close()
        win.deleteLater()
    finally:
        sys.excepthook = hook
    if errors:
        raise AssertionError("%d command(s) raised:\n%s" % (len(errors), "\n".join(errors)))
    return "%d menu commands triggered over 3 phases; %d dialogs opened and closed" % (
        done, len(closer.closed) - seen)


def type_in_cmds(v, win):
    v.run(C.WireCmd)
    type_in(v, "1,5", "11,5")
    v.run(C.InsertCmd, win.library.get("symbol", "Contact NO"), {})
    type_in(v, "4,5")
    if v.cmd is not None:
        v.cancel()
    v.run(C.LineCmd)
    type_in(v, "1,1", "3,1", "")
    v.set_selection(set(list(v.sheet().entities)[:2]))


# ---- 3. files --------------------------------------------------------------------------------
BAD_LAYER = "480V BLK-3/0"           # (a layer name AutoCAD refuses, as the owner's)


def mixed_project(win):
    """A project with every kind of object: wires and a bus, symbols (contacts on a coil,
    3-pole, terminals), text, lines, circles, arcs, a crossing, a double landing, panel sheet
    with rail, duct and dimensions."""
    v = win.view()
    v.osnap_on = v.snap_on = v.polar_on = v.ortho_on = False
    p = v.project
    lib = win.library
    with p.edit("settings") as ed:
        ed.project_settings({"wire_crossing": "loop"})
    for y in (7, 6, 5, 4):
        v.run(C.WireCmd)
        type_in(v, "1,%d" % y, "15,%d" % y)
        if v.cmd is not None:
            v.cmd.enter()
    v.run(C.WireCmd)
    type_in(v, "8,8", "8,3")
    if v.cmd is not None:
        v.cmd.enter()
    v.run(C.InsertCmd, lib.get("symbol", "Relay coil"), {"TAG": "CR1"})
    type_in(v, "12,7")
    # (0.37) its catalog number shown under its tag (a symbol's other attribute, ticked)
    cr1 = next(e for e in v.sheet().inserts() if e.attrs.get("TAG") == "CR1")
    with p.edit("CR1's part shown") as ed:
        ed.change(v.sheet(), cr1.copy(attrs=dict(cr1.attrs, CAT="700-HC14Z24"), label="CAT"))
    for x, y in ((3, 7), (5, 6)):
        v.run(C.InsertCmd, lib.get("symbol", "Contact NO"), {})
        type_in(v, "%d,%d" % (x, y))
        if v.cmd is not None:
            v.input_text("")
    v.run(C.InsertCmd, lib.get("symbol", "Circuit breaker 3-pole"), {"TAG": "CB1"})
    type_in(v, "3,2")
    # (0.19) a PLC I/O module drawn whole, its slot shown
    v.run(C.InsertCmd, lib.get("symbol", "1734-IB8 module"), {"TAG": "PLC1", "SLOT": "2"})
    type_in(v, "20,8")
    while v.cmd is not None:
        v.cmd.enter()
    # (0.21) a timer coil placed flipped: its "TR" read backwards in AutoCAD's copy
    v.run(C.InsertCmd, lib.get("symbol", "Timer coil"), {"TAG": "TR1"})
    type_in(v, "F")
    type_in(v, "14,1")
    while v.cmd is not None:
        v.cmd.enter()
    assert any(e.block == "Timer coil" and e.mirror for e in v.sheet().inserts())
    # (0.17.5) a motor with its ratings, one hidden, one and its tag turned
    v.run(C.InsertCmd, lib.get("symbol", "Motor 3-phase"), {"TAG": "MTR1"})
    type_in(v, "6,2")
    while v.cmd is not None:
        v.cmd.enter()
    mtr = [e for e in v.sheet().inserts() if e.block == "Motor 3-phase"][-1]
    with p.edit("ratings") as ed:
        ed.change(v.sheet(), mtr.copy(attrs=dict(mtr.attrs, HP="5", VOLTS="460", FLA="7.6"),
                                      hidden=["FLA"],
                                      # (0.36.8: its tag and HP at sizes of their own)
                                      label_sizes={"TAG": 0.16, "HP": 0.11})
                  .with_attr_angle("HP", 90.0).with_attr_angle("TAG", 30.0))
    # (0.18.2) the wire layer preset, a striped 24 VDC common and a wire of its own size
    from kanzonascad import wirelayers
    with p.edit("wire layers") as ed:
        wirelayers.add_preset(ed, p)
        ed.add(v.sheet(), M.Wire([(1.0, 0.5), (4.0, 0.5)], layer="24VDC BLU-WHT"))
        ed.add(v.sheet(), M.Wire([(9.0, 0.5), (12.0, 0.5)], layer="480V BLK", awg="10",
                                 num_at=[2.0]))        # (its number where Scoot put it)
        # (0.38) a cable marked across that 480V wire, named and typed
        ed.add(v.sheet(), M.CableMark((10.5, 0.25), (10.5, 0.75), "W901", "4C 10AWG", 0.1))
    # (0.36.4) an Ethernet cable named by the two devices it joins (Named by device)
    coil_def = win.library.get("symbol", "Relay coil")
    with p.edit("drives on Ethernet") as ed:
        if coil_def.name not in p.blocks:
            ed.block(coil_def)
        ends = []
        for x, tag in ((15.0, "VFD201"), (19.0, "VFD202")):
            e = ed.add(v.sheet(), M.Insert(coil_def.name, (x, 0.5), defn=p.blocks[coil_def.name],
                                           attrs={"TAG": tag, "TAG_LOCK": "1"}))
            ends.append(e)
    a = max(ends[0].pin_points(), key=lambda t: t[1][0])[1]
    b = min(ends[1].pin_points(), key=lambda t: t[1][0])[1]
    with p.edit("Ethernet cable") as ed:
        ed.add(v.sheet(), M.Wire([a, (a[0], a[1] - 0.25), (b[0], a[1] - 0.25), b],
                                 layer="ETHERNET", by_device=True,
                                 end_texts={str(ends[1].id): "VFD202 PORT 2"}))
    # (0.18) a pair of source and destination arrows through the command
    with p.edit("wires for arrows") as ed:
        wa = ed.add(v.sheet(), M.Wire([(1.0, 1.0), (4.0, 1.0)]))
        wb = ed.add(v.sheet(), M.Wire([(9.0, 1.0), (12.0, 1.0)]))
    v.run(C.SignalArrowsCmd)
    v.cmd.pick(wa.points[-1])
    v.cmd.pick(wb.points[0])
    if v.cmd is not None:
        v.cmd.enter()
    coil = [e for e in v.sheet().inserts() if e.attrs.get("TAG", "").startswith("CR")][0]
    pin = max((q for _n, q in coil.pin_points()), key=lambda q: q[0])
    v.run(C.WireCmd)
    type_in(v, "%g,%g" % pin, "%g,%g" % (pin[0] + 2, pin[1] + 1))
    if v.cmd is not None:
        v.cmd.enter()
    v.run(C.TextCmd)
    type_in(v, "1,9", "BATTERY TEST")
    if v.cmd is not None:
        v.cmd.enter()
    with p.edit("shapes") as ed:
        s = v.sheet()
        ed.add(s, M.Circle((14, 9), 0.4))
        ed.add(s, M.Arc((12, 9), 0.4, 0, 180))
        panel = p.make_sheet("Panel")
        ed.add_sheet(panel)
    v.show_sheet(panel.id)
    with p.edit("panel") as ed:
        ed.sheet_meta(panel, kind="panel")
        ed.sheet_scale(panel, 0.25)
        # (0.39.8: drawn behind the parts on it, as DINRAIL draws rails now)
        ed.add(panel, M.Rail((4, 4), (34, 4), "TS35x7.5", *M.RAIL_PROFILES["TS35x7.5"][1:],
                             attrs={"HIDE": "1"}))
        # (0.37) a jumper across five terminals, with its part
        ed.add(panel, M.Jumper((10, 4), (11, 4), 0.2, 0.2,
                               {"MFR": "PHOENIX", "CAT": "3030174", "DESC": "Bridge"}))
        ed.add(panel, M.Duct((4, 10), (34, 10), "", 2, 3))
        ed.add(panel, M.Dimension((4, 4), (34, 4), (19, 1), height=0.125 * panel.k()))
        ed.add(panel, M.Dimension((4, 10), (5.5625, 10), (5, 12), height=0.125 * panel.k(),
                                  units="1/16"))
        ed.sheet_meta(panel, show_title_block=False, num_spot="inline")
    # (0.24.1) a footprint whose label lines have sizes of their own, in its block and on the
    # copy, one turned and drawn as set (Keep readable off), on the 1:4 panel sheet; (0.31.1)
    # its block turning the tag 90 degrees and HP to 180 as set, the copy turned 90
    # (Dec 8 2026: two ratings of its own stacked besides, drawn with the attribute lines on
    # its label; their count was reused for the label's keys, and drawing it failed)
    fpn = sorted(n for n, d in lib.blocks("footprint")[0].items() if d.builtin)[0]
    fp0 = lib.get("footprint", fpn).to_dict()
    fpd = M.BlockDef.from_dict(dict(fp0, label_sizes={"TAG": 0.12}, label_rot={"TAG": 90.0,
                                                                               "HP": 180.0},
                                    label_as_set=["HP"],
                                    label_joins={"NETIP": "{NET}.{HOST}"},
                                    label_at={"CAT": [0.25, -0.5]},
                                    attr_texts=list(fp0.get("attr_texts", [])) + [
                                        {"attr": "BATFLA", "pos": [0.0, -0.3], "height": 0.08,
                                         "stack": True},
                                        {"attr": "BATKW", "pos": [0.0, -0.45], "height": 0.08,
                                         "stack": True}],
                                    # (0.38.4) and its air gaps on a layer of its own that
                                    # doesn't print
                                    entities=list(fp0["entities"]) + [
                                        M.Polyline([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0),
                                                    (-1.0, 1.0)], True,
                                                   layer="BATTERY GAPS").to_dict()],
                                    layers={"BATTERY GAPS": {"name": "BATTERY GAPS",
                                                             "color": "#00c000",
                                                             "plot": False}}))
    with p.edit("a footprint with sized label lines") as ed:
        ed.block(fpd)
        fpi = ed.add(panel, M.Insert(fpn, (20, 20), defn=p.blocks[fpn],
                                     attrs={"TAG": "M9", "CAT": "100-C09", "HP": "5",
                                            "NET": "192.168.10", "HOST": "21",
                                            "BATFLA": "7.6", "BATKW": "3.7"},
                                     tag_h=0.08 * panel.k(), label="tag,cat,HP,NETIP",
                                     label_sizes={"HP": 0.2}, label_as_set=["CAT"],
                                     attr_rot={"@CAT": 180.0}, angle=90.0))
    assert {k: t.height for k, t in fpi.label_texts()} == {
        "tag": 0.12 * panel.k(), "cat": 0.08 * panel.k(), "HP": 0.2 * panel.k(),
        "NETIP": 0.08 * panel.k()}
    assert {k: t.angle for k, t in fpi.label_texts() if k != "NETIP"} == {
        "tag": 0.0, "cat": 270.0, "HP": 270.0}
    # (Dec 8 2026: a joined line, its block's pattern filled from the copy's own values)
    assert dict(fpi.label_texts())["NETIP"].text == "192.168.10.21"
    assert [a[0] for a in fpi.attr_spots()][-2:] == ["BATFLA", "BATKW"]
    assert not p.layers["BATTERY GAPS"].plot and any(
        w.layer == "BATTERY GAPS" for w in fpi.world_entities())
    # (its part number placed by its block, Edit block's label line spots: turned with it)
    assert G.dist(dict(fpi.label_texts())["cat"].pos, (20.5, 20.25)) < 1e-9
    # (0.31.1) three terminals of a strip butted side by side: its tag once over them, a number
    # on each
    tbd = lib.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
    tbw = tbd.entities[0].bbox()[2] - tbd.entities[0].bbox()[0]
    with p.edit("a group of terminals") as ed:
        ed.block(tbd)
        grp = [ed.add(panel, M.Insert(tbd.name, (40 + i * tbw, 20), defn=p.blocks[tbd.name],
                                      attrs={"TAG": "TB9", "TERM": str(i + 11)},
                                      tag_h=0.08 * panel.k(), label="tag"))
               for i in range(3)]
    assert [(dict(panel.entities[e.id].label_texts())["tag"].text,
             getattr(panel.entities[e.id].strip_text(), "text", None)) for e in grp] == [
        ("11", "TB9"), ("12", None), ("13", None)]
    with p.edit("a wire showing its color") as ed:
        w0 = next(iter(p.sheets[0].wires()), None)
        if w0 is not None:
            ed.change(p.sheets[0], w0.copy(show_color=True))
        w1 = next(iter(w for w in p.sheets[0].wires() if w0 is not None and w.id != w0.id), None)
        if w1 is not None:
            # (0.36.11: a wire's gauge off in its label)
            ed.change(p.sheets[0], w1.copy(show_gauge=False))
        w2 = next(iter(w for w in p.sheets[0].wires()
                       if w0 is not None and w1 is not None and w.id not in (w0.id, w1.id)),
                  None)
        if w2 is not None:
            # (0.37.14: a wire's number in line, on a sheet of numbers above)
            ed.change(p.sheets[0], w2.copy(num_spot="inline"))
    with p.edit("notes") as ed:
        s = p.sheets[0]
        ed.add(s, M.Leader([(14, 9), (15, 10), (16, 10)], "SEE NOTE 1"))
        # (0.37.8) a note with two more arrows, wrapped to a width and centered
        ed.add(s, M.Leader([(14, 7), (15, 8), (16, 8)], "TERMINALS JUMPERED TOGETHER IN FIELD",
                           extra=[[(14, 8.5)], [(14.5, 6.5), (15, 7)]], width=1.2,
                           just="center"))
        ed.add(s, M.Leader([(12, 9), (13, 10.5)], "1", balloon=True))
        ed.add(s, M.MText((1, 11), "NOTES:\nLINE TWO OF THE NOTE", 0.125, 0.0, "TL", 3.0))
        # (Dec 14 2026: bold and italic, a whole text, note and leader's note)
        ed.add(s, M.Text((1, 12), "CAUTION", 0.125, style="b"))
        ed.add(s, M.MText((5, 12), "FIELD NOTE\nBY OTHERS", 0.125, style="i"))
        # (#77, 0.39.5: words of a note bold or italic, the rest as the note)
        ed.add(s, M.MText((8, 12), "PANEL MUST BE GROUNDED\nSEE {Project} NOTE 4", 0.125,
                          marks=[[0, 5, "b"], [14, 22, "bi"], [27, 36, "i"]]))
        ed.add(s, M.Leader([(14, 11), (15, 12)], "VERIFY IN FIELD", style="bi"))
        ed.add(s, M.Polyline([(17, 1), (19, 1), (19, 2), (17, 2)], True))
        ed.add(s, M.Hatch([[(17, 1), (19, 1), (19, 2), (17, 2)]], "ANSI31", 45.0, 0.125))
        ed.add(s, M.Hatch([[(17, 3), (18, 3), (18, 4), (17, 4)]], "SOLID", 0.0, 0.125))
        # (Dec 8 2026: its note taller than its dashes, drawn thick)
        ed.add(s, M.DashBox.from_corners((20, 1), (24, 4), text="FIELD WIRING\nBY OTHERS",
                                         height=0.1, text_h=0.15, weight=0.02))
        # (0.26: a dashed polygon, an L round two devices)
        ed.add(s, M.DashPolygon([(25, 1), (29, 1), (29, 2.5), (27, 2.5), (27, 4), (25, 4)],
                                text="BY OTHERS", height=0.1))
        # (0.36.6: a note justified bottom right)
        ed.add(s, M.DashBox.from_corners((20, 5), (24, 7), text="PANEL\nBY OTHERS",
                                         height=0.1, just="BR"))
        # (0.36: Line type Dashed: a line, an arc, a circle and a closed polyline; a wire
        # layer drawn dashed, a wire on it, one Continuous of its own there, and a dashed wire
        # on WIRES)
        k = s.k() or 1.0
        ed.layer("FIELD WIRING", None, M.Layer("FIELD WIRING", wire=True,
                                               linetype="dashed").to_dict())
        ed.add(s, M.Wire([(17, 8), (20, 8)], layer="FIELD WIRING"))
        ed.add(s, M.Wire([(17, 8.5), (20, 8.5)], layer="FIELD WIRING", dash=0.0))
        ed.add(s, M.Wire([(17, 9), (20, 9)], dash=M.DASH_PAPER * k))
        ed.add(s, M.Line((17, 5), (19, 5.5), dash=M.DASH_PAPER * k))
        ed.add(s, M.Arc((18, 6.5), 0.5, 30.0, 200.0, dash=M.DASH_PAPER * k))
        ed.add(s, M.Circle((20, 6.5), 0.4, dash=M.DASH_PAPER * k))
        ed.add(s, M.Polyline([(21, 5), (23, 5), (23, 6), (21, 6)], True, dash=M.DASH_PAPER * k))
        # (0.22: a ladder, on its layer as the command puts it; its rungs numbered when the
        # edit closes)
        ed.layer("LADDER", None, M.Layer("LADDER", M.ADAPTIVE).to_dict())
        ed.add(s, M.Ladder((25, 10.5), (31, 10.5), rungs=8, spacing=0.5, height=0.1))
        # (0.36.7: a layer shown but not printed, a note and a line on it)
        ed.layer("CHECKING", None, M.Layer("CHECKING", "#ff8000", plot=False).to_dict())
        ed.add(s, M.Text((25, 13), "CHECK THIS RUNG", 0.1, layer="CHECKING"))
        ed.add(s, M.Line((25, 12.8), (28, 12.8), layer="CHECKING"))
        # (0.37.1: a wire layer named as the owner's, with a / that a DXF layer name can't
        # hold, and a line on it: Export to DXF stopped there)
        ed.layer(BAD_LAYER, None, M.Layer(BAD_LAYER, "#ff0000", awg="3/0", wire_color="BLK",
                                          wire=True).to_dict())
        ed.add(s, M.Line((25, 14), (29, 14), layer=BAD_LAYER))
    # (0.33) a detail view: the panel's footprints round (30, 20), on the first sheet at twice
    # the panel's scale; its texts filled in when the edit closes
    with p.edit("Detail view") as ed:
        ed.add(panel, M.Callout("rect", (27, 17, 33, 23), "A", 1, height=0.1 * panel.k()))
        ed.add(p.sheets[0], M.Detail("rect", (27, 17, 33, 23), (8, 14),
                                     2 * panel.scale / p.sheets[0].scale, "A", 1,
                                     height=0.1 * p.sheets[0].k()))
    BC.details_whole(p)
    assert len(details_mod.pairs(p)) == 1, details_mod.pairs(p)
    # locations: the schematic and the panel in the MCP, the coil in the field (its own LOC),
    # and the run between them given a cable (Cables between locations)
    from kanzonascad import pull
    with p.edit("locations") as ed:
        s = p.sheets[0]
        ed.sheet_meta(s, location="MCP")
        ed.sheet_meta(panel, location="MCP")
        coil = [e for e in s.inserts() if e.attrs.get("TAG", "").startswith("CR")][0]
        ed.change(s, coil.copy(attrs=dict(coil.attrs, LOC="FIELD")))
    rs = pull.runs(p)[0]
    assert rs and rs[0]["locs"] == ["MCP", "FIELD"], rs
    with p.edit("Cables between locations") as ed:
        ed.project_settings({"cables": {rs[0]["key"]: pull.clean_cable(
            {"tag": "W101", "type": "4C #14 SOOW", "marking": "colors",
             "colors": {rs[0]["conductors"][0]["num"]: "RED"}})}})
    # (0.25) devices without a footprint: CB1 ticked No footprint needed, PLC1 given a
    # footprint on the panel sheet (the coil is in the field)
    from kanzonascad import missing_fp, tags
    with p.edit("footprints") as ed:
        s = p.sheets[0]
        cb = [e for e in s.inserts() if e.attrs.get("TAG") == "CB1"][0]
        ed.change(s, cb.copy(attrs=missing_fp.with_flag(cb.attrs, True)))
        plc = [e for e in s.inserts() if e.attrs.get("TAG") == "PLC1"][0]
        ed.add(panel, M.Insert(fpn, (30, 20), defn=p.blocks[fpn],
                               attrs=tags.link_footprint({}, plc, p.blocks[fpn]),
                               tag_h=0.08 * panel.k(), label="tag"))
    got = {(sh.id, e.id) for sh, e in missing_fp.find(p).missing}
    assert got == BC.missing_footprints(p), (got, BC.missing_footprints(p))
    assert not any(e.attrs.get("TAG") in ("CB1", "PLC1", "CR1") for _sh, e in
                   missing_fp.find(p).missing), [e.attrs.get("TAG") for _sh, e in
                                                 missing_fp.find(p).missing]
    # (0.39) Add part: PLC1's power supply, drawn by a footprint of its own beside it, and two
    # input cards, each a line of the bill of materials; the two footprints no duplicate
    from kanzonascad import addparts, bom as bom_mod, dupes
    with p.edit("Attributes") as ed:
        plc = [e for e in s.inserts() if e.attrs.get("TAG") == "PLC1"][0]
        ed.change(s, plc.copy(attrs=addparts.written(plc.attrs, [
            {"qty": 1, "mfr": "Allen-Bradley", "cat": "1769-PA4", "desc": "Power supply",
             "fp": True},
            {"qty": 2, "mfr": "Allen-Bradley", "cat": "1769-IQ16", "desc": "Input card"}])))
        plc = s.entities[plc.id]
        ed.add(panel, M.Insert(fpn, (34, 20), defn=p.blocks[fpn], attrs=addparts.link(
            tags.link_footprint({}, plc, p.blocks[fpn]), addparts.read(plc.attrs)[0]),
            tag_h=0.08 * panel.k(), label="tag"))
    assert not any(t.startswith("PLC1") for t in dupes.footprints(p)), dupes.footprints(p)
    assert addparts.open_slots(p) == [], addparts.open_slots(p)
    assert {r["cat"]: r["qty"] for r in bom_mod.rows(p) if r["cat"] in ("1769-PA4",
                                                                       "1769-IQ16")} == \
        {"1769-PA4": 1, "1769-IQ16": 2}, bom_mod.rows(p)
    # (0.40) torque specs: PLC1's, one in N·m and one in lb-in for a wire size, in the report
    from kanzonascad import torque as tq_mod
    with p.edit("Attributes") as ed:
        plc = [e for e in s.inserts() if e.attrs.get("TAG") == "PLC1"][0]
        ed.change(s, plc.copy(attrs=tq_mod.written(plc.attrs, [
            {"pins": "L1, L2", "min": 0.5, "max": 0.6, "unit": "Nm"},
            {"pins": "", "min": 4.4, "unit": "lbin", "note": "16 AWG"}])))
    assert [r[:2] + r[3:] for r in tq_mod.rows(p) if r[0] == "PLC1" or r[0] == ""][:2] == [
        ["PLC1", "Allen-Bradley", "L1, L2", "0.5-0.6", "4.4-5.3", ""],
        ["", "", "All", "0.5", "4.4", "16 AWG"]], tq_mod.rows(p)
    BC.torque_report_right(p)
    # (0.27) a terminal strip placed through Insert, its terminals wired to the coil's rung
    # and out to the field; reordered, with a spare and a jumper (Terminal strips' OK)
    v.show_sheet(p.sheets[0].id)
    from kanzonascad import strips
    v.run(C.InsertCmd, lib.get("symbol", "Terminal strip"), {"TAG": "TB1"})
    type_in(v, "26,8")
    while v.cmd is not None:
        v.cmd.enter()
    for y in (8.5, 9.0, 9.5):
        v.run(C.InsertCmd, lib.get("symbol", "Terminal"), {})
        type_in(v, "30,%g" % y)
        if v.cmd is not None and v.cmd.pending is not None:
            type_in(v, "TB1")
        while v.cmd is not None:
            v.cmd.enter()
        t = [e for e in p.sheets[0].inserts() if strips.is_terminal(e) and e.pos[1] == y][0]
        pins = dict(t.pin_points())
        v.run(C.WireCmd)
        type_in(v, "%g,%g" % pins["1"], "%g,%g" % (pins["1"][0] - 1, y))
        if v.cmd is not None:
            v.cmd.enter()
    tb = [x for x in strips.find(p) if x.tag == "TB1"][0]
    assert [r.num for r in tb.rows] == ["1", "2", "3"], [r.num for r in tb.rows]
    lay = strips.Layout(tb)
    lay.move([2], -1)
    lay.add_spare()
    lay.add_jumper([0, 1])
    with p.edit("Terminal strips") as ed:
        strips.apply(ed, p, [lay])
    assert p.settings["strips"][tb.key] == {"order": ["1", "3", "2", "4"], "spares": ["4"],
                                            "jumpers": [["1", "3"]]}, p.settings["strips"]
    # (0.36.12) a wire leaving a terminal numbered from it whatever the project says (its
    # Wire number window's From the terminal)
    t = [e for e in p.sheets[0].inserts() if strips.is_terminal(e) and e.pos[1] == 9.0][0]
    q2 = dict(t.pin_points())["2"]
    v.run(C.WireCmd)
    type_in(v, "%g,%g" % q2, "%g,%g" % (q2[0] + 1, q2[1]))
    if v.cmd is not None:
        v.cmd.enter()
    out = [w for w in p.sheets[0].wires() if tuple(w.points[0]) == tuple(q2)][0]
    with p.edit("From the terminal") as ed:
        ed.change(p.sheets[0], out.copy(from_term=True))
        # (and a terminal numbering the wires leaving it off its feeding wire, whatever the
        # project says: its own Wires leaving it)
        ed.change(p.sheets[0], t.copy(wire_nums="count"))
    # (0.31.1) M12 connectors, a wire on each one's pin 1; footprints placed for them below
    m12 = {}
    for name, tag, at in (("M12 connector 5-pin A-coded", "X1", "36,8"),
                          ("M12 connector 4-pin D-coded", "X2", "38,8")):
        v.run(C.InsertCmd, lib.get("symbol", name), {"TAG": tag})
        type_in(v, at)
        while v.cmd is not None:
            v.cmd.enter()
        m12[tag] = [e for e in p.sheets[0].inserts() if e.block == name][0]
        q1 = dict(m12[tag].pin_points())["1"]
        v.run(C.WireCmd)
        type_in(v, "%g,%g" % q1, "%g,%g" % (q1[0] - 1, q1[1]))
        if v.cmd is not None:
            v.cmd.enter()
    # (0.28) panel wiring: the breaker's footprint (with terminal positions) and a terminal
    # block for TB1-1 placed through Insert on the panel sheet, its Terminal wire labels on
    from kanzonascad import panelwiring
    panel = next(sh for sh in p.sheets if sh.kind == "panel")
    v.show_sheet(panel.id)
    for name, at, who in (("Breaker 3-pole (DIN)", "12,20", "CB1"),
                          ("Terminal block 2.5 mm2 (#12 AWG)", "16,20", "TB1-1"),
                          ("M12 A-coded 5-pin female", "20,20", "X1"),
                          ("M12 D-coded 4-pin male", "22,20", "X2")):
        v.run(C.InsertCmd, lib.get("footprint", name), {})
        type_in(v, at)
        if v.cmd is not None and v.cmd.pending is not None:
            type_in(v, who)
        while v.cmd is not None:
            v.cmd.enter()
    tf = [e for e in panel.inserts() if e.attrs.get("TERM") == "1"]
    # (0.37: placed, a single-level terminal shows its tag alone, its number kept; ticked,
    # TB1-1 again)
    assert len(tf) == 1 and tf[0].attrs.get("TAG") == "TB1" and \
        tf[0].label_value("tag") == "TB1", [(e.attrs, e.label_value("tag")) for e in tf]
    assert tf[0].copy(hidden=[]).label_value("tag") == "TB1-1"
    for name, tag in (("M12 A-coded 5-pin female", "X1"), ("M12 D-coded 4-pin male", "X2")):
        xf = [e for e in panel.inserts() if e.block == name]
        assert len(xf) == 1 and xf[0].attrs.get("PARENT") == m12[tag].attrs["DEV"], [
            e.attrs for e in xf]
    win._update_ui()
    win.acts["terminal_labels"].trigger()
    assert panel.terminal_labels
    got = {t.text for t in panelwiring.labels(p, panel)}
    assert any(t.endswith("TB1:1") or "→" in t for t in got) and len(got) >= 2, got
    v.show_sheet(p.sheets[0].id)
    # (0.29) IEC symbols (a coil and its contact) and an Allen-Bradley module, then a saved
    # circuit of the coil's rung placed again through the commands, as the owner would
    s = p.sheets[0]
    v.run(C.InsertCmd, lib.get("symbol", "Relay coil (IEC)"), {})
    type_in(v, "20,10")
    v.run(C.InsertCmd, lib.get("symbol", "Contact NO (IEC)"), {})
    type_in(v, "17,10")
    iec = [e for e in s.inserts() if e.block == "Relay coil (IEC)"][0]
    type_in(v, iec.attrs["TAG"])
    v.run(C.InsertCmd, lib.get("symbol", "1769-IF4 module"), {"TAG": "PLC2", "SLOT": "3"})
    type_in(v, "26,8")
    while v.cmd is not None:
        v.cmd.enter()
    rung = {e.id for e in s.inserts() if e.block in ("Relay coil (IEC)", "Contact NO (IEC)")}
    v.set_selection(rung)
    win.ask_circuit_details = lambda name="": ("Mixed rung", "Control", "battery")
    try:
        v.run(C.SaveCircuitCmd)
        v.input_text("")
    finally:
        win.__dict__.pop("ask_circuit_details", None)
    circuit = lib.circuits()[0]["Mixed rung"]
    win.ask_circuit = lambda: circuit
    try:
        win.insert_circuit()
    finally:
        win.__dict__.pop("ask_circuit", None)
    type_in(v, "17,11")
    coils = [e for e in s.inserts() if e.block == "Relay coil (IEC)"]
    assert len(coils) == 2 and len({e.attrs["TAG"] for e in coils}) == 2, coils
    v.set_selection(set())
    # (0.30) the two built-in UDTs placed through the commands, one turned, one rebuilt with
    # another choice and a rating typed over, as the owner would
    udts_lib = lib.udts()[0]
    for name, at, turns in (("Motor circuit, VFD", "30,4", ""), ("Motor circuit, full-voltage "
                                                                   "starter", "40,2", "R")):
        win.ask_udt = lambda name=name: (udts_lib[name], {}, {"HP": "10", "VOLTS": "460"})
        try:
            win.insert_udt()
        finally:
            win.__dict__.pop("ask_udt", None)
        type_in(v, *([turns] if turns else []) + [at])
    gid = [g for g, u in s.udts.items() if u["udt"] == "Motor circuit, VFD"][0]
    v.set_selection({min(s.udts[gid]["members"].values())})
    fu_role = [m["role"] for m in udts_lib["Motor circuit, VFD"].members
               if m["entity"].get("block") == "Fuses 3-pole"][0]
    win.ask_udt_properties = lambda *a: {
        "choices": {"Protection": "Fuses", "Line reactor": "Included"}, "values": {},
        "overrides": {fu_role: {"RATING": "20A"}}, "all": False, "replace": False}
    try:
        win.udt_properties()
    finally:
        win.__dict__.pop("ask_udt_properties", None)
    assert any(e.attrs.get("RATING") == "20A" for e in s.inserts()
               if e.block == "Fuses 3-pole"), "the UDT's fuses weren't rebuilt"
    # (0.30, the owner's answers) a third on a new terminal strip, picked in Insert UDT, then
    # copied with Ctrl+C and Ctrl+V: a placed UDT of its own, its terminals on the strip
    tb = UDT.new_strip_tag(p, s)
    win.ask_udt = lambda: (udts_lib["Motor circuit, full-voltage starter"], {}, {}, tb)
    try:
        win.insert_udt()
    finally:
        win.__dict__.pop("ask_udt", None)
    type_in(v, "50,5")
    gid = [g for g, u in s.udts.items() if u.get("strip") == tb][0]
    v.set_selection(set(s.udts[gid]["members"].values()))
    assert win.copy_clip()
    win.paste()
    type_in(v, "%g,%g" % (v.cmd.base_pt[0], v.cmd.base_pt[1] + 6.0))
    assert len([g for g, u in s.udts.items() if u.get("strip") == tb]) == 2, \
        "the UDT pasted isn't a placed UDT of its own"
    assert sorted(e.attrs.get("TERM") for e in s.inserts() if e.attrs.get("TAG") == tb) == \
        ["1", "2", "3", "4", "5", "6"], "the UDTs' terminals not numbered on their strip"
    v.set_selection(set())
    # (0.31.18) a cable fanned in at both ends (Fan in/out), two conductors through it, on a
    # sheet of its own (the first one's wire numbers are full)
    fs = p.make_sheet("Fan in/out")
    with p.edit("sheet") as ed:
        ed.add_sheet(fs, len(p.sheets))
    v.show_sheet(fs.id)
    for x0, x1, q in ((2.0, 5.0, "7,1"), (14.0, 11.0, "9,1")):
        ws = []
        with p.edit("conductors") as ed:
            for y in (2.0, 2.5):
                ws.append(ed.add(fs, M.Wire([(x0, y), (x1, y)])))
        v.set_selection({w.id for w in ws})
        v.run(C.FanCmd)
        type_in(v, q, "W990")
    v.show_sheet(s.id)
    assert sorted(len(m) for m in fans.markers(p)["W990"].values()) == [2, 2], \
        "the fan in/out cable's ends"
    # (0.37.6) a cable jacket, its type typed in Properties; (0.37.7) one a sheet, so both
    # ends on this sheet share one
    js = fans.jackets(p, "W990")
    assert len(js) == 1, "%d cable jackets" % len(js)
    with p.edit("cable type") as ed:
        ed.change(js[0][0], js[0][1].copy(attrs=dict(js[0][1].attrs, CTYPE="2C #16 TC")))
    # (0.37.7) a cable carried to a sheet of its own by cable arrows: fanned in, its line's end
    # clicked, a spot on the other sheet, its jacket there taking the type typed on this one
    v.show_sheet(fs.id)
    ws = []
    with p.edit("conductors") as ed:
        for y in (4.0, 4.5):
            ws.append(ed.add(fs, M.Wire([(2.0, y), (5.0, y)])))
    v.set_selection({w.id for w in ws})
    v.run(C.FanCmd)
    type_in(v, "7,3", "W991")
    end = [e for e in fs.entities.values() if isinstance(e, M.Line)
           and e.p1 == (7.0 + fans.JACKET_L, 3.0)]
    assert len(end) == 1, "the cable W991's line"
    cs = p.make_sheet("Cable arrives")
    with p.edit("sheet") as ed:
        ed.add_sheet(cs, len(p.sheets))
    v.run(C.SignalArrowsCmd)
    v.cmd.pick(end[0].p2)
    v.show_sheet(cs.id)
    v.cmd.pick((3.0, 4.0))
    v.cmd.enter()
    v.cancel()
    js = fans.jackets(p, "W991")
    assert [sh for sh, _j in js] == [fs, cs], "the cable W991's jackets"
    with p.edit("cable type") as ed:
        ed.change(js[0][0], js[0][1].copy(attrs=dict(js[0][1].attrs, CTYPE="4C #18 SH")))
    assert [j.attrs.get("CTYPE") for _sh, j in fans.jackets(p, "W991")] == \
        ["4C #18 SH", "4C #18 SH"], "the cable type not on both jackets"
    assert sorted(e.attrs.get("TAG") for sh in (fs, cs) for e in sh.inserts()
                  if e.block in wirenums.ARROWS) == ["W991", "W991"], "the cable arrows"
    v.show_sheet(s.id)
    # (0.21) a picture kept in the project (a logo), on the first sheet
    fileio.import_picture(p, p.sheets[0], picture_file(tempfile.mkdtemp()), (13.0, 8.0))
    # the project's numbering order down, then across, the first sheet across, then down of
    # its own (numbered as it was), the panel sheet as the project
    with p.edit("numbering order") as ed:
        ed.project_settings({"number_order": "down"})
        ed.sheet_meta(p.sheets[0], number_order="across")
    assert [p.number_order(sh) for sh in p.sheets[:2]] == ["across", "down"]
    # (0.37) a group made with GROUP: a bar and its hatch, as the owner drew jumpers
    s0 = p.sheets[0]
    v.show_sheet(s0.id)
    with p.edit("a bar and its hatch") as ed:
        two = [ed.add(s0, M.Polyline([(22, 1), (24, 1), (24, 1.25), (22, 1.25)], True)).id,
               ed.add(s0, M.Hatch([[(22, 1), (24, 1), (24, 1.25), (22, 1.25)]], "ANSI31",
                                  45.0, 0.0625)).id]
    v.set_selection(set(two))
    v.run(C.GroupCmd)
    assert len({s0.entities[i].group for i in two} - {None}) == 1, "GROUP made no group"
    v.set_selection(set())
    return p


def dxf_groups_back(sheet, ents):
    """Each group of sheet came back from its DXF as one group of its own: as many groups,
    each with a piece or more for each of its objects (0.37)."""
    mine, back = {}, {}
    for e in sheet.entities.values():
        if e.group:
            mine[e.group] = mine.get(e.group, 0) + 1
    for e in ents:
        if e.group:
            back[e.group] = back.get(e.group, 0) + 1
    assert len(mine) == len(back), "%d groups out to DXF, %d back" % (len(mine), len(back))
    assert all(a <= b for a, b in zip(sorted(mine.values()), sorted(back.values()))), \
        "a group came back from DXF without its objects: %s, %s" % (mine, back)
    if mine:
        BC.CHECKED["DXF groups back as groups"] += 1


def block_files(folder, rnd, names):
    """1-3 block files written as AutoCAD keeps blocks (op_import_blocks): each a WBLOCK'd
    block (its drawing and attribute definitions in model space, named after the file), or a
    drawing of two named blocks placed in model space; random lines and circles, sometimes
    AutoCAD Electrical wire connections (X?TERMnn, with their pin numbers TERMnn or not), in
    inches or millimeters, a random base point. names: what to call them, in order. Returns
    what the library must then hold, worked out here: {name: (kind, [(pin name, (x, y))])}
    (inches, around the base point)."""
    import ezdxf
    want = {}
    names = list(names)
    n_file = 0
    while names:
        n_file += 1
        units = rnd.choice([1, 4])
        u = 25.4 if units == 4 else 1.0         # (drawing units an inch)
        doc = ezdxf.new()
        doc.header["$INSUNITS"] = units
        two = len(names) >= 2 and rnd.random() < 0.4
        mine = [names.pop(0) for _i in range(2 if two else 1)]
        for name in mine:
            if two:
                bx, by = rnd.randint(-4, 4) * 0.25, rnd.randint(-4, 4) * 0.25
                lay = doc.blocks.new(name, base_point=(bx * u, by * u))
            else:
                bx, by = rnd.randint(-4, 4) * 0.25, rnd.randint(-4, 4) * 0.25
                doc.header["$INSBASE"] = (bx * u, by * u, 0.0)
                lay = doc.modelspace()
            lay.add_line((0.0, 0.0), (u, 0.0))
            for _i in range(rnd.randint(0, 3)):
                a = (rnd.randint(0, 8) * 0.125, rnd.randint(0, 8) * 0.125)
                b = (rnd.randint(0, 8) * 0.125, rnd.randint(0, 8) * 0.125)
                if a != b:
                    lay.add_line((a[0] * u, a[1] * u), (b[0] * u, b[1] * u))
            if rnd.random() < 0.5:
                lay.add_circle((0.5 * u, 0.5 * u), rnd.choice([0.125, 0.25]) * u)
            pins = []
            if rnd.random() < 0.7:
                spots = rnd.sample([(x * 0.25, y * 0.25) for x in range(5) for y in range(5)],
                                   rnd.randint(1, 4))
                numbered = rnd.random() < 0.5
                for i, q in enumerate(spots):
                    nn = "%02d" % (i + 1)
                    lay.add_attdef("X%dTERM%s" % (rnd.choice([1, 2, 4, 8]), nn),
                                   (q[0] * u, q[1] * u), dxfattribs={"flags": 1})
                    shown = str(rnd.randint(1, 99)) if numbered else ""
                    if numbered:
                        lay.add_attdef("TERM" + nn, ((q[0] + 0.05) * u, (q[1] + 0.05) * u),
                                       text=shown)
                    pins.append((shown or str(i + 1), (q[0] - bx, q[1] - by)))
                lay.add_attdef("TAG1", (0.5 * u, 1.25 * u))
            want[name] = ("symbol" if pins else "footprint", pins)
            if two:
                doc.modelspace().add_blockref(name, (0.0, 3.0 * len(want)))
        # (a WBLOCK'd block is named after its file)
        doc.saveas(os.path.join(folder, "%s.%s" % ("blocks %d" % n_file if two else mine[0],
                                                   rnd.choice(["dxf", "DXF"]))))
    return want


SVG_PIECES = 4             # (svg_file's: a line, a rectangle, a circle and a text)


def svg_file(out):
    path = os.path.join(out, "battery.svg")
    if not os.path.isfile(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" width="2in" height="1in" '
                    'viewBox="0 0 200 100"><line x1="0" y1="0" x2="200" y2="0"/>'
                    '<rect x="10" y="10" width="50" height="20"/>'
                    '<circle cx="100" cy="50" r="25"/>'
                    '<text x="10" y="90" font-size="20">PANEL</text></svg>')
    return path


def picture_file(out):
    path = os.path.join(out, "battery-logo.png")
    if not os.path.isfile(path):
        from PySide6.QtGui import QColor, QImage
        img = QImage(64, 32, QImage.Format_RGB32)
        img.fill(QColor("#2060a0"))
        img.save(path, "PNG")
    return path


def files(log, out):
    win, v = window()
    p = mixed_project(win)
    fileio.import_dxf(p, p.sheets[0], sample_dxf(out), at=(20, 6))
    notes = []
    path = os.path.join(out, "mixed.kzcad")
    p.save(path, backups=0)
    q = M.Project.load(path)
    assert norm(q.to_dict()) == norm(p.to_dict())
    # (0.28: the wiring list and a panel sheet's terminal wire labels the same from the file)
    from kanzonascad import panelwiring
    assert panelwiring.rows(p) == panelwiring.rows(q)
    for sh in p.sheets:
        lp = [(t.text, t.pos, t.angle) for t in panelwiring.labels(p, sh)]
        assert lp == [(t.text, t.pos, t.angle) for t in panelwiring.labels(
            q, q.sheet_by_id(sh.id))], "terminal wire labels after save/open"
    assert any(panelwiring.labels(p, sh) for sh in p.sheets)
    # (0.27: the terminal plan the same from the file: order, spare and jumper kept)
    from kanzonascad import strips
    plan = strips.plan_rows(p)
    assert plan == strips.plan_rows(q) and any(r[6] for r in plan) and \
        any(r[7] == "spare" for r in plan), plan
    notes.append("save/open")
    for i, s in enumerate(p.sheets):
        dxf = os.path.join(out, "mixed-%d.dxf" % (i + 1))
        fileio.export_dxf(p, s, dxf)
        ents, rep = fileio.read_dxf(dxf)
        assert len(ents) >= len(s.entities), (s.title, len(ents), len(s.entities))
        if any(e.layer == BAD_LAYER for e in s.entities.values()):
            # (worked out here: AutoCAD refuses < > / \ " : ; ? * = ` in a layer's name)
            out_name = "".join("_" if ch in '<>/\\":;?*=`' else ch for ch in BAD_LAYER)
            assert any(isinstance(e, M.Line) and e.layer == out_name for e in ents), \
                "DXF: the line on %s isn't on %s" % (BAD_LAYER, out_name)
            notes.append("a layer AutoCAD can't name, out to DXF")
        dxf_groups_back(s, ents)
        # (0.41: the same sheet out to DWG comes back as from the DXF, but for groups)
        from unittest import mock
        from kanzonascad import dwgwrite
        dwg = os.path.join(out, "mixed-%d.dwg" % (i + 1))
        with mock.patch("kanzonascad.sheetframe.stamp_now", lambda: "12/22/2026 9:41 AM"):
            fileio.export_dxf(p, s, dxf)
            lost, _colors = dwgwrite.export_dwg(p, s, dwg)
        ents, rep = fileio.read_dxf(dxf)
        back, rb = fileio.read_dwg(dwg)
        assert rb["reader"] == "KanzonasCAD" and not rb["skipped"], rb
        BC.same_as_dxf(ents, back)
        assert bool(lost) == any(e.group for e in s.entities.values()), lost
        BC.CHECKED["Export to DWG: every sheet back as from DXF"] += 1
        # (#77: a note's words in their own styles come back from DXF in them, worked out
        # from the note's own characters: its fields filled as it is written out)
        from kanzonascad.sheetframe import field_values, filled
        for e in s.entities.values():
            if isinstance(e, M.MText) and e.marks:
                shown = filled(e, field_values(p, s))
                want = BC.note_styles(shown)
                got = [b for b in ents if isinstance(b, M.MText) and b.text == shown.text]
                assert any(BC.note_styles(b) == want for b in got), \
                    "DXF: %r came back with %r, not %r" % (
                        shown.text, [(b.style, BC.note_words(b)) for b in got],
                        (shown.style, BC.note_words(shown)))
                BC.CHECKED["DXF note words in their styles"] += 1
        # (0.20: every symbol and footprint out as a block and back as the same one, its tag
        # and its pins where they were; worked out from the sheet, not the export)
        mine = sorted((e for e in s.inserts() if e.defn is not None),
                      key=lambda e: (e.pos[0], e.pos[1], e.block))
        back = sorted((e for e in ents if isinstance(e, M.Insert)),
                      key=lambda e: (e.pos[0], e.pos[1], e.block))
        assert len(mine) == len(back), "DXF blocks: %d out, %d back" % (len(mine), len(back))
        for a, b in zip(mine, back):
            assert fileio._block_name(a.block, {}) == b.block, \
                "DXF block %r came back as %r" % (a.block, b.block)
            assert G.dist(a.pos, b.pos) < 1e-6 and (a.attrs.get("TAG") or "") == \
                (b.attrs.get("TAG") or ""), "a block came back from DXF changed: %s %s" % (
                    a.block, a.attrs.get("TAG"))
            if a.defn.kind == "symbol":
                pa, pb = dict(a.pin_points()), dict(b.pin_points())
                assert set(pa) == set(pb) and all(G.dist(pa[n], pb[n]) < 1e-6 for n in pa), \
                    "a symbol's pins came back from DXF elsewhere: %s" % a.block
        # (0.21: no text of a block reads mirror-written in AutoCAD: a flipped copy's own texts
        # and attributes as the program draws them, readable; from the DXF, by its flags)
        import ezdxf
        for ref in ezdxf.readfile(dxf).modelspace().query("INSERT"):
            for t in list(ref.virtual_entities()) + list(ref.attribs):
                if t.dxftype() not in ("TEXT", "ATTRIB") or t.dxf.get("invisible", 0):
                    continue
                ext = t.dxf.get("extrusion", (0.0, 0.0, 1.0))
                fl = t.dxf.get("text_generation_flag", 0)
                assert not ((ext[2] < 0) ^ bool(fl & 2) ^ bool(fl & 4)), \
                    "%r of %s reads mirrored in the DXF" % (t.dxf.text, ref.dxf.name)
                BC.CHECKED["DXF block texts read right"] += 1
        # (0.36.7: each layer plotted in AutoCAD only when it is printed here)
        for lay in ezdxf.readfile(dxf).layers:
            mine = p.layers.get(lay.dxf.name)
            # (AutoCAD never plots Defpoints, whatever its flag; ezdxf writes it 0)
            if mine is not None and mine.name.upper() != "DEFPOINTS":
                assert bool(lay.dxf.get("plot", 1)) == mine.plot, \
                    "layer %s's plot flag %r in the DXF" % (mine.name, lay.dxf.get("plot", 1))
                BC.CHECKED["DXF layer plotted as printed"] += 1
    notes.append("DXF out and in (%d sheets, blocks as blocks)" % len(p.sheets))
    pdf = os.path.join(out, "mixed.pdf")
    n = fileio.export_pdf(p, pdf)
    assert n == len(p.sheets) and open(pdf, "rb").read(4) == b"%PDF"
    # (0.23.1: each cross-reference a link to what it names; one to a sheet left out, none)
    links = BC.pdf_links_right(p, pdf, p.sheets)
    # (0.39.6: each block's lines written once, as drawn copy by copy before)
    BC.pdf_blocks_once(p, out)
    # (and its copy with the contacts on CR1, one more on the panel sheet at 1:4: references
    # from sheet to sheet; all of it, then the panel alone, its reference's sheet left out)
    r = M.Project.load(path)
    s0, panel = r.sheets[0], r.sheets[-1]
    coil = [e for e in s0.inserts() if e.attrs.get("TAG", "").startswith("CR")][0]
    dev = coil.attrs["DEV"]
    with r.edit("contacts on CR1") as ed:
        for c in [e for e in s0.inserts() if e.block == "Contact NO"]:
            ed.change(s0, c.copy(attrs=dict(c.attrs, PARENT=dev)))
        ed.add(panel, M.Insert(c.block, (20.0, 20.0), defn=c.defn,
                               attrs={"TAG": coil.attrs["TAG"], "PARENT": dev}))
    two = os.path.join(out, "mixed-linked.pdf")
    fileio.export_pdf(r, two)
    links += BC.pdf_links_right(r, two, r.sheets)
    fileio.export_pdf(r, two, sheets=[panel])
    BC.pdf_links_right(r, two, [panel])
    r.saved_at = len(r.undo_stack)
    notes.append("PDF (%d pages, %d cross-reference links)" % (n, links))
    from kanzonascad import pull, dialogs
    q_runs = pull.runs(q)[0]
    assert [r["name"] for r in q_runs] == [r["name"] for r in pull.runs(p)[0]]
    assert pull.cable(q, q_runs[0]["key"])["tag"] == "W101"
    n = pull.write_csv(p, os.path.join(out, "pull list.csv"))
    dialogs.write_pull_pdf(p, os.path.join(out, "pull list.pdf"))
    assert open(os.path.join(out, "pull list.pdf"), "rb").read(4) == b"%PDF"
    notes.append("pull list (%d run(s), %d conductor(s): CSV, PDF)" % (len(q_runs), n))
    tpl = templates.save(p, os.path.join(out, "Templates", "Mixed.kzcad"))
    t = templates.new_from(tpl)
    assert norm(t.to_dict())["sheets"] == norm(p.to_dict())["sheets"]
    assert t.path is None and not t.is_modified()
    notes.append("template and a new project from it")
    p.saved_at = len(p.undo_stack)
    win.close()
    return ", ".join(notes)


# ---- 4. speed ------------------------------------------------------------------------------
def speed(log, out):
    # (0.25 set aside what the sections before left alive (gc.freeze) for these steps: on CI
    # Python's collector went through it all, 3.27 s after a 3,000-step run, seed 4931; since
    # 0.26 the program does that itself, gcpolicy, and these steps are timed as they run)
    res = []
    p = M.Project.new()
    s = p.sheets[0]
    t = time.perf_counter()
    with p.edit("grid") as ed:
        for i in range(100):
            for j in range(120):
                ed.add(s, M.Wire([(j * 0.25, i * 0.25), (j * 0.25 + 0.25, i * 0.25)]))
        for j in range(0, 120, 4):
            ed.add(s, M.Wire([(j * 0.25 + 0.125, -0.5), (j * 0.25 + 0.125, 25.5)]))
    res.append(("12,030 wires added", time.perf_counter() - t, 5.0))
    t = time.perf_counter()
    cr = crossings.found(s)
    res.append(("crossings found (%d)" % len(cr), time.perf_counter() - t, 3.0))
    t = time.perf_counter()
    with p.edit("clean") as ed:
        got = wires.cleanup(ed, s)
    res.append(("clean up (%d joined)" % got["joined"], time.perf_counter() - t, 3.0))
    t = time.perf_counter()
    with p.edit("trim") as ed:
        w = s.wires()[5]
        pieces, ends = wires.trim_wire(s, w, w.points[0])
    res.append(("trim one wire among 12,000", time.perf_counter() - t, 0.1))
    t = time.perf_counter()
    for k in range(200):
        with p.edit("one") as ed:
            nw = ed.add(s, M.Wire([(40 + k * 0.1, 0), (40 + k * 0.1, 1)]))
            wires.tidy_new(ed, s, nw)
    res.append(("200 wires drawn with cleanup", time.perf_counter() - t, 2.0))
    t = time.perf_counter()
    p.undo()
    p.redo()
    res.append(("undo and redo", time.perf_counter() - t, 0.5))
    path = os.path.join(out, "big.kzcad")
    t = time.perf_counter()
    p.save(path, backups=0)
    M.Project.load(path)
    res.append(("save and open", time.perf_counter() - t, 5.0))
    slow = [r for r in res if r[1] > r[2]]
    text = "; ".join("%s %.2f s" % (n, d) for n, d, _b in res)
    assert not slow, "over budget: " + "; ".join("%s %.2f s (budget %.2f)" % r for r in slow)
    return text


# ---- 5. pictures -------------------------------------------------------------------------------
def pictures(log, out):
    try:
        import fitz                     # (PyMuPDF: on a developer's computer; not a dependency)
    except ImportError:
        return "skipped: PyMuPDF not installed (the PDF itself was checked in files)"
    pdf = os.path.join(out, "mixed.pdf")
    d = fitz.open(pdf)
    names = []
    for i, page in enumerate(d):
        png = os.path.join(out, "page-%d.png" % (i + 1))
        page.get_pixmap(dpi=80).save(png)
        names.append(os.path.basename(png))
    return ", ".join(names)


# ---- 6. a drawing as another program writes it -------------------------------------------------
def real_drawing(log, out, path=None):
    """A drawing as AutoCAD Electrical writes one (made here: hidden and moved attributes,
    description lines, a frame bigger than the sheet, far from the origin), or the owner's own
    (path), opened as a person opens one: it lands on the sheet and fits, its hidden attributes
    stay hidden, every check holds, Fit keeps "doesn't fit" off, and a save, a DXF out and in
    and a selection of everything give it back whole."""
    from kanzonascad import scalefit
    path = path or BC.ace_like_dxf(os.path.join(out, "ace_like_big.dxf"), devices=120)
    win, v0 = window()
    win.open_path(path)
    APP.processEvents()
    v = win.view()
    p, s = v.project, v.sheet()
    rnd = random.Random(5)
    check_sheet(s)
    BC.check_index(s, rnd)
    n = len(s.entities)
    hidden = sum(len(e.hidden) for e in s.entities.values() if isinstance(e, M.Insert))
    if path.endswith("ace_like_big.dxf"):
        assert hidden > 0, "no attribute stayed hidden"
        # (MFG, CAT and INST are hidden on the block: none of their values may show)
        shown = [t.text for e in s.entities.values() if isinstance(e, M.Insert)
                 for t in e.world_entities() if isinstance(t, M.Text)]
        assert not any(x in ("AB", "700-HA32A1", "PANEL") for x in shown), \
            "an attribute hidden on the block shows: %s" % [
                x for x in shown if x in ("AB", "700-HA32A1", "PANEL")][:3]
    assert scalefit.outside(p, s) is None, "opened, it runs %s" % scalefit.outside(p, s)
    if scalefit.fit_for(p, s) is not None:
        BC.fit_checked(p, s, scalefit.fit_for(p, s)[1], win.fit_scale)
    v.zoom("extents")
    assert BC.view_shows(v, s.extents())
    v.select_all()
    assert len(v.sel) == len([e for e in s.entities.values() if BC.selectable(v, e)])
    want = BC.expected_window(v, (-1e9, -1e9), (1e9, 1e9))
    got = {e.id for e in s.query((-1e9, -1e9, 1e9, 1e9))}
    assert want <= got, "the index misses %d objects of the drawing" % len(want - got)
    for _i in range(30):
        BC.snap_oracle(v, rnd)
    kz = os.path.join(out, "real.kzcad")
    p.save(kz, backups=0)
    q = M.Project.load(kz)
    assert norm(q.to_dict()) == norm(p.to_dict()), "save and open differ"
    dxf = os.path.join(out, "real-out.dxf")
    fileio.export_dxf(p, s, dxf)
    ents, _rep = fileio.read_drawing(dxf)
    assert len(ents) >= n, "the DXF out and in has %d objects of %d" % (len(ents), n)
    p.saved_at = len(p.undo_stack)
    win.close()
    return "%s: %d objects (%d attributes hidden), %s, fits; save/open, DXF out and in" % (
        os.path.basename(path), n, hidden, s.scale_text())


# ---- 6b. Fit on many drawings ------------------------------------------------------------------
def fit_many(log, out):
    left_key = "Fit left a drawing around the title block where it was"
    around = BC.CHECKED["doesn't fit: a drawing around the title block fits"]
    left = BC.CHECKED[left_key]
    n = BC.fit_cases(random.Random(13), 300)
    around = BC.CHECKED["doesn't fit: a drawing around the title block fits"] - around
    left = BC.CHECKED[left_key] - left
    return "%d drawings of every size and place, with notes at their edges, on sheets of " \
        "every size, turn and scale: after Fit each fits, and the next bigger scale doesn't; " \
        "%d spread around the title block, nothing on it, fit; %d of those Fit left where " \
        "they were" % (n, around, left)


# ---- 7. Windows paths ----------------------------------------------------------------------------
def windows_paths(log, out):
    return BC.windows_paths(random.Random(11))


# ---- 8. speed on an imported drawing -------------------------------------------------------------
def speed_imported(log, out):
    """Hover, snaps, a lasso and a window on a drawing as AutoCAD Electrical writes one (big
    blocks with attributes, far from the origin), within the mouse budget (30 ms a move)."""
    from PySide6.QtCore import QPointF, QPoint
    path = BC.ace_like_dxf(os.path.join(out, "ace_like_speed.dxf"), devices=1200, seed=9)
    win, v0 = window()
    t = time.perf_counter()
    win.open_path(path)
    APP.processEvents()
    v = win.view()
    v.zoom("extents")
    v.repaint()
    opened = time.perf_counter() - t
    s = v.sheet()
    rnd = random.Random(3)
    pts = [QPointF(rnd.uniform(0, v.width()), rnd.uniform(0, v.height())) for _i in range(150)]
    t = time.perf_counter()
    for q in pts:
        v.pick_entity(v.to_world(q))
    hover = (time.perf_counter() - t) / len(pts)
    modes = {"end", "mid", "center", "quad", "insert", "node", "int", "near"}
    t = time.perf_counter()
    for q in pts:
        v.object_snap(v.to_world(q), modes)
    snap = (time.perf_counter() - t) / len(pts)
    cx, cy, n = v.width() / 2, v.height() / 2, 80
    path_px = [QPoint(int(cx + 0.45 * v.width() * math.cos(2 * math.pi * 0.97 * i / n)),
                      int(cy + 0.45 * v.height() * math.sin(2 * math.pi * 0.97 * i / n)))
               for i in range(n + 1)]
    Qt = _qt()[0]
    _press(v, path_px[0])
    t = time.perf_counter()
    for q in path_px[1:]:
        _move(v, q, Qt.LeftButton)
        v.repaint()
    lasso = (time.perf_counter() - t) / n
    t = time.perf_counter()
    _release(v, path_px[-1])
    pick = time.perf_counter() - t
    caught = len(v.sel)
    v.set_selection(set())
    # pan and wheel steps (the owner: "the gui doesn't seem to move and zoom in/out as
    # smoothly as autocad"): each shown at 60 a second
    v.zoom("extents")
    v.repaint()
    t = time.perf_counter()
    for i in range(40):
        if i % 2:
            v.zoom_at(1.2 if i % 4 == 1 else 1 / 1.2, QPointF(v.width() / 2, v.height() / 2))
        else:
            v.center = (v.center[0] + 6.0 / v.scale, v.center[1])
            v._moving()
        v.repaint()
    step = (time.perf_counter() - t) / 40
    v._moving_until = 0.0
    v.zoom("extents")
    v.repaint()
    t = time.perf_counter()
    a, b = QPoint(3, 3), QPoint(v.width() - 3, v.height() - 3)
    if v.pick_entity(v.to_world(QPointF(a))) is None:
        _click_window(v, a, b)
    window_all = time.perf_counter() - t
    whole = len(v.sel)
    # (0.34.12) more on it, past the 3,000 objects at which a window stopped lighting what it
    # would select (a maker's drawing of 4,509 pieces, the owner, Dec 8 2026); after the
    # timings, so they measure the drawing as before: a window around it all lights it all
    v.set_selection(set())
    timed_on = len(s.entities)
    x0, y0 = v.to_world(QPointF(20, v.height() - 20))
    x1, y1 = v.to_world(QPointF(v.width() - 20, 20))
    with v.project.edit("more") as ed:
        for _i in range(2500):
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            ed.add(s, M.Line((x, y), (x + (x1 - x0) / 500, y)))
    v.repaint()
    every = BC.expected_window(v, v.to_world(QPointF(a)), v.to_world(QPointF(b)))
    assert len(every) > 3000, "only %d objects in the window" % len(every)
    assert v.pick_entity(v.to_world(QPointF(a))) is None, "the window's corner is on an object"
    _click_window(v, a, b, before_click=lambda: lights_what_it_selects(v, every))
    assert v.sel == every, "a window around it all selected %d of %d" % (len(v.sel), len(every))
    v.set_selection(set())
    res = [("open and draw", opened, 8.0), ("hover", hover, 0.03), ("snap move", snap, 0.03),
           ("lasso move", lasso, 0.03), ("lasso pick", pick, 1.0),
           ("window around it", window_all, 2.0), ("pan or zoom step", step, 0.016)]
    win.view().project.saved_at = len(win.view().project.undo_stack)
    win.close()
    assert caught > 50, "the lasso caught %d objects" % caught
    slow = [r for r in res if r[1] > r[2]]
    text = "%d objects: " % timed_on + "; ".join(
        "%s %.1f ms" % (nm, d * 1000) if d < 1 else "%s %.2f s" % (nm, d) for nm, d, _b in res) \
        + "; lasso caught %d, window %d; with %d more, a window lit and selected %d" % (
            caught, whole, len(s.entities) - timed_on, len(every))
    assert not slow, "over budget: " + "; ".join("%s %.3f s (budget %.3f)" % r for r in slow)
    return text


def close_windows():
    """Every window and dialog a section left behind deleted, before the next section: the
    owner, Dec 17 2026 (the ultra battery's open-and-draw timing went over its 8 s on two
    seeds, measured 1.45 s with no other window, 2.40 s beside 150 left by the sections before;
    each kept about 700 widgets that every repaint and layout went past). What the app itself
    still holds of a closed window once Python has collected is checked (leftover_windows):
    deleting them here mustn't hide a window the program keeps alive."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from kanzonascad import gcpolicy
    left = [w for w in QApplication.topLevelWidgets() if not w.parent()]
    for w in left:
        w.hide()
        w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    APP.processEvents()
    gcpolicy.sweep()
    return len(left)


def leftover_windows():
    """The program's main windows still alive in Python after close_windows (none: a closed
    window the program still pointed at, from a list or a signal, would be kept with its
    project, its Undo and its caches)."""
    import gc
    from kanzonascad import gcpolicy
    from kanzonascad.main_window import MainWindow
    was = gcpolicy.installed()
    gcpolicy.uninstall()    # (it sets aside what outlives a collection, and that isn't listed)
    try:
        gc.collect()
        return sum(1 for o in gc.get_objects() if isinstance(o, MainWindow))
    finally:
        if was:
            gcpolicy.install()
            gc.freeze()


def windows_let_go(deleted, kept):
    held = ["%d after %s" % (n, name) for name, n in kept if n]
    assert not held, "main windows still alive once closed and collected: " + ", ".join(held)
    return "%d windows and dialogs deleted between sections" % sum(deleted)


def main(argv):
    out = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else \
        tempfile.mkdtemp(prefix="kanzonascad-battery-")
    ops = int(argv[argv.index("--ops") + 1]) if "--ops" in argv else 3000
    seed = int(argv[argv.index("--seed") + 1]) if "--seed" in argv else 1
    # --drawing PATH: random editing and the drawing checks start from that drawing (your own:
    # they stay on your computer)
    drawing = argv[argv.index("--drawing") + 1] if "--drawing" in argv else None
    os.makedirs(out, exist_ok=True)
    log = Log(os.path.join(out, "battery.log"))
    _watch_paints()
    # (any dialog closes by itself for the whole run: one opened late, by an answer to a
    # command of an earlier section, Check for updates say, would otherwise wait forever)
    global CLOSER
    CLOSER = DialogCloser()
    import kanzonascad
    log.say("KanzonasCAD %s battery, Python %s, %s, seed %d" % (
        kanzonascad.__version__, sys.version.split()[0], sys.platform,  # slop-ok: (logged)
        seed))
    deleted, kept = [], []

    def section(name, fn):
        log.check(name, fn)
        deleted.append(close_windows())
        kept.append((name, leftover_windows()))

    section("random editing", lambda: random_editing(log, out, ops, seed, drawing))
    section("every menu command", lambda: every_command(log, out))
    section("files", lambda: files(log, out))
    section("speed at scale", lambda: speed(log, out))
    section("a drawing as AutoCAD Electrical writes it",
            lambda: real_drawing(log, out))
    if drawing:
        section("your drawing (%s)" % os.path.basename(drawing),
                lambda: real_drawing(log, out, drawing))
    section("Fit on many drawings", lambda: fit_many(log, out))
    section("Windows paths", lambda: windows_paths(log, out))
    section("speed on an imported drawing", lambda: speed_imported(log, out))
    section("pictures", lambda: pictures(log, out))
    log.check("closed windows let go", lambda: windows_let_go(deleted, kept))
    CLOSER.stop()
    log.say("%d failure(s); output in %s" % (log.failures, out))
    return 1 if log.failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
