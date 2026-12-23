"""What the battery checks beyond "the model holds together" (the owner, Nov 2026: "I want all of
those added to the battery checks"): each check here would have caught a bug the battery
missed before.

- check_index: the spatial index against every entity, for boxes of any size (a window around
  an imported drawing found nothing past its lower left 32" until 0.15.6).
- expected_window / expected_lasso: what a window, crossing or lasso must select, from every
  entity (not the index).
- snap_oracle: a snap lands on a real point of a real object near the cursor.
- fit_oracle: after Fit the status bar says it fits, and the next bigger scale doesn't (Fit
  picked 1:5 for a drawing that fit at 1:4 until 0.15.7).
- view_shows / zoom checks: Zoom extents shows everything; zooming out shows the whole sheet
  (a sheet at 1:24 couldn't be seen whole until 0.15.7).
- ace_like_dxf: a drawing as AutoCAD Electrical writes it (attributes hidden and moved on a
  copy, description lines, a frame block bigger than the sheet, coordinates far from the
  origin), made by the battery itself: the owner's drawings never go in the repository.
- windows_paths: the recent files list with Windows' path rules (ntpath), on any system.
- printed / print_lands: Print gives one page a sheet chosen and changes nothing; a sheet
  printed lands inside its paper as printed, which fills the page one way (Fit to paper).
- second_window: a sheet in a window of its own edits the same project, and closing that
  window leaves nothing of it behind.
No Qt here except through the view passed in (and pictures painted for print_lands).
"""

import collections
import math
import os
import random
import re

import shiboken6

from kanzonascad import model as M
from kanzonascad import geometry as G


# how many times each check ran to the end (reported: a check that always skips proves nothing)
CHECKED = collections.Counter()


def _touch(b, r):
    return b[0] <= r[2] and b[2] >= r[0] and b[1] <= r[3] and b[3] >= r[1]


# ---- the spatial index -------------------------------------------------------------------------
def check_index(sheet, rnd):
    """Sheet.query and query_point find every entity whose box meets a box or point, for a few
    random boxes: small, around an entity, and bigger than everything."""
    ents = list(sheet.entities.values())
    if not ents:
        return
    boxes = [e.bbox() for e in ents]
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes)
    y1 = max(b[3] for b in boxes)
    w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    rects = [(x0 - w, y0 - h, x1 + w, y1 + h)]          # (everything, and far more)
    for _i in range(3):
        cx, cy = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        k = rnd.choice([0.01, 0.5, 5.0, 50.0, max(w, h)])
        rects.append((cx - k, cy - k * rnd.uniform(0.2, 2), cx + k, cy + k))
    for r in rects:
        got = {e.id for e in sheet.query(r)}
        want = {e.id for e in ents if _touch(e.bbox(), r)}
        missing = want - got
        assert not missing, "the index misses %d entities in %s (e.g. %s)" % (
            len(missing), tuple(round(c, 2) for c in r),
            [sheet.entities[i].kind for i in list(missing)[:3]])
    for _i in range(3):
        e = rnd.choice(ents)
        b = e.bbox()
        p = (rnd.uniform(b[0], b[2]), rnd.uniform(b[1], b[3]))
        got = {o.id for o in sheet.query_point(p, 1e-6)}
        assert e.id in got, "query_point misses %s at %s" % (e.kind, p)
    CHECKED['index'] += 1


# ---- selection ---------------------------------------------------------------------------------
def leader_note_edge(leader):
    """The x of the near edge of a leader's note, where its width grip measures from: the
    grip's x less the note's width in the leader's own style (nightly #279: a bold note is
    wider, and measuring it as plain text put the edge 8% of its width off)."""
    w = leader.width or max(M.text_width(t, leader.height, leader.style)
                            for t in leader.note_lines())
    return leader.grips()[-1][0] - leader.side() * w


def selectable(view, e):
    return view.layer_visible(e.layer) and not view.layer_locked(e.layer)


def with_groups(view, ids):
    """ids with every other selectable object in their groups (0.37), while groups are
    picked whole: from every entity, not the sheet's groups index."""
    if not ids or not view.group_pick:
        return ids
    ents = view.sheet().entities
    names = {ents[i].group for i in ids if ents[i].group}
    if not names:
        return ids
    return ids | {e.id for e in ents.values() if e.group in names and selectable(view, e)}


def expected_window(view, start, end):
    """Ids a window from start to end (world points) must select, from every entity: dragged
    to the right a window (wholly inside), to the left a crossing (touching)."""
    rect = (min(start[0], end[0]), min(start[1], end[1]),
            max(start[0], end[0]), max(start[1], end[1]))
    crossing = end[0] < start[0]
    out = set()
    ren = view.renderer()
    ren.shown_near(rect)                # (brought up to date: which texts have fields)
    for e in view.sheet().entities.values():
        if not selectable(view, e):
            continue
        # (a text with fields by what it shows, as it is drawn: its value can be narrower or
        # wider than the braces typed; the sweep, 0.33, seed 6808, step 155: {Sheets})
        e = ren.shown(e)
        hit = (e.crosses(rect) or e.inside(rect)) if crossing else e.inside(rect)
        if hit:
            out.add(e.id)
    return with_groups(view, out)


def expected_lasso(view, points, crossing):
    """Ids a lasso through points (world) must select, from every entity."""
    poly = G.PolygonIndex(points)
    out = set()
    ren = view.renderer()
    ren.shown_near(poly.box)            # (brought up to date: which texts have fields)
    for e in view.sheet().entities.values():
        if not selectable(view, e):
            continue
        e = ren.shown(e)                # (a text with fields by what it shows)
        box = e.bbox()
        if crossing:
            hit = poly.touches(e.outline(), box)
        else:
            hit = G.bbox_inside(box, poly.box) and poly.holds(e.outline(), box)
        if hit:
            out.add(e.id)
    return with_groups(view, out)


# ---- snaps -------------------------------------------------------------------------------------
def snap_candidates(view, p, r, kind):
    """Every (point) of `kind` within r of p on the sheet and its frame, from every entity and
    block piece (not the index)."""
    out = []
    ents = list(view.sheet().entities.values())
    try:
        frame = list(view._frame_index()[0].values())
    except AttributeError:
        frame = []
    for e in ents + frame:
        if not view.layer_visible(e.layer):
            continue
        parts = [e] + (list(e.world_entities()) if isinstance(e, M.Insert) else [])
        for w in parts:
            for k, q in w.snap_points():
                if k == kind and G.dist(p, q) <= r + 1e-9:
                    out.append(q)
    return out


def snap_oracle(view, rnd):
    """A cursor near a random snap point of a random entity snaps (that kind only) onto a real
    point of that kind within the aperture. Returns a note, or None when nothing to try."""
    from kanzonascad.view import APERTURE
    s = view.sheet()
    ents = [e for e in s.entities.values() if view.layer_visible(e.layer)]
    if not ents:
        return None
    e = rnd.choice(ents)
    pts = list(e.snap_points())
    if isinstance(e, M.Insert):
        for w in e.world_entities():
            pts.extend(w.snap_points())
    if not pts:
        return None
    kind, q = rnd.choice(pts)
    r = APERTURE / view.scale
    a = rnd.uniform(0, 2 * math.pi)
    d = rnd.uniform(0, 0.6) * r
    p = (q[0] + d * math.cos(a), q[1] + d * math.sin(a))
    got = view.object_snap(p, {kind})
    assert got is not None, "no %s snap near %s (one %.4g away)" % (kind, p, d)
    gk, gq = got
    assert gk == kind, (gk, kind)
    assert G.dist(gq, p) <= r + 1e-9, "snapped beyond the aperture: %s" % (gq,)
    cands = snap_candidates(view, p, r, kind)
    # (exactly on it, but for float rounding: a snap a hair off is slop)
    assert any(G.dist(gq, c) <= 1e-9 * max(1.0, abs(c[0]), abs(c[1])) for c in cands), \
        "%s snap at %s is no %s point of any object near %s" % (kind, gq, kind, p)
    CHECKED["snap " + kind] += 1
    return kind


# ---- pressing where nothing is drawn -------------------------------------------------------------
def blank_spot(view, rnd, tries=60):
    """A pixel on the sheet with nothing drawn within the pickbox around it (only the paper's
    color in the picture of the drawing), and no wire crossing's gap there either (the gap is
    painted in the paper's color over the wire: a 1/16" gap on paper is 1.5" at 1:24, all of a
    short wire drawn small), or None."""
    from PySide6.QtCore import QPoint, QPointF
    from kanzonascad import crossings
    from kanzonascad.render import Palette
    from kanzonascad.view import PICKBOX
    sheet = view.sheet()
    jr = crossings.size(sheet)
    gaps = [((p[0] - u[0] * jr, p[1] - u[1] * jr), (p[0] + u[0] * jr, p[1] + u[1] * jr))
            for p, u, _cu, _st in crossings.jumps(view.project, sheet)]
    grid, view.grid_on = view.grid_on, False         # (the grid's dots aren't objects)
    try:
        pm = view._lit_picture(Palette(view.dark))
    finally:
        view.grid_on = grid
    img = pm.toImage()
    dpr = pm.devicePixelRatio()
    back = Palette(view.dark).paper.rgb() & 0xFFFFFF       # (the sheet, where nothing is)
    r = PICKBOX + 1
    for _i in range(tries):
        x, y = rnd.randint(r + 2, view.width() - r - 3), rnd.randint(r + 2, view.height() - r - 3)
        ok = True
        for dx in range(-r, r + 1, 1):
            for dy in range(-r, r + 1, 1):
                if img.pixel(int((x + dx) * dpr), int((y + dy) * dpr)) & 0xFFFFFF != back:
                    ok = False
                    break
            if not ok:
                break
        if ok and gaps:
            w = view.to_world(QPointF(x, y))
            near = (PICKBOX + 2) / view.scale
            ok = all(G.dist_to_segment(w, a, b) > near for a, b in gaps)
        if ok:
            return QPoint(x, y)
    return None


def text_under(view, e, p, r):
    """Is p within r of, or inside the box of, a text of e (a text is picked anywhere in its
    box, as in AutoCAD; the letters leave blank pixels between them)?"""
    parts = [e]
    if isinstance(e, M.Insert):
        parts += list(e.world_entities())
    elif isinstance(e, (M.Composite,)):
        parts += list(e.parts())
    return any(isinstance(w, (M.Text, M.MText)) and w.distance(p) <= r for w in parts)


# ---- drawing slop: almost right, not exactly ----------------------------------------------------
def near_misses(sheet, lo=1e-6, hi=0.01, targets=None):
    """Wire ends and pins that look joined but aren't: within hi (real inches: the battery draws
    wires a quarter inch apart or more, so anything closer is rounding, not a design) of another
    wire or a symbol's pin, yet farther than the program's own tolerance lo (wires.TOL):
    [(("end", wire id, 0 or -1) or ("pin", symbol id, pin name), the point, the kind of the
    nearest thing it nearly meets, distance)]; targets, a dict, gets {that key: [everything
    it nearly meets]}. Worked out here, not by the program's nearmiss.py,
    which must mark every one of them on the drawing (the owner, Nov 26 2026: "Warn on the
    drawing"; check_sheet)."""
    def slanted(a, b):
        return abs(a[0] - b[0]) >= 1e-9 and abs(a[1] - b[1]) >= 1e-9

    def straight_ends(o):
        # (an end at the end of a slanted run is wherever that run happened to be cut: chance)
        return [q for q, r in ((o.points[0], o.points[1]), (o.points[-1], o.points[-2]))
                if not slanted(q, r)]

    def pins(o):
        return o.pin_points() if isinstance(o, M.Insert) and o.defn is not None and \
            o.defn.pins else []

    def on_slanted(p, near, own):
        # (an end or a pin on a slanted run: where it crosses is chance as well, so the end
        # is too; Trim wire cut back to such a crossing 0.0048" from a pin in seed 3152)
        return any(isinstance(o, M.Wire) and o.id != own and any(
            slanted(a, b) and G.dist_to_segment(p, a, b) <= lo
            for a, b in zip(o.points, o.points[1:])) for o in near)
    out = {}

    def found(key, p, kind, d, o):
        if lo < d < hi:
            if targets is not None:
                targets.setdefault(key, []).append(o)
            if key not in out or d < out[key][3]:
                out[key] = (key, p, kind, d)
    for w in sheet.wires():
        for i in (0, -1):
            p = w.points[i]
            if p not in straight_ends(w):
                continue
            # (what its other end is joined to it is joined to: a sliver of a wire from a pin
            # to where a slanted wire crossed, that wire deleted, ends a sliver's length from
            # its own pin, seed 3152 at 1:9671)
            other = w.points[-1] if i == 0 else w.points[0]
            box = (p[0] - hi, p[1] - hi, p[0] + hi, p[1] + hi)
            near = list(sheet.query(box))
            if on_slanted(p, near, w.id):
                CHECKED["near misses: ends on slanted runs left out"] += 1
                continue
            for o in near:
                if o.id == w.id:
                    continue
                if isinstance(o, M.Wire):
                    # (its ends, and its runs straight across or up and down: a slanted run, a
                    # wire stretched far by a device moved on its pin, passes as near to grid
                    # points as chance has it, 0.0022" in seed 160: not rounding)
                    if o.distance(other) <= lo:
                        continue
                    d = min([G.dist(p, q) for q in straight_ends(o)] or [hi * 2])
                    for a, b in zip(o.points, o.points[1:]):
                        if abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9:
                            d = min(d, G.dist_to_segment(p, a, b))
                        else:
                            CHECKED["near misses: slanted runs left out"] += 1
                elif pins(o):
                    d = min((G.dist(p, q) for _n, q in pins(o) if G.dist(other, q) > lo),
                            default=hi * 2)
                else:
                    continue
                found(("end", w.id, i), p, o.kind, d, o)
    # a symbol's pin a hair from another's pin, or from a wire's straight run with no end near
    # it (a wire end near a pin is the end's near miss, above)
    for e in sheet.inserts():
        for n, p in pins(e):
            box = (p[0] - hi, p[1] - hi, p[0] + hi, p[1] + hi)
            near = list(sheet.query(box))
            if on_slanted(p, near, None):
                CHECKED["near misses: pins on slanted runs left out"] += 1
                continue
            for o in near:
                if o.id == e.id:
                    continue
                if isinstance(o, M.Wire):
                    if G.dist(p, o.points[0]) < hi or G.dist(p, o.points[-1]) < hi:
                        continue
                    d = min([G.dist_to_segment(p, a, b) for a, b in zip(o.points, o.points[1:])
                             if not slanted(a, b)] or [hi * 2])
                elif pins(o):
                    d = min(G.dist(p, q) for _n, q in pins(o))
                else:
                    continue
                found(("pin", e.id, n), p, o.kind, d, o)
    CHECKED["near misses"] += 1
    return sorted(out.values(), key=lambda m: str(m[0]))


def ends_left_short(sheet, ends, lo=1e-6, hi=0.01):
    """[(end, distance)]: of the wire ends given, those joined to nothing (no pin, other wire
    or other wire's end within lo) yet nearer than hi to a pin or another wire (any run): what
    Move, Copy, Stretch and grips put on it (wires.pull_on, the owner's 0.18.3 rule)."""
    out = []
    for p in ends:
        box = (p[0] - hi, p[1] - hi, p[0] + hi, p[1] + hi)
        ds, own = [], 0
        for o in sheet.query(box):
            if isinstance(o, M.Wire):
                if G.dist(p, o.points[0]) <= lo or G.dist(p, o.points[-1]) <= lo:
                    own += 1
                    if own < 2:
                        continue            # (its own wire: the first one ending here)
                ds += [G.dist_to_segment(p, a, b) for a, b in zip(o.points, o.points[1:])]
            elif isinstance(o, M.Insert) and o.defn is not None and o.defn.pins:
                ds += [G.dist(p, q) for _n, q in o.pin_points()]
        d = min(ds, default=hi * 2)
        if lo < d < hi:
            out.append((p, d))
        elif d <= lo:
            CHECKED["Move and Copy: an end joined, or put on what it nearly met"] += 1
    CHECKED["Move and Copy: no end left a hair short"] += 1
    return out


def _scaled_off_grid(sheet, o):
    """A symbol placed at a scale of its own (Insert circuit's S, Scale) whose pins that puts
    off the sheet's 1/64" grid, as a turned symbol's are: what was 0.0156" from a wire is
    0.0078" at half size, a near miss the program marks (the sweep, 0.39, seed 12512, step
    197: a circuit put in at 0.5, a terminal's pin beside a wire it was routed past)."""
    if not (isinstance(o, M.Insert) and o.defn is not None and o.defn.pins and
            abs(o.scale - 1.0) > 1e-9):
        return False
    g = sheet.k() / 64.0
    return any(abs(c / g - round(c / g)) > 1e-6
               for _n, r in o.pin_points() for c in (r[0] - o.pos[0], r[1] - o.pos[1]))


def _turned(o):
    """A symbol with pins turned off the right angles (its pins off the grid)."""
    return isinstance(o, M.Insert) and o.defn is not None and bool(o.defn.pins) and \
        abs(o.angle / 90.0 - round(o.angle / 90.0)) > 1e-9


def _on_turned_pin(sheet, q, lo=1e-6):
    return any(_turned(o) and any(G.dist(q, r) <= lo for _n, r in o.pin_points())
               for o in sheet.query((q[0] - lo, q[1] - lo, q[0] + lo, q[1] + lo)))


def _slant(a, b):
    return abs(a[0] - b[0]) > 1e-9 and abs(a[1] - b[1]) > 1e-9


def _on_slanted_wire(sheet, q, lo=1e-6):
    """q on the slanted run of a wire (not at its ends): a point the grid can't hold."""
    for o in sheet.query((q[0] - lo, q[1] - lo, q[0] + lo, q[1] + lo)):
        if isinstance(o, M.Wire):
            for a, b in zip(o.points, o.points[1:]):
                if _slant(a, b) and G.dist_to_segment(q, a, b) <= lo and \
                        G.dist(q, a) > lo and G.dist(q, b) > lo:
                    return True
    return False


def _off_grid_by_design(o):
    """A symbol whose own definition puts a pin off the 1/64" grid: an M12 port's pins, 0.1"
    from its middle (the battery's IO-Link master), are where the part has them, off the grid
    by design as a footprint's screws are."""
    if not (isinstance(o, M.Insert) and o.defn is not None and o.defn.pins):
        return False
    return any(abs(c * 64.0 - round(c * 64.0)) > 1e-6 for pin in o.defn.pins
               for c in pin["pos"])


def _on_design_pin(sheet, q, lo=1e-6):
    return any(_off_grid_by_design(o) and any(G.dist(q, r) <= lo for _n, r in o.pin_points())
               for o in sheet.query((q[0] - lo, q[1] - lo, q[0] + lo, q[1] + lo)))


def _fanned_from_design_pins(sheet, o):
    """Whether o, a Fan in/out marker or a wire ending on one, is part of a fan from such a
    port: a marker of its cable on this sheet wired to one of the port's pins. The fan lays
    its markers out from the port's pins, so they are off the grid with them (the sweep, 0.38,
    seed 11209, step 2270: an IO-Link master and its fan moved together, three of the fan's
    markers and wire ends 0.0094" from a wire left where it was)."""
    from kanzonascad import fans
    if isinstance(o, M.Wire):
        ends = [q for q in (o.points[0], o.points[-1])]
        marks = [e for q in ends for e in sheet.query((q[0] - 1e-6, q[1] - 1e-6,
                                                        q[0] + 1e-6, q[1] + 1e-6))
                 if fans.is_marker(e)]
        return any(_fanned_from_design_pins(sheet, m) for m in marks)
    if not fans.is_marker(o):
        return False
    cable = (o.attrs.get("CABLE") or "").strip().upper()
    for m in sheet.inserts():
        if not fans.is_marker(m) or (m.attrs.get("CABLE") or "").strip().upper() != cable:
            continue
        for _n, q in m.pin_points():
            for w in sheet.query((q[0] - 1e-6, q[1] - 1e-6, q[0] + 1e-6, q[1] + 1e-6)):
                if isinstance(w, M.Wire) and any(_on_design_pin(sheet, r)
                                                 for r in (w.points[0], w.points[-1])):
                    return True
    return False


def _turned_side(sheet, o):
    """Why o (a symbol, or a wire), one side of a near miss, is off the grid by a turned
    symbol, or None: its pin; a wire starting or ending on such a pin (that end, or a run
    routed from it); or a wire starting or ending on another's slanted run, a tap there off
    the grid as a turned symbol's pin is (the long battery, 0.32, seed 6502: a tap on a
    slanted wire, moved with it, its run 0.0057" beside a pin)."""
    if isinstance(o, M.Insert):
        if o.defn is not None and o.defn.kind == "footprint" and o.defn.pins:
            # (a footprint's terminals are at its part's real screw places, off the grid by
            # design: 0.28's relays, a 14-pin base's screws 1.2548" from its middle)
            return "a pin of a footprint"
        if _turned(o):
            return "a pin of a turned symbol"
        if _scaled_off_grid(sheet, o):
            return "a pin of a symbol scaled off the grid"
        if _off_grid_by_design(o):
            return "a pin off the grid by its symbol's design"
        return "a fan from pins off the grid by design" if \
            _fanned_from_design_pins(sheet, o) else None
    if isinstance(o, M.Wire) and (_on_design_pin(sheet, o.points[0]) or
                                  _on_design_pin(sheet, o.points[-1])):
        return "a wire from a pin off the grid by design"
    if isinstance(o, M.Wire) and _fanned_from_design_pins(sheet, o):
        return "a fan from pins off the grid by design"
    if isinstance(o, M.Wire) and (_on_turned_pin(sheet, o.points[0]) or
                                  _on_turned_pin(sheet, o.points[-1])):
        return "a wire from a turned symbol's pin"
    if isinstance(o, M.Wire) and any(
            _scaled_off_grid(sheet, x) and any(G.dist(q, r) <= 1e-6 for _n, r in x.pin_points())
            for q in (o.points[0], o.points[-1])
            for x in sheet.query((q[0] - 1e-6, q[1] - 1e-6, q[0] + 1e-6, q[1] + 1e-6))):
        return "a wire from a scaled symbol's pin"
    if isinstance(o, M.Wire) and (_on_slanted_wire(sheet, o.points[0]) or
                                  _on_slanted_wire(sheet, o.points[-1])):
        return "a wire tapped onto a slanted wire"
    return None


def _residue(v, g):
    """v's distance past the grid of step g below it, in [0, g)."""
    return v - math.floor(v / g) * g


def _carried_off(sheet, p, o):
    """Whether the near miss of p with o (a wire or a symbol) is between coordinates a symbol
    turned off the right angles put off the grid, carried off its pin since (a wire routed from
    the pin, moved away from it with part of the drawing; the long battery, seed 5052 at step
    2268): an x or y of p, or of o's point nearest p, that is off the 1/64" grid by just what a
    turned symbol's pin on the sheet is (or its mirror image: turned or flipped since)."""
    g = sheet.k() / 64.0
    eps = 1e-7 * max(1.0, sheet.k())
    marks = set()
    for e in sheet.inserts():
        if _turned(e):
            for _n, q in e.pin_points():
                for c in q:
                    r = _residue(c, g)
                    if eps < r < g - eps:
                        marks.add(r)
    if not marks:
        return False
    if isinstance(o, M.Wire):
        c = min((G.closest_on_segment(p, a, b)[0] for a, b in zip(o.points, o.points[1:])),
                key=lambda q: G.dist(p, q))
    else:
        c = min((q for _n, q in o.pin_points()), key=lambda q: G.dist(p, q))
    for v in (p[0], p[1], c[0], c[1]):
        r = _residue(v, g)
        if eps < r < g - eps and any(abs(r - m) <= eps or abs(r - (g - m)) <= eps
                                     for m in marks):
            return True
    return False


def near_misses_unflagged(sheet):
    """The near misses (near_misses) the program doesn't mark on the drawing, the ones it marks
    that no turned symbol explains, and the marks it makes that are no near miss: ([near miss],
    [near miss], [(key, point)]). A near miss is accepted only when the program marks it and
    one side of it is off the grid by a symbol turned off the right angles (a pin of one, a
    wire end on such a pin, a run of a wire from such a pin, or such a wire's coordinates
    carried off the pin since: _carried_off), or is a footprint's pin (drawn at real size, its
    screws where the part has them, 0.28): the owner, Nov 26 2026, "Warn on
    the drawing": a turned symbol's pin, or a wire routed from one, can stop a few thousandths
    from an unrelated wire, and joining them would wire two circuits together. Anything else
    (upright geometry: the program's own slop, as Move and Copy leaving an end 0.0037" short,
    seed 5052) still fails, marked or not."""
    from kanzonascad import nearmiss
    got = nearmiss.found_keyed(sheet)
    targets = {}
    want = near_misses(sheet, targets=targets)
    keys = {m[0] for m in want}
    missed = [m for m in want if m[0] not in got or G.dist(got[m[0]][0], m[1]) > 1e-12]
    false = [(k, v[0]) for k, v in got.items() if k not in keys]
    unexplained = []
    for m in want:
        if m in missed:
            continue
        key = m[0]
        own = sheet.entities.get(key[1])
        mine = _turned_side(sheet, own)
        why = [mine or _turned_side(sheet, o) or (
            _carried_off(sheet, m[1], o) and "a turned symbol's geometry carried off its pin")
            for o in targets.get(key, ())]
        if all(why) and why:
            for r in set(why):
                CHECKED["near misses marked, accepted: %s" % r] += 1
        else:
            unexplained.append(m)
    marks = {(round(v[0][0], 6), round(v[0][1], 6)) for v in nearmiss.found(sheet)}
    if want and not missed:
        # (every spot is marked: found() keeps one per spot, the marks drawn)
        assert all(any(abs(q[0] - m[1][0]) < 1e-5 and abs(q[1] - m[1][1]) < 1e-5
                       for q in marks) for m in want), "a near miss found but not marked"
        CHECKED["near miss marks drawn"] += 1
    return missed, unexplained, false


def folds(sheet):
    """Wires that double back over themselves (a run going one way, the next straight back
    along it): the owner's bus wires, 0.17.5, ran out past the last drive and back, and the
    corner showed a dot with nothing tapped off. [(wire id, the corner)]."""
    out = []
    for w in sheet.wires():
        pts = w.points
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            u = (b[0] - a[0], b[1] - a[1])
            v = (c[0] - b[0], c[1] - b[1])
            if abs(u[0] * v[1] - u[1] * v[0]) <= 1e-9 * max(1.0, G.dist(a, b) * G.dist(b, c)) \
                    and u[0] * v[0] + u[1] * v[1] < 0:
                out.append((w.id, b))
    CHECKED["wires doubling back"] += 1
    return out


def same_place(a, b, what):
    """a and b (entities) are where each other is, exactly but for float rounding: their
    boxes and snap points."""
    def close(x, y):
        return abs(x - y) <= 1e-9 * max(1.0, abs(x), abs(y))
    ba, bb = a.bbox(), b.bbox()
    assert all(close(x, y) for x, y in zip(ba, bb)), "%s drifted: %s -> %s (%s)" % (
        a.kind, [round(c, 9) for c in ba], [round(c, 9) for c in bb], what)
    # (each point matched with one close to it, not paired by sorting: a corner 7e-16 off
    # square, made square by the turns, sorted before another point and after it again, and
    # each was compared with the other; the long battery, seed 6882, step 233)
    sa = [(k, q[0], q[1]) for k, q in a.snap_points()]
    sb = [(k, q[0], q[1]) for k, q in b.snap_points()]
    left = list(sb)
    for x in sa:
        y = next((y for y in left if x[0] == y[0] and close(x[1], y[1]) and close(x[2], y[2])),
                 None)
        assert y is not None and len(sa) == len(sb), \
            "%s's points drifted (%s): %s at %r" % (a.kind, what, x[0], x[1:])
        left.remove(y)


# ---- Fit ---------------------------------------------------------------------------------------
def fit_oracle(project, sheet):
    """After Fit: the status bar says it fits, and so does each object, worked out here
    (fits_in_place: nothing past the border or on the title block, the drawing's whole box
    may cover it); and the next bigger scale wouldn't fit (the drawing measured as it would
    be there: text keeps its size on paper; the whole box anywhere in the room, as Fit picks
    the scale)."""
    from kanzonascad import scalefit as F
    box = F.drawing_box(sheet)
    if box is None:
        return
    why = F.outside(project, sheet)
    assert (why is None) == fits_in_place(project, sheet, sheet.scale), \
        "the status bar says %s, each object %s" % (
            why, "fits" if why is not None else "doesn't")
    if why is not None:
        # (only when it fits at no scale: text alone bigger than the room, which on paper never
        # shrinks; then Fit picks the scale the drawing itself fits at)
        most = 1.0 / 100000
        far = box_scaled(sheet, most, project.paper_text(sheet))
        assert not truly_fits(project, sheet, (far[2] - far[0]) * most,
                              (far[3] - far[1]) * most), \
            "after Fit (%s) the drawing runs %s" % (sheet.scale_text(), why)
        return
    v = sheet.scale
    bigger = [x for _n, x in F.presets_like(sheet.scale_name) if x > v + 1e-12]
    nxt = min(bigger) if bigger else None
    if nxt is None and v < 1.0:
        n = round(1.0 / v)
        nxt = 1.0 / (n - 1) if n > 1 else None
    if nxt is None:
        return
    b = box_scaled(sheet, nxt, project.paper_text(sheet))
    assert not truly_fits(project, sheet, (b[2] - b[0]) * nxt, (b[3] - b[1]) * nxt), \
        "Fit chose %s but 1:%g fits too" % (sheet.scale_text(), 1 / nxt)
    CHECKED["fit"] += 1


def fit_objects(sheet):
    """What Fit measures on a sheet, worked out here: every object, but on a page of the bill
    of materials or the table of contents (lists drawn again by themselves, at their place on
    the paper, at any scale) the objects off its REPORT layer when there are any (0.32.3: the
    battery, seed 7201, step 165)."""
    objs = list(sheet.entities.values())
    if sheet.report in ("bom", "contents"):
        own = [e for e in objs if e.layer != "REPORT"]
        return own or objs
    return objs


def fits_in_place(project, sheet, scale):
    """At `scale` (each object as it will be there: paper-sized ones grown as Edit.sheet_scale
    grows them), where it is, is every object inside the zone frame and off the title block
    (0.01" on paper allowed)? Worked out here from each object, not by scalefit."""
    from kanzonascad.sheetframe import title_block_rect
    k0 = sheet.k()
    k = 1.0 / scale
    f = k / k0
    x0, y0, x1, y1 = (c / k0 for c in sheet.zone_frame())          # (paper inches)
    t = None
    if not sheet.reserve and sheet is not project.title_block:
        r = title_block_rect(project, sheet)
        t = None if r is None else tuple(c / k0 for c in r)
    tol = 0.01
    for e in fit_objects(sheet):
        # (by its own choice, else the sheet's: with the project's text kept its size in the
        # drawing, it stays as it is; the long battery, 0.39, seed 10213)
        c = M.paper_scaled(e, f, project.paper_text(sheet)) if abs(f - 1.0) > 1e-12 else None
        b = tuple(v / k for v in (c or e).bbox())
        if b[0] < x0 - tol or b[1] < y0 - tol or b[2] > x1 + tol or b[3] > y1 + tol:
            return False
        if t is not None and b[0] < t[2] - tol and b[2] > t[0] + tol and \
                b[1] < t[3] - tol and b[3] > t[1] + tol:
            return False
    return True


def box_beside_block(project, sheet, scale):
    """Does the drawing's whole box at `scale` (box_scaled), where it is, lie beside, above
    or below the title block (inside the zone frame, off the block)? Worked out here."""
    tol = 1e-6
    b = tuple(c * scale for c in box_scaled(sheet, scale, project.paper_text(sheet)))
    return any(b[0] >= q[0] - tol and b[1] >= q[1] - tol and b[2] <= q[2] + tol and
               b[3] <= q[3] + tol for q in free_regions(project, sheet))


def fit_as_the_app(project, sheet, fit):
    """Fit as MainWindow.fit_scale does it, at fit ((name, scale) scalefit.fit_for gave)."""
    from kanzonascad import scalefit as F
    F.apply(project, sheet, fit[0], fit[1],
            center=F.misfit_at(project, sheet, fit[1]) is not None)


def fit_checked(project, sheet, scale, do_fit):
    """do_fit() (Fit, at `scale`), checked: a drawing that already fit where it was at that
    scale (fits_in_place) isn't moved (fit_left_in_place), and after it fit_oracle. Returns
    whether it fit where it was."""
    here = fits_in_place(project, sheet, scale)
    before, f = dict(sheet.entities), (1.0 / scale) / sheet.k()
    # (a report's own table, drawn again for its page's new scale, as every page of a list
    # takes a page's changed layout: its pieces new; the sweep, 0.33, seed 7710, step 43)
    table = set(sheet.report_ids) if sheet.report else set()
    do_fit()
    if here:
        fit_left_in_place({i: e for i, e in before.items()
                           if i not in table or i in sheet.entities}, sheet, f,
                          project.paper_text(sheet))
    fit_oracle(project, sheet)
    return here


def fit_left_in_place(before, sheet, f, paper_text=True):
    """After Fit on a drawing that already fit where it is at the scale Fit chose
    (fits_in_place; before: its objects then; f: how many times the drawing units per paper
    inch grew): nothing moved, paper-sized objects only grown (the owner, Dec 2026: "Don't
    move if it fits"; up to 0.31 Fit moved a drawing at the left and top right, nothing on
    the title block, beside the block)."""
    def close(x, y):
        return abs(x - y) <= 1e-9 * max(1.0, abs(x), abs(y))
    for i, e in before.items():
        want = (M.paper_scaled(e, f, paper_text) if abs(f - 1.0) > 1e-12 else None) or e
        got = sheet.entities[i].bbox()
        assert all(close(x, y) for x, y in zip(want.bbox(), got)), \
            "Fit moved a drawing that fit where it was (%s: %s -> %s)" % (
                e.kind, [round(c, 6) for c in want.bbox()], [round(c, 6) for c in got])
    CHECKED["Fit left a drawing that fit where it was"] += 1


def box_scaled(sheet, scale, paper_text=True):
    """The drawing's box at another scale, worked out here (paper-sized pieces as
    Edit.sheet_scale makes them), not by scalefit."""
    f = (1.0 / scale) / sheet.k()
    bb = None
    for e in fit_objects(sheet):
        c = M.paper_scaled(e, f, paper_text)
        bb = G.bbox_union(bb, (c or e).bbox())
    return bb


def misfit_agrees(project, sheet):
    """The status bar's "doesn't fit" (scalefit.outside) says what the Print question's list
    (scalefit.culprits) shows, and, worked out here from each object's box and the title
    block, over the title block only when some object is on it: up to 0.31 the whole
    drawing's box was asked, and a drawing at the left and top right was said to cover the
    title block in the corner between (the owner, Nov 2026)."""
    from kanzonascad import scalefit as F
    from kanzonascad.sheetframe import title_block_rect
    why = F.outside(project, sheet)
    whys = {w for _e, w in F.culprits(project, sheet)}
    if why == "past the border" or "past the border" in whys:
        assert why == "past the border" and "past the border" in whys, \
            "the status bar says %s, the Print question %s" % (why, sorted(whys))
        return
    assert (why == "over the title block") == ("over the title block" in whys), \
        "the status bar says %s, the Print question %s" % (why, sorted(whys))
    r = None
    if not sheet.reserve and sheet is not project.title_block:
        r = title_block_rect(project, sheet)
    if r is None or not sheet.entities:
        assert why is None, "nothing on a title block, and it runs %s" % why
        return
    k, tol = sheet.k(), 0.01
    t = tuple(c / k for c in r)

    def over(b):
        b = tuple(c / k for c in b)
        return b[0] < t[2] - tol and b[2] > t[0] + tol and b[1] < t[3] - tol and \
            b[3] > t[1] + tol

    def pieces(e):
        # (an object drawn as several pieces, a detail view's frame and its title, by each)
        if isinstance(e, M.Composite):
            return [q.bbox() for q in e.parts() if q.bbox() is not None]
        return [e.bbox()]
    on = any(over(bb) for e in fit_objects(sheet) for bb in pieces(e))
    assert (why == "over the title block") == on, \
        "the status bar says %s, but %s on the title block" % (why, "something is" if on
                                                              else "nothing is")
    CHECKED["doesn't fit: agrees with what's on the title block"] += 1
    if not on and over(F.drawing_box(sheet)):
        CHECKED["doesn't fit: a drawing around the title block fits"] += 1
    if not on and any(over(e.bbox()) for e in fit_objects(sheet)):
        CHECKED["doesn't fit: an object around the title block, no piece on it, fits"] += 1


def truly_fits(project, sheet, w, h, tol=1e-6):
    """Can a drawing w x h (paper inches) sit inside the zone frame and off the title block
    (what the status bar's "doesn't fit" asks), worked out here, not by scalefit: the frame,
    or the parts of it beside, above or below a title block in a corner."""
    return any(w <= rx1 - rx0 + tol and h <= ry1 - ry0 + tol
               for rx0, ry0, rx1, ry1 in free_regions(project, sheet))


def free_regions(project, sheet):
    """The zone frame (paper inches), or the parts of it beside, above or below a title
    block in a corner: where a drawing's whole box may sit. Worked out here."""
    from kanzonascad.sheetframe import title_block_rect
    k = sheet.k()
    x0, y0, x1, y1 = (c / k for c in sheet.zone_frame())
    if not sheet.reserve and sheet is not project.title_block:
        r = title_block_rect(project, sheet)
        if r is not None:
            t = tuple(c / k for c in r)
            if t[0] < x1 and t[2] > x0 and t[1] < y1 and t[3] > y0:
                return [(x0, y0, min(x1, t[0]), y1), (max(x0, t[2]), y0, x1, y1),
                        (x0, y0, x1, min(y1, t[1])), (x0, max(y0, t[3]), x1, y1)]
    return [(x0, y0, x1, y1)]


def fit_cases(rnd, n=300):
    """Fit on n random drawings (outlines of any size and place, notes at their edges, some
    drawing-sized, on sheets of every size, turn and scale): each time the status bar says it
    fits and the next bigger scale doesn't."""
    from kanzonascad import scalefit as F
    sizes = sorted(M.SHEET_SIZES)
    done = 0
    for _i in range(n):
        p = M.Project.new()
        s = p.sheets[0]
        with p.edit("sheet") as ed:
            ed.sheet_meta(s, size=rnd.choice(sizes), rotation=rnd.choice([0, 0, 90, 270]),
                          kind=rnd.choice(["schematic", "panel"]))
            ed.sheet_scale(s, rnd.choice([1.0, 0.5, 0.25, 1 / 24]))
        x, y = rnd.uniform(-5000, 5000), rnd.uniform(-5000, 5000)
        w, h = rnd.uniform(0.5, 3000), rnd.uniform(0.5, 3000)
        with p.edit("draw") as ed:
            ed.add(s, M.Polyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True))
            for _k in range(rnd.randint(0, 4)):
                t = M.Text((rnd.choice([x - 0.1, x + w + 0.1, x + w / 2]),
                            rnd.uniform(y, y + h)), "NOTE " * rnd.randint(1, 12),
                           rnd.choice([0.08, 0.12, 0.25]) * s.k(),
                           align=rnd.choice(["left", "center", "right"]))
                if rnd.random() < 0.3:
                    t = t.copy(fixed=True)
                ed.add(s, t)
        fit = F.fit_for(p, s)
        if fit is None:
            continue
        fit_checked(p, s, fit[1], lambda: fit_as_the_app(p, s, fit))
        misfit_agrees(p, s)
        around_title_block(p, s, rnd)
        done += 1
    return done


def around_title_block(project, sheet, rnd):
    """Small pieces put anywhere in the frame but on the title block (their whole box most
    often covers it), sometimes one on it too: the status bar says it doesn't fit only then
    (misfit_agrees); Fit then leaves it where it is when it fits there at the scale it picks,
    and after it each object fits (fit_oracle). Undone after."""
    from kanzonascad import scalefit as F
    from kanzonascad.sheetframe import title_block_rect
    if sheet.reserve or sheet is project.title_block:
        return
    r = title_block_rect(project, sheet)
    if r is None:
        return
    k = sheet.k()
    x0, y0, x1, y1 = sheet.zone_frame()
    with project.edit("around the title block") as ed:
        for _i in range(rnd.randint(2, 6)):
            d = rnd.uniform(0.05, 1.0) * k
            cx, cy = rnd.uniform(x0 + d, x1 - d), rnd.uniform(y0 + d, y1 - d)
            if cx + d > r[0] and cx - d < r[2] and cy + d > r[1] and cy - d < r[3]:
                continue                            # (on the title block)
            ed.add(sheet, M.Circle((cx, cy), d))
        if rnd.random() < 0.3:
            ed.add(sheet, M.Line((r[0], r[1]), (r[0] + (r[2] - r[0]) * rnd.uniform(0.2, 1),
                                                r[1] + (r[3] - r[1]) * rnd.uniform(0.2, 1))))
    misfit_agrees(project, sheet)
    fit = F.fit_for(project, sheet)
    if fit is not None:
        steps = len(project.undo_stack)
        whole = box_beside_block(project, sheet, fit[1])
        if fit_checked(project, sheet, fit[1], lambda: fit_as_the_app(project, sheet, fit)) \
                and not whole:
            # (up to 0.31 Fit moved these: their whole box covers the title block)
            CHECKED["Fit left a drawing around the title block where it was"] += 1
        while len(project.undo_stack) > steps:
            project.undo()
    project.undo()


# ---- the view ----------------------------------------------------------------------------------
def view_rect(view):
    a = view.to_world(view.rect().topLeft())
    b = view.to_world(view.rect().bottomRight())
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))


def view_shows(view, box, tol=1e-6):
    r = view_rect(view)
    return box[0] >= r[0] - tol and box[1] >= r[1] - tol and box[2] <= r[2] + tol and \
        box[3] <= r[3] + tol


def zoom_checks(view, rnd):
    """Zoom extents shows everything drawn; a wheel step keeps the point under the cursor;
    zooming all the way out shows the whole sheet and drawing; a step out never zooms in."""
    from PySide6.QtCore import QPointF
    s = view.sheet()
    view.zoom("extents")
    if s.entities:
        bb = s.extents()
        assert view_shows(view, bb), "Zoom extents doesn't show %s" % (bb,)
        # (with something drawn on the sheet, its border and title block too: the owner,
        # 0.32.3, the title block ran off under the right panel)
        w, h = s.paper()
        if bb[0] <= w and bb[2] >= 0 and bb[1] <= h and bb[3] >= 0:
            assert view_shows(view, G.bbox_union(bb, (0.0, 0.0, w, h))), \
                "Zoom extents doesn't show the sheet %s with %s" % ((w, h), bb)
            CHECKED["zoom extents: the sheet with the drawing on it"] += 1
    pos = QPointF(rnd.uniform(0, view.width()), rnd.uniform(0, view.height()))
    before = view.to_world(pos)
    lo, hi = view.zoom_limits()
    f = rnd.choice([1.2, 1 / 1.2, 1.5, 1 / 1.5])
    old = view.scale
    view.zoom_at(f, pos)
    if lo < old * f < hi:
        after = view.to_world(pos)
        assert G.dist(before, after) < 1e-6 * max(1.0, abs(before[0]) + abs(before[1])), \
            "the wheel moved the point under the cursor: %s -> %s" % (before, after)
    if f < 1:
        assert view.scale <= old + 1e-12, "a step out zoomed in (%.4g -> %.4g)" % (old,
                                                                                    view.scale)
    for _i in range(120):
        view.zoom_at(1 / 1.2, None)
    w, h = s.paper()
    box = (0.0, 0.0, w, h)
    if s.entities:
        box = G.bbox_union(box, s.extents())
    view.center = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    assert view_shows(view, box), "zoomed all the way out, the sheet and drawing don't show " \
        "(%.4g px/in, sheet %s at %s)" % (view.scale, s.size, s.scale_text())
    view.zoom("extents")
    # (steps show the last picture moved and scaled; once they stop it is drawn sharp, at the
    # view's own zoom and place)
    view.zoom_at(1.2, None)
    view.repaint()
    view._moving_until = 0.0
    view.repaint()
    assert view._shown is not None and view._shown[1] == view.scale and \
        view._shown[2] == view.center, "not drawn sharp at the view's zoom once it stopped"
    # (the wide picture, drawn while still: a step puts each point of it where the drawing's
    # point is now)
    view._make_wide()
    if view._wide is not None:
        _k, _k0, _c0, _pm, mx, my = view._wide
        pts = [view.to_world(QPointF(rnd.uniform(0, view.width()), rnd.uniform(0, view.height())))
               for _i in range(3)]
        before = [view.to_screen(q) for q in pts]
        view.zoom_at(rnd.choice([1.2, 1 / 1.2, 1 / 1.5]), QPointF(view.width() / 3,
                                                                  view.height() / 2))
        got = view._fast_view()
        if got is not None:
            t, _used = got
            off = mx if _used is view._wide[3] else 0
            offy = my if _used is view._wide[3] else 0
            for q, b in zip(pts, before):
                m = t.map(QPointF(b.x() + off, b.y() + offy))
                n = view.to_screen(q)
                assert abs(m.x() - n.x()) < 1e-4 and abs(m.y() - n.y()) < 1e-4, \
                    "the moved picture is off by %.3f px" % max(abs(m.x() - n.x()),
                                                               abs(m.y() - n.y()))
        view._moving_until = 0.0
        view.repaint()
    CHECKED["zoom"] += 1


# ---- an AutoCAD Electrical-style drawing ---------------------------------------------------------
def ace_like_dxf(path, devices=60, far=(12000.0, 8000.0), seed=7):
    """A DXF written as AutoCAD Electrical writes a schematic: a frame block bigger than an
    ANSI sheet with title attributes, device blocks with TAG1, MFG, CAT, DESC1-3, LOC and INST
    attributes (some hidden on the block, some hidden or moved on a copy, some aligned left),
    wires as lines between them and rung numbers as text, all far from the origin; the frame on
    a layer of its own named Border (the export's frame layer is BORDER). Made by the
    battery (no one's real drawing goes in the repository)."""
    import ezdxf
    rnd = random.Random(seed)
    doc = ezdxf.new("R2013", setup=True)
    doc.header["$INSUNITS"] = 1
    ox, oy = far
    frame = doc.blocks.new("WD_TB_FRAME")
    frame.add_lwpolyline([(0, 0), (34, 0), (34, 22), (0, 22)], close=True)
    frame.add_lwpolyline([(0.5, 0.5), (33.5, 0.5), (33.5, 21.5), (0.5, 21.5)], close=True)
    frame.add_lwpolyline([(26, 0.5), (33.5, 0.5), (33.5, 3), (26, 3)], close=True)
    for i, tag in enumerate(("DWGNO", "TITLE1", "TITLE2", "DATE")):
        frame.add_attdef(tag, (26.2, 2.6 - 0.5 * i), dxfattribs={"height": 0.18})
    blk = doc.blocks.new("HCR1")
    blk.add_circle((0, 0), 0.25)
    blk.add_line((-0.6, 0), (-0.25, 0))
    blk.add_line((0.25, 0), (0.6, 0))
    tags = ("TAG1", "MFG", "CAT", "DESC1", "DESC2", "DESC3", "LOC", "INST")
    for i, tag in enumerate(tags):
        flags = 1 if tag in ("MFG", "CAT", "INST") else 0          # (hidden on the block)
        blk.add_attdef(tag, (0, 0.35 + 0.15 * i), dxfattribs={"height": 0.1, "flags": flags})
    doc.layers.add("Border", color=7)               # (the export's own frame layer, any case)
    msp = doc.modelspace()
    ref = msp.add_blockref("WD_TB_FRAME", (ox, oy), dxfattribs={"layer": "Border"})
    ref.add_auto_attribs({"DWGNO": "TEST-0001", "TITLE1": "SAMPLE", "TITLE2": "BATTERY",
                          "DATE": "2026-11-11"})
    for k in range(devices):
        x = ox + 2 + (k % 12) * 2.5
        y = oy + 20 - (k // 12) * 1.5
        r = msp.add_blockref("HCR1", (x, y), dxfattribs={"rotation": rnd.choice([0, 0, 90])})
        vals = {"TAG1": "CR%d" % (100 + k), "MFG": "AB", "CAT": "700-HA32A1",
                "DESC1": "CONTROL", "DESC2": "RELAY %d" % k, "DESC3": "", "LOC": "MCP",
                "INST": "PANEL"}
        r.add_auto_attribs(vals)
        for a in r.attribs:
            if rnd.random() < 0.15:
                a.dxf.flags = 1                                     # (hidden on this copy)
            elif rnd.random() < 0.15:
                ins = a.dxf.insert
                a.dxf.insert = (ins[0] + rnd.uniform(-0.5, 0.5), ins[1] + rnd.uniform(0.1, 0.6))
            if rnd.random() < 0.3:
                a.dxf.halign = 0                                    # (left aligned)
        msp.add_line((x - 0.6, y), (x - 1.9, y))                    # (a wire to the next)
        if k % 12 == 0:
            msp.add_text("%04d" % (100 + k // 12), dxfattribs={
                "insert": (ox + 0.8, y), "height": 0.12})
    doc.saveas(path)
    return path


# ---- Windows paths -----------------------------------------------------------------------------
def windows_paths(rnd, rounds=400):
    """The recent files list with Windows' path rules: each file once however its name is
    written (/ or \\, any case), the newest first, never longer than the limit, every entry as
    Windows writes it."""
    import ntpath
    from kanzonascad.paths import path_key, recent_list
    bases = ["C:\\Users\\me\\OneDrive - Co\\AutoCad\\BK010-FPC Test Sheet.kzcad",
             "C:\\Users\\me\\Downloads\\BK010-FPC-100-0002.dwg",
             "D:\\Jobs\\Drum Crusher.dwg", "\\\\server\\share\\panels\\MCP-1.kzcad",
             "C:\\Users\\me\\OneDrive - Co\\Chestnut Hill - General\\RO System\\New.kzcad"]

    def spelled(p):
        q = p
        if rnd.random() < 0.5 and not q.startswith("\\\\"):
            q = q.replace("\\", "/")
        if rnd.random() < 0.3:
            q = q.lower() if rnd.random() < 0.5 else q.upper()
        return q
    recent = []
    for _i in range(rounds):
        new = spelled(rnd.choice(bases))
        recent = recent_list(recent, new, 8, pathmod=ntpath)
        keys = [path_key(p, ntpath) for p in recent]
        assert len(keys) == len(set(keys)), "a file twice: %s" % recent
        assert keys[0] == path_key(new, ntpath), "the newest isn't first"
        assert len(recent) <= 8
        assert all("/" not in p for p in recent), "not written as Windows writes it: %s" % recent
    return "%d files opened and saved under mixed spellings: never listed twice" % rounds


# ---- Print -------------------------------------------------------------------------------------
def printed(path, chosen):
    """The PDF Print wrote has one page a sheet chosen."""
    import re
    with open(path, "rb") as f:
        n = len(re.findall(rb"/Type\s*/Page[^s]", f.read()))
    assert n == len(chosen), "printed %d sheet(s) on %d page(s)" % (len(chosen), n)
    CHECKED["print pages"] += 1


def print_lands(project, sheet, page_w, page_h, fit, dpi=20, box=None, turn_ok=True,
                whole=True):
    """Paint a sheet as Print does on a page_w x page_h page: its ink lies inside the sheet's
    paper as printed (worked out here: the paper turned when that makes it bigger, or for
    Actual size when its long side and the page's differ; as big as the page holds or real
    size; centered), and, fit to paper, that fills the page's width or height. box: the part
    printed (print_out.area_box: paper inches), the whole paper when None (then whole: its
    frame is printed, and fills the page fit to it); turn_ok: Orientation Automatic. Not
    skipped
    for a drawing that runs off its own paper (it prints past it, as on screen): then it is
    checked on a copy of the project with that sheet holding only what lies an inch (on
    paper) inside its edges."""
    import json
    from PySide6.QtGui import QColor, QImage, QPainter
    from kanzonascad import print_out, sheetframe
    # (its frame is printed only where the sheet shows its border: 0.18.4, border and zones
    # off, seed 61; without it the drawing alone needn't fill the page)
    whole = whole and sheetframe.shows(project, sheet, "border")
    w, h = sheet.paper_inches()
    k = sheet.k()

    def on_paper(b, m=k):
        # (an inch, on paper, inside its edges: what is drawn beside an object without being
        # one, a wire's number, can be past its box)
        return b[0] >= m and b[1] >= m and b[2] <= w * k - m and b[3] <= h * k - m
    # (the title block, drawn on every sheet, is in paper inches on the paper as laid out;
    # "Use as title block" can make one of anything, off the paper too)
    lw, lh = M.SHEET_SIZES[sheet.size]

    def tb_on_paper(b):
        return b[0] >= -1e-6 and b[1] >= -1e-6 and b[2] <= lw + 1e-6 and b[3] <= lh + 1e-6
    ext, tb_ext = sheet.extents(), project.title_block.extents()
    if (ext is not None and not on_paper(ext)) or (tb_ext is not None and
                                                   not tb_on_paper(tb_ext)):
        project = M.Project.from_dict(json.loads(json.dumps(project.to_dict())))
        sheet = project.sheet_by_id(sheet.id)
        # (on the copy, a list's page is a page of its own: its list, drawn again for what
        # is taken away here, would take it away shorter, and the page printed would be
        # gone; the sweep, 0.33, seed 7107, a crash with the painter left open)
        sheet.report = ""
        tb = project.title_block
        with project.edit("only what is on the paper") as ed:
            for e in list(sheet.entities.values()):
                if not on_paper(e.bbox()):
                    ed.remove(sheet, e.id)
            for e in list(tb.entities.values()):
                if not tb_on_paper(e.bbox()):
                    ed.remove(tb, e.id)
        CHECKED["print lands (a copy)"] += 1
    full = box is None
    if full:
        box = (0.0, 0.0, w, h)
    bw, bh = box[2] - box[0], box[3] - box[1]
    if fit:
        flat, turned = min(page_w / bw, page_h / bh), min(page_w / bh, page_h / bw)
        turn = turn_ok and turned > flat + 1e-12
        f = turned if turn else flat
    else:
        turn = turn_ok and (bw > bh) != (page_w > page_h) and abs(bw - bh) > 1e-9 and \
            abs(page_w - page_h) > 1e-9
        f = 1.0
    pw, ph = (bh * f, bw * f) if turn else (bw * f, bh * f)
    x0, y0 = (page_w - pw) / 2, (page_h - ph) / 2
    img = QImage(max(1, round(page_w * dpi)), max(1, round(page_h * dpi)), QImage.Format_RGB32)
    img.fill(QColor("white"))
    pa = QPainter(img)
    try:
        print_out.paint_sheet(pa, project, sheet, page_w, page_h, dpi, fit,
                              box=None if full else box, turn_ok=turn_ok)
    finally:
        # (a painter left open on an error: the picture destroyed while painted on, a crash
        # in place of the error, the sweep, 0.33, seed 7107)
        pa.end()
    xs, ys = [], []
    for y in range(img.height()):
        for x in range(0, img.width(), 2):
            if img.pixelColor(x, y).lightness() < 250:      # (hairlines: light gray)
                xs.append(x)
                ys.append(y)
    on_page = x0 >= -1e-9 and y0 >= -1e-9       # (the whole paper on the page: its frame shows)
    assert xs or not (whole and on_page), "nothing printed of sheet %s" % sheet.title
    if not xs:
        return None
    slack = 2
    assert min(xs) >= max(0, x0 * dpi) - slack and min(ys) >= max(0, y0 * dpi) - slack and \
        max(xs) <= (x0 + pw) * dpi + slack and max(ys) <= (y0 + ph) * dpi + slack, \
        "printed outside its paper: ink %s, paper %s on a %s page" % (
            (min(xs), min(ys), max(xs), max(ys)),
            tuple(round(c * dpi) for c in (x0, y0, x0 + pw, y0 + ph)), (page_w, page_h))
    if fit and whole:
        span = max((max(xs) - min(xs)) / dpi / page_w, (max(ys) - min(ys)) / dpi / page_h)
        assert span > 0.8, "fit to paper but printed small: %.0f%% of the page" % (span * 100)
    CHECKED["print lands"] += 1
    return True


# ---- a second window ---------------------------------------------------------------------------
def second_window(win, w2, project, listeners_before):
    """After a window opened on a project's sheet was closed: the family is back to the one
    window, and none of the closed window's listeners is left on the project."""
    assert win.family == [win], "%d windows left" % len(win.family)
    assert len(project.listeners) == listeners_before, \
        "listeners left behind: %d -> %d" % (listeners_before, len(project.listeners))
    # (a window closed is deleted once Qt gets to it, 0.41.3: gone, or at least not shown)
    assert not shiboken6.isValid(w2) or not w2.isVisible(), "the closed window is still shown"
    CHECKED["second window"] += 1


# ---- footprints and their devices --------------------------------------------------------------
def footprints_follow(project):
    """Every footprint linked to a device shows that device's tag as it is now (renumbered,
    its sheet moved, undone...). A device with no tag (TAG left out: a copy of a typed tag,
    0.30.8, or CR? when a page is full) shows none on its footprint, kept as TAG "" there
    (tags.link_attrs): no tag either way, as the other checks read it (the long battery, 0.31,
    seeds 5531 and 5533: a footprint linked to a device left CR?)."""
    from kanzonascad import tags
    index = tags.devices(project)
    for s in project.sheets:
        for e in s.inserts():
            if tags.is_footprint(e) and e.attrs.get("PARENT") in index:
                dev = index[e.attrs["PARENT"]][1]
                assert (e.attrs.get("TAG") or "") == (dev.attrs.get("TAG") or ""), \
                    "footprint shows %s, its device is %s" % (e.attrs.get("TAG"),
                                                              dev.attrs.get("TAG"))
                CHECKED["footprint follows its device"] += 1


def footprint_label_heights(project):
    """Every footprint's label sizing as the project's: its height for lines without a size of
    their own (tag_h) is Footprint label height times its drawing units per paper inch
    (label_k), whether its lines are shown or all hidden (0.26: hidden, they were left at the
    old height when it changed, and shown again took the sheet's units afresh)."""
    from kanzonascad import tags
    h = float(project.settings.get("fp_label_height", 0.08))
    for s in project.sheets:
        for e in s.inserts():
            if tags.is_footprint(e) and e.tag_h and e.label_k:
                assert abs(e.tag_h - h * e.label_k) <= 1e-9 * max(1.0, e.tag_h), \
                    "footprint %s's label %r tall, not %r x %r" % (
                        e.attrs.get("TAG"), e.tag_h, h, e.label_k)
                CHECKED["footprint label height and units agree"] += 1


def arrows_follow(project):
    """Every source arrow (and its destinations) goes by the number of the wire it sits on
    (0.18.6), worked out from the wires at its pin: unless that number is the name of other
    connectors on another wire already, or two pairs on wires of their own have the same number
    (renaming would join them)."""
    from kanzonascad import wirenums
    if not wirenums.enabled(project):
        return
    # (which wire each wire piece is part of, worked out from scratch)
    gs, _dist = wirenums.groups(project)
    group = {(sh.id, w.id): k for k, members in gs.items() for sh, w in members}
    names = {}
    on = {}
    srcs = []
    for s in project.sheets:
        for e in s.inserts():
            if e.defn is None or e.defn.wiring != "link":
                continue
            name = e.attrs.get("TAG", "").strip().upper()
            ws = [w for _n, q in e.pin_points() for w in s.query_point(q, 1e-6)
                  if getattr(w, "kind", "") == "wire" and w.touches(q, 1e-6)]
            if name:
                names.setdefault(name, []).append(e)
                on.setdefault(name, set()).update(group.get((s.id, w.id)) for w in ws)
            if e.block == wirenums.ARROWS[0]:
                # (a wire with no number at its pin counts as one of another number: an arrow
                # on the point where a tap kept apart meets its wire (tap numbers "own") sits
                # on two wires, and it goes by one of them, the first at its pin, as with two
                # numbered ones; the long battery, 0.31, seed 5551, step 2341: page 44 out of
                # two-digit counts, the arrow kept its name on the wire left without a number
                # while the tap took a count Update numbers freed, 4487)
                nums = {(w.num or "").upper() for w in ws}
                if len(nums) == 1 and name and "" not in nums:
                    srcs.append((name, nums.pop(), group.get((s.id, ws[0].id))))
    wanted = {}
    for name, num, g in srcs:
        wanted.setdefault(num, set()).add(g)
    for name, num, g in srcs:
        if num == name or len(wanted[num]) > 1 or (num in names and on.get(num) != {g}):
            continue
        raise AssertionError("source arrow %s sits on wire %s" % (name, num))
    CHECKED["source arrows follow their wire's number"] += len(srcs)


def pdf_links_right(project, path, sheets):
    """Every cross-reference in an exported PDF (pages: the sheets, in order) that names a
    place on a sheet in it is a link over that place's text, to that sheet's page, zoomed to
    what it names; one naming a sheet left out (or "?") has none; no other links (0.23.1).
    Worked out from the drawing: the places as written ("2-B3", a rung's number) read against
    every sheet's zones and rungs; the object led to is one whose own place reads the same and
    that belongs with something on the sheet linking to it (a contact and its device, two
    connectors of a name), or, on a frozen sheet out of date, the zone named itself."""
    from pypdf import PdfReader
    from kanzonascad import xrefs
    reader = PdfReader(path)
    assert len(reader.pages) == len(sheets), (len(reader.pages), len(sheets))
    page_of = {pg.indirect_reference.idnum: i for i, pg in enumerate(reader.pages)}
    places = {}                     # place as written -> [sheet index in the PDF]
    for i, s in enumerate(sheets):
        num = project.sheet_number(s)
        for r in s.row_labels():
            for c in s.col_labels():
                places.setdefault(project.zone_format.format(sheet=num, row=r, col=c),
                                  []).append(i)
        places.setdefault("%s-?" % num, []).append(i)       # (outside the zones)
        for lad in s.ladders():
            for n in lad.numbers():
                if n:
                    places.setdefault(str(n), []).append(i)

    def ref_point(e):
        return e.pos if isinstance(e, M.Insert) else e.points[0]

    def to_page(s, x, y):
        return x * s.scale * 72.0, y * s.scale * 72.0

    def belongs(e, devs, parents, names):
        if not isinstance(e, (M.Insert, M.DashBox)):
            return False
        a = e.attrs
        if a.get("DEV") and a["DEV"] in parents or a.get("PARENT") and a["PARENT"] in devs:
            return True
        d = getattr(e, "defn", None)
        return d is not None and d.wiring == "link" and \
            a.get("TAG", "").strip().upper() in names

    def wrong(j, place, where, lo, hi):
        """Why link j isn't right for the place written (over lo..hi on its page), or None."""
        r = rects[j]
        if not (r[0] <= lo[0] + 0.01 and r[1] <= lo[1] + 0.01 and
                r[2] >= hi[0] - 0.01 and r[3] >= hi[1] - 0.01):
            return "the link over %r doesn't cover it: %s, %s" % (place, r, (lo, hi))
        dest = annots[j]["/Dest"]
        to = page_of[dest[0].idnum]
        if to not in where or dest[1] != "/FitR":
            return "%r leads to page %d, not %s" % (place, to + 1, [w + 1 for w in where])
        box = [float(v) for v in dest[2:6]]
        ts = sheets[to]
        W = float(reader.pages[to].mediabox.width)
        H = float(reader.pages[to].mediabox.height)
        if abs(box[2] - box[0] - W / 3.0) > 0.01 or abs(box[3] - box[1] - H / 3.0) > 0.01:
            return "a view of %s, not a third of the page" % box

        def aimed(x, y):
            # (in the box's middle, but for the page's edge it keeps to: then on that side of
            # the middle, in the box or past the page's edge)
            px, py = to_page(ts, x, y)
            for v, a, b, edge in ((px, box[0], box[2], W), (py, box[1], box[3], H)):
                c = (a + b) / 2.0
                if abs(c - v) > 0.01 and not (v < c and abs(a) < 0.01 or
                                              v > c and abs(b - edge) < 0.01):
                    return False
            return True
        unzoned = "%s-?" % project.sheet_number(ts)
        for e in ts.entities.values():
            if not belongs(e, devs, parents, names):
                continue
            q = ref_point(e)
            eb = e.bbox()
            if (project.zone_text(ts, q[0], q[1]) or unzoned) == place and \
                    aimed((eb[0] + eb[2]) / 2.0, (eb[1] + eb[3]) / 2.0):
                return None
        if held:
            x0, y0, x1, y1 = ts.layout_zone_frame()
            # (a place outside the sheet's zones, "2-?": the middle of its frame)
            if place == unzoned and aimed(*ts.turn((x0 + x1) / 2.0, (y0 + y1) / 2.0)):
                return None
            cw, rh = (x1 - x0) / ts.cols, (y1 - y0) / ts.rows
            for ri in range(ts.rows):
                for ci in range(ts.cols):
                    x, y = ts.turn(x0 + (ci + 0.5) * cw, y1 - (ri + 0.5) * rh)
                    if project.zone_text(ts, x, y) == place and aimed(x, y):
                        return None
        return "leads to nothing named %r: %s" % (place, box)

    def named_on(ts, place):
        """Whether a sheet holds something the text names (as wrong() finds it) at place."""
        unzoned = "%s-?" % project.sheet_number(ts)
        for e in ts.entities.values():
            if belongs(e, devs, parents, names):
                q = ref_point(e)
                if (project.zone_text(ts, q[0], q[1]) or unzoned) == place:
                    return True
        return False

    n_links = 0
    for i, s in enumerate(sheets):
        page = reader.pages[i]
        annots = [a.get_object() for a in (page.get("/Annots") or [])]
        rects = [[float(v) for v in a["/Rect"]] for a in annots]
        linked = []                 # (part, text, links over it, those right for it)
        unlinked = []
        devs = {e.attrs["DEV"] for e in s.entities.values()
                if isinstance(e, (M.Insert, M.DashBox)) and e.attrs.get("DEV")}
        parents = {e.attrs["PARENT"] for e in s.entities.values()
                   if isinstance(e, (M.Insert, M.DashBox)) and e.attrs.get("PARENT")}
        names = {e.attrs.get("TAG", "").strip().upper() for e in s.inserts()
                 if e.defn is not None and e.defn.wiring == "link"}
        held = xrefs.held(project, s)
        for item in xrefs.shown(project, s):
            t = xrefs.text_item(item)
            left = -t.width() / 2.0
            k = 0
            for part in item[2].split(", "):
                place = part.rsplit(" ", 1)[-1]
                a0 = left + M.text_width(item[2][:k + len(part) - len(place)], t.height)
                a1 = left + M.text_width(item[2][:k + len(part)], t.height)
                k += len(part) + 2
                corners = [G.rotate_point((t.pos[0] + x, t.pos[1] + y), t.pos, t.angle)
                           for x, y in ((a0, 0.0), (a1, 0.0), (a1, t.height), (a0, t.height))]
                bb = G.bbox_of(corners)
                lo, hi = to_page(s, bb[0], bb[1]), to_page(s, bb[2], bb[3])
                mid = ((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0)
                over = [j for j, r in enumerate(rects)
                        if r[0] <= mid[0] <= r[2] and r[1] <= mid[1] <= r[3]]
                where = places.get(place, [])
                if not held:
                    # (only the pages holding what it names: a place as written can be on
                    # more than one sheet (rung 137 on two ladders, one numbered by hand), and
                    # the one it names may be left out of the PDF while another page has a
                    # rung of that number: the long battery, 0.25, seed 4923)
                    where = [w for w in where if named_on(sheets[w], place)]
                if not where:
                    # (no link of its own; one over it must be another text's, drawn over it
                    # or under it: looked at once the page's texts have taken theirs)
                    unlinked.append((part, item[2], over))
                    continue
                # (texts drawn over each other, contacts stacked by the steps: a link each,
                # one of those over it that is right for it, nearest first)
                near = sorted(over, key=lambda j: abs((rects[j][0] + rects[j][2]) / 2.0 -
                                                      mid[0]) +
                              abs((rects[j][1] + rects[j][3]) / 2.0 - mid[1]))
                assert near, "no link over %r of %r on sheet %s" % (
                    part, item[2], project.sheet_number(s))
                why = [wrong(j, place, where, lo, hi) for j in near]
                assert None in why, "%r on sheet %s: %s" % (item[2], project.sheet_number(s),
                                                            why[0])
                linked.append((part, item[2], len(over),
                               [j for j, w in zip(near, why) if w is None]))
        # (each its own: a link for every text that has one, no link for two. Taken one text
        # at a time, a text could take the link of a text drawn over its place and leave that
        # one none: an arrow's whole "6003B / 6-?" is its link, and two arrows a little apart
        # draw the second's text over the first's "6-?"; the short battery, 0.26, seed 5)
        owner = {}                  # link -> the text (index in linked) it is the link of

        def take(r, seen):
            for j in linked[r][3]:
                if j not in seen:
                    seen.add(j)
                    if j not in owner or take(owner[j], seen):
                        owner[j] = r
                        return True
            return False
        for r, (part, text, n_over, _right) in enumerate(linked):
            assert take(r, set()), "%d links over %r of %r on sheet %s, none its own" % (
                n_over, part, text, project.sheet_number(s))
            CHECKED["PDF cross-reference links lead to what they name"] += 1
        used = set(owner)
        for part, text, over in unlinked:
            assert all(j in used for j in over), \
                "a link over %r (%r), a place not in the PDF" % (part, text)
            CHECKED["PDF: no link of its own on a place not in it"] += 1
        extra = [rects[j] for j in range(len(rects)) if j not in used and
                 annots[j].get("/Subtype") == "/Link"]
        assert not extra, "links over no cross-reference on sheet %s: %s" % (
            project.sheet_number(s), extra)
        n_links += len(used)
    return n_links


# ---- a source arrow's wire number (0.19.11) ----------------------------------------------------
def _beside_outlet_wire(project, sheet, wire, q, want):
    """Whether wire, on an outlet's terminal at q, is a group of its own beside another wire on
    that terminal numbered want (the outlet's): with the taps kept apart (Tap numbers: suffix
    or own), a wire passing over the terminal and one ending on it aren't joined (two wires
    ending there are, and wires crossing there never), and the outlet's letter goes to one."""
    from kanzonascad import wirenums
    taps = wirenums.tap_mode(project) == "same"

    def end(w):
        return any(abs(a[0] - q[0]) <= 1e-6 and abs(a[1] - q[1]) <= 1e-6
                   for a in (w.points[0], w.points[-1]))
    for o in sheet.wires():
        if o.id == wire.id or o.num != want or not o.touches(q):
            continue
        joined = (end(o) and end(wire)) or (taps and (end(o) or end(wire)))
        if not joined:
            return True
    return False


def _joined_wires(project, sheet, wire):
    """{(sheet id, wire id)} of the wires joined to wire on its sheet or through source and
    destination arrows of one name, on any sheet: one conductor."""
    from kanzonascad import wirenums
    seen, names, todo = set(), set(), [(sheet, wire.id)]
    while todo:
        sh, wid = todo.pop()
        if (sh.id, wid) in seen:
            continue
        roots = wirenums._sheet_groups(sh)
        group = [w for w in sh.wires() if roots.get(w.id) == roots.get(wid)]
        seen |= {(sh.id, w.id) for w in group}
        for a in sh.inserts():
            if a.block in wirenums.ARROWS and a.attrs.get("TAG") and any(
                    w.touches(q) for _n, q in a.pin_points() for w in group):
                name = a.attrs["TAG"].strip()
                if name in names:
                    continue
                names.add(name)
                for sh2 in project.sheets:
                    for b in sh2.inserts():
                        if b.block in wirenums.ARROWS and (b.attrs.get("TAG") or "").strip() == \
                                name:
                            todo += [(sh2, w.id) for _n, q in b.pin_points()
                                     for w in sh2.wires() if w.touches(q)]
    return seen


def _arrow_joined_outlets(project, sheet, wire):
    """The numbers (phase and letter) of the distribution outlets' T pins on the wires joined
    to wire on its sheet or through source and destination arrows of one name, on any sheet:
    what that one conductor may be numbered."""
    from kanzonascad import wirenums
    seen = _joined_wires(project, sheet, wire)
    out = set()
    for sh in project.sheets:
        for e in sh.inserts():
            d = e.defn
            if d is None or d.wiring != "pdb" or not e.attrs.get("PARENT"):
                continue
            k = (e.attrs.get("OUTLET") or "").strip()
            if not k.isdigit() or int(k) < 1:
                continue
            for n, q in e.pin_points():
                if not n.startswith("T") or not any(
                        (sh.id, w.id) in seen and w.touches(q) for w in sh.wires()):
                    continue
                for bs in project.sheets:
                    for b in bs.inserts():
                        if b.defn is not None and b.defn.wiring == "pdb" and \
                                b.attrs.get("DEV") == e.attrs["PARENT"]:
                            q2 = dict(b.pin_points()).get("L" + n[1:])
                            out |= {w.num + wirenums.letters(int(k) - 1) for w in bs.wires()
                                    if q2 is not None and w.num and w.touches(q2)}
    return out


def own_wire_number_wrong(project, sheet, wire, split, page=None):
    """Why the number of a wire of its own (not a tap) at a source arrow is wrong, or None:
    a number of its page; but a wire on a distribution block outlet's T pin takes its block's
    phase number with the outlet's letter, wherever the block is (the manual: an outlet "on any
    sheet"; outlet 4 of page 25's PDB2501 on page 9 is 25005D: the long battery, 0.27, seed
    5022). Worked out from the drawing: the outlet's OUTLET, the wire on its block's L pin.
    split: wirenums.split (read in the project's digits). page: the page its number must
    start with (the sheet's own to start)."""
    num = wire.num
    for e in sheet.inserts():
        d = e.defn
        if d is None or d.wiring != "pdb" or not e.attrs.get("PARENT"):
            continue
        for n, q in e.pin_points():
            if not (n.startswith("T") and wire.touches(q)):
                continue
            k = (e.attrs.get("OUTLET") or "").strip()
            if not k.isdigit() or int(k) < 1:
                return None             # (an outlet not numbered yet: its wires wait for it)
            i, letter = int(k), ""
            while i:
                i, r = divmod(i - 1, 26)
                letter = chr(65 + r) + letter
            phase, feeds = set(), set()
            for bs in project.sheets:
                for b in bs.inserts():
                    if b.defn is not None and b.defn.wiring == "pdb" and \
                            b.attrs.get("DEV") == e.attrs["PARENT"]:
                        q2 = dict(b.pin_points()).get("L" + n[1:])
                        on = [w for w in bs.wires() if q2 is not None and w.touches(q2)]
                        phase |= {w.num for w in on if w.num}
                        feeds |= {(bs.id, w.id) for w in on}
            if len(phase) != 1:
                return None             # (no block, or its phase not numbered: nothing to say)
            want = phase.pop() + letter
            if num == want[:-len(letter)] and feeds & _joined_wires(project, sheet, wire):
                # (arrows join it back to its block's own phase wire: one conductor, the
                # phase's number; the long battery, 0.33, seed 6663, step 2375: outlet 2's T3
                # wire carried by source arrow 4527 to the destination on L3's wire, 4527)
                CHECKED["a source's wire joined by arrows to its block's phase: its number"] += 1
                return None
            if num != want and _beside_outlet_wire(project, sheet, wire, q, want):
                break
            if num != want and num in _arrow_joined_outlets(project, sheet, wire):
                # (arrows join it to another outlet's terminal of that phase: one conductor,
                # one number, either outlet's; the long battery, 0.31.3, seed 202611305, step
                # 2198: outlet 2's T2 wire carried by arrows to outlet 1's, 1097A)
                CHECKED["a source's wire joined by arrows to another outlet: one of theirs"] += 1
                return None
            CHECKED["a source's wire on a distribution outlet takes its phase's number"] += 1
            return None if num == want else "a source arrow's wire on outlet %s's %s took %s, " \
                "not %s" % (k, n, num, want)
        else:
            continue
        # (a second wire on the outlet's terminal, kept apart from the outlet's own: numbered
        # as a wire of its own, below)
        CHECKED["a source's wire beside an outlet's wire on its terminal: its own number"] += 1
        break
    from kanzonascad import wirenums
    got = split(num, wirenums.digits(project))
    if got is None or got[0] != (page or project.sheet_number(sheet)):
        return "a source arrow's wire on page %s took %s from a destination's page" % (
            project.sheet_number(sheet), num)
    return None


# ---- devices without a footprint (0.25) --------------------------------------------------------
def missing_footprints(project):
    """{(sheet id, entity id)} of the devices that need a footprint and have none, worked out
    here from every object of every sheet, from the rules (not missing_fp.py's code): a placed
    schematic symbol that is a device or parent with a tag prefix and isn't an off-sheet link;
    not ticked NO_FP; not in the field (its LOC, else its sheet's location: FIELD..., or, when a
    panel sheet names a location, one no panel sheet names); and no footprint on a panel sheet
    linked to it (PARENT its DEV) nor an unlinked one with its tag."""
    panels = [s for s in project.sheets if s.kind == "panel"]
    named = {s.location.strip().upper() for s in panels if s.location.strip()}
    linked, tagged = set(), set()
    for s in panels:
        for e in s.entities.values():
            if isinstance(e, M.Insert) and e.defn is not None and e.defn.kind == "footprint":
                if e.attrs.get("PARENT"):
                    linked.add(e.attrs["PARENT"])
                elif e.attrs.get("TAG", "").strip():
                    tagged.add(e.attrs["TAG"].strip().upper())
    out = set()
    for s in project.sheets:
        for e in s.entities.values():
            d = getattr(e, "defn", None)
            if not isinstance(e, M.Insert) or d is None or d.kind != "symbol":
                continue
            if d.role not in ("device", "parent") or not d.prefix or d.wiring == "link":
                continue
            # (ticked on it, else as its symbol says unless unticked on it: 0.31.1)
            if e.attrs.get("NO_FP", "1" if d.no_fp else "") == "1":
                continue
            loc = ((e.attrs.get("LOC") or "").strip() or s.location or "").strip().upper()
            if loc.startswith("FIELD") or (loc and named and loc not in named):
                continue
            if e.attrs.get("DEV") and e.attrs["DEV"] in linked:
                continue
            if e.attrs.get("TAG", "").strip().upper() in tagged:
                continue
            out.add((s.id, e.id))
    return out


def lost_part_footprints(project):
    """{(sheet id, footprint id)} of the footprints of an extra part (Add part, ADDON) whose
    device no longer has it, on any sheet, worked out here from every object: the catalog number
    neither in the device's ADDPARTS nor a catalog number of one of its contacts (not a strip's
    terminal) other than the device's own (the sweep, 0.39, seeds 11904 and 11906 to 11910)."""
    import json
    from kanzonascad import strips as strips_mod, tags as tags_mod
    devs = {e.attrs["DEV"]: e for sh in project.sheets for e in sh.inserts()
            if tags_mod.is_device(e) and e.attrs.get("DEV")}
    has = {}
    for d, dev in devs.items():
        own = ((dev.attrs.get("CAT") or "").strip() or
               (dev.defn.catalog if dev.defn is not None else "") or "").upper()
        try:
            got = json.loads(dev.attrs.get("ADDPARTS") or "[]")
        except ValueError:
            got = []
        cats = {str(r.get("cat") or "").strip().upper() for r in got
                if isinstance(r, dict)} if isinstance(got, list) else set()
        has[d] = (cats - {""}, own)
    for sh in project.sheets:
        for e in sh.inserts():
            if tags_mod.is_child(e) and not strips_mod.is_terminal(e) and \
                    e.attrs.get("PARENT") in has:
                c = ((e.attrs.get("CAT") or "").strip() or
                     (e.defn.catalog if e.defn is not None else "") or "").upper()
                cats, own = has[e.attrs["PARENT"]]
                if c and c != own:
                    cats.add(c)
    out = set()
    for sh in project.sheets:
        for e in sh.inserts():
            a = (e.attrs.get("ADDON") or "").strip().upper()
            if a and tags_mod.is_footprint(e) and e.attrs.get("PARENT") in has and \
                    a not in has[e.attrs["PARENT"]][0]:
                out.add((sh.id, e.id))
    return out


def missing_right(win, project):
    """The check's devices are those worked out here; the status bar counts them; the sheet
    shown marks each of its own (the marks on) or none (off)."""
    from kanzonascad import missing_fp
    want = missing_footprints(project)
    got = {(s.id, e.id) for s, e in missing_fp.find(project).missing}
    assert got == want, "devices without a footprint: %d listed, %d worked out (%s more, %s " \
        "fewer)" % (len(got), len(want), sorted(got - want)[:4], sorted(want - got)[:4])
    b = win.missing_fp_button
    if want:
        assert b.text() == missing_fp.describe(len(want)) and not b.isHidden(), \
            "the status bar says %r for %d" % (b.text(), len(want))
    else:
        assert b.isHidden(), "the status bar shows %r with none" % b.text()
    v = win.view()
    s = v.sheet()
    boxes = missing_fp.marks(project, s)
    from kanzonascad import dupes
    # (and the footprints there tagged as no device, Dec 8 2026: Check project's list of them
    # is checked against the drawing in tests/battery.py)
    mine = sorted([s.entities[i].bbox() for sid, i in want if sid == s.id] +
                  [e.bbox() for sh, e, _t, _w in dupes.lost_footprints(project) if sh is s] +
                  # (and an extra part's footprint its device no longer has: 0.39)
                  [s.entities[i].bbox() for sid, i in lost_part_footprints(project)
                   if sid == s.id])
    assert sorted(boxes) == (mine if missing_fp.marks_on(project) else []), \
        "%d orange marks on the sheet, %d devices without a footprint or footprints of no " \
        "device there" % (len(boxes), len(mine))
    CHECKED["devices without a footprint"] += 1


TWIN = "Battery twin"           # (a symbol and a footprint of this one name: op_same_name)


def twins_apart(project):
    """(0.25) Every copy placed as the symbol or the footprint named TWIN (its TWIN attribute
    says which, set where it was placed) still draws a block of that kind, the project's
    block of its name that kind, shown by the name both share; and the project has one block
    of each kind for it (never one in the other's place)."""
    seen = set()
    for s in project.sheets:
        for e in s.inserts():
            want = e.attrs.get("TWIN")
            if not want:
                continue
            d = project.blocks.get(e.block)
            assert d is not None and e.defn is not None, "a %s copy of %s without its block" % (
                want, TWIN)
            assert (d.kind, e.defn.kind) == (want, want), \
                "a %s copy of %s draws the %s %s (block %r): one took the other's place" % (
                    want, TWIN, d.kind, d.shown_name, e.block)
            assert e.block_name == TWIN, "%s shown as %r" % (TWIN, e.block_name)
            seen.add(want)
    for kind in seen:
        got = [n for n, b in project.blocks.items() if b.kind == kind and b.shown_name == TWIN]
        assert len(got) == 1, "the project has %d %ss named %s: %r" % (len(got), kind, TWIN,
                                                                       got)
    if len(seen) == 2:
        CHECKED["a symbol and a footprint of one name kept apart"] += 1


# ---- saved circuits (0.29) ---------------------------------------------------------------------
def _placed_at(q, at, angle, scale):
    """Where a circuit's point q lands placed at at, turned by angle, scaled by scale (worked
    out here, not by the circuit's code)."""
    a = math.radians(angle)
    x, y = q[0] * scale, q[1] * scale
    return (at[0] + x * math.cos(a) - y * math.sin(a), at[1] + x * math.sin(a) + y * math.cos(a))


def _key(name, q):
    return (name, round(q[0], 6), round(q[1], 6))


def circuit_placed(project, sheet, circuit, at, angle, scale, before):
    """What placing a saved circuit must have done, from the circuit's own data and the
    project before (before: {"ids": entity ids on the sheet, "devs": every device's hidden
    id, "links": connector names, "undo": the undo stack's length, "yes": how many Yes to
    more digits it asked}):
    - each of its symbols is on the sheet, new, where its base point says (turned, scaled);
    - every new device has a tag of this page no other device has, and a new hidden id;
    - a contact (footprint, dashed box) whose device came with it belongs to that device's
      new copy and shows its tag; one whose device stayed behind belongs to none;
    - its connectors' names are new ones, two of one name in it one name still;
    - its locked wire numbers are on the sheet, locked;
    - all of it is one step of the undo stack (each Yes to more digits it asked a step of
      its own after it: Main window's tags_full and wires_full)."""
    from kanzonascad import tags
    new = [e for e in sheet.inserts() if e.id not in before["ids"]]
    found = {}
    for e in new:
        found.setdefault(_key(e.block_name, e.pos), []).append(e)
    want = []
    for d in circuit.entities:
        if d.get("kind") == "insert":
            want.append((d, _key(M.library_block_name(d["block"], circuit.defs()[d["block"]].kind)
                                 if d["block"] in circuit.defs() else d["block"],
                                 _placed_at(d["pos"], at, angle, scale))))
    assert len(new) == len(want), "circuit of %d symbols placed %d" % (len(want), len(new))
    for _d, k in want:
        # (within a millionth of an inch: rounded to six places, one worked out a hair under
        # .5 millionths and one exactly on it rounded apart, 108.874999 and 108.875; the long
        # battery, 0.31, seed 5489, step 843)
        assert any(n == k[0] and abs(x - k[1]) <= 1.5e-6 and abs(y - k[2]) <= 1.5e-6
                   for n, x, y in found), \
            "a symbol of the circuit isn't where it goes: %s (new: %s)" % (k, sorted(found))
    page = tag_page(project, sheet)
    devices = [e for s in project.sheets for e in s.inserts() if tags.is_device(e)]
    for e in new:
        if not tags.is_device(e):
            continue
        tag = e.attrs.get("TAG", "")
        assert e.attrs.get("DEV") and e.attrs["DEV"] not in before["devs"], \
            "%s placed with an old hidden id" % tag
        if not tags.locked(e):
            # (in the project's letters: an IEC project's 81346 ones)
            pre = tags.prefix_for(project, e.defn)
            got = tags.split(tag, pre, tags.digits(project))
            assert got and got[0] == page or (not tag and page_full(project, pre, page)), \
                "%s placed on page %s" % (tag, page)
            # (none left without a tag on a full page is "twice": the sweep, 0.33, seed 7912,
            # step 2360, a circuit placed on a page with no count left)
            same = [x for x in devices if tag and x is not e and x.attrs.get("TAG") == tag]
            assert not same, "%s placed twice" % tag
    # (only symbols found alone at their spot: two of one block on one spot can't be told
    # apart)
    def one(k):
        got = [e for (n, x, y), es in found.items() if n == k[0] and abs(x - k[1]) <= 1.5e-6
               and abs(y - k[2]) <= 1.5e-6 for e in es]
        return got[0] if len(got) == 1 else None
    devs = {}
    tag_of = {}
    for d, k in want:
        if d.get("attrs", {}).get("DEV"):
            devs[d["attrs"]["DEV"]] = k
            # (by a tag it has: a contact with none isn't its, nor of a device with none, a
            # copy of one whose tag was typed, 0.30.8; circuits._relinked, the long battery,
            # seed 202611301, step 2127)
            if d["attrs"].get("TAG", "").strip():
                tag_of.setdefault(d["attrs"]["TAG"].strip().upper(), k)
    for d, k in want:
        e = one(k)
        if e is None or tags.is_device(e) or not (tags.is_child(e) or tags.is_footprint(e)):
            continue
        parent = d.get("attrs", {}).get("PARENT", "")
        tag = d.get("attrs", {}).get("TAG", "").strip().upper()
        dk = devs.get(parent) if parent else tag_of.get(tag)
        if dk is not None:
            dev = one(dk)
            if dev is None:
                continue
            assert e.attrs.get("PARENT") == dev.attrs["DEV"], \
                "%s of the circuit isn't linked to its device's copy %s" % (
                    e.block, dev.attrs.get("TAG"))
            CHECKED["circuit: contact linked to its device's copy"] += 1
        elif parent or (tag and not tags.is_footprint(e)):
            assert not e.attrs.get("PARENT"), "%s linked to a device the circuit hasn't" % (
                e.block,)
            CHECKED["circuit: contact without its device placed on its own"] += 1
    olds, news = {}, {}
    for d, k in want:
        e = one(k)
        blk = circuit.defs().get(d["block"])
        if e is None or blk is None or blk.wiring != "link":
            continue
        old = d.get("attrs", {}).get("TAG", "").strip().upper()
        nw = e.attrs.get("TAG", "").strip().upper()
        if old:
            from kanzonascad import wirenums
            if e.block == wirenums.ARROWS[0] and nw and \
                    nw == (wirenums.number_at(sheet, e) or "").strip().upper():
                # (a source arrow put on a numbered wire there: named by that wire's number,
                # as every source arrow is, 0.18.6; the long battery, 0.32, seed 6333)
                CHECKED["circuit: a source arrow on a numbered wire named by it"] += 1
                continue
            assert nw and nw not in before["links"], "connector %s placed as %s" % (old, nw)
            olds.setdefault(old, set()).add(nw)
            news.setdefault(nw, set()).add(old)
    assert all(len(v) == 1 for v in olds.values()) and all(len(v) == 1 for v in
                                                         news.values()), (olds, news)
    if olds:
        CHECKED["circuit: connectors renamed in pairs"] += 1
    locked = {d["num"] for d in circuit.entities if d.get("kind") == "wire" and
              d.get("num_lock") and d.get("num")}
    if locked and project.settings.get("wire_numbers", True):
        have = {w.num for w in sheet.wires() if w.num_lock}
        # (one run of wire carries one number: wires of the circuit joined end to end or at a
        # tee, each locked to a number of its own (a terminal or a tap's third wire between
        # them left out of the circuit when it was saved), keep one of them; the sweep, 0.41,
        # seed 14408, step 1160: 218 and 218-1 meeting, both 218 placed. Worked out from the
        # circuit's own wires)
        for run in _wire_runs([d for d in circuit.entities if d.get("kind") == "wire"]):
            nums = {d["num"] for d in run if d.get("num_lock") and d.get("num")}
            if len(nums) > 1:
                assert nums & have, "a run locked to %s placed with none of them (%s)" % (
                    sorted(nums), sorted(have))
                CHECKED["circuit: a run of several locked numbers keeps one"] += 1
                locked -= nums
        assert locked <= have, "locked wire numbers %s not kept (%s)" % (locked, have)
        CHECKED["circuit: locked wire numbers kept"] += 1
    yes = before.get("yes", 0)
    steps = [ed.name for ed in project.undo_stack[before["undo"]:]]
    assert len(steps) == 1 + yes and steps[0] == "Insert circuit %s" % circuit.name and \
        all(n.endswith((" tag counts", " wire numbers")) for n in steps[1:]), \
        "a circuit placed in %d steps (%d Yes to more digits): %s" % (len(steps), yes, steps)
    CHECKED["circuit placed"] += 1


# ---- UDTs (0.30) -------------------------------------------------------------------------------
# (worked out here from the UDT's own drawing and the NEC table values typed again below, not by
# udts.py or nec_tables.py)
# Table 430.250 (three-phase motors), a few rows: (HP, volts) -> amps
FLC_CHECK = {("5", "460"): 7.6, ("10", "460"): 14.0, ("3", "230"): 9.6, ("7-1/2", "208"): 24.2,
             ("1/2", "575"): 0.9, ("25", "460"): 34.0}
FUSE_SIZES = (1, 3, 6, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 110, 125, 150,
              175, 200, 225, 250, 300)


def next_fuse(amps):
    """The next standard fuse size at or above amps (240.6(A), typed again here)."""
    return min(s for s in FUSE_SIZES if s >= amps - 1e-9)


def _pass_through(e):
    """The pins of a symbol a current goes through: L1-T1, L2-T2, L3-T3, 1-2."""
    pins = dict(e.pin_points())
    out = []
    for n, q in pins.items():
        if n.startswith("L") and n[1:].isdigit() and ("T" + n[1:]) in pins:
            out.append((q, pins["T" + n[1:]]))
    if not out and "1" in pins and "2" in pins:
        out.append((pins["1"], pins["2"]))
    return out


def connected(sheet, box):
    """A function telling whether two points are joined by the wires and symbols in box: wires
    join at their points and where an end lands on another wire; a symbol joins each pin to
    the pin across (L1 to T1, 1 to 2)."""
    parent = {}

    def k(q):
        return (round(q[0], 5), round(q[1], 5))

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def join(a, b):
        parent[find(k(a))] = find(k(b))
    near = sheet.query(box)
    wires = [w for w in near if isinstance(w, M.Wire)]
    for w in wires:
        for a, b in zip(w.points, w.points[1:]):
            join(a, b)
    for w in wires:
        for q in (w.points[0], w.points[-1]):
            for o in wires:
                if o is not w and o.distance(q) <= 1e-6:
                    join(q, o.points[0])
    for e in near:
        if isinstance(e, M.Insert) and e.defn is not None:
            for a, b in _pass_through(e):
                join(a, b)
    return lambda a, b: find(k(a)) == find(k(b))


def _jic_name(name):
    """A built-in symbol's name with its IEC 60617 stand-in's " (IEC)" taken off."""
    return name[:-len(" (IEC)")] if name.endswith(" (IEC)") else name


def udt_motor_circuit(project, sheet, udt, inst, motor_block="Motor 3-phase"):
    """What a placed motor-circuit UDT must be, from its UDT's drawing: each member of the
    choices made where its base point puts it (none of the alternatives not chosen there),
    each phase joined from its incoming end (L1, L2, L3 at the base point, 1/2" apart) to its
    motor terminal (T1, T2, T3) and to no other phase's, and the motor's FLA and the fuses'
    rating as the NEC table gives (unless overridden). An IEC 60617 stand-in (" (IEC)", in an
    IEC project) counts as the JIC symbol it stands for."""
    at, angle, scale = inst["at"], inst["angle"], inst["scale"]
    defs = udt.defs()
    by_spot = {}
    for e in sheet.inserts():
        by_spot.setdefault(_key(e.block_name, e.pos), []).append(e)
    choices = inst["choices"]
    gone = set(inst.get("gone", ()))
    pts = []
    motor = None
    for m in udt.members:
        d = m["entity"]
        if d.get("kind") == "wire":
            pts += [_placed_at(q, at, angle, scale) for q in d["points"]]
        if d.get("kind") != "insert":
            continue
        name = M.library_block_name(d["block"], defs[d["block"]].kind)
        q = _placed_at(d["pos"], at, angle, scale)
        pts.append(q)
        here = by_spot.get(_key(name, q), [])
        slot = next((s for s in udt.slots if s["name"] == m["slot"]), None)
        chosen = slot is None or choices.get(slot["name"], slot["default"]) == m["alt"]
        if m["role"] in gone:
            continue
        if chosen:
            assert here, "%s of the UDT isn't where it goes (%s)" % (name, _key(name, q))
            if _jic_name(name) == motor_block:
                motor = here[0]
        else:
            shared = [x for x in udt.members if x is not m and x["entity"].get("kind") ==
                      "insert" and x["entity"]["block"] == d["block"] and
                      _key(name, _placed_at(x["entity"]["pos"], at, angle, scale)) ==
                      _key(name, q)]
            if not shared:
                assert not here, "%s left on the sheet for %s not chosen" % (name, m["alt"])
    CHECKED["UDT: members of the choices where they go"] += 1
    if motor is None:
        return
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    pad = 0.1 * max(scale, 1e-3)
    joined = connected(sheet, (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad))
    ends = dict(motor.pin_points())
    starts = [_placed_at((0.0, -0.5 * i), at, angle, scale) for i in range(3)]
    for i, a in enumerate(starts):
        for j in range(3):
            got = joined(a, ends["T%d" % (j + 1)])
            assert got == (i == j), "L%d %s the motor's T%d" % (
                i + 1, "doesn't reach" if i == j else "is joined to", j + 1)
    CHECKED["UDT: every phase reaches its motor terminal, none another's"] += 1
    vals = inst["values"]
    flc = FLC_CHECK.get((vals.get("HP"), vals.get("VOLTS")))
    if flc is None or vals.get("FLA") or vals.get("PHASE", "3") != "3":
        return
    ov = inst["overrides"]
    role_of = {i: r for r, i in inst["members"].items()}

    def amps(text):
        try:
            return float(text)
        except ValueError:
            return None

    def rated(e, r, attr, want, name):
        # (a rating typed over on the drawing since it was worked out (its attributes window,
        # the Properties panel) is an override, taken up as one at the next rebuild, and a
        # copy keeps it (the manual): what was worked out for it must still be the table's,
        # the drawing showing what was typed; the battery, 0.31.1, seed 563: a motor's FLA
        # typed blank by op_ratings, then the placed UDT copied)
        same = (lambda x: amps(x) == want) if attr == "FLA" else (lambda x: x == want)
        wrote = inst.get("written", {}).get(r, {})
        if attr in wrote and e.attrs.get(attr, "") != wrote[attr]:
            assert same(wrote[attr]), "%s worked out as %r, the table gives %r" % (
                attr, wrote[attr], want)
            CHECKED["UDT: a rating typed over on the drawing kept, the table's worked out"] += 1
            return
        assert same(e.attrs.get(attr, "")), (e.attrs, want)
        CHECKED[name] += 1

    for e in sheet.inserts():
        r = role_of.get(e.id)
        if r is None or ov.get(r):
            continue
        if _jic_name(e.block_name) == motor_block:
            rated(e, r, "FLA", flc, "UDT: motor FLA from the NEC table")
        elif _jic_name(e.block_name) == "Fuses 3-pole":
            pct = [x["percent"] for x in inst["ratings"] if x["role"] == r and
                   x["attr"] == "RATING"]
            if pct:
                rated(e, r, "RATING", "%dA" % next_fuse(flc * pct[0] / 100.0),
                      "UDT: fuses at the next standard size")



# ---- UDTs and the owner's answers (Nov 27 2026): strips, copies, an IEC project ------------
def _is_terminal(e):
    return isinstance(e, M.Insert) and e.defn is not None and \
        any(a.get("attr") == "TERM" for a in e.defn.attr_texts)


def _strip_devices(project, tag):
    """{hidden id: device} of the devices tagged tag (a Terminal strip, or any device its
    terminals belong to: a distribution block's, say)."""
    from kanzonascad import tags
    return {e.attrs["DEV"]: e for s in project.sheets for e in s.inserts()
            if tags.is_device(e) and e.attrs.get("DEV") and
            (e.attrs.get("TAG") or "").upper() == tag.upper()}


def strip_numbers(project, tag):
    """The numbers taken on the strip tagged tag: its drawn terminals' (those belonging to a
    device of that tag, and those of that tag belonging to no device) and the spares kept
    for it in the project's settings: a strip device's under its hidden id, or, while it has
    nothing kept there, those kept by the tag (from before it had the device); terminals of
    the tag on no device, those kept by the tag, numbered or not (an unnumbered one is enough
    for the strip to be there, its kept spares on it: seed 611, 0.31.1, TB9's spare 1 kept by
    the tag, its one terminal not numbered yet: Insert UDT rightly took 2, 3 and 4). Spares
    kept by the tag for a strip that has since got a device with its own are no longer on any
    strip (the long battery, 0.30, seed 5242: TB101's device kept spare 29, the tag still 17
    and 18 from before, which the Terminal strips window doesn't show: new terminals rightly
    took 17 and 18)."""
    from kanzonascad import tags
    devs = _strip_devices(project, tag)
    every = {e.attrs["DEV"] for s in project.sheets for e in s.inserts()
             if tags.is_device(e) and e.attrs.get("DEV")}
    out, loose = set(), False
    # (a device of the tag is a strip when it is a Terminal strip symbol, or terminals belong
    # to it: a distribution block's)
    strips = {d for d, e in devs.items() if e.defn is not None and
              e.defn.role == "parent" and e.defn.prefix == "TB"}
    for s in project.sheets:
        for e in s.inserts():
            if not _is_terminal(e):
                continue
            par, num = e.attrs.get("PARENT"), e.attrs.get("TERM")
            if par in devs:
                strips.add(par)
            elif par not in every and (e.attrs.get("TAG") or "").upper() == tag.upper():
                loose = True
            else:
                continue
            poles = block_poles(e)
            if poles:
                # (a terminal block of several poles: a number for each pole, 0.34.3)
                typed = [x.strip() for x in (e.attrs.get("TERMS") or "").split(",")]
                if num or all(typed):
                    out.update(block_pole_numbers(e, len(poles)))
            elif num:
                out.add(num)
    kept = project.settings.get("strips") or {}
    by_tag = kept.get("tag:" + tag.upper())
    held = [kept[d] if kept.get(d) is not None else by_tag for d in strips]
    if loose:
        held.append(by_tag)
    for got in held:
        out.update(str(n) for n in (got or {}).get("spares") or ())
    return out


def _udt_order(udt, on):
    """A placed UDT's members ({role: object}) in its UDT's order."""
    return [on[m["role"]] for m in udt.members if m["role"] in on]


def udt_strip(project, sheet, gid, tag, was, strip_devs=()):
    """Insert UDT with the strip tag picked ("" none yet): its terminals on that strip (its
    device's, linked to it), each taking the lowest number free there before (was), in the
    UDT's order; none: no strip, no number. The project remembers the choice. strip_devs: the
    hidden ids of the strip's devices before it was placed."""
    from kanzonascad import udts as U
    inst = sheet.udts[gid]
    terms = [e for e in _udt_order(U.type_of(sheet, inst), U.members(sheet, gid))
             if _is_terminal(e)]
    assert (project.settings.get("udt_strip") or "") == tag, "the strip picked not remembered"
    if not tag:
        assert all(not e.attrs.get("TAG") and not e.attrs.get("TERM") for e in terms), \
            "terminals put on a strip with none picked"
        CHECKED["UDT: terminals left on no strip"] += 1
        return
    want, n = [], 1
    for _e in terms:
        while str(n) in was:
            n += 1
        want.append(str(n))
        n += 1
    got = [e.attrs.get("TERM") for e in terms]
    assert got == want, "the UDT's terminals on %s numbered %s, not %s" % (tag, got, want)
    # (the strip's device followed by its id: placing the UDT can draw the bill of
    # materials again a page longer, the pages after it renumbered, the strip's tag with its
    # page; the sweep, 0.33, seed 7212, TB203 to TB303)
    devs = _strip_devices(project, tag)
    if not devs and strip_devs:
        devs = {e.attrs["DEV"]: e for s in project.sheets for e in s.inserts()
                if e.attrs.get("DEV") in strip_devs}
        now = {(e.attrs.get("TAG") or "").upper() for e in devs.values()}
        if len(now) == 1:
            tag = now.pop()
            CHECKED["UDT: the strip's tag followed its renumbered page"] += 1
    for e in terms:
        assert (e.attrs.get("TAG") or "").upper() == tag.upper(), (e.attrs, tag)
        if devs:
            assert e.attrs.get("PARENT") in devs, "not linked to the strip's device"
    if terms:
        CHECKED["UDT: terminals on the strip picked, its next numbers"] += 1


def _iec_stand_ins(lib):
    """{JIC symbol: its IEC 60617 stand-in} of the library's built-in symbols whose pins are
    the same names in the same places (worked out here from the blocks)."""
    from kanzonascad.symbols_iec import IEC_FOR

    def pins(d):
        return sorted((q["name"], round(q["pos"][0], 6), round(q["pos"][1], 6))
                      for q in d.pins)
    out = {}
    for iec, jic in IEC_FOR.items():
        a, b = lib.get("symbol", iec), lib.get("symbol", jic)
        if a is not None and b is not None and pins(a) == pins(b):
            out[jic] = iec
    return out


def udt_standard(project, sheet, gid, lib):
    """A UDT placed in a project of IEC 60617 symbols: each of its symbols that has an IEC
    stand-in with the same pins is that stand-in (in a JIC project, the other way round), and
    every device's tag is made of the project's letters."""
    from kanzonascad import tags, udts as U
    iec = project.settings.get("symbol_standard", "jic") == "iec"
    swap = _iec_stand_ins(lib)
    if not iec:
        swap = {b: a for a, b in swap.items()}
    on = U.members(sheet, gid)
    for e in on.values():
        if not isinstance(e, M.Insert):
            continue
        assert e.block_name not in swap, "%s placed in a%s project instead of %s" % (
            e.block_name, "n IEC" if iec else " JIC", swap[e.block_name])
        if tags.is_device(e) and not tags.locked(e) and e.defn.prefix:
            pre = tags.IEC_LETTERS.get(e.defn.prefix, e.defn.prefix) if iec else \
                e.defn.prefix
            if (e.defn.prefix, e.defn.role) == ("PS", "parent") and iec:
                pre = "B"
            w = tags.digits(project)
            if "TAG" not in e.attrs and len(tags.used_counts(
                    project, pre, tags.tag_page(project, sheet), skip={e.id},
                    on=sheet)) >= 10 ** w - 1:
                # (every count of its letters taken in the project's digits: left with none,
                # as numbering leaves any device then (tags.give; asked whether to switch to
                # more digits, No): the Roman pages' Q1 to Q99, seeds 9604 and 9606)
                CHECKED["UDT: a device left with no tag, every count taken"] += 1
                continue
            assert tags.split(e.attrs.get("TAG", ""), pre, tags.digits(project)), "%s tagged %s in a%s project" % (
                e.block_name, e.attrs.get("TAG"), "n IEC" if iec else " JIC")
    CHECKED["UDT: symbols and letters of the project's standard" +
            (" (IEC)" if iec else "")] += 1


def udt_snapshot(project, sheet, gid):
    """What a copy of a placed UDT is checked against: the placed UDT, its UDT, its devices'
    tags and hidden ids, its terminals' numbers, and every group id (its wires' numbers are
    taken after: a sheet's wires are numbered again in their order as it changes), and its
    members' ratings as the drawing shows them."""
    from kanzonascad import udts as U
    on = U.members(sheet, gid)
    rated = {(r["role"], r["attr"]) for r in sheet.udts[gid]["ratings"]}
    return {"inst": sheet.udts[gid], "type": sheet.udt_types[sheet.udts[gid]["type"]],
            "ratings": {(r, a): on[r].attrs.get(a, "") for r, a in rated
                        if isinstance(on.get(r), M.Insert)},
            "gids": {g for s in project.sheets for g in s.udts},
            "roles": set(on), "ids": {e.id for e in on.values()},
            "tags": {e.attrs.get("TAG") for e in on.values() if isinstance(e, M.Insert) and
                     e.attrs.get("DEV") and e.attrs.get("TAG")},
            "devs": {e.attrs["DEV"] for e in on.values() if isinstance(e, M.Insert) and
                     e.attrs.get("DEV")},
            "terms": {((e.attrs.get("PARENT") or e.attrs.get("TAG") or "").upper(),
                       e.attrs.get("TERM")) for e in on.values()
                      if _is_terminal(e) and e.attrs.get("TERM") and e.attrs.get("TAG")}}


def _joined_locked(sheet, start, taps):
    """The numbers of the locked wires on sheet joined to the wires start (them included),
    worked out from their points: two wires join where an end of one is an end of the other,
    and, a tap numbered as the wire it taps (taps), where an end of one lands on the other."""
    def same(a, b):
        return abs(a[0] - b[0]) <= 1e-6 and abs(a[1] - b[1]) <= 1e-6

    def joined(w, o):
        ends_w, ends_o = (w.points[0], w.points[-1]), (o.points[0], o.points[-1])
        if any(same(a, b) for a in ends_w for b in ends_o):
            return True
        return taps and (any(o.distance(a) <= 1e-6 for a in ends_w) or
                         any(w.distance(b) <= 1e-6 for b in ends_o))
    seen = {w.id for w in start}
    todo = list(start)
    out = set()
    while todo:
        w = todo.pop()
        if w.num_lock and w.num:
            out.add(w.num)
        x0, y0, x1, y1 = w.bbox()
        for o in sheet.query((x0 - 1e-6, y0 - 1e-6, x1 + 1e-6, y1 + 1e-6)):
            if isinstance(o, M.Wire) and o.id not in seen and joined(w, o):
                seen.add(o.id)
                todo.append(o)
    return out


def _onto_itself(sheet, to, gid, on):
    """Whether a copy of placed UDT gid of sheet, its members on ({role: object} on sheet
    to), was pasted onto the original itself, worked out from the drawing: on the same sheet,
    each of its symbols lying exactly on the original's symbol of the same role (the same
    block, place, turn and mirror). (Not from the placed UDTs' base points: the original's
    is where it was put, and a Move of all of it since leaves it there; the long battery,
    0.30, seeds 523 and 5233: the copy pasted in place onto a moved original, its wires
    joined to the original's and sharing their numbers.)"""
    from kanzonascad import udts as U
    if to is not sheet or gid not in sheet.udts:
        return False
    theirs = U.members(sheet, gid)
    syms = [(r, e) for r, e in on.items() if isinstance(e, M.Insert)]
    if not syms:
        return False
    for r, e in syms:
        o = theirs.get(r)
        if not isinstance(o, M.Insert) or o.block != e.block or \
                o.mirror != e.mirror or abs((o.angle - e.angle + 180.0) % 360.0 - 180.0) > 1e-6 or \
                math.hypot(o.pos[0] - e.pos[0], o.pos[1] - e.pos[1]) > 1e-6:
            return False
    return True


def udt_copied(project, sheet, was, to, gid, intact=False):
    """A placed UDT copied whole (was: udt_snapshot of it on sheet) is a new placed UDT gid on
    sheet to: the same UDT, choices, values, rating rules and overrides; all of its members
    that were on the sheet, new objects (intact: the one copied as its UDT draws it; else
    edited by hand, a wire of the copy may have been joined to another by the sheet's
    clean-up, kept as erased by hand); its own tags, hidden ids, wire numbers and terminal
    numbers; its contacts linked to its own devices."""
    from kanzonascad import udts as U
    a, b = was["inst"], to.udts[gid]
    for k in ("udt", "type", "choices", "values", "ratings", "overrides", "written"):
        assert b.get(k) == a.get(k), "a copied UDT's %s: %r, not %r" % (k, b.get(k), a.get(k))
    assert to.udt_types[b["type"]] == was["type"], "a copied UDT's UDT changed"
    on = U.members(to, gid)
    # (its ratings as the drawing shows them, those typed over on it too: the manual's "the
    # same ... ratings (those overridden too)"; a copy's typed values blanked would leave
    # udt_motor_circuit taking them for typed over)
    for (r, at), v in sorted(was["ratings"].items()):
        if isinstance(on.get(r), M.Insert):
            assert on[r].attrs.get(at, "") == v, "a copied UDT's %s %s: %r, not %r" % (
                U.tag_of(on[r]), at, on[r].attrs.get(at, ""), v)
            CHECKED["UDT copied: its ratings as the drawing showed them"] += 1
    udt = U.Udt.from_dict(was["type"])
    # (the members it had on the sheet: one erased by hand since it was placed isn't copied)
    left = was["roles"] - set(on)
    onto = _onto_itself(sheet, to, a["id"], on)
    if not intact or onto:
        # (pasted in place onto the original itself: its wires lie on the original's, which
        # the sheet's clean-up joins; or the original edited by hand, its wires joined when
        # copied; every symbol is still copied, and each wire not there is kept as erased by
        # hand, not put back)
        kinds = {r: udt.member(r)["entity"].get("kind") for r in left}
        assert all(k == "wire" for k in kinds.values()), \
            "a UDT copied lost its symbols %s" % sorted(
                r for r, k in kinds.items() if k != "wire")
        assert left <= set(b["gone"]) | set(b["members"]), \
            "a copied UDT's wires %s neither its members nor gone" % sorted(
                left - set(b["gone"]) - set(b["members"]))
    else:
        assert set(on) == was["roles"], \
            "a copied UDT's members: %s, not %s" % (sorted(on), sorted(was["roles"]))
    if to is sheet:
        assert not ({e.id for e in on.values()} & was["ids"]), "a copy shares an object"
    devs = {e.attrs["DEV"]: e for e in on.values() if isinstance(e, M.Insert) and
            e.attrs.get("DEV")}
    assert not (set(devs) & was["devs"]), "a copy's device kept the original's hidden id"
    new_tags = {e.attrs.get("TAG") for e in devs.values() if e.attrs.get("TAG_LOCK") != "1"}
    # (with Number tags automatically on, the original's devices are numbered again too, in
    # the sheet's order, the copy's may come first: no tag shared with the original as it is
    # now)
    had = was["tags"] if not project.settings.get("tags_auto") else {
        e.attrs.get("TAG") for e in sheet.inserts() if e.attrs.get("DEV") in was["devs"]}
    # (a device left with no tag, every count of its letters taken on its page in the
    # project's digits: the Roman pages' Q1 to Q99, its original untagged too; the sweep,
    # 0.36.10, seed 9811, step 2419)
    from kanzonascad import tags as _tags
    for e in devs.values():
        if not e.attrs.get("TAG") and e.attrs.get("TAG_LOCK") != "1":
            pre = _tags.tag_prefix(project, e)
            assert len(_tags.used_counts(project, pre, _tags.tag_page(project, to))) >= \
                10 ** _tags.digits(project) - 1, "a copy's %s left with no tag, counts free" % (
                    e.block)
            CHECKED["UDT copied: a device left with no tag, every count taken"] += 1
    shared = (new_tags & had) - {None, ""}
    assert not shared, "a copy took the original's tags %s" % shared
    # (numbered as the project numbers wires, the original's as they are now: a sheet's
    # wires are numbered again in their order, the copy's may come first; a number typed and
    # locked is copied as typed, and the wires joined to that wire share it; a copy pasted
    # onto the original itself is joined to its wires, and shares their numbers)
    from kanzonascad import wirenums
    if wirenums.enabled(project) and not onto:
        def numbers(objs):
            return {e.num for e in objs if isinstance(e, M.Wire) and e.num and not e.num_lock}
        # (the locked numbers its wires are joined to on its sheet, its own or not: a wire of
        # the original edited by hand, cut up by the clean-up when pasted, may leave its typed
        # number on a piece that is no member, still joined to the copy's wire; seed 5201)
        locked = _joined_locked(to, [e for e in on.values() if isinstance(e, M.Wire)],
                                wirenums.tap_mode(project) == "same")
        nums = numbers(on.values()) - locked
        theirs = numbers(U.members(sheet, a["id"]).values()) if a["id"] in sheet.udts else set()
        assert not (nums & theirs), "a copy has the original's wire numbers %s" % (
            sorted(nums & theirs)[:3])
    for e in on.values():
        if isinstance(e, M.Insert) and e.attrs.get("PARENT") in was["devs"]:
            raise AssertionError("a copy's contact %s left on the original's device" %
                                 e.block_name)
    terms = {((e.attrs.get("PARENT") or e.attrs.get("TAG") or "").upper(),
              e.attrs.get("TERM")) for e in on.values()
             if _is_terminal(e) and e.attrs.get("TERM") and e.attrs.get("TAG")}
    assert not (terms & was["terms"]), "a copy's terminals took the original's numbers"
    CHECKED["UDT copied: a placed UDT of its own" + (" (another sheet)" if to is not sheet
                                                     else "")] += 1


def udt_others_alone(sheet, ed, was, now, auto=False, project=None):
    """After UDT properties (edit ed) rebuilt a placed UDT of sheet, another one's members,
    was and now ({id: to_dict()} of those on the sheet before and after), are as they were,
    save for one thing the drawing asks for: a wire of it under a symbol the rebuild put down,
    two or more of the symbol's pins on it, is cut between them as any symbol placed on a
    wire cuts it (wires.break_under), its pieces beyond the pins left (the long battery, 0.30,
    seed 5222: one of its wires stretched by hand across the other's place, a fuse put on
    it), and a wire of it left without a number (its page's counts all taken) given one the
    rebuild freed, as numbering numbers any group with none. A contact of it whose device had been erased, kept with its tag, is left alone too:
    the devices the rebuild puts down never take its tag (the long battery, 0.30, seed 5252: an
    overload contact F2502 left without its overload relay; the rebuild of another put down
    fuses, given F2502, and the contact linked itself to them). With automatic tags (auto: the
    project's setting) a device of it may take another tag, the page's order of tags moved by
    the devices the rebuild put down; tags_in_order checks those. A wire's circuit is the
    project's (project: its wires joined across arrows too) when given, else its sheet's.
    Returns how many were cut."""
    put = [sheet.entities[op[2]] for op in ed.ops
           if op[0] == "ent" and op[1] == sheet.id and op[4] is not None and
           op[4].get("kind") == "insert" and op[2] in sheet.entities]
    gone = {op[2] for op in ed.ops if op[0] == "ent" and op[1] == sheet.id and op[4] is None}
    cut = 0
    # (the roots of the tap numbers this edit put down or took away: a tap's ending is its
    # place among the taps off its wire, -a, -b, -c in numbering order, so another UDT's tap
    # off the same wire can move up or down one; the long battery, 0.31, seed 5501, step
    # 1443: 2530-c became 2530-b when the rebuild took a tap off 2530 away)
    tap_end = re.compile(r"(?:-\d+|-?[a-z]+)[a-z0-9]*$")
    roots = set()
    for op in ed.ops:
        if op[0] == "ent" and op[1] == sheet.id:
            for x in (op[3], op[4]):
                if x and x.get("kind") == "wire" and x.get("num") and \
                        tap_end.search(x["num"]) and (op[3] is None or op[4] is None or
                                                      op[3].get("num") != op[4].get("num")):
                    roots.add(tap_end.sub("", x["num"]))
    # (the wire numbers this edit freed: held before it only by wires it took away or
    # renumbered; another UDT's wire left without one, its page's counts all taken and more
    # digits answered No, is numbered with one of them as numbering numbers any group with
    # none; the battery, 0.31.1, seed 609, step 161: 180-182 freed by the rebuild)
    touched = {op[2] for op in ed.ops if op[0] == "ent" and op[1] == sheet.id}
    freed = {op[3]["num"] for op in ed.ops if op[0] == "ent" and op[1] == sheet.id and
             op[3] and op[3].get("kind") == "wire" and op[3].get("num")} - \
        {w.num for w in sheet.wires() if w.id not in touched and w.num}
    # (the wires this edit renumbered, old number to new: a tap off one of them follows it;
    # the long battery, 0.32, seed 6392, step 2868: the rebuilt UDT's tap 24068-1a numbered
    # 24170, another UDT's tap off it 24068-1a1 became 24170-1)
    moved = {(op[3]["num"], op[4]["num"]) for op in ed.ops
             if op[0] == "ent" and op[1] == sheet.id and op[3] and op[4] and
             op[3].get("kind") == "wire" and op[3].get("num") and op[4].get("num") and
             op[3]["num"] != op[4]["num"]}
    groups = {}

    def parent_retagged(dev, old, new):
        """Did the edit retag device dev (by its hidden id) from old to new?"""
        return bool(dev) and old != new and any(
            op[0] == "ent" and op[3] and op[4] and op[3].get("kind") == "insert" and
            (op[4].get("attrs") or {}).get("DEV") == dev and
            (op[3].get("attrs") or {}).get("TAG") == old and
            (op[4].get("attrs") or {}).get("TAG") == new for op in ed.ops)

    def follows(old, new):
        """A tap's number old became new because the wire it is tapped off was renumbered."""
        return any(old.startswith(o) and len(old) > len(o) and new.startswith(n) and
                   len(new) > len(n) and tap_end.fullmatch(new[len(n):])
                   for o, n in moved)

    def circuit_nums(i):
        """The numbers the edit gave the wires it changed on wire i's circuit."""
        if not groups:
            from kanzonascad import wirenums
            if project is not None:
                # (across arrows: a circuit the rebuild cut in two, another UDT's wire joined
                # to the half that took a new number by an arrow pair; the long battery, 0.41,
                # seed 10862, step 2754: 57043 erased between 95 and 101, 95 and the other
                # UDT's 21 became 57065, 101 kept 57043)
                for k, members in wirenums.groups(project)[0].items():
                    groups.update({x.id: k for sh, x in members if sh is sheet})
            else:
                groups.update(wirenums._sheet_groups(sheet))
        root = groups.get(i)
        return {sheet.entities[j].num for j in touched
                if j in sheet.entities and isinstance(sheet.entities[j], M.Wire) and
                groups.get(j) == root and j != i}
    for i, d in was.items():
        if now.get(i) == d:
            continue
        if d.get("kind") == "wire" and now.get(i) is not None and not d.get("num") and \
                {k: x for k, x in now[i].items() if k != "num"} == d and \
                now[i].get("num") in freed:
            CHECKED["UDT: another's unnumbered wire given a number the rebuild freed"] += 1
            continue
        if d.get("kind") == "wire" and now.get(i) is not None and \
                {k: x for k, x in d.items() if k != "num"} == \
                {k: x for k, x in now[i].items() if k != "num"} and \
                d.get("num") and now[i].get("num") and \
                tap_end.search(d["num"]) and tap_end.search(now[i]["num"]) and \
                tap_end.sub("", d["num"]) == tap_end.sub("", now[i]["num"]) in roots:
            CHECKED["UDT: another's tap renumbered among the taps off its wire"] += 1
            continue
        if d.get("kind") == "wire" and now.get(i) is not None and \
                {k: x for k, x in d.items() if k != "num"} == \
                {k: x for k, x in now[i].items() if k != "num"} and \
                d.get("num") and now[i].get("num") and follows(d["num"], now[i]["num"]):
            CHECKED["UDT: another's tap following the wire it is off, renumbered"] += 1
            continue
        if d.get("kind") == "wire" and now.get(i) is not None and \
                {k: x for k, x in d.items() if k != "num"} == \
                {k: x for k, x in now[i].items() if k != "num"} and now[i].get("num") and \
                now[i]["num"] in circuit_nums(i):
            # (joined to wires the rebuild renumbered: one circuit, one number; the battery,
            # seed 603, step 249: another UDT's wire on the rebuilt one's circuit, 139 to
            # 136-2 with it)
            CHECKED["UDT: another's wire numbered with the circuit the rebuild renumbered"] += 1
            continue
        if d.get("kind") == "insert" and now.get(i) is not None and \
                {k: x for k, x in d.items() if k != "attrs"} == \
                {k: x for k, x in now[i].items() if k != "attrs"} and \
                {k: x for k, x in d.get("attrs", {}).items() if k != "TAG"} == \
                {k: x for k, x in now[i].get("attrs", {}).items() if k != "TAG"} and \
                parent_retagged(d.get("attrs", {}).get("PARENT"), d.get("attrs", {}).get("TAG"),
                                now[i].get("attrs", {}).get("TAG")):
            # (a terminal of it whose strip, on another sheet, this edit retagged: the strip's
            # page moved as the bill of materials grew by the parts the rebuild put down, and
            # the terminal shows its strip's tag; the long battery, 0.32.3, seed 32302, step
            # 2670: TBvii01 became TBviii01 with its strip)
            CHECKED["UDT: another's terminal following its strip, retagged with its page"] += 1
            continue
        if auto and d.get("kind") == "insert" and now.get(i) is not None and \
                {k: x for k, x in d.items() if k != "attrs"} == \
                {k: x for k, x in now[i].items() if k != "attrs"} and \
                {k: x for k, x in d.get("attrs", {}).items() if k != "TAG"} == \
                {k: x for k, x in now[i].get("attrs", {}).items() if k != "TAG"}:
            # (automatic tags: the rebuilt UDT's new fuses take their places in the page's
            # order, another's FU101 moved on to FU102; the battery, seed 9503, step 531)
            CHECKED["UDT: another's device retagged in its page's order (automatic tags)"] += 1
            continue
        assert d.get("kind") == "wire" and i not in now and i in gone, \
            "UDT properties changed another placed UDT's %s %s" % (d.get("kind"), i)
        w = M.Entity.from_dict(d)
        pins = [[q for _n, q in e.pin_points() if w.distance(q) <= 1e-6] for e in put]
        pins = [q for on in pins if len(on) >= 2 for q in on]
        assert pins, "UDT properties took away another placed UDT's wire %s: no symbol put " \
                     "on it" % i
        # (its ends beyond the symbol's pins are still wire ends: the pieces left)
        x0, y0 = min(q[0] for q in pins) - 1e-6, min(q[1] for q in pins) - 1e-6
        x1, y1 = max(q[0] for q in pins) + 1e-6, max(q[1] for q in pins) + 1e-6
        for x, y in (w.points[0], w.points[-1]):
            if x0 <= x <= x1 and y0 <= y <= y1:
                continue
            assert any(isinstance(o, M.Wire) and
                       any(math.hypot(x - p[0], y - p[1]) <= 1e-6
                           for p in (o.points[0], o.points[-1]))
                       for o in sheet.query((x - 1e-6, y - 1e-6, x + 1e-6, y + 1e-6))), \
                "another placed UDT's wire %s, cut by a symbol, lost its end %s" % (i, (x, y))
        cut += 1
    return cut


def tag_page(project, sheet):
    """The page in the tags numbering gives on sheet: its page number, or none on a page
    numbered in Roman numerals (0.36.1: CR1, CR2... across the project, the owner: "No tag
    should ever be tagged with Roman numerals"), worked out here from the page's text."""
    n = project.sheet_number(sheet)
    low = (n or "").lower()
    return "" if low and set(low) <= set("ivxlcdm") and M.roman(M.page_key(low)[1]) == low \
        else n


def page_full(project, prefix, page):
    """Every count of prefix on page is taken in the project's digits (01-99, or 001-999):
    numbering leaves a new device there with no tag (tags.give)."""
    from kanzonascad import tags
    return len(tags.used_counts(project, prefix, page)) >= 10 ** tags.digits(project) - 1


def tag_digits_right(project, sheet, only=None):
    """The tags numbering gave the devices of sheet (those of ids only, when given) are in
    the project's digits, of its page, none twice, and none of them a tag another page's
    would be (CR1100 on page 1 with two digits, page 11's count 00: what numbering gave the
    100th CR before 0.30.x). Worked out from the tags' text here, not from tags.split's
    width."""
    from kanzonascad import tags
    w, page = tags.digits(project), tag_page(project, sheet)
    roman = project.sheet_number(sheet) if not page else ""
    seen = set()
    for e in sheet.inserts():
        if not tags.is_device(e) or tags.locked(e) or not e.attrs.get("TAG") or \
                (only is not None and e.id not in only):
            continue
        pre, tag = tags.tag_prefix(project, e), e.attrs["TAG"]
        if roman:
            # (0.36.1: a page numbered in Roman numerals: the prefix and a count of at most
            # the project's digits, never the page, CRII01)
            assert not tag.upper().startswith((pre + roman).upper()), \
                "%s on page %s carries its Roman page" % (tag, roman)
            rest = tag[len(pre):]
            if not tag.startswith(pre) or not rest.isdigit():
                continue                # (imported, or a tag of the other standard's)
            assert re.fullmatch(r"[1-9]\d{0,%d}" % (w - 1), rest), \
                "%s on page %s: not a count of at most %d digits" % (tag, roman, w)
            CHECKED["tag digits: a Roman page's tags counted without the page"] += 1
            assert tag not in seen, "%s twice on page %s" % (tag, roman)
            seen.add(tag)
            continue
        if not tag.startswith(pre + page):
            continue                    # (imported, or a tag of the other standard's)
        rest = tag[len(pre + page):]
        assert re.fullmatch(r"\d{%d}" % w, rest), \
            "%s on page %s: not %d digits after its page" % (tag, page, w)
        assert tag not in seen, "%s twice on page %s" % (tag, page)
        seen.add(tag)
    CHECKED["tag digits: the tags in the project's digits, of their page"] += 1


def wire_page_full(project, page):
    """(0.31) Every count of page is taken in the project's wire digits (01-99, 001-999...),
    read from the wires' numbers here: numbering leaves a new wire there unnumbered (No said
    to more digits). A number with capital letters after the count holds that count too
    (1510C, an outlet's off 1510, typed: the long battery, 0.31.3, seed 202611309, step
    1954, page 15's last count free but for it), read as numbering reads it (wirenums.split)."""
    from kanzonascad import wirenums
    w = wirenums.digits(project)
    got = set()
    for sh in project.sheets:
        for x in sh.wires():
            parts = wirenums.split(x.num or "", w)
            if parts and parts[0] == page:
                got.add(parts[1])
    return len(got - {0}) >= 10 ** w - 1


def wire_digits_right(project):
    """(0.31) The wire numbers numbering gave (unlocked, the page and a count: digits only;
    not a tap's, an outlet's or a PLC address; a tap off a tap in tap style "a" ends in digits
    with nothing between, 14042a off 14042 and 140421 off that one's tap... worked out from the
    drawing: _digit_tap) are the page of one of their group's sheets
    and exactly the project's wire digits after it (601 with two, 6001 with three, 60001 with
    four; never 6100, page 61's, on page 6), none twice. Worked out from the numbers' text and
    the sheets' pages here, not from wirenums.split's width. Returns how many it looked at."""
    from kanzonascad import wirenums
    if not wirenums.enabled(project):
        return 0
    w = wirenums.digits(project)
    same = set(project.settings.get("same_numbers") or ())
    gs, _dist = wirenums.groups(project)
    seen, n = {}, 0
    for k, members in gs.items():
        if any(x.num_lock for _s, x in members):
            continue
        nums = {x.num for _s, x in members if x.num}
        if len(nums) != 1:
            continue
        num = nums.pop()
        if not num.isdigit() or num in same:
            continue
        pages = {project.sheet_number(sh) for sh, _x in members}
        if not any(num.startswith(pg) and len(num) == len(pg) + w for pg in pages) and \
                _digit_tap(members, num):
            CHECKED["wire digits: a tap's number of digits only, off the wire it taps"] += 1
            continue
        assert any(num.startswith(pg) and len(num) == len(pg) + w and
                   int(num[len(pg):]) >= 1 for pg in pages), \
            "wire number %s on page(s) %s: not the page and %d digits" % (
                num, ", ".join(sorted(pages)), w)
        assert num not in seen, "wire number %s on two groups" % num
        seen[num] = k
        n += 1
    if n:
        CHECKED["wire digits: numbers in the project's digits, of their page, none twice"] += 1
    return n


def _digit_tap(members, num):
    """Is num, the number of the group of members ([(sheet, wire)]), a tap's: the number m of
    a wire of another group that one of its wires taps (an end on it), or that taps it, with
    num m and digits after (tap style "a" a tap off a tap: 14042 tapped is 14042a... and a tap
    off a locked wire's tap chain 140421, the long battery, 0.31, seed 5462)? From the
    drawing: the wires touching their ends, not wirenums' own reading."""
    mine = {(sh.id, x.id) for sh, x in members}
    tol = 1e-6
    for sh, a in members:
        x0, y0, x1, y1 = a.bbox()
        for b in sh.query((x0 - tol, y0 - tol, x1 + tol, y1 + tol)):
            if getattr(b, "kind", "") != "wire" or (sh.id, b.id) in mine or not b.num:
                continue
            m = b.num
            if not (num.startswith(m) and len(num) > len(m) and num[len(m):].isdigit()):
                continue
            if any(b.touches(q, tol) for q in (a.points[0], a.points[-1])) or \
                    any(a.touches(q, tol) for q in (b.points[0], b.points[-1])):
                return True
    return False


def _dev_of(d):
    return (d.get("attrs") or {}).get("DEV") if d and d.get("kind") == "insert" else None


def leftovers_not_taken(project, ed):
    """After edit ed (the newest): a contact or panel footprint that had no device before it
    (its device erased by hand, or none yet), kept with its tag, linked itself in it only to
    a device whose tag was typed (locked) or that already had that tag: numbering (a new
    device, Renumber sheet, Update numbers, a page renumbered, a copy, a UDT's parts) never
    gives a device a leftover's tag (the long battery, 0.30, seed 5252: an overload contact
    F2502, its relay erased, linked to the next fuses, given F2502; the owner, Nov 2026: new
    devices never take a leftover contact's tag). A drawing imported keeps the tags in its
    file. Returns how many leftovers were linked again by a typed tag."""
    from kanzonascad import tags
    if ed.name.startswith("Import"):
        return 0
    moved = []
    for op in ed.ops:
        if op[0] != "ent" or not op[3] or not op[4] or op[3].get("kind") != "insert":
            continue
        a, b = op[3].get("attrs") or {}, op[4].get("attrs") or {}
        d = project.blocks.get(op[3].get("block"))
        if d is None or not (d.kind == "footprint" or (d.kind == "symbol" and
                                                       d.role == "child")):
            continue
        if a.get("TAG") and b.get("PARENT") and b.get("PARENT") != a.get("PARENT"):
            if d.kind == "footprint" and not a.get("PARENT"):
                # (a footprint of its own, placed first with a tag typed: it becomes the
                # footprint of a device once one is drawn or tagged so, numbering included, as
                # the manual says; panel page vii made page 9, its FU3 became FU903 and took
                # the M12 footprint FU903 placed first; the sweep, 0.36.10, seed 9612, step 2617)
                CHECKED["leftover contacts: a footprint placed first linked, not a leftover"] += 1
                continue
            moved.append((a, b))
    if not moved:
        return 0
    # (the hidden ids of the devices before the edit: those now, less those of what it put
    # down or changed, and those of what it erased or changed as they were; whole sheets too)
    now = set(tags.devices(project))
    before = set(now)
    by_dev = {}
    for op in ed.ops:
        if op[0] == "ent":
            before.discard(_dev_of(op[4]))
            if _dev_of(op[4]):
                by_dev[_dev_of(op[4])] = (op[3], op[4])
        elif op[0] == "sheet" and op[3]:
            before -= {_dev_of(x) for x in op[3].get("entities", ())}
    for op in ed.ops:
        if op[0] == "ent" and _dev_of(op[3]):
            before.add(_dev_of(op[3]))
        elif op[0] == "sheet" and op[2]:
            before |= {_dev_of(x) for x in op[2].get("entities", ())}
    before.discard(None)
    typed = 0
    for a, b in moved:
        if a.get("PARENT") in before or b["PARENT"] not in by_dev:
            continue                    # (moved from a device, or to one not retagged here)
        old, new = by_dev[b["PARENT"]]
        na = new.get("attrs") or {}
        oa = (old or {}).get("attrs") or {}
        if na.get("TAG_LOCK") == "1" or (old and oa.get("TAG") == na.get("TAG")):
            typed += 1
            CHECKED["leftover contacts: one linked again by a tag typed on a device"] += 1
            continue
        raise AssertionError("a leftover contact %s (no device) linked itself to a device "
                             "numbering gave its tag: %r" % (a.get("TAG"), na.get("TAG")))
    CHECKED["leftover contacts: none linked by numbering"] += 1
    return typed


# ---- contact pin numbers (0.28): worked out here from the attributes, not pinnumbers.py -------
_SECOND = {"NC": "12", "NO": "34", "NCTO": "56", "NCTC": "56", "NOTC": "78", "NOTO": "78"}


def _contact(e):
    """Whether a placed symbol is a contact numbered on its device: a contact kind, two pins
    named with digits, not a strip's terminal."""
    d = getattr(e, "defn", None)
    return isinstance(e, M.Insert) and d is not None and d.kind == "symbol" and \
        d.contact in _SECOND and len(d.pins) == 2 and \
        all(p["name"].isdigit() for p in d.pins) and \
        not any(a["attr"] in ("TERM", "OUTLET") for a in d.attr_texts) and \
        not (d.wiring == "pdb" and d.role == "child")


def _contact_device(e):
    return (e.attrs.get("PARENT") if e.defn.role == "child" else
            e.attrs.get("DEV") if e.defn.prefix else None) or None


def _shown_numbers(e):
    return [e.attrs.get("TERM%02d" % (i + 1)) or p["name"] for i, p in enumerate(e.defn.pins)]


def contact_numbers_apart(project):
    """(0.28) No pin number twice among the contacts of one device (those with numbers of their
    own: TERM01 and TERM02; a contact of before 0.28 shows its block's 1 and 2)."""
    by = collections.defaultdict(list)
    for s in project.sheets:
        for e in s.inserts():
            if _contact(e) and e.attrs.get("TERM01") and e.attrs.get("TERM02"):
                dev = _contact_device(e)
                if dev:
                    by[dev].append((s, e))
    for dev, items in by.items():
        seen = {}
        for s, e in items:
            for n in _shown_numbers(e):
                assert n not in seen, "pin number %s twice on device %s: %s and %s" % (
                    n, (e.attrs.get("TAG") or "?"), seen[n], (s.id, e.id, e.block))
                seen[n] = (s.id, e.id, e.block)
        if len(items) > 1:
            CHECKED["contact pin numbers apart on a device"] += 1


def contact_numbers_placed(project, e):
    """(0.28) A contact just placed holds the numbers the rule gives (the owner, Nov 27 2026:
    the first NO 13-14, the first NC 21-22, else the lowest sequence free on its device; NC
    1-2, NO 3-4, timed 5-6 and 7-8; an overload's 95-96 and 97-98 while free), from the other
    contacts of its device across the project."""
    if not _contact(e):
        return
    dev = _contact_device(e)
    used = set()
    for s in project.sheets:
        for o in s.inserts():
            if o is not e and dev and _contact(o) and _contact_device(o) == dev:
                used.update(_shown_numbers(o))
    kind = e.defn.contact
    lo, hi = _SECOND[kind]
    want = None
    if (e.defn.prefix or "").upper() == "OL":
        pair = ("95", "96") if kind.startswith("NC") else ("97", "98")
        if not used & set(pair):
            want = list(pair)
    if want is None:
        seqs = {int(n[:-1]) for n in used if len(n) >= 2 and n.isdigit()}
        seq = {"NO": 1, "NC": 2}.get(kind)
        if seq is None or seq in seqs:
            seq = min(k for k in range(1, len(seqs) + 2) if k not in seqs)
        want = ["%d%s" % (seq, lo), "%d%s" % (seq, hi)]
    got = [e.attrs.get("TERM01"), e.attrs.get("TERM02")]
    assert got == want, "%s placed on %s numbered %s, not %s (its device's others: %s)" % (
        e.block, e.attrs.get("TAG") or "its own", got, want, sorted(used))
    CHECKED["contact numbered as placed"] += 1


TOL = 1e-6


def _has_term(e):
    d = getattr(e, "defn", None)
    return isinstance(e, M.Insert) and d is not None and d.kind == "symbol" and \
        any(a.get("attr") == "TERM" for a in d.attr_texts)


def _wire_group(wires, start):
    """The wires joined to start (one's end on another), worked out wire by wire."""
    out = {w.id for w in start}
    todo = list(start)
    while todo:
        w = todo.pop()
        for o in wires:
            if o.id in out:
                continue
            if any(o.touches(q, TOL) for q in (w.points[0], w.points[-1])) or \
                    any(w.touches(q, TOL) for q in (o.points[0], o.points[-1])):
                out.add(o.id)
                todo.append(o)
    return out


def _no_strip(project, e):
    """What a terminal or strip e with no tag yet is called, from the project's standard and
    the letters table (not the block's tag_letter): its prefix and "?" (TB?), the prefix's
    IEC 81346-2 letter in a project of IEC 60617 symbols (X?); TB? with no prefix."""
    from kanzonascad import tags
    pre = e.defn.prefix if e.defn is not None else ""
    if not pre:
        return "TB?"
    if project.settings.get("symbol_standard", "jic") == "iec":
        pre = tags.IEC_LETTERS.get(pre, pre)
    return pre + "?"


def placeholders_follow(project):
    """(0.30.1) A terminal on no strip yet is called by the project's letter in every report:
    in a project of IEC 60617 symbols the wiring list, the pull list, the terminal list, the
    terminal plan and the device wiring list never say TB? (X?), and in a JIC one never X?
    (unless a terminal of a block of the user's own is called that)."""
    from kanzonascad import panelwiring, pull, reports, strips
    loose = [(s, e) for s in project.sheets for e in s.inserts()
             if _has_term(e) and not (e.attrs.get("TAG") or "").strip()]
    if not loose:
        return
    want = {_no_strip(project, e) for _s, e in loose}
    bad = ({"TB?", "X?"} - want)
    tables = {"wiring list": reports.wire_rows(project),
              "terminal list": reports.terminal_rows(project),
              "pull list": pull.table(project)[1],
              "terminal plan": strips.plan_rows(project),
              "device wiring list": panelwiring.rows(project)}
    for name, rows in tables.items():
        for row in rows:
            for cell in row:
                if not isinstance(cell, str):
                    continue
                for b in bad:
                    assert not re.search(r"(^|[^A-Za-z0-9])%s" % re.escape(b), cell), \
                        "the %s says %s (want %s): %r" % (name, b, sorted(want), row)
    CHECKED["placeholders follow the standard"] += 1


def strips_right(project):
    """(0.27) The terminal strips as the terminals on the drawing say, worked out here from
    every terminal and wire (not strips.py's nets or wirenums' groups): every terminal is in
    exactly one strip, the one of its strip device's tag (else its own); a strip's numbers are
    each on one row; a strip with nothing kept is in number order; each terminal's wire numbers
    (both sides) are those of the wires on its pins, and what its wires land on on its own
    sheet (both sides) the pins of the symbols those wires reach there (off-sheet connectors
    and arrows not landings); its internal and external sides are two of its pins. A terminal
    block of several poles ("Terminal 3 phase w PE") is a row per pole, each its pole's number
    and its pole's two pins (the owner, Dec 6 2026: the terminal plan showed it as one row of
    the block's first and last pins)."""
    from kanzonascad import strips, wirenums
    found = strips.find(project)
    seen = collections.Counter()
    by_place = {}
    devs = {}
    for s in project.sheets:
        for e in s.inserts():
            d = e.defn
            if d is not None and d.kind == "symbol" and d.role in ("device", "parent") and \
                    d.prefix and e.attrs.get("DEV"):
                devs[e.attrs["DEV"]] = e
    kept = project.settings.get("strips") or {}
    for st in found:
        nums = [r.num for r in st.rows if r.num]
        assert len(nums) == len(set(nums)), "strip %s has a number twice: %r" % (st.tag, nums)
        if st.key not in kept and "tag:" + st.tag.upper() not in kept:
            assert nums == sorted(nums, key=strips.natural_order), \
                "strip %s out of number order with nothing kept: %r" % (st.tag, nums)
            CHECKED["terminal strip in number order"] += 1
        for r in st.rows:
            assert r.spare == (not r.places), "terminal %s-%s: spare %r, drawn %d times" % (
                st.tag, r.num, r.spare, len(r.places))
            for s, e in r.places:
                seen[(s.id, e.id)] += 1
                by_place.setdefault((s.id, e.id), []).append((st, r))
    numbered = wirenums.enabled(project)
    for s in project.sheets:
        terms = [e for e in s.inserts() if _has_term(e)]
        if not terms:
            continue
        wires = list(s.wires())
        many = len(wires) > 1500 or any(w.own_num for w in wires)
        for e in terms:
            poles = block_poles(e)
            want_rows = len(poles) or 1
            assert seen[(s.id, e.id)] == want_rows, \
                "terminal %s on sheet %s in %d strips' rows, not %d" % (
                    e.id, s.id, seen[(s.id, e.id)], want_rows)
            if poles:
                # (a row per pole, in the block's pole order, each numbered as the block says:
                # its TERMS, else counting on from its TERM, else 1, 2, 3...)
                nums = block_pole_numbers(e, len(poles))
                got = sorted((r.poles.get(e.id), r.num) for _st, r in by_place[(s.id, e.id)])
                assert got == list(enumerate(nums)), \
                    "terminal block %s's poles on the strip %r, numbered %r" % (e.id, got, nums)
                CHECKED["terminal block of several poles: a row per pole"] += 1
            for st, r in by_place[(s.id, e.id)]:
                _strip_row_right(project, s, e, st, r, poles, devs, wires, many, numbered)


def block_pole_numbers(e, n):
    """The numbers of a terminal block's n poles, as its attributes say: its TERMS ("5,6,7,8"),
    else counting on from its TERM, else 1, 2, 3..."""
    typed = [t.strip() for t in (e.attrs.get("TERMS") or "").split(",")]
    term = (e.attrs.get("TERM") or "").strip()
    if len(typed) == n and all(typed):
        return typed
    return [str((int(term) if term.isdigit() else 1) + i) for i in range(n)]


def block_poles(e):
    """[(left pin, right pin)] of a terminal block of several poles, worked out here from its
    pins (two columns, a pole a row, in the order of the block's pins; a row of one pin on its
    nearer side), else [] (a terminal of one or two pins, or no terminal: a breaker's L1-T1)."""
    if e.defn is None or not _has_term(e):
        return []
    pins = [(pp["name"], pp["pos"]) for pp in (e.defn.pins or ())]
    if len(pins) <= 2:
        return []
    xs = sorted({round(q[0], 4) for _n, q in pins})
    ys = {round(q[1], 4) for _n, q in pins}
    if len(xs) > len(ys):
        return []               # (in two rows, a pole a column: not the battery's block)
    mid = (xs[0] + xs[-1]) / 2.0
    rows = {}
    for i, (n, q) in enumerate(pins):
        rows.setdefault(round(q[1], 4), []).append((q[0], i, n))
    out = []
    for k in sorted(rows, key=lambda k: min(i for _x, i, _n in rows[k])):
        got = sorted(rows[k])
        if len(got) == 1:
            out.append((got[0][2], None) if got[0][0] <= mid else (None, got[0][2]))
        else:
            out.append((got[0][2], got[-1][2]))
    return out if len(out) > 1 else []


def _arrow_reach(sheet, ins, wires=None):
    """The symbols (not connectors or arrows) the wire on a connector's or arrow's pin reaches
    on its sheet, worked out wire by wire: {id}."""
    wires = list(sheet.wires()) if wires is None else wires
    q = ins.pin_points()[0][1]
    group = _wire_group(wires, [w for w in wires if w.touches(q, TOL)])
    ws = [w for w in wires if w.id in group]
    out = set()
    for x in sheet.inserts():
        d = x.defn
        if d is None or d.kind != "symbol" or not d.pins or d.wiring == "link":
            continue
        if any(w.touches(xq, TOL) for _pn, xq in x.pin_points() for w in ws):
            out.add(x.id)
    return out


def _branch_past_arrows(project, s, e, r, wires, at, j):
    """A terminal on a junction whose branch ends on a named destination or source arrow (or
    off-sheet connector): its branch side lands on what the wire reaches past each other one
    of that name (the owner's TB902-2, Dec 8 2026: its branch to a destination arrow from
    ETH101's page listed as landing nowhere). The branch is the wire at the junction whose
    number is on that side alone; its wires are followed up to the junction, not through it."""
    for w in at:
        if not w.num or w.num not in r.outside.wires or \
                (r.inside is not None and w.num in r.inside.wires):
            continue
        # (its own wires, those of its number: a wire it ends on the middle of, numbered
        # otherwise, is one it taps, kept apart as a branch's group is everywhere, a
        # branch's device and not the tapped wire's; the sweep, 0.36, seed 9104, step 2174:
        # 1333-2a, trimmed onto 1333-1 going to an arrow, its terminal's branch read as
        # landing past that arrow)
        rest = [o for o in wires if (o is w or not o.touches(j, TOL)) and o.num == w.num]
        group = _wire_group(rest, [w])
        ws = [o for o in rest if o.id in group]
        names = set()
        for x in s.inserts():
            if x.defn is not None and x.defn.wiring == "link" and \
                    (x.attrs.get("TAG") or "").strip() and \
                    any(o.touches(x.pin_points()[0][1], TOL) for o in ws):
                names.add(x.attrs["TAG"].strip().upper())
        if not names:
            continue
        want = set()
        for s2 in project.sheets:
            w2 = None
            for b in s2.inserts():
                if b.defn is None or b.defn.wiring != "link" or not b.defn.pins or \
                        (b.attrs.get("TAG") or "").strip().upper() not in names:
                    continue
                if s2 is s and any(o.touches(b.pin_points()[0][1], TOL) for o in ws):
                    continue                    # (the branch's own arrow)
                w2 = list(s2.wires()) if w2 is None else w2
                want |= {(s2.id, i) for i in _arrow_reach(s2, b, w2)
                         if not (s2 is s and i == e.id)}
        got = {(sh.id, x.id) for sh, x, _pn in r.outside.to}
        assert want <= got, "terminal %s on a junction: its branch %s past arrow %s reaches " \
            "%s, its side lands on %s" % (r.num, w.num, sorted(names), sorted(want - got),
                                         sorted(got))
        CHECKED["a terminal's branch through an arrow: what it reaches past it"] += 1


def _strip_row_right(project, s, e, st, r, poles, devs, wires, many, numbered):
    """strips_right for terminal e's row r on strip st (a pole of a terminal block of several,
    poles block_poles(e): its own pins alone)."""
    par = devs.get(e.attrs.get("PARENT") or "")
    # (with no tag yet, the terminal's own letters and "?", as the drawing shows it, whatever
    # its device: one linked to a disconnect with no tag is TB?, not DS?, the battery, seed
    # 10801)
    want = ((par if par is not None else e).attrs.get("TAG") or "").strip() or \
        _no_strip(project, e)
    assert st.tag == want, "terminal %s on strip %s, not %s" % (e.id, st.tag, want)
    pins = dict(e.pin_points())
    if poles:
        # (a pole's row: its pole's pins alone)
        pole = poles[r.poles[e.id]]
        pins = {n: q for n, q in pins.items() if n in pole}
    else:
        assert r.num == (e.attrs.get("TERM") or "").strip(), (r.num, e.attrs.get("TERM"))
    mine = [x for x in (r.inside, r.outside) if x is not None]
    # (a row drawn in more places than one, a number typed twice: its sides from any of them,
    # a pole's own pins for a pole of a terminal block of several)
    names = set()
    for _s2, x in r.places:
        got = set(dict(x.pin_points()))
        if x.id in r.poles:
            xp = block_poles(x)
            if r.poles[x.id] < len(xp):
                got &= set(xp[r.poles[x.id]])
        names |= got
    assert all(x.pin in names for x in mine) and len({x.pin for x in mine}) == len(mine), \
        "terminal %s-%s's sides %r" % (st.tag, r.num, [x.pin for x in mine])
    if many or len(r.places) != 1:
        return
    j = _junction_under(wires, pins) if not poles else None
    if j is not None:
        # (the owner, Dec 1 2026: a terminal centered on a junction, every wire there
        # landing on it; its sides between them reach all their group reaches)
        at = [w for w in wires if w.touches(j, TOL)]
        want_nums = {w.num or "?" for w in at} if numbered else set()
        got_nums = {n for x in mine for n in x.wires}
        assert got_nums == want_nums, "terminal %s-%s on a junction: wires %r, there %r" \
            % (st.tag, r.num, sorted(got_nums), sorted(want_nums))
        group = _wire_group(wires, at)
        ws = [w for w in wires if w.id in group]
        lands, linked, on_junction = set(), False, set()
        for x in s.inserts():
            d = x.defn
            if x.id == e.id or d is None or d.kind != "symbol" or not d.pins:
                continue
            xj = _junction_under(wires, dict(x.pin_points())) if _has_term(x) else None
            if xj is not None:
                on_junction.add(x.id)
            for pn, xq in x.pin_points():
                if any(w.touches(xj or xq, TOL) for w in ws):
                    if d.wiring == "link":
                        linked = True
                    else:
                        lands.add((x.id, pn))
        if linked and numbered and r.outside is not None:
            _branch_past_arrows(project, s, e, r, wires, at, j)
        got = {(x.id, pn) for side in mine for sh, x, pn in side.to if sh is s}
        assert linked or got <= lands, \
            "terminal %s-%s on a junction lands on %s, its wires reach %s" % (
                st.tag, r.num, sorted(got), sorted(lands))
        run = {(x.id, pn) for sh, x, pn in (r.inside.to if r.inside else ()) if sh is s}
        # (another terminal on a junction of these wires is reached on whichever of its
        # sides its run and branch put them, which isn't worked out here: by the
        # terminal; the sweep, 0.33, seed 7606: TB18-2 on a corner of the wire TB18-1's
        # run is, no wire straight through it, all its wires on its pin 2)
        def by_term(pairs):
            return {(i, "" if i in on_junction else pn) for i, pn in pairs}
        if not linked and run != lands and by_term(run) == by_term(lands):
            CHECKED["terminal on a junction reaches another on a junction"] += 1
            run = lands
        if not linked and not run and not _straight_through(at, j):
            # (no two ways out opposite each other, a corner with a wire ending on it:
            # no run to land on its first side, every wire on its branch side; the
            # sweep, 0.33, seed 7606, step 2674: TB18-2 on a corner of a wire)
            run = {(x.id, pn) for sh, x, pn in (r.outside.to if r.outside else ())
                   if sh is s}
            if by_term(run) == by_term(lands):
                run = lands
            CHECKED["terminal on a junction with no run: its branch"] += 1
        assert linked or run == lands, \
            "terminal %s-%s on a junction: its run reaches %s, the wires %s" % (
                st.tag, r.num, sorted(run), sorted(lands))
        CHECKED["terminal on a junction: its wires and landings"] += 1
        return
    on = [w for q in pins.values() for w in wires if w.touches(q, TOL)]
    want_nums = {w.num or "?" for w in on} if numbered else set()
    got_nums = {n for x in mine for n in x.wires}
    assert got_nums == want_nums, "terminal %s-%s: wires %r, on its pins %r" % (
        st.tag, r.num, sorted(got_nums), sorted(want_nums))
    lands, linked = set(), False
    for name, q in pins.items():
        group = _wire_group(wires, [w for w in wires if w.touches(q, TOL)])
        ws = [w for w in wires if w.id in group]
        for x in s.inserts():
            d = x.defn
            if d is None or d.kind != "symbol" or not d.pins:
                continue
            # (a terminal on a junction: landed by the wires there, the run on its
            # first pin as drawn, the branch on the other)
            xj = _junction_under(wires, dict(x.pin_points())) if _has_term(x) else None
            sides = _junction_pins(wires, x, xj, ws) if xj is not None else None
            for pn, xq in x.pin_points():
                if (x.id, pn) == (e.id, name) or not any(w.touches(xj or xq, TOL)
                                                         for w in ws):
                    continue
                if sides is not None and pn not in sides:
                    continue
                if d.wiring == "link":
                    linked = True       # (on through a connector: maybe back here)
                else:
                    lands.add((x.id, pn))
    if linked:
        return
    got = {(x.id, pn) for side in mine for sh, x, pn in side.to if sh is s}
    assert got == lands, "terminal %s-%s lands on %s, its wires reach %s" % (
        st.tag, r.num, sorted(got), sorted(lands))
    CHECKED["terminal's wires and landings"] += 1


def _union_groups(wires):
    """{wire id: root} of a sheet's wires joined where one's end lies on another (its end or
    its middle), worked out pair by pair here (not wirenums' groups)."""
    up = {w.id: w.id for w in wires}

    def find(k):
        while up[k] != k:
            up[k] = up[up[k]]
            k = up[k]
        return k
    for i, a in enumerate(wires):
        ea = (a.points[0], a.points[-1])
        for b in wires[i + 1:]:
            if any(b.touches(q, TOL) for q in ea) or \
                    any(a.touches(q, TOL) for q in (b.points[0], b.points[-1])):
                ra, rb = find(a.id), find(b.id)
                if ra != rb:
                    up[rb] = ra
    return {k: find(k) for k in up}


def _hole_rows(project):
    """(group, row) once for each place a jumpered group's row is drawn: every row of a
    terminal block of several poles, each pole a row of its own (holes.by_terminal keeps one
    row per symbol: the sweep, 0.36, seed 9101: pole 11 of a block jumpered on its row 11 read
    as not jumpered, its footprint's hole labels taken for strays)."""
    from kanzonascad import holes
    return [(g, r) for g in holes.cached(project) for r in g.rows for _place in r.places]


def label_h(project, sheet, key, default):
    """A wire label's height in the drawing on a sheet (0.38.1, the owner, Dec 15 2026: wire
    number, gauge and terminal wire label heights "Overridable on each sheet", and wire labels
    shrinking with the blocks on a sheet whose text keeps its size in the drawing): the sheet's
    own height on paper, else the project's, times the drawing inches per paper inch its text
    was sized at (its scale's, or the scale it had when its text stopped following it)."""
    own = getattr(sheet, key, None) if key else None
    paper = float(own) if own else float(project.settings.get(key, default) or default)
    return paper * (sheet.text_scale_k or sheet.k())


def panel_wiring_right(project):
    """(0.28) The device wiring list and the terminal wire labels as the drawing says, worked
    out here from every wire and pin (not strips.py's nets or wirenums' groups): wires joined
    end to end or end on a middle on a sheet, joined across sheets at off-sheet connectors and
    arrows of one name; each pin of each device (its symbol and those linked to it) and of
    each strip's terminal (every place it is drawn) is a row for each wire group on it, with
    those wires' numbers and the other pins the group lands on (with their location when it
    isn't the device's), and a pin with no wire one empty row; and on a panel sheet showing
    them, each terminal of a device's footprint (its pins, named as the device's) carries a
    label for each of those groups, "number → landings", read across or upward, just off its
    pin. A group with a wire numbered on its own (its taps kept apart) is left out."""
    from kanzonascad import panelwiring, pull, reports, strips, wirenums
    numbered = wirenums.enabled(project)
    sheets = list(project.sheets)
    groups, unsure = {}, set()
    for s in sheets:
        ws = list(s.wires())
        if len(ws) > 600:
            for w in ws:
                groups[(s.id, w.id)] = (s.id, "big")
            unsure.add((s.id, "big"))
            continue
        got = _union_groups(ws)
        for w in ws:
            groups[(s.id, w.id)] = (s.id, got[w.id])
            if w.own_num:
                unsure.add((s.id, got[w.id]))
    # (across sheets: the groups on connectors of one name are one net)
    net = {}

    def find(k):
        while net.get(k, k) != k:
            k = net[k]
        return k

    def on_pin(s, q):
        return [w for w in s.wires() if w.touches(q, TOL)]
    first = {}
    for s in sheets:
        for e in s.inserts():
            d = e.defn
            if d is None or d.wiring != "link":
                continue
            name = (e.attrs.get("TAG") or "").strip().upper()
            if not name:
                continue
            for _n, q in e.pin_points():
                for w in on_pin(s, q):
                    g = groups[(s.id, w.id)]
                    if name not in first:
                        first[name] = g
                    a, b = find(first[name]), find(g)
                    if a != b:
                        net[b] = a
    bad = {find(g) for g in unsure}
    # (strips' terminals centered on a junction: every wire there lands on both their sides,
    # the owner, Dec 1 2026)
    jt = {}
    for s in sheets:
        sw = None
        for e in s.inserts():
            if _has_term(e) and len(e.defn.pins) == 2:
                sw = list(s.wires()) if sw is None else sw
                j = _junction_under(sw, dict(e.pin_points()))
                if j is not None:
                    jt[(s.id, e.id)] = j
    # (every pin wires land on, by net)
    lands = collections.defaultdict(list)
    devs, strip_tags, dev_tags = {}, {}, {}
    for s in sheets:
        for e in s.inserts():
            d = e.defn
            if d is None or d.kind != "symbol":
                continue
            if d.role in ("device", "parent") and d.prefix and e.attrs.get("DEV"):
                devs[e.attrs["DEV"]] = (s, e)
            # (an arrow to or from outside the project is where its wire lands, "to CABINET B"
            # / "from PLANT POWER": its typed EXT, the owner, Dec 8 2026)
            if not d.pins or d.wiring == "link" and not (
                    e.block in ("Source arrow", "Destination arrow")
                    and (e.attrs.get("EXT") or "").strip()):
                continue
            if (s.id, e.id) in jt:
                for g in {find(groups[(s.id, w.id)]) for w in on_pin(s, jt[(s.id, e.id)])}:
                    lands[g].extend((s, e, name) for name, _q in e.pin_points())
                continue
            for name, q in e.pin_points():
                for g in {find(groups[(s.id, w.id)]) for w in on_pin(s, q)}:
                    lands[g].append((s, e, name))
    for dev, (s, e) in devs.items():
        t = (e.attrs.get("TAG") or "").strip().upper()
        if t:
            (strip_tags if e.defn.prefix == "TB" and e.defn.role == "parent"
             else dev_tags).setdefault(t, dev)
    # (the units: devices with their linked symbols, terminals of strips)
    units = {}
    for i, s in enumerate(sheets):
        for e in s.inserts():
            d = e.defn
            if d is None or d.kind != "symbol" or d.wiring == "link":
                continue
            tag = (e.attrs.get("TAG") or "").strip()
            par = e.attrs.get("PARENT") or ""
            main = False
            if _has_term(e):
                num = (e.attrs.get("TERM") or "").strip()
                strip = par if par in devs else "tag:" + tag.upper()
                if strip.startswith("tag:") and strip[4:] in strip_tags:
                    strip = strip_tags[strip[4:]]
                stag = ((devs[strip][1] if strip in devs else e).attrs.get("TAG") or
                        "").strip() or _no_strip(project, e)    # (its own letters: _strip_row_right)
                key, name = (("term", strip, num), "%s-%s" % (stag, num)) if num else (
                    ("one", s.id, e.id), stag)
                main = True
            elif d.role in ("device", "parent") and d.prefix:
                key, name, main = ("dev", e.attrs.get("DEV")) if e.attrs.get("DEV") else (
                    "one", s.id, e.id), tag or "?", True
            elif d.role == "child":
                if par in devs:
                    key, name = ("dev", par), (devs[par][1].attrs.get("TAG") or "").strip() or "?"
                elif tag:
                    key, name = ("tag", tag.upper()), tag
                else:
                    key, name = ("one", s.id, e.id), e.block_name
            else:
                continue
            u = units.setdefault(key, {"name": name, "syms": []})
            u["syms"].append(((0 if main else 1, i, -e.pos[1], e.pos[0]), s, e))
    for key, u in units.items():
        u["syms"].sort(key=lambda t: t[0])
        u["loc"] = pull.location_of(*devs[key[1]]) if key[0] == "dev" and key[1] in devs \
            else pull.location_of(u["syms"][0][1], u["syms"][0][2])

    def landing_names(g, me, loc):
        out = set()
        for s, x, pin in lands.get(g, ()):
            if s is me[0] and x is me[1] and pin == me[2]:
                continue
            ext = (x.attrs.get("EXT") or "").strip() if x.defn.wiring == "link" else ""
            if ext:
                n = ("to " if x.block == "Source arrow" else "from ") + ext
                CHECKED["wiring list: a wire to or from outside the project"] += 1
            else:
                n = pull.landing_name(x, pin)
            there = pull.location_of(s, x)
            out.add(n + (" (%s)" % there if there and there != loc else ""))
        # (as written: a block's name may hold a comma, "PLC ... module, points 8-15"; two
        # that read alike in their text's order, as the list writes them)
        return sorted(out, key=strips.natural_order)

    def pin_ends(s, e, name, q, loc):
        """[(numbers, landings)] of the groups on a pin, or None when one is left out."""
        by = collections.OrderedDict()
        for w in on_pin(s, q):
            by.setdefault(find(groups[(s.id, w.id)]), []).append(w)
        if any(g in bad for g in by):
            return None
        return [(frozenset((w.num or "?") for w in ws) if numbered else frozenset(),
                 tuple(landing_names(g, (s, e, name), loc))) for g, ws in by.items()]
    want, skip = collections.Counter(), set()
    ends_of = {}
    on_junctions = []
    # (("term", strip, a pole's number): (its block's unit, the pole's name, its left and right
    # pins as shown) for a terminal block of several poles on a strip: a footprint so numbered
    # is that pole's, its left pin the pole's left one; the battery, 0.34.4, seed 34404, step
    # 324, TBii02-4 a block's second pole)
    fp_pole = {}
    # (a unit's rows are told apart by its name only: unnumbered terminals of one strip share
    # it, TB8)
    names_seen = collections.Counter(u["name"] for u in units.values())
    for key, u in units.items():
        for _k, s, e in u["syms"]:
            # (a pin named as people read it: a contact's own number, TERM01..., 0.28)
            shown = dict(zip([p["name"] for p in e.defn.pins], _shown_numbers(e)))
            if (s.id, e.id) in jt:
                # (on a junction: its two rows hold every wire there between them, checked
                # below; which side each is on is the program's rule, run and branch)
                names = [shown.get(n, n) for n, _q in e.pin_points()]
                skip.update((u["name"], n) for n in names)
                at = on_pin(s, jt[(s.id, e.id)])
                if len(u["syms"]) == 1 and numbered and names_seen[u["name"]] == 1 and \
                        not any(find(groups[(s.id, w.id)]) in bad for w in at):
                    on_junctions.append((u["name"], names, {w.num or "?" for w in at}))
                continue
            # (a terminal block of several poles: each pole a terminal of its own, its block's
            # tag and the pole's number, TB201-2, as the terminal plan, 0.34.3)
            pole_of = {}
            poles = block_poles(e)
            if poles:
                btag = (e.attrs.get("TAG") or "").strip() or _no_strip(project, e)
                for pins, num in zip(poles, block_pole_numbers(e, len(poles))):
                    for pn in pins:
                        if pn is not None:
                            pole_of[pn] = "%s-%s" % (btag, num)
                    if key[0] == "term":
                        fp_pole.setdefault(("term", key[1], num), (
                            key, "%s-%s" % (btag, num),
                            tuple(shown.get(pn, pn) if pn is not None else None
                                  for pn in pins)))
                CHECKED["wiring list: a pole of a terminal block a terminal of its own"] += 1
            # (a pole of a terminal block is a terminal of its own, where its block is: TB907-1
            # a pole of a block on a sheet of no location and a Terminal TB907-1 on one in MCP,
            # each listed with its own; the build's seed 725. Terminals of one name drawn
            # twice: where the first of them is)
            loc = u["loc"]
            if key[0] == "term":
                loc = pull.location_of(s, e) if poles else next(
                    (pull.location_of(s2, e2) for _k2, s2, e2 in u["syms"]
                     if not block_poles(e2)), u["loc"])
            for name, q in e.pin_points():
                got = pin_ends(s, e, name, q, loc)
                uname = pole_of.get(name, u["name"])
                name = shown.get(name, name)
                if got is None:
                    skip.add((uname, name))
                    continue
                ends_of.setdefault(key, {}).setdefault(name, []).extend(got)
                for nums, to in got or [(None, None)]:
                    want[(uname, name, nums, ", ".join(to) if to is not None else None,
                          loc)] += 1

    # (a pin left out is left out of both: the list's rows say only the unit's name and the
    # pin's, so a terminal drawn in two places, one of them with a wire numbered on its own,
    # can't be told apart; the long battery, 0.30, seed 5201)
    for k in [k for k in want if (k[0], k[1]) in skip]:
        del want[k]

    def split(t):
        return frozenset(x for x in t.split(", ") if x) if t else frozenset()
    have = collections.Counter()
    rows = panelwiring.rows(project)
    # (0.32: a jumpered terminal's pin says the hole its wire is in, "1 (hole 2)", or that the
    # jumper carries the run, "1 (jumper)": a pin's name as before, with that after it)
    from kanzonascad import holes
    hole_names = re.compile(r" \((hole \d+|jumper|no hole)\)$")
    jumpered = {"%s-%s" % (g.strip.tag, r.num) for g, r in _hole_rows(project)}
    for r in rows:
        m = hole_names.search(r[1])
        if m:
            assert r[0] in jumpered, "%s's pin %r says a hole, on no jumper" % (r[0], r[1])
            r[1] = r[1][:m.start()]
            CHECKED["wiring list: a jumpered terminal's hole"] += 1
    for uname, names, nums in on_junctions:
        got = set()
        for r in rows:
            if r[0] == uname and r[1] in names:
                got |= split(r[2])
        assert got == nums, "wiring list: terminal %s on a junction has wires %s, there %s" % (
            uname, sorted(got), sorted(nums))
        CHECKED["wiring list: a terminal on a junction has every wire there"] += 1
    for r in rows:
        if (r[0], r[1]) in skip:
            continue
        nums = split(r[2]) if r[2] or r[6] else None
        to = r[6] if r[2] or r[6] else None
        have[(r[0], r[1], nums, to, r[7])] += 1
    # (a group with no number (numbering off) and landing nowhere: an "empty" row both ways)
    for k in list(want):
        if k[2] == frozenset() and k[3] == "":
            n = want.pop(k)
            want[(k[0], k[1], None, None, k[4])] += n
    assert want == have, "wiring list: missing %s; not on the drawing %s" % (
        sorted(map(str, (want - have).elements()))[:4],
        sorted(map(str, (have - want).elements()))[:4])
    CHECKED["wiring list as the wires and pins say"] += 1
    # ---- the labels on the footprints' terminals
    for s in sheets:
        if s.kind != "panel":
            assert not panelwiring.labels(project, s), "terminal labels on a sheet not a panel"
            continue
        got = panelwiring.labels(project, s)
        if not s.terminal_labels:
            assert not got, "terminal labels on a panel sheet with them off"
            continue
        h = label_h(project, s, panelwiring.HEIGHT, panelwiring.label_height(project))
        want_l = collections.Counter()
        spots = []
        unsure_here = False
        jumpered_fps = []
        for f in s.inserts():
            d = f.defn
            if d is None or d.kind != "footprint" or not d.pins:
                continue
            par = f.attrs.get("PARENT") or ""
            tag = (f.attrs.get("TAG") or "").strip().upper()
            term = (f.attrs.get("TERM") or "").strip()
            if term:
                if par and par in devs and devs[par][1].defn.prefix == "TB" and \
                        devs[par][1].defn.role == "parent":
                    key = ("term", par, term)
                elif not par and tag:
                    key = ("term", strip_tags.get(tag, "tag:" + tag), term)
                else:
                    continue
            elif par:
                key = ("dev", par)
            elif tag:
                key = ("dev", dev_tags[tag]) if tag in dev_tags else ("tag", tag)
            else:
                continue
            pole = fp_pole.get(key)
            if pole is not None and key in units and (pole[0] != key or any(
                    not block_poles(e2) for _k2, _s2, e2 in units[key]["syms"])):
                # (its number both a terminal of its own and a pole of a terminal block on the
                # strip, two terminals 11: which the footprint is can't be told, left out,
                # counted; the sweep, 0.36.10, seed 9402, step 782; and a block numbered 1, its
                # poles 1 to 4, with a Terminal 1 on another sheet, both the strip's terminal 1:
                # seed 9708, step 2734)
                CHECKED["terminal wire labels: a number twice on a strip, left out"] += 1
                unsure_here = True
                continue
            if pole is not None:
                key = pole[0]
            if key not in units:
                continue
            u = units[key]
            uname = pole[1] if pole is not None else u["name"]
            pmap = None
            if pole is not None:
                fpp = reports.terminal_poles(f)
                pmap = {} if not fpp else {
                    a: b for a, b in zip(fpp[0], pole[2]) if a is not None and b is not None}
                CHECKED["terminal wire labels: a footprint of a block's pole"] += 1
            if uname in jumpered:
                # (0.32: labeled hole by hole, a label a filled hole of the footprint's
                # terminals: those near its pins left out of the comparison below, counted)
                jumpered_fps.append((f, uname))
                continue
            for name, q in f.pin_points():
                if pmap is not None:
                    name = pmap.get(name)
                    if name is None:
                        continue
                if (uname, name) in skip:
                    unsure_here = True
                    continue
                ends = ends_of.get(key, {}).get(name, [])
                n = 0
                for nums, to in ends:
                    if nums or to:
                        # (a label names three pins at most: the first two, then how many more)
                        most = panelwiring.MOST
                        shown = ", ".join(to) if len(to) <= most else "%s +%d" % (
                            ", ".join(to[:most - 1]), len(to) - most + 1)
                        want_l[(nums, shown)] += 1
                        n += 1
                if n:
                    spots.append((q, n))
        if unsure_here:
            continue

        have_l = collections.Counter()
        theirs = {}
        for f, uname in jumpered_fps:
            pts = [q for _n, q in f.pin_points()]
            # (its holes' wire numbers: footprints drawn overlapping on a rail put another
            # terminal's label as near its pins, battery seed 5711)
            nums = {", ".join(x.numbers) for g, r in _hole_rows(project)
                    if "%s-%s" % (g.strip.tag, r.num) == uname
                    for x in g.at.get(r.num, {}).values()}
            mine = [t for t in got if any(G.dist(t.pos, q) <= 0.4 * h + 1e-6 * (1 + h)
                                          for q in pts)
                    and t.text.partition(panelwiring.ARROW)[0].strip() in nums]
            filled = sum(1 for g, r in _hole_rows(project)
                         if "%s-%s" % (g.strip.tag, r.num) == uname
                         for k in range(1, len(pts) + 1) if k in g.at.get(r.num, {}))
            n_places = sum(1 for g, r in _hole_rows(project)
                           if "%s-%s" % (g.strip.tag, r.num) == uname)
            # (footprints of it drawn on top of each other each show their labels: seed
            # 9851, step 589, NT133-6-9 placed twice at one spot, 4 labels there for 2 holes)
            twice = sum(1 for f2, u2 in jumpered_fps if u2 == uname and
                        sorted(q for _n, q in f2.pin_points()) == sorted(pts))
            if twice > 1:
                CHECKED["terminal wire labels: a jumpered terminal's footprints on one spot"] += 1
            assert len(mine) == twice * (filled // max(n_places, 1)), \
                "%s's footprint: %d labels for %d filled holes" % (
                    uname, len(mine), filled // max(n_places, 1))
            for t in mine:
                theirs[id(t)] = t
            CHECKED["terminal wire labels: a jumpered terminal's holes"] += 1
        got = [t for t in got if id(t) not in theirs]
        for t in got:
            assert t.angle in (0.0, 90.0), "a terminal label at %g degrees" % t.angle
            assert abs(t.height - h) < 1e-9, "a terminal label %g tall, not %g" % (t.height, h)
            num, _sep, to = t.text.partition(panelwiring.ARROW)
            if not _sep and t.text.startswith(panelwiring.ARROW.strip() + " "):
                num, to = "", t.text[len(panelwiring.ARROW.strip()) + 1:]
            have_l[(split(num), to)] += 1
            assert any(G.dist(t.pos, q) <= 0.4 * h + (n - 1) / 2.0 * 1.3 * h + 1e-6 * (1 + h)
                       for q, n in spots), "a terminal label %r far from every terminal" % t.text
        assert want_l == have_l, "terminal labels on sheet %s: missing %s; wrong %s" % (
            s.id, sorted(map(str, (want_l - have_l).elements()))[:3],
            sorted(map(str, (have_l - want_l).elements()))[:3])
        if want_l:
            CHECKED["terminal wire labels as the wires and pins say"] += 1


def holes_right(project):
    """(0.35.7) The wires of every jumpered group in its terminals' holes: no hole holds two,
    each wire in a hole its terminal has, as many in holes as there are holes for. With the
    project's hole_order "order", the holes filled in order, terminal by terminal; with
    "drawn" (the owner, Dec 2026: "I want the hole plan and the wire numbers to agree"), a
    wire not in a hole of the terminal it is drawn on only when that terminal's holes all hold
    wires drawn on it, and the source in the first hole of its own."""
    from kanzonascad import holes, strips
    drawn = project.settings.get("hole_order", "order") == "drawn"
    for g in holes.groups(project):
        name = "%s (%s)" % (g.strip.tag, ", ".join(r.num for r in g.rows))
        cap = {r.num: holes.of_row(r) for r in g.rows}
        # (the terminal a wire is drawn on: its pin's level; one block of several levels, a
        # battery terminal, is a place of each of its rows: the battery, 0.36.6, seed 36604,
        # read the block's last level for a wire on its second)
        row_of = {(s.id, e.id): r.num for r in g.rows for s, e in r.places}
        for r in g.rows:
            for s, e in r.places:
                for pin in strips.place_pins(r, e):
                    if pin is not None:
                        row_of[(s.id, e.id, pin)] = r.num

        def drawn_on(x):
            return row_of.get((x.place[0].id, x.place[1].id, x.place[2]),
                              row_of[(x.place[0].id, x.place[1].id)])
        placed = [x.hole for x in g.entries if x.hole is not None]
        assert len(set(placed)) == len(placed), "%s: two wires in one hole %s" % (name, placed)
        assert all(1 <= k <= cap.get(n, 0) for n, k in placed), \
            "%s: a wire in a hole its terminal hasn't %s" % (name, placed)
        assert len(placed) == min(len(g.entries), sum(cap.values())), \
            "%s: %d wires in holes, %d wires for %d holes" % (
                name, len(placed), len(g.entries), sum(cap.values()))
        if not drawn:
            order = [(r.num, k + 1) for r in g.rows for k in range(cap[r.num])]
            assert placed == order[:len(placed)] and \
                [x.hole for x in g.entries[:len(placed)]] == placed, \
                "%s: holes not in order %s" % (name, placed)
            CHECKED["holes: in order"] += 1
            continue
        at = {x.hole: x for x in g.entries if x.hole is not None}
        for x in g.entries:
            own = drawn_on(x)
            if x.hole is None or x.hole[0] != own:
                held = [at.get((own, k + 1)) for k in range(cap[own])]
                assert all(y is not None and drawn_on(y) == own
                           for y in held), \
                    "%s: a wire drawn on %s-%s in hole %s, while that terminal has room" % (
                        name, g.strip.tag, own, x.hole)
                CHECKED["holes: a full terminal's wire elsewhere"] += 1
            if x.source:
                assert x.hole == (own, 1), "%s: the source in hole %s, not the first of %s" % (
                    name, x.hole, own)
        CHECKED["holes: on the terminal drawn"] += 1


def strip_groups_right(project):
    """(0.31.1) A strip's tag once over a group of its terminals side by side, worked out here
    from each terminal footprint's own drawing (not stripgroups.py's rows): with Panel settings'
    "tag once" on, a terminal showing its tag line beside another of its strip that shows it
    too (turned, flipped and scaled alike, their bodies' middles on one line, butted: well
    inside the tolerances) shows its number alone, one in no group TB1-4, a terminal marked
    has a neighbor of its strip at all (any terminal of it, within the tolerances), each group
    mark's first terminal shows the strip's tag once; with it off, no mark anywhere."""
    from kanzonascad.stripgroups import ALIGN, GAP, GROUP, SETTING
    on = bool(project.settings.get(SETTING, True))
    for s in project.sheets:
        terms = []
        for e in s.inserts():
            d = e.defn
            if d is None or d.kind != "footprint" or not (
                    "terminal" in d.name.lower() or "terminal" in (d.category or "").lower()):
                continue
            if not (e.attrs.get("TAG") or "").strip() or not (e.attrs.get("TERM") or "").strip():
                assert not e.attrs.get(GROUP), "a footprint with no strip or number in a group"
                continue
            xs, ys = [], []
            for p in d.entities:
                b = p.bbox()
                xs += [b[0], b[2]]
                ys += [b[1], b[3]]
            mid = e.to_world(((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0))
            a = math.radians(e.angle)
            terms.append((e, (e.attrs["TAG"].strip().upper(), round(e.angle % 360.0, 6),
                              e.mirror, round(e.scale, 9)),
                          mid[0] * math.cos(a) + mid[1] * math.sin(a),
                          -mid[0] * math.sin(a) + mid[1] * math.cos(a),
                          (max(xs) - min(xs)) / 2.0 * e.scale))
        if not on:
            assert not any(t[0].attrs.get(GROUP) for t in terms), \
                "a terminal in a group with Panel settings' tag once off"
            continue

        def near(t, u, align, gap):
            return t[1] == u[1] and abs(t[3] - u[3]) <= align and \
                -min(t[4], u[4]) <= abs(t[2] - u[2]) - t[4] - u[4] <= gap
        heads = collections.Counter()
        marked = collections.Counter()
        for t in terms:
            e = t[0]
            shows = "tag" in M.label_keys(e.label)
            g = e.attrs.get(GROUP)
            if g:
                assert shows, "a terminal with its tag line off in a group"
                assert any(t[1] == u[1] and abs(t[3] - u[3]) <= ALIGN + 1e-6 and
                           abs(t[2] - u[2]) <= t[4] + u[4] + GAP + 1e-6
                           for u in terms if u[0] is not e), \
                    "terminal %s-%s in a group with no terminal of its strip beside it" % (
                        e.attrs["TAG"], e.attrs["TERM"])
                marked[t[1]] += 1
                if "," in g:
                    heads[t[1]] += 1
                    st = e.strip_text()
                    assert st is not None and st.text == e.attrs["TAG"].strip(), \
                        "a group's first terminal shows %r over it" % (st and st.text)
                    CHECKED["a strip's tag once over its group"] += 1
            if shows:
                # (out of a group, its number on the tag line only with Terminal number
                # ticked, "TERM" not hidden: a single-level one placed starts with the tag
                # alone, TB1, the owner, Dec 12 2026)
                want = e.attrs["TERM"].strip() if g else e.attrs["TAG"].strip() if \
                    "TERM" in e.hidden else "%s-%s" % (e.attrs["TAG"].strip(),
                                                      e.attrs["TERM"].strip())
                got = dict(e.label_texts()).get("tag")
                assert got is not None and got.text == want, \
                    "terminal %s-%s shows %r, not %r" % (e.attrs["TAG"], e.attrs["TERM"],
                                                         got and got.text, want)
                if not g:
                    for u in terms:
                        if u[0] is not e and "tag" in M.label_keys(u[0].label) and \
                                near(t, u, ALIGN / 2.0, GAP / 2.0):
                            raise AssertionError(
                                "terminals %s-%s and %s beside each other, not grouped" % (
                                    e.attrs["TAG"], e.attrs["TERM"], u[0].attrs["TERM"]))
                CHECKED["a terminal's tag line as its group says"] += 1
        for k, n in marked.items():
            assert 1 <= heads[k] <= n // 2, "%d group(s) shown for %d terminals of %s" % (
                heads[k], n, k[0])


def terminal_on_junction(sheet, t, at):
    """Whether a strip's terminal placed for the point at sits with its middle (halfway between
    its pins) exactly on the junction nearest at within the terminal's length: a wire end where
    three or more wire ways meet (a tee, or a + joined there), every wire there left whole.
    Where Insert puts one picked near a junction (the owner, Dec 1 2026; it replaced 0.31.1's
    pin on the tee: the sweep, 0.33, seed 7310). Worked out from the wires, not InsertCmd's
    code."""
    from kanzonascad import geometry as G
    from kanzonascad import wires
    pins = [q for _n, q in t.pin_points()]
    if len(pins) != 2:
        return False
    reach = G.dist(pins[0], pins[1])
    mid = ((pins[0][0] + pins[1][0]) / 2.0, (pins[0][1] + pins[1][1]) / 2.0)
    best = None
    for w in sheet.wires():
        for q in (w.points[0], w.points[-1]):
            d = G.dist(q, at)
            if d > reach + wires.TOL or (best is not None and d >= best[0]):
                continue
            ways = set()
            for o in sheet.wires():
                if o.touches(q, wires.TOL):
                    ways |= wires._ways_out(o, q)
            if len(ways) >= 3:
                best = (d, tuple(q))
    return best is not None and G.dist(mid, best[1]) <= 1e-9


COPY_STEPS = ("Copy", "Paste", "Array", "Mirror", "Edit array", "Duplicate sheet")


def _turned_with_a_symbol(ed, sid, p0, p1):
    """Whether a wire's points p0 -> p1 are one turn or mirror image of them all (the same
    shape, its every point carried alike) that also carried every pin of a symbol edit ed
    moved on that sheet: the wire was rotated or mirrored whole with the selection, as a wire
    moved whole with it is, and lands where the user put it (the long battery, 0.31.2 candidate,
    seed 6015, step 1137: a wire 5,200" long rotated half a turn with a symbol, across a pin of
    a symbol left where it was, taken for a wire Rotate stretched). A wire the program
    reshaped keeps an end where it was, or gains or loses corners: no turn of it carries a
    moved symbol's pins along with it."""
    z0 = [complex(*q) for q in p0]
    z1 = [complex(*q) for q in p1]
    k = max(range(len(z0)), key=lambda i: abs(z0[i] - z0[0]))
    du, dv = z0[k] - z0[0], z1[k] - z1[0]
    if abs(du) <= 1e-9 or abs(abs(du) - abs(dv)) > 1e-6:
        return False
    maps = (lambda z, w=dv / du: z1[0] + w * (z - z0[0]),                           # turned
            lambda z, w=dv / du.conjugate(): z1[0] + w * (z - z0[0]).conjugate())   # mirrored
    for f in maps:
        if any(abs(f(u) - v) > 1e-6 for u, v in zip(z0, z1)):
            continue
        for sheet, old, new in getattr(ed, "pin_moves", ()):
            if sheet.id != sid or old == new or set(old) != set(new):
                continue
            if all(abs(f(complex(*old[n])) - complex(*new[n])) <= 1e-6 for n in old):
                return True
    return False


def stretched_clear_of_pins(project, ed, drag=False):
    """After edit ed (the newest), when it moved a symbol (Move, a drag, Rotate, Distribute,
    Stretch...): no wire it stretched (its points changed other than all moved alike) runs
    through the pin of a symbol the edit left where it was (on it anywhere but its two
    ends: wired to that pin on the way) unless it already met that pin before (the long
    battery, 0.30.8, seed 202611303, step 1097: a disconnect moved down and across, its three
    wires jogged through the pins of the fuses and contactor below it, three circuits made
    one, and no check saw it until a later bus landing lost its wire). Worked out from every
    symbol on the sheet, not through its index. Returns how many stretched wires were looked
    at. A symbol the edit changed without moving its pins (a source arrow renamed by
    numbering when a wire run dragged sideways joined two circuits: Edit.pin_moves has it all
    the same) drags no wire, so such an edit moved no symbol (the battery, 0.31.1, seed 603,
    steps 599 and 620: a run dragged and an end grip dragged, their own wires taken for wires
    a symbol dragged). drag: ed dragged wires by their own grips (a run dragged sideways, ends
    picked and dragged: the owner, Dec 2026, the same rule; those two steps of seed 603 were
    real), and Stretch (its wires' ends moved, their corners outside the window left: the
    long battery, 0.31.3, seed 202611312, step 1439), checked whether or not a symbol
    moved; an end dropped on a pin lands there (a wire's two ends left out, as for every
    stretched wire)."""
    if not drag and not any(old != new for _s, old, new in getattr(ed, "pin_moves", ())):
        return 0
    changed, wires_, gone = {}, [], {}
    for op in ed.ops:
        if op[0] != "ent":
            continue
        changed.setdefault(op[1], set()).add(op[2])
        a, b = op[3], op[4]
        if a and b is None and a.get("kind") == "wire":
            # (a wire the step took away: one a symbol moved off left joined into its other
            # wire (0.36.x, the old wire healed), the pins on its run already on the circuit;
            # the long battery, 0.40, seed 10652, step 1754: K12 moved off its rung onto
            # another wire, its two wires joined through T5's pin 98, on one of them before)
            gone.setdefault(op[1], []).append([tuple(q) for q in a["points"]])
        if not a or not b or a.get("kind") != "wire" or b.get("kind") != "wire":
            continue
        p0, p1 = [tuple(q) for q in a["points"]], [tuple(q) for q in b["points"]]
        if len(p0) == len(p1):
            # (moved whole: every point alike, but for an end pulled onto a pin or wire less
            # than PULL away as any moved end is, its next corner sliding with it, wires.pull_on;
            # the long battery, 0.31.6, seed 202611267, step 2200: a wire moved whole, one end
            # and its corner pulled 0.008")
            from kanzonascad.wires import PULL
            j = len(p0) // 2
            d = (p1[j][0] - p0[j][0], p1[j][1] - p0[j][1])
            if all(abs(v[0] - u[0] - d[0]) <= PULL and abs(v[1] - u[1] - d[1]) <= PULL
                   for u, v in zip(p0, p1)):
                continue                # (moved whole, or not at all: not stretched)
            if _turned_with_a_symbol(ed, op[1], p0, p1):
                continue                # (turned or mirrored whole with a symbol: not stretched)
        wires_.append((op[1], op[2], p0, p1))
    n = 0
    for sid, eid, p0, p1 in wires_:
        s = project.sheet_by_id(sid)
        if s is None or eid not in s.entities:
            continue
        if [tuple(q) for q in s.entities[eid].points] != p1:
            continue                    # (changed again by a later step: not this edit's)

        def on(q, pts, inner):
            # (inner: but at the wire's two ends; a wire's run passing back over its own end,
            # on a pin, meets that pin on the way all the same: the battery, 0.34.4, seed
            # 34404, step 57, a wire from PLC101 pin 2 with its last piece back through it)
            last = len(pts) - 2
            return any(G.dist_to_segment(q, a, b) <= 1e-6 and not (inner and (
                (j == 0 and G.dist(q, a) <= 1e-6) or (j == last and G.dist(q, b) <= 1e-6)))
                for j, (a, b) in enumerate(zip(pts, pts[1:])))
        hit = []
        for e in s.entities.values():
            if not isinstance(e, M.Insert) or e.id in changed.get(sid, ()):
                continue
            for name, q in e.pin_points():
                # (met before: on its run, or on an end that stayed; one its moved end left
                # is no pin it met, the sweep, 0.34, seed 8305, step 1670: an end dragged off
                # an overload's L2 on to its T2, through L2)
                met = on(q, p0, True) or any(
                    G.dist(q, p0[j]) <= 1e-6 and G.dist(p0[j], p1[j]) <= 1e-6 for j in (0, -1)) \
                    or any(on(q, g, False) for g in gone.get(sid, ()))
                if on(q, p1, True) and not met and _through_own_terminal(e, q, p0, p1):
                    # (0.36.11: an end on a strip terminal's pin stretched straight on past it,
                    # the terminal's other pin untouched: the bus goes through it, as asked)
                    CHECKED["a wire stretched on through its terminal's pin"] += 1
                    continue
                if on(q, p1, True) and not met:
                    hit.append("%s pin %s at %s" % (e.attrs.get("TAG") or e.block, name,
                                                    tuple(round(c, 4) for c in q)))
        assert not hit, "%s stretched wire %d through %s (wired to it on the way): %s -> %s" % (
            ed.name, eid, ", ".join(hit[:3]), [tuple(round(c, 4) for c in q) for q in p0],
            [tuple(round(c, 4) for c in q) for q in p1])
        n += 1
    if n:
        CHECKED["a dragged wire runs through no pin" if drag else
                "a stretched wire runs through no pin"] += 1
    return n


def copies_blank(project, ed):
    """(0.30.8, the owner: copies "need to either be blank or ask what they should be", then
    "Blank, type them") After a step that copies (Copy, Ctrl+drag, Paste, Array, Mirror, Edit
    array, Duplicate sheet), worked out from what it added: a device copied with a locked tag
    has none; a wire with a locked number has it only when joined to a wire that isn't new
    with that number typed (pasted onto the original itself), any other wire numbering's
    number (Dec 8 2026); a destination
    arrow or an off-sheet connector added has no name and no source it was linked to; a source
    arrow either none or its own wire's number, never the name of another source on a wire of
    its own. So no copy duplicates a typed tag, wire number or arrow name."""
    if ed.name not in COPY_STEPS:
        return
    from kanzonascad import tags, wirenums
    from kanzonascad.wires import TOL
    added = {}
    # (wires with a typed number the step took away: a copy put on one cuts it at the copy's
    # pins, and its pieces left outside the copy, new wires, keep the number typed for it; the
    # long battery, 0.31, seed 5532, step 722: a disconnector copied half a pitch over onto
    # its original's wires)
    cut = {}
    for op in ed.ops:
        if op[0] == "ent" and op[3] is None and op[4] is not None:
            added.setdefault(op[1], set()).add(op[2])
        elif op[0] == "ent" and op[4] is None and op[3] is not None and \
                op[3].get("kind") == "wire" and op[3].get("num_lock") and op[3].get("num"):
            cut.setdefault(op[1], []).append(op[3])

    def cut_from(sid, e):
        """The typed number of the wire the step took away that wire e is a piece of, or
        None."""
        for d in cut.get(sid, ()):
            pts = [tuple(q) for q in d["points"]]
            if all(any(G.dist_to_segment(q, a, b) <= TOL for a, b in zip(pts, pts[1:]))
                   for q in e.points):
                return d["num"]
        return None
    for sid, ids in added.items():
        s = project.sheet_by_id(sid)
        if s is None:
            continue
        roots = None
        for i in ids:
            e = s.entities.get(i)
            if e is None:
                continue
            if isinstance(e, M.Insert) and tags.is_device(e) and e.attrs.get("TAG_LOCK") == "1":
                assert not (e.attrs.get("TAG") or "").strip(), \
                    "a copy of a device with a typed tag took %r" % e.attrs.get("TAG")
                CHECKED["a copy of a typed tag left blank"] += 1
            elif isinstance(e, M.Wire) and not e.num:
                # (the owner, Dec 8 2026: a copy of a typed number was left blank and locked,
                # and Renumber left it so: never locked, numbering's to number)
                assert not e.num_lock, "a copied wire left blank and locked"
                CHECKED["a copied wire with no number isn't locked"] += 1
            elif isinstance(e, M.Wire) and e.num_lock and wirenums.enabled(project):
                if e.num:
                    if roots is None:
                        roots = wirenums._sheet_groups(s)
                    held = {w.num for w in s.wires() if w.id not in ids and w.num_lock and
                            roots.get(w.id) == roots.get(e.id)}
                    # (and the name of a destination arrow the step didn't add on a wire of
                    # its group: joined to its source's wire, the copy is that wire, number
                    # and all; the long battery, 0.31.3, seed 202611302, step 1387: a copy
                    # dropped across destination 180001)
                    # (an arrow's name is its wire number in capitals, I03A for wire i03A on
                    # a page numbered in Roman numerals, matched ignoring case as the program
                    # matches them; the sweep, 0.33, seed 7502, step 263: a copy of wire i03A
                    # dropped on the wire of destination I03A)
                    group = [w for w in s.wires() if roots.get(w.id) == roots.get(e.id)]
                    arrows = {(a.attrs.get("TAG") or "").strip().upper() for a in s.inserts()
                              if a.id not in ids and a.block == wirenums.ARROWS[1] and
                              any(w.touches(q, TOL) for _n, q in a.pin_points()
                                  for w in group)}
                    if e.num.strip().upper() in arrows - {""} and e.num not in held:
                        CHECKED["a copy on a destination's wire carries its name, in any "
                                "case"] += 1
                        held.add(e.num)
                    # (and a typed number a piece of a wire the copy cut keeps: the copy's
                    # wire joined to that piece is its wire, number and all; the long battery,
                    # 0.32, seed 6602, step 2610: a UDT copied half over itself, its overload
                    # contact cut wire iii25, the copy's own wire joined the piece left)
                    held |= {cut_from(sid, w) for w in group if w.id in ids and w.num_lock} - \
                        {None}
                    # (and the typed number of a wire on a connector, a fan in/out marker
                    # say, named as one the step didn't add on a wire of its group, on any
                    # sheet: those join their wires into one, so a copy landing on such a
                    # connector carries its wire's number; the long battery, 0.32.3, seed
                    # 32302, step 1249: a wire copied onto marker WF410689-3, whose other end's
                    # wire was 27003)
                    names = {(a.attrs.get("TAG") or "").strip() for a in s.inserts()
                             if a.id not in ids and a.defn is not None and
                             a.defn.wiring == "link" and a.block != wirenums.ARROWS[1] and
                             any(w.touches(q, TOL) for _n, q in a.pin_points() for w in group)}
                    names.discard("")
                    if names:
                        for s2 in project.sheets:
                            new2 = added.get(s2.id, set())
                            ends = [q for a in s2.inserts() if a.id not in new2 and
                                    a.defn is not None and a.defn.wiring == "link" and
                                    (a.attrs.get("TAG") or "").strip() in names
                                    for _n, q in a.pin_points()]
                            got = {w.num for w in s2.wires() if ends and w.id not in new2 and
                                   w.num_lock and any(w.touches(q, TOL) for q in ends)}
                            if e.num in got:
                                CHECKED["a copy on a connector carries its wire's typed "
                                        "number"] += 1
                            held |= got
                    if e.num not in held and cut_from(sid, e) is not None:
                        # (a piece: its group's number is one typed for a wire cut into it,
                        # this one's or, joined by the copy's pin to a piece of another, that
                        # one's, the long battery, 0.31, seed 5531, step 1803)
                        typed = {cut_from(sid, w) for w in s.wires() if w.id in ids and
                                 roots.get(w.id) == roots.get(e.id)}
                        assert e.num in typed, \
                            "a piece of a cut wire took the typed number %s, not one of %s" % (
                                e.num, sorted(n for n in typed if n))
                        CHECKED["a piece of a wire with a typed number, cut by a copy, keeps "
                                "it"] += 1
                        continue
                    assert e.num in held, "a copied wire took the typed number %s" % e.num
            elif isinstance(e, M.Insert) and e.defn is not None and e.defn.wiring == "link":
                name = (e.attrs.get("TAG") or "").strip().upper()
                assert not e.attrs.get("FROM"), "a copied destination kept its link"
                if e.block != wirenums.ARROWS[0]:
                    assert not name, "a copied %s kept the name %s" % (e.block_name, name)
                    CHECKED["a copied arrow or connector left without a name"] += 1
                elif name:
                    nums = {w.num.strip().upper() for _n, q in e.pin_points()
                            for w in s.query_point(q, TOL)
                            if isinstance(w, M.Wire) and w.num and w.touches(q, TOL)}
                    assert name in nums, "a copied source arrow named %s, its wire %s" % (
                        name, sorted(nums))
                    CHECKED["a copied source arrow follows its own wire"] += 1


def _through_terminals(sheet, roots):
    """roots with the wires on a terminal's two pins one group (a conductor through a
    terminal is one wire for its arrows, 0.36.13): worked out from each terminal's pins and
    the wires touching them, not dupes' own joining."""
    from kanzonascad import strips
    from kanzonascad.wires import TOL
    up = dict(roots)
    changed = True
    while changed:
        changed = False
        for ins in sheet.inserts():
            if not strips.is_terminal(ins):
                continue
            pins = [q for _n, q in ins.pin_points()]
            if len(pins) != 2:
                continue                # (a block of several poles: left as it was)
            on = {up[w.id] for q in pins for w in sheet.query_point(q, TOL)
                  if w.id in up and getattr(w, "kind", "") == "wire" and w.touches(q, TOL)}
            if len(on) > 1:
                low = min(on)
                for k, v in up.items():
                    if v in on and v != low:
                        up[k] = low
                        changed = True
    return up


def arrows_follow_sources(project):
    """(0.30.8, the owner: "Destination arrows and wire numbers need to always get their
    numbers from their sources"; a source "when not locked ... needs to take on the wire number
    of what it's attached to") Worked out from each arrow and the wire at its pin: every
    destination linked to a source (FROM) has its name; every destination of a name that one
    source has carries that source's wire's number on its own wire; no two sources of one name
    on wires of their own unless dupes flags them (a chain's source beside its destination
    carries the wire on)."""
    from kanzonascad import dupes, wirenums
    from kanzonascad.wires import TOL
    if not wirenums.enabled(project):
        return

    def wire_at(s, e):
        # (the wire ending on its pin, else the lowest id: one choice whatever the index's order)
        for _n, q in e.pin_points():
            got = sorted((w for w in s.query_point(q, TOL)
                          if isinstance(w, M.Wire) and w.touches(q, TOL)),
                         key=lambda w: (G.dist(w.points[0], q) > TOL and
                                        G.dist(w.points[-1], q) > TOL, w.id))
            if got:
                return got[0]
        return None
    srcs, dsts = {}, []
    for s in project.sheets:
        for e in s.inserts():
            if e.block not in wirenums.ARROWS:
                continue
            name = (e.attrs.get("TAG") or "").strip().upper()
            if e.block == wirenums.ARROWS[0]:
                if name:
                    srcs.setdefault(name, []).append((s, e, wire_at(s, e)))
            else:
                dsts.append((s, e, name, wire_at(s, e)))
    chain = {(name, s.id, w.id) for s, _e, name, w in dsts if w is not None and name}
    flagged = dupes.sources(project)
    firsts = {}
    for name, got in srcs.items():
        own = [(s, e, w) for s, e, w in got if w is not None]
        roots = {}
        heads = []
        for s, e, w in own:
            r = roots.setdefault(s.id, _through_terminals(s, wirenums._sheet_groups(s)))
            mates = {x.id for x in s.wires() if r.get(x.id) == r.get(w.id)}
            if any((name, s.id, m) in chain for m in mates):
                continue
            heads.append((s, e, w, (s.id, r.get(w.id))))
        if len({h[3] for h in heads}) > 1:
            assert name in flagged, "two sources named %s, not flagged" % name
            CHECKED["two sources of one name flagged"] += 1
        elif heads:
            firsts[name] = heads[0]
    for s, d, name, w in dsts:
        if d.attrs.get("FROM"):
            got = wirenums.linked_source(project, d)
            if got is not None:
                want = (got[1].attrs.get("TAG") or "").strip().upper()
                assert name == want, "a linked destination named %s, its source %s" % (
                    name, want)
                CHECKED["a linked destination shows its source's name"] += 1
        head = firsts.get(name)
        if head is not None and w is not None and head[2].num:
            assert w.num == head[2].num, "destination %s's wire numbered %s, its source's %s" % (
                name, w.num, head[2].num)
            CHECKED["a destination's wire carries its source's number"] += 1


def only_crossed(sheet, w):
    """The points where wire w only crosses another wire: in the middle of both, with no
    wire's end and no pin there (a jump, not a junction)."""
    from kanzonascad.trim import entity_intersections
    tol = 1e-6
    x0, y0, x1, y1 = w.bbox()
    out = []
    for o in sheet.query((x0 - tol, y0 - tol, x1 + tol, y1 + tol)):
        if o.id == w.id or not isinstance(o, M.Wire):
            continue
        for q in entity_intersections(w, o):
            joined = False
            for e in sheet.query_point(q, tol):
                if isinstance(e, M.Wire):
                    joined = joined or G.dist(e.points[0], q) <= tol or \
                        G.dist(e.points[-1], q) <= tol
                elif isinstance(e, M.Insert):
                    joined = joined or any(G.dist(r, q) <= tol for _n, r in e.pin_points())
            if not joined:
                out.append(tuple(q))
    return out


def check_trim_left_no_join(sheet, crossed, what):
    """After a wire was trimmed: no wire ends on a point where it only crossed another wire
    before (crossed: only_crossed's points), which would join the two as a tee (the owner,
    1 Dec 2026: "A trimmed wire must not join a wire it only crossed")."""
    tol = 1e-6
    for q in crossed:
        for e in sheet.query_point(q, tol):
            if isinstance(e, M.Wire) and (G.dist(e.points[0], q) <= tol or
                                          G.dist(e.points[-1], q) <= tol):
                raise AssertionError("%s left a wire end on a wire it only crossed, at %r: %r"
                                     % (what, q, e.points))
    CHECKED["a trimmed wire doesn't join a wire it only crossed"] += 1


def _junction_pins(wires, x, j, ws):
    """The pins of terminal x, centered on the tee j, that the wires ws land on: its first
    pin as drawn (left, then top) for the run (the two ways out opposite each other), the
    other for the branch, a wire on the run not counted again as the branch (a wire turning
    the corner there is the run's). None when j has no single straight way through (a +, or
    no run): then every wire there lands on both. Worked out here from the wires."""
    ways = {}
    for w in wires:
        for a, b in zip(w.points, w.points[1:]):
            if G.dist(a, b) <= TOL or G.dist_to_segment(j, a, b) > TOL:
                continue
            for r in (a, b):
                if G.dist(j, r) > TOL:
                    k = (round((r[0] - j[0]) / G.dist(j, r), 6),
                         round((r[1] - j[1]) / G.dist(j, r), 6))
                    ways.setdefault(k, set()).add(w.id)
    pairs = {frozenset((k, (round(-k[0], 6), round(-k[1], 6)))) for k in ways
             if (round(-k[0], 6), round(-k[1], 6)) in ways}
    if len(pairs) != 1:
        return None
    pair = next(iter(pairs))
    run = set().union(*(ways[k] for k in pair))
    branch = set().union(*(v for k, v in ways.items() if k not in pair)) - run
    names = [p["name"] for p in sorted(x.defn.pins, key=lambda p: (p["pos"][0], -p["pos"][1]))]
    ids = {w.id for w in ws}
    out = set()
    if ids & run:
        out.add(names[0])
    if ids & branch:
        out.add(names[-1])
    CHECKED["terminal on a tee: its sides worked out"] += 1
    return out


def _straight_through(at, j):
    """Whether two of the ways out of point j along the wires at (each segment touching it,
    either way along it) are opposite each other: a wire runs straight through j."""
    ways = set()
    for w in at:
        for a, b in zip(w.points, w.points[1:]):
            L = G.dist(a, b)
            if L <= TOL or G.dist_to_segment(j, a, b) > TOL:
                continue
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            if G.dist(j, b) > TOL:
                ways.add((round(u[0], 6), round(u[1], 6)))
            if G.dist(j, a) > TOL:
                ways.add((round(-u[0], 6), round(-u[1], 6)))
    return any((round(-x, 6), round(-y, 6)) in ways for x, y in ways)


def run_numbers_at(wires, j):
    """The numbers of the run through junction j, worked out from the wires there: the wires
    going straight through it (a way out and its opposite); at a + (two such pairs), the pair
    with the lowest number in natural order (101 before 102-1: the owner's rule, the tapped
    wire's run); none when no wire goes straight through. A strip's terminal there belongs
    to that run's family (the nightly battery, seed 202612052, step 24: a terminal where 101
    crossed straight through 102-1's tap was 101's, not 102's)."""
    import re as _re
    ways = {}
    for w in wires:
        if not w.num or not w.touches(j, 1e-6):
            continue
        for a, b in zip(w.points, w.points[1:]):
            if G.dist_to_segment(j, a, b) > 1e-6:
                continue
            for q in (a, b):
                d = G.dist(q, j)
                if d > 1e-6:
                    k = (round((q[0] - j[0]) / d, 6), round((q[1] - j[1]) / d, 6))
                    ways.setdefault(k, set()).add(w.num)

    def natural(n):
        return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in _re.split(r"(\d+)", n)
                if x]
    pairs = [ways[k] | ways[o] for k in ways
             for o in [(round(-k[0], 6) + 0.0, round(-k[1], 6) + 0.0)] if o in ways and k < o]
    if not pairs:
        return set()
    return min(pairs, key=lambda ns: min(natural(n) for n in ns))


def _junction_under(wires, pins):
    """The point halfway between a 2-pin terminal's pins when it is a junction of the wires
    (three or more ways out, a wire ending there), else None: worked out here from the wires
    themselves, not from wires.py."""
    if len(pins) != 2:
        return None
    (p, q) = list(pins.values())
    m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    ways, ends = set(), False
    for w in wires:
        pts = w.points
        if G.dist(pts[0], m) <= TOL or G.dist(pts[-1], m) <= TOL:
            ends = ends or w.touches(m, TOL)
        for a, b in zip(pts, pts[1:]):
            L = G.dist(a, b)
            if L <= TOL or G.dist_to_segment(m, a, b) > TOL:
                continue
            for r in (a, b):
                if G.dist(m, r) > TOL:
                    ways.add((round((r[0] - m[0]) / G.dist(m, r), 6),
                              round((r[1] - m[1]) / G.dist(m, r), 6)))
    return m if ends and len(ways) >= 3 else None


def footprints_linked(project):
    """(0.36.9) No footprint is left linked to no device while one device has its tag and no
    footprint (the owner, Dec 10 2026: fuse blocks placed before their fuses were drawn stayed
    their own, without the fuses' ratings): worked out here from every insert, not with the
    program's tags.orphan_footprints."""
    devs, fps, have = {}, {}, set()
    for s in project.sheets:
        for e in s.inserts():
            d = e.defn
            if d is None:
                continue
            tag = (e.attrs.get("TAG") or "").strip().upper()
            if d.kind == "symbol" and d.role in ("device", "parent") and d.prefix and \
                    e.attrs.get("DEV"):
                devs.setdefault(tag, []).append(e)
            elif d.kind == "footprint":
                if e.attrs.get("PARENT"):
                    have.add(e.attrs["PARENT"])
                elif tag and not block_poles_fp(d):
                    fps.setdefault(tag, []).append(e)
    for tag, es in fps.items():
        ds = devs.get(tag, [])
        assert not (len(es) == 1 and len(ds) == 1 and ds[0].attrs["DEV"] not in have), \
            "footprint %s linked to no device, while device %s has its tag and no footprint" % (
                tag, ds[0].attrs["DEV"])
    if fps:
        CHECKED["a footprint with a device's tag is its footprint"] += 1


def block_poles_fp(defn):
    """A terminal block's footprint (it carries its strip's tag, not a device's), or a strip's
    end plate or end stop (no device's since 0.39.3)."""
    from kanzonascad.panelwiring import end_piece, terminal_block
    return bool(terminal_block(defn) or end_piece(defn))


def sheets_follow_project(project):
    """(0.32) A sheet that follows the project's size and zones has them: one that doesn't
    is marked as having its own (else the next change of the project's settings puts the
    project's back: a table of contents on two pages of ANSI A went to one of ANSI B, and every
    Roman page after it, and its tags, one down; the long battery, seed 6411; the battery, 0.32.3, seed 7101: a bill of
    materials' second page)."""
    from kanzonascad import model as M
    want = {k: project.settings[k] for k in M.LAYOUT_KEYS}
    for s in project.sheets:
        if s.own_layout:
            continue
        d = s.meta_dict()
        off = [(k, d.get(k), v) for k, v in want.items() if d.get(k) != v]
        assert not off, "sheet %r follows the project's layout but has %r" % (s.title, off)
    CHECKED["sheets that follow the project have its size and zones"] += 1


def details_whole(project):
    """(0.33) Every detail view whole and true after every step: on each sheet the callouts
    and details it keeps track of are those it holds; each link one callout and one detail;
    one letter a pair, never I, O or Q; the detail's window, shape and sheet its callout's;
    the bubble names the detail's page ("-" on the callout's own sheet), and the title its
    letter, its scale (paper per real inch: its factor times its sheet's scale) and, from
    another sheet, that sheet's page."""
    from kanzonascad import model as M
    found = {}
    for s in project.sheets:
        mine = {i for i, e in s.entities.items() if isinstance(e, (M.Callout, M.Detail))}
        assert mine == set(s.views), "sheet %r keeps track of detail views %s, holds %s" % (
            s.title, sorted(s.views), sorted(mine))
        for i in mine:
            e = s.entities[i]
            found.setdefault(e.link, ([], []))[isinstance(e, M.Detail)].append((s, e))
    letters = set()
    for link, (cs, ds) in found.items():
        assert len(cs) == 1 and len(ds) == 1, "detail link %d: %d callouts, %d details" % (
            link, len(cs), len(ds))
        (csh, c), (dsh, d) = cs[0], ds[0]
        assert c.letter == d.letter, "callout %s, detail %s" % (c.letter, d.letter)
        assert c.letter not in letters, "two details lettered %s" % c.letter
        assert c.letter and not set(c.letter) & set("IOQ"), "a detail lettered %s" % c.letter
        letters.add(c.letter)
        same = csh is dsh
        page = "-" if same else project.sheet_number(dsh)
        assert c.page == page, "callout %s names page %r, its detail is on %r" % (
            c.letter, c.page, page)
        r = d.factor * dsh.scale

        def num(x):
            return "%.3g" % x if x < 1000 else "%d" % round(x)
        scale = "%s:1" % num(r) if r >= 1 else "1:%s" % num(1 / r)
        sub = "SCALE " + scale + ("" if same else ", FROM SHEET %s" % project.sheet_number(csh))
        assert (d.title, d.sub) == ("DETAIL " + c.letter, sub), \
            "detail %s reads %r, %r, not %r" % (c.letter, d.title, d.sub, sub)
        assert d.shape == c.shape and tuple(d.box) == tuple(c.box) and d.src == csh.id, \
            "detail %s shows %s %s of sheet %s, its callout %s %s on %s" % (
                c.letter, d.shape, d.box, d.src, c.shape, c.box, csh.id)
    CHECKED["detail views whole: one callout and one detail a letter, texts true"] += 1


def bom_sheets_current(project):
    """(0.32.3) The bill of materials' sheets, when the project has them, list what the drawing
    gives it after every step (they keep themselves up to date, as the table of contents: the
    owner, Dec 3 2026), undo and redo too."""
    from kanzonascad import report_sheets
    if not any(s.report == "bom" for s in project.sheets):
        return
    assert not report_sheets.stale(project, "bom"), \
        "the bill of materials' sheets don't list what the drawing gives it now"
    CHECKED["bill of materials sheets up to date"] += 1


def runs_along(a, b, tol=1e-6):
    """Whether a run of path a lies on a run of path b for some length (the same line, the
    two overlapping by more than tol), worked out here segment by segment."""
    for p, q in zip(a, a[1:]):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L <= tol:
            continue
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        for c, d in zip(b, b[1:]):
            # (both ends of b's run on a's line)
            if abs((c[0] - p[0]) * uy - (c[1] - p[1]) * ux) > tol or \
                    abs((d[0] - p[0]) * uy - (d[1] - p[1]) * ux) > tol:
                continue
            t0, t1 = sorted(((c[0] - p[0]) * ux + (c[1] - p[1]) * uy,
                             (d[0] - p[0]) * ux + (d[1] - p[1]) * uy))
            if min(t1, L) - max(t0, 0.0) > tol:
                return True
    return False


def tags_in_order(project):
    """Number tags automatically (0.36.10; the owner, Dec 10 2026): with the setting on, on
    each schematic page numbered across or down (not along its wires), the unlocked devices of
    one prefix, sorted here by zone (row, then column; column first numbered down), then from
    the top and the left, carry counts that rise in that order, each the lowest the page's
    locked and other tags of that prefix leave free after the one before. Across then down
    goes line by line (0.37.5, as AutoCAD Electrical: from the top, then the left, zones not
    counted); down then across down each ladder rung by rung (left to right on a rung), the
    ladders left to right, and what is on no ladder down its zone column."""
    from kanzonascad import tags as T
    if not project.settings.get("tags_auto"):
        return
    for s in project.sheets:
        if s.kind == "panel" or getattr(s, "report", None) or s is project.title_block:
            continue
        how = project.number_order(s)
        if how not in ("across", "down"):
            continue
        devs = [e for e in s.inserts() if T.is_device(e)]
        if not devs:
            continue
        page = T.tag_page(project, s)
        cols = {n: i for i, n in enumerate(s.col_labels())}
        lads = sorted((e for e in s.entities.values() if isinstance(e, M.Ladder)),
                      key=lambda e: (round(e.a[0], 6), -e.a[1]))

        def on_ladder(q):
            # (worked out here from its rails: square to a-b, down from a and b, rungs spacing
            # apart; on it when within a third of its width past a rail and half a rung past
            # its ends)
            for i, lad in enumerate(lads):
                w = math.hypot(lad.b[0] - lad.a[0], lad.b[1] - lad.a[1])
                if w < 1e-12:
                    continue
                ux, uy = (lad.b[0] - lad.a[0]) / w, (lad.b[1] - lad.a[1]) / w
                rx, ry = q[0] - lad.a[0], q[1] - lad.a[1]
                along, down = rx * ux + ry * uy, (rx * uy - ry * ux) / lad.spacing
                if -w / 3 <= along <= w * 4 / 3 and -0.5 <= down <= lad.rungs - 0.5:
                    return i, lad, min(max(int(round(down)), 0), lad.rungs - 1), along, \
                        rx * uy - ry * ux
            return None

        def key(e):
            q = e.pos
            x, y = s.unturn(q[0], q[1])
            if how != "down":
                return (round(-y, 6), round(x, 6))
            got = on_ladder(q)
            if got is not None:
                i, lad, rung, along, below = got
                z = s.zone_at(lad.a[0], lad.a[1])
                # (at one place along a rung, the higher first: the sweep, 0.39, seed 12810)
                return (cols.get(z[1], 0) if z else 0, 0, i, rung, round(along, 6),
                        round(below, 6))
            z = s.zone_at(q[0], q[1])
            return (cols.get(z[1], 0) if z else 0, 1, 0, round(-y, 6), round(x, 6))
        by = {}
        for e in devs:
            if not T.locked(e):
                by.setdefault(T.prefix_for(project, e.defn), []).append(e)
        for pre, group in by.items():
            group.sort(key=key)
            # (counts held on this page by anything else: locked devices here, devices of
            # this page on other sheets, leftovers; worked out by the program's own count of
            # what is taken, less this sheet's unlocked devices)
            taken = T.used_counts(project, pre, page, skip={e.id for e in group}, on=s)
            n = 0
            for e in group:
                n += 1
                while n in taken:
                    n += 1
                want = T.give(project, pre, page, n)
                if not want:
                    break
                got = (e.attrs.get("TAG") or "").strip().upper()
                assert got == want, \
                    "tags numbered automatically: %s at %s on sheet %s is %s, not %s (in " \
                    "order: %s)" % (e.block, tuple(round(c, 3) for c in e.pos),
                                    project.sheet_number(s), got, want,
                                    [x.attrs.get("TAG") for x in group])
            CHECKED["tags numbered automatically, in each page's order"] += 1


def numbers_clear_of_xrefs(project, sheet):
    """(0.37.1, the owner, Dec 12 2026: "We need to make wire numbers try to avoid other things
    if at all possible. In this case, it's covering a cross reference") every wire number the
    program found room for comes into no cross-reference shown on the sheet, those worked out
    here as the sheet shows them now (one brought by a change to another sheet too), not as
    the numbers were placed."""
    from kanzonascad import wirenums, xrefs
    nums = wirenums.labels(project, sheet)
    roomy = getattr(sheet, "_num_clear", (None, set()))[1]
    refs = [xrefs.text_item(x) for x in xrefs.shown(project, sheet)]
    if not nums or not refs:
        return
    boxes = [(r.text, r.bbox()) for r in refs]
    for t in nums:
        if id(t) not in roomy:
            continue
        a = t.bbox()
        for text, b in boxes:
            assert not (a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]), \
                "wire number %s at %s on the cross-reference %s" % (
                    t.text, tuple(round(c, 3) for c in t.pos), text)
        CHECKED["wire numbers clear of cross-references"] += 1


def inline_numbers(project, sheet):
    """(0.37.14) Wire numbers in line: each gap wirenums.label_gaps gives is round one of the
    numbers shown, centered on it, longer than it is along the wire, and centered on a piece of a
    wire with that number (or its end label, a cable named by device) placed in line (worked
    out here: the wire's own choice, else its sheet's, else the project's, else above); a
    sheet whose numbered wires are all above has no gap."""
    import math
    from kanzonascad import wirenums
    shown = {id(t) for t in wirenums.labels(project, sheet)}
    gaps = wirenums.label_gaps(project, sheet)

    def spot(w):
        for got in (w.num_spot, sheet.num_spot, project.settings.get("wire_num_spot")):
            if got in ("above", "inline"):
                return got
        return "above"

    def texts(w):
        # (what a wire can show: its number; a cable named by device, near each end, with that
        # end's device first (VFD202 / VFD201 at VFD202's end of VFD201 / VFD202, a -2 of a
        # second cable kept last) or the text typed for that end, in line too: #261's seed
        # 11, step 679, K102X / CR1 on cable CR1 / K102X)
        out = {w.num} | {x for x in (w.end_texts or {}).values() if x}
        parts = w.num.split(" / ")
        if len(parts) == 2:
            a, b = parts
            m = re.match(r"^(.*?)(-[0-9]+)$", b)
            rest = ""
            if m is not None:
                b, rest = m.group(1), m.group(2)
            out.add(b + " / " + a + rest)
        return out
    for (cx, cy), u, half, _lay, t in gaps:
        assert id(t) in shown, "a gap round %r, a number not shown" % t.text
        x0, y0, x1, y1 = t.bbox()
        assert abs((x0 + x1) / 2 - cx) < 1e-6 and abs((y0 + y1) / 2 - cy) < 1e-6, \
            "in-line number %r not centered in its gap at (%.4f, %.4f)" % (t.text, cx, cy)
        along = (y1 - y0) if abs(u[1]) > abs(u[0]) else (x1 - x0)
        assert half > along / 2.0, "the gap round %r is shorter than the number" % t.text
        on = False
        for w in sheet.wires():
            if not w.num or t.text not in texts(w) or spot(w) != "inline":
                continue
            for a, b in zip(w.points, w.points[1:]):
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                if L < 1e-9:
                    continue
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                d = (cx - a[0]) * ux + (cy - a[1]) * uy
                off = abs((cx - a[0]) * uy - (cy - a[1]) * ux)
                if off < 1e-6 and abs(ux * u[1] - uy * u[0]) < 1e-6 and -1e-6 <= d <= L + 1e-6:
                    on = True
                    break
            if on:
                break
        assert on, "in-line number %r at (%.4f, %.4f) is on no in-line wire of that number" % (
            t.text, cx, cy)
        CHECKED["in-line numbers centered in a gap on their wire"] += 1
    if all(spot(w) == "above" for w in sheet.wires() if w.num):
        assert not gaps, "gaps in wires whose numbers are all above"
        CHECKED["numbers above: no gap"] += 1


def gauge_label_choices(project, sheet):
    """(0.36.11) Each wire's gauge label as its own choices say, worked out here from the wire,
    its layer and the project: its gauge where Gauge in its label is Shown, or as its layer
    when it has a size or its layer shows its gauge; never where it is Off; its color where
    Color in its label (or the project) shows it. A wire with nothing to show is in no label;
    one with something is labeled with it (its gauge first, the colors of its bundle after)."""
    from kanzonascad import wirenums
    from kanzonascad.model import gauge_text
    wirenums.gauge_labels(project, sheet)
    owners = (getattr(sheet, "_gauge_owners", None) or (None, []))[1]
    if not project.settings.get("wire_gauge_shown", True):
        assert not owners, "gauge labels with the project's turned off"
        CHECKED["gauge labels: off in the project"] += 1
        return
    of = {}
    for text, _mark, runs in owners:
        for run in runs:
            for i in run:
                of.setdefault(i, []).append(text.text)
    colors = bool(project.settings.get("wire_color_shown", False))
    for w in sheet.wires():
        lay = project.layers.get(w.layer)
        layer_shows = lay is not None and lay.gauge_shown and bool(lay.wire_label())
        g = str(w.awg or (lay.awg if lay is not None else "")).strip()
        if w.show_gauge is False or not (w.show_gauge or w.awg or layer_shows):
            g = ""
        on = w.show_color if w.show_color is not None else colors
        # (its color only on a wire labeled at all: a size of its own, its layer's label
        # shown, or its gauge Shown)
        color = (lay.wire_color or "") if lay is not None and on and (
            w.show_gauge or w.awg or layer_shows) else ""
        got = of.get(w.id, [])
        if not g and not color:
            assert not got, "wire %s (gauge %s, color %s) labeled %r" % (
                w.id, w.show_gauge, w.show_color, got)
            CHECKED["gauge labels: a wire with nothing to show has none"] += 1
            continue
        for text in got:
            if g:
                assert text == gauge_text(g) or text.startswith(gauge_text(g) + " "), \
                    "wire %s's label %r, not its gauge %s" % (w.id, text, gauge_text(g))
            else:
                assert "AWG" not in text and "kcmil" not in text, \
                    "wire %s's gauge is off, its label %r" % (w.id, text)
            if color:
                # (the colors after its gauge, or the whole label with none: 'ORG, YEL' read
                # as 'YEL' alone, seed 11212, step 1341)
                cols = text[len(gauge_text(g)):].strip() if g else text
                assert color in cols.split(", "), \
                    "wire %s's label %r without its color %s" % (w.id, text, color)
        CHECKED["gauge labels as each wire's choices say"] += 1


def _through_own_terminal(e, q, p0, p1):
    """(0.36.11) Is pin q of e a strip terminal's (two pins, a TERM attribute), with the old
    wire p0 ending on it and the new one p1 running on straight past it along the old end's
    leg, touching the terminal's other pin nowhere? Worked out from the points alone."""
    d = e.defn
    if d is None or d.kind != "symbol" or len(d.pins) != 2 or \
            not any(a.get("attr") == "TERM" for a in d.attr_texts):
        return False
    other = [x for _n, x in e.pin_points() if G.dist(x, q) > 1e-6]
    if len(other) != 1 or any(G.dist_to_segment(other[0], a, b) <= 1e-6
                              for a, b in zip(p1, p1[1:])):
        return False
    for j, k in ((0, 1), (-1, -2)):
        if G.dist(p0[j], q) > 1e-6 or len(p0) < 2 or len(p1) < 2:
            continue
        prev, end = p0[k], p1[j]
        # (the old leg into the pin, carried on: the same corner before it, the new end past
        # the pin on that line)
        if G.dist(p1[k], prev) <= 1e-6 and G.dist_to_segment(q, prev, end) <= 1e-6 and \
                G.dist(prev, end) > G.dist(prev, q) + 1e-6:
            return True
    return False


def moved_names(ents):
    """What a move keeps of ents' block references: (block, the name of an off-sheet
    connector or fan marker, a typed tag, the device's id); an automatic tag is left out (it
    follows the page and order it lands in)."""
    out = []
    for e in ents:
        if not isinstance(e, M.Insert):
            continue
        link = e.defn is not None and e.defn.wiring == "link"
        typed = e.attrs.get("TAG_LOCK") == "1"
        out.append((e.block, (e.attrs.get("TAG") or "") if link or typed else "",
                    e.attrs.get("DEV") or ""))
    return out


def cable_ends_paired(project):
    """A cable's conductor shown on exactly two fan markers, each named automatically (the
    cable's name, a dash and something) and the only marker of its name, has one name on
    both: the two are one wire (the owner's project, Dec 13 2026: ends typed to match kept
    the names CABLE1-1 and CABLE1-1A, so Check project listed both as having no other end).
    Worked out from the markers' attributes, not from fans.py."""
    names, conds = {}, {}
    for s in project.sheets:
        for e in s.inserts():
            if e.block != "Fan in/out marker":
                continue
            tag = (e.attrs.get("TAG") or "").strip().upper()
            cable = (e.attrs.get("CABLE") or "").strip().upper()
            cond = (e.attrs.get("COND") or "").strip()
            if tag:
                names[tag] = names.get(tag, 0) + 1
            if tag and cable and cond:
                conds.setdefault((cable, cond), []).append(tag)
    for (cable, cond), tags in conds.items():
        if len(tags) != 2 or not all(t.startswith(cable + "-") and names[t] == 1 for t in tags):
            continue
        assert tags[0] == tags[1], "cable %s's conductor %s is on two markers named %s and %s" \
            % (cable, cond, tags[0], tags[1])
    if conds:
        CHECKED["cable ends: one conductor, one name"] += 1


def jackets_agree(project):
    """Every cable's jackets (0.37.7) show one type, and the locations of the sheets they are
    on, in the sheets' order, each once ("MCP - FIELD"): worked out here from the jackets and
    the sheets, not from fans.py. (One a sheet is checked where Fan in/out and the arrows
    place them, fan_lines and op_cable_arrows: a circuit inserted or a copy pasted can bring
    another, as the user asked.)"""
    by = {}
    for s in project.sheets:
        for e in s.inserts():
            if e.block == "Cable jacket":
                by.setdefault(e.attrs.get("CABLE", "").strip().upper(), []).append((s, e))
    for name, got in by.items():
        types = {e.attrs.get("CTYPE", "") for _s, e in got}
        assert len(types) == 1, "cable %s's jackets show types %r" % (name, sorted(types))
        locs = []
        for s in project.sheets:
            if any(sh is s for sh, _e in got):
                loc = (s.location or "").strip()
                if loc and loc not in locs:
                    locs.append(loc)
        want = " - ".join(locs)
        for s, e in got:
            assert e.attrs.get("CLOCS", "") == want, \
                "cable %s's jacket shows %r, not %r" % (name, e.attrs.get("CLOCS", ""), want)
        CHECKED["cable jackets: one type, the locations"] += 1


def marker_jacket(sheet, m, tol=1e-6):
    """The jacket a Fan in/out marker's conductor line leads to on sheet, end to end through
    lines and polylines, or None. Worked out here, not from fans.py: from the marker's pin
    along the lines whose ends meet, to a jacket's end (its place and JACKET_L along its
    angle)."""
    from kanzonascad import fans, model as M

    def ends_of(e):
        if isinstance(e, M.Wire):
            return None
        if isinstance(e, M.Line):
            return [e.p1, e.p2]
        if isinstance(e, M.Polyline) and len(e.points) >= 2:
            return [e.points[0], e.points[-1]]
        return None

    def at(a, b):
        return math.hypot(a[0] - b[0], a[1] - b[1]) <= tol
    jends = []
    for j in sheet.inserts():
        if j.block == fans.JACKET:
            r = math.radians(j.angle)
            jends.append((j, [j.pos, (j.pos[0] + math.cos(r) * fans.JACKET_L,
                                      j.pos[1] + math.sin(r) * fans.JACKET_L)]))
    if not jends:
        return None
    seen = set()
    todo = [q for _n, q in m.pin_points()]
    while todo and len(seen) < 400:
        q = todo.pop()
        hit = [j for j, es in jends if any(at(x, q) for x in es)]
        if hit and seen:
            return hit[0]
        for o in sheet.query_point(q, tol):
            es = ends_of(o)
            if es is None or o.id in seen:
                continue
            for k, x in enumerate(es):
                if at(x, q):
                    seen.add(o.id)
                    todo.append(es[1 - k])
    return None


def markers_follow_jackets(project):
    """Every Fan in/out marker whose conductor's line leads to a jacket (marker_jacket)
    carries that jacket's cable (0.39.1, the owner's CABLE4 markers under a CABLE5 jacket)."""
    from kanzonascad import fans
    n = 0
    for s in project.sheets:
        for m in s.inserts():
            if m.block != fans.MARKER:
                continue
            found = marker_jacket(s, m)
            if found is None:
                continue
            want = (found.attrs.get("CABLE") or "").strip().upper()
            have = (m.attrs.get("CABLE") or "").strip().upper()
            if want and have != want:
                raise AssertionError("marker %s of cable %s goes into the jacket of cable %s" % (
                    m.attrs.get("TAG"), have, want))
            n += 1
    CHECKED["markers carry their jacket's cable"] += n


# ---- words of a note in their own styles (#77) ----------------------------------------------
def note_styles(e):
    """Each of a note's characters' style, from its marks (worked out here)."""
    out = [e.style] * len(e.text)
    for a, b, st in e.marks:
        for i in range(a, b):
            out[i] = st
    return out


def marks_of(styles, base):
    out = []
    for i, st in enumerate(styles):
        if st == base:
            continue
        if out and out[-1][1] == i and out[-1][2] == st:
            out[-1][1] += 1
        else:
            out.append([i, i + 1, st])
    return out


def note_words(e):
    """A note's words in a style of their own: [(text, style)]."""
    return [(e.text[a:b], st) for a, b, st in e.marks]


def note_marks_right(e):
    """A note's marks as kept (inside its text, in order, apart, none empty or in its own
    style, touching ones of one style joined), and each of its characters drawn in its style:
    what it draws, read in order, is its text's characters (spaces and line ends aside)."""
    n, end, last = len(e.text), 0, None
    for a, b, st in e.marks:
        assert 0 <= a < b <= n and a >= end, "a note's marks out of order: %r" % e.marks
        assert st in M.STYLES and st != e.style, "a mark in the note's own style: %r" % e.marks
        assert not (a == end and st == last), "touching marks of one style: %r" % e.marks
        end, last = b, st
    styles = note_styles(e)
    want = [(c, styles[i]) for i, c in enumerate(e.text) if not c.isspace()]
    drawn = [(c, part.style) for part in e.parts() for c in part.text if not c.isspace()]
    assert drawn == want, "a note drawn as %r, not %r" % (
        "".join(c + (st and "<%s>" % st) for c, st in drawn[:60]),
        "".join(c + (st and "<%s>" % st) for c, st in want[:60]))
    if e.marks:
        CHECKED["note words drawn in their styles"] += 1


def pdf_pages(path, dpi=60):
    """An exported PDF's pages drawn as pictures (Qt's own PDF reader): [rows x columns x RGB]."""
    import numpy as np
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QImage
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    doc.load(path)
    out = []
    for i in range(doc.pageCount()):
        sz = doc.pagePointSize(i)
        img = doc.render(i, QSize(round(sz.width() * dpi / 72.0),
                                  round(sz.height() * dpi / 72.0)))
        img = img.convertToFormat(QImage.Format_RGB888)
        w, h, line = img.width(), img.height(), img.bytesPerLine()
        a = np.frombuffer(img.constBits(), np.uint8, count=h * line).reshape(h, line)
        out.append(a[:, :w * 3].reshape(h, w, 3).copy())
    doc.close()
    return out


def ink_apart(a, b):
    """How many pixels are inked in one picture and paper in the other (a line or text
    missing, or more of it): not the soft edges, nor where two lines cross in another order."""
    import numpy as np
    if a.shape != b.shape:
        return a.size
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    paper = (a > 235).all(axis=2) | (b > 235).all(axis=2)
    return int(((diff > 128) & paper).sum())


def pdf_texts(path):
    """Each page's texts, line by line (pypdf ends a line after a form, too)."""
    from pypdf import PdfReader
    return [[ln.strip() for ln in pg.extract_text().splitlines() if ln.strip()]
            for pg in PdfReader(path).pages]


def pdf_blocks_once(project, out, sheets=None):
    """(0.39.6) An exported PDF's blocks written once each, each copy placing its block's form
    (pdf_forms), draw the pages as the PDF drawn copy by copy did: every page alike, inked
    where it was and nowhere else, at a detail view's scale too, in black and in color; the
    same texts and cross-reference links; no placeholder picture left, no form written twice.
    Every block it can take is taken here (worth: always), the rule of when it pays aside."""
    from unittest import mock
    from pypdf import PdfReader
    from kanzonascad import fileio, pdf_forms
    sheets = list(sheets or project.sheets)
    stamp = mock.patch("kanzonascad.sheetframe.stamp_now", lambda: "12/18/2026 3:14 PM")
    for mono in (True, False):
        old = os.path.join(out, "blocks-old.pdf")
        new = os.path.join(out, "blocks-once.pdf")
        with stamp, mock.patch.object(pdf_forms, "available", lambda: False):
            fileio.export_pdf(project, old, sheets=sheets, mono=mono)
        with stamp, mock.patch.object(pdf_forms, "worth", lambda pieces, copies: True):
            fileio.export_pdf(project, new, sheets=sheets, mono=mono)
        a, b = pdf_pages(old), pdf_pages(new)
        assert len(a) == len(b) == len(sheets), (len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            n = ink_apart(x, y)
            assert n == 0, "PDF page %d (%s): %d pixels inked in one and not the other with " \
                "its blocks written once" % (i + 1, "black" if mono else "color", n)
        assert pdf_texts(old) == pdf_texts(new), "PDF texts changed with blocks written once"
        r = PdfReader(new)
        seen, forms = set(), {}
        for pg in r.pages:
            for _k, ref in (pg["/Resources"].get("/XObject") or {}).items():
                o = ref.get_object()
                if ref.idnum in seen:
                    continue
                seen.add(ref.idnum)
                if o.get("/Subtype") == "/Image":
                    assert not (o.get("/Height") == 1 and o.get("/Width", 0) >= pdf_forms.TAG_W), \
                        "a block's placeholder picture left in the PDF"
                elif o.get("/Subtype") == "/Form":
                    data = o.get_data()
                    assert data not in forms, "a block's form written twice"
                    forms[data] = ref.idnum
        if mono:
            pdf_links_right(project, new, sheets)
        CHECKED["PDF: blocks written once, drawn as before (%s)" % (
            "black" if mono else "color")] += 1
        if forms:
            CHECKED["PDF: blocks written once, some taken"] += 1


def _strictly_in(q, poly, tol=1e-6):
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        if ((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / ln <= tol:
            return False
    return True


def _on_some(q, segs, tol=1e-6):
    for a, b in segs:
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-18 else max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy)
                                                / L2))
        if math.hypot(a[0] + dx * t - q[0], a[1] + dy * t - q[1]) <= tol:
            return True
    return False


def _segs(parts):
    out = []
    for e in parts:
        if isinstance(e, M.Line):
            out.append((e.p1, e.p2))
        elif isinstance(e, M.Polyline):
            pts = e.points + ([e.points[0]] if e.closed else [])
            out += list(zip(pts, pts[1:]))
    return out


def rails_behind_right(view):
    """DIN rails drawn behind parts (0.39.8, railhide) on the sheet shown: each drawn by the
    view's renderer as a fresh one draws it (its chunk made again when a part moves onto, off
    or along it, though the part is in another chunk); and, worked out from the rail and each
    footprint's outline: no piece drawn strictly inside a printed outline, and every point of
    the rail clear of all of them still drawn."""
    from kanzonascad import railhide, render as R
    s = view.sheet()
    rails = [e for e in s.entities.values() if railhide.hides(e)]
    if not rails:
        return
    ren = view.renderer()
    ren._refresh()
    fresh = R.SheetRenderer(view.project, s, ren.pal.dark)

    def count(ch):
        return 0 if ch is None else sum(path.elementCount() for pl in ch.strokes.values()
                                        for path in pl.paths)
    layers = view.project.layers

    def prints(name):
        lay = layers.get(name)
        return lay is None or lay.printed()
    for r in rails:
        k = r.id // R.CHUNK
        ch = R._Chunk()
        fresh._fill_chunk(ch, [e for i, e in s.entities.items()
                               if i // R.CHUNK == k and not isinstance(e, M.WireCross)])
        assert count(ren.chunks.get(k)) == count(ch), \
            "the rail %d behind parts is drawn as it was before a part moved (%d path " \
            "elements, a fresh drawing %d)" % (r.id, count(ren.chunks.get(k)), count(ch))
        lay = layers.get(r.layer)
        if lay is not None and not lay.visible:
            continue
        outlines = [railhide.outline(f, prints) for f in railhide.covering(s, r)
                    if (layers.get(f.layer) is None or layers[f.layer].visible)]
        outlines = [o for o in outlines if o]
        shown = _segs(fresh._rail_shown(r))
        for a, b in shown:
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            assert not any(_strictly_in(m, o, 1e-5) for o in outlines), \
                "rail %d drawn inside a part's outline at %s" % (r.id, m)
        for a, b in _segs(r.parts()):
            for j in range(1, 8):
                q = (a[0] + (b[0] - a[0]) * j / 8, a[1] + (b[1] - a[1]) * j / 8)
                clear = all(not _strictly_in(q, o, -1e-5) for o in outlines)
                if clear:
                    assert _on_some(q, shown), \
                        "rail %d left out at %s, clear of every part" % (r.id, q)
        CHECKED["DIN rail behind parts drawn right"] += 1
        if outlines and len(shown) != len(_segs(r.parts())):
            CHECKED["DIN rail behind parts: a part over it"] += 1


def _torque_text(v, own):
    """A torque as the report must show it, worked out here: N·m to 2 places, lb-in to 1, in
    the unit it was typed in to 3, trailing zeros off."""
    s = "%.*f" % (3 if own else 2, v)
    return s.rstrip("0").rstrip(".") or "0"


def _torque_cells(r):
    """(N·m, lb-in) of a spec row (min, max, unit), as the report must show them."""
    k = 0.112984829                     # (N·m in 1 lbf·in, NIST SP 811 App. B)
    out = []
    for unit in ("Nm", "lbin"):
        def one(v):
            if r["unit"] == unit:
                return _torque_text(v, True)
            got = v * k if unit == "Nm" else v / k
            s = "%.*f" % (2 if unit == "Nm" else 1, got)
            return s.rstrip("0").rstrip(".") or "0"
        out.append(one(r["min"]) if r["max"] is None else
                   "%s-%s" % (one(r["min"]), one(r["max"])))
    return tuple(out)


def _expand_tags(cell):
    """The tags a report cell names: "TB1-1 to TB1-3, M1" as TB1-1, TB1-2, TB1-3, M1."""
    import re
    out = []
    for bit in [b for b in cell.split(", ") if b]:
        if " to " in bit:
            a, b = bit.split(" to ")
            ma, mb = re.match(r"^(.*?)(\d+)$", a), re.match(r"^(.*?)(\d+)$", b)
            assert ma and mb and ma.group(1) == mb.group(1), "torque report: run %r" % bit
            out += ["%s%d" % (ma.group(1), n) for n in range(int(ma.group(2)),
                                                            int(mb.group(2)) + 1)]
        else:
            out.append(bit)
    return out


def torque_report_right(project):
    """The torque report (0.40) worked out from every placed block: each tagged device,
    strip terminal (TB1-4) or panel part with specs listed once, with its own specs in both
    units (a footprint's only for a tag no schematic device with specs has; an extra part's
    footprint never), and nothing else."""
    from kanzonascad import strips, tags, torque
    sym, fp = {}, {}
    for s in project.sheets:
        for e in sorted(s.inserts(), key=lambda x: x.id):
            if e.defn is None or not (e.attrs.get("TORQUE") or "").strip():
                continue
            rows = torque.read(e.attrs)
            if not rows:
                continue
            if e.defn.kind == "symbol":
                if not (tags.is_device(e) or strips.is_terminal(e)):
                    continue
                into = sym
            else:
                if e.attrs.get("ADDON"):
                    continue
                into = fp
            tag = (e.attrs.get("TAG") or "").strip()
            if not tag or tag.endswith("?"):
                continue
            term = (e.attrs.get("TERM") or "").strip()
            if term:
                tag = "%s-%s" % (tag, term)
            into.setdefault(tag, [(r["pins"] or "All",) + _torque_cells(r) + (r["note"],)
                                  for r in rows])
    want = dict(fp)
    want.update(sym)
    head, body = torque.table(project)
    assert len(head) == 7, head
    got, cur = {}, None
    for row in body:
        if row[0]:
            cur = _expand_tags(row[0])
            for t in cur:
                assert t not in got, "the torque report lists %s twice" % t
                got[t] = []
        assert cur is not None, "the torque report starts with a line of no part"
        for t in cur:
            got[t].append((row[3], row[4], row[5], row[6]))
    off = sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))
    assert got == want, "the torque report %s, the drawing's specs %s" % (
        {k: got.get(k) for k in off}, {k: want.get(k) for k in off})
    CHECKED["torque report: every part's specs once, in both units"] += 1


def same_as_dxf(from_dxf, from_dwg):
    """Export to DWG (0.41): the objects the DWG reader gives back are those the DXF reader
    gives back from the same sheet's DXF, each as it is, but for its group (a DWG written by
    KanzonasCAD keeps none)."""
    def plain(ents):
        out = []
        for e in ents:
            d = e.to_dict()
            d.pop("id", None)
            d.pop("group", None)
            # (a layer's name doesn't depend on case in either file: a project's own "Border"
            # layer and the frame's BORDER are one layer, and a DWG names it as its layer
            # table does, a DXF's object as written on it; seed 4101, step 828)
            d["layer"] = (d.get("layer") or "").upper()
            out.append(repr(sorted((k, _rounded(v)) for k, v in d.items())))
        return collections.Counter(out)
    a, b = plain(from_dxf), plain(from_dwg)
    if a != b:
        raise AssertionError("Export to DWG: %d object(s) back only from the DXF, %d only from "
                             "the DWG; first: %s / %s" % (
                                 sum((a - b).values()), sum((b - a).values()),
                                 next(iter(a - b), "-")[:300], next(iter(b - a), "-")[:300]))


def _rounded(v):
    """Numbers to 7 places, in lists and dicts too: an angle in a DWG is kept in radians, so
    one in degrees can come back a last bit apart from the DXF's, which keeps the digits
    written (the sweep, seeds 10832 and 14405); a ten-millionth of a degree or an inch is far
    below anything drawn."""
    if isinstance(v, float):
        return round(v, 7) + 0.0
    if isinstance(v, (list, tuple)):
        return [_rounded(x) for x in v]
    if isinstance(v, dict):
        return {k: _rounded(x) for k, x in v.items()}
    return v


def _wire_runs(wires):
    """The circuit's wires (as saved: dicts with "points") in runs: two are one run when an
    end of one lies on the other (end to end, or a tee)."""
    pts = [[tuple(q) for q in d.get("points") or ()] for d in wires]
    up = list(range(len(wires)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for i, a in enumerate(pts):
        for j, b in enumerate(pts):
            if i < j and a and b and any(
                    G.dist_to_segment(q, u, w) <= 1e-9 for q in (a[0], a[-1])
                    for u, w in zip(b, b[1:])) or i < j and a and b and any(
                    G.dist_to_segment(q, u, w) <= 1e-9 for q in (b[0], b[-1])
                    for u, w in zip(a, a[1:])):
                up[root(i)] = root(j)
    runs = {}
    for i, d in enumerate(wires):
        runs.setdefault(root(i), []).append(d)
    return list(runs.values())
