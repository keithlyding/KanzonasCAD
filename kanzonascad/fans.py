"""Fan in/out (the owner, Dec 2 2026: "I was going to do the fan in/out for the wires"): a
cable's conductors fanned out at each end. At one end each wire ends on a numbered marker,
the markers drawn converging on the cable's point; at the other end the same cable's markers
of the same numbers. A marker is a connector (wiring "link") named by its cable and number
(W2101-3): the two markers of one name are one wire, with one wire number through. They show
their number, not a cross-reference. The pull list gives their conductors the cable's name.
No Qt."""

import math
import re

from . import model as M

MARKER = "Fan in/out marker"


def is_marker(e):
    return isinstance(e, M.Insert) and e.block == MARKER


def name_of(cable, n):
    """A marker's name: its cable and conductor number (W2101-3)."""
    return "%s-%s" % (cable, n)


def cable_typed(ins, attrs):
    """attrs of a cable marker whose Cable was typed (the Properties panel or its window): the
    name in capitals, as Fan in/out gives it, and its name following when it was still the old
    cable's and its conductor's (W101-3 becomes W200-3; a name typed stays). Its other end
    pairs with it by Cable and Conductor (sync_conductors). Anything else: attrs as given."""
    if not is_marker(ins) or "CABLE" not in attrs:
        return attrs
    old = (ins.attrs.get("CABLE") or "").strip().upper()
    new = (attrs.get("CABLE") or "").strip().upper()
    if new == (attrs.get("CABLE") or "") and new == old:
        return attrs
    out = dict(attrs, CABLE=new)
    n = (attrs.get("COND") or ins.attrs.get("COND") or "").strip()
    tag = (attrs.get("TAG") or "").strip()
    if new and new != old and tag.upper() == (ins.attrs.get("TAG") or "").strip().upper() and \
            tag.upper() == name_of(old, n).upper():
        out["TAG"] = name_of(new, n)
    return out


def markers(project):
    """{cable: {conductor number: [(sheet, marker)]}} of the project's fan in/out markers."""
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if e.block != MARKER:
                continue
            cable = (e.attrs.get("CABLE") or "").strip().upper()
            n = (e.attrs.get("COND") or "").strip()
            # (a copy's name is left blank to type, as a connector's: tags.retag_copies)
            if cable and n and (e.attrs.get("TAG") or "").strip():
                out.setdefault(cable, {}).setdefault(n, []).append((s, e))
    return out


def next_cable(project, sheet):
    """The cable name offered: W, the sheet's page and the next two digits free (W2101 on page
    21), passing over the fan cables, cable marks and pull-list cable tags the project has."""
    used = set(markers(project))
    for c in (project.settings.get("cables") or {}).values():
        if isinstance(c, dict) and c.get("tag"):
            used.add(str(c["tag"]).strip().upper())
    from . import cablemarks
    used |= cablemarks.used_names(project)
    page = project.sheet_number(sheet) or "1"
    n = 1
    while ("W%s%02d" % (page, n)).upper() in used:
        n += 1
    return "W%s%02d" % (page, n)


def _near_end(w, q):
    """The end of wire w nearer q: (its point, the next point in from it)."""
    a, b = w.points[0], w.points[-1]
    if math.hypot(a[0] - q[0], a[1] - q[1]) <= math.hypot(b[0] - q[0], b[1] - q[1]):
        return a, w.points[1]
    return b, w.points[-2]


def ends(sheet, wires, q):
    """[(wire, its end nearer q)] of the wires to fan in toward the point q, in conductor order:
    as they read, top to bottom for wires running across to q, left to right for wires running
    up or down to it, whichever side q is on (the owner, Dec 13 2026: "the cable inverted my
    wire numbers on the destination side": numbered from the left-hand side going toward q,
    wires fanned out to the left of their cable, as where a cable arrives, were numbered from
    the bottom, so each took the number of the source's wire across from it). A wire with a
    marker on that end already is left out."""
    got = []
    for w in wires:
        if not isinstance(w, M.Wire) or len(w.points) < 2:
            continue
        p, _in = _near_end(w, q)
        if any(is_marker(e) and any(math.hypot(pp[0] - p[0], pp[1] - p[1]) <= 1e-6
                                    for _n, pp in e.pin_points())
               for e in sheet.query_point(p, 1e-6)):
            continue
        got.append((w, p))
    if not got:
        return []
    # (across the way the fan runs, way(): wires running across, the top first; running up
    # or down, the left first; the order in which they reach q's side doesn't matter)
    u = way(got, [], q) or (1.0, 0.0)
    if abs(u[0]) >= abs(u[1]):
        return sorted(got, key=lambda t: (-t[1][1], t[1][0]))
    return sorted(got, key=lambda t: (t[1][0], -t[1][1]))


class Middle(M.Entity):
    """The middle of the conductors' ends, offered as a Midpoint snap while Fan in/out asks
    for the cable's point (the owner, Dec 12 2026: "I can't get it to snap in the very middle
    of the wires"): halfway between the first and last end in conductor order. Snapping only:
    it has no line of its own, so it gives no Nearest or Intersection and is never drawn."""

    def __init__(self, a, b):
        super().__init__()
        self.mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)

    def _compute_bbox(self):
        x, y = self.mid
        return (x, y, x, y)

    def _compute_snaps(self):
        return [("mid", self.mid)]

    def distance(self, p):
        return math.hypot(p[0] - self.mid[0], p[1] - self.mid[1])

    def crosses(self, rect):
        return False

    def pieces(self):
        return []


def middle(items):
    """A Middle for items (ends(...) pairs and Stubs, in conductor order), or None for fewer
    than two."""
    pts = [x.end if isinstance(x, Stub) else x[1] for x in items]
    return Middle(pts[0], pts[-1]) if len(pts) >= 2 else None


STUB = 0.25        # paper inches: the wire out from a connector's pin to its marker
APART = 0.25       # paper inches at least between two markers of one connector
NEAR = 1.5         # a connector's pins: each within this many times the closest spacing


class Stub:
    """A conductor from a block's pin (the owner, Dec 3 2026: an IO-Link master's M12 port,
    its pins drawn in a square): a short wire from the pin to its marker on the cable's side
    of the connector, numbered by the pin's name. path: the wire's points, start to end;
    layer: the wire's; u: the way its marker's column faces (the way toward the cable's
    point), its line drawn on the same way."""

    def __init__(self, insert, name, path, layer, u=None):
        self.insert, self.name, self.path, self.layer, self.u = insert, name, path, layer, u
        self.start, self.end = path[0], path[-1]


def connector(insert, k):
    """The indexes in insert.pin_points() of the connector that pin k is in: pins no farther
    from one of them than NEAR times the spacing from pin k to the pin closest to it (an M12
    port's four or five pins, not the next port's; by index, as each port's pins may have the
    same names)."""
    pts = [p for _n, p in insert.pin_points()]
    if not 0 <= k < len(pts):
        return []
    p0 = pts[k]
    others = [math.hypot(p[0] - p0[0], p[1] - p0[1]) for i, p in enumerate(pts) if i != k]
    others = [d for d in others if d > 1e-9]
    if not others:
        return [k]
    reach = NEAR * min(others)
    got, todo = [k], [k]
    while todo:
        a = pts[todo.pop()]
        for i, p in enumerate(pts):
            if i not in got and math.hypot(p[0] - a[0], p[1] - a[1]) <= reach:
                got.append(i)
                todo.append(i)
    return sorted(got)


def pin_number(name):
    """The number a pin's name ends in ("3", "X01-3", "Pin 3": 3), or None."""
    m = re.search(r"(\d+)\s*$", str(name))
    return int(m.group(1)) if m else None


def _order(name):
    n = pin_number(name)
    return (n is None, n or 0, str(name))


def stubs(sheet, picks, q, layer, u=None):
    """[Stub] of the picked pins [(insert id, pin index)] of sheet, on layer, in the order of
    their numbers. Each connector's markers stand in a column on the cable's side of it (u:
    the way toward q, else axis() of the pins), APART on paper and at least STUB past its
    pins, in the order its pins come round to them, so no two wires cross; each pin's wire
    goes at 45 degrees toward its marker's line, then straight to it (the owner, Dec 4 2026:
    the wires out on the cable's side, not across the connector). Pins with a wire on them
    already are left out (their wire is the conductor: select it)."""
    from .wires import TOL
    by = {}
    for eid, k in picks:
        e = sheet.entities.get(eid)
        if isinstance(e, M.Insert):
            by.setdefault(eid, (e, []))[1].append(k)
    if u is None:
        pts = [sheet.entities[eid].pin_points()[k][1] for eid, ks in
               ((i, v[1]) for i, v in by.items()) for k in ks
               if 0 <= k < len(sheet.entities[eid].pin_points())]
        if not pts:
            return []
        u = axis(pts, q)
    v = (-u[1], u[0])
    A = lambda p: p[0] * u[0] + p[1] * u[1]
    B = lambda p: p[0] * v[0] + p[1] * v[1]
    at = lambda a, b: (a * u[0] + b * v[0], a * u[1] + b * v[1])
    k_ = sheet.k()
    gap, eps = APART * k_, 1e-9 * max(k_, 1.0)
    out = []
    for e, ks in by.values():
        pins = e.pin_points()
        ks = [k for k in ks if 0 <= k < len(pins)]
        if not ks:
            continue
        front = max(A(pins[k][1]) for k in ks)
        mid = sum(B(pins[k][1]) for k in ks) / len(ks)
        spread = max(abs(B(pins[k][1]) - mid) for k in ks)
        free = [k for k in ks if not any(isinstance(w, M.Wire) and w.touches(pins[k][1], TOL)
                                         for w in sheet.query_point(pins[k][1], TOL))]
        if not free:
            continue
        near = max(spread * 0.25, eps)
        up = [k for k in free if B(pins[k][1]) - mid > near]
        down = [k for k in free if mid - B(pins[k][1]) > near]
        middle = [k for k in free if k not in up and k not in down]
        # (round to the column: those going up in the order of their 45-degree lines, the
        # one nearer the column first; those going down the same way; so none cross)
        up.sort(key=lambda k: B(pins[k][1]) - A(pins[k][1]))
        down.sort(key=lambda k: -(B(pins[k][1]) + A(pins[k][1])))
        middle.sort(key=lambda k: -B(pins[k][1]))
        place = {}
        if middle:
            first = mid + gap * (len(middle) - 1) / 2
            for j, k in enumerate(middle):
                place[k] = first - j * gap
            top, bottom = max(place.values()), min(place.values())
        else:
            top = bottom = None
        last = top
        for k in up:
            b = B(pins[k][1])
            want = mid + gap / 2 if last is None else last + gap
            last = place[k] = max(want, b)
        last = bottom
        for k in down:
            b = B(pins[k][1])
            want = mid - gap / 2 if last is None else last - gap
            last = place[k] = min(want, b)
        col = max([front + STUB * k_] + [A(pins[k][1]) + abs(place[k] - B(pins[k][1]))
                                          for k in free])
        for k in sorted(free, key=lambda k: (_order(pins[k][0]), k)):
            n, p = pins[k]
            a0, b0 = A(p), B(p)
            turn = at(a0 + abs(place[k] - b0), place[k])
            out.append(Stub(e, n, _tidy([p, turn, at(col, place[k])], eps), layer, u))
    return out


def numbers(items, theirs=None):
    """The conductor numbers of items ((wire, end) or Stub, in order): the pins' own numbers
    when the conductors are all a connector's pins with numbers of their own; else theirs (the
    numbers the cable's other end has, other_end()) when it has as many; else 1, 2, 3..."""
    got = [pin_number(x.name) if isinstance(x, Stub) else None for x in items]
    if items and None not in got and len(set(got)) == len(got):
        return [str(n) for n in got]
    if theirs and len(theirs) == len(items):
        return list(theirs)
    return [str(i) for i in range(1, len(items) + 1)]


def other_end(project, cable):
    """The conductor numbers of cable's end already drawn (its numbers with one marker each),
    in the order ends() reads conductors: top to bottom when its markers lie one above another,
    left to right when side by side. [] when there are none, or they are on several sheets.
    The second end fanned takes them (the owner, Dec 13 2026: the source renumbered to letters
    and the destination fanned again numbered 1, 2, 3, so the two ends no longer matched and a
    number changed at one end had nothing to follow it at the other)."""
    got = markers(project).get(cable.strip().upper(), {})
    ms = [ms[0] for ms in got.values() if len(ms) == 1]
    if not ms or len({s.id for s, _e in ms}) > 1:
        return []
    xs = [e.pos[0] for _s, e in ms]
    ys = [e.pos[1] for _s, e in ms]
    if max(ys) - min(ys) >= max(xs) - min(xs):
        ms.sort(key=lambda t: (-t[1].pos[1], t[1].pos[0]))
    else:
        ms.sort(key=lambda t: (t[1].pos[0], -t[1].pos[1]))
    return [(e.attrs.get("COND") or "").strip() for _s, e in ms]


RUN = 0.5          # paper inches each conductor runs straight on from its marker at least
                   # (room for its wire number there, wirenums.labels) before curving in
CURVE = 8          # pieces at least of the polyline each conductor's curve is drawn with...
TURN = 8.0         # ... more where it bends: no two pieces' ways more than this many degrees
                   # apart at their ends
JACKET = "Cable jacket"     # the block drawn where the conductors come together (its outer
                            # sheath, hatched, with the cable's name and type)
JACKET_L = 0.75    # inches: the jacket's length...
JACKET_H = 0.125   # ... and width
TAIL = 0.5         # inches: the cable's one line drawn on past the jacket


def axis(points, q):
    """The way toward q from the middle of points, as a unit vector along x or y (whichever
    way q is farther off)."""
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    dx, dy = q[0] - cx, q[1] - cy
    if abs(dx) >= abs(dy):
        return (1.0 if dx >= 0 else -1.0, 0.0)
    return (0.0, 1.0 if dy >= 0 else -1.0)


def way(wire_ends, pins, q):
    """The way the fan runs toward q: the way the wires run out at their ends (wire_ends:
    [(wire, end)]) when they all run out one way, along x or y, and no pins are fanned with
    them; else axis() of the ends and pins."""
    if wire_ends and not pins:
        dirs = set()
        for w, p in wire_ends:
            _p, inner = _near_end(w, p)
            dx, dy = p[0] - inner[0], p[1] - inner[1]
            if abs(dx) > 1e-9 and abs(dy) <= 1e-9:
                dirs.add((1.0 if dx > 0 else -1.0, 0.0))
            elif abs(dy) > 1e-9 and abs(dx) <= 1e-9:
                dirs.add((0.0, 1.0 if dy > 0 else -1.0))
            else:
                dirs.add(None)
        if len(dirs) == 1 and None not in dirs:
            return dirs.pop()
    pts = [p for _w, p in wire_ends] + list(pins)
    return axis(pts, q) if pts else None


def routes(points, q, k, u=None):
    """[[point...]] a path from each of points (the markers) to q (the cable's point), drawn
    as a cable fans in (the owner, Dec 12 2026, from a drawing of a harness: "the wires are
    kind of wavy going in"): straight on the way toward q from its marker, RUN on paper past
    the farthest marker (k: the sheet's paper inch), so they all start curving level, then a
    smooth curve into q, arriving on the way toward q, as all the others do. None when q
    isn't ahead of the markers: then straight lines are drawn. u: the way toward q (else
    axis() of points)."""
    if not points:
        return []
    u = u or axis(points, q)
    v = (-u[1], u[0])
    A = lambda p: p[0] * u[0] + p[1] * u[1]
    B = lambda p: p[0] * v[0] + p[1] * v[1]
    at = lambda a, b: (a * u[0] + b * v[0], a * u[1] + b * v[1])
    eps = 1e-9 * max(k, 1.0)
    qa, qb = A(q), B(q)
    far = max(A(p) for p in points)
    front = far + RUN * k
    if qa - front <= eps:
        front = far             # (too near for the run: the curve starts at the markers)
    if qa - front <= eps:
        return None
    half = (qa - front) / 2.0
    out = []
    for p in points:
        b = B(p)
        path = [p] + [at(a_, b_) for a_, b_ in _curve(front, b, qa, qb, half)]
        path[-1] = q
        out.append(_tidy(path, eps))
    return out


def _curve(a0, b0, a1, b1, half):
    """[(a, b)] points along a cubic Bezier from (a0, b0) to (a1, b1), its ends' handles half
    along a: closer together where it bends more, no corner turning more than about TURN
    degrees (a fixed number of pieces left a corner of 74 degrees on a curve twenty times as
    far across as it is long)."""
    def pt(t):
        s_ = 1.0 - t
        return (s_ ** 3 * a0 + 3 * s_ * s_ * t * (a0 + half) + 3 * s_ * t * t * (a1 - half) +
                t ** 3 * a1, (s_ ** 3 + 3 * s_ * s_ * t) * b0 + (3 * s_ * t * t + t ** 3) * b1)

    def tangent(t):
        s_ = 1.0 - t
        return math.atan2(6.0 * s_ * t * (b1 - b0),
                          3 * s_ * s_ * half + 6 * s_ * t * (a1 - a0 - 2 * half) +
                          3 * t * t * half)
    ts = []

    def split(t0, t1, depth):
        if depth < 12 and abs(tangent(t1) - tangent(t0)) > math.radians(TURN):
            m = (t0 + t1) / 2.0
            split(t0, m, depth + 1)
            split(m, t1, depth + 1)
        else:
            ts.append(t1)
    for i in range(CURVE):
        split(i / float(CURVE), (i + 1) / float(CURVE), 0)
    return [pt(0.0)] + [pt(t) for t in ts]


def _tidy(path, eps):
    """path without repeated points or points in the middle of a straight run."""
    out = [path[0]]
    for x in path[1:]:
        if abs(x[0] - out[-1][0]) <= eps and abs(x[1] - out[-1][1]) <= eps:
            continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            ab, bx = math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(x[0] - b[0], x[1] - b[1])
            # (b off the line from a to x by less than eps, and between them)
            if abs((b[0] - a[0]) * (x[1] - b[1]) - (b[1] - a[1]) * (x[0] - b[0])) <= \
                    eps * (ab + bx) and \
                    (b[0] - a[0]) * (x[0] - b[0]) + (b[1] - a[1]) * (x[1] - b[1]) > 0:
                out[-1] = x
                continue
        out.append(x)
    return out


def items_way(items, q):
    """The way a fan of items (wire ends and Stubs) runs toward q: the way its Stubs' markers
    face, else way() of the wire ends. (Worked out again from the Stubs' pins alone, a pin
    with a wire already left out moved their middle, and with q about as far off both ways the
    lines ran up from markers facing right, back past them: the long battery, 0.34, seed 8212.)"""
    u = next((x.u for x in items if isinstance(x, Stub) and x.u is not None), None)
    return u or way([x for x in items if not isinstance(x, Stub)],
                    [x.start for x in items if isinstance(x, Stub)], q)


def place(ed, project, sheet, defn, items, q, cable, layer=None, jacket=None, theirs=None):
    """In edit ed: a marker of cable on each (wire, end) or Stub of items, numbered as
    numbers() says, and from each a line to q (the cable's point), as routes() draws them (a
    polyline each; straight lines when there isn't room), on layer (else the wire's); a
    Stub's wire drawn first, from its pin. jacket: the Cable jacket block, put at q facing on
    the way the fan runs (the cable's name and the type its other end's jacket has), with the
    cable's one line on past it (TAIL), on the conductors' layer; not when the sheet has a
    jacket of the cable already. theirs: the numbers the cable's other end has (other_end()).
    Returns [marker]."""
    defn = M.ensure_block(ed, project, defn)
    if "SYMBOLS" not in project.layers:
        ed.layer("SYMBOLS", None, M.Layer("SYMBOLS", M.ADAPTIVE).to_dict())
    cable = cable.strip().upper()
    tag_h = project.settings.get("tag_height") * project.text_factor(sheet, defn=defn)
    out = []
    u = items_way(items, q)
    paths = routes([x.end if isinstance(x, Stub) else x[1] for x in items], q, sheet.k(), u)
    for j, (x, n) in enumerate(zip(items, numbers(items, theirs))):
        if isinstance(x, Stub):
            w = ed.add(sheet, M.Wire(x.path, layer=x.layer))
            p = x.end
        else:
            w, p = x
        attrs = {"TAG": name_of(cable, n), "CABLE": cable, "COND": n}
        ins = M.Insert(defn.name, p, 0.0, 1.0, False, attrs, defn, tag_h,
                       layer="SYMBOLS")
        out.append(ed.add(sheet, ins))
        if paths is not None and len(paths[j]) > 2:
            ed.add(sheet, M.Polyline(paths[j], layer=layer or w.layer))
        elif math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-9:
            ed.add(sheet, M.Line(p, q, layer=layer or w.layer))
        line_layer = layer or w.layer
    if jacket is not None and items and u is not None and \
            not any(s is sheet for s, _j in jackets(project, cable)):
        # (one jacket of a cable on a sheet: one brought by its destination arrow, 0.37.7,
        # is where these conductors come together)
        jd = M.ensure_block(ed, project, jacket)
        at, ang = jacket_spot(q, u)
        attrs = {"CABLE": cable, "CTYPE": cable_type(project, cable)}
        ed.add(sheet, M.Insert(jd.name, at, ang, 1.0, False, attrs, jd, tag_h,
                               layer="SYMBOLS"))
        a = (q[0] + u[0] * JACKET_L, q[1] + u[1] * JACKET_L)
        ed.add(sheet, M.Line(a, (a[0] + u[0] * TAIL, a[1] + u[1] * TAIL), layer=line_layer))
    return out


def jacket_spot(q, u):
    """(insertion point, angle) of the jacket from q on the way u: across or up, so its name
    reads above it and its type below whichever way the cable runs (turned round, both were
    upside down under it)."""
    if abs(u[0]) >= abs(u[1]):
        ang = 0.0
    else:
        ang = 90.0
    back = (u[0] < 0) if ang == 0.0 else (u[1] < 0)
    return ((q[0] + u[0] * JACKET_L, q[1] + u[1] * JACKET_L) if back else q), ang


def is_jacket(e):
    return isinstance(e, M.Insert) and e.block == JACKET


def jackets(project, cable):
    """[(sheet, jacket)] of cable (its name, any case)."""
    c = cable.strip().upper()
    return [(s, e) for s in project.sheets for e in s.inserts()
            if is_jacket(e) and e.attrs.get("CABLE", "").strip().upper() == c]


def cable_type(project, cable):
    """The type a jacket of cable already shows (its other end's), else ""."""
    for _s, e in jackets(project, cable):
        t = e.attrs.get("CTYPE", "").strip()
        if t:
            return t
    return ""


def old_marker(defn):
    """A project's Fan in/out marker as it was before 0.37.6: a circle (it looked like a
    terminal, the owner, Dec 12 2026)."""
    return defn is not None and len(defn.entities) == 1 and \
        isinstance(defn.entities[0], M.Circle)


def unmatched(project, cable):
    """The conductor numbers of cable with a marker at one end only, and those with more than
    two: ([number...], [number...]) in number order."""
    got = markers(project).get(cable.strip().upper(), {})
    key = lambda n: (not n.isdigit(), int(n) if n.isdigit() else 0, n)
    return (sorted((n for n, ms in got.items() if len(ms) == 1), key=key),
            sorted((n for n, ms in got.items() if len(ms) > 2), key=key))


def sync_conductors(ed, project, upto=None):
    """In edit ed: a marker whose conductor number was changed (the owner, Dec 13 2026: "I
    changed the conductor numbers (to letters) on the source of a cable but they didn't change
    on the destination on another sheet") gives that number to its cable's markers of the old
    number at the other end (the conductors as markers() groups them). A marker still named by
    the old number (W2101-4) takes the name of the new one (W2101-A), unless another conductor
    of the cable has it already (then it keeps its old name, still one wire); a name typed
    instead stays. A marker whose Conductor or Cable was changed to those of the one marker
    waiting at the cable's other end joins it, as do the two left of a conductor when a marker
    is erased (join(): the owner's project, Dec 13 2026, one
    end lettered 1A, 2A, 1B, 2B, the other numbered 1, 2, 3, 4 by Fan in/out before 0.37.11;
    the numbers typed as letters kept their names, so the ends still didn't pair). upto: only
    ed's first ops so many (those before sync_cable_names: the markers it renamed are
    pair_left's), and no conductor paired that has a marker the later ops changed (an
    unnamed copy of the jacket's marker, renamed with the jacket, paired with the marker
    typed; the sweep, 0.40, seed 14101, step 2669)."""
    changed = {}
    touched = {}
    freed = set()
    came = {}
    for op in ed.ops[:upto]:
        if op[0] == "ent" and op[4] is None and isinstance(op[3], dict) and \
                op[3].get("block") == MARKER:
            # (one erased can leave its conductor on two markers that don't pair: a third at
            # one end, typed to that conductor after the end was taken, kept its old name; with
            # the end it doubled erased, it joins the other end. The battery, seed 10711)
            a = op[3].get("attrs") or {}
            cable, n = (a.get("CABLE") or "").strip().upper(), (a.get("COND") or "").strip()
            if cable and n:
                touched.setdefault((cable, n), set()).add(cable + "-")
            # (its name, shared with a marker of another cable, is that one's alone now: that
            # one's conductor may pair; W2-2 on a marker of W1 kept W2's G end and its other
            # end, named W2-2, apart, the long battery, 0.38, seed 11301, step 2251)
            t = (a.get("TAG") or "").strip().upper()
            if t:
                freed.add(t)
            continue
        if op[0] != "ent" or not isinstance(op[4], dict) or op[4].get("block") != MARKER:
            continue
        if not isinstance(op[3], dict):
            # (one added joins nothing by itself: a copy's name is cleared, and a copy of a
            # cable's only end is a second cable's, not its other end, the battery, seed
            # 37131; a cut pasted keeps its names, PasteCmd)
            continue
        a, b = op[3].get("attrs") or {}, op[4].get("attrs") or {}
        old, new = (a.get("COND") or "").strip(), (b.get("COND") or "").strip()
        cable = (b.get("CABLE") or "").strip().upper()
        was = (a.get("CABLE") or "").strip().upper()
        if old != new and old and new and cable:
            changed[(op[1], op[2])] = (cable, old, new, (a.get("TAG") or "").strip().upper())
        if (old != new or was != cable) and new and cable:
            touched.setdefault((cable, new), set()).update({cable + "-", was + "-"})
            came[(op[1], op[2])] = (was, old)
        if (old != new or was != cable) and old and was:
            # (and its old conductor, left on the other markers of its old cable, may pair now,
            # as when it is erased: a cable renamed on one sheet left its other sheet's two
            # markers of conductor 2, WR81733-1 and WR81733-2, apart; the long battery, 0.38,
            # seed 9981, step 294)
            touched.setdefault((was, old), set()).add(was + "-")
    if freed:
        for s in project.sheets:
            for e in s.inserts():
                if e.block == MARKER and (e.attrs.get("TAG") or "").strip().upper() in freed:
                    cable = (e.attrs.get("CABLE") or "").strip().upper()
                    n = (e.attrs.get("COND") or "").strip()
                    if cable and n:
                        touched.setdefault((cable, n), set()).add(cable + "-")
    if changed:
        _renumber(ed, project, changed)
    if touched:
        moved = set()
        if upto is not None:
            moved = {(op[1], op[2]) for op in ed.ops[upto:] if op[0] == "ent" and
                     isinstance(op[4], dict) and op[4].get("block") == MARKER}
        join(project, touched, lambda s, e: ed.change(s, e), moved, came)


def pair_left(ed, project, since):
    """In edit ed: the conductors that markers changed by ed's ops from since on (a jacket's
    Cable renamed, sync_cable_names) left behind on their old cable, joined where two markers
    are left of one (join()); the long battery, 0.38, seed 9981, step 294: WR81733 renamed on
    one sheet, the other sheet's two markers of conductor 2, WR81733-1 and WR81733-2, kept
    apart by the third, renamed. Returns how many markers were renamed."""
    touched = {}
    for op in ed.ops[since:]:
        if op[0] != "ent" or not isinstance(op[3], dict) or op[3].get("block") != MARKER:
            continue
        a = op[3].get("attrs") or {}
        b = (op[4] or {}).get("attrs") or {} if isinstance(op[4], dict) else {}
        was, old = (a.get("CABLE") or "").strip().upper(), (a.get("COND") or "").strip()
        if was and old and (was, old) != ((b.get("CABLE") or "").strip().upper(),
                                          (b.get("COND") or "").strip()):
            touched.setdefault((was, old), set()).add(was + "-")
    return join(project, touched, lambda s, e: ed.change(s, e)) if touched else 0


def _renumber(ed, project, changed):
    """sync_conductors' renumbering: changed {(sheet id, marker id): (cable, old number, new
    number, old name)}."""
    names = {}
    for s in project.sheets:
        for e in s.inserts():
            if e.block == MARKER and (e.attrs.get("TAG") or "").strip():
                names.setdefault((e.attrs.get("TAG") or "").strip().upper(), []).append((s, e))
    got = markers(project)
    for (sid, eid), (cable, old, new, tag) in changed.items():
        here = next(((s, e) for s in project.sheets if s.id == sid
                     for e in [s.entities.get(eid)] if e is not None), None)
        if here is None:
            continue
        pair = [(s, e) for s, e in got.get(cable, {}).get(old, ())
                if (s.id, e.id) not in changed] + [here]
        auto = name_of(cable, old).upper()
        name = name_of(cable, new)
        ids = {(s.id, e.id) for s, e in pair}
        taken = [x for x in names.get(name.upper(), ()) if (x[0].id, x[1].id) not in ids]
        for s, e in pair:
            e = s.entities.get(e.id, e)
            want = dict(e.attrs, COND=new)
            was = tag if (s.id, e.id) == (sid, eid) else (e.attrs.get("TAG") or "").strip().upper()
            if not taken and was == auto:
                want["TAG"] = name
            if want != e.attrs:
                ed.change(s, e.copy(attrs=want))


def join_waiting(project, put):
    """On opening a project saved before 0.37.12: every conductor's markers joined as join()
    does (the owner's project, Dec 13 2026: one end lettered 1A, 2A, 1B, 2B, the other
    numbered 1, 2, 3, 4 by Fan in/out before 0.37.11 and typed as letters, which kept the
    names CABLE1-1 to CABLE1-4; and three cables cut and pasted, their markers left with no
    name). put(sheet, marker) puts a renamed marker. Returns how many were renamed."""
    keys = {(cable, cond): {cable + "-"} for cable, conds in markers(project).items()
            for cond in conds}
    return join(project, keys, put)


def join(project, keys, put, skip=(), came=None):
    """A cable's conductor shown on exactly two markers, each with no name (a copy pasted:
    a pasted connector's name is cleared) or an automatic name (one of the prefixes given,
    cable-number) that no other marker shares, but not one name, gets its name on both, so the
    two pair as one wire. keys {(cable, conductor): {name prefix}}; put(sheet, marker) puts a
    renamed marker; skip {(sheet id, marker id)}: a conductor with one of them is left as it
    is; came {(sheet id, marker id): (cable, conductor) it had}: a conductor whose markers
    all came from one conductor together is left as it was, paired or not (its Cable typed on
    both, a named one and an unnamed one, they were apart and stay so; the nightly,
    202612203, step 2491). Returns how many markers were renamed."""
    names, ends = {}, {}
    for s in project.sheets:
        for e in s.inserts():
            if e.block != MARKER:
                continue
            t = (e.attrs.get("TAG") or "").strip().upper()
            if t:
                names[t] = names.get(t, 0) + 1
            key = ((e.attrs.get("CABLE") or "").strip().upper(),
                   (e.attrs.get("COND") or "").strip())
            if key in keys:
                ends.setdefault(key, []).append((s, e, t))
    n = 0
    for (cable, cond), got in ends.items():
        if len(got) != 2 or any((s.id, e.id) in skip for s, e, _t in got):
            continue
        if came and len({came.get((s.id, e.id)) for s, e, _t in got} - {None}) == 1 and \
                all((s.id, e.id) in came for s, e, _t in got):
            continue
        prefixes = [x for x in keys[(cable, cond)] if x != "-"]
        want = name_of(cable, cond)
        tags = [t for _s, _e, t in got]
        mine = sum(1 for t in tags if t == want.upper())
        if (tags[0] == tags[1] and tags[0]) or names.get(want.upper(), 0) > mine or not all(
                not t or (names.get(t, 0) == 1 and any(t.startswith(x) for x in prefixes))
                for t in tags):
            continue
        for s, e, t in got:
            if t != want.upper():
                put(s, e.copy(attrs=dict(e.attrs, TAG=want)))
                n += 1
    return n


def by_group(conns):
    """{wire group key: [cable]} of the fan markers among wirenums._assemble's off-sheet
    connectors conns ({name: [group key, [(sheet, connector id, block name, on a wire)]]}):
    the pull list names a conductor's cable by them."""
    out = {}
    for g, ends in conns.values():
        if g is None:
            continue
        for s, cid, block, _on in ends:
            if block != MARKER:
                continue
            e = s.entities.get(cid)
            cable = (e.attrs.get("CABLE") or "").strip().upper() if e is not None else ""
            got = out.setdefault(g, [])
            if cable and cable not in got:
                got.append(cable)
    return out


# ---- a cable carried to another sheet by source and destination arrows (0.37.7; the owner,
# Dec 13 2026: "I want to be able to do source and destinations, but I also want the cable
# with Hatch in all the information on it"; asked, one jacket on each page the cable is on,
# showing its name, type and the locations it runs between)

def jacket_ends(e):
    """The two ends of a jacket's box: where its conductors come together (its point) and
    where the cable's line leaves, in either order."""
    a = math.radians(e.angle)
    return [e.pos, (e.pos[0] + math.cos(a) * JACKET_L, e.pos[1] + math.sin(a) * JACKET_L)]


def _line_ends(e):
    if isinstance(e, M.Wire) or not isinstance(e, (M.Line, M.Polyline)):
        return None
    pts = [e.p1, e.p2] if isinstance(e, M.Line) else list(e.points)
    return pts if len(pts) >= 2 else None


def _at(a, b, tol):
    return math.hypot(a[0] - b[0], a[1] - b[1]) <= tol


def _touching(sheet, q, skip, tol=1e-6):
    """What else meets at q: lines and polylines ending there (not skip), wires touching it,
    pins on it, jackets' ends."""
    out = []
    for e in sheet.query_point(q, tol):
        if e.id == skip:
            continue
        ends = _line_ends(e)
        if ends is not None:
            if _at(ends[0], q, tol) or _at(ends[-1], q, tol):
                out.append(e)
        elif isinstance(e, M.Wire):
            if e.touches(q, tol):
                out.append(e)
        elif isinstance(e, M.Insert):
            if is_jacket(e) and any(_at(x, q, tol) for x in jacket_ends(e)) or \
                    any(_at(pp, q, tol) for _n, pp in e.pin_points()):
                out.append(e)
    return out


def cable_of(sheet, line, tol=1e-6):
    """The jacket a cable's line (a line or polyline, not a wire) leads back to, end to end
    through other lines and polylines, or None: the cable it carries on."""
    seen, todo = {line.id}, [line]
    while todo and len(seen) < 200:
        e = todo.pop()
        for q in (_line_ends(e)[0], _line_ends(e)[-1]):
            for o in _touching(sheet, q, e.id, tol):
                if is_jacket(o):
                    return o
                if o.id not in seen and _line_ends(o) is not None:
                    seen.add(o.id)
                    todo.append(o)
    return None


def jacket_of(sheet, marker, tol=1e-6):
    """The jacket a Fan in/out marker's conductor line leads to on its sheet, or None."""
    for _n, q in marker.pin_points():
        for o in sheet.query_point(q, tol):
            ends = _line_ends(o)
            if ends is not None and (_at(ends[0], q, tol) or _at(ends[-1], q, tol)):
                j = cable_of(sheet, o, tol)
                if j is not None:
                    return j
    return None


def cable_end(sheet, p, r, tol=1e-6, anywhere=True):
    """(cable name, (sheet, open end, direction out)) of the open end of a cable's line within
    r of p, where a source or destination arrow goes; None when there is none there.
    anywhere: else a click anywhere on the cable's line or jacket too (_cable_anywhere)."""
    best = None
    for e in sheet.query_point(p, r):
        ends = _line_ends(e)
        if ends is None:
            continue
        for q, inner in ((ends[0], ends[1]), (ends[-1], ends[-2])):
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d > r or (best is not None and d >= best[0]) or _touching(sheet, q, e.id, tol):
                continue
            j = cable_of(sheet, e, tol)
            if j is None:
                continue
            L = math.hypot(q[0] - inner[0], q[1] - inner[1]) or 1.0
            best = (d, j.attrs.get("CABLE", "").strip().upper(),
                    (sheet, tuple(q), ((q[0] - inner[0]) / L, (q[1] - inner[1]) / L)))
    if best is not None:
        return best[1:]
    return _cable_anywhere(sheet, p, r, tol) if anywhere else None


def _cable_anywhere(sheet, p, r, tol):
    """cable_end() for a click anywhere on a cable's line or on its jacket (the owner, Dec 13
    2026: "Can the source and destination detect that it's a cable?"): the open end of that
    cable's line, through the lines from the jacket, nearest p; None when the click is on no
    cable or its line has no open end."""
    j = None
    for e in sheet.query_point(p, r):
        if is_jacket(e) and e.distance(p) <= r:
            j = e
            break
        ends = _line_ends(e)
        if ends is not None and e.distance(p) <= r and not any(
                is_marker(o) for q in (ends[0], ends[-1])
                for o in _touching(sheet, q, e.id, tol)):
            # (not a conductor's line from its marker to the cable's point: a click there
            # is on the conductor)
            j = cable_of(sheet, e, tol)
            if j is not None:
                break
    if j is None:
        return None
    best = None
    seen, todo = set(), []
    for q in jacket_ends(j):
        for o in _touching(sheet, q, j.id, tol):
            if _line_ends(o) is not None and o.id not in seen:
                seen.add(o.id)
                todo.append(o)
    while todo and len(seen) < 200:
        e = todo.pop()
        ends = _line_ends(e)
        for q, inner in ((ends[0], ends[1]), (ends[-1], ends[-2])):
            more = _touching(sheet, q, e.id, tol)
            for o in more:
                if _line_ends(o) is not None and o.id not in seen:
                    seen.add(o.id)
                    todo.append(o)
            if more:
                continue
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if best is None or d < best[0]:
                L = math.hypot(q[0] - inner[0], q[1] - inner[1]) or 1.0
                best = (d, j.attrs.get("CABLE", "").strip().upper(),
                        (sheet, tuple(q), ((q[0] - inner[0]) / L, (q[1] - inner[1]) / L)))
    return best[1:] if best is not None else None


def arrive(ed, project, sheet, p, cable, jacket, layer):
    """In edit ed: where a cable arrives on sheet at p (its destination arrow's place), its
    line on to the right (TAIL) and its jacket past that, its point at the far end for Fan
    in/out there (the line alone on a sheet with a jacket of the cable already). Returns
    (sheet, p, direction out) for the arrow."""
    a = (p[0] + TAIL, p[1])
    q = (a[0] + JACKET_L, a[1])
    ed.add(sheet, M.Line(tuple(p), a, layer=layer))
    if any(s is sheet for s, _j in jackets(project, cable)):
        # (back on a sheet it has a jacket on already: one a sheet, the line alone)
        return sheet, tuple(p), (-1.0, 0.0)
    jd = M.ensure_block(ed, project, jacket)
    at, ang = jacket_spot(q, (-1.0, 0.0))
    attrs = {"CABLE": cable, "CTYPE": cable_type(project, cable)}
    tag_h = project.settings.get("tag_height") * project.text_factor(sheet, defn=jd)
    ed.add(sheet, M.Insert(jd.name, at, ang, 1.0, False, attrs, jd, tag_h, layer="SYMBOLS"))
    return sheet, tuple(p), (-1.0, 0.0)


def locations(got):
    """The locations a cable runs between, in the sheets' order ("MCP - FIELD"): those of
    the sheets of got, its [(sheet, jacket)] in sheet order."""
    from .pull import place_key
    out = {}
    for s, _e in got:
        loc = (s.location or "").strip()
        if loc and place_key(loc) not in out:   # (MCP and Mcp: one place)
            out[place_key(loc)] = loc
    return " - ".join(out.values())


def sync_jackets(ed, project):
    """In edit ed: every jacket of a cable showing the same type (one typed in this step
    wins, else the first given) and the locations the cable runs between (locations())."""
    changed = {}
    for op in ed.ops:
        if op[0] != "ent" or not isinstance(op[4], dict) or op[4].get("block") != JACKET:
            continue
        before = ((op[3] or {}).get("attrs") or {}).get("CTYPE", "")
        after = (op[4].get("attrs") or {}).get("CTYPE", "")
        if before != after:
            name = (op[4].get("attrs") or {}).get("CABLE", "").strip().upper()
            changed[name] = after
    by = {}
    for s in project.sheets:
        for e in s.inserts():
            if is_jacket(e):
                by.setdefault(e.attrs.get("CABLE", "").strip().upper(), []).append((s, e))
    for name, got in by.items():
        if name in changed:
            want = changed[name]
        else:
            want = next((e.attrs.get("CTYPE", "") for _s, e in got if e.attrs.get("CTYPE")), "")
        locs = locations(got)
        for s, e in got:
            if e.attrs.get("CTYPE", "") != want or e.attrs.get("CLOCS", "") != locs:
                ed.change(s, e.copy(attrs=dict(e.attrs, CTYPE=want, CLOCS=locs)))


def sync_cable_names(ed, project):
    """In edit ed: a jacket whose Cable was renamed renames its cable (the owner, Dec 14 2026,
    after CABLE4 named two cables): the cable's markers (a name still the cable's and its
    conductor, W101-3, follows; one typed stays), its other jackets and the arrows carrying it
    to other sheets (named by the cable). A name two cables share (a conductor with more than
    two markers: Check project's dup_cables) is renamed on the jacket's own sheet only: which
    of the far ends is this cable's can't be told."""
    renamed = []
    for op in list(ed.ops):
        if op[0] != "ent" or not isinstance(op[3], dict) or not isinstance(op[4], dict) or \
                op[4].get("block") != JACKET:
            continue
        old = ((op[3].get("attrs") or {}).get("CABLE") or "").strip()
        new = ((op[4].get("attrs") or {}).get("CABLE") or "").strip()
        if old and new and old.upper() != new.upper():
            renamed.append((op[1], old.upper(), new))
    if not renamed:
        return
    from .wirenums import ARROWS
    # (each marker's attributes as they were before this edit: a marker whose Cable was typed
    # renames its jacket in the same edit, and counted as it is now it was no longer the old
    # cable's, so a name two cables share read as one cable's and the other cable's markers
    # on other sheets were renamed too; the sweep, 0.40, seeds 13705 and 13709)
    was = {}
    for op in ed.ops:
        if op[0] == "ent" and isinstance(op[3], dict) and op[3].get("block") == MARKER:
            was.setdefault((op[1], op[2]), op[3].get("attrs") or {})
    for sid, old, new in renamed:
        conds = {}
        for s in project.sheets:
            for e in s.inserts():
                if e.block != MARKER:
                    continue
                a = was.get((s.id, e.id), e.attrs)
                n = (a.get("COND") or "").strip()
                if (a.get("CABLE") or "").strip().upper() == old and n and \
                        (a.get("TAG") or "").strip():
                    conds[n] = conds.get(n, 0) + 1
        shared = any(got > 2 for got in conds.values())
        sheets = [project.sheet_by_id(sid)] if shared else list(project.sheets)
        for s in sheets:
            if s is None:
                continue
            for e in list(s.inserts()):
                attrs = None
                if (is_marker(e) or is_jacket(e)) and \
                        (e.attrs.get("CABLE") or "").strip().upper() == old:
                    attrs = dict(e.attrs, CABLE=new)
                    n = (e.attrs.get("COND") or "").strip()
                    if is_marker(e) and (e.attrs.get("TAG") or "").strip().upper() == \
                            name_of(old, n).upper():
                        attrs["TAG"] = name_of(new, n)
                elif e.block in ARROWS and (e.attrs.get("TAG") or "").strip().upper() == old:
                    attrs = dict(e.attrs, TAG=new)
                if attrs is not None and attrs != e.attrs:
                    ed.change(s, e.copy(attrs=attrs))


def sync_marker_cables(ed, project):
    """In edit ed: a Fan in/out marker whose conductor's line leads into a jacket takes that
    jacket's cable (the owner, Dec 2026: markers CABLE4-1 to CABLE4-4 left under a jacket
    renamed CABLE5, joining CABLE4's ends on other sheets; Check project's cable_jacket found
    them, but each was put right by hand). Only the markers ed could have moved into another
    jacket (_markers_touched): not every marker of a sheet whenever a jacket's type or
    location changes (a type typed on one of 1,000 jackets took 2.9 s). Returns how many
    markers changed."""
    n = 0
    for s, ends, ms in _markers_touched(ed, project):
        n += _follow(s, ends, ms, lambda s, e: ed.change(s, e))
    return n


_PLACED = ("pos", "angle", "scale", "mirror")


def _markers_touched(ed, project):
    """[(sheet, its _Ends, [marker])] of the markers whose jacket edit ed could have changed, on sheets
    with markers: those it changed, and those reached through lines and polylines end to end
    from the ends of a line it moved (where they were and where they are; not one given only
    a group, layer or color) or of a jacket it put, erased, moved or gave another cable (not
    one given only another type or locations)."""
    marks, seeds = {}, {}
    for op in ed.ops:
        if op[0] != "ent":
            continue
        sid, old, new = op[1], op[3], op[4]
        for d in (old, new):
            if not isinstance(d, dict):
                continue
            if d.get("block") == MARKER:
                marks.setdefault(sid, set()).add(d.get("id"))
            elif d.get("kind") in ("line", "polyline"):
                pts = _dict_ends(d)
                if pts and _dict_ends(old if d is new else new) != pts:
                    seeds.setdefault(sid, []).extend(pts)
            elif d.get("block") == JACKET and not (
                    isinstance(old, dict) and isinstance(new, dict) and
                    all(old.get(k) == new.get(k) for k in _PLACED) and
                    (old.get("attrs") or {}).get("CABLE") == (new.get("attrs") or {}).get("CABLE")):
                a = math.radians(d.get("angle", 0.0))
                q = d["pos"]
                seeds.setdefault(sid, []).extend(
                    (q, (q[0] + math.cos(a) * JACKET_L, q[1] + math.sin(a) * JACKET_L)))
    out = []
    for sid in set(marks) | set(seeds):
        s = project.sheet_by_id(sid)
        if s is None or not any(is_marker(e) for e in s.inserts()):
            continue
        ends, found = _Ends(s), {}
        for i in marks.get(sid, ()):
            e = s.entities.get(i)
            if is_marker(e):
                found[e.id] = e
        found.update((e.id, e) for e in ends.markers_from(seeds.get(sid, ())))
        if found:
            out.append((s, ends, list(found.values())))
    return out


def _dict_ends(d):
    """The two ends of a line or polyline as written (Entity.to_dict), or None."""
    if not isinstance(d, dict) or d.get("kind") not in ("line", "polyline"):
        return None
    pts = [d["p1"], d["p2"]] if d.get("kind") == "line" else d.get("points") or []
    return [tuple(pts[0]), tuple(pts[-1])] if pts else None


class _Ends:
    """The places on a sheet where a marker's line can lead, read once for a pass of
    sync_marker_cables or follow_jackets: the ends of its lines and polylines, its jackets'
    ends and its markers' pins, as _touching finds them (within tol), without the spatial
    index: a fan's 1,000 curves all reach its jacket, so their boxes cover one another and
    every point there gave a thousand candidates."""

    def __init__(self, sheet, tol=1e-6):
        self.tol, self.grid, self.jackets = tol, {}, {}
        for e in sheet.entities.values():
            ends = _line_ends(e)
            if ends is not None:
                self._put(self.grid, ends[0], e)
                if not _at(ends[0], ends[-1], 0.0):
                    self._put(self.grid, ends[-1], e)
            elif is_jacket(e):
                for q in jacket_ends(e):
                    self._put(self.jackets, q, e)
            elif is_marker(e):
                for _n, q in e.pin_points():
                    self._put(self.grid, q, e)

    def _key(self, q):
        return (math.floor(q[0] / self.tol), math.floor(q[1] / self.tol))

    def _put(self, grid, q, e):
        grid.setdefault(self._key(q), []).append((tuple(q), e))

    def at(self, q, skip=None, grid=None):
        """What has a line end or pin (grid: self.jackets, a jacket end) within tol of q (not
        skip), once each."""
        grid = self.grid if grid is None else grid
        kx, ky = self._key(q)
        out, ids = [], set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for p, e in grid.get((kx + dx, ky + dy), ()):
                    if e.id != skip and e.id not in ids and _at(p, q, self.tol):
                        ids.add(e.id)
                        out.append(e)
        return out

    def jacket_of(self, marker):
        """jacket_of(sheet, marker) through these ends."""
        for _n, q in marker.pin_points():
            for o in self.at(q):
                if _line_ends(o) is not None:
                    j = self.cable_of(o)
                    if j is not None:
                        return j
        return None

    def cable_of(self, line):
        """cable_of(sheet, line) through these ends."""
        seen, todo = {line.id}, [line]
        while todo and len(seen) < 200:
            e = todo.pop()
            for q in (_line_ends(e)[0], _line_ends(e)[-1]):
                j = self.at(q, grid=self.jackets)
                if j:
                    return j[0]
                for o in self.at(q, e.id):
                    if o.id not in seen and _line_ends(o) is not None:
                        seen.add(o.id)
                        todo.append(o)
        return None

    def markers_from(self, points):
        """The markers whose pins are reached from points through lines and polylines meeting
        end to end (stopping at jackets, as cable_of does)."""
        seen, done, todo, out = set(), set(), [tuple(q) for q in points], []
        while todo:
            q = todo.pop()
            if self._key(q) in done:
                continue
            done.add(self._key(q))
            for o in self.at(q):
                if o.id in seen:
                    continue
                seen.add(o.id)
                if is_marker(o):
                    out.append(o)
                ends = _line_ends(o)
                if ends is not None:
                    todo.extend((tuple(ends[0]), tuple(ends[-1])))
        return out


def follow_jackets(sheets, put):
    """sync_marker_cables' work on every marker of these sheets (all of a project opened that
    was saved before 0.39.1). Returns how many markers changed."""
    return sum(_follow(s, _Ends(s), [e for e in s.inserts() if is_marker(e)], put)
               for s in sheets if any(is_marker(e) for e in s.inserts()))


def _follow(s, ends, markers, put):
    """Each of markers (on sheet s, its _Ends) in a jacket of another cable given the jacket's,
    put(sheet, marker). Its name follows as a jacket renamed renames it (sync_cable_names):
    one that was its old cable's and its conductor's (CABLE4-1 to CABLE5-1) takes the new
    one's; one typed, or none, stays (the ultra battery, seeds 39201 and 39307: an unnamed
    marker given a name here, left unnamed by a rename). Returns how many changed."""
    n = 0
    for e in markers:
        j = ends.jacket_of(e)
        if j is None:
            continue
        mine = (e.attrs.get("CABLE") or "").strip().upper()
        theirs = (j.attrs.get("CABLE") or "").strip().upper()
        if not theirs or mine == theirs:
            continue
        attrs = dict(e.attrs, CABLE=theirs)
        cond = (e.attrs.get("COND") or "").strip()
        tag = (e.attrs.get("TAG") or "").strip().upper()
        if mine and tag and tag == name_of(mine, cond).upper():
            attrs["TAG"] = name_of(theirs, cond)
        put(s, e.copy(attrs=attrs))
        n += 1
    return n


def marker_at(group):
    """(sheet, marker) of a Fan in/out marker that one of the wires of group, [(sheet, wire)],
    ends on (a wire going into a cable), or None."""
    from .wires import TOL
    for s, w in group:
        for q in (w.points[0], w.points[-1]):
            for e in s.query_point(q, TOL):
                if is_marker(e) and any(math.hypot(p[0] - q[0], p[1] - q[1]) <= TOL
                                        for _n, p in e.pin_points()):
                    return s, e
    return None


def touches_jackets(ed):
    """Whether edit ed changed a jacket, or a sheet (its location, its order): then
    sync_jackets."""
    for op in ed.ops:
        if op[0] == "ent":
            for d in (op[3], op[4]):
                if isinstance(d, dict) and d.get("block") == JACKET:
                    return True
        elif op[0] in ("meta", "sheet", "sheets", "order"):
            return True
    return False


def current_jacket(ed, project, lib_defn):
    """The project's Cable jacket block, put up to date from the library's lib_defn first
    when it lacks an attribute the library's has (a project from 0.37.6 had no locations
    line). None when neither has one."""
    got = M.project_block(project, JACKET, "symbol")
    if got is None or lib_defn is None:
        return got or lib_defn
    have = {a["attr"] for a in got.attr_texts}
    if any(a["attr"] not in have for a in lib_defn.attr_texts):
        ed.block(M.renamed_block(lib_defn, got.name))
        got = project.blocks[got.name]
    return got
