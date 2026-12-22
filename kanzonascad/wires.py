"""How wires connect, worked out from the drawing (never stored, so it can't go stale). No Qt.

- A wire end connects to whatever sits at that point: a symbol pin, another wire's end, or
  the middle of another wire (a T, drawn with a dot).
- Moving a symbol drags the wire ends that sat on its pins (follow_pins, run at the end of
  every edit that moved a symbol), keeping the wires straight across / up and down.
- Placing a symbol on a wire cuts the wire between the symbol's pins (break_under).
"""

import math
import re

from . import geometry as G
from .model import Wire, Insert, wire_rank
from .trim import _poly_cum, _poly_param, _poly_piece

TOL = 1e-6


def _near(sheet, p, tol=TOL):
    return sheet.query((p[0] - tol, p[1] - tol, p[0] + tol, p[1] + tol))


def _same(a, b, tol=TOL):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def follow_pins(ed):
    """Stretch the wires whose ends sat on the pins of symbols this edit moved. Wires the
    edit changed itself (moved along with the symbol, say) are left as they are. Every end
    of a wire that moves is moved together (two symbols moved with a wire between them): a
    wire whose two ends move the same way just moves along, and one left with no length
    goes."""
    changed_by_user = {(sid, eid) for (sid, eid) in ed._seen}
    moves = {}                                  # (sheet id, wire id) -> (sheet, {end: point})
    for sheet, old_pins, new_pins in ed.pin_moves:
        for name, old in old_pins.items():
            new = new_pins.get(name)
            if new is None or _same(old, new):
                continue
            for e in _near(sheet, old):
                if not isinstance(e, Wire) or (sheet.id, e.id) in changed_by_user:
                    continue
                cur = sheet.entities.get(e.id)
                if cur is None:
                    continue
                for i in (0, -1):
                    if _same(cur.points[i], old):
                        moves.setdefault((sheet.id, e.id), (sheet, {}))[1].setdefault(i, new)
    # (the ends that follow too: one still where the pin was isn't met on the way)
    following = {}
    for (sid, eid), (_sheet, ends) in moves.items():
        following.setdefault(sid, set()).update(("end", eid, i) for i in ends)
    for (sid, eid), (sheet, ends) in moves.items():
        cur = sheet.entities.get(eid)
        if cur is None:
            continue
        if len(ends) == 2:
            d0 = (ends[0][0] - cur.points[0][0], ends[0][1] - cur.points[0][1])
            d1 = (ends[-1][0] - cur.points[-1][0], ends[-1][1] - cur.points[-1][1])
            if abs(d0[0] - d1[0]) <= TOL and abs(d0[1] - d1[1]) <= TOL:
                ed.change(sheet, cur.moved(d0[0], d0[1]))
                continue
        cur = stretch_ends(sheet, ed.project.settings, cur, ends, following[sid])
        if len(cur.points) < 2:
            ed.remove(sheet, eid)               # (both ends on one point: no wire left)
        else:
            ed.change(sheet, cur)


def _met(sheet, pts, wid, inner=True, where=False):
    """What a path for wire wid meets: {("pin", symbol id, pin name, its place among the
    symbol's pins)} for the symbol pins on it (each pin its own, two of one name too: a drive's
    two GND, the battery, seed 612, a wire on one GND dragged through the other), {("end", wire
    id, 0 or -1)} for the other wires' ends on it; inner: anywhere but its own two ends (where
    it is meant to join); where: {key: its point} instead."""
    ends = (pts[0], pts[-1]) if inner else ()
    out = {}
    for a, b in zip(pts, pts[1:]):
        for e in sheet.query((min(a[0], b[0]) - TOL, min(a[1], b[1]) - TOL,
                              max(a[0], b[0]) + TOL, max(a[1], b[1]) + TOL)):
            if isinstance(e, Insert):
                got = [(("pin", e.id, n, j), q) for j, (n, q) in enumerate(e.pin_points())]
            elif isinstance(e, Wire) and e.id != wid:
                got = [(("end", e.id, i), e.points[i]) for i in (0, -1)]
            else:
                continue
            for key, q in got:
                if key not in out and not any(_same(q, x) for x in ends) and \
                        G.dist_to_segment(q, a, b) <= TOL:
                    out[key] = q
    return out if where else set(out)


def _near_misses(sheet, pts, wid):
    """How many pins and other wires' ends a path for wire wid passes or stops just short
    of (nearer than PULL, farther than TOL), and how many of its own corners and ends stop
    just short of another wire: wires that look joined and aren't (the long battery, 0.31.3,
    seed 202611303, step 1016: an end dragged onto an end off the grid, its way round turned
    halfway, 0.0024" short of the next wire's end)."""
    n = 0
    for a, b in zip(pts, pts[1:]):
        for e in sheet.query((min(a[0], b[0]) - PULL, min(a[1], b[1]) - PULL,
                              max(a[0], b[0]) + PULL, max(a[1], b[1]) + PULL)):
            if isinstance(e, Insert):
                qs = [q for _n, q in e.pin_points()]
            elif isinstance(e, Wire) and e.id != wid:
                qs = [e.points[0], e.points[-1]]
            else:
                continue
            n += sum(1 for q in qs if TOL < G.dist_to_segment(q, a, b) < PULL)
    for p in pts:
        for o in sheet.query((p[0] - PULL, p[1] - PULL, p[0] + PULL, p[1] + PULL)):
            if isinstance(o, Wire) and o.id != wid:
                d = min(G.dist_to_segment(p, c, d) for c, d in zip(o.points, o.points[1:]))
                if TOL < d < PULL:
                    n += 1
    return n


def _overlaps(sheet, pts, wid):
    """How many runs of other wires lie along the path's own (drawn over one another, two
    wires look like one)."""
    return sum(1 for _o in along(sheet, pts, wid))


def joined(sheet, p, skip=(), tol=TOL):
    """The ids of the wires joined to point p through wires alone (end to end, or an end on
    another's middle; not through a symbol's pins): its circuit on the sheet, as drawn.
    skip: wire ids left out."""
    todo = [w for w in _near(sheet, p, tol)
            if isinstance(w, Wire) and w.id not in skip and w.distance(p) <= tol]
    out = {w.id for w in todo}
    while todo:
        w = todo.pop()
        ends = (w.points[0], w.points[-1])
        bb = w.bbox()
        for o in sheet.query((bb[0] - tol, bb[1] - tol, bb[2] + tol, bb[3] + tol)):
            if not isinstance(o, Wire) or o.id in out or o.id in skip:
                continue
            if any(o.distance(q) <= tol for q in ends) or \
                    any(w.distance(q) <= tol for q in (o.points[0], o.points[-1])):
                out.add(o.id)
                todo.append(o)
    return out


def along(sheet, pts, wid=None):
    """The other wires (not wid) with a run lying along the path's own for some length (drawn
    over one another, two wires look like one), once for each such run, in the path's
    order."""
    for a, b in zip(pts, pts[1:]):
        L = G.dist(a, b)
        if L <= TOL:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for o in sheet.query((min(a[0], b[0]) - TOL, min(a[1], b[1]) - TOL,
                              max(a[0], b[0]) + TOL, max(a[1], b[1]) + TOL)):
            if not isinstance(o, Wire) or o.id == wid:
                continue
            for c, d in zip(o.points, o.points[1:]):
                if G.dist_to_segment(c, a, b) > TOL and \
                        G.dist_to_segment(d, a, b) > TOL and \
                        G.dist_to_segment(a, c, d) > TOL:
                    continue
                # (along the same line: c and d both on it, and the two runs sharing a length)
                if abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) > TOL or \
                        abs((d[0] - a[0]) * uy - (d[1] - a[1]) * ux) > TOL:
                    continue
                t0, t1 = sorted(((c[0] - a[0]) * ux + (c[1] - a[1]) * uy,
                                 (d[0] - a[0]) * ux + (d[1] - a[1]) * uy))
                if min(t1, L) - max(t0, 0.0) > TOL:
                    yield o


def stretch_ends(sheet, settings, w, ends, skip=()):
    """Wire w with its ends moved (ends: {0 or -1: point}) as end_moved moves them, kept square,
    each kept from running through a symbol's pin or another wire's end w wasn't already on
    (_stretch_clear). settings: the project's (wire_around, wire_clear); skip: the other wires'
    ends moving in the same step, as _met names them ("end", wire id, 0 or -1)."""
    # (joined to already; but not what an end that moves leaves: stretched on past the pin it
    # was on, the wire ran through it, the sweep, 0.34, seeds 8104, 8203, 8303 (Stretch) and
    # 8206 (Scoot), as an end dragged by its grip, seed 8305)
    left = [w.points[i] for i, q in ends.items() if not _same(w.points[i], q)]
    met = {key for key, q in _met(sheet, w.points, w.id, inner=False, where=True).items()
           if not any(_same(q, x) for x in left)} | set(skip)
    for i, q in ends.items():
        if len(w.points) < 2:
            break
        w = _stretch_clear(sheet, settings, w, w.end_moved(i, q), i, q, met)
    return w


def _stretch_clear(sheet, settings, old, new, i, p, met, keep=None):
    """new (old with end i stretched to p, end_moved's way), or, when that runs through a
    symbol's pin or another wire's end it wasn't on (met: what old met), a way from p to the
    rest of the wire that doesn't (the long battery, 0.30.8, seed 202611303: a disconnect
    moved down and across left its wires jogged through the pins of the fuses and contactor
    below it, wiring three circuits into one). The ways tried, to the wire's next corner, the
    one after or the one after that (or its far end), the rest of it kept, in this order (the
    owner, Nov 2026: schematics stay square; a long way round is easier to see and put right
    than a slant): square ones (the one-corner ways, the jogs either way, and a run beside
    either end, a little way out, to come in from the side or go round); the ways round the
    symbols, as Wire draws them with wire_around on (here whatever that setting: a wire
    through a pin is never wanted), kept the project's wire_clear from them, then a grid step
    farther each time (wires of a bus moved together each find a way round of their own, side
    by side, not over the first one's); then square ways out beside both ends (from the
    moved end a little way out, along, and in a little way out beside the rest of the
    wire); then the shortest square way on the 1/8" grid that
    meets nothing new (grid_way; to the first three of those places only); then a straight
    slanted piece (the owner, Dec 2026: round the pins first, then slanted). Besides the
    wire's corners, each way may come back onto the wire at a pin or wire end it ran through
    on those runs. Taken: the one that joins nothing new, then stops just short of nothing
    (_near_misses), then lies along no other wire, then is square, then crosses no symbol,
    then the first of those kinds, then the shortest with the fewest corners. When every way
    joins something it stays new, as before (a move isn't refused: the symbol goes where it
    was put). keep: when given, a way it says no to (path: from the wire's end 0, as it
    would be written) isn't taken (a dragged run's leg: none turning back along the run).
    With no keep (old and new the whole wire), nor is a way that leaves a pin or a wire's
    end old had and new still has (keeps: a pin on the wire's middle loses its wire; keep
    says so for a dragged run's leg, run_legs_clear)."""
    from .model import _unfolded
    if len(new.points) < 2:
        return new
    joins = bool(_met(sheet, new.points, new.id) - met)
    misses = _near_misses(sheet, new.points, new.id)
    if not joins and not misses:
        return new
    held = []
    if keep is None:
        held = _held(sheet, old, new.points)
        keep = _keeping(held)
    pts = [tuple(q) for q in old.points]
    if i != 0:
        pts.reverse()
    k = sheet.k()
    # (a grid step out too: a pin with little room before what the wire must keep (a terminal
    # 1/16" from its next pin, under a dragged run whose other wire's end holds it, the
    # battery, seed 610), reached from its outer side a grid step out)
    out = sorted({round(d, 9) for d in (0.125, 0.25, 0.5, 1.0, 0.125 * k, 0.25 * k, 0.5 * k,
                                        k)})
    try:
        clear = float(settings.get("wire_clear", CLEAR))
    except (TypeError, ValueError):
        clear = CLEAR
    clear = clear if clear > 0 else CLEAR
    anchors = [(pts[j], pts[j + 1:]) for j in range(1, min(len(pts), 4))]
    # (and the pins and wire ends old ran through on those runs, so a way can come back onto
    # the wire there: a pin on its middle it must keep, with no clear way to its next corner,
    # the long battery, 0.31.3, seed 202611305, step 11: breakers piled on one another)
    on_old = list(_met(sheet, old.points, old.id, where=True).values())
    for j in range(min(len(pts) - 1, 3)):
        u, v = pts[j], pts[j + 1]
        inner = sorted((G.dist(u, q), q) for q in on_old
                       if G.dist_to_segment(q, u, v) <= TOL and not _same(q, u) and
                       not _same(q, v))
        anchors += [(tuple(q), pts[j + 1:]) for _d, q in inner]
    # (and in at the first point it must keep, another wire's end or a pin on its middle: every
    # way in at a corner past it leaves it (the battery, seed 566, steps 31 and 352: a fuse
    # moved across another one, a terminal moved past a resistor's pin, their wires' other
    # ends with a wire's end on them; the only ways kept ran straight through the pins))
    first = _first_held(pts, held)
    if first is not None:
        anchors.append(first)

    def square():
        for a, rest in anchors:
            ys = [p[1], a[1], (p[1] + a[1]) / 2] + [y + s * d for y in (a[1], p[1])
                                                    for d in out for s in (1, -1)]
            xs = [p[0], a[0], (p[0] + a[0]) / 2] + [x + s * d for x in (a[0], p[0])
                                                    for d in out for s in (1, -1)]
            for y in ys:
                yield [(p[0], y), (a[0], y), a], rest
            for x in xs:
                yield [(x, p[1]), (x, a[1]), a], rest

    def around():
        for n in range(4):
            for a, rest in anchors:
                for h in (True, False):
                    yield route_around(sheet, p, a, route(p, a, h), clear + n * 0.125), rest

    def sides():
        # (out beside both ends: from p a little way out, along, and in a little way out beside
        # a; the long battery, 0.33, seed 6743, step 373: an overload turned half round far
        # off, its T2 right over the L2 its wire comes back to, every one-corner way into L2
        # through T2 and the way round them none)
        steps = [s * d for d in out for s in (1, -1)]
        for a, rest in anchors:
            for dx in steps:
                for dy in steps:
                    x, y = p[0] + dx, a[1] + dy
                    yield [(x, p[1]), (x, y), (a[0], y), a], rest
                    x, y = a[0] + dx, p[1] + dy
                    yield [(p[0], y), (x, y), (x, a[1]), a], rest

    def grid():
        for a, rest in anchors[:3]:
            way = grid_way(sheet, p, a, old.id, met)
            if way is not None:
                yield way, rest

    def slanted():
        for a, rest in anchors:
            yield [a], rest

    def score(w, kind, cost):
        q = w.points
        x0, y0, x1, y1 = w.bbox()
        boxes = _boxes(sheet, (x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL), k)
        inside = any(G.segment_hits_rect(u, v, (bb[0] + TOL, bb[1] + TOL, bb[2] - TOL,
                                                bb[3] - TOL))
                     for u, v in zip(q, q[1:]) for _e, bb in boxes)
        slant = any(abs(u[0] - v[0]) > TOL and abs(u[1] - v[1]) > TOL
                    for u, v in zip(q, q[1:]))
        return (len(_met(sheet, q, w.id) - met), _near_misses(sheet, q, w.id),
                _overlaps(sheet, q, w.id), slant, inside, kind, cost)
    seen = set()
    best, got = None, new
    # (kind by kind, so a way round is only looked for when no simple square way is clear;
    # within a kind the cheapest first: the first clear all round ends the search)
    for kind, ways in enumerate((square, around, sides, grid, slanted)):
        cands = []
        for piece, rest in ways():
            path = _unfolded([p] + list(piece) + list(rest))
            if len(path) < 2:
                continue
            if i != 0:
                path.reverse()
            key = tuple(tuple(q) for q in path)
            if key in seen:
                continue
            seen.add(key)
            if not keep(path):
                continue
            cands.append((sum(G.dist(u, v) for u, v in zip(path, path[1:])) +
                          BEND * k * (len(path) - 2), path))
        for cost, path in sorted(cands, key=lambda c: c[0]):
            cand = old.copy(points=path)
            sc = score(cand, kind, cost)
            if best is None or sc < best:
                best, got = sc, cand
            if sc[:5] == (0, 0, 0, False, False):
                break
        if best is not None and best[:5] == (0, 0, 0, False, False):
            break
    if best is None or best[0] > 0 or (not joins and best[1] >= misses):
        return new
    return got


def _points_of(sheet, keys):
    """Where the things _met names are now: {key: point}."""
    out = {}
    for key in keys:
        e = sheet.entities.get(key[1])
        if key[0] == "pin" and isinstance(e, Insert):
            pins = e.pin_points()
            if key[3] < len(pins):
                out[key] = pins[key[3]][1]
        elif key[0] == "end" and isinstance(e, Wire) and e.points:
            out[key] = tuple(e.points[key[2]])
    return out


GRID_NODES = 20000  # (a grid way is looked for on at most this many crossings: else none)


def grid_way(sheet, p, a, wid, met):
    """The corner points (from p, a last) of the shortest square way from p to a, with the
    fewest corners, on the 1/8" grid through p and a, that passes no symbol pin and no other
    wire's end but those in met (what the wire met already: on them it may), comes no nearer
    than PULL to any of them without being on it, turns or ends on no other wire and lies along
    none; None when there is none in the area round them (2" more each way) or that area is too
    big to search. The last resort before a slanted piece for a stretched or dragged wire, when
    no plain square way and no way round the symbols is clear (the long battery, 0.31.3, seed
    202611305, step 2247: a contact moved into a tangle of wires and pins)."""
    import heapq
    from bisect import bisect_left, bisect_right
    k = sheet.k()
    g, pad = 0.125 * k, 2.0 * k
    x0, y0 = min(p[0], a[0]) - pad, min(p[1], a[1]) - pad
    x1, y1 = max(p[0], a[0]) + pad, max(p[1], a[1]) + pad

    def lattice(lo, hi, vs):
        out = set()
        for v in vs:
            i0, i1 = math.ceil((lo - v) / g - 1e-9), math.floor((hi - v) / g + 1e-9)
            if (i1 - i0) * len(vs) > 2 * math.sqrt(GRID_NODES):
                return None
            out.update(round(v + i * g, 9) for i in range(i0, i1 + 1))
        return sorted(out)
    xs = lattice(x0, x1, {p[0], a[0]})
    ys = lattice(y0, y1, {p[1], a[1]})
    if xs is None or ys is None or len(xs) * len(ys) > GRID_NODES:
        return None
    region = (x0 - PULL, y0 - PULL, x1 + PULL, y1 + PULL)
    near_ok = list(_points_of(sheet, met).values()) + [tuple(p), tuple(a)]
    pts, segs = [], []                  # (points to keep off (allowed: on it), other wires' runs)
    for e in sheet.query(region):
        if isinstance(e, Insert):
            pts += [(q, any(_same(q, m) for m in near_ok)) for _n, q in e.pin_points()]
        elif isinstance(e, Wire) and e.id != wid:
            pts += [(tuple(q), any(_same(q, m) for m in near_ok))
                    for q in (e.points[0], e.points[-1])]
            segs += list(zip(e.points, e.points[1:]))
    # (per grid line, the points within PULL of it and the other wires' runs along it)
    rows = {j: [] for j in range(len(ys))}
    cols = {i: [] for i in range(len(xs))}
    for q, ok in pts:
        for j in range(bisect_left(ys, q[1] - PULL), bisect_right(ys, q[1] + PULL)):
            rows[j].append((q[0], ok and abs(ys[j] - q[1]) <= TOL))
        for i in range(bisect_left(xs, q[0] - PULL), bisect_right(xs, q[0] + PULL)):
            cols[i].append((q[1], ok and abs(xs[i] - q[0]) <= TOL))
    runs_h = {j: [] for j in range(len(ys))}
    runs_v = {i: [] for i in range(len(xs))}
    on_wire = set()                     # (crossings on another wire: no corner or end there)
    for c, d in segs:
        if abs(c[1] - d[1]) <= TOL:
            for j in range(bisect_left(ys, c[1] - PULL), bisect_right(ys, c[1] + PULL)):
                lo, hi = sorted((c[0], d[0]))
                if abs(ys[j] - c[1]) <= TOL:
                    runs_h[j].append((lo, hi))
                for i in range(bisect_left(xs, lo - PULL), bisect_right(xs, hi + PULL)):
                    on_wire.add((i, j))
        elif abs(c[0] - d[0]) <= TOL:
            for i in range(bisect_left(xs, c[0] - PULL), bisect_right(xs, c[0] + PULL)):
                lo, hi = sorted((c[1], d[1]))
                if abs(xs[i] - c[0]) <= TOL:
                    runs_v[i].append((lo, hi))
                for j in range(bisect_left(ys, lo - PULL), bisect_right(ys, hi + PULL)):
                    on_wire.add((i, j))
        else:
            for i, x in enumerate(xs):
                for j, y in enumerate(ys):
                    if G.dist_to_segment((x, y), c, d) < PULL:
                        on_wire.add((i, j))
    start = (xs.index(round(p[0], 9)), ys.index(round(p[1], 9)))
    goal = (xs.index(round(a[0], 9)), ys.index(round(a[1], 9)))
    on_wire -= {start, goal}

    def clear(line, lo, hi):
        """No point near this piece of a grid line (lo..hi along it) but one allowed on it."""
        return not any(lo - PULL < v < hi + PULL and not (ok and lo - TOL <= v <= hi + TOL)
                       for v, ok in line)

    def free(runs, lo, hi):
        return not any(min(hi, r1) - max(lo, r0) > TOL for r0, r1 in runs)

    def step_ok(i, j, ni, nj):
        if (ni, nj) in on_wire:
            return False
        if nj == j:
            lo, hi = sorted((xs[i], xs[ni]))
            return clear(rows[j], lo, hi) and free(runs_h[j], lo, hi)
        lo, hi = sorted((ys[j], ys[nj]))
        return clear(cols[i], lo, hi) and free(runs_v[i], lo, hi)
    best = {(start, None): 0.0}
    heap = [(0.0, start, None)]
    came = {}
    end = None
    while heap:
        cost, node, way = heapq.heappop(heap)
        if best.get((node, way), 1e300) < cost - 1e-12:
            continue
        if node == goal:
            end = (node, way)
            break
        i, j = node
        for di, dj, w in ((1, 0, "x"), (-1, 0, "x"), (0, 1, "y"), (0, -1, "y")):
            ni, nj = i + di, j + dj
            if not (0 <= ni < len(xs) and 0 <= nj < len(ys)) or not step_ok(i, j, ni, nj):
                continue
            nc = cost + abs(xs[ni] - xs[i]) + abs(ys[nj] - ys[j]) + \
                (BEND * k if way is not None and way != w else 0.0)
            if nc < best.get(((ni, nj), w), 1e300) - 1e-12:
                best[((ni, nj), w)] = nc
                came[((ni, nj), w)] = (node, way)
                heapq.heappush(heap, (nc, (ni, nj), w))
    if end is None:
        return None
    out, st = [], end
    while st is not None and st != (start, None):
        out.append((xs[st[0][0]], ys[st[0][1]]))
        st = came.get(st)
    out.reverse()
    return out[:-1] + [tuple(a)]


def keeps(sheet, old, pts):
    """keep(path): does a path for wire old still meet every pin and other wire's end that old
    met and pts (its points as stretched or dragged) still meets? A way round that skips one
    leaves it without its wire (the battery, 0.31.2, seed 563, step 717: a pin on the run
    beside a dragged one, which the drag made longer). Not what old met at an end that moved:
    an end dragged off a pin leaves it, though its way may pass it (seed 563 with that kept,
    an end dragged along its line past the pin it was on and on through two more)."""
    return _keeping(_held(sheet, old, pts))


def _held(sheet, old, pts):
    """The points keeps holds a path for wire old to: [point] of each pin and other wire's end
    old met (but at an end that moved) that pts still meets."""
    gone = [q for q in (old.points[0], old.points[-1])
            if not any(_same(q, x) for x in (pts[0], pts[-1]))]
    had = {key for key, q in _met(sheet, old.points, old.id, inner=False, where=True).items()
           if not any(_same(q, x) for x in gone)}
    return [q for key, q in _met(sheet, pts, old.id, inner=False, where=True).items()
            if key in had]


def _keeping(on):
    """keep(path): does the path pass every point of on (_held's)?"""
    def keep(path):
        return all(any(G.dist_to_segment(q, u, v) <= TOL for u, v in zip(path, path[1:]))
                   for q in on)
    return keep


def _first_held(pts, held):
    """(point, the points after it) for the point of held (_held's) nearest pts[0] along pts
    (a wire's old points from the end that moved), when it lies past pts[0] and isn't the far
    end; else None. A way in past it would leave it, so it is the farthest a way may come in."""
    best, d = None, 0.0
    for j, (a, b) in enumerate(zip(pts, pts[1:]), 1):
        for q in held:
            if _same(q, pts[0]) or _same(q, pts[-1]) or G.dist_to_segment(q, a, b) > TOL:
                continue
            t = d + G.dist(a, q)
            if best is None or t < best[0]:
                rest = pts[j + 1:] if _same(q, b) else pts[j:]
                best = (t, (tuple(q), rest))
        if best is not None:
            break
        d += G.dist(a, b)
    return best[1] if best is not None else None


def end_drag_clear(sheet, settings, old, new):
    """Wire old with one end dragged by its grip to where new has it (Wire.with_grip: the
    owner, Dec 2026: a dragged wire never passes through a pin it didn't touch before, which
    joins two circuits): new when its way joins nothing new, else a way from the end to the
    rest of the wire that doesn't, as a symbol's stretched wire takes (_stretch_clear: the
    other square ways, then round the symbols, then a square way on the grid, then a straight
    slanted piece, else new). The
    end itself stays where it was dropped: on a pin, it lands on that pin. A corner dragged,
    or both ends (moved alike: the wire moves whole), is left as dragged."""
    if len(new.points) < 2 or len(old.points) < 2:
        return new
    moved = [i for i in (0, -1) if not _same(new.points[i], old.points[i])]
    if len(moved) != 1:
        return new
    i = moved[0]
    # (a pin the dragged end left isn't one the wire touched: dragged on past it, across the
    # symbol to its other pin, the wire ran through it, that pole shorted; the sweep, 0.34,
    # seed 8305, step 1670: an overload's L2 to its T2)
    left = old.points[i]
    had = _met(sheet, old.points, old.id, inner=False, where=True)
    met = {key for key, q in had.items() if not _same(q, left)}
    if _through_own_terminal(sheet, old, new, i):
        # (straight on through the strip terminal's pin it ended on, touching nothing else
        # of it: the wire stays on that pin and carries on past it, a bus through a terminal
        # to tap off below (the owner, Dec 11 2026: "I would like to be able to go through, so
        # I can continue my bus"); it took a way round the terminal and left it)
        met |= {key for key, q in had.items() if _same(q, left)}
    return _stretch_clear(sheet, settings, old, new, i, tuple(new.points[i]), met)


def _through_own_terminal(sheet, old, new, i):
    """Is wire old's end i, on a pin of a strip's terminal, dragged straight on along its last
    leg past that pin (new), the pin now on its middle, with new touching no other pin of that
    terminal (which would join its two sides)?"""
    left = tuple(old.points[i])
    prev = old.points[1] if i == 0 else old.points[-2]
    end = new.points[i]
    nxt = new.points[1] if i == 0 else new.points[-2]
    # (the new last leg runs from where the old one started, through the pin, to the end)
    if not _same(nxt, prev) or G.dist_to_segment(left, prev, end) > TOL or \
            _same(left, end) or G.dist(prev, end) <= G.dist(prev, left):
        return False
    for ins in _near(sheet, left):
        if terminal_middle(ins) is None:
            continue
        pins = [tuple(q) for _n, q in ins.pin_points()]
        if not any(_same(q, left) for q in pins):
            continue
        return not any(not _same(q, left) and any(
            G.dist_to_segment(q, a, b) <= TOL for a, b in zip(new.points, new.points[1:]))
            for q in pins)
    return False


def run_line(w, k, to):
    """(axis, value) of the line a run k of wire w dragged to pass through to lies along: (1,
    y) for a run straight across, (0, x) for one up and down; None for a slanted one."""
    a, b = w.points[k], w.points[k + 1]
    if abs(a[1] - b[1]) < TOL:
        return (1, to[1])
    if abs(a[0] - b[0]) < TOL:
        return (0, to[0])
    return None


def _on_line(q, line):
    return abs(q[line[0]] - line[1]) <= TOL


def run_through_pins(sheet, got, line):
    """[(symbol, pin name)] of the pins a dragged run (segment_drag's got: {wire id: new
    points}; the pieces of them along line, the run's new place and the runs carrying it on)
    would lie across that its wire didn't touch before (anywhere but the wire's own two ends:
    an end put on a pin lands there). Such a drop is refused (the owner, Dec 2026: the run goes
    where it is put, and through a pin it would join two circuits)."""
    out, seen = [], set()
    for wid, pts in got.items():
        old = sheet.entities.get(wid)
        if not isinstance(old, Wire):
            continue
        had = None
        for a, b in zip(pts, pts[1:]):
            if not (_on_line(a, line) and _on_line(b, line)):
                continue
            for e in sheet.query((min(a[0], b[0]) - TOL, min(a[1], b[1]) - TOL,
                                  max(a[0], b[0]) + TOL, max(a[1], b[1]) + TOL)):
                if not isinstance(e, Insert):
                    continue
                for j, (n, q) in enumerate(e.pin_points()):
                    key = ("pin", e.id, n, j)
                    if G.dist_to_segment(q, a, b) > TOL or _same(q, pts[0]) or \
                            _same(q, pts[-1]) or key in seen:
                        continue
                    seen.add(key)
                    if had is None:
                        had = _met(sheet, old.points, wid, inner=False)
                    if key not in had:
                        out.append((e, n))
    return out


def run_legs_clear(sheet, settings, old, new, line):
    """Wire old as a run drag left it (new: segment_drag's points for it): the run, its place
    along line, stays where it was put; a leg joining it to the rest of the wire (the runs
    beside it stretched, a jog to an end that stays, a tapping wire's end following it) that
    would pass through a symbol's pin or another wire's end the wire didn't touch before takes
    a way clear of them instead, as a symbol's stretched wire does (_stretch_clear: from the
    run's end to the rest of the wire on that side; the long battery, 0.31.1, seed 603: a run
    dragged far sideways ran its top leg through a breaker's pin L1, two circuits made one),
    and still on every pin and wire end the drag kept it on (keeps); so does one that would pass
    just short of them (_near_misses). new when every way would join something, or nothing
    needs it."""
    pts = [tuple(q) for q in new.points]
    olds = [tuple(q) for q in old.points]
    if len(pts) < 2 or len(olds) < 2:
        return new
    met = _met(sheet, olds, old.id, inner=False)
    # (or passing just short of a pin or a wire's end, looking joined and not: the long
    # battery, 0.36, seed 7952, a run stretched 0.0094" past an IO-Link master's pins)
    if not (_met(sheet, pts, old.id) - met) and \
            _near_misses(sheet, pts, old.id) <= _near_misses(sheet, olds, old.id):
        return new
    kept = keeps(sheet, old, pts)
    fresh = [not any(_same(q, o) for o in olds) for q in pts]
    r0 = r1 = None
    j = 0
    while j < len(pts):
        if not _on_line(pts[j], line):
            j += 1
            continue
        e = j
        while e + 1 < len(pts) and _on_line(pts[e + 1], line):
            e += 1
        if any(fresh[j:e + 1]):
            r0, r1 = j, e
            break
        j = e + 1
    if r0 is None:
        return new
    left, right = pts[:r0 + 1], pts[r1:]
    middle = pts[r0 + 1:r1]
    from .model import _unfolded
    # (a leg may come back along the run, the run then shorter on its line (in at a pin from
    # its outer side, say), but not past what is joined to the run: the wires' ends on it)
    held = [q for u, v in zip(pts[r0:r1 + 1], pts[r0 + 1:r1 + 1])
            for o in sheet.query((min(u[0], v[0]) - TOL, min(u[1], v[1]) - TOL,
                                  max(u[0], v[0]) + TOL, max(u[1], v[1]) + TOL))
            if isinstance(o, Wire) and o.id != old.id
            for q in (tuple(o.points[0]), tuple(o.points[-1]))
            if G.dist_to_segment(q, u, v) <= TOL]

    def whole(lft, rgt):
        return [tuple(q) for q in _unfolded(list(lft) + list(middle) + list(rgt))]

    def fine(path):
        on = [(u, v) for u, v in zip(path, path[1:])
              if _on_line(u, line) and _on_line(v, line) and G.dist(u, v) > TOL]
        return bool(on) and all(any(G.dist_to_segment(q, u, v) <= TOL for u, v in on)
                                for q in held)

    def side(chain, rest, join, corner):
        """chain: from the run's end out to the wire's end, as dragged; rest: the old points
        of the wire beyond the dragged part, nearest first; join(path) the whole wire; corner:
        the old point before rest, which the drag moved. A run beside the dragged one made
        longer keeps its old length (corner to rest) where it was: a leg may come back to the
        corner, so a pin on that length keeps its wire (seed 563, step 717: the only ways in
        to rest skipped the pin)."""
        if len(chain) < 2 or not rest:
            return chain
        if corner is not None and len(chain) > len(rest) and \
                not any(_same(corner, q) for q in (chain[-len(rest) - 1], rest[0])) and \
                G.dist_to_segment(corner, chain[-len(rest) - 1], rest[0]) <= TOL:
            rest = [corner] + list(rest)
        v_old = old.copy(points=[list(chain[0])] + [list(q) for q in rest])
        v_new = old.copy(points=[list(q) for q in chain])
        got = _stretch_clear(sheet, settings, v_old, v_new, 0, chain[0], met,
                             keep=lambda path: fine(join(path)) and kept(join(path)))
        return [tuple(q) for q in got.points]
    # (the old points the drag left as they were on each side, from the wire's ends in)
    a = 0
    while a < r0 and a < len(olds) and _same(olds[a], pts[a]):
        a += 1
    b = 0
    while b < len(pts) - 1 - r1 and b < len(olds) and _same(olds[-1 - b], pts[-1 - b]):
        b += 1
    lchain = side(left[::-1], olds[:a][::-1], lambda path: whole(path[::-1], right),
                  olds[a] if a < len(olds) else None)
    rchain = side(right, olds[len(olds) - b:] if b else [],
                  lambda path: whole(lchain[::-1], path),
                  olds[len(olds) - b - 1] if len(olds) - b - 1 >= 0 else None)
    got = whole(lchain[::-1], rchain)
    if got == pts or len(got) < 2 or not fine(got):
        return new
    return old.copy(points=[list(q) for q in got])


def pins_on(sheet, p, tol=TOL):
    """Symbols with a pin at p: [(insert, pin name)]."""
    out = []
    for e in _near(sheet, p, tol):
        if isinstance(e, Insert):
            for name, q in e.pin_points():
                if _same(q, p, tol):
                    out.append((e, name))
    return out


def connects_at(sheet, p, exclude=None, tol=TOL):
    """Is there something a wire end at p attaches to: a pin, or another wire (its end or its
    middle)? exclude: a wire id to ignore (the wire being drawn)."""
    if pins_on(sheet, p, tol):
        return True
    for e in _near(sheet, p, tol):
        if isinstance(e, Wire) and e.id != exclude and e.distance(p) <= tol:
            return True
    return False


def _ways_out(e, p):
    """The directions (rounded unit vectors) wire e leaves p by: one from an end, two from a
    point along it, none where it doesn't pass."""
    out = set()
    pts = e.points
    for a, b in zip(pts, pts[1:]):
        L = G.dist(a, b)
        if L <= TOL or G.dist_to_segment(p, a, b) > TOL:
            continue
        for q, r in ((a, b), (b, a)):
            if G.dist(p, r) > TOL:              # (a way out toward r, unless p is r)
                out.add((round((r[0] - q[0]) / L, 6), round((r[1] - q[1]) / L, 6)))
    return out


def junction_ways(sheet, j, tol=TOL):
    """{way out (rounded unit vector): [wires leaving j that way]} at a junction j, or None
    when j is none: fewer than three ways, or no wire ending there (two wires only crossing
    aren't joined)."""
    ways, ends = {}, 0
    for e in sheet.query_point(j, tol):
        if not isinstance(e, Wire) or not e.touches(j, tol):
            continue
        ends += _same(e.points[0], j, tol) or _same(e.points[-1], j, tol)
        for k in _ways_out(e, j):
            got = ways.setdefault(k, [])
            if e not in got:
                got.append(e)
    return ways if len(ways) >= 3 and ends else None


def terminal_middle(ins):
    """The middle of a strip's terminal (a 2-pin symbol numbered on a strip: a TERM
    attribute), halfway between its pins; None for anything else."""
    d = getattr(ins, "defn", None)
    if not isinstance(ins, Insert) or d is None or d.kind != "symbol" or len(d.pins) != 2 or \
            not any(a.get("attr") == "TERM" for a in d.attr_texts):
        return None
    (_n, a), (_m, b) = ins.pin_points()
    return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)


_CELL = 1e-4                                # (a wire end's cell: wider than 2 * TOL)


def _end_cells(sheet):
    """The cells of every wire end on sheet (kept per its net_version): a point no wire ends
    near isn't a junction (junction_ways), found without asking the index."""
    got = getattr(sheet, "_end_cells", None)
    if got is None or got[0] != sheet.net_version:
        cells = set()
        for w in sheet.wires():
            for p in (w.points[0], w.points[-1]):
                cells.add((math.floor(p[0] / _CELL), math.floor(p[1] / _CELL)))
        got = sheet._end_cells = (sheet.net_version, cells)
    return got[1]


def _cells_near(v):
    """The cells within TOL of the coordinate v (its own; a neighbor's when v is that close)."""
    c = math.floor(v / _CELL)
    f = v / _CELL - c
    edge = 2 * TOL / _CELL
    return (c,) + ((c - 1,) if f < edge else ()) + ((c + 1,) if f > 1 - edge else ())


def _near_an_end(sheet, p):
    cells = _end_cells(sheet)
    return any((i, j) in cells for i in _cells_near(p[0]) for j in _cells_near(p[1]))


def on_junction(sheet, ins):
    """The junction a strip's terminal sits on, its middle exactly there (a tee, or a + joined
    with a dot), or None. Such a terminal takes the junction's dot's place and every wire
    there lands on it: the run on its first pin's side, the branch on the other (the owner,
    Dec 1 2026). (A junction has a wire ending there: a terminal whose middle no wire ends
    at is passed over at once; the self-test's "speed budget (terminal strips)", 0.31.17's
    build: Terminal strips... opened in 0.58 s, every terminal's junction looked up.)"""
    m = terminal_middle(ins)
    if m is None or not _near_an_end(sheet, m):
        return None
    return m if junction_ways(sheet, m) is not None else None


def terminals_at(sheet, j, tol=TOL):
    """The strips' terminals sitting on the junction j (on_junction)."""
    out = []
    for e in sheet.query_point(j, tol):
        m = terminal_middle(e)
        if m is not None and _same(m, j, tol):
            out.append(e)
    return out


def _run_pair(ways, pairs, key):
    return min(pairs, key=lambda pair: min(key(w) for k in pair for w in ways[k]))


def run_way(sheet, j):
    """The direction (a rounded unit vector) the run goes through junction j (run_and_branch),
    or None when j is no junction or has no straight way through."""
    run, _branch = run_and_branch(sheet, j)
    if not run:
        return None
    ways = junction_ways(sheet, j)
    for k, ws in sorted(ways.items()):
        o = (round(-k[0], 6), round(-k[1], 6))
        if o in ways and any(w in run for w in ws):
            return k
    return None


def run_and_branch(sheet, j, key=None):
    """([run wires], [branch wires]) at a junction j: the run the way straight through (two
    ways out opposite each other), the branch the rest. At a + (every way has one opposite)
    the run is the straight pair whose wires come first by key (their lowest wire number: the
    tapped wire, not its tap). ([], []) when j is no junction."""
    ways = junction_ways(sheet, j)
    if ways is None:
        return [], []
    pairs = []
    for k in sorted(ways):
        o = (round(-k[0], 6), round(-k[1], 6))
        if o in ways and (o, k) not in pairs:
            pairs.append((k, o))
    if not pairs:
        return [], [w for ws in ways.values() for w in dict.fromkeys(ws)]
    if key is None:
        def key(w):
            # (natural order: 9999 before 10004, 10004 before 10004-1; no number last)
            t = str(w.num or "")
            return (not t, [(0, int(x), "") if x.isdigit() else (1, 0, x)
                            for x in re.split(r"(\d+)", t) if x])

    run_pair = _run_pair(ways, pairs, key)
    run = []
    for k in run_pair:
        for w in ways[k]:
            if w not in run:
                run.append(w)
    branch = []
    for k, ws in ways.items():
        if k in run_pair:
            continue
        for w in ws:
            if w not in run and w not in branch:
                branch.append(w)
    return run, branch


def _dot_at(sheet, p):
    """Does a junction dot belong at p: a wire end where wires go off three or more ways (an
    end on another wire's middle or corner: a tap; three or more ends), with no pin there
    when it is only wire ends (on a pin, the pin is the connection)? Two ways is no tap (the
    owner, 0.17.5: "Connection markers on wires should only show if another wire taps off of
    it"): two wires end to end, or the corner where a wire doubles back over itself, a wire
    end meeting it carried straight on."""
    ends, middle, ways = 0, False, set()
    for e in sheet.query_point(p, TOL):
        if not isinstance(e, Wire):
            continue
        n = _same(e.points[0], p) + _same(e.points[-1], p)
        if n:
            ends += n
        elif e.touches(p, TOL):
            middle = True
        ways |= _ways_out(e, p)
    if not ends or len(ways) < 3:
        return False
    return middle or (ends >= 3 and not pins_on(sheet, p))


def _key(p):
    return (round(p[0], 6), round(p[1], 6))


def _dot_by_key(sheet, k):
    """Is there a dot at key k as junctions() works it out on a whole sheet: a wire end whose
    key is k with a dot at that end (_dot_at at the end itself, not at the rounded key: an end
    a hair from a rounding boundary, 1686.1122905 against 1686.1122905030002, has another key
    than its neighbor's, and the rounded point can still find a junction within TOL that the
    ends themselves no longer make; the long battery, 0.31, seed 5502, step 2802: a dot left
    after Clean up wires took one of the two wires there away)."""
    for o in _near(sheet, k, 2 * TOL):
        if isinstance(o, Wire):
            for q in (o.points[0], o.points[-1]):
                if _key(q) == k and _dot_at(sheet, q):
                    return True
    return False


def junctions(sheet):
    """Points where wires join and a dot belongs (see _dot_at), kept per sheet version. After
    an edit only the points near what it changed are looked at again (entities are values:
    a changed wire or symbol is a new object), so a big sheet isn't measured whole."""
    got = getattr(sheet, "_junctions", None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    cur = {e.id: e for e in sheet.wires()}
    cur.update((e.id, e) for e in sheet.inserts())
    st = getattr(sheet, "_junction_state", None)
    if st is None:
        dots = set()
        for w in sheet.wires():
            for p in (w.points[0], w.points[-1]):
                k = _key(p)
                if k not in dots and _dot_at(sheet, p):
                    dots.add(k)
    else:
        old, dots = st
        def moved(a, b):
            # (only where a wire or a symbol's pins are matters: not its number or tag)
            if b is None or type(a) is not type(b):
                return True
            if isinstance(a, Wire):
                return a.points != b.points
            return a.pin_points() != b.pin_points()
        stale = [old[i] for i in old if cur.get(i) is not old[i] and moved(old[i], cur.get(i))]
        stale += [e for i, e in cur.items() if old.get(i) is not e and moved(e, old.get(i))]
        look = set()
        for e in stale:
            if isinstance(e, Wire):
                look.add(_key(e.points[0]))
                look.add(_key(e.points[-1]))
                x0, y0, x1, y1 = e.bbox()
                for o in sheet.query((x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL)):
                    if isinstance(o, Wire):
                        for q in (o.points[0], o.points[-1]):
                            if e.touches(q, TOL):
                                look.add(_key(q))
            else:
                look.update(_key(q) for _n, q in e.pin_points())
        for k in look:
            if _dot_by_key(sheet, k):
                dots.add(k)
            else:
                dots.discard(k)
    sheet._junction_state = (cur, dots)
    hidden = set(getattr(sheet, "no_dots", ()) or ())
    # (Delete dot: the wires still join; a strip's terminal on the junction takes the dot's
    # place, the owner, Dec 1 2026)
    out = sorted(k for k in dots if k not in hidden and not terminals_at(sheet, k, 2 * TOL))
    sheet._junctions = (sheet.version, out)
    return out



def break_under(ed, sheet, ins, skip=()):
    """Cut the wires the symbol was placed on, between its pins (as AutoCAD Electrical does):
    a wire with two or more of the pins on it loses the part between the outermost two. skip:
    ids of wires left alone (a moved symbol's own wires, which follow it). A strip's terminal
    on a junction cuts nothing: the wires stay joined there and land on it (on_junction)."""
    pins = [q for _n, q in ins.pin_points()]
    if len(pins) < 2 or on_junction(sheet, ins) is not None:
        return 0
    cut = 0
    bb = ins.bbox()
    for w in sheet.query(bb):
        if not isinstance(w, Wire) or w.id in skip:
            continue
        pts, cum = _poly_cum(w.points, False)
        on = [_poly_param(pts, cum, q) for q in pins if w.distance(q) <= TOL]
        if len(on) < 2:
            continue
        lo, hi = min(on), max(on)
        total = cum[-1]
        # (both pieces keep its number to start: numbering gives the second its own)
        keep = dict(layer=w.layer, color=w.color, num=w.num, num_lock=w.num_lock,
                    own_num=w.own_num, same_num=w.same_num, from_term=w.from_term,
                    awg=w.awg, show_color=w.show_color, show_gauge=w.show_gauge,
                    num_spot=w.num_spot, pin_tap=w.pin_tap, tap_style=w.tap_style, dash=w.dash)
        ed.remove(sheet, w.id)
        if lo > TOL:
            ed.add(sheet, Wire(_poly_piece(pts, cum, 0.0, lo), **_cut_keeps(w, 0.0, lo),
                               **keep))
        if total - hi > TOL:
            ed.add(sheet, Wire(_poly_piece(pts, cum, hi, total), **_cut_keeps(w, hi, total),
                               **keep))
        cut += 1
    return cut


def bare_taps(sheet):
    """[(point, [wire ids there])] of the wires tapped off another with nothing to land on
    there: a junction dot (junctions: no strip's terminal on it) with no symbol's pin (the
    owner, Dec 11 2026: "For wires tapped off a bus, that should really only be for
    distribution blocks. Otherwise, it should always be a terminal block or some sort of
    device. No one strips wires in the middle and twists an end on wires anymore"). A wire on a
    distribution block's pin isn't one: the pin is where it lands."""
    out = []
    for q in junctions(sheet):
        if pins_on(sheet, q):
            continue
        ids = sorted(w.id for w in _near(sheet, q) if isinstance(w, Wire) and w.touches(q, TOL))
        out.append((q, ids))
    return out


def lands_on(sheet, ins, skip=()):
    """Would the symbol ins, where it is now, cut a wire (break_under): one not in skip with
    two or more of its pins on it, not on a junction."""
    pins = [q for _n, q in ins.pin_points()]
    if len(pins) < 2 or on_junction(sheet, ins) is not None:
        return False
    return any(isinstance(w, Wire) and w.id not in skip and
               sum(1 for q in pins if w.distance(q) <= TOL) >= 2
               for w in sheet.query(ins.bbox()))


def detach(ed, sheet, old):
    """A symbol moved off its wire onto another (the owner, Dec 11 2026: "if I try to move
    schematic symbols to a different wire, it doesn't detach from the wire. I have to cut and
    paste"): the wires it sat on, old its copy from before the edit, are joined back up as
    Delete component joins them (heal), and those left stay where they are instead of following
    it (follow_pins leaves the wires an edit changed). Returns how many were joined."""
    joined = heal(ed, sheet, old)
    for _n, q in old.pin_points():
        for w in _near(sheet, q):
            if isinstance(w, Wire) and any(_same(w.points[i], q) for i in (0, -1)):
                ed.change(sheet, sheet.entities[w.id])
    return joined


LEAD = 0.25         # the angled lead of a second wire on a pin: 1/4 inch along, on paper
                    # (the owner, 0.19.9: "Let's do 1/4 inch and see how it does"; was 1/8)


def _sign(v):
    return 1.0 if v >= 0 else -1.0


def lead(sheet, pin, toward, exclude=None):
    """A pin that already has a wire on it takes another (double landing) through a short
    angled lead, as drawn by hand: the new wire leaves the pin at 45 degrees, then runs
    straight beside the first. Returns (the lead's corner, the way out of the pin as a unit
    vector), or None when pin isn't a pin with a wire end on it. toward: where the new wire
    heads (the cursor), which picks the side; a third wire takes the other side, then
    further out."""
    if not pins_on(sheet, pin):
        return None
    dirs = []
    for e in _near(sheet, pin):
        if not isinstance(e, Wire) or e.id == exclude:
            continue
        for i in (0, -1):
            if _same(e.points[i], pin):
                q = e.points[1] if i == 0 else e.points[-2]
                dirs.append((q[0] - pin[0], q[1] - pin[1]))
    if not dirs:
        return None
    straight = [d for d in dirs if abs(d[0]) < 1e-9 or abs(d[1]) < 1e-9]
    d = straight[0] if straight else (toward[0] - pin[0], toward[1] - pin[1])
    out = (_sign(d[0]), 0.0) if abs(d[0]) >= abs(d[1]) else (0.0, _sign(d[1]))
    n = (-out[1], out[0])
    side = _sign((toward[0] - pin[0]) * n[0] + (toward[1] - pin[1]) * n[1])
    used = {}
    for dx, dy in dirs:
        s = dx * n[0] + dy * n[1]
        if abs(s) > 1e-9:
            used[_sign(s)] = used.get(_sign(s), 0) + 1
    if used.get(side, 0) > used.get(-side, 0):
        side = -side                    # (the side the cursor is on is taken: the other one)
    L = LEAD * sheet.k()

    def at(sd, length):
        m = used.get(sd, 0) + 1
        return (pin[0] + out[0] * length * m + n[0] * sd * length * m,
                pin[1] + out[1] * length * m + n[1] * sd * length * m)

    # (the lead's corner, and the diagonal to it, clear of every other wire and pin: on pins
    # 1/4 inch apart a 1/4 inch lead's corner would sit on the next pin's wire and tie the two
    # together; the other side then, else a shorter lead)
    for length in (L, L / 2.0, L / 4.0):
        for sd in (side, -side):
            corner = at(sd, length)
            if _lead_clear(sheet, pin, corner, exclude):
                return corner, out
    return at(side, L / 4.0), out


def _lead_clear(sheet, pin, corner, exclude=None):
    """Does a lead from pin to corner touch nothing but the pin's own wires at the pin?"""
    bb = (min(pin[0], corner[0]) - TOL, min(pin[1], corner[1]) - TOL,
          max(pin[0], corner[0]) + TOL, max(pin[1], corner[1]) + TOL)
    for e in sheet.query(bb):
        if isinstance(e, Wire):
            if e.id == exclude:
                continue
            if e.touches(corner, TOL):
                return False
            for a, b in zip(e.points, e.points[1:]):
                hit = _segment_meet(pin, corner, a, b)
                if hit is not None and not _same(hit, pin):
                    return False
        elif isinstance(e, Insert):
            for _n, q in e.pin_points():
                if not _same(q, pin) and _on_segment(q, pin, corner):
                    return False
    return True


def _on_segment(q, a, b):
    """Is q on the segment a-b (within TOL)?"""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    if L <= TOL:
        return math.hypot(q[0] - a[0], q[1] - a[1]) <= TOL
    t = ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / (L * L)
    if t < -TOL / L or t > 1 + TOL / L:
        return False
    px, py = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
    return math.hypot(q[0] - px, q[1] - py) <= TOL


def _segment_meet(a, b, c, d):
    """Where segments a-b and c-d meet (a point; one of the ends of an overlap), or None."""
    for q in (c, d):
        if _on_segment(q, a, b):
            return q
    for q in (a, b):
        if _on_segment(q, c, d):
            return q
    r = (b[0] - a[0], b[1] - a[1])
    s_ = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s_[1] - r[1] * s_[0]
    if abs(den) <= 1e-12:
        return None
    t = ((c[0] - a[0]) * s_[1] - (c[1] - a[1]) * s_[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (a[0] + t * r[0], a[1] + t * r[1])
    return None


def route(a, b, horizontal_first=True):
    """The corner points of a straight-across / up-and-down path from a to b."""
    if abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9:
        return [b]
    corner = (b[0], a[1]) if horizontal_first else (a[0], b[1])
    return [corner, b]



# ---- a run of a wire dragged sideways (its middle grip; Scoot on a wire) --------------------
def segment_drag(sheet, w, k, to, _seen=None):
    """A straight run of wire w (from its point k to k + 1) moved square to itself to pass
    through to (the owner, 0.16: "drag a wire left or right if it's vertical or up-and-down if
    it's horizontal, and then the rest of the wires will automatically reconnect to it in its
    new location"): {wire id: new points} for w and the wires joined to it. Its neighbours stretch
    (they are square to it); an end of w that is joined to something (a pin, a wire) stays,
    with a short jog to the run's new place; a wire ending on the run (a T) or at one of its
    corners moves its end with it, or gets a jog when its last leg isn't square to the run.
    {} when the run isn't straight across or up and down; None when a symbol's pin sits on
    the run itself (its middle, or a corner of it): moved, the wire would leave that pin (the
    battery, seeds 11 and 23: a run through a starter's T1)."""
    pts = list(w.points)
    if not 0 <= k < len(pts) - 1:
        return {}
    a, b = pts[k], pts[k + 1]
    if abs(a[1] - b[1]) < TOL:
        d = (0.0, to[1] - a[1])
    elif abs(a[0] - b[0]) < TOL:
        d = (to[0] - a[0], 0.0)
    else:
        return {}
    if abs(d[0]) < TOL and abs(d[1]) < TOL:
        return {}

    last = len(pts) - 1
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    for e in sheet.query((x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL)):
        if isinstance(e, Insert):
            for _n, q in e.pin_points():
                if G.dist_to_segment(q, a, b) > TOL:
                    continue
                if (k == 0 and G.dist(q, a) <= TOL) or (k + 1 == last and G.dist(q, b) <= TOL):
                    continue            # (w's own end on it: it stays, with a jog)
                return None

    def mv(q):
        return (q[0] + d[0], q[1] + d[1])
    # a neighbour run shortened by the move: what was on the part it loses (a pin, a wire's
    # end) would come off the wire (the battery, seed 31: a short run dragged far past the end
    # of the long run beside it, which had two pins on it)
    for j, c in ((k - 1, k), (k + 2, k + 1)):
        if not 0 <= j <= last:
            continue
        f, old = pts[j], pts[c]
        nw = mv(old)
        nx0, nx1 = sorted((f[0], old[0]))
        ny0, ny1 = sorted((f[1], old[1]))
        for e in sheet.query((nx0 - TOL, ny0 - TOL, nx1 + TOL, ny1 + TOL)):
            if isinstance(e, Insert):
                spots = [q for _n, q in e.pin_points()]
            elif isinstance(e, Wire) and e.id != w.id:
                spots = [e.points[0], e.points[-1]]
            else:
                continue
            for q in spots:
                # (at the corner itself it moves with it: a wire's end there follows, and a pin
                # there is one on the run, refused above)
                if G.dist(q, old) > TOL and G.dist_to_segment(q, f, old) <= TOL and \
                        G.dist_to_segment(q, f, nw) > TOL:
                    return None
    new = list(pts)
    new[k], new[k + 1] = mv(a), mv(b)

    moving = (_seen or set()) | {w.id}

    def joined(q):
        # (to something staying: a pin, or a wire not moving in this drag)
        if pins_on(sheet, q):
            return True
        return any(o.id not in moving and o.distance(q) <= TOL
                   for o in sheet.query((q[0] - TOL, q[1] - TOL, q[0] + TOL, q[1] + TOL))
                   if isinstance(o, Wire))
    # (an end of w that is joined stays put: a jog to the run's new place)
    if k == 0 and joined(a):
        new = [a] + new
        off = 1
    else:
        off = 0
    if k + 1 == last and joined(b):
        new = new + [b]
    out = {w.id: [tuple(q) for q in _tidy_pts(new)]}

    def moved_end(o, i):
        """o's end i (0 or -1) moved with the run: stretched along its last leg when that is
        square to the run, else a jog added."""
        ps = list(o.points)
        e = ps[i]
        nb = ps[1] if i == 0 else ps[-2]
        along = (abs(e[0] - nb[0]) < TOL) if d[0] == 0.0 else (abs(e[1] - nb[1]) < TOL)
        if along:
            ps[i] = mv(e)
        elif i == 0:
            ps = [mv(e)] + ps
        else:
            ps = ps + [mv(e)]
        return [tuple(q) for q in _tidy_pts(ps)]
    seen = (_seen or set()) | {w.id}
    near = [o for o in sheet.query((x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL))
            if isinstance(o, Wire) and o.id not in seen]

    def straight_on(o, i):
        e = o.points[i]
        nb = o.points[1] if i == 0 else o.points[-2]
        return (G.dist(e, a) <= TOL or G.dist(e, b) <= TOL) and \
            G.dist_to_segment(nb, a, b) > TOL and (
                (abs(nb[0] - e[0]) < TOL) if d[0] != 0.0 else (abs(nb[1] - e[1]) < TOL))
    # (every wire carrying the run straight on is asked first whether a pin holds it, before
    # any of them moves another: with wires lying on top of each other, the one asked first
    # used to take the others along with a jog, so the same drawing was refused or moved by
    # the order the index gave them; the battery, 0.41 sweep, seed 14801)
    for o in near:
        for i in (0, -1):
            if straight_on(o, i):
                if segment_drag(sheet, o, 0 if i == 0 else len(o.points) - 2, to,
                                seen) is None:
                    return None
                break
    for o in near:
        if o.id in seen:
            continue
        for i in (0, -1):
            e = o.points[i]
            if G.dist_to_segment(e, a, b) > TOL:
                continue
            if straight_on(o, i) and len(o.points) >= 2:
                # (it carries the run straight on: its own end run moves sideways with it)
                more = segment_drag(sheet, o, 0 if i == 0 else len(o.points) - 2, to,
                                    seen | set(out))
                if more is None:
                    return None             # (a pin on the run it carries on: no move)
                for oid, q in more.items():
                    if oid not in out:
                        out[oid] = q
                seen |= set(more)
                break
            # (at a corner of w that is w's own joined end, w keeps its place: o stays)
            if (G.dist(e, a) <= TOL and k == 0 and off) or \
                    (G.dist(e, b) <= TOL and k + 1 == last and len(new) > len(pts) + off):
                continue
            out[o.id] = moved_end(o if o.id not in out else Wire(out[o.id]), i)
    return out


def _tidy_pts(pts):
    from .model import _tidy
    return _tidy([list(q) for q in pts])


# ---- going around symbols -----------------------------------------------------------------
# (the owner, 0.16: "When inserting wires, they are not going around the object": a wire from
# an overload's T3 to a drive's L3 on the drive's bottom edge ran straight through the drive)
CLEAR = 0.125       # paper inches a wire keeps from a symbol's drawing
BEND = 0.75         # what a corner costs, in inches of wire (fewer corners over a bit shorter)


def body_box(e):
    """The box of a placed symbol's drawing, its tag and attribute texts left out (kept per
    copy: a copy is a value)."""
    got = getattr(e, "_body", None)
    if got is not None:
        return got
    bb = None
    d = e.defn
    if d is not None:
        for x in d.entities:
            bb = G.bbox_union(bb, x._map(e.to_world, rot=e.angle, factor=e.scale,
                                         mirror=None).bbox())
    e._body = bb
    return bb


def _boxes(sheet, region, k):
    out = []
    for e in sheet.query(region):
        if isinstance(e, Insert) and e.defn is not None and e.defn.kind == "symbol":
            bb = body_box(e)
            if bb is not None and bb[2] - bb[0] > 1e-9 and bb[3] - bb[1] > 1e-9:
                out.append((e, bb))
    return out


def _crosses(pts, boxes):
    """Does the path run through the inside of any box?"""
    for a, b in zip(pts, pts[1:]):
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        for _e, bb in boxes:
            if x0 < bb[2] - TOL and x1 > bb[0] + TOL and y0 < bb[3] - TOL and \
                    y1 > bb[1] + TOL:
                return True
    return False


def _out_of(sheet, p, boxes):
    """The way out of the symbol whose pin p is (dx, dy, a unit along x or y), or None."""
    for e, bb in boxes:
        if any(G.dist(q, p) <= TOL for _n, q in e.pin_points()):
            cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
            dx, dy = p[0] - cx, p[1] - cy
            # (the side it is on: nearest the box's edge)
            near = min((abs(p[0] - bb[0]), (-1, 0)), (abs(p[0] - bb[2]), (1, 0)),
                       (abs(p[1] - bb[1]), (0, -1)), (abs(p[1] - bb[3]), (0, 1)))
            if near[0] <= TOL * 10 or not (bb[0] < p[0] < bb[2] and bb[1] < p[1] < bb[3]):
                return near[1]
            return (1 if dx >= 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy >= 0 else -1)
    return None


def _grid_off(v, g):
    """How far v is off the sheet's grid of step g (0 when on it, to rounding)."""
    off = v - round(v / g) * g
    return 0.0 if abs(off) <= 1e-9 * max(1.0, abs(v)) else off


def _lines(vs):
    """The values, one per value to 9 places (the first given kept exactly), sorted."""
    kept = {}
    for v in vs:
        kept.setdefault(round(v, 9), v)
    return [kept[x] for x in sorted(kept)]


def route_around(sheet, a, b, plain, clear=CLEAR, extra=0.0, side=None):
    """The corner points from a to b (plain: the usual one-corner path's) going around the
    symbols in the way, straight across and up and down, leaving a pin (and arriving at one)
    straight out of its side, the fewest corners and then the shortest; plain when nothing is in
    the way or no way round is found. clear: how far (paper inches) it keeps from a symbol
    (project setting wire_clear); extra: more, in drawing units (a bus: the width of its other
    wires), all round, or with side (1: right of the way it goes, -1: left) only on that side:
    the band each leg sweeps that far over is kept clear too (a bus's other wires, beside its
    first one: the battery, seed 19, a bus 4.75" wide past a tall terminal strip)."""
    import heapq
    k = sheet.k()
    band = extra if side else 0.0
    extra = 0.0 if side else extra
    c = clear * k + extra
    pad = 3.0 * k + extra + band
    region = (min(a[0], b[0]) - pad, min(a[1], b[1]) - pad, max(a[0], b[0]) + pad,
              max(a[1], b[1]) + pad)
    boxes = _boxes(sheet, region, k)
    # (with extra, the box grown by it: a bus whose first wire just misses a symbol while the
    # others run through it, the battery, seed 8 on a 1:6 sheet)
    grow = extra + band
    if not boxes or not _crosses([a] + plain, [(e, (bb[0] - grow, bb[1] - grow,
                                                    bb[2] + grow, bb[3] + grow))
                                               for e, bb in boxes]):
        return plain
    g = 0.125 * k                               # (corners on the 1/8" grid)

    import math
    # (the wires already drawn there, kept clear as symbols are: a route laid along one, or
    # turning or ending on one, would join the two; three wires from a PLC module's points,
    # each drawn out the far side, went round it in one channel, one on another, O:7/1 and
    # O:7/4 one wire: the battery, seed 9507, step 34)
    wx0, wy0, wx1, wy1 = region
    for _e, bb in boxes:
        wx0, wy0 = min(wx0, bb[0] - c - pad), min(wy0, bb[1] - c - pad)
        wx1, wy1 = max(wx1, bb[2] + c + pad), max(wy1, bb[3] + c + pad)
    w_h, w_v, e_h, e_v = {}, {}, {}, {}
    for o in sheet.query((wx0, wy0, wx1, wy1)):
        if not isinstance(o, Wire):
            continue
        for q in (o.points[0], o.points[-1]):
            e_h.setdefault(round(q[1], 6), []).append(q[0])
            e_v.setdefault(round(q[0], 6), []).append(q[1])
        for p0, p1 in zip(o.points, o.points[1:]):
            if abs(p0[1] - p1[1]) < TOL:
                w_h.setdefault(round(p0[1], 6), []).append(tuple(sorted((p0[0], p1[0]))))
            elif abs(p0[0] - p1[0]) < TOL:
                w_v.setdefault(round(p0[0], 6), []).append(tuple(sorted((p0[1], p1[1]))))

    def on_wire(q):
        return any(lo - TOL <= q[0] <= hi + TOL for lo, hi in w_h.get(round(q[1], 6), ())) or \
            any(lo - TOL <= q[1] <= hi + TOL for lo, hi in w_v.get(round(q[0], 6), ()))

    def along(p, q):
        # (the leg lies along a wire for some length, or passes over a wire's end)
        if abs(p[1] - q[1]) < TOL:
            lo, hi, segs, ends, at = min(p[0], q[0]), max(p[0], q[0]), w_h, e_h, p[1]
        else:
            lo, hi, segs, ends, at = min(p[1], q[1]), max(p[1], q[1]), w_v, e_v, p[0]
        key = round(at, 6)
        if any(min(hi, s1) - max(lo, s0) > TOL for s0, s1 in segs.get(key, ())):
            return True
        for t in ends.get(key, ()):
            if lo - TOL <= t <= hi + TOL:
                e = (t, at) if segs is w_h else (at, t)
                if not (_same(e, a) or _same(e, b)):
                    return True
        return False

    def out_pt(p):
        d = _out_of(sheet, p, boxes)
        if d is None:
            return p, None
        got = (p[0] + d[0] * (c + g), p[1] + d[1] * (c + g))
        for _i in range(16):
            if not on_wire(got):
                break
            got = (got[0] + d[0] * g, got[1] + d[1] * g)
        return got, d
    a2, _da = out_pt(a)
    b2, _db = out_pt(b)
    # (each box's sides on the 1/8" grid its symbol's first pin is on: the sheet's, or the same
    # grid moved off it with a drawing that is off it; on the sheet's grid, a run past such a
    # drawing went 0.0041" beside its pins: the long battery, 0.34, seed 8104, a terminal
    # turned 180 degrees 16,000" away, its wire routed back past its neighbors)
    grown = []
    for e, bb in boxes:
        pins = e.pin_points()
        ref = pins[0][1] if pins else a
        ox, oy = _grid_off(ref[0], g), _grid_off(ref[1], g)
        grown.append((math.floor((bb[0] - c - ox) / g) * g + ox,
                      math.floor((bb[1] - c - oy) / g) * g + oy,
                      math.ceil((bb[2] + c - ox) / g) * g + ox,
                      math.ceil((bb[3] + c - oy) / g) * g + oy))

    def inside(q):
        return any(x0 + TOL < q[0] < x1 - TOL and y0 + TOL < q[1] < y1 - TOL
                   for x0, y0, x1, y1 in grown)

    def blocked(p, q):
        x0, x1 = sorted((p[0], q[0]))
        y0, y1 = sorted((p[1], q[1]))
        for bx0, by0, bx1, by1 in grown:
            if x0 < bx1 - TOL and x1 > bx0 + TOL and y0 < by1 - TOL and y1 > by0 + TOL:
                return True
            if abs(y0 - y1) < TOL and by0 + TOL < y0 < by1 - TOL and x0 < bx1 - TOL and \
                    x1 > bx0 + TOL:
                return True
            if abs(x0 - x1) < TOL and bx0 + TOL < x0 < bx1 - TOL and y0 < by1 - TOL and \
                    y1 > by0 + TOL:
                return True
        return False

    def swept(p, q):
        # (the band beside the leg, band wide on side: inside no grown box)
        L = G.dist(p, q)
        if not band or L < TOL:
            return False
        nx, ny = (q[1] - p[1]) / L * side, -(q[0] - p[0]) / L * side      # (right: side 1)
        bx = (p[0], q[0], p[0] + nx * band, q[0] + nx * band)
        by = (p[1], q[1], p[1] + ny * band, q[1] + ny * band)
        x0, x1, y0, y1 = min(bx), max(bx), min(by), max(by)
        return any(x0 < gx1 - TOL and x1 > gx0 + TOL and y0 < gy1 - TOL and y1 > gy0 + TOL
                   for gx0, gy0, gx1, gy1 in grown)
    if inside(a2) or inside(b2):
        return plain
    # (the grid lines, one per value to 9 places, each its exact value, a2's and b2's first: a
    # corner rounded off a pin's line left a last piece a hair off straight, seed 8104)
    def free(v, step, segs, lo, hi):
        # (a box's side moved out a grid step at a time off a wire run along it: the next
        # channel out)
        for _i in range(16):
            if not any(min(hi, s1) - max(lo, s0) > TOL for s0, s1 in segs.get(round(v, 6), ())):
                break
            v += step
        return v
    more_x = [free(bx[i], s_ * g, w_v, bx[1], bx[3]) for bx in grown for i, s_ in ((0, -1), (2, 1))]
    more_y = [free(bx[i], s_ * g, w_h, bx[0], bx[2]) for bx in grown for i, s_ in ((1, -1), (3, 1))]
    xs, ys = _lines([a2[0], b2[0]] + [q for bx in grown for q in (bx[0], bx[2])] + more_x), \
        _lines([a2[1], b2[1]] + [q for bx in grown for q in (bx[1], bx[3])] + more_y)
    xi = {round(x, 9): i for i, x in enumerate(xs)}
    yi = {round(y, 9): i for i, y in enumerate(ys)}
    start = (xi[round(a2[0], 9)], yi[round(a2[1], 9)])
    goal = (xi[round(b2[0], 9)], yi[round(b2[1], 9)])
    # (Dijkstra over the grid's crossings: the state is the crossing and the way it came)
    best = {(start, None): 0.0}
    heap = [(0.0, start, None)]
    came = {}
    end = None
    while heap:
        cost, node, way = heapq.heappop(heap)
        if best.get((node, way), 1e300) < cost - 1e-12:
            continue
        if node == goal:
            end = (node, way)
            break
        i, j = node
        for di, dj, w in ((1, 0, "x"), (-1, 0, "x"), (0, 1, "y"), (0, -1, "y")):
            ni, nj = i + di, j + dj
            if not (0 <= ni < len(xs) and 0 <= nj < len(ys)):
                continue
            p, q = (xs[i], ys[j]), (xs[ni], ys[nj])
            if inside(q) or blocked(p, q) or swept(p, q) or along(p, q) or (
                    way is not None and way != w and on_wire(p)):
                continue
            nc = cost + G.dist(p, q) + (BEND * k if way is not None and way != w else 0.0)
            if nc < best.get(((ni, nj), w), 1e300) - 1e-12:
                best[((ni, nj), w)] = nc
                came[((ni, nj), w)] = (node, way)
                heapq.heappush(heap, (nc, (ni, nj), w))
    if end is None:
        return plain
    pts = []
    st = end
    while st[0] != start or st[1] is not None:
        pts.append((xs[st[0][0]], ys[st[0][1]]))
        st = came.get(st)
        if st is None:
            break
    pts.append((xs[start[0]], ys[start[1]]))
    pts.reverse()
    path = [a] + ([a2] if G.dist(a, a2) > TOL else []) + pts[1:]
    if G.dist(pts[-1], b) > TOL:
        path.append(b)
    # (straight runs as one: no corner where it doesn't turn)
    out = [path[0]]
    for q in path[1:]:
        if G.dist(q, out[-1]) < TOL:
            continue
        if len(out) >= 2:
            p0, p1 = out[-2], out[-1]
            if (abs(p0[0] - p1[0]) < TOL and abs(p1[0] - q[0]) < TOL) or \
                    (abs(p0[1] - p1[1]) < TOL and abs(p1[1] - q[1]) < TOL):
                out[-1] = q
                continue
        out.append(q)
    return out[1:]


# ---- trim, delete and clean up (Trim wire, Delete wire, Clean up wires) ---------------------
def _hits(sheet, w):
    """Distances along w where it meets something: another wire (crossing it, ending on it,
    or it ending on the other), or a symbol pin on it. (pts, cum, sorted distances)"""
    from .trim import entity_intersections
    pts, cum = _poly_cum(w.points, False)
    x0, y0, x1, y1 = w.bbox()
    out = set()
    for o in sheet.query((x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL)):
        if o.id == w.id:
            continue
        if isinstance(o, Wire):
            qs = entity_intersections(w, o)
            qs += [q for q in (o.points[0], o.points[-1]) if w.distance(q) <= TOL]
        elif isinstance(o, Insert):
            qs = [q for _n, q in o.pin_points() if w.distance(q) <= TOL]
        else:
            continue
        for q in qs:
            out.add(round(_poly_param(pts, cum, q), 9))
    return pts, cum, sorted(out)


def only_crossed_at(sheet, w, q):
    """The wires w only crosses (or touches) at q, a point on it: in their middle, with no
    wire end and no pin at q; [] at a junction (a wire end or a pin there: joined) or where
    it meets no other wire. An end of a piece of w left at such a point would join them as a
    tee (the owner, 1 Dec 2026: "A trimmed wire must not join a wire it only crossed")."""
    crossed = []
    for o in sheet.query_point(q, TOL):
        if o.id == w.id:
            continue
        if isinstance(o, Insert):
            if any(_same(r, q) for _n, r in o.pin_points()):
                return []
            continue
        if not isinstance(o, Wire):
            continue
        if _same(o.points[0], q) or _same(o.points[-1], q):
            return []
        if o.distance(q) <= TOL:
            crossed.append(o)
    return crossed


class _Spot:
    """A pin's point, measured as a wire is (distance)."""

    def __init__(self, q):
        self.q = q

    def distance(self, p):
        return G.dist(self.q, p)


def near_unjoined(sheet, w, q):
    """What a piece of w ending at q would end a hair from without joining: the other wires
    and the pins nearer than PULL to q but not on it ([] when q is on a pin or another wire's
    end: joined there). A cut there (Trim at a line drawn beside a wire w crosses: a bill of
    materials' column line 0.0056" from one, the long battery, 0.32.3, seed 32304, step 461)
    would leave its end looking joined and not joined."""
    near = []
    for o in sheet.query_point(q, PULL):
        if o.id == w.id:
            continue
        if isinstance(o, Insert):
            for _n, r in o.pin_points():
                d = G.dist(r, q)
                if d <= TOL:
                    return []
                if d < PULL:
                    near.append(_Spot(r))
            continue
        if not isinstance(o, Wire):
            continue
        if _same(o.points[0], q) or _same(o.points[-1], q):
            return []
        if TOL < o.distance(q) < PULL:
            near.append(o)
    return near


def stop_short(sheet, w, pts, cum, cuts, s, way):
    """Where a piece of w kept on the side way (-1: before s, 1: after) ends for a cut at s
    (a distance along it, on cuts): s, or, where s only crosses a wire (only_crossed_at) or
    comes a hair from a wire or pin it doesn't join (near_unjoined), half a jump's length on
    paper short of it (crossings.SIZE), farther where that end
    would still be within half of that of the wire (a slant, or a wire touched at a bend);
    never past the next cut on that side (a pin or junction there: it ends on it, or short
    of it in turn when that is a crossing too). 0 or the wire's length: no piece is left."""
    from .crossings import SIZE
    gap = SIZE * sheet.k()
    total = cum[-1]
    while TOL < s < total - TOL:
        q = _poly_piece(pts, cum, s, s)[0]
        crossed = only_crossed_at(sheet, w, q) or near_unjoined(sheet, w, q)
        if not crossed:
            return s
        if way < 0:
            nxt = max([c for c in cuts if c < s - TOL], default=0.0)
        else:
            nxt = min([c for c in cuts if c > s + TOL], default=total)
        back = gap
        while abs(nxt - s) - back > TOL:
            t = s + way * back
            q = _poly_piece(pts, cum, t, t)[0]
            if min(o.distance(q) for o in crossed) >= gap / 2:
                return t
            back *= 2
        s = nxt
    return s


def trim_wire(sheet, w, click):
    """Trim wire at click: the part of w between the nearest points on either side where it
    meets another wire or a pin, or bends, goes (to the wire's end when there is none on that
    side: the owner, 0.16: a bent wire crossing nothing went whole, "Trim wire should not
    function as delete wire in those instances"). Returns (the pieces left, as new wires
    keeping its layer, color and number; the points where the cut part met the rest)."""
    pts, cum, cuts = _hits(sheet, w)
    cuts = sorted(set(cuts) | {round(c, 9) for c in cum[1:-1]})     # (its bends)
    total = cum[-1]
    s0 = _poly_param(pts, cum, click)
    lo = max([s for s in cuts if TOL < s < s0 - TOL], default=0.0)
    hi = min([s for s in cuts if s0 + TOL < s < total - TOL], default=total)
    keep = dict(layer=w.layer, color=w.color, num=w.num, num_lock=w.num_lock,
                own_num=w.own_num, same_num=w.same_num, from_term=w.from_term,
                awg=w.awg,
                    show_color=w.show_color, show_gauge=w.show_gauge, pin_tap=w.pin_tap,
                    num_spot=w.num_spot,
                    tap_style=w.tap_style, dash=w.dash)
    # (cut where it only crossed a wire: its ends stop short of that wire, unjoined; a piece
    # shorter than that goes)
    lo = stop_short(sheet, w, pts, cum, cuts, lo, -1)
    hi = stop_short(sheet, w, pts, cum, cuts, hi, 1)
    out, ends = [], []
    if lo > TOL:
        piece = _poly_piece(pts, cum, 0.0, lo)
        out.append(Wire(piece, **_cut_keeps(w, 0.0, lo), **keep))
        ends.append(tuple(piece[-1]))
    else:
        ends.append(tuple(pts[0]))
    if total - hi > TOL:
        piece = _poly_piece(pts, cum, hi, total)
        out.append(Wire(piece, **_cut_keeps(w, hi, total), **keep))
        ends.append(tuple(piece[0]))
    else:
        ends.append(tuple(pts[-1]))
    return out, ends


def covered(w, o):
    """Does wire w lie entirely on wire o (drawn over it)?"""
    for a, b in zip(w.points, w.points[1:]):
        for q in (a, b, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)):
            if o.distance(q) > TOL:
                return False
    return True


def _drop_if_covered(ed, sheet, w):
    """Remove w when another wire already runs everywhere it does. True if removed."""
    x0, y0, x1, y1 = w.bbox()
    for o in sheet.query((x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL)):
        if o.id == w.id or not isinstance(o, Wire):
            continue
        # (two identical wires: the one with its own number, else the older, stays)
        if covered(w, o) and (not covered(o, w) or (wire_rank(w), -_order(w.id)) <=
                              (wire_rank(o), -_order(o.id))):
            ed.remove(sheet, w.id)
            return True
    return False


def _order(eid):
    return eid if isinstance(eid, (int, float)) else 0


def _labels_between(w, lo, hi, attr="labels"):
    """The labels (Wire number label) of w between lo and hi along it, measured from lo: what
    a piece of it cut from lo to hi keeps. attr "gauge_at": its gauge label's place (Scoot);
    "num_at": its number's places (Scoot)."""
    return [t - lo for t in getattr(w, attr) if lo - TOL <= t <= hi + TOL]


def _joined_labels(a, a_reversed, b, b_reversed, gap=0.0, attr="labels"):
    """The labels of a and b on the wire made of a then b (a reversed when its first point is
    where they meet, b reversed when its last is; gap: the piece between them, when they
    don't meet), measured along it. attr "gauge_at": its gauge label's place, a's if it has
    one (Wire keeps the first)."""
    la, lb = a.length(), b.length()
    out = [(la - t) if a_reversed else t for t in getattr(a, attr)]
    out += [la + gap + ((lb - t) if b_reversed else t) for t in getattr(b, attr)]
    return out


def _cut_keeps(w, lo, hi):
    """What a piece of w cut from lo to hi along it keeps of its placed labels, and its cable's
    Named by device and end texts (Properties)."""
    return dict(labels=_labels_between(w, lo, hi),
                gauge_at=_labels_between(w, lo, hi, "gauge_at"),
                num_at=_labels_between(w, lo, hi, "num_at"),
                by_device=w.by_device, end_texts=dict(w.end_texts))


def _joined_named(a, b):
    """The Named by device and end texts of the wire a and b joined make: a's, then b's."""
    return dict(by_device=a.by_device if a.by_device is not None else b.by_device,
                end_texts=dict(b.end_texts, **a.end_texts))


def join_at(ed, sheet, points):
    """Join the two wires meeting end to end at each point, into one, where nothing else
    meets them there (no pin, no third wire): a wire carried on from another's end is one
    wire. Returns how many joins."""
    from .model import _tidy
    n = 0
    for p in points:
        near = _near(sheet, p)
        ends, through = [], False
        for e in near:
            if not isinstance(e, Wire):
                continue
            at = [i for i in (0, -1) if _same(e.points[i], p)]
            if at:
                ends.extend((e, i) for i in at)
            elif e.distance(p) <= TOL:
                through = True
        if len(ends) != 2 or through or ends[0][0].id == ends[1][0].id or pins_on(sheet, p):
            continue
        (a, ia), (b, ib) = sorted(ends, key=lambda t: (-wire_rank(t[0]), _order(t[0].id)))
        if a.layer != b.layer or a.awg != b.awg:
            # (a 480 V wire meeting a 120 V one, or a 10 AWG one a 12: they stay two wires,
            # each keeping its layer and size, 0.18.2)
            continue
        pa = list(a.points) if ia == -1 else list(reversed(a.points))
        pb = list(b.points) if ib == 0 else list(reversed(b.points))
        # (not when b goes back along a: joined, the wire would fold back over itself, the
        # battery, seed 306: a bus wire laid on another wire the other way, and a pin left in
        # the middle of the fold)
        # (by the angle between them, as doubles_back measures: an end a hair off the other's
        # line, 52455.999999999985 for 52456 far from the origin, passed a fixed tolerance and
        # was joined into a fold, the long battery on GitHub, seed 3283)
        if doubles_back([pa[-2], p, pb[1]]):
            continue
        merged = _tidy(pa + pb[1:])
        if len(merged) < 2 or doubles_back(merged):
            continue
        ed.remove(sheet, b.id)
        ed.change(sheet, a.copy(points=merged, show_color=a.show_color if a.show_color is not
                                None else b.show_color,
                                show_gauge=a.show_gauge if a.show_gauge is not None else
                                b.show_gauge, num_spot=a.num_spot or b.num_spot,
                                labels=_joined_labels(a, ia != -1, b, ib != 0),
                                gauge_at=_joined_labels(a, ia != -1, b, ib != 0,
                                                        attr="gauge_at"),
                                num_at=_joined_labels(a, ia != -1, b, ib != 0,
                                                      attr="num_at"),
                                **_joined_named(a, b)))
        n += 1
    return n


def _ends(ws):
    seen, out = set(), []
    for w in ws:
        for p in (w.points[0], w.points[-1]):
            k = (round(p[0], 9), round(p[1], 9))
            if k not in seen:
                seen.add(k)
                out.append(tuple(p))
    return out


def tidy_new(ed, sheet, w):
    """Cleanup as a wire is drawn: a wire drawn where one already runs isn't added twice, and
    one carried on from another wire's end joins it. Returns "duplicate", "joined" or None."""
    if _drop_if_covered(ed, sheet, w):
        return "duplicate"
    joined = join_at(ed, sheet, _ends([w]))
    cur = sheet.entities.get(w.id)
    split_corner_taps(ed, sheet, [cur] if isinstance(cur, Wire) else [])
    return "joined" if joined else None


def _straight_on(u, v):
    """Do legs u and v (directions out of one point) run on from each other in a line?"""
    return abs(u[0] * v[1] - u[1] * v[0]) <= 1e-9 * max(1.0, abs(u[0]) + abs(u[1])) * \
        max(1.0, abs(v[0]) + abs(v[1])) and u[0] * v[0] + u[1] * v[1] < 0


def _corner_at(w, p):
    """The index of w's corner (a point between its ends) at p, or None."""
    for i in range(1, len(w.points) - 1):
        if _same(w.points[i], p):
            return i
    return None


def _leg_out(w, i, toward):
    q, r = w.points[i], w.points[i + toward]
    return (r[0] - q[0], r[1] - q[1])


def split_corner_taps(ed, sheet, ws):
    """A wire whose end lands on another wire's corner and carries straight on from one of its
    legs (a line of drives fed down a column: each drop drawn on from the corner of the one
    before): the other wire is cut at that corner, so its leg turning off is a wire of its own,
    a tap off the run, numbered -1, -2... (the owner, 0.19.11: "all my connections to each
    drive s1 and s2 are staying the same wire instead of offering -1, -2"). Both ways round: an
    end of w on another's corner, and another's end on a corner of w. Returns how many wires
    were cut."""
    cut = 0
    todo = [w for w in ws if isinstance(w, Wire)]
    seen = set()
    while todo:
        w = todo.pop()
        if w.id not in sheet.entities or w.id in seen:
            continue
        seen.add(w.id)
        pairs = []                       # (the wire cut, its corner index, the wire on it)
        for end in (0, -1):
            p = w.points[end]
            u = _leg_out(w, 0 if end == 0 else len(w.points) - 1, 1 if end == 0 else -1)
            for o in _near(sheet, p):
                if not isinstance(o, Wire) or o.id == w.id:
                    continue
                i = _corner_at(o, p)
                if i is not None and (_straight_on(u, _leg_out(o, i, -1)) or
                                      _straight_on(u, _leg_out(o, i, 1))):
                    pairs.append((o, i))
        for i in range(1, len(w.points) - 1):
            p = w.points[i]
            for o in _near(sheet, p):
                if not isinstance(o, Wire) or o.id == w.id:
                    continue
                for end in (0, -1):
                    if not _same(o.points[end], p):
                        continue
                    u = _leg_out(o, 0 if end == 0 else len(o.points) - 1, 1 if end == 0 else -1)
                    if _straight_on(u, _leg_out(w, i, -1)) or _straight_on(u, _leg_out(w, i, 1)):
                        pairs.append((w, i))
        for o, i in pairs:
            o = sheet.entities.get(o.id)
            if not isinstance(o, Wire) or i >= len(o.points) - 1:
                continue
            # (both pieces keep its number to start: numbering gives the turning-off one its
            # own; its labels stay with the piece they are on)
            pts, cum = _poly_cum(o.points, False)
            at = cum[i]
            keep = dict(layer=o.layer, color=o.color, num=o.num, num_lock=o.num_lock,
                        own_num=o.own_num, same_num=o.same_num, from_term=o.from_term,
                        awg=o.awg,
                        show_color=o.show_color, show_gauge=o.show_gauge,
                        num_spot=o.num_spot, pin_tap=o.pin_tap, tap_style=o.tap_style, dash=o.dash)
            ed.remove(sheet, o.id)
            a = ed.add(sheet, Wire(_poly_piece(pts, cum, 0.0, at), **_cut_keeps(o, 0.0, at),
                                   **keep))
            b = ed.add(sheet, Wire(_poly_piece(pts, cum, at, cum[-1]),
                                   **_cut_keeps(o, at, cum[-1]), **keep))
            cut += 1
            todo += [a, b]
            if o.id == w.id:
                break                    # (w itself cut: its pieces are looked at again)
    return cut


def doubles_back(pts):
    """Does the path turn straight back along itself anywhere (a leg running back over the one
    before it)? Such a wire looks like one straight wire but has a hidden corner, and a dot
    showed there (the owner's bus wires, 0.17.5: out past the last drive, then a click back)."""
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u = (b[0] - a[0], b[1] - a[1])
        v = (c[0] - b[0], c[1] - b[1])
        if abs(u[0] * v[1] - u[1] * v[0]) <= 1e-9 * max(1.0, G.dist(a, b) * G.dist(b, c)) \
                and u[0] * v[0] + u[1] * v[1] < 0:
            return True
    return False


def straighten(pts):
    """A route's points without the corners where it turns straight back along itself (a jog
    over and straight back: a dead end of no use, it goes on from there along the same line),
    and without a point twice. (Taking a dead end out can leave its neighbors one point twice,
    and the legs either side of it then a fold of their own, which doubles_back doesn't see
    across a leg of nothing: a bus fanned onto a terminal block's pins, the long battery, 0.28,
    seed 2803.)"""
    def same(a, b):
        return abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9
    out = []
    for q in pts:
        if not out or not same(out[-1], q):
            out.append(tuple(q))
    i = 1
    while 0 < i < len(out) - 1:
        if doubles_back(out[i - 1:i + 2]):
            del out[i]
            if same(out[i - 1], out[i]):
                del out[i]
            i = max(1, i - 1)
        else:
            i += 1
    return out


def unfold(sheet, pts):
    """A wire's points without a last (or first) leg running straight back over the one
    before it and ending on it: that end goes, the wire keeps its length (the owner's bus
    wires, 0.17.5, drawn out past the last drive and then back: a hidden corner with a dot).
    An end on a pin stays (the pin is connected there)."""
    pts = [tuple(q) for q in pts]
    for _side in (0, 1):
        while len(pts) >= 3:
            a, b, c = pts[-3], pts[-2], pts[-1]
            if not doubles_back([a, b, c]) or G.dist_to_segment(c, a, b) > TOL or \
                    pins_on(sheet, c):
                break
            pts.pop()
        pts.reverse()
    return pts


def cleanup(ed, sheet, ws=None):
    """Clean up wires (the given ones, or every wire on the sheet): wires of no length go,
    repeated and in-line points go, a wire drawn over another goes, and wires meeting end to
    end with nothing else there become one. Returns the counts, with the wire ends left
    connected to nothing ("loose"). A wire that doubles back over itself at an end loses the
    doubled piece (unfold)."""
    from .model import _tidy
    ws = list(sheet.wires() if ws is None else ws)
    got = {"empty": 0, "tidied": 0, "duplicates": 0, "joined": 0, "split": 0, "loose": 0}
    for w in ws:
        cur = sheet.entities.get(w.id)
        if not isinstance(cur, Wire):
            continue
        pts = _tidy(unfold(sheet, cur.points))
        if len(pts) < 2:
            ed.remove(sheet, cur.id)
            got["empty"] += 1
            continue
        if [list(q) for q in cur.points] != pts:
            ed.change(sheet, cur.copy(points=pts))
            got["tidied"] += 1
    for w in ws:
        cur = sheet.entities.get(w.id)
        if isinstance(cur, Wire) and _drop_if_covered(ed, sheet, cur):
            got["duplicates"] += 1
    left = [sheet.entities[w.id] for w in ws if isinstance(sheet.entities.get(w.id), Wire)]
    got["joined"] = join_at(ed, sheet, _ends(left))
    # (a wire carried straight on from another's corner: that one cut there, its leg turning
    # off a tap of its own, 0.19.11)
    got["split"] = split_corner_taps(ed, sheet, [w for w in (
        sheet.wires() if ws is None else [sheet.entities.get(x.id) for x in ws])
        if isinstance(w, Wire)])
    for w in sheet.wires() if ws is None else [sheet.entities.get(w.id) for w in ws]:
        if not isinstance(w, Wire):
            continue
        for p in (w.points[0], w.points[-1]):
            if not connects_at(sheet, p, exclude=w.id):
                got["loose"] += 1
    return got


# ---- Delete component: the wire it sat on is joined back up ---------------------------------
def _ahead(p, q, d):
    """Is q straight ahead of p in direction d (on the line, past p)?"""
    v = (q[0] - p[0], q[1] - p[1])
    L = (d[0] * d[0] + d[1] * d[1]) ** 0.5
    return abs(v[0] * d[1] - v[1] * d[0]) <= TOL * L and v[0] * d[0] + v[1] * d[1] > TOL


def heal(ed, sheet, ins):
    """After the symbol ins is taken away: join back up the wires that ran into it, pin to
    pin, where two of its pins face each other in line (straight across or up and down) with
    one wire each, leaving away from each other: a contact on a rung leaves the rung whole, a
    3-pole breaker its three wires. Returns how many wires were joined."""
    from .model import _tidy
    pins = [tuple(q) for _n, q in ins.pin_points()]
    ends = {}
    for q in pins:
        got = [(e, i) for e in _near(sheet, q) if isinstance(e, Wire)
               for i in (0, -1) if _same(e.points[i], q)]
        if len(got) == 1 and not pins_on(sheet, q):     # (one wire, no other symbol there)
            ends[q] = got[0]
    pairs = []
    for x, a in enumerate(pins):
        for b in pins[x + 1:]:
            if a not in ends or b not in ends:
                continue
            if abs(a[1] - b[1]) > TOL and abs(a[0] - b[0]) > TOL:
                continue                                # (not in line)
            if _pin_between(sheet, a, b, ins.id):
                continue
            pairs.append((abs(a[0] - b[0]) + abs(a[1] - b[1]), a, b))
    used, n = set(), 0
    for _d, a, b in sorted(pairs):
        if a in used or b in used:
            continue
        (wa, ia), (wb, ib) = ends[a], ends[b]
        wa, wb = sheet.entities.get(wa.id), sheet.entities.get(wb.id)
        if not isinstance(wa, Wire) or not isinstance(wb, Wire) or wa.id == wb.id or \
                wa.layer != wb.layer or wa.awg != wb.awg:
            continue
        pa = list(wa.points) if ia == -1 else list(reversed(wa.points))   # ... to a
        pb = list(wb.points) if ib == 0 else list(reversed(wb.points))    # b to ...
        ab = (b[0] - a[0], b[1] - a[1])
        qa, qb = pa[-2], pb[1]
        # both wires must carry on the line through the two pins, away from each other (the
        # pins of one side of a 3-pole device line up too, but their wires run across it)
        if not (_ahead(a, qa, (-ab[0], -ab[1])) and _ahead(b, qb, ab)):
            continue
        merged = _tidy(pa + pb)
        if len(merged) < 2:
            continue
        labels = _joined_labels(wa, ia != -1, wb, ib != 0, G.dist(a, b))
        gauge = _joined_labels(wa, ia != -1, wb, ib != 0, G.dist(a, b), "gauge_at")
        nums = _joined_labels(wa, ia != -1, wb, ib != 0, G.dist(a, b), "num_at")
        if wire_rank(wb) > wire_rank(wa):
            wa, wb = wb, wa
            merged = merged[::-1]
            total = sum(G.dist(x, y) for x, y in zip(merged, merged[1:]))
            labels = [total - t for t in labels]
            gauge = [total - t for t in gauge]
            nums = [total - t for t in nums]
        ed.remove(sheet, wb.id)
        ed.change(sheet, wa.copy(points=merged, labels=labels, gauge_at=gauge, num_at=nums,
                                 **_joined_named(wa, wb)))
        used.update((a, b))
        n += 1
    return n


def _pin_between(sheet, a, b, skip):
    """Is a pin of a symbol other than the one of id skip on the line from a to b, between
    them? Joined there, the wire would run through it, wired to it on the way (the sweep,
    0.38, seed 11112, step 1838: a terminal sitting over a motor's pin moved away, and its two
    wires joined through the motor's pin)."""
    box = (min(a[0], b[0]) - TOL, min(a[1], b[1]) - TOL,
           max(a[0], b[0]) + TOL, max(a[1], b[1]) + TOL)
    for e in sheet.query(box):
        if not isinstance(e, Insert) or e.id == skip:
            continue
        for _n, q in e.pin_points():
            if not _same(q, a) and not _same(q, b) and G.dist_to_segment(q, a, b) <= TOL:
                return True
    return False


MISS = 0.03125      # paper inches: a wire end this near a pin or wire without joining it


PULL = 0.01         # real inches: a moved wire end this near a pin or wire is put on it


def moved_ends(sheet, changed):
    """[(wire id, 0 or -1)] of the wire ends the changed copies (not yet written) move."""
    out = []
    for e in changed:
        old = sheet.entities.get(e.id)
        if not isinstance(e, Wire) or not isinstance(old, Wire) or len(e.points) < 2:
            continue
        for i in (0, -1):
            if G.dist(e.points[i], old.points[i]) > TOL:
                out.append((e.id, i))
    return out


def pull_on(ed, sheet, ends, hi=PULL):
    """Wire ends an edit moved (Stretch, a grip) that stop less than hi from a pin or another
    wire without joining it are put exactly on it: the nearest pin, or the nearest point of
    the nearest run (the owner's choice, 0.18.3, "pull close ends on": a gap of a few
    thousandths is never meant; the battery, seed 1803, a tap end on a nearly flat slanted
    wire stretched sideways stopped 0.0021" under a wire). Returns how many."""
    n = 0
    for wid, i in ends:
        w = sheet.entities.get(wid)
        if not isinstance(w, Wire) or len(w.points) < 2:
            continue
        p = w.points[i]
        if near_misses(sheet, [p], hi) == []:
            continue                    # (joined, or nothing that near)
        best = None
        box = (p[0] - hi, p[1] - hi, p[0] + hi, p[1] + hi)
        # (never onto a point its own wire is on already: a wire shorter than hi, its other
        # end on a pin, was pulled onto that pin too and left no length at all; the nightly
        # battery, 0.33.3, seed 202612064, step 476: a 0.008" wire moved by Stretch)
        rest = w.points[1:] if i == 0 else w.points[:-1]

        def own(q):
            return any(G.dist_to_segment(q, a, b) <= TOL for a, b in zip(rest, rest[1:])) \
                if len(rest) > 1 else G.dist(q, rest[0]) <= TOL
        for o in sheet.query(box):
            if isinstance(o, Wire) and o.id != w.id:
                for a, b in zip(o.points, o.points[1:]):
                    q, _t = G.closest_on_segment(p, a, b)
                    d = G.dist(p, q)
                    if TOL < d < hi and (best is None or d < best[0]) and not own(q):
                        best = (d, q, "wire")
            elif isinstance(o, Insert) and o.defn is not None and o.defn.pins:
                for _n, q in o.pin_points():
                    d = G.dist(p, q)
                    if TOL < d < hi and (best is None or d < best[0] + TOL) and not own(q):
                        best = (d, q, "pin")    # (a pin wins over a wire as near)
        along = _along_own_run(sheet, w, i, hi) if best is None or best[2] == "wire" else None
        if along is not None:
            # (slid along its own run onto the other wire: the run keeps its line, so what is
            # joined to it stays joined)
            pts = [list(q) for q in w.points]
            pts[i] = list(along)
            ed.change(sheet, w.copy(points=pts))
            n += 1
            continue
        if best is None:
            continue
        k = w.points[1] if i == 0 else w.points[-2]
        if abs(p[0] - k[0]) > TOL and abs(p[1] - k[1]) > TOL:
            # (a slanted run keeps its slant: only its end goes onto the point. end_moved
            # keeps a run square, so a slanted one became a square way with corners halfway:
            # the sweep, 0.32, seed 6001, a nearly flat wire 11,280" long pulled 0.0008",
            # its new legs 5,640" long, one through a pin)
            pts = [list(q) for q in w.points]
            pts[i] = list(best[1])
            got = w.copy(points=pts)
        else:
            got = w.end_moved(i, best[1])
        if not _keeps_joined(sheet, w, got, i):
            # (the end put on the nearest point slides its run sideways with it: when that
            # takes the run off a wire teed into it or a pin on it, the run stays and a piece
            # the length of the gap goes on to the point instead (the long battery, seed 4213:
            # an end stretched 0.0086" above a slanted wire was pulled 0.003" across, and the
            # wire teed into its run was left 0.003" away))
            pts = [list(q) for q in w.points]
            if i == 0:
                pts.insert(0, list(best[1]))
            else:
                pts.append(list(best[1]))
            got = w.copy(points=pts)
        if len(got.points) >= 2:
            ed.change(sheet, got)
            n += 1
    return n


def _along_own_run(sheet, w, i, hi):
    """Where wire w's end i, moved less than hi along the line of its own last run (longer or
    shorter), meets another wire, nearest first; None when it meets none that way."""
    p = w.points[i]
    k = w.points[1] if i == 0 else w.points[-2]
    L = G.dist(p, k)
    if L <= TOL:
        return None
    u = ((p[0] - k[0]) / L, (p[1] - k[1]) / L)
    reach = min(hi, L - TOL)
    a = (p[0] - u[0] * reach, p[1] - u[1] * reach)
    b = (p[0] + u[0] * hi, p[1] + u[1] * hi)
    box = (min(a[0], b[0]) - TOL, min(a[1], b[1]) - TOL, max(a[0], b[0]) + TOL,
           max(a[1], b[1]) + TOL)
    best = None
    for o in sheet.query(box):
        if not isinstance(o, Wire) or o.id == w.id:
            continue
        for c, d in zip(o.points, o.points[1:]):
            for x in G.segment_intersections(a, b, c, d):
                dd = G.dist(p, x)
                if TOL < dd < hi and (best is None or dd < best[0]):
                    best = (dd, x)
    return best[1] if best else None


def _keeps_joined(sheet, old, new, i):
    """Whether every other wire end and pin on wire old (but at its end i, the one moving)
    is still on new."""
    p = old.points[i]
    box = old.bbox()
    box = (box[0] - TOL, box[1] - TOL, box[2] + TOL, box[3] + TOL)
    spots = []
    for o in sheet.query(box):
        if isinstance(o, Wire) and o.id != old.id:
            spots += [o.points[0], o.points[-1]]
        elif isinstance(o, Insert) and o.defn is not None and o.defn.pins:
            spots += [q for _n, q in o.pin_points()]

    def on(w, q):
        return any(G.dist_to_segment(q, a, b) <= TOL for a, b in zip(w.points, w.points[1:]))
    return all(on(new, q) for q in spots if G.dist(q, p) > TOL and on(old, q))


def near_misses(sheet, points, hi=None):
    """Wire ends (points) that stop just short of a pin or another wire without joining it
    (the owner, 0.16: wires that look connected and aren't; the battery has found them in the
    program's own drawing, a user drawing with snaps off makes them): [(point, what it nearly
    meets: "pin 2 of CR101" or "a wire", how far)], nearer than hi (MISS on paper) but farther
    than TOL."""
    hi = MISS * sheet.k() if hi is None else hi
    out = []
    for p in points:
        box = (p[0] - hi, p[1] - hi, p[0] + hi, p[1] + hi)
        best = None
        joined = False
        touching = 0                    # (wires at p: its own wire is one)
        for o in sheet.query(box):
            if isinstance(o, Wire):
                own = G.dist(p, o.points[0]) <= TOL or G.dist(p, o.points[-1]) <= TOL
                if own:
                    touching += 1
                    continue            # (the wire this end belongs to, or one joined end on)
                for a, b in zip(o.points, o.points[1:]):
                    d = G.dist_to_segment(p, a, b)
                    if d <= TOL:
                        joined = True   # (on another wire's middle: a T)
                    elif d < hi and (best is None or d < best[2]):
                        best = (p, "a wire", d)
            elif isinstance(o, Insert) and o.defn is not None and o.defn.pins:
                for n, q in o.pin_points():
                    d = G.dist(p, q)
                    if d <= TOL:
                        joined = True
                    elif d < hi and (best is None or d < best[2]):
                        best = (p, "pin %s of %s" % (n, o.attrs.get("TAG") or o.block_name), d)
        if touching >= 2:
            joined = True               # (another wire's end here: joined end to end)
        if best is not None and not joined:
            out.append(best)
    return out
