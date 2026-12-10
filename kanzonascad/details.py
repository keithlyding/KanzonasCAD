"""Detail views (0.33; the owner, Dec 4 2026: "Is there a way to be able to show a blowup
"window" of a portion of a panel that will literally follow whatever its parent does?").

A detail is a pair: a Callout on the sheet it shows (its window, and a bubble with its letter
over the page of the sheet the detail is on) and a Detail where it is shown (on another sheet,
the usual way, or the same one), sharing a link number. What a detail shows isn't copied: it
is drawn from the callout's sheet as that sheet is now (render.py), so it follows every change
there, and it is never selected, edited or counted (bill of materials, tags, wire numbers) on
the detail's sheet. sync() keeps each pair whole and its texts true after every edit that
could change them (model._EditContext)."""
import math

from . import geometry as G
from . import model as M

# (detail letters skip I, O and Q: read as 1, 0 and O, as drafting practice does)
LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"
SAME_SHEET = "-"        # the bubble's page when the detail is on the callout's own sheet


def letter(n):
    """The n-th detail letter, from 0: A ... Z, then AA, AB ..."""
    k = len(LETTERS)
    out = ""
    n += 1
    while n > 0:
        n -= 1
        out = LETTERS[n % k] + out
        n //= k
    return out


def views(project):
    """[(sheet, entity)] of every callout and detail in the project."""
    out = []
    for s in project.sheets:
        for eid in sorted(s.views):
            e = s.entities.get(eid)
            if e is not None:
                out.append((s, e))
    return out


def pairs(project):
    """{link: (callouts [(sheet, Callout)], details [(sheet, Detail)])}."""
    out = {}
    for s, e in views(project):
        got = out.setdefault(e.link, ([], []))
        got[0 if isinstance(e, M.Callout) else 1].append((s, e))
    return out


def partner(project, sheet, ent):
    """(sheet, entity) of the other half of a callout's or detail's pair, or None."""
    want = M.Detail if isinstance(ent, M.Callout) else M.Callout
    for s, e in views(project):
        if isinstance(e, want) and e.link == ent.link:
            return s, e
    return None


def new_link(project):
    return 1 + max([e.link for _s, e in views(project)] or [0])


def free_letter(project, taken=()):
    used = {e.letter for _s, e in views(project)} | set(taken)
    n = 0
    while letter(n) in used:
        n += 1
    return letter(n)


def ratio(paper_per_real):
    """A scale as a drafter writes it: 2:1, 1:1, 1:4, 3:2 (three figures at most)."""
    r = float(paper_per_real)
    if r <= 0:
        return "?"

    def num(v):
        return "%.3g" % v if v < 1000 else "%d" % round(v)
    if r >= 1:
        return "%s:1" % num(r)
    return "1:%s" % num(1.0 / r)


def parse_ratio(text, base=None):
    """A typed scale: 2:1, 1:4, a plain number (paper per real: 2, 0.5) or 2x (that many times
    base, paper per real). None when it isn't one."""
    t = (text or "").strip().lower().replace(" ", "")
    try:
        if t.endswith("x") and base is not None:
            v = float(t[:-1]) * base
        elif ":" in t:
            a, b = t.split(":", 1)
            v = float(a) / float(b)
        else:
            v = float(t)
    except (ValueError, ZeroDivisionError):
        return None
    if not math.isfinite(v) or v <= 0:
        return None
    return v


def scale_of(sheet, det):
    """A detail's scale, paper per real inch: its factor on its sheet's own scale."""
    return det.factor * sheet.scale


def texts(project, c_sheet, d_sheet, det):
    """(the callout's page, the detail's title, its second line) as they should read."""
    same = c_sheet is d_sheet
    page = SAME_SHEET if same else project.sheet_number(d_sheet)
    sub = "SCALE %s" % ratio(scale_of(d_sheet, det))
    if not same:
        sub += ", FROM SHEET %s" % project.sheet_number(c_sheet)
    return page, "DETAIL %s" % det.letter, sub


def touched(ed):
    """Could the edit have changed a detail's pair or its texts: a callout or detail added,
    changed or erased, or the sheets (added, removed, moved, renumbered, rescaled)?"""
    for op in ed.ops:
        if op[0] == "ent":
            if (op[3] or {}).get("kind") in ("callout", "detail") or \
                    (op[4] or {}).get("kind") in ("callout", "detail"):
                return True
        elif op[0] in ("sheet", "order", "meta", "settings"):
            return True
    return False


def sync(ed, project):
    """Each detail whole and its texts true (in the edit ed, so Undo takes it back with what
    caused it):
    - a callout or detail copied (or pasted) with its other half gets a link and a letter of
      its own; one copied alone is left out (a detail shows one callout's window);
    - one whose other half is gone (erased, its sheet deleted) goes too;
    - each detail takes its callout's window and sheet, and both their texts (the page the
      detail is on, the scale and the page it comes from)."""
    if not any(s.views for s in project.sheets):
        return
    new = set()
    for op in ed.ops:
        if op[0] == "ent" and op[3] is None and op[4] is not None and \
                op[4].get("kind") in ("callout", "detail"):
            new.add((op[1], op[2]))
    got = pairs(project)
    taken = set()
    for link in sorted(got):
        callouts, details = got[link]
        old_c = [(s, e) for s, e in callouts if (s.id, e.id) not in new]
        old_d = [(s, e) for s, e in details if (s.id, e.id) not in new]
        new_c = [(s, e) for s, e in callouts if (s.id, e.id) in new]
        new_d = [(s, e) for s, e in details if (s.id, e.id) in new]
        if old_c or old_d:
            # (the pair that was there keeps the link; copies made in this edit pair up,
            # in order, and take a new one each)
            keep_c, keep_d = old_c[:1], old_d[:1]
            extra = old_c[1:] + old_d[1:]
            if not keep_c and new_c:
                keep_c, new_c = new_c[:1], new_c[1:]
            if not keep_d and new_d:
                keep_d, new_d = new_d[:1], new_d[1:]
        else:
            keep_c, keep_d = new_c[:1], new_d[:1]
            new_c, new_d = new_c[1:], new_d[1:]
            extra = []
        for s, e in extra:
            ed.remove(s, e.id)
        for (cs, c), (ds, d) in zip(new_c, new_d):
            nl = new_link(project)
            lt = free_letter(project, taken)
            taken.add(lt)
            ed.change(cs, c.copy(link=nl, letter=lt))
            ed.change(ds, d.copy(link=nl, letter=lt))
        for s, e in new_c[len(new_d):] + new_d[len(new_c):]:
            ed.remove(s, e.id)
        if not keep_c or not keep_d:
            for s, e in keep_c + keep_d:
                ed.remove(s, e.id)
    # letters: one pair a letter (two pairs pasted from another project may share one)
    seen = set()
    for link, (callouts, details) in sorted(pairs(project).items()):
        if not callouts or not details:
            continue
        (cs, c), (ds, d) = callouts[0], details[0]
        lt = c.letter
        if not lt or lt in seen:
            lt = free_letter(project, seen)
        seen.add(lt)
        page, title, sub = texts(project, cs, ds, d.copy(letter=lt))
        if c.letter != lt or c.page != page:
            ed.change(cs, c.copy(letter=lt, page=page))
        if d.letter != lt or d.title != title or d.sub != sub or d.src != cs.id or \
                tuple(d.box) != tuple(c.box) or d.shape != c.shape:
            ed.change(ds, d.copy(letter=lt, title=title, sub=sub, src=cs.id,
                                 box=list(c.box), shape=c.shape))


def source(project, det):
    """The sheet a detail shows (its callout's), or None."""
    return project.sheet_by_id(det.src) if det.src is not None else None


def inside(det, q):
    """Is a point of the callout's sheet inside the detail's window?"""
    x0, y0, x1, y1 = det.box
    if det.shape == "circle":
        return G.dist(q, ((x0 + x1) / 2, (y0 + y1) / 2)) <= (x1 - x0) / 2 + 1e-9
    return x0 - 1e-9 <= q[0] <= x1 + 1e-9 and y0 - 1e-9 <= q[1] <= y1 + 1e-9


def shown(sheet, det):
    """The objects of the callout's sheet a detail shows (those that reach its window's box),
    without callouts, details and wire crossings (a crossing is drawn by its wire's jump)."""
    return [e for e in sheet.query(det.box)
            if not isinstance(e, (M.Callout, M.Detail, M.WireCross))]


# ---- plain lines (DXF) -------------------------------------------------------------------
def _clip_rect(a, b, box):
    """The part of segment a-b inside box (Liang-Barsky), or None."""
    x0, y0, x1, y1 = box
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-15:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return ((a[0] + dx * t0, a[1] + dy * t0), (a[0] + dx * t1, a[1] + dy * t1))


def _clip_circle(a, b, c, r):
    """The part of segment a-b inside the circle, or None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    fx, fy = a[0] - c[0], a[1] - c[1]
    A = dx * dx + dy * dy
    if A < 1e-24:
        return (a, b) if fx * fx + fy * fy <= r * r else None
    B = 2 * (fx * dx + fy * dy)
    C = fx * fx + fy * fy - r * r
    disc = B * B - 4 * A * C
    if disc < 0:
        return None
    s = math.sqrt(disc)
    t0, t1 = max(0.0, (-B - s) / (2 * A)), min(1.0, (-B + s) / (2 * A))
    if t0 > t1:
        return None
    return ((a[0] + dx * t0, a[1] + dy * t0), (a[0] + dx * t1, a[1] + dy * t1))


def clip(det, a, b):
    """The part of segment a-b (on the callout's sheet) inside the detail's window, or None."""
    x0, y0, x1, y1 = det.box
    if det.shape == "circle":
        return _clip_circle(a, b, ((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) / 2)
    return _clip_rect(a, b, det.box)


def _plain(e):
    """An object as plain lines and texts: block references broken into what they draw,
    composites into their parts (a multi-line text into its lines: its exploded() is itself,
    the battery, seed 3301)."""
    if isinstance(e, M.Insert):
        out = []
        for x in e.world_entities():
            out.extend(_plain(x))
        return out
    if isinstance(e, M.Composite):
        out = []
        for x in e.parts():
            out.extend(_plain(x))
        return out
    return [e]


def plain_entities(project, det):
    """What a detail shows as plain objects on its own sheet, for a DXF: every line and curve
    of the callout's sheet cut at the window and brought here (curves as short lines), and the
    texts wholly inside it; with its wire numbers and cross-references. On the detail's
    layer."""
    from . import xrefs, wirenums
    src = source(project, det)
    if src is None:
        return []
    f = det.factor
    out = []
    lay, color = det.layer, None
    pieces = []
    for e in shown(src, det):
        if isinstance(e, M.Picture):
            continue
        lay_e = project.layers.get(e.layer)
        if lay_e is not None and not lay_e.visible:
            continue
        pieces.extend(_plain(e))
    texts = [x for x in pieces if isinstance(x, M.Text)]
    texts += xrefs.texts(project, src)
    # (a wire number as before, on layer 0; none for a wire on a layer that's off, as its wire)
    texts += [t.copy(layer="0") for t in wirenums.labels(project, src)
              if project.layers.get(t.layer) is None or project.layers[t.layer].visible]
    for x in pieces:
        if isinstance(x, M.Text) or isinstance(x, M.Picture):
            continue
        for pl in x.outline():
            for a, b in zip(pl, pl[1:]):
                got = clip(det, a, b)
                if got is None or G.dist(got[0], got[1]) < 1e-12:
                    continue
                # (its own line type with it, its dashes as large as the detail shows them)
                d = getattr(x, "dash", None)
                out.append(M.Line(det.to_here(got[0]), det.to_here(got[1]),
                                  d * f if d else d, layer=x.layer, color=x.color))
    for t in texts:
        bb = t.bbox()
        if not all(inside(det, q) for q in ((bb[0], bb[1]), (bb[2], bb[3]),
                                             (bb[0], bb[3]), (bb[2], bb[1]))):
            continue
        out.append(M.Text(det.to_here(t.pos), t.text, t.height * f, t.angle, t.align,
                          t.valign, layer=t.layer or lay, color=t.color or color))
    return out
