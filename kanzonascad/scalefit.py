"""Choosing a panel sheet's scale: the room a sheet has, what fits at which scale, the best
scale, and a scale in plain words. No Qt (the Sheet scale window, scale_dialog.SheetScaleDialog,
shows what this works out).

Everything here is in two kinds of units: paper inches (what prints) and real inches (the
drawing, which is real size). At a scale s (paper / real, 1:4 = 0.25) a real length L prints
L * s long.
"""
import math

from . import model as M
from . import geometry as G

GAP = 6.0           # real inches between a cabinet's front and its side, when Fit leaves room
MARGIN = 0.25       # paper inches kept clear inside the zone frame and around the title block


def room(project, sheet):
    """What a sheet has room for, in paper inches (the same at every scale): (x0, y0, x1, y1)
    of the zone frame less MARGIN, and the corner title block's box (or None: a title block
    strip is already outside the zone frame, or there is none)."""
    k = sheet.k()
    x0, y0, x1, y1 = sheet.zone_frame()
    area = (x0 / k + MARGIN, y0 / k + MARGIN, x1 / k - MARGIN, y1 / k - MARGIN)
    tb = None
    if not sheet.reserve and sheet is not project.title_block:
        from .sheetframe import title_block_rect
        r = title_block_rect(project, sheet)
        if r is not None:
            tb = (r[0] / k - MARGIN, r[1] / k - MARGIN, r[2] / k + MARGIN, r[3] / k + MARGIN)
    return area, tb


def as_rotated(sheet, rotation):
    """A stand-in for `sheet` turned to `rotation` (degrees counterclockwise: 0, 90, 180,
    270), for asking room() what that would give. The sheet itself if it is already so."""
    if sheet.rotation == rotation:
        return sheet
    tmp = M.Sheet(size=sheet.size, cols=sheet.cols, rows=sheet.rows)
    tmp.scale, tmp.scale_name, tmp.reserve = sheet.scale, sheet.scale_name, sheet.reserve
    tmp.rotation = rotation
    return tmp


def quarter_turn(rotation):
    """The rotation a quarter turn clockwise from `rotation` (Rotate sheet clockwise)."""
    return (rotation - 90) % 360


def other_way(project, sheet, w, h, named=False):
    """(rotation, (name, scale)) when a quarter turn (clockwise) lets a drawing w x h (real
    inches) print bigger than the sheet as it is turned now, else None."""
    here = best_scale(w, h, *room(project, sheet), named=named)
    r = quarter_turn(sheet.rotation)
    there = best_scale(w, h, *room(project, as_rotated(sheet, r)), named=named)
    return (r, there) if there[1] > here[1] + 1e-12 else None


def free_boxes(area, tb):
    """The rectangles (paper inches) a drawing can sit in without touching the title block:
    the whole area, or, with a title block in a corner (wherever the sheet's turn put it),
    the parts beside it, above or below it (the largest first)."""
    if tb is None or tb[0] >= area[2] or tb[2] <= area[0] or tb[1] >= area[3] or \
            tb[3] <= area[1]:
        return [area]
    a0, a1, a2, a3 = area
    cands = [(a0, a1, min(a2, tb[0]), a3), (max(a0, tb[2]), a1, a2, a3),
             (a0, a1, a2, min(a3, tb[1])), (a0, max(a1, tb[3]), a2, a3)]
    boxes = [b for b in cands if b[2] - b[0] > 1e-6 and b[3] - b[1] > 1e-6]
    boxes.sort(key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
    return boxes


def limits(area, tb):
    """The room without the MARGIN kept clear (area and title block as room() gives them):
    the zone frame and the title block itself, what the drawing may not cross (as the status
    bar's "doesn't fit" says). Fit picks a scale by these, and centers the drawing in the room
    with the margin when it has space for it."""
    m = MARGIN
    a = (area[0] - m, area[1] - m, area[2] + m, area[3] + m)
    t = None if tb is None else (tb[0] + m, tb[1] + m, tb[2] - m, tb[3] - m)
    return a, t


def fits(w, h, scale, area, tb):
    """True when a drawing w x h (real inches) printed at `scale` fits in one of the free
    boxes: inside the frame and clear of the title block (the margin may be used: up to 0.15.6
    it had to be kept, so Fit picked 1:5 for a drawing the status bar said fits at 1:4)."""
    pw, ph = w * scale, h * scale
    return any(pw <= b[2] - b[0] + 1e-9 and ph <= b[3] - b[1] + 1e-9
               for b in free_boxes(*limits(area, tb)))


def use(w, h, scale, area, tb):
    """How much of the room a drawing w x h takes at `scale`: the larger of its share of the
    best box's width and height (1.0 = it just fits; over 1: it doesn't). The room is the
    frame less the title block (limits)."""
    pw, ph = w * scale, h * scale
    best = None
    for b in free_boxes(*limits(area, tb)):
        u = max(pw / max(b[2] - b[0], 1e-9), ph / max(b[3] - b[1], 1e-9))
        best = u if best is None else min(best, u)
    return best if best is not None else math.inf


def cabinet_box(cabinet):
    """The real size (w, h) a cabinet's drawing needs: its front, and its side beside it
    (GAP apart) when the depth is given. None when there is no size."""
    if not cabinet:
        return None
    w, h = float(cabinet[0]), float(cabinet[1])
    d = float(cabinet[2]) if len(cabinet) > 2 and cabinet[2] else 0.0
    if w <= 0 or h <= 0:
        return None
    return (w + GAP + d, h) if d > 0 else (w, h)


# the lists whose pages keep themselves up to date (model.Edit: drawn again in the step that
# changes what they list, a scale change too), and the layer their tables are drawn on
# (report_sheets.LAYER)
SELF_UPDATING = ("bom", "contents")
REPORT_LAYER = "REPORT"


def fit_entities(sheet):
    """What Fit and the status bar's "doesn't fit" measure on a sheet (kept per sheet
    version): everything drawn, but on a page of a list that keeps itself up to date
    (SELF_UPDATING) only what else is drawn there when something is: its table is drawn again
    at its place on the paper at whatever scale the sheet is given, so it always fits, and
    measured with the rest it made Fit pick a smaller scale than the drawing needed (the
    battery, 0.32.3, seed 7201, step 165: 1:6 for wires on a table of contents that fit at
    1:5)."""
    got = getattr(sheet, "_fit_ents", None)
    if got is None or got[0] != sheet.version:
        ents = list(sheet.entities.values())
        if getattr(sheet, "report", None) in SELF_UPDATING:
            own = [e for e in ents if getattr(e, "layer", None) != REPORT_LAYER]
            if own:
                ents = own
        got = sheet._fit_ents = (sheet.version, ents, len(ents) != len(sheet.entities))
    return got[1]


def _table_left_out(sheet):
    """Does fit_entities leave a self-updating list's table out on this sheet?"""
    fit_entities(sheet)
    return sheet._fit_ents[2]


def drawing_box(sheet):
    """The box (real inches) of what is drawn on the sheet (fit_entities), or None (kept per
    sheet version: the status bar asks on every change)."""
    got = getattr(sheet, "_fit_box", None)
    if got is None or got[0] != sheet.version:
        bb = None
        for e in fit_entities(sheet):
            bb = G.bbox_union(bb, e.bbox())
        got = sheet._fit_box = (sheet.version, bb)
    return got[1]


def box_at(sheet, scale, paper_text=True):
    """The box (real inches) of what is drawn as it will be at `scale` (None when nothing is):
    text, dimensions, leaders and tags keep their size on paper, so they grow in real inches
    at a smaller scale (Edit.sheet_scale; paper_text False: they don't). Up to 0.15.7 Fit
    measured the drawing at the scale it had: going from 1:20 to 1:1683 made a note at its
    edge 84 times taller, and the drawing ran past the border after Fit. An object's own
    choice (Properties: its text keeps its printed size or not) over the sheet's: up to 0.39,
    with paper_text False, a text kept printed-size by its own choice was measured as it was,
    grew, and ran past the border after Fit (the long battery, 0.39, seed 10213)."""
    box = drawing_box(sheet)
    if box is None:
        return box
    f = (1.0 / scale) / sheet.k() if scale > 0 else 1.0
    if abs(f - 1.0) < 1e-12:
        return box
    bb = _fit_parts(sheet, paper_text)[0]
    for pb in _paper_boxes(sheet, f, paper_text):
        bb = G.bbox_union(bb, pb)
    return bb


def _fit_parts(sheet, paper_text=True):
    """(the box of what keeps its size in real inches, [what keeps its size on paper]), with
    the sheet's choice paper_text for what has none of its own, kept per sheet version."""
    got = getattr(sheet, "_fit_parts", None)
    if got is None or got[0] != (sheet.version, paper_text):
        rigid, paper = None, []
        for e in fit_entities(sheet):
            if M.paper_sized(e, paper_text):
                paper.append(e)
            else:
                rigid = G.bbox_union(rigid, e.bbox())
        got = sheet._fit_parts = ((sheet.version, paper_text), rigid, paper)
    return got[1], got[2]


def _paper_boxes(sheet, f, paper_text=True):
    """The boxes (real inches) of what keeps its size on paper, as each will be when the
    drawing units per paper inch grow f times (box_at), kept per sheet version and f: the
    Sheet scale window asks on every change."""
    key = (sheet.version, f, paper_text)
    got = getattr(sheet, "_paper_boxes", None)
    if got is None or got[0] != key:
        got = sheet._paper_boxes = (key, [(M.paper_scaled(e, f, paper_text) or e).bbox()
                                          for e in _fit_parts(sheet, paper_text)[1]])
    return got[1]


def presets_like(sheet_name):
    """The scale presets to choose among: architectural ones (3" = 1'-0"...) for a sheet whose
    scale has such a name, 1:N ones otherwise; biggest print first."""
    named = bool(sheet_name)
    out = [(n, v) for n, v in M.SCALE_PRESETS if bool(n) == named]
    if named:
        out.append(("", 1.0))
    out.sort(key=lambda t: -t[1])
    return out


def best_scale(w, h, area, tb, named=False):
    """(name, scale): the biggest preset (architectural ones when `named`) at which a drawing
    w x h (real inches) fits; past the presets, the next whole 1:N that does."""
    return best_scale_by(lambda _v: (w, h), area, tb, named)


MOST_N = 100000     # past 1:100000, a drawing that fits at no scale (a note wider than the sheet)


def best_scale_by(size, area, tb, named=False, fallback=None):
    """best_scale for a drawing whose size (w, h) at a scale v is size(v) (text that keeps its
    size on paper makes it bigger at a smaller scale). When it fits at no scale up to
    1:MOST_N (text alone bigger than the room: on paper it never shrinks), the scale at which
    a drawing fallback (w, h) fits (the status bar then says what doesn't)."""
    def ok(v):
        w, h = size(v)
        return fits(w, h, v, area, tb)
    for name, v in presets_like("x" if named else ""):
        if ok(v):
            return name, v
    # past the presets, 1:N: on paper the drawing only shrinks as N grows, so the first N that
    # fits is found by doubling, then halving the gap
    w, h = size(1.0)
    lo = max(1, int(math.ceil(use(w, h, 1.0, area, tb) - 1e-9)) - 1)
    hi = lo + 1
    while not ok(1.0 / hi):
        lo, hi = hi, hi * 2
        if hi > MOST_N:
            if ok(1.0 / MOST_N):
                lo, hi = lo, MOST_N
                break
            if fallback is not None:
                return best_scale(fallback[0], fallback[1], area, tb, named)
            return "", 1.0 / MOST_N
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(1.0 / mid):
            hi = mid
        else:
            lo = mid
    return "", 1.0 / hi


def in_words(scale, name=""):
    """A scale in plain words: '1 inch on paper = 4 inches of panel'."""
    if name and "=" in name:
        paper, real = (t.strip() for t in name.split("=", 1))
        return "%s on paper = %s of panel" % (_spoken(paper), _spoken(real))
    if abs(scale - 1.0) < 1e-9:
        return "Printed at real size: 1 inch on paper = 1 inch of panel"
    if scale < 1:
        return "1 inch on paper = %s inches of panel" % _num(1.0 / scale)
    return "%s inches on paper = 1 inch of panel" % _num(scale)


def _num(x):
    return ("%d" % round(x)) if abs(x - round(x)) < 1e-9 else ("%.3g" % x)


def _spoken(t):
    """3" -> 3 inches, 1'-0" -> 1 foot, 1-1/2" -> 1-1/2 inches."""
    t = t.replace(" ", "")
    if t in ("1'-0\"", "1'"):
        return "1 foot"
    if t.endswith('"'):
        n = t[:-1]
        # (1 inch, 1/4 inch, 3/4 inch; 3 inches, 1-1/2 inches)
        one = n == "1" or ("/" in n and "-" not in n)
        return ("%s inch" if one else "%s inches") % n
    return t


def outside(project, sheet):
    """Why what is drawn doesn't fit the sheet as it is placed now: 'past the border' or
    'over the title block', or None when it fits (or nothing is drawn). The same measure as
    culprits(): past the border when the drawing's box is (the same as when some object's
    is), over the title block only when some object (one of its pieces: _pieces) is. Up to
    0.31 the whole drawing's box was asked: a drawing at the left and top right, nothing on
    the title block in the corner between, was said not to fit (the owner, Nov 2026)."""
    return misfit_at(project, sheet, sheet.scale)


def misfit_at(project, sheet, scale, room_=None, shift=None, paper_text=None):
    """outside() as it would be at `scale` (what is drawn as it will be there: box_at), in
    room_ ((area, tb): the sheet turned; room() when None), with the whole drawing moved by
    shift ((dx, dy) real inches; None: where it is), worked out without changing the sheet.
    Fit, the Sheet scale window and turning a sheet move the drawing only when this isn't
    None: up to 0.31 they asked whether the whole drawing's box lay beside the title block,
    and moved a drawing at the left and top right, nothing on the title block, that fit
    where it was (the owner, Dec 2026: "Don't move if it fits"). paper_text None: as the
    sheet says (Project.paper_text)."""
    if paper_text is None:
        paper_text = project.paper_text(sheet)
    box = box_at(sheet, scale, paper_text)
    if box is None:
        return None
    k = 1.0 / scale if scale > 0 else 1.0
    area, tb = room(project, sheet) if room_ is None else room_
    dx, dy = (0.0, 0.0) if shift is None else (float(shift[0]), float(shift[1]))
    b = ((box[0] + dx) / k, (box[1] + dy) / k, (box[2] + dx) / k, (box[3] + dy) / k)
    # (the margins are what Fit keeps clear, not the limit: the limit is the frame itself)
    if _past(b, area):
        return "past the border"
    f = k / sheet.k()
    if tb is not None and _on_title_block(sheet, _block(tb), k, (dx, dy), f, paper_text):
        return "over the title block"
    return None


_TOL = 0.01         # paper inches an object may touch the frame or the title block by


def _block(tb):
    """The title block itself (paper inches) from room()'s box of it (which has the margin)."""
    return (tb[0] + MARGIN, tb[1] + MARGIN, tb[2] - MARGIN, tb[3] - MARGIN)


def _past(b, area):
    """True when a box (paper inches) runs past the zone frame (room()'s area less MARGIN)."""
    return b[0] < area[0] - MARGIN - _TOL or b[1] < area[1] - MARGIN - _TOL or \
        b[2] > area[2] + MARGIN + _TOL or b[3] > area[3] + MARGIN + _TOL


def _over(b, t):
    """True when a box (paper inches) overlaps the title block t (paper inches)."""
    return b[0] < t[2] - _TOL and b[2] > t[0] + _TOL and b[1] < t[3] - _TOL and \
        b[3] > t[1] + _TOL


def _pieces(e):
    """The boxes (drawing units) the title block test measures an object by: each piece of
    an object drawn as several (a detail view's frame and its title under it, a dimension's
    lines and text) on its own, anything else by its box. Up to 0.37.16 a detail view's one
    box, from its frame down to its title, was said to be over a title block in the corner
    beside the title though neither touched it (the owner, Dec 2026: "only flag if something
    is actually touching or outside of the title block")."""
    if isinstance(e, M.Composite):
        return [bb for bb in (q.bbox() for q in e.parts()) if bb is not None]
    bb = e.bbox()
    return [] if bb is None else [bb]


def _on_title_block(sheet, t, k, shift=(0.0, 0.0), f=1.0, paper_text=True):
    """True when some object (one of its pieces: _pieces) overlaps the title block t (paper
    inches), at k drawing units per paper inch, the drawing moved by shift (real inches), what keeps its
    size on paper grown f times (misfit_at): only those the sheet's spatial index finds
    there are measured (the status bar asks on every change, on sheets of 60,000 objects),
    kept per sheet version. paper_text: the sheet's choice, for what has none of its own."""
    key = (sheet.version, k, t, shift, f, paper_text)
    got = getattr(sheet, "_tb_hit", None)
    if got is not None and got[0] == key:
        return got[1]
    dx, dy = shift
    rect = (t[0] * k - dx, t[1] * k - dy, t[2] * k - dx, t[3] * k - dy)   # (drawing units)
    grown = abs(f - 1.0) > 1e-12

    def over(bb):
        return bb is not None and _over(((bb[0] + dx) / k, (bb[1] + dy) / k,
                                         (bb[2] + dx) / k, (bb[3] + dy) / k), t)

    def on(e):
        # (its pieces measured only when its whole box is there: a wire duct has hundreds)
        return over(e.bbox()) and any(over(bb) for bb in _pieces(e))
    skip = _table_left_out(sheet)
    hit = any(on(e) for e in sheet.query(rect)
              if not (grown and M.paper_sized(e, paper_text)) and
              not (skip and getattr(e, "layer", None) == REPORT_LAYER))
    if not hit and grown:
        hit = any(on(M.paper_scaled(e, f, paper_text) or e)
                  for e in _fit_parts(sheet, paper_text)[1])
    sheet._tb_hit = (key, hit)
    return hit


def culprits(project, sheet):
    """[(entity, why)] of what makes a sheet not fit (outside()): each object past the border
    or over the title block, by the same measure, in the sheet's order. The owner, 0.22.2:
    "the drawing(s) that cause this notification need to be identified"."""
    k = sheet.k()
    area, tb = room(project, sheet)
    out = []
    t = _block(tb) if tb else None
    for e in fit_entities(sheet):
        b = tuple(c / k for c in e.bbox())
        if _past(b, area):
            out.append((e, "past the border"))
        elif t is not None and _over(b, t) and any(
                _over(tuple(c / k for c in pb), t) for pb in _pieces(e)):
            out.append((e, "over the title block"))
    return out


def describe(e):
    """A few words naming an object for a message: a symbol by its tag (or its block), a
    text by what it says, anything else by its kind."""
    if isinstance(e, M.Insert):
        tag = (e.attrs.get("TAG") or "").strip()
        return ("%s (%s)" % (tag, e.block_name)) if tag else e.block_name
    text = getattr(e, "text", None)
    if isinstance(text, str) and text.strip():
        line = text.strip().splitlines()[0]
        return 'text "%s"' % (line if len(line) <= 30 else line[:27] + "...")
    return {"wire": "a wire", "line": "a line", "polyline": "a polyline", "circle": "a circle",
            "arc": "an arc"}.get(e.kind, "a %s" % e.kind.replace("_", " "))


# A move of the whole drawing (Fit, turning a sheet, a DWG placed on the page) goes by whole
# inches when it can, else by the biggest of these steps that keeps it where it must be: a
# drawing moved by an odd amount (0.53229", -0.00375") is off the snap grid after it, and a
# wire then drawn on the grid stops a few thousandths short of the old ones without joining
# them (found by the battery's drawing slop check, seed 264). A whole inch keeps every snap
# spacing that divides an inch (0.1, 0.125, 0.25, 0.5, 1).
GRID_STEPS = (1.0, 0.5, 0.25, 0.125)


def on_grid(d, ok):
    """(dx, dy) rounded to the first of GRID_STEPS for which ok(dx, dy) holds; d itself when
    none does."""
    for step in GRID_STEPS:
        r = (round(d[0] / step) * step, round(d[1] / step) * step)
        if ok(*r):
            return r
    return d


def centering(box, scale, area, tb):
    """(dx, dy) in real inches that puts a drawing box (real inches) in the middle of the
    free box it fits best at `scale` (with the margin kept clear when there is space for it,
    else in the room up to the frame and the title block), or None when it fits none. The
    move is rounded to the snap grid (on_grid) as long as the box stays inside that free box."""
    w, h = box[2] - box[0], box[3] - box[1]
    pw, ph = w * scale, h * scale
    for a, t in ((area, tb), limits(area, tb)):
        for b in free_boxes(a, t):
            if pw <= b[2] - b[0] + 1e-9 and ph <= b[3] - b[1] + 1e-9:
                cx, cy = (b[0] + b[2]) / 2 / scale, (b[1] + b[3]) / 2 / scale

                def inside(dx, dy, b=b):
                    return ((box[0] + dx) * scale >= b[0] - 1e-9 and
                            (box[1] + dy) * scale >= b[1] - 1e-9 and
                            (box[2] + dx) * scale <= b[2] + 1e-9 and
                            (box[3] + dy) * scale <= b[3] + 1e-9)
                return on_grid((cx - (box[0] + box[2]) / 2, cy - (box[1] + box[3]) / 2), inside)
    return None


def fit_for(project, sheet, room_=None, named=None, paper_text=None):
    """(name, scale) Fit picks for a sheet: from what is drawn (as it will be at each scale
    tried: box_at), or, with nothing drawn, from its cabinet size (front and side). None when
    there is neither. room_: (area, tb) to fit in (the Sheet scale window's, turned).
    paper_text None: as the sheet says (Project.paper_text)."""
    if paper_text is None:
        paper_text = project.paper_text(sheet)
    area, tb = room(project, sheet) if room_ is None else room_
    named = bool(sheet.scale_name) if named is None else named
    if drawing_box(sheet) is None:
        cb = cabinet_box(sheet.cabinet)
        if cb is None:
            return None
        return best_scale(cb[0], cb[1], area, tb, named=named)

    def size(v):
        b = box_at(sheet, v, paper_text)
        return b[2] - b[0], b[3] - b[1]
    box = drawing_box(sheet)
    return best_scale_by(size, area, tb, named=named,
                         fallback=(box[2] - box[0], box[3] - box[1]))


def turned_offset(project, sheet, rotation, scale=None):
    """(dx, dy) real inches that keeps what is drawn on the page when the sheet is turned to
    `rotation` (at `scale`, the sheet's own when None): the same distance from the paper's
    middle, or, when that leaves something past the border or over the title block (judged
    object by object: misfit_at), the middle of the room it fits best. None when nothing is
    drawn or nothing need move."""
    scale = sheet.scale if scale is None else scale
    box = box_at(sheet, scale, project.paper_text(sheet))
    if box is None:
        return None
    tmp = as_rotated(sheet, rotation)
    tmp_scaled = M.Sheet(size=tmp.size)
    tmp_scaled.rotation, tmp_scaled.scale, tmp_scaled.reserve = rotation, scale, tmp.reserve
    w0, h0 = (v / scale for v in sheet.paper_inches())     # (both papers at the new scale)
    w1, h1 = (v / scale for v in tmp_scaled.paper_inches())
    area, tb = room(project, tmp_scaled)

    def kept(dx, dy):
        return misfit_at(project, sheet, scale, (area, tb), (dx, dy)) is None
    dx, dy = on_grid(((w1 - w0) / 2, (h1 - h0) / 2), kept)
    if not kept(dx, dy):
        c = centering(box, scale, area, tb)
        if c is not None:
            dx, dy = c
    return (dx, dy) if abs(dx) > 1e-9 or abs(dy) > 1e-9 else None


def apply(project, sheet, name, scale, cabinet=False, center=False, rotation=None,
          paper_text=None):
    """Give a sheet a scale in one undoable edit, with (when cabinet isn't False) its cabinet
    size, (rotation) the sheet turned, and (center) what is drawn moved to the middle of the
    room it fits best at that scale (turned, what is drawn is kept on the page anyway).
    paper_text: whether its texts keep their size on paper, kept as the sheet's own choice
    when it isn't what it has (Sheet scale's box); None: as the sheet says
    (Project.paper_text). Returns (dx, dy) moved, or None."""
    own = sheet.paper_text
    if paper_text is not None and paper_text != project.paper_text(sheet):
        own = paper_text                # (kept: the sheet stays as it was left)
    if paper_text is None:
        paper_text = project.paper_text(sheet)
    rotation = sheet.rotation if rotation is None else rotation % 360
    turn = rotation != sheet.rotation
    moved = None
    if center:
        box = box_at(sheet, scale, paper_text)          # (as it will be at that scale)
        if box is not None:
            area, tb = room(project, as_rotated(sheet, rotation))
            moved = centering(box, scale, area, tb)
    elif turn:
        moved = turned_offset(project, sheet, rotation, scale)
    changes = abs(scale - sheet.scale) > 1e-12 or name != sheet.scale_name
    new_cab = M._cabinet(cabinet) if cabinet is not False else sheet.cabinet
    if not changes and new_cab == sheet.cabinet and not moved and not turn and \
            own == sheet.paper_text:
        return None
    with project.edit("Rotate sheet" if turn and not changes else "Sheet scale") as ed:
        if own != sheet.paper_text:
            ed.sheet_meta(sheet, paper_text=own)
        if turn:
            ed.sheet_meta(sheet, rotation=rotation)
        if changes:
            ed.sheet_scale(sheet, scale, name, paper_text)
        if new_cab != sheet.cabinet:
            ed.sheet_meta(sheet, cabinet=new_cab)
        if moved and (abs(moved[0]) > 1e-9 or abs(moved[1]) > 1e-9):
            for e in list(sheet.entities.values()):
                ed.change(sheet, e.moved(*moved))
    return moved


ROTATIONS = [(0, "Upright (as laid out)"), (270, "Turned clockwise"), (180, "Upside down"),
             (90, "Turned counterclockwise")]


def rotate(project, sheet, clockwise=True):
    """Turn a sheet a quarter turn (Rotate sheet clockwise / counterclockwise): its border,
    zones and title block with it, the drawing upright and kept on the page. One undoable
    edit. Returns the new rotation."""
    r = (sheet.rotation + (-90 if clockwise else 90)) % 360
    apply(project, sheet, sheet.scale_name, sheet.scale, rotation=r)
    return r


def placement(project, sheet, box):
    """Where place_on_sheet puts a drawing whose box is box: None (left where it is), or
    (rescale, scale name, scale, dx, dy). Also used before a drawing is added (opening a big
    DWG: its pieces placed once instead of added, then moved)."""
    if box is None:
        return None
    k = sheet.k()
    w, h = sheet.paper()
    tol = 0.01 * k
    if box[0] >= -tol and box[1] >= -tol and box[2] <= w + tol and box[3] <= h + tol:
        return None
    area, tb = room(project, sheet)
    bw, bh = box[2] - box[0], box[3] - box[1]
    name, v = sheet.scale_name, sheet.scale
    rescale = not fits(bw, bh, v, area, tb)
    if rescale:
        name, v = best_scale(bw, bh, area, tb, named=bool(sheet.scale_name))
    dx, dy = centering(box, v, area, tb)
    return rescale, name, v, dx, dy


def place_on_sheet(project, sheet):
    """A drawing opened from a DXF or DWG put on the page (its coordinates are the other
    program's: often far from KanzonasCAD's sheet). Left where it is when it already lies on
    the paper (a DXF exported from KanzonasCAD, border and all, or one drawn on a sheet of
    this size); else moved to the middle of the free room at the sheet's scale when it fits;
    else the sheet gets the biggest scale it fits at (Fit; the drawing stays real size) and
    it is centered. Returns what was done: None, "moved" or the new scale's text."""
    plan = placement(project, sheet, drawing_box(sheet))
    if plan is None:
        return None
    rescale, name, v, dx, dy = plan
    with project.edit("Place the drawing") as ed:
        if rescale:
            # (sheet_meta, not sheet_scale: the DXF's texts are its own real size, not
            # KanzonasCAD's paper-sized ones, and keep their height)
            ed.sheet_meta(sheet, scale=float(v), scale_name=name)
        for e in list(sheet.entities.values()):
            ed.change(sheet, e.moved(dx, dy))
    return sheet.scale_text() if rescale else "moved"
