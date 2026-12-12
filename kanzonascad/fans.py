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
    21), passing over the fan cables and pull-list cable tags the project has."""
    used = set(markers(project))
    for c in (project.settings.get("cables") or {}).values():
        if isinstance(c, dict) and c.get("tag"):
            used.add(str(c["tag"]).strip().upper())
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
    from the left-hand side as seen going toward q (top to bottom for wires coming in from the
    left). A wire with a marker on that end already is left out."""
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
    cx = sum(p[0] for _w, p in got) / len(got)
    cy = sum(p[1] for _w, p in got) / len(got)
    dx, dy = q[0] - cx, q[1] - cy
    if math.hypot(dx, dy) < 1e-9:
        dx, dy = 1.0, 0.0
    side = (-dy, dx)                    # (the left-hand side going toward q)
    return sorted(got, key=lambda t: (-(t[1][0] * side[0] + t[1][1] * side[1]),
                                      t[1][0], t[1][1]))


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


def numbers(items):
    """The conductor numbers of items ((wire, end) or Stub, in order): the pins' own numbers
    when the conductors are all a connector's pins with numbers of their own, else 1, 2, 3...
    """
    got = [pin_number(x.name) if isinstance(x, Stub) else None for x in items]
    if items and None not in got and len(set(got)) == len(got):
        return [str(n) for n in got]
    return [str(i) for i in range(1, len(items) + 1)]


LANE = 0.125       # paper inches between two conductors' lines running side by side
RUN = 0.5          # paper inches each conductor runs straight on from its marker at least
                   # (room for its wire number there, wirenums.labels) before turning in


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
    as a cable fans in (the owner, Dec 4 2026: "go at 45s and straights ... Once the wires
    come together, then it looks like one wire after that"; not across the connector, round
    the outside of its pins): from its marker out sideways at 45 degrees to a lane of its own
    (only when another marker or lane is in its way: one beside it nearer the point), straight
    toward the point, then in at 45 degrees onto the line they all come together on, and on
    from there as one, to q (in at 45 degrees, or square when q is too far to one side). Lanes are LANE apart on paper (k: the sheet's paper inch). None
    when there isn't room for that between the markers and q: then straight lines are drawn.
    u: the way toward q (else axis() of points)."""
    if not points:
        return []
    u = u or axis(points, q)
    v = (-u[1], u[0])
    A = lambda p: p[0] * u[0] + p[1] * u[1]
    B = lambda p: p[0] * v[0] + p[1] * v[1]
    at = lambda a, b: (a * u[0] + b * v[0], a * u[1] + b * v[1])
    g, eps = LANE * k, 1e-9 * max(k, 1.0)
    qa, qb = A(q), B(q)
    mid = sum(B(p) for p in points) / len(points)
    lanes = {}
    order = sorted(range(len(points)), key=lambda i: (-A(points[i]), abs(B(points[i]) - qb)))
    # (in the way: the lanes taken, and the markers ahead, nearer the point; kept by g-wide
    # bucket, so a thousand conductors don't each look at all the others)
    taken = {}

    def put(x):
        taken.setdefault(math.floor(x / g), []).append(x)

    def clear(x):
        c = math.floor(x / g)
        return not any(abs(x - y) < g - eps for d in (-1, 0, 1) for y in taken.get(c + d, ()))
    # (lanes are only ever taken: a marker starting from the same place, the same way, as one
    # before goes on from the lane that one tried last, not from its own place again; the same
    # lanes, without each of a column of markers trying every lane the others took)
    tried = {}
    for i in order:
        b = B(points[i])
        side = b - mid if abs(b - mid) > eps else b - qb
        step = g if side >= 0 else -g
        lane = tried.get((b, step), b)
        while not clear(lane):
            lane += step
        tried[(b, step)] = lane
        lanes[i] = lane
        put(lane)
        put(b)
    lo, hi = min(lanes.values()), max(lanes.values())
    tb = min(max(qb, lo), hi)                   # (the line they come together on)
    out_end = {i: A(points[i]) + abs(lanes[i] - B(points[i])) for i in lanes}
    need = max(out_end[i] + abs(lanes[i] - tb) for i in lanes)
    last = qa - abs(qb - tb)                    # (from here in to q at 45 degrees)
    if need > last + eps:
        # (no room for that: the one line runs on level with q, then turns square into it)
        last = qa
    if need > last + eps:
        return None
    m = min(need + RUN * k, last)              # (where they all are one)
    out = []
    for i, p in enumerate(points):
        lane = lanes[i]
        path = [p, at(out_end[i], lane), at(m - abs(lane - tb), lane), at(m, tb),
                at(last, tb), q]
        out.append(_tidy(path, eps))
    return out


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


def place(ed, project, sheet, defn, items, q, cable, layer=None):
    """In edit ed: a marker of cable on each (wire, end) or Stub of items, numbered as
    numbers() says, and from each a line to q (the cable's point), as routes() draws them (a
    polyline each; straight lines when there isn't room), on layer (else the wire's); a
    Stub's wire drawn first, from its pin. Returns [marker]."""
    defn = M.ensure_block(ed, project, defn)
    if "SYMBOLS" not in project.layers:
        ed.layer("SYMBOLS", None, M.Layer("SYMBOLS", M.ADAPTIVE).to_dict())
    cable = cable.strip().upper()
    tag_h = project.settings.get("tag_height") * sheet.k()
    out = []
    u = items_way(items, q)
    paths = routes([x.end if isinstance(x, Stub) else x[1] for x in items], q, sheet.k(), u)
    for j, (x, n) in enumerate(zip(items, numbers(items))):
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
    return out


def unmatched(project, cable):
    """The conductor numbers of cable with a marker at one end only, and those with more than
    two: ([number...], [number...]) in number order."""
    got = markers(project).get(cable.strip().upper(), {})
    key = lambda n: (not n.isdigit(), int(n) if n.isdigit() else 0, n)
    return (sorted((n for n, ms in got.items() if len(ms) == 1), key=key),
            sorted((n for n, ms in got.items() if len(ms) > 2), key=key))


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
