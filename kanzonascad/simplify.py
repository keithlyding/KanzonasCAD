"""Simplify (0.35; the owner, Dec 8 2026: "when I pull drawings from manufacturers websites,
some of their drawings have so much unneeded detail. I have to manually go in and delete lines
and stuff"; asked: duplicates and overlaps, small details, inside detail kept to the outline).
No Qt: the command (commands.SimplifyCmd) asks for the objects and the choices, and puts
plan()'s answer in one edit.

- Duplicates and overlaps: lines, polylines, arcs and circles drawn twice (the same places,
  either way round) keep one; a line along a stretch another line or a polyline already draws
  goes; lines in one line that overlap or touch end to end become one line (one layer and
  color at a time); an arc on a circle drawn whole goes; pieces of no size go. The picture
  doesn't change.
- Small details: pieces joined end to end make a part; a part (or a circle) smaller than the
  size given, across and up and down, goes. A curve a PDF brings in as many short lines is one
  part, so it stays when the whole curve is big.
- Outline only: what can be seen from outside the drawing stays (a point of it with nothing
  between it and the outside, looking left, right, up or down), and the mounting holes:
  circles near the outline's edge, small beside it, with nothing drawn inside them. The rest
  goes: lines, curves, texts and hatches inside. Blocks and wires are never removed.

Lines, polylines, arcs and circles are what the first two look at; other objects are left as
they are. The work goes through cells of points and of pieces, never a walk of every pair:
a drawing of tens of thousands of lines is simplified in a moment."""

import math

from . import geometry as G
from . import model as M

TOL = 1e-5                  # (points this close are one: an imported drawing's rounding)
ATOL = 1e-7                 # (directions this close, in radians per unit of offset, are one)
GEOM = ("line", "polyline", "arc", "circle")
KEPT = ("insert", "wire", "wirecross")        # (never removed: blocks, and the electrical)
HOLE_SIZE = 0.25            # (a mounting hole is at most this part of the outline's short side)
HOLE_EDGE = 0.25            # (and its center at most this part of it from the outline's edge)


def _r(v):
    return round(v / TOL)


def _pkey(p):
    return (_r(p[0]), _r(p[1]))


class Plan:
    """What simplifying does: remove (ids), add (new objects: lines made of lines in one line),
    and the counts of each kind of work, for the command line."""

    def __init__(self):
        self.remove = set()
        self.add = []
        self.counts = {"duplicates": 0, "merged": 0, "empty": 0, "small": 0, "inside": 0}

    def say(self):
        c = self.counts
        out = []
        for k, label in (("duplicates", "drawn twice or over another"),
                         ("merged", "lines in a line made one"), ("empty", "of no size"),
                         ("small", "small details"), ("inside", "inside the outline")):
            if c[k]:
                out.append("%d %s" % (c[k], label))
        return ", ".join(out)


# ---- duplicates and overlaps -------------------------------------------------------------------
def _shape_key(e):
    """A key two objects drawing the same places share (rounded to TOL), or None."""
    if e.kind == "line":
        a, b = sorted([_pkey(e.p1), _pkey(e.p2)])
        return ("line", a, b)
    if e.kind == "polyline":
        pts = [_pkey(p) for p in e.points]
        if e.closed:
            if len(pts) > 1 and pts[0] == pts[-1]:
                pts = pts[:-1]
            if not pts:
                return None
            best = None
            for seq in (pts, pts[::-1]):
                i = seq.index(min(seq))
                rot = tuple(seq[i:] + seq[:i])
                best = rot if best is None or rot < best else best
            return ("closed", best)
        t = tuple(pts)
        return ("open", min(t, t[::-1]))
    if e.kind == "circle":
        return ("circle", _pkey(e.center), _r(e.radius))
    if e.kind == "arc":
        return ("arc", _pkey(e.center), _r(e.radius), _pkey(e.start_point()),
                _pkey(e.end_point()))
    return None


def _empty(e):
    if e.kind == "line":
        return G.dist(e.p1, e.p2) <= TOL
    if e.kind == "polyline":
        return all(G.dist(p, e.points[0]) <= TOL for p in e.points)
    if e.kind in ("circle", "arc"):
        return e.radius <= TOL or (e.kind == "arc" and
                                   math.radians(G.sweep(e.start, e.end)) * e.radius <= TOL)
    return False


def _carrier(a, b):
    """The line through a and b: (angle in [0, pi), signed distance of the line from 0,0, the
    unit direction)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    ang = math.atan2(uy, ux)
    if ang < 0:
        ang += math.pi
        ux, uy = -ux, -uy
    if ang >= math.pi - ATOL:
        ang -= math.pi
        ux, uy = -ux, -uy
    off = a[0] * -uy + a[1] * ux
    return ang, off, (ux, uy)


def _clusters(items, key, tol):
    """items sorted by key, cut where two in a row are more than tol apart."""
    items = sorted(items, key=key)
    out, cur, last = [], [], None
    for it in items:
        k = key(it)
        if cur and k - last > tol:
            out.append(cur)
            cur = []
        cur.append(it)
        last = k
    if cur:
        out.append(cur)
    return out


def _dedupe(ents, plan):
    seen = {}
    left = []
    for e in ents:
        if _empty(e):
            plan.remove.add(e.id)
            plan.counts["empty"] += 1
            continue
        k = _shape_key(e)
        if k is not None and k in seen:
            plan.remove.add(e.id)
            plan.counts["duplicates"] += 1
            continue
        if k is not None:
            seen[k] = e
        left.append(e)
    # (an arc on a circle drawn whole)
    whole = {(_pkey(e.center), _r(e.radius)) for e in left if e.kind == "circle"}
    for e in left:
        if e.kind == "arc" and (_pkey(e.center), _r(e.radius)) in whole:
            plan.remove.add(e.id)
            plan.counts["duplicates"] += 1
    left = [e for e in left if e.id not in plan.remove]
    # (lines in one line: each line a stretch of its carrier; polylines' pieces cover only)
    segs = []                       # (angle, offset, dir, t0, t1, entity or None, style)
    for e in left:
        if e.kind == "line":
            ang, off, u = _carrier(e.p1, e.p2)
            t = sorted((e.p1[0] * u[0] + e.p1[1] * u[1], e.p2[0] * u[0] + e.p2[1] * u[1]))
            segs.append((ang, off, u, t[0], t[1], e))
        elif e.kind == "polyline":
            pts = list(e.points) + ([e.points[0]] if e.closed and len(e.points) > 2 else [])
            for a, b in zip(pts, pts[1:]):
                if G.dist(a, b) > TOL:
                    ang, off, u = _carrier(a, b)
                    t = sorted((a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]))
                    segs.append((ang, off, u, t[0], t[1], None))
    for by_angle in _clusters(segs, lambda s: s[0], ATOL * 10):
        for group in _clusters(by_angle, lambda s: s[1], TOL):
            lines = [s for s in group if s[5] is not None]
            if not lines or len(group) < 2:
                continue
            covers = sorted((s[3], s[4]) for s in group if s[5] is None)
            # (a line inside a stretch a polyline draws goes)
            alone = []
            for s in lines:
                if any(c0 - TOL <= s[3] and s[4] <= c1 + TOL for c0, c1 in covers):
                    plan.remove.add(s[5].id)
                    plan.counts["duplicates"] += 1
                else:
                    alone.append(s)
            # (lines of one layer and color that overlap or touch: one line)
            styles = {}
            for s in alone:
                styles.setdefault((s[5].layer, s[5].color), []).append(s)
            for (layer, color), ss in styles.items():
                ss.sort(key=lambda s: s[3])
                run = [ss[0]]
                for s in ss[1:] + [None]:
                    if s is not None and s[3] <= max(r[4] for r in run) + TOL:
                        run.append(s)
                        continue
                    if len(run) > 1:
                        _merge(run, layer, color, plan)
                    run = [s]


def _merge(run, layer, color, plan):
    ang, off, u = run[0][0], run[0][1], run[0][2]
    t0, t1 = min(s[3] for s in run), max(s[4] for s in run)
    # (the points on the carrier at t0 and t1: off along the normal, t along the direction)
    nx, ny = -u[1], u[0]
    p1 = (nx * off + u[0] * t0, ny * off + u[1] * t0)
    p2 = (nx * off + u[0] * t1, ny * off + u[1] * t1)
    first = run[0][5]
    # (an end of one of the lines where it lands, so the new line's ends are the drawing's own
    # points, not ones worked out again)
    ends = [q for s in run for q in (s[5].p1, s[5].p2)]
    p1 = min(ends, key=lambda q: G.dist(q, p1))
    p2 = min(ends, key=lambda q: G.dist(q, p2))
    for s in run:
        plan.remove.add(s[5].id)
    plan.add.append(M.Line(p1, p2, layer=layer, color=color))
    plan.counts["merged"] += len(run) - 1


# ---- small details ------------------------------------------------------------------------------
def _ends(e):
    if e.kind == "line":
        return [e.p1, e.p2]
    if e.kind == "polyline" and not e.closed and len(e.points) > 1:
        return [e.points[0], e.points[-1]]
    if e.kind == "arc":
        return [e.start_point(), e.end_point()]
    return []


def parts(ents):
    """The pieces joined end to end: [[entity...]], through cells of the ends."""
    parent = list(range(len(ents)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    cells = {}
    for i, e in enumerate(ents):
        for p in _ends(e):
            kx, ky = math.floor(p[0] / (TOL * 4)), math.floor(p[1] / (TOL * 4))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j, q in cells.get((kx + dx, ky + dy), ()):
                        if G.dist(p, q) <= TOL:
                            a, b = find(i), find(j)
                            if a != b:
                                parent[a] = b
            cells.setdefault((kx, ky), []).append((i, p))
    out = {}
    for i, e in enumerate(ents):
        out.setdefault(find(i), []).append(e)
    return list(out.values())


def _box(es):
    bs = [e.bbox() for e in es]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs),
            max(b[3] for b in bs))


def _small(ents, size, plan):
    for part in parts(ents):
        b = _box(part)
        if max(b[2] - b[0], b[3] - b[1]) < size - TOL:
            for e in part:
                plan.remove.add(e.id)
            plan.counts["small"] += len(part)


# ---- outline only ------------------------------------------------------------------------------
class _Segs:
    """Straight pieces in cells, for looking along a line from a point."""

    def __init__(self, segs, box):
        self.box = box
        w = max(box[2] - box[0], box[3] - box[1], TOL)
        n = max(1, int(math.sqrt(len(segs) or 1)))
        self.cell = w / n
        self.cells = {}
        self.segs = segs
        for i, (a, b) in enumerate(segs):
            x0, x1 = sorted((a[0], b[0]))
            y0, y1 = sorted((a[1], b[1]))
            for kx in range(self._k(x0, 0), self._k(x1, 0) + 1):
                for ky in range(self._k(y0, 1), self._k(y1, 1) + 1):
                    self.cells.setdefault((kx, ky), []).append(i)

    def _k(self, v, axis):
        return int(math.floor((v - self.box[axis]) / self.cell))

    def clear(self, p, d):
        """Nothing between p and the outside looking along d (one of the four ways)."""
        axis = 0 if d[0] else 1
        step = d[0] or d[1]
        other = 1 - axis
        kx, ky = self._k(p[0], 0), self._k(p[1], 1)
        k = [kx, ky]
        end = self._k(self.box[2 + axis] if step > 0 else self.box[axis], axis)
        seen = set()
        while (k[axis] <= end + 1) if step > 0 else (k[axis] >= end - 1):
            for i in self.cells.get(tuple(k), ()):
                if i in seen:
                    continue
                seen.add(i)
                a, b = self.segs[i]
                lo, hi = sorted((a[other], b[other]))
                if not lo - TOL <= p[other] <= hi + TOL or abs(b[other] - a[other]) <= TOL:
                    continue
                s = (p[other] - a[other]) / (b[other] - a[other])
                at = a[axis] + s * (b[axis] - a[axis])
                if (at - p[axis]) * step > TOL * 10:
                    return False
            k[axis] += step
        return True


def _sweep(segs, axis, at, tol, corners=frozenset()):
    """Lines across the drawing at the coordinates at (sorted; axis 0: level lines, looked
    along from the left and the right; 1: upright ones, from below and above). Returns the
    indexes of the pieces each line meets first from either side (or within tol of it), and
    for each line the first and last place a piece crosses it (pieces lying along a line
    don't cross it; on the lines numbered in corners, nor does a piece only ending on it: the
    corner of a piece lying along it, not something in the way of looking along it)."""
    import bisect
    o = 1 - axis                    # (the coordinate the lines are at)
    n = len(at)
    first = [math.inf] * n
    last = [-math.inf] * n
    first2 = [math.inf] * n
    last2 = [-math.inf] * n
    hits = []
    for i, (a, b) in enumerate(segs):
        if abs(b[o] - a[o]) <= TOL:
            continue
        v0, v1 = (a[o], b[o]) if a[o] < b[o] else (b[o], a[o])
        j0 = bisect.bisect_left(at, v0 - TOL)
        j1 = bisect.bisect_right(at, v1 + TOL)
        slope = (b[axis] - a[axis]) / (b[o] - a[o])
        for j in range(j0, j1):
            x = a[axis] + (at[j] - a[o]) * slope
            hits.append((j, x, i))
            if x < first[j]:
                first[j] = x
            if x > last[j]:
                last[j] = x
            if j in corners and (abs(at[j] - a[o]) <= TOL or abs(at[j] - b[o]) <= TOL):
                continue
            if x < first2[j]:
                first2[j] = x
            if x > last2[j]:
                last2[j] = x
    seen = {i for j, x, i in hits if x <= first[j] + tol or x >= last[j] - tol}
    return seen, first2, last2


WAYS = ((1, 0), (-1, 0), (0, 1), (0, -1))
INSET = TOL * 40         # (how far inside an object its outermost points are looked from)
CROSS = 8                  # (crossings of the sweep a piece on average)
SPANS = 2000000             # (about this many crossings of the sweep at most, however big)


def _seen_objects(geom):
    """The ids of the objects seen from outside: a piece of them met first by lines swept
    across the drawing; an object too small for the lines to meet, looked at along from its
    four outermost points."""
    segs, owner = [], []
    for e in geom:
        for line in e.outline():
            for a, b in zip(line, line[1:]):
                if G.dist(a, b) > TOL:
                    segs.append((a, b))
                    owner.append(e)
    box = _box(geom)
    w = max(box[2] - box[0], box[3] - box[1], TOL)
    total = sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in segs)
    # (about CROSS crossings a piece on average: few lines for a view of few pieces)
    h = max(w / 4096.0, total / (CROSS * max(1, len(segs))), total / SPANS, TOL)
    tol = max(TOL * 10, h * 1e-6)
    seen = set()
    for axis in (0, 1):
        o = 1 - axis
        # (lines h apart, and one along each piece lying level (or upright): such a piece is
        # seen from outside looking along it, past its ends, when nothing crosses its line
        # beyond them; a slot's side, open at the outline's edge)
        along = {}
        for i, (a, b) in enumerate(segs):
            if abs(b[o] - a[o]) <= TOL:
                along.setdefault(round(a[o] / TOL) * TOL, []).append(i)
        n = int((box[o + 2] - box[o]) / h) + 1
        at = sorted(set(box[o] + (j + 0.5) * h for j in range(n)) | set(along))
        where = {c: j for j, c in enumerate(at)}
        got, first, last = _sweep(segs, axis, at, tol, frozenset(where[c] for c in along))
        seen |= got
        for c, idx in along.items():
            j = where[c]
            for i in idx:
                a, b = segs[i]
                lo, hi = sorted((a[axis], b[axis]))
                # (an end on another piece's middle is behind it: a line from an edge in)
                if lo < first[j] - tol or hi > last[j] + tol:
                    seen.add(i)
    hit = {owner[i].id for i in seen}
    look = None
    for e in geom:
        if e.id in hit:
            continue
        x0, y0, x1, y1 = e.bbox()
        if x1 - x0 >= 2 * h or y1 - y0 >= 2 * h:
            continue                # (big enough one way: the lines met it, and not first)
        look = look or _Segs(segs, box)
        pts = [q for line in e.outline() for q in line]
        # (each a hair inside it, so a line ending on another isn't seen past that one's
        # middle: 3,0 to 3,1 on an outline's bottom edge)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ends = []
        for p, d in ((min(pts), (-1, 0)), (max(pts), (1, 0)),
                     (min(pts, key=lambda q: q[1]), (0, -1)),
                     (max(pts, key=lambda q: q[1]), (0, 1))):
            ends.append(((p[0] + max(-INSET, min(INSET, cx - p[0])),
                          p[1] + max(-INSET, min(INSET, cy - p[1]))), d))
        if any(look.clear(p, d) for p, d in ends):
            hit.add(e.id)
    return hit


def _hole(e, outline_box, inside_pts):
    if e.kind != "circle":
        return False
    w = min(outline_box[2] - outline_box[0], outline_box[3] - outline_box[1])
    if w <= TOL or 2 * e.radius > HOLE_SIZE * w:
        return False
    c = e.center
    edge = min(c[0] - outline_box[0], outline_box[2] - c[0], c[1] - outline_box[1],
               outline_box[3] - c[1])
    if edge > HOLE_EDGE * w:
        return False
    r2 = (e.radius - TOL) ** 2
    for q in inside_pts.near(c, e.radius):
        if q[1] is not e and (q[0][0] - c[0]) ** 2 + (q[0][1] - c[1]) ** 2 < r2 and \
                G.dist(q[0], c) > TOL:
            return False
    return True


class _Pts:
    def __init__(self, cell):
        self.cell = cell
        self.cells = {}

    def add(self, p, e):
        self.cells.setdefault((math.floor(p[0] / self.cell), math.floor(p[1] / self.cell)),
                              []).append((p, e))

    def near(self, p, r):
        n = int(math.ceil(r / self.cell))
        kx, ky = math.floor(p[0] / self.cell), math.floor(p[1] / self.cell)
        for i in range(kx - n, kx + n + 1):
            for j in range(ky - n, ky + n + 1):
                yield from self.cells.get((i, j), ())


VIEW_CELLS = 256            # (the drawing cut into this many cells across, to tell its views apart)


def views(geom):
    """The separate drawings among geom (a manufacturer's front, side and top views, or many
    parts side by side): [[entity...]]. Worked out on cells: those a piece runs through, and
    those closed in by them; each group of such cells touching is one view."""
    from collections import deque
    if not geom:
        return []
    box = _box(geom)
    w = max(box[2] - box[0], box[3] - box[1], TOL)
    cell = w / VIEW_CELLS
    nx = int((box[2] - box[0]) / cell) + 3
    ny = int((box[3] - box[1]) / cell) + 3

    def at(p):
        return (min(nx - 2, max(1, int((p[0] - box[0]) / cell) + 1)),
                min(ny - 2, max(1, int((p[1] - box[1]) / cell) + 1)))
    used = set()
    x0, y0, inv = box[0], box[1], 1.0 / cell
    for e in geom:
        for line in e.outline():
            for a, b in zip(line, line[1:]):
                ax, ay = (a[0] - x0) * inv + 1, (a[1] - y0) * inv + 1
                dx, dy = (b[0] - a[0]) * inv, (b[1] - a[1]) * inv
                steps = int(max(abs(dx), abs(dy)) * 2) + 1
                for t in range(steps + 1):
                    f = t / steps
                    used.add((int(ax + dx * f), int(ay + dy * f)))
            if len(line) == 1:
                used.add(at(line[0]))
    # (the cells outside every view: reached from the edge without crossing a used cell)
    out = {(0, 0)}
    todo = deque([(0, 0)])
    while todo:
        x, y = todo.popleft()
        for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= c[0] < nx and 0 <= c[1] < ny and c not in out and c not in used:
                out.add(c)
                todo.append(c)
    # (each group of the other cells touching, one view)
    label = {}
    groups = 0
    for start in used:
        if start in label:
            continue
        label[start] = groups
        todo = deque([start])
        while todo:
            x, y = todo.popleft()
            for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1), (x + 1, y + 1),
                      (x - 1, y - 1), (x + 1, y - 1), (x - 1, y + 1)):
                if 0 <= c[0] < nx and 0 <= c[1] < ny and c not in out and c not in label:
                    label[c] = groups
                    todo.append(c)
        groups += 1
    by = {}
    for k, e in enumerate(geom):
        line = e.outline()[0]
        by.setdefault(label[at(line[0])] if at(line[0]) in label else -1, []).append(e)
    return list(by.values())


def _outline_only(ents, others, plan):
    geom = [e for e in ents if e.kind in GEOM]
    if not geom:
        return
    for view in views(geom):
        _outline_of(view, others, plan)


def _outline_of(geom, others, plan):
    """Outline only for one view."""
    hit = _seen_objects(geom)
    seen = [e for e in geom if e.id in hit]
    if not seen:
        return
    obox = _box(seen)
    w = max(obox[2] - obox[0], obox[3] - obox[1], TOL)
    pts = _Pts(w / 50.0)
    for e in geom:
        for q in (_ends(e) or ([e.center] if e.kind in ("circle", "arc") else
                               list(getattr(e, "points", ())))):
            pts.add(q, e)
    keep = {e.id for e in seen}
    for e in geom:
        if e.id not in keep and _hole(e, obox, pts):
            keep.add(e.id)
    loose = {e.id for e in others}
    for e in geom + others:
        if e.id in keep or e.kind in KEPT or e.id in plan.remove:
            continue
        b = e.bbox()
        if e.id in loose and not (obox[0] - TOL <= b[0] and b[2] <= obox[2] + TOL and
                                obox[1] - TOL <= b[1] and b[3] <= obox[3] + TOL):
            continue                # (a text or hatch outside the outline stays)
        plan.remove.add(e.id)
        plan.counts["inside"] += 1


def plan(ents, dupes=True, small=None, outline=False):
    """What simplifying ents does (a Plan): dupes, duplicates and overlaps; small, a size
    (drawing units, inches as drawn) below which a part goes, or None; outline, keep only the
    outline and its mounting holes."""
    out = Plan()
    geom = [e for e in ents if e.kind in GEOM]
    others = [e for e in ents if e.kind not in GEOM and e.kind not in KEPT]
    if dupes:
        _dedupe(geom, out)
    left = [e for e in geom if e.id not in out.remove] + out.add
    steps = []
    if small:
        steps.append(lambda now: _small(now, float(small), out))
    if outline:
        steps.append(lambda now: _outline_only(now, others, out))
    for step in steps:
        step(left)
        # (a line made of lines in one line, removed by a later step: never added at all)
        made = {e.id for e in out.add}
        gone = out.remove & made
        out.add = [e for e in out.add if e.id not in gone]
        out.remove -= gone
        left = [e for e in left if e.id not in out.remove and e.id not in gone]
    return out
