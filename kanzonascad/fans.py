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


STUB = 0.25        # paper inches: the wire out from a connector's pin to its marker
APART = 0.25       # paper inches at least between two markers of one connector
NEAR = 1.5         # a connector's pins: each within this many times the closest spacing


class Stub:
    """A conductor from a block's pin (the owner, Dec 3 2026: an IO-Link master's M12 port,
    its pins drawn in a square): a short wire out from the pin, away from the connector's
    middle, its marker on the far end and numbered by the pin's name. layer: the wire's."""

    def __init__(self, insert, name, start, end, layer):
        self.insert, self.name, self.start, self.end, self.layer = insert, name, start, end, layer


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


def stubs(sheet, picks, q, layer):
    """[Stub] of the picked pins [(insert id, pin index)] of sheet, each out from its
    connector's middle (the middle pin's toward q), STUB long on paper, on layer; in the order
    of their numbers. Pins with a wire on them already are left out (their wire is the
    conductor: select it)."""
    from .wires import TOL
    by = {}
    for eid, k in picks:
        e = sheet.entities.get(eid)
        if isinstance(e, M.Insert):
            by.setdefault(eid, (e, []))[1].append(k)
    out = []
    L = STUB * sheet.k()
    for e, ks in by.values():
        pins = e.pin_points()
        ks = [k for k in ks if 0 <= k < len(pins)]
        if not ks:
            continue
        cx = sum(pins[k][1][0] for k in ks) / len(ks)
        cy = sum(pins[k][1][1] for k in ks) / len(ks)
        far = max(math.hypot(pins[k][1][0] - cx, pins[k][1][1] - cy) for k in ks)
        middle = lambda p: math.hypot(p[0] - cx, p[1] - cy) <= max(far * 0.25, 1e-9)
        ring = [math.atan2(pins[k][1][1] - cy, pins[k][1][0] - cx) for k in ks
                if not middle(pins[k][1])]
        for k in sorted(ks, key=lambda k: (_order(pins[k][0]), k)):
            n, p = pins[k]
            if any(isinstance(w, M.Wire) and w.touches(p, TOL)
                   for w in sheet.query_point(p, TOL)):
                continue
            if middle(p):
                # (the middle pin: out between the others' wires, on the side of the cable)
                a = _between(ring, math.atan2(q[1] - p[1], q[0] - p[0]))
                dx, dy = math.cos(a), math.sin(a)
            else:
                dx, dy = p[0] - cx, p[1] - cy
            d = math.hypot(dx, dy)
            ux, uy = dx / d, dy / d
            end = (p[0] + ux * L, p[1] + uy * L)
            if middle(p):
                # (out far enough to clear the others' markers: on a sheet at a smaller scale
                # than its symbols, the port is small beside a stub, and the middle pin's
                # marker came 0.19" from a corner pin's, its tag over theirs; the long
                # battery, 0.32.1, seed 7203, step 427, 1:9)
                ends = [_end(pins[j][1], cx, cy, L) for j in ks
                        if j != k and not middle(pins[j][1])]
                gap = APART * sheet.k()
                t = L
                while t < 4 * L and any(math.hypot(end[0] - x, end[1] - y) < gap - 1e-9
                                        for x, y in ends):
                    t += L / 4
                    end = (p[0] + ux * t, p[1] + uy * t)
            out.append(Stub(e, n, p, end, layer))
    return out


def _end(p, cx, cy, L):
    """Where a pin's stub away from the connector's middle (cx, cy) ends, L long."""
    dx, dy = p[0] - cx, p[1] - cy
    d = math.hypot(dx, dy)
    return (p[0] + dx / d * L, p[1] + dy / d * L)


def _between(angles, toward):
    """The direction halfway between two neighbors of angles (radians round a point) nearest
    the direction toward; toward itself when there are none."""
    if not angles:
        return toward
    a = sorted(x % (2 * math.pi) for x in angles)
    mids = [(x + ((a[(i + 1) % len(a)] - x) % (2 * math.pi) or 2 * math.pi) / 2)
            for i, x in enumerate(a)]
    off = lambda m: abs((m - toward + math.pi) % (2 * math.pi) - math.pi)
    return min(mids, key=off)


def numbers(items):
    """The conductor numbers of items ((wire, end) or Stub, in order): the pins' own numbers
    when the conductors are all a connector's pins with numbers of their own, else 1, 2, 3...
    """
    got = [pin_number(x.name) if isinstance(x, Stub) else None for x in items]
    if items and None not in got and len(set(got)) == len(got):
        return [str(n) for n in got]
    return [str(i) for i in range(1, len(items) + 1)]


def place(ed, project, sheet, defn, items, q, cable, layer=None):
    """In edit ed: a marker of cable on each (wire, end) or Stub of items, numbered as
    numbers() says, and a line from each to q (the cable's point), on layer (else the
    wire's); a Stub's wire drawn first, from its pin. Returns [marker]."""
    defn = M.ensure_block(ed, project, defn)
    if "SYMBOLS" not in project.layers:
        ed.layer("SYMBOLS", None, M.Layer("SYMBOLS", M.ADAPTIVE).to_dict())
    cable = cable.strip().upper()
    tag_h = project.settings.get("tag_height") * sheet.k()
    out = []
    for x, n in zip(items, numbers(items)):
        if isinstance(x, Stub):
            w = ed.add(sheet, M.Wire([x.start, x.end], layer=x.layer))
            p = x.end
        else:
            w, p = x
        attrs = {"TAG": name_of(cable, n), "CABLE": cable, "COND": n}
        ins = M.Insert(defn.name, p, 0.0, 1.0, False, attrs, defn, tag_h,
                       layer="SYMBOLS")
        out.append(ed.add(sheet, ins))
        if math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-9:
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
