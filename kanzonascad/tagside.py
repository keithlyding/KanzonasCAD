"""Where a placed symbol's tag goes (the owner, Dec 2026: terminals on the right of the ladder
"wrote tb902 over top of the wires instead of putting it on the right side where there was free
space. And there's no way to bulk change the justification either"): its tag and a strip
terminal's number moved to one side of it (Tag side), justified, and the way a terminal on a
junction is placed that puts them on the fewest wires. No Qt."""

import math

from . import geometry as G
from . import model as M

SIDES = ("left", "right", "above", "below")


def texts_of(ins):
    """[Text] a placed symbol shows: its tag and its attributes (as the drawing draws them)."""
    out = []
    t = ins.tag_text()
    if t is not None:
        out.append(t)
    for name, q, ang, a in ins.attr_spots():
        out.append(M.Text(q, ins.shown_value(name), a["height"] * ins.scale,
                          ang, a.get("align", "center"), a.get("valign", "baseline")))
    return out


def wires_under(sheet, ins):
    """How many pieces of wire run under or right beside a placed symbol's tag and attribute
    texts (within half a text's height above and below, a quarter at its ends: a tag just
    clear of a rung still reads as written on it)."""
    n = 0
    for t in texts_of(ins):
        x0, y0, x1, y1 = t.bbox()
        h = t.height
        bb = (x0 - 0.25 * h, y0 - 0.5 * h, x1 + 0.25 * h, y1 + 0.5 * h)
        for w in sheet.query(bb):
            if isinstance(w, M.Wire):
                n += sum(1 for a, b in zip(w.points, w.points[1:])
                         if G.segment_hits_rect(a, b, bb))
    return n


def clearest(sheet, cands):
    """Of cands [(insert, anything)], the first whose texts lie on the fewest wires (the owner,
    Dec 2026: a terminal on the right of the ladder "wrote TB902 over top of the wires instead
    of putting it on the right side where there was free space")."""
    return min(enumerate(cands), key=lambda t: (wires_under(sheet, t[1][0]), t[0]))[1]




def flipped(ins, about):
    """ins turned half round about the point about (a terminal's middle: still on it)."""
    t = (ins.angle + 180.0) % 360.0
    q = M.Insert(ins.block, (0.0, 0.0), t, ins.scale, ins.mirror, {}, ins.defn).to_world(
        ins.to_local(about))
    return ins.copy(pos=[about[0] - q[0], about[1] - q[1]], angle=t)


def placed_clear(sheet, ins, about):
    """A strip terminal about to go on a junction (its middle at about), placed so its tag and
    number lie on the fewest wires: either way along the run, each with the texts as its
    block puts them or on one side of it (tag_on_side); as it is when that is clear."""
    cands = []
    for e in (ins, flipped(ins, about)):
        cands.append((e, None))
    for e in (ins, flipped(ins, about)):
        for side in SIDES:
            cands.append((tag_on_side(e, side), None))
    return clearest(sheet, cands)[0]


def _tag_names(e):
    """The texts Tag side moves on a placed symbol: its tag, and a strip terminal's number."""
    return ["TAG"] + ["TERM" for name, _q, _a, _d in e.attr_spots() if name == "TERM"]


def tag_on_side(e, side):
    """A copy of symbol e with its tag (and a terminal's number under it) on one side of its
    drawing (left, right, above, below), read across and justified away from it; default: as
    its block puts them."""
    names = _tag_names(e)
    at, rot, align = dict(e.attr_at), dict(e.attr_rot), dict(e.attr_align)
    for n in names:
        at.pop(n, None)
        rot.pop(n, None)
        align.pop(n, None)
    if side != "default":
        from .wires import body_box
        bb = body_box(e)
        if bb is None:
            return e
        x0, y0, x1, y1 = bb
        h = (e.tag_h or e.defn.tag_height) * e.scale
        g = 0.5 * h
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        two = len(names) > 1
        if side in ("left", "right"):
            x = x1 + g if side == "right" else x0 - g
            ys = [cy + 0.6 * h, cy - 0.6 * h] if two else [cy]
            pts = [(x, y) for y in ys]
            how = ("left" if side == "right" else "right", "middle")
        elif side == "above":
            pts = [(cx, y1 + g + (h + g if two else 0.0)), (cx, y1 + g)][:len(names)]
            how = ("center", "bottom")
        else:
            pts = [(cx, y0 - g), (cx, y0 - g - h - g)][:len(names)]
            how = ("center", "top")
        flat = (-e.angle) % 360.0           # (read across: attr_spots adds the symbol's angle)
        for n, q in zip(names, pts):
            lx, ly = e.to_local(q)
            at[n] = (lx, ly, flat) + e.growth_mark(n)     # (placed at its grown size)
            align[n] = how
    new = e.copy(attr_at=at, attr_rot=rot, attr_align=align)
    return e if new.to_dict() == e.to_dict() else new


def tag_justified(e, how):
    """A copy of symbol e with its tag (and a terminal's number) justified how (left, center,
    right) where they are: the point they hang from moved so the text stays put."""
    names = _tag_names(e)
    at, align = dict(e.attr_at), dict(e.attr_align)
    texts = {"TAG": e.tag_text()}
    for name, q, ang, a in e.attr_spots():
        if name in names:
            texts[name] = M.Text(q, e.shown_value(name), a["height"] * e.scale,
                                 ang, a.get("align", "center"), a.get("valign", "baseline"))
    for n in names:
        t = texts.get(n)
        if t is None:
            continue
        # (along the text's own way: an upright tag slides up or down, not across; battery
        # seed 6311 moved one across by its height and along by half its length)
        w = t.width()
        d = t.offset()[0] + {"left": 0.0, "center": w / 2.0, "right": w}[how]
        a = math.radians(t.angle)
        lx, ly = e.to_local((t.pos[0] + d * math.cos(a), t.pos[1] + d * math.sin(a)))
        old = at.get(n)
        at[n] = (lx, ly, old[2] if old else ((-e.angle) % 360.0 if n != "TAG" else 0.0)) + \
            e.growth_mark(n)
        align[n] = (how, t.valign)
    new = e.copy(attr_at=at, attr_align=align)
    return e if new.to_dict() == e.to_dict() else new


