"""DIN rail hidden behind the parts on it (Benji, Dec 18 2026: "I used a wipeout to hide the
din rail behind devices ... If there was a per sheet or per dinrail setting to hide din rail
if it's behind a printing layer, basically don't hide if it's behind the non-printing airgaps
layer"; the owner: "I love the idea of hiding the din rail").

A rail whose Hidden behind parts is on (`hides`) is drawn without what lies inside the outline
of each footprint over it: the convex hull of the footprint's pieces on layers that print (an
Airgaps layer whose Print is off doesn't hide it; its labels don't either). Only how the rail
is drawn changes: it is still one piece, picked, snapped to and measured whole, and goes whole
to DXF and the bill of materials. No Qt here: the screen, prints and PDFs draw what
`visible_parts` gives."""
import math

from . import model as M

HIDE = "HIDE"           # (in the rail's attrs: "1" hidden behind parts; rails drawn before 0.39.8
                        # have none and are drawn whole, as they were)
EPS = 1e-9


def hides(rail):
    return isinstance(rail, M.Rail) and rail.attrs.get(HIDE) == "1"


def with_hide(rail, on):
    a = dict(rail.attrs)
    if on:
        a[HIDE] = "1"
    else:
        a.pop(HIDE, None)
    return rail.copy(attrs=a)


def _points(e):
    """Points whose hull holds piece e (a circle or an arc by 32 points round it)."""
    if isinstance(e, M.Line):
        return [e.p1, e.p2]
    if isinstance(e, M.Polyline):
        return list(e.points)
    if isinstance(e, M.Circle):
        c, r = e.center, e.radius
        return [(c[0] + r * math.cos(a), c[1] + r * math.sin(a))
                for a in (i * math.pi / 16 for i in range(32))]
    if isinstance(e, M.Arc):
        c, r = e.center, e.radius
        span = (e.end - e.start) % 360.0 or 360.0
        n = max(2, int(span / 11.25) + 1)
        return [(c[0] + r * math.cos(math.radians(e.start + span * i / (n - 1))),
                 c[1] + r * math.sin(math.radians(e.start + span * i / (n - 1))))
                for i in range(n)]
    if isinstance(e, M.Text):
        return []
    x0, y0, x1, y1 = e.bbox()
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def hull(points):
    """Their convex hull, counterclockwise (Andrew's monotone chain); fewer than 3 points or
    all on a line: []."""
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) < 3:
        return []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= EPS:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= EPS:
            upper.pop()
        upper.append(p)
    out = lower[:-1] + upper[:-1]
    return out if len(out) >= 3 else []


def outline(ins, counts):
    """A footprint's outline: the hull of its pieces whose layer counts(layer name) says
    print; [] for a symbol or none."""
    d = ins.defn
    if d is None or d.kind != "footprint":
        return []
    pts = []
    for w in ins.world_entities():
        if counts(w.layer):
            pts += _points(w)
    return hull(pts)


def covering(sheet, rail):
    """The footprints whose box reaches the rail's."""
    return [e for e in sheet.query(rail.bbox())
            if isinstance(e, M.Insert) and e.defn is not None and e.defn.kind == "footprint"]


def _inside(a, b, poly):
    """[t0, t1] of segment a-b strictly inside convex counterclockwise poly, or None
    (Cyrus-Beck; along an edge counts as outside: a rail edge lined up with a part's stays)."""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        ex, ey = q[0] - p[0], q[1] - p[1]
        # inside: to the left of each edge, cross(e, x - p) > 0
        num = ex * (a[1] - p[1]) - ey * (a[0] - p[0])
        den = ex * dy - ey * dx
        tol = EPS * math.hypot(ex, ey)
        if abs(den) < EPS:
            if num <= tol:
                return None
            continue
        t = -num / den
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t1 - t0 <= EPS:
            return None
    return t0, t1


def _cut(a, b, polys):
    """The pieces of segment a-b outside every poly."""
    spans = sorted(s for s in (_inside(a, b, p) for p in polys) if s is not None)
    if not spans:
        return [(a, b)]
    out, t = [], 0.0
    for s0, s1 in spans:
        if s0 > t + EPS:
            out.append((t, s0))
        t = max(t, s1)
    if t < 1.0 - EPS:
        out.append((t, 1.0))

    def at(u):
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
    return [(at(u0), at(u1)) for u0, u1 in out]


def _box(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def visible_parts(rail, outlines):
    """The rail's pieces with what lies inside the outlines taken out (lines, in its layer
    and color); its own pieces when no outline reaches it."""
    parts = rail.parts()
    rb = rail.bbox()
    polys = [p for p in outlines if p]
    polys = [p for p, b in ((p, _box(p)) for p in polys)
             if b[0] <= rb[2] and b[2] >= rb[0] and b[1] <= rb[3] and b[3] >= rb[1]]
    if not polys:
        return parts
    boxes = [_box(p) for p in polys]
    out = []
    for e in parts:
        pts = e.points + ([e.points[0]] if e.closed else []) if isinstance(e, M.Polyline) \
            else [e.p1, e.p2]
        x0 = min(p[0] for p in pts)
        x1 = max(p[0] for p in pts)
        y0 = min(p[1] for p in pts)
        y1 = max(p[1] for p in pts)
        near = [p for p, b in zip(polys, boxes)
                if b[0] <= x1 and b[2] >= x0 and b[1] <= y1 and b[3] >= y0]
        if not near:
            out.append(e)
            continue
        for a, b in zip(pts, pts[1:]):
            for q0, q1 in _cut(a, b, near):
                out.append(M.Line(q0, q1, layer=rail.layer, color=rail.color))
    return out
