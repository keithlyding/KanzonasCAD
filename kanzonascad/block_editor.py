"""Edit block... (AutoCAD's Block Editor): a library block's drawing opened on a sheet of its
own, edited with every normal command, and turned back into the block. No Qt here.

The sheet holds:
  - the block's entities, drawn around the base point, which sits at the middle of the
    paper, marked by a cross on the locked layer BLOCK BASE POINT;
  - each pin as a text on layer BLOCK PINS: its insertion point is the pin, its text the
    pin's name (the editor marks the exact point with a small circle);
  - the tag's place as a text on layer BLOCK TAG (centered on its baseline, as a placed tag);
  - the attributes shown besides the tag (a terminal's number...) as texts on layer
    BLOCK ATTRIBUTES, their text the attribute's name (TERM, ADDR...);
  - a footprint's label spot (Footprint label) as the text LABEL on layer BLOCK TAG,
    automatic (the middle of the drawing) while it stays where it opened;
  - a footprint's label lines (its tag, its own attributes and joined lines, any line placed
    before) as texts on layer BLOCK LABEL LINES, their text the line's key (TAG, IP, CAT...):
    one moved goes there on every copy; one left where it opened (in a column under LABEL)
    stays in the label's stack, as does one deleted;
  - a footprint's DIN rail point (the middle of its rail clip, which lines up with the rail's
    centerline) as the text DIN RAIL on layer BLOCK DIN RAIL: its insertion point is the
    point. Left where it opened on a footprint that had none, it stays automatic (the middle
    of the drawing).

Saving (to_block) reads them back: pins in their old order first (a deleted marker drops its
pin), new ones after; anything else on the sheet becomes the block's drawing. What wasn't
touched comes back exactly as it was (not moved there and back, which could change a digit in
the 16th place), so opening and saving gives the very same block.
"""

import math

from . import geometry as G
from . import model as M

LAYER_BASE = "BLOCK BASE POINT"
LAYER_PINS = "BLOCK PINS"
LAYER_TAG = "BLOCK TAG"
LAYER_ATTRS = "BLOCK ATTRIBUTES"
LAYER_RAIL = "BLOCK DIN RAIL"
LAYER_LINES = "BLOCK LABEL LINES"
MARKER_LAYERS = {LAYER_BASE: "#808080", LAYER_PINS: "#2f9e44", LAYER_TAG: "#00a0ff",
                 LAYER_ATTRS: "#c08000", LAYER_RAIL: "#d0308f", LAYER_LINES: "#7048e8"}
RAIL_TEXT = "DIN RAIL"
LABEL_TEXT = "LABEL"
PIN_HEIGHT = 0.06
PAPER = "ANSI A (11 x 8.5)"
ROOM = (4.5, 3.25)              # paper inches each way from the base point the block may use
PLACES = 9                      # a moved point is rounded to this many decimals (float noise)


def _round(v):
    r = round(v, PLACES)
    return 0.0 if r == 0 else r         # (no -0.0)


class Session:
    """What an open block editor knows: the block as last saved (or opened), where its base
    point sits on the sheet, and which entity on the sheet stands for what."""

    def __init__(self, defn, sheet_id, offset, scale):
        self.defn = BlockCopy(defn)
        self.sheet_id = sheet_id
        self.offset = offset            # the base point on the sheet
        self.scale = scale              # the sheet's 1:N (a big footprint): N
        self.base = {}                  # what was put on the sheet: eid -> (its dict there,
                                        # ("ent" | "pin" | "tag" | "attr", index))

    @property
    def name(self):
        return self.defn.name

    @property
    def kind(self):
        return self.defn.kind

    def set_meta(self, defn):
        """Properties... changed the block (name, category...): saving keeps those."""
        d = self.defn.to_dict()
        d.update({k: v for k, v in defn.to_dict().items()
                  if k not in ("entities", "pins", "tag_pos", "tag_height", "attr_texts",
                               "rail_pos")})
        new = M.BlockDef.from_dict(d)
        # (a pin renamed there keeps its place and marker)
        if len(defn.pins) == len(new.pins):
            for p, q in zip(new.pins, defn.pins):
                p["name"] = q["name"]
        self.defn = new


def BlockCopy(defn):
    """An independent copy of a block (its builtin mark kept)."""
    return M.BlockDef.from_dict(defn.to_dict(), builtin=defn.builtin)


def _scale_for(defn):
    """1:N so the block fits around the middle of the paper."""
    ax = ay = 0.0
    pts = []
    bb = defn.extents()
    pts += [(bb[0], bb[1]), (bb[2], bb[3])]
    if defn.tag_pos is not None:
        pts.append(defn.tag_pos)
    pts += [a["pos"] for a in defn.attr_texts]
    for x, y in pts:
        ax, ay = max(ax, abs(x)), max(ay, abs(y))
    return max(1, int(math.ceil(max(ax / ROOM[0], ay / ROOM[1]) - 1e-9)))


def pin_side(pos):
    """A pin name's justification worked out from where the pin is: right of its point for a
    pin left of the base point (clear of the drawing), else left."""
    return "right" if pos[0] < -1e-9 else "left"


def pin_justification(e, pos):
    """{"align", "valign"} of a pin marker that differ from what pin_side works out (kept
    with the pin), else {}."""
    out = {}
    if e.align != pin_side(pos):
        out["align"] = e.align
    if e.valign != "baseline":
        out["valign"] = e.valign
    return out


def open_block(defn):
    """A scratch project with one sheet showing the block, and its Session."""
    p = M.Project()
    n = _scale_for(defn)
    s = M.Sheet(title="Block: %s" % defn.name, size=PAPER, cols=1, rows=1)
    s.own_layout = True
    s.kind = "schematic" if defn.kind == "symbol" else "panel"
    s.scale = 1.0 / n
    s.id = p.new_sheet_id()
    p.sheets.append(s)
    p.settings.update({"size": PAPER, "cols": 1, "rows": 1, "xref_auto": False,
                       "wire_numbers": False})
    w, h = s.paper()
    ox, oy = w / 2, h / 2
    sess = Session(defn, s.id, (ox, oy), n)
    for name, color in MARKER_LAYERS.items():
        p.layers[name] = M.Layer(name, color, locked=(name == LAYER_BASE))

    def put(ent, what):
        ent.id = None
        s._put(ent)
        sess.base[ent.id] = (ent.to_dict(), what)

    def at(q):
        return (q[0] + ox, q[1] + oy)
    for name, lay in defn.layers.items():
        p.layers[name] = M.Layer.from_dict(lay)     # (its layers of its own, as it has them)
    for i, e in enumerate(defn.entities):
        p.ensure_layer(e.layer)
        put(e.moved(ox, oy), ("ent", i))
    # the base point: a cross and a ring, locked (not part of the block)
    r = 0.08 * n
    for a, b in (((ox - r, oy), (ox + r, oy)), ((ox, oy - r), (ox, oy + r))):
        s._put(M.Line(a, b, layer=LAYER_BASE))
    s._put(M.Circle((ox, oy), r / 3, layer=LAYER_BASE))
    for i, pin in enumerate(defn.pins):
        # (a pin left of the base point: its name to the left of it, clear of the drawing)
        t = M.Text(at(pin["pos"]), pin["name"], PIN_HEIGHT * n,
                   align=pin.get("align") or pin_side(pin["pos"]),
                   valign=pin.get("valign", "baseline"), layer=LAYER_PINS)
        put(t, ("pin", i))
        if pin.get("layer"):
            s.pin_layers[t.id] = pin["layer"]       # (its own wire layer: Pins...)
    if defn.kind == "symbol" and defn.tag_pos is not None:
        put(M.Text(at(defn.tag_pos), (defn.prefix + "?") if defn.prefix else "TAG",
                   defn.tag_height, 0.0, "center", layer=LAYER_TAG), ("tag", 0))
    elif defn.kind == "footprint":
        # where its label goes (Footprint label): where Make block put it (one made before
        # 0.34.11, or with none set: the middle of the drawing)
        put(M.Text(at(defn.label_point()), LABEL_TEXT, PIN_HEIGHT * n, 0.0, "center", "middle",
                   layer=LAYER_TAG), ("tag", 0))
        # each line: where the block places it, else in a column under LABEL
        lx, ly = defn.label_point()
        k = 0
        for key in label_line_keys(defn):
            if key in defn.label_at:
                q = defn.label_at[key]
            else:
                k += 1
                q = (lx, ly - k * M.LABEL_LINE * 1.5 * PIN_HEIGHT * n)
            put(M.Text(at(q), key, PIN_HEIGHT * n, 0.0, "center", "middle",
                       layer=LAYER_LINES), ("line", key))
    for i, a in enumerate(defn.attr_texts):
        # (shown as it is set: its alignment and angle, so changing them sticks; the owner,
        # 0.18.5, a rating set to middle center went back to baseline)
        put(M.Text(at(a["pos"]), a["attr"], a["height"], float(a.get("angle", 0.0) or 0.0),
                   a.get("align", "center"), a.get("valign", "baseline"), layer=LAYER_ATTRS),
            ("attr", i))
    if defn.kind == "footprint":
        put(M.Text(at(defn.rail_point()), RAIL_TEXT, PIN_HEIGHT * n, 0.0, "left", "middle",
                   layer=LAYER_RAIL), ("rail", 0))
    p.undo_stack, p.redo_stack = [], []
    p.saved_at = 0
    s.touched = set()
    return p, sess


class Result:
    """What to_block read: the block, how the old pins' names map to the new ones (None: the
    pin is gone), warnings for the command line, and the sheet's new baseline."""

    def __init__(self, defn, pin_map, warnings, base):
        self.defn, self.pin_map, self.warnings, self.base = defn, pin_map, warnings, base


def to_block(project, sess):
    """The block the editor's sheet now shows (metadata as the session's block)."""
    s = project.sheet_by_id(sess.sheet_id)
    if s is None:
        raise ValueError("the block's sheet is gone")
    old = sess.defn
    ox, oy = sess.offset

    def back(q):
        return (_round(q[0] - ox), _round(q[1] - oy))
    ents, pins, attrs, tags, rails = [], [], [], [], []
    lines = {}
    warnings = []
    measured = 0
    p = project
    used = set()
    for eid, e in s.entities.items():
        if e.layer == LAYER_BASE:
            continue
        if isinstance(e, M.Dimension) and eid not in sess.base:
            # (a dimension drawn in the block's tab measures it: shown there, not made part
            # of the block, so its copies don't carry it; the owner, 0.22.2: "I need linear
            # measurement inside of the block edit tab as well". One the block had is kept)
            measured += 1
            continue
        got = sess.base.get(eid)
        same = got is not None and got[0] == e.to_dict()
        what = got[1] if got is not None else None
        # (a marker only renamed or resized keeps its point exactly)
        stays = got is not None and isinstance(e, M.Text) and got[0].get("pos") == list(e.pos)
        marker = isinstance(e, M.Text) and e.layer in (LAYER_PINS, LAYER_TAG, LAYER_ATTRS,
                                                       LAYER_RAIL, LAYER_LINES)
        if marker and e.layer == LAYER_LINES:
            if old.kind != "footprint":
                continue
            key = M.label_size_key(e.text.strip())
            if not M.clean_label_at({key: (0.0, 0.0)}):
                warnings.append("a label line marker %r isn't a line's key: left out" % e.text)
            elif key in lines:
                warnings.append("%s: two label line markers, the first one was used" % key)
            elif what and what[0] == "line" and what[1] == key and stays:
                # (left where it opened: as it was, placed or in the stack)
                lines[key] = (eid, old.label_at.get(key))
            else:
                lines[key] = (eid, back(e.pos))
        elif marker and e.layer == LAYER_RAIL:
            if old.kind != "footprint":
                continue
            # left where it opened: as it was (automatic stays automatic)
            if what and what[0] == "rail" and stays:
                rails.append((0, eid, old.rail_pos))
            else:
                rails.append((1, eid, back(e.pos)))
        elif marker and e.layer == LAYER_PINS:
            name = e.text.strip()
            if not name:
                warnings.append("a pin marker with no name was left out")
                continue
            i = what[1] if what and what[0] == "pin" else None
            pos = old.pins[i]["pos"] if stays and i is not None else back(e.pos)
            pins.append((0 if i is not None else 1, i if i is not None else eid, eid,
                         {"name": name, "pos": pos} |
                         ({"layer": s.pin_layers[eid]} if s.pin_layers.get(eid) else {}) |
                         pin_justification(e, pos), i))
        elif marker and e.layer == LAYER_TAG and old.kind == "footprint":
            # a footprint's label spot: left where it opened, as it was (automatic stays so)
            if what and what[0] == "tag" and stays:
                tags.append((0, eid, old.tag_pos, old.tag_height))
            else:
                tags.append((1, eid, back(e.pos), old.tag_height))
        elif marker and e.layer == LAYER_TAG:
            if what and what[0] == "tag":
                tags.append((0, eid, old.tag_pos if stays else back(e.pos),
                             old.tag_height if same else e.height))
            else:
                tags.append((1, eid, back(e.pos), e.height))
        elif marker and e.layer == LAYER_ATTRS:
            i = what[1] if what and what[0] == "attr" else None
            if same and i is not None:
                a = dict(old.attr_texts[i])
            else:
                a = dict(old.attr_texts[i]) if stays and i is not None else \
                    {"pos": back(e.pos)}
                a.update(attr=e.text.strip().upper(), height=e.height)
                # (its alignment and angle as set on the marker: center and baseline left
                # out, as the block keeps them)
                a.pop("align", None)
                a.pop("valign", None)
                a.pop("angle", None)
                if e.align in ("left", "right"):
                    a["align"] = e.align
                if e.valign in ("bottom", "middle", "top"):
                    a["valign"] = e.valign
                if e.angle % 360.0:
                    a["angle"] = e.angle % 360.0
            if not a["attr"]:
                warnings.append("an attribute marker with no name was left out")
                continue
            attrs.append((0 if i is not None else 1, i if i is not None else eid, eid, a))
        else:
            i = what[1] if what and what[0] == "ent" else None
            if same and i is not None:
                ents.append((0, i, eid, [old.entities[i]]))
                continue
            nested = e.defn.layers if isinstance(e, M.Insert) and e.defn is not None else None
            parts = e.exploded() if isinstance(e, M.Insert) else [e]
            out = []
            for q in parts:
                c = q._map(back, rot=0.0)
                c.id = None
                # (on layer 0, drawn on its copy's layer; a color given to the piece kept,
                # the rest in the copy's color: own_colors below; the owner, 0.25: "I want
                # to key it at the same layer but just change the color of ... a little
                # rectangle in the block". A piece drawn on a layer of its own keeps it, and
                # the block keeps the layer: Benji, Dec 15 2026, a non-printing Airgaps layer.
                # A block placed here and exploded: its own layers kept, the rest on 0)
                own = q.layer in nested if nested is not None else \
                    q.layer != "0" and q.layer not in MARKER_LAYERS and q.layer in p.layers
                if own:
                    used.add(q.layer)
                else:
                    c.layer = "0"
                out.append(c)
            ents.append((0 if i is not None else 1, i if i is not None else eid, eid, out))
    ents.sort(key=lambda t: (t[0], t[1]))
    pins.sort(key=lambda t: (t[0], t[1]))
    if s.pin_order:
        # (the order set in Pins..., undone with it: markers it doesn't list after, as they
        # were)
        rank = {eid: i for i, eid in enumerate(s.pin_order)}
        pins.sort(key=lambda t: (rank.get(t[2], len(rank)),))
    attrs.sort(key=lambda t: (t[0], t[1]))
    _join_stack(attrs)
    tags.sort(key=lambda t: (t[0], t[1]))
    rails.sort(key=lambda t: (t[0], t[1]))
    if measured:
        warnings.append("%d dimension(s) drawn here left out of the block (measurements)"
                        % measured)
    if len(tags) > 1:
        warnings.append("%d %s markers: the first one was used"
                        % (len(tags), "label" if old.kind == "footprint" else "tag"))
    if len(rails) > 1:
        warnings.append("%d DIN rail markers: the first one was used" % len(rails))
    names = [p[3]["name"] for p in pins]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        warnings.append("pins with the same name: %s" % ", ".join(dup))
    d = old.to_dict()
    d["entities"] = []
    defn = M.BlockDef.from_dict(d)
    defn.own_colors = old.own_colors or any(c.color is not None for _o, _k, _e, out in ents
                                            for c in out)
    base = {}
    for _o, _k, eid, out in ents:
        for c in out:
            defn.entities.append(c)
            if c.layer != "0":
                used.add(c.layer)
        if len(out) == 1:
            base[eid] = (s.entities[eid].to_dict(), ("ent", len(defn.entities) - 1))
    # (its layers of its own as the tab has them now: Layers... there sets their color, Print
    # and line type; one kept from before the tab opened as the block had it)
    defn.layers = M.clean_block_layers({
        n: project.layers[n].to_dict() if n in project.layers else old.layers.get(n, {})
        for n in sorted(used)})
    defn.pins = [dict(p[3], pos=M._pt(p[3]["pos"])) for p in pins]
    pin_map = {q["name"]: None for q in old.pins}
    for k, p in enumerate(pins):
        if p[4] is not None:
            pin_map[old.pins[p[4]]["name"]] = p[3]["name"]
        base[p[2]] = (s.entities[p[2]].to_dict(), ("pin", k))
    if tags:
        defn.tag_pos = M._pt(tags[0][2]) if tags[0][2] is not None else None
        defn.tag_height = float(tags[0][3])
        base[tags[0][1]] = (s.entities[tags[0][1]].to_dict(), ("tag", 0))
    else:
        defn.tag_pos = None
    defn.rail_pos = M._pt(rails[0][2]) if rails and rails[0][2] is not None else None
    defn.label_at = M.clean_label_at({k: q for k, (_eid, q) in lines.items() if q is not None})
    for key, (eid, _q) in lines.items():
        base[eid] = (s.entities[eid].to_dict(), ("line", key))
    if rails:
        base[rails[0][1]] = (s.entities[rails[0][1]].to_dict(), ("rail", 0))
    defn.attr_texts = []
    for k, a in enumerate(attrs):
        # (its alignment, angle and place in a stack of ratings kept: 0.17.5)
        defn.attr_texts.append(dict(a[3], pos=M._pt(a[3]["pos"]),
                                    height=float(a[3]["height"])))
        base[a[2]] = (s.entities[a[2]].to_dict(), ("attr", k))
    defn.builtin = False
    return Result(defn, pin_map, warnings, base)


def label_line_keys(defn):
    """The label lines a footprint's block editor shows a marker for, as kept (TAG, IP...):
    the tag, the block's own attributes and joined lines, and any line it places."""
    out = ["TAG"] + [M.label_size_key(k) for k in M.footprint_attrs(defn)]
    return list(dict.fromkeys(out + list(defn.label_at)))


def _join_stack(attrs):
    """A new attribute put right under the block's stack of ratings (in its column, as
    Add attribute's Stack puts it, or a rating's marker copied down) joins the stack: it closes
    up with them when one above it is empty. attrs: to_block's [(new, key, eid, attribute)]."""
    stack = [t[3] for t in attrs if t[3].get("stack")]
    if not stack:
        return
    for t in attrs:
        a = t[3]
        if t[0] != 1 or a.get("stack"):
            continue
        low = stack[-1]
        same_col = abs(a["pos"][0] - low["pos"][0]) < 1e-6 and \
            a.get("align", "center") == low.get("align", "center")
        if same_col and a["pos"][1] < low["pos"][1] - 1e-6:
            a["stack"] = True
            stack.append(a)


def pin_markers(project, sess):
    """[(marker text, its pin's place in the block: x, y from the base point)] of the pins on
    the editor's sheet, in the order Save block would give them."""
    res = to_block(project, sess)
    s = project.sheet_by_id(sess.sheet_id)
    by_id = {}
    for eid, (_d, what) in res.base.items():
        if what[0] == "pin":
            by_id[what[1]] = eid
    return [(s.entities[by_id[k]], res.defn.pins[k]["pos"]) for k in range(len(res.defn.pins))
            if k in by_id]


def pin_marker(sess, point, name):
    """A new pin's marker (a text on BLOCK PINS) at point on the editor's sheet."""
    left = point[0] < sess.offset[0] - 1e-9
    return M.Text(point, name, PIN_HEIGHT * sess.scale, align="right" if left else "left",
                  layer=LAYER_PINS)


ATTR_HEIGHT = 0.08              # a new attribute's text (as the ratings: paper inches)


def attr_names(project, sess):
    """The names on the editor's attribute markers (BLOCK ATTRIBUTES)."""
    s = project.sheet_by_id(sess.sheet_id)
    return [e.text.strip().upper() for e in s.entities.values()
            if isinstance(e, M.Text) and e.layer == LAYER_ATTRS]


def attr_problem(project, sess, name):
    """Why name can't be a new attribute of the block open in the editor, or None."""
    if not name:
        return "Type the attribute's name (HP, VOLTS, KW...)"
    if any(ch.isspace() for ch in name):
        return "An attribute's name has no spaces (AutoCAD's don't): FLA, not FULL LOAD"
    if name == "TAG":
        return "The tag has its own marker (the blue text on BLOCK TAG)"
    if "=" in name or "{" in name or "}" in name:
        # (the owner's IO Link Master, Dec 15 2026: "IP={IPNET}.{IPHOST}" added as an
        # attribute's name, which never showed anything)
        return ("That's a joined line, not an attribute: add each part as an attribute "
                "(IPNET, then IPHOST), then type the line in the block's Properties..., "
                "Joined lines")
    if not M.ATTR_NAME.match(name):
        return ("An attribute's name is letters, digits and _, starting with a letter "
                "(IPNET, HP, FLA2)")
    if name in attr_names(project, sess):
        return "There's already an attribute %s: type another name" % name
    return None


def stack_end(project, sess):
    """Where the next rating goes under the block's stack of ratings (RATING, HP, VOLTS...: the
    ones that close up when one is empty), on the editor's sheet, and that stack's alignment;
    or None when the block has no stack."""
    res = to_block(project, sess)
    stack = [a for a in res.defn.attr_texts if a.get("stack")]
    if not stack:
        return None
    from .symbols_jic import RATING_STEP
    last = stack[-1]
    step = (stack[-2]["pos"][1] - last["pos"][1]) if len(stack) > 1 else RATING_STEP
    ox, oy = sess.offset
    return ((last["pos"][0] + ox, last["pos"][1] - step + oy), last.get("align", "center"),
            last["height"])


def attr_marker(sess, point, name, align="center", height=ATTR_HEIGHT):
    """A new attribute's marker (a text on BLOCK ATTRIBUTES, its text the attribute's name) at
    point on the editor's sheet."""
    return M.Text(point, name, height, 0.0, align, layer=LAYER_ATTRS)


def next_pin_name(names):
    """The name a new pin is offered: one more than the highest number among them (13, 14:
    15), else the next letter-number (A1, A2: A3), else how many there are, plus one."""
    import re
    best = None
    for n in names:
        m = re.fullmatch(r"([A-Za-z]*)(\d+)", n.strip())
        if m and (best is None or int(m.group(2)) > best[1]):
            best = (m.group(1), int(m.group(2)))
    if best is not None:
        return "%s%d" % (best[0], best[1] + 1)
    return str(len(names) + 1)


def pin_names(project, sess):
    """The names on the editor's pin markers."""
    s = project.sheet_by_id(sess.sheet_id)
    return [e.text.strip() for e in s.entities.values()
            if isinstance(e, M.Text) and e.layer == LAYER_PINS]


def apply_pins(project, sess, rows):
    """Pins... done: rows [(marker id, name, x, y[, wire layer])] in the order the pins take, x
    and y from the base point, the wire layer "" for none of its own (autolayer.py: worked out
    from the block). Markers left out are erased; the others renamed and moved; the order and
    the wire layers kept with the sheet (one step, undone as one). Returns what's wrong with
    the rows, or None."""
    s = project.sheet_by_id(sess.sheet_id)
    names = [str(r[1]).strip() for r in rows]
    if any(not n for n in names):
        return "Every pin needs a name"
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        return "Two pins can't have the same name (%s)" % ", ".join(dup)
    keep = [r[0] for r in rows]
    ox, oy = sess.offset
    with project.edit("Pins") as ed:
        for e in list(s.entities.values()):
            if isinstance(e, M.Text) and e.layer == LAYER_PINS and e.id not in keep:
                ed.remove(s, e.id)
        for (eid, _n, x, y, *_lay), name in zip(rows, names):
            cur = s.entities[eid]
            at = (_round(ox + float(x)), _round(oy + float(y)))
            if cur.text != name or G.dist(cur.pos, at) > 1e-9:
                # (a name justified by hand keeps it; one worked out from its side follows)
                was = (cur.pos[0] - ox, cur.pos[1] - oy)
                align = cur.align if cur.align != pin_side(was) else pin_side((float(x), 0.0))
                ed.change(s, cur.copy(text=name, pos=at, align=align))
        if list(s.pin_order) != keep:
            ed.sheet_meta(s, pin_order=keep)
        # (rows without a fifth column leave the pins' wire layers as they were)
        lays = {r[0]: str(r[4]).strip() for r in rows if len(r) > 4 and str(r[4]).strip()}
        if any(len(r) > 4 for r in rows) and lays != s.pin_layers:
            ed.sheet_meta(s, pin_layers={str(k): v for k, v in lays.items()})
    return None


def pin_layers(project, sess):
    """{pin marker id: its own wire layer} on the editor's sheet."""
    return dict(project.sheet_by_id(sess.sheet_id).pin_layers)


def saved(sess, result):
    """The block was saved: what the sheet shows now is the new starting point."""
    sess.defn = BlockCopy(result.defn)
    sess.base = dict(result.base)


# ---- placed copies ---------------------------------------------------------------------------
def copies(project, name):
    """[(sheet, insert)] of every copy of a block in a project."""
    out = []
    for s in project.sheets + [project.title_block]:
        for e in s.inserts():
            if e.block == name:
                out.append((s, e))
    return out


def rail_copies(project, name, defn):
    """The copies of a footprint (named name in the project) whose rail point sits on a DIN
    rail, when its new block defn puts the rail point elsewhere (Edit block moved the DIN RAIL
    text, erased it, or changed the drawing whose middle it was): [(sheet, copy)]. [] when the
    rail point stays, or the block isn't a footprint. Copies off any rail aren't counted."""
    from .railsnap import on_rail
    old = project.blocks.get(name)
    if old is None or old.kind != "footprint" or defn.kind != "footprint" or \
            G.dist(old.rail_point(), defn.rail_point()) <= 1e-9:
        return []
    return [(s, e) for s, e in copies(project, name) if on_rail(s, e)]


def update_copies(ed, project, defn, old_name=None, pin_map=None, keep_on_rail=()):
    """Give a project's copies of a block (named old_name, else defn.name) the new block, in
    the edit ed: the definition replaced, renamed copies renamed, and the wires on their pins
    taken along (pins matched by name, through pin_map {old name: new name or None}).
    Their tags, descriptions and other attributes stay. keep_on_rail: copies (rail_copies)
    moved so their new rail point lands where their old one was, on the rail (the owner,
    0.31.1), their wires following as on a Move. Returns (copies updated, wires left where
    they were because their pin is gone)."""
    from .railsnap import rail_point
    from .wires import TOL
    old_name = old_name or defn.name
    found = copies(project, old_name)
    before = [(s, e.id, e.pin_points()) for s, e in found]
    rail_at = {(s.id, e.id): rail_point(e) for s, e in keep_on_rail}
    ed.block(defn)
    if old_name != defn.name:
        n = len(ed.pin_moves)
        new_defn = project.blocks[defn.name]
        for s, e in found:
            c = s.entities[e.id].copy(block=defn.name)
            c.defn = new_defn
            ed.change(s, c)
        del ed.pin_moves[n:]                # (added below, with the pins' new names)
        ed.drop_block(old_name)
    if rail_at:
        n = len(ed.pin_moves)
        for s, eid, _pts in before:
            cur = s.entities.get(eid)
            was = rail_at.get((s.id, eid))
            if cur is None or was is None:
                continue
            now = rail_point(cur)
            if now != was:
                ed.change(s, cur.moved(was[0] - now[0], was[1] - now[1]))
        del ed.pin_moves[n:]                # (their wires follow from where they were: below)
    stranded = 0
    for s, eid, old_pts in before:
        cur = s.entities.get(eid)
        if cur is None:
            continue
        new = M.pin_keys(cur.pin_points())
        old, seen = {}, {}
        for name, p in old_pts:
            to = pin_map.get(name, name) if pin_map is not None else name
            # (two pins of one name: the first to the first of its new name, and so on)
            k = seen.get(to, 0)
            seen[to] = k + 1
            if to is not None and (to, k) in new:
                old[(to, k)] = p
                continue
            # its pin is gone: a wire ending there stays where it is
            if any(G.dist(p, q) <= TOL for q in new.values()):
                continue
            for w in s.query_point(p, TOL):
                if isinstance(w, M.Wire) and (G.dist(w.points[0], p) <= TOL
                                              or G.dist(w.points[-1], p) <= TOL):
                    stranded += 1
        ed.pin_moves.append((s, old, new))
    return len(found), stranded


# ---- a symbol and a footprint of one name, from before they were kept apart -----------------
_SHEET_OF = {"symbol": "schematic", "footprint": "panel"}


def lost_kinds(project, library):
    """Copies that lost their block to one of the other kind with the same name (a footprint
    "Starter" that took the place of the symbol "Starter": before 0.18, or a footprint made
    with Make block before 0.25): a block whose copies are on schematic and panel sheets, those
    on the other kind's sheets drawing it in its place. [(project's name, kind wanted, the
    library's block of that kind, [(sheet, copy)])] for those the library has the block for,
    and [(name, kind wanted, n)] for those it hasn't."""
    found, missing = [], []
    on = {}                             # {block name: {sheet kind: [(sheet, copy)]}}, one pass
    for s in project.sheets:
        if s.kind in ("schematic", "panel"):
            for e in s.inserts():
                on.setdefault(e.block, {}).setdefault(s.kind, []).append((s, e))
    for name, d in sorted(project.blocks.items()):
        other = "footprint" if d.kind == "symbol" else "symbol" if d.kind == "footprint" \
            else None
        if other is None or name not in on:
            continue
        own, wrong = on[name].get(_SHEET_OF[d.kind]), on[name].get(_SHEET_OF[other])
        if not own or not wrong:
            continue
        lib = library.get(other, M.library_block_name(name, d.kind)) if library else None
        if lib is None:
            missing.append((name, other, len(wrong)))
        else:
            found.append((name, other, lib, wrong))
    return found, missing


def put_back_kinds(ed, project, found):
    """In edit ed: each lost block of lost_kinds brought back from the library (kept apart
    from the other, as Insert keeps it) and its copies pointed at it. Returns how many
    copies."""
    n = 0
    for _name, _kind, lib, wrong in found:
        defn = M.ensure_block(ed, project, lib)
        for s, e in wrong:
            c = s.entities[e.id].copy(block=defn.name)
            c.defn = defn
            ed.change(s, c)
            n += 1
    return n
