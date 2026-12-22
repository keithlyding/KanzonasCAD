"""DXF import and export (through ezdxf, imported only when used), DWG import (ezdwg, imported
only when used) and PDF export (Qt's own PDF writer: vector lines and outlined text, one page
per sheet at its real size)."""

import contextlib
import errno
import math
import os
import re
import sys

from . import model as M
from . import geometry as G
from .sheetframe import frame_entities, printing, FRAME_LAYER

MM = 1 / 25.4
# $INSUNITS -> inches per drawing unit (0 = unitless: taken as inches)
_UNITS = {0: 1.0, 1: 1.0, 2: 12.0, 4: MM, 5: MM * 10, 6: MM * 1000}


def _true_color(hexcolor):
    h = hexcolor.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ============================================================================================
# DXF export
# ============================================================================================
def export_dxf(project, sheet, path, include_frame=True, blocks=True):
    """Write one sheet as a DXF in inches (AutoCAD 2013 format). The border, zones and title
    block go on layer BORDER. blocks: each symbol and footprint as a BLOCK definition placed by
    an INSERT, its attributes as ATTDEF/ATTRIB (the owner's "blocks stay as blocks", 0.20);
    False, every block reference broken into its lines and texts, as up to 0.19."""
    dxf_drawing(project, sheet, path, include_frame, blocks).saveas(path)


def dxf_drawing(project, sheet, path, include_frame=True, blocks=True):
    """The ezdxf document export_dxf writes (Export to DWG copies it into a DWG, 0.41); path:
    the file it is for, its pictures written beside it."""
    import ezdxf
    doc = ezdxf.new("R2013", setup=True)
    # (Line type: Dashed, 1/16" dashes and gaps at scale 1; each line scaled to its own)
    doc.linetypes.add(DXF_DASHED, [M.DASH_PAPER + M.GAP_PAPER, M.DASH_PAPER, -M.GAP_PAPER],
                      description="Dashed __ __ __")
    doc.header["$INSUNITS"] = 1
    doc.header["$MEASUREMENT"] = 0
    w, h = sheet.paper()
    doc.header["$LIMMIN"] = (0, 0)
    doc.header["$LIMMAX"] = (w, h)
    lnames = dxf_layer_names(project.layers)
    for name, lay in project.layers.items():
        if name == "0":
            continue
        name = lnames.get(name, name)
        # (a layer the new DXF already has, such as Defpoints from an imported drawing's
        # dimensions, is reused: layer names don't depend on case in DXF)
        dl = doc.layers.get(name) if doc.layers.has_entry(name) else doc.layers.add(name)
        _layer_color(dl, lay.color)
        if lay.linetype == "dashed":
            dl.dxf.linetype = DXF_DASHED
        if not lay.visible:
            dl.off()
        if not lay.plot:
            dl.dxf.plot = 0             # (AutoCAD's Plot: shown, not plotted)
    if include_frame and not doc.layers.has_entry(FRAME_LAYER):
        # (DXF layer names don't depend on case: a drawing's own "Border" layer is BORDER;
        # up to 0.15.7 the export stopped with "LAYER 'BORDER' already exists")
        doc.layers.add(FRAME_LAYER, color=7)
    l0 = doc.layers.get("0")
    _layer_color(l0, project.layer_color("0"))
    msp = doc.modelspace()
    ents = []
    placed = []                         # (block references written as INSERTs, blocks True)
    weights = {}                        # (id of a line written: its DXF lineweight)
    grouped = {}                        # (id of a piece written: its object's group, 0.37)
    from . import crossings
    jumps = crossings.jumps(project, sheet)
    r = crossings.size(sheet)
    # (in-line wire numbers: the gap round each cut out of its wire, as a crossing's)
    from .wirenums import label_gaps
    cuts = list(jumps) + [(q, u, None, "gap", half)
                          for q, u, half, _lay, _t in label_gaps(project, sheet)]
    from .sheetframe import field_values, filled, has_fields
    values = None
    for e in sheet.entities.values():
        if isinstance(e, M.WireCross):
            continue                    # (drawn through the jump it makes, below)
        if sheet is not project.title_block and has_fields(e):
            # (a text or note with fields goes out as it shows, filled in; {Print date}: now)
            if values is None:
                with printing():
                    values = field_values(project, sheet)
            e = filled(e, values)
        if isinstance(e, M.Wire) and cuts:
            # wires with gaps or loops: cut where they jump
            for pts in crossings.cut_wire(e, cuts, r):
                ents.append(e.copy(points=[list(q) for q in pts]))
                if e.group:
                    grouped[id(ents[-1])] = e.group
            continue
        if blocks and isinstance(e, M.Insert) and e.defn is not None:
            placed.append(e)
            continue
        # block references go out as their lines and texts, on the reference's layer
        parts = e.exploded() if isinstance(e, (M.Insert, M.Composite)) else [e]
        ents.extend(parts)
        if e.group:
            grouped.update((id(x), e.group) for x in parts)
        if isinstance(e, M.DashBox) and e.weight:
            # (a dashed box's thickness: its dashes' lineweight, on paper)
            lw = dxf_lineweight(e.weight / (1.0 if e.fixed else (sheet.k() or 1.0)))
            weights.update((id(x), lw) for x in parts if isinstance(x, M.Line))
        if isinstance(e, M.Detail):
            # (what a detail view shows: its callout's sheet cut at the window, as plain
            # lines and texts; 0.33)
            from .details import plain_entities
            ents.extend(plain_entities(project, e))
    for (p, u, _cu, st), (jid, _cid) in zip(jumps, crossings.jump_wires(project, sheet)):
        if st == "loop":
            # (on the jumping wire's layer, in its color: the loop is a piece of it)
            w = sheet.entities.get(jid) if jid is not None else None
            lay = w.layer if w is not None else ("WIRES" if "WIRES" in project.layers
                                                 else "0")
            ents.append(M.Polyline(crossings.loop_points(p, u, r), layer=lay,
                                   color=w.color if w is not None else None))
    if include_frame:
        with printing():                # ({Print date}: now)
            ents = frame_entities(project, sheet) + ents
    # the cross-references, as plain texts on their layer XREFS (SYMBOLS in a project without
    # one); none when that layer is off, as on the screen
    from .xrefs import texts as xref_texts
    xl = project.layers.get("XREFS")
    if xl is None or xl.visible:
        for t in xref_texts(project, sheet):
            t.layer = "XREFS" if xl is not None else (
                "SYMBOLS" if "SYMBOLS" in project.layers else "0")
            ents.append(t)
    # the dashed lines joining pushbuttons to their stacked contact blocks, on layer SYMBOLS
    from .xrefs import links, dashes
    for a, b in links(project, sheet):
        for q, r in dashes(a, b, sheet.k()):
            ents.append(M.Line(q, r, layer="SYMBOLS" if "SYMBOLS" in project.layers else "0"))
    # the wire numbers, on layer WIRES
    from .wirenums import labels, label_leaders
    for t in labels(project, sheet):
        ents.append(t.copy(layer="WIRES" if "WIRES" in project.layers else "0"))
    for a, b in label_leaders(project, sheet):
        ents.append(M.Line(a, b, layer="WIRES" if "WIRES" in project.layers else "0"))
    # (the gauge labels, and the ovals round groups of wires with their leaders, 0.18.5)
    from .wirenums import gauge_labels, gauge_marks
    lay = "WIRES" if "WIRES" in project.layers else "0"
    for t in gauge_labels(project, sheet):
        ents.append(t.copy(layer=lay))
    for (cx, cy), half, thin, up, leader in gauge_marks(project, sheet):
        rx, ry = (half, thin) if up else (thin, half)
        oval = [(cx + rx * math.cos(i * math.pi / 24), cy + ry * math.sin(i * math.pi / 24))
                for i in range(48)]
        ents.append(M.Polyline(oval, closed=True, layer=lay))
        ents.append(M.Polyline(leader, layer=lay))
    # (a panel sheet's terminal wire labels, 0.28, on layer PANEL as its footprints)
    from .panelwiring import labels as terminal_labels
    lay = "PANEL" if "PANEL" in project.layers else "0"
    for t in terminal_labels(project, sheet):
        ents.append(t.copy(layer=lay))
    if lnames:
        # (a layer whose name AutoCAD refuses goes out renamed, its objects with it)
        for i, e in enumerate(ents):
            if e.layer in lnames:
                ents[i] = c = e.copy(layer=lnames[e.layer])
                for keep in (weights, grouped):
                    if id(e) in keep:
                        keep[id(c)] = keep[id(e)]
        placed = [ins.copy(layer=lnames[ins.layer]) if ins.layer in lnames else ins
                  for ins in placed]
    pictures = 0
    members = {}                        # (a group: the DXF entities written for it)
    for e in ents:
        if isinstance(e, M.Picture):
            pictures += 1
            ent = _write_picture(doc, msp, e, path, pictures)
        else:
            ent = _write(msp, e, sheet.k() or 1.0)
        if ent is not None and id(e) in weights:
            ent.dxf.lineweight = weights[id(e)]
        if ent is not None and id(e) in grouped:
            members.setdefault(grouped[id(e)], []).append(ent)
    names = {}
    # (a block placed flipped somewhere: AutoCAD flips the texts of its drawing with it, so
    # they go out as attributes, each placed readable on every copy, as the program draws them)
    flipped = {ins.defn.name for ins in placed if ins.mirror}
    for ins in placed:
        ref = _write_insert(doc, msp, ins, names, flipped)
        if ins.group:
            members.setdefault(ins.group, []).append(ref)
    _write_groups(doc, members)
    return doc


GROUP_PREFIX = "KZ"                 # (a group's DXF name: KZ and its own, as KZG12)


def _write_groups(doc, members):
    """The sheet's groups as AutoCAD GROUP objects (0.37), selectable as AutoCAD's GROUP
    makes them: a click there picks the whole group too."""
    for name in sorted(members):
        doc.groups.new(GROUP_PREFIX + name, selectable=True).extend(members[name])


PIN_TAG = "KZPIN"                   # (a block's pins, as hidden constant ATTDEFs: KZPIN1...)
TEXT_TAG = "KZTEXT"                 # (a flipped block's own texts, as locked ATTDEFs: KZTEXT1...)

# what a block's attributes carry out to AutoCAD (KanzonasCAD's own, internal ones stay home)
_INTERNAL = {"DEV", "PARENT", "TAG_LOCK", "XREF", "XDEV", "FROM", "TAGLINK", "PART", "SLOT",
             "NO_FP", "STRIPGRP", "PINS_TYPED", "CONTACTS", "ADDPARTS", "ADDON",
             "TORQUE"}


def _write_picture(doc, msp, e, path, n):
    """A picture as an AutoCAD IMAGE: AutoCAD keeps a drawing's pictures in files of their own,
    so it is written beside the DXF ("sheet-picture-1.png") and the IMAGE points to it there."""
    import base64
    raw = base64.b64decode(e.data.encode("ascii"))
    from PySide6.QtGui import QImage
    img = QImage.fromData(raw)
    if img.isNull():
        return
    stem = os.path.splitext(os.path.basename(path))[0]
    name = "%s-picture-%d.%s" % (stem, n, "jpg" if e.fmt == "jpeg" else "png")
    with open(os.path.join(os.path.dirname(os.path.abspath(path)), name), "wb") as f:
        f.write(raw)
    idef = doc.add_image_def(filename=name, size_in_pixel=(img.width(), img.height()))
    return msp.add_image(idef, insert=(e.pos[0], e.pos[1]),
                         size_in_units=(e.width, e.height), rotation=e.angle,
                         dxfattribs={"layer": e.layer or "0"})


def dxf_layer_names(layers):
    """{layer name: its name in a DXF} for the layers whose names AutoCAD refuses (< > / \\ \"
    : ; ? * = `, as 480V BLK-3/0): those characters become _ (480V BLK-3_0), and a number is
    added when that name is taken. The other layers keep their names."""
    from ezdxf.lldxf.validator import is_valid_layer_name
    from ezdxf.lldxf.const import INVALID_LAYER_NAME_CHARACTERS
    used = {n.upper() for n in layers} | {FRAME_LAYER.upper(), "0", "DEFPOINTS"}
    out = {}
    for name in layers:
        if is_valid_layer_name(name):
            continue
        clean = "".join("_" if ch in INVALID_LAYER_NAME_CHARACTERS else ch
                        for ch in name).strip() or "LAYER"
        new, n = clean, 1
        while new.upper() in used:
            n += 1
            new = "%s_%d" % (clean, n)
        used.add(new.upper())
        out[name] = new
    return out


def _block_name(name, names):
    """A DXF block name for a KanzonasCAD block: the characters AutoCAD refuses replaced
    (< > / \\ " : ; ? * | , = `), and one of its own when two names come out alike."""
    if name in names:
        return names[name]
    clean = "".join("_" if ch in '<>/\\":;?*|,=`' else ch for ch in name).strip() or "BLOCK"
    out, n = clean, 1
    used = set(names.values())
    while out.upper() in {u.upper() for u in used}:
        n += 1
        out = "%s_%d" % (clean, n)
    names[name] = out
    return out


def _attr_names(ins):
    """The attributes an INSERT carries out, in order: its tag, the block's own attribute
    spots, then the others with a value (description, maker, catalog number, location...)."""
    d = ins.defn
    out = []
    if d.kind == "symbol" and d.tag_pos is not None:
        out.append("TAG")
    for a in d.attr_texts:
        if a["attr"] not in out:
            out.append(a["attr"])
    for k in list(M.ATTR_NAMES) + ["LOC"] + sorted(ins.attrs):
        if k not in out and k not in _INTERNAL and not k.startswith("@") and \
                (ins.attrs.get(k) or "").strip():
            out.append(k)
    if d.kind in ("footprint", "symbol"):
        for k in M.label_keys(ins.label) if d.kind == "footprint" else ins.extra_keys():
            if k.upper() not in out:
                out.append(k.upper())
    return out


def _block_texts(d):
    """A block's own texts (not its attributes), in the order its drawing has them."""
    out = []
    for e in d.entities:
        parts = e.exploded() if isinstance(e, (M.Insert, M.Composite)) else [e]
        out.extend(x for x in parts if isinstance(x, M.Text))
    return out


def _placed_texts(ins):
    """Those texts as a block reference draws them on the sheet (a flipped one's kept
    readable), in the same order as _block_texts."""
    d = ins.defn
    out = []
    for e, w in zip(d.entities, ins.world_entities()):
        if isinstance(e, (M.Insert, M.Composite)):
            out.extend(x for x in w.exploded() if isinstance(x, M.Text))
        elif isinstance(e, M.Text):
            out.append(w)
    return out


def _text_attrib(ent, t):
    """An ATTDEF or ATTRIB placed and aligned as the text t."""
    from ezdxf.enums import TextEntityAlignment
    h = {"left": "LEFT", "center": "CENTER", "right": "RIGHT"}[t.align]
    v = {"baseline": "", "bottom": "BOTTOM_", "middle": "MIDDLE_", "top": "TOP_"}[t.valign]
    ent.set_placement(t.pos, align=TextEntityAlignment[v + h])


def _define_block(doc, d, bname, texts_as_attrs=False):
    """The BLOCK definition of a KanzonasCAD block: its drawing at its own size, upright and
    unflipped (the INSERT places, turns, scales and flips it), on layer 0 by block so it takes
    the INSERT's layer and color, unless the block keeps its own colors; an ATTDEF where each
    of its attributes shows. texts_as_attrs: its own texts as locked ATTDEFs (KZTEXT1...), for
    a block placed flipped: AutoCAD draws a flipped block's texts flipped, but its attributes
    where each copy places them."""
    blk = doc.blocks.new(name=bname)
    # (what KanzonasCAD needs to read it back as the same kind of block, with its pins; AutoCAD
    # leaves both alone: the block's description, and a hidden constant ATTDEF on each pin)
    meta = ["KanzonasCAD %s" % d.kind]
    for key in ("prefix", "role", "contact", "wiring"):
        val = getattr(d, key, "") or ""
        if val:
            meta.append("%s=%s" % (key, val))
    blk.block.dxf.description = "; ".join(meta)
    for i, pin in enumerate(d.pins or ()):
        a = blk.add_attdef("%s%d" % (PIN_TAG, i + 1), insert=pin["pos"],
                           dxfattribs={"height": d.tag_height, "layer": "0", "color": 0})
        a.dxf.text = str(pin["name"])
        a.is_invisible = True
        a.is_const = True
    n_text = 0
    for e in d.entities:
        parts = e.exploded() if isinstance(e, (M.Insert, M.Composite)) else [e]
        for x in parts:
            if texts_as_attrs and isinstance(x, M.Text):
                n_text += 1
                a = blk.add_attdef("%s%d" % (TEXT_TAG, n_text), insert=x.pos,
                                   dxfattribs={"height": x.height, "rotation": x.angle,
                                               "layer": "0", "color": 0})
                a.dxf.text = x.text
                a.dxf.lock_position = 1
                a.is_const = False
                _text_attrib(a, x)
                continue
            c = x.copy()
            if d.piece_layer(x):
                # (a piece on a layer of the block's own keeps it, ByLayer: an Airgaps layer
                # stays an Airgaps layer in AutoCAD)
                _write(blk, c, in_block=True)
                continue
            c.layer = "0"
            if not (d.own_colors and c.color not in (None, M.ADAPTIVE)):
                c.color = None
            ent = _write(blk, c, in_block=True)
            if ent is not None and c.color is None:
                ent.dxf.color = 0                       # (BYBLOCK)
    spots = {}
    if d.kind == "symbol" and d.tag_pos is not None:
        spots["TAG"] = (d.tag_pos, d.tag_height, 0.0)
    for a in d.attr_texts:
        spots.setdefault(a["attr"], (a["pos"], a.get("height", d.tag_height),
                                     a.get("angle", 0.0)))
    for name, (pos, h, ang) in spots.items():
        blk.add_attdef(name, insert=(pos[0], pos[1]),
                       dxfattribs={"height": h, "rotation": ang, "layer": "0", "color": 0})
    return blk


def _write_insert(doc, msp, ins, names, flipped=()):
    """A KanzonasCAD block reference as an INSERT of its block (defined once per drawing), its
    attributes as ATTRIBs: those shown where and as the program draws them, the others there
    too but invisible, so AutoCAD's attribute editor and data extraction see all of them; the
    pin names (Show pin names) as texts beside it, on its layer. flipped: the blocks placed
    flipped somewhere, whose own texts are attributes (KZTEXT1...) placed on each copy."""
    from ezdxf.enums import TextEntityAlignment
    d = ins.defn
    first = d.name not in names
    bname = _block_name(d.name, names)
    if first:
        _define_block(doc, d, bname, texts_as_attrs=d.name in flipped)
    attribs = {"layer": ins.layer or "0", "xscale": ins.scale,
               "yscale": -ins.scale if ins.mirror else ins.scale, "rotation": ins.angle}
    ref = msp.add_blockref(bname, ins.pos, dxfattribs=attribs)
    if ins.color not in (None, M.ADAPTIVE):
        try:
            ref.rgb = _true_color(ins.color)
        except (ValueError, IndexError):
            pass
    shown = {}
    t = ins.tag_text()
    if t is not None and d.kind == "symbol":
        shown["TAG"] = t
    for name, q, ang, a in ins.attr_spots():
        shown[name] = M.Text(q, ins.shown_value(name),
                             a["height"] * ins.scale, ang, a.get("align", "center"),
                             a.get("valign", "baseline"))
    for k, lt in ins.label_texts():
        shown.setdefault(k.upper(), lt)
    h0 = (ins.tag_h or d.tag_height) * ins.scale
    for name in _attr_names(ins):
        if name in shown:
            st = shown[name]
            # (the tag's real value: a contact not linked yet shows "CR?" on the sheet, but
            # has no tag, and AutoCAD's attribute holds none; a terminal's footprint shows
            # TB1-4, its tag TB1 and its number in TERM, 0.28)
            value = (ins.attrs.get("TAG", "") or "") if name == "TAG" and (
                d.kind == "symbol" or ins.attrs.get("TERM")) else st.text
            ent = ref.add_attrib(name, value, insert=st.pos,
                                 dxfattribs={"height": st.height, "rotation": st.angle,
                                             "layer": ins.layer or "0"})
            h = {"left": "LEFT", "center": "CENTER", "right": "RIGHT"}[st.align]
            v = {"baseline": "", "bottom": "BOTTOM_", "middle": "MIDDLE_",
                 "top": "TOP_"}[st.valign]
            ent.set_placement(st.pos, align=TextEntityAlignment[v + h])
        else:
            value = ins.attrs.get(name, "") or ""
            ent = ref.add_attrib(name, value, insert=ins.pos,
                                 dxfattribs={"height": h0, "layer": ins.layer or "0"})
            ent.is_invisible = True
    if d.name in flipped:
        for i, t in enumerate(_placed_texts(ins)):
            ent = ref.add_attrib("%s%d" % (TEXT_TAG, i + 1), t.text, insert=t.pos,
                                 dxfattribs={"height": t.height, "rotation": t.angle,
                                             "layer": ins.layer or "0"})
            ent.dxf.lock_position = 1
            _text_attrib(ent, t)
    for pt in ins.pin_texts():
        _write(msp, pt.copy(layer=ins.layer or "0"))
    st = ins.strip_text()
    if st is not None:
        # (a terminal strip's tag once over a group of its terminals: stripgroups.py)
        _write(msp, st.copy(layer=ins.layer or "0"))
    return ref


def _layer_color(dl, color):
    if color in (None, M.ADAPTIVE):
        dl.color = 7
    else:
        try:
            dl.rgb = _true_color(color)
        except (ValueError, IndexError):
            dl.color = 7


DXF_LINEWEIGHTS = (5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120,
                   140, 158, 200, 211)


def dxf_lineweight(inches):
    """The DXF lineweight (hundredths of a millimeter, one of those DXF allows) nearest a
    thickness on paper in inches."""
    mm100 = inches * 2540.0
    return min(DXF_LINEWEIGHTS, key=lambda w: abs(w - mm100))


DXF_DASHED = "KZDASHED"         # (the line type a dashed line goes out with)


# (a bold or italic text's DXF text style: Arial's own bold and italic files, as AutoCAD names
# them, so AutoCAD and other readers draw it so)
DXF_TEXT_STYLES = {"b": ("KZ_BOLD", "arialbd.ttf"), "i": ("KZ_ITALIC", "ariali.ttf"),
                   "bi": ("KZ_BOLDITALIC", "arialbi.ttf")}


def _dxf_text_style(doc, style):
    """The name of the DXF text style for a text style ("b", "i", "bi"), added the first time."""
    name, font = DXF_TEXT_STYLES[style]
    if not doc.styles.has_entry(name):
        doc.styles.add(name, font=font)
    return name


_MTEXT_FONT = re.compile(r"^\{?\\f[^;|]*((?:\|[^;|]*)*);")


def _mtext_escaped(t):
    return t.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}") \
        .replace("\n", "\\P")


def mtext_content(e):
    """A note as DXF's MTEXT writes it: its words in a style of their own (its marks) in
    AutoCAD's font codes, {\\fArial|b1|i0;...}, and braces and backslashes kept as typed (up
    to 0.39.4 braces typed in a note were read back as AutoCAD's grouping and lost)."""
    if not e.marks:
        return _mtext_escaped(e.text)
    out = []
    for text, st in M.style_runs(e.text, e.char_styles()):
        if st == e.style:
            out.append(_mtext_escaped(text))
        else:
            out.append("{\\fArial|b%d|i%d;%s}" % ("b" in st, "i" in st, _mtext_escaped(text)))
    return "".join(out)


def mtext_marks(de, text, base):
    """The marks of an MTEXT read as text (its plain text) in style base: its words set bold
    or italic by font codes ({\\fArial|b1;...}), each in its own."""
    if "\\f" not in (de.text or "") and "\\F" not in (de.text or ""):
        return []
    from ezdxf.fonts.fonts import FontFace
    from ezdxf.tools.text import MTextContext, MTextParser, TokenType
    # (outside its codes a note is in its text style's font: a code that starts it covers
    # only what is inside its braces, though base takes it for the note's own)
    own = _style_of(de, codes=False)
    ctx = MTextContext()
    ctx.font_face = FontFace(family="Arial", style="Italic" if "i" in own else "Regular",
                             weight=700 if "b" in own else 400)
    chars, styles = [], []
    for tok in MTextParser(de.text, ctx):
        f = tok.ctx.font_face
        st = M.text_style(f.weight >= 600, f.style.lower() in ("italic", "oblique"))
        if tok.type == TokenType.WORD:
            t = tok.data
        elif tok.type in (TokenType.SPACE, TokenType.NBSP):
            t = " "
        elif tok.type == TokenType.NEW_PARAGRAPH:
            t, st = "\n", own
        elif tok.type == TokenType.TABULATOR:
            t = "\t"
        elif tok.type == TokenType.STACK:
            t = "/".join(str(x) for x in tok.data[:2])
        else:
            continue
        chars.append(t)
        styles += [st] * len(t)
    return M.marks_of(M.styles_remapped("".join(chars), styles, text), base)


def _style_of(de, codes=True):
    """A DXF text's style as KanzonasCAD's ("", "b", "i", "bi"): from its text style's font
    (Arial Bold's arialbd.ttf, a font named ...Bold Italic...), or, for a multi-line text, a
    font code that starts it (AutoCAD's {\\fArial|b1|i0|...;...}: all of it in that font;
    codes False: its text style's font alone)."""
    bold = italic = False
    doc = de.doc
    sname = de.dxf.get("style", "Standard") or "Standard"
    if doc is not None and doc.styles.has_entry(sname):
        st = doc.styles.get(sname)
        font = os.path.splitext(os.path.basename(st.dxf.get("font", "") or ""))[0].lower()
        words = (font + " " + sname.lower()).replace("-", " ").replace("_", " ")
        bold = "bold" in words or font.endswith(("bd", "bi", "z")) and font.startswith("arial")
        italic = ("italic" in words or "oblique" in words or
                  font.endswith(("i", "bi")) and font.startswith("arial"))
    if codes and de.dxftype() == "MTEXT":
        m = _MTEXT_FONT.match(de.text or "")
        if m:
            codes = m.group(1).split("|")
            bold = bold or "b1" in codes
            italic = italic or "i1" in codes
    return M.text_style(bold, italic)


def _write(msp, e, k=1.0, in_block=False):
    """e written into msp (a modelspace or block); k: the sheet's drawing units per paper
    inch, a ByLayer dashed line's dashes 1/16" on paper (its layer's line type KZDASHED)."""
    attribs = {"layer": e.layer or "0"}
    d = e.dash if M.can_dash(e) else None
    if d:
        attribs.update(linetype=DXF_DASHED, ltscale=d / M.DASH_PAPER)
    elif d == 0.0 or (d is None and M.can_dash(e) and in_block):
        # (its own Continuous; a block's piece is drawn whole whatever its layer)
        attribs["linetype"] = "CONTINUOUS"
    elif M.can_dash(e) and abs(k - 1.0) > 1e-9:
        attribs["ltscale"] = k
    ent = None
    if isinstance(e, M.Line):
        ent = msp.add_line(e.p1, e.p2, dxfattribs=attribs)
    elif isinstance(e, M.Polyline):
        ent = msp.add_lwpolyline(e.points, close=e.closed, dxfattribs=attribs)
    elif isinstance(e, M.Circle):
        ent = msp.add_circle(e.center, e.radius, dxfattribs=attribs)
    elif isinstance(e, M.Arc):
        ent = msp.add_arc(e.center, e.radius, e.start, e.end, dxfattribs=attribs)
    elif isinstance(e, M.Hatch):
        # a HATCH: solid, or AutoCAD's predefined pattern of the same name (KanzonasCAD's
        # spacing is the pattern's at scale 1 = 0.125 in, its scale spacing / 0.125)
        ent = msp.add_hatch(dxfattribs=attribs)
        for lp in e.loops:
            ent.paths.add_polyline_path([(q[0], q[1]) for q in lp], is_closed=True)
        if e.solid():
            ent.set_solid_fill()
        elif e.pattern in ("ANSI31", "ANSI37"):
            ent.set_pattern_fill(e.pattern, scale=e.spacing / 0.125, angle=e.angle)
        else:
            # (a user-defined pattern: one family of lines; ezdxf leaves it marked solid)
            ent.dxf.solid_fill = 0
            ent.dxf.pattern_name = "_USER"
            ent.dxf.pattern_type = 0
            # (DXF keeps the step to the next line in the drawing's coordinates: across
            # the lines, turned with them)
            a = math.radians(e.angle)
            ent.set_pattern_definition([[e.angle, (0, 0),
                                         (-math.sin(a) * e.spacing, math.cos(a) * e.spacing),
                                         []]])
    elif isinstance(e, M.MText):
        attribs.update(char_height=e.height, rotation=e.angle,
                       attachment_point=M.MTEXT_ATTACH.index(e.attach) + 1, insert=e.pos)
        if e.width:
            attribs["width"] = e.width
        if e.style:
            attribs["style"] = _dxf_text_style(msp.doc, e.style)
        ent = msp.add_mtext(mtext_content(e), dxfattribs=attribs)
    elif isinstance(e, M.Text):
        from ezdxf.enums import TextEntityAlignment
        attribs.update(height=e.height, rotation=e.angle)
        if e.style:
            attribs["style"] = _dxf_text_style(msp.doc, e.style)
        ent = msp.add_text(e.text, dxfattribs=attribs)
        h = {"left": "LEFT", "center": "CENTER", "right": "RIGHT"}[e.align]
        v = {"baseline": "", "bottom": "BOTTOM_", "middle": "MIDDLE_", "top": "TOP_"}[e.valign]
        ent.set_placement(e.pos, align=TextEntityAlignment[v + h])
    if ent is not None and e.color not in (None, M.ADAPTIVE):
        try:
            ent.rgb = _true_color(e.color)
        except (ValueError, IndexError):
            pass
    return ent


# ============================================================================================
# DXF import
# ============================================================================================
def read_dxf(path, include_paperspace=False, units=None, keep_blocks=True):
    """Entities of a DXF's model space, in inches, plus a report:
    (entities, {"layers": {name: hex color}, "skipped": {dxftype: count}, "units": name}).
    units: the drawing's $INSUNITS when the file's own can't be trusted (a converted DWG)."""
    return read_doc(dxf_document(path), include_paperspace, units, keep_blocks)


def dxf_document(path):
    """A DXF opened with ezdxf (one it finds damaged: what its recover mode can read)."""
    import ezdxf
    from ezdxf import recover
    try:
        return ezdxf.readfile(path)
    except ezdxf.DXFStructureError:
        doc, _auditor = recover.readfile(path)
        return doc


def dxf_document_of(data, path):
    """dxf_document for a file's bytes already read (Import blocks from folder reads them on
    a thread: block_import.load): the document ezdxf.readfile, or its recover mode, makes of
    that file, step for step as they do it from the file (ezdxf 1.4), with no disk."""
    import io
    import ezdxf
    from ezdxf import recover
    from ezdxf.document import Drawing
    from ezdxf.filemanagement import dxf_stream_info
    from ezdxf.lldxf.tagger import binary_tags_loader
    from ezdxf.lldxf.validator import is_dxf_stream

    def text(encoding, errors):         # (as open(path, "rt", ...) reads it)
        return io.TextIOWrapper(io.BytesIO(data), encoding=encoding, errors=errors)
    path = str(path)
    try:
        if data[:22] == b"AutoCAD Binary DXF\r\n\x1a\x00":
            doc = Drawing.load(binary_tags_loader(data, errors="surrogateescape"))
        else:
            if not is_dxf_stream(text(None, "ignore")):
                raise IOError("File '%s' is not a DXF file." % path)
            info = dxf_stream_info(text("utf-8", "ignore"))
            doc = ezdxf.read(text(info.encoding, "surrogateescape"))
    except ezdxf.DXFStructureError:
        doc, _auditor = recover.read(io.BytesIO(data))
    doc.filename = path
    return doc


def _drawing_sized(ents):
    """Texts, multi-line texts, dimensions and leaders read from a DXF or DWG are marked
    drawing-sized (fixed): the program that drew them sized them for the drawing, so a sheet
    scale changed later leaves them as they are (the owner: "when changing scale ... text is
    massive": an imported panel's 0.5" dimension text became 8" at 1:16)."""
    for e in ents:
        if isinstance(e, (M.Text, M.MText, M.Dimension, M.Leader)):
            e.fixed = True
    return ents


def read_doc(doc, include_paperspace=False, units=None, keep_blocks=True):
    """read_dxf for an ezdxf document already open (a DWG read by dwgread)."""
    if units is None:
        units = int(doc.header.get("$INSUNITS", 0) or 0)
    k = _UNITS.get(units, 1.0)
    layers = {}
    for dl in doc.layers:
        layers[dl.dxf.name] = _dxf_layer_color(dl)
    out, skipped = [], {}
    blocks = {"__layers__": layers}     # each block's drawing, read once (_block_parts)
    in_group = _dxf_groups(doc)
    for de in doc.modelspace():
        n = len(out)
        _read(de, k, out, skipped, 0, blocks, keep_blocks)
        g = in_group.get(de.dxf.handle)
        if g is not None:
            for x in out[n:]:
                x.group = g
    # some makers' drawings are drawn in a layout (paper space), model space all but empty:
    # then the layouts' drawing comes in too (their viewports don't: they show model space)
    from_layouts = 0
    if include_paperspace or len(out) < PAPER_FALLBACK:
        paper, pskip = [], {}
        for layout in doc.layouts:
            if layout.is_modelspace:
                continue
            for de in layout:
                if de.dxftype() != "VIEWPORT":
                    _read(de, k, paper, pskip, 0, blocks, keep_blocks)
        if include_paperspace or len(paper) > len(out):
            out += paper
            from_layouts = len(paper)
            for t, n in pskip.items():
                skipped[t] = skipped.get(t, 0) + n
    simplified = {t[len(SIMPLIFIED):]: skipped.pop(t) for t in list(skipped)
                  if t.startswith(SIMPLIFIED)}
    unit_name = {0: "unitless (taken as inches)", 1: "inches", 2: "feet", 4: "millimeters",
                 5: "centimeters", 6: "meters"}.get(units, "units %d (taken as inches)" % units)
    return _drawing_sized(out), {"layers": layers, "skipped": skipped, "units": unit_name,
                                 "from_layouts": from_layouts, "simplified": simplified}


def _dxf_groups(doc):
    """{handle: group name} of the entities in the drawing's GROUP objects (0.37): what each
    becomes comes in as one group (add_drawing gives it a name of the sheet's own)."""
    out = {}
    try:
        groups = list(doc.groups)
    except (AttributeError, KeyError):
        return out                      # (a document with no GROUP dictionary: no groups)
    for name, g in groups:
        for de in g:
            h = de.dxf.handle
            if h is not None and h not in out:
                out[h] = "DXF" + name
    return out


PAPER_FALLBACK = 20     # model space with fewer pieces than this: the layouts are read too


def _dxf_layer_color(dl):
    try:
        rgb = dl.rgb
        if rgb:
            return "#%02x%02x%02x" % tuple(rgb)
    except (AttributeError, TypeError, ValueError):
        pass                            # no true color: the color number below
    c = abs(int(dl.dxf.get("color", 7) or 7))
    if c == 7:
        return M.ADAPTIVE
    try:
        from ezdxf.colors import aci2rgb
        r, g, b = aci2rgb(c)
        return "#%02x%02x%02x" % (r, g, b)
    except (IndexError, TypeError, ValueError):
        return M.ADAPTIVE               # not a known color number: black/white


def _entity_color(de):
    try:
        if de.dxf.hasattr("true_color"):
            r, g, b = de.rgb
            return "#%02x%02x%02x" % (r, g, b)
        c = de.dxf.get("color", 256)
        if c not in (0, 256, 7) and c is not None:
            from ezdxf.colors import aci2rgb
            r, g, b = aci2rgb(int(c))
            return "#%02x%02x%02x" % (r, g, b)
    except (AttributeError, IndexError, TypeError, ValueError):
        pass                            # unreadable color: the layer's
    return None


# a hatch drawn with a simpler pattern than its own, counted with what was left out under this
# prefix and its pattern's name, then reported apart ("simplified")
SIMPLIFIED = "~simplified hatch "


def _block_parts(de, k, skipped, depth, blocks):
    """A block's drawing in its own coordinates (inches, relative to its base point), read
    once for all its copies: [(entity, its layer was 0)]."""
    name = de.dxf.name
    got = blocks.get(name)
    if got is None:
        blk = de.block()
        if blk is None:
            raise ValueError("block %s is missing" % name)
        base = (blk.block.dxf.base_point[0] * k, blk.block.dxf.base_point[1] * k)
        got = blocks[name] = layout_parts(blk, base, k, depth, blocks)
    for t, n in got[1].items():
        skipped[t] = skipped.get(t, 0) + n
    return got[0]


def layout_parts(layout, base, k, depth, blocks):
    """The drawing of a block (or of a drawing's model space taken as one block: a WBLOCK'd
    file, block_import) around its base point (in inches): ([(entity, its layer was 0)],
    what was left out {type: count})."""
    parts, left = [], {}
    for sub in layout:
        if sub.dxftype() == "ATTDEF":
            continue                # (the empty field of a block, not drawn on its copies)
        _read(sub, k, parts, left, depth + 1, blocks)
    return [(e.moved(-base[0], -base[1]), e.layer == "0") for e in parts], left


# AutoCAD Electrical's attribute names -> KanzonasCAD's (a panel footprint's P_TAG1 is the tag
# of the schematic device it belongs to; DESC1-3 are its description lines)
ACE_ATTRS = {"TAG1": "TAG", "P_TAG1": "TAG", "TAG": "TAG", "MFG": "MFR", "MFR": "MFR",
             "CAT": "CAT", "DESC1": "DESC", "DESC2": "DESC", "DESC3": "DESC", "DESC": "DESC"}


def _attr_name(tag):
    t = str(tag or "").strip().upper()
    return ACE_ATTRS.get(t, t)


DESC_LINES = ("DESC1", "DESC2", "DESC3")


def _shown_name(tag):
    """The attribute a block shows at an ATTDEF's spot: as _attr_name, except AutoCAD
    Electrical's description lines, each shown on its own line as AutoCAD shows them (joined
    into one DESC they ran into the next column); DESC, joined, is the part's description."""
    t = str(tag or "").strip().upper()
    return t if t in DESC_LINES else _attr_name(t)


def _dimension(de, P, k, kw):
    """A DXF linear or aligned DIMENSION as KanzonasCAD's own (it measures, its grips move
    its points), when it reads the same: the same type and direction, the same measurement
    (no scale factor: DIMLFAC), its text (an override kept; "<>" stands for the length). None
    otherwise (then taken apart into its lines, arrows and text as before)."""
    d = de.dxf
    kind = int(d.get("dimtype", 0)) & 7
    if kind not in (0, 1) or not d.hasattr("defpoint2") or not d.hasattr("defpoint3"):
        return None
    try:
        ov = de.override()
        if abs(float(ov.get("dimlfac", 1.0) or 1.0) - 1.0) > 1e-9:
            return None
        h = None
        blk = de.get_geometry_block()
        if blk is not None:
            for x in blk:
                if x.dxftype() in ("MTEXT", "TEXT"):
                    h = x.dxf.get("char_height" if x.dxftype() == "MTEXT" else "height")
                    break
        if not h:
            h = float(ov.get("dimtxt", 0.18) or 0.18) * float(ov.get("dimscale", 1.0) or 1.0)
    except (AttributeError, TypeError, ValueError):
        return None
    a, b, loc = P(d.defpoint2), P(d.defpoint3), P(d.defpoint)
    if kind == 0 and G.dist(a, b) > 1e-12:
        # a linear one turned along its two points measures as an aligned one does (ezdxf
        # and some programs save aligned dimensions so)
        along = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
        ang = float(d.get("angle", 0.0)) % 180.0
        if min(abs(along - ang), 180.0 - abs(along - ang)) < 1e-6 and \
                min(along, 180.0 - along) > 1e-6 and abs(along - 90.0) > 1e-6:
            kind = 1
    text = str(d.get("text", "") or "")
    if text.strip() in ("<>", " "):
        text = ""
    dim = M.Dimension(a, b, loc, "aligned" if kind == 1 else "linear", h * k,
                      text if text != "<>" else "", **dict(kw, layer=kw["layer"]))
    (ux, uy), value = dim.direction()
    if kind == 0:
        ang = float(d.get("angle", 0.0)) % 180.0
        want = (1.0, 0.0) if abs(ang) < 1e-6 or abs(ang - 180.0) < 1e-6 else \
            ((0.0, 1.0) if abs(ang - 90.0) < 1e-6 else None)
        if want is None or (abs(ux - want[0]) > 1e-9 or abs(uy - want[1]) > 1e-9):
            return None                     # (a rotated one, or the other way: as it was)
    m = d.get("actual_measurement")
    if m is not None and abs(m * k - value) > 1e-6 * max(1.0, value):
        return None
    return dim


def _mleaders(de, P, k, kw, out):
    """A MULTILEADER as KanzonasCAD leaders: its note (the MTEXT's text) or its balloon (a
    block's first attribute: the item number) on the first, its other leader lines that end
    where the first does as that one's added arrows, others as leaders of their own. False
    when it can't be read that way (then taken apart into lines and texts)."""
    try:
        c = de.context
        h = (c.char_height or 0.18) * k
        text, balloon = "", False
        if c.mtext is not None and c.mtext.default_content:
            from ezdxf.tools.text import plain_mtext
            text = plain_mtext(c.mtext.default_content)
        elif c.block is not None:
            vals = [a.text for a in de.block_attribs if getattr(a, "text", "")]
            text, balloon = (vals[0] if vals else ""), True
        made = []
        for leader in c.leaders:
            for line in leader.lines:
                pts = [P(v) for v in line.vertices]
                if leader.last_leader_point is not None:
                    pts.append(P(leader.last_leader_point))
                clean = []
                for q in pts:
                    if not clean or G.dist(q, clean[-1]) > 1e-9:
                        clean.append(q)
                if len(clean) >= 2:
                    made.append(M.Leader(clean, "" if made else text, balloon and not made, h,
                                         **kw))
    except (AttributeError, TypeError, ValueError, IndexError):
        return False
    if not made:
        return False
    # (its leader lines all ending at one spot, by its note: one leader with more arrows,
    # 0.37.8, as it was drawn; else one leader a line, as before)
    end = made[0].points[-1]
    if len(made) > 1 and all(G.dist(m.points[-1], end) <= 1e-9 for m in made):
        made = [made[0].copy(extra=[[list(q) for q in m.points[:-1]] for m in made[1:]])]
    out.extend(made)
    return True


def _keepable(de):
    """A block reference kept as a block (not taken apart): a named block (not an anonymous
    one: a dimension's, a table's...), placed with the same scale both ways (mirrored or
    not), lying flat; (scale, angle, mirror) for M.Insert, else None."""
    d = de.dxf
    name = str(d.name)
    from .dwgread import ANON_PREFIX
    if name.startswith("*") or name.startswith(ANON_PREFIX):
        return None
    xs, ys = d.get("xscale", 1.0), d.get("yscale", 1.0)
    ext = d.get("extrusion", (0.0, 0.0, 1.0))
    if abs(abs(xs) - abs(ys)) > 1e-9 * max(1.0, abs(xs)) or abs(xs) < 1e-12 or \
            abs(ext[0]) > 1e-12 or abs(ext[1]) > 1e-12 or ext[2] < 0 or \
            d.get("column_count", 1) > 1 or d.get("row_count", 1) > 1:
        return None
    r = d.get("rotation", 0.0)
    if xs > 0 and ys > 0:
        return abs(xs), r, False
    if xs < 0 and ys < 0:
        return abs(xs), r + 180.0, False
    if ys < 0:
        return abs(xs), r, True                 # (its y flipped: KanzonasCAD's mirror)
    return abs(xs), r + 180.0, True             # (its x flipped: y flipped, turned 180)


def _text_place(de):
    """Where a TEXT, ATTDEF or ATTRIB sits, as AutoCAD places it: (point in its own units,
    align, valign, rotation). Aligned other than left on the baseline, its alignment point is
    the one that counts (its insert point is only kept up to date by AutoCAD)."""
    halign = de.dxf.get("halign", 0)
    vnum = de.dxf.get("valign", 0)
    align = "center" if halign in (1, 4) else "right" if halign == 2 else "left"
    valign = {1: "bottom", 2: "middle", 3: "top"}.get(vnum, "baseline")
    if halign == 4:                             # AutoCAD's "Middle": centered both ways
        valign = "middle"
    pos = de.dxf.insert
    if (halign in (1, 2, 4) or vnum) and de.dxf.hasattr("align_point"):
        pos = de.dxf.align_point
    return pos, align, valign, de.dxf.get("rotation", 0.0)


def _block_defn(de, k, skipped, depth, blocks):
    """The BlockDef an imported block reference shows, made once per block: its drawing
    (inches, around its base point) and the attribute fields it shows (ATTDEFs). None for a
    block with nothing to draw (AutoCAD Electrical's hidden WD_M...)."""
    key = ("defn", de.dxf.name)
    if key not in blocks:
        blocks[key] = _new_block_defn(de, k, depth, blocks)
    defn, inside = blocks[key]
    if defn is not None:
        # (what it left out or simplified, for each copy; a block that isn't kept is read
        # again as its pieces, and counted there)
        for t, n in inside.items():
            skipped[t] = skipped.get(t, 0) + n
    return defn


def _new_block_defn(de, k, depth, blocks):
    """(_block_defn's BlockDef, what its drawing left out: {dxftype: count})."""
    inside = {}
    parts = [e for e, _on0 in _block_parts(de, k, inside, depth, blocks)]
    blk = de.block()
    base = (blk.block.dxf.base_point[0] * k, blk.block.dxf.base_point[1] * k)
    defn = layout_defn(str(de.dxf.name), blk, base, k, parts, blocks.get("__layers__", {}),
                       _kz_block(blk))
    return defn, inside


# AutoCAD Electrical's wire connection attributes (X?TERMnn: ? the direction the wire leaves,
# nn the connection's number) and the pin numbers shown beside them (TERMnn)
ACE_WIRE = re.compile(r"X(\d)TERM([0-9A-Z]{2})$")
ACE_TERM = re.compile(r"TERM([0-9A-Z]{2})$")
# an AutoCAD Electrical symbol's name: H or V (the wire across or up and down), then its
# family (CR, PB, LS...), the tag prefix of its devices
ACE_NAME = re.compile(r"[HV]([A-Z]{2})")


def layout_defn(name, layout, base, k, parts, layers, own, ace=False):
    """A BlockDef from a block's (or a model space's) ATTDEFs and its drawing already read
    (parts, in inches around base). own: _kz_block's reading of a block KanzonasCAD wrote, or
    None. ace (Library > Import blocks from folder...): AutoCAD Electrical's wire connection
    attributes become its pins, and its TAG1 its tag spot. None when there is nothing to
    draw."""
    bx, by = base
    attrs, seen = [], set()
    tags = set()
    pins = []
    own_texts = []
    wires, terms = {}, {}
    tag_spot = None
    for sub in layout:
        if sub.dxftype() != "ATTDEF":
            continue
        tag = str(sub.dxf.tag).upper().strip()
        if tag.startswith(TEXT_TAG) and own is not None:
            # (a text of a flipped block KanzonasCAD wrote: a text of its drawing again)
            p, align, valign, rot = _text_place(sub)
            own_texts.append(M.Text((p[0] * k - bx, p[1] * k - by),
                                    str(sub.dxf.get("text", "") or ""),
                                    sub.dxf.get("height", 0.125) * k, rot, align, valign,
                                    layer="0"))
            continue
        if tag.startswith(PIN_TAG):
            # (a pin of a block KanzonasCAD wrote: its name, where it is)
            q = sub.dxf.insert
            pins.append({"name": str(sub.dxf.get("text", "") or ""),
                         "pos": (q[0] * k - bx, q[1] * k - by)})
            continue
        if ace and own is None:
            m = ACE_WIRE.match(tag)
            if m:
                q = sub.dxf.insert          # (where AutoCAD Electrical joins the wire)
                wires.setdefault(m.group(2), (q[0] * k - bx, q[1] * k - by))
                continue
            m = ACE_TERM.match(tag)
            if m:
                terms[m.group(1)] = (str(sub.dxf.get("text", "") or "").strip(),
                                     not sub.is_invisible)
                continue
        field = _shown_name(tag)
        tags.add(tag)
        if ace and own is None and tag == "TAG1" and tag_spot is None:
            p = _text_place(sub)[0]
            tag_spot = ((p[0] * k - bx, p[1] * k - by), sub.dxf.get("height", 0.125) * k)
        if sub.is_invisible or field in seen or not field:
            continue
        seen.add(field)
        p, align, valign, rot = _text_place(sub)
        attrs.append({"attr": field, "pos": (p[0] * k - bx, p[1] * k - by),
                      "height": sub.dxf.get("height", 0.125) * k, "align": align,
                      "valign": valign, "angle": rot})
    parts = parts + own_texts
    if not parts and not attrs and not wires:
        return None
    # a schematic symbol (AutoCAD Electrical's carry TAG1) or anything else: a footprint;
    # one KanzonasCAD wrote says which it was (its block's description, 0.20); imported into
    # the library, one with wire connections is a symbol, any other a footprint
    kind = "symbol" if "TAG1" in tags else "footprint"
    if ace:
        kind = "symbol" if wires else "footprint"
    if own is not None:
        kind = own.get("kind", kind)
    # (its pieces keep their color, or their layer's: as AutoCAD shows the block; white or
    # black ones, the drawing's ink, follow the copy)
    pieces = []
    for e in parts:
        c = e.color if e.color is not None else layers.get(e.layer)
        if c is not None and str(c).lower() in ("#ffffff", "#000000", M.ADAPTIVE):
            c = None
        pieces.append(e.copy(layer="0", color=c))
    extra = {}
    if own is not None:
        # (its tag where its TAG field is, not a field of its own; its pins, prefix, role)
        tag = next((a for a in attrs if a["attr"] == "TAG"), None)
        if tag is not None and kind == "symbol":
            attrs = [a for a in attrs if a is not tag]
            extra.update(tag_pos=tag["pos"], tag_height=tag["height"])
        extra.update(pins=pins, prefix=own.get("prefix", ""), role=own.get("role", "device"),
                     contact=own.get("contact", ""), wiring=own.get("wiring", ""))
    elif ace and wires:
        # each wire connection a pin, in the order of their numbers, named by the number
        # shown there (TERMnn), else by the connection's own (01 as 1)
        made = []
        for nn in sorted(wires):
            shown = terms.get(nn, ("", False))[0]
            made.append({"name": shown or (nn.lstrip("0") or "0"), "pos": wires[nn]})
        extra.update(pins=made, show_pins=any(terms.get(nn, ("", False))[1] for nn in wires))
        if tag_spot is not None:
            attrs = [a for a in attrs if a["attr"] != "TAG"]
            extra.update(tag_pos=tag_spot[0], tag_height=tag_spot[1])
        m = ACE_NAME.match(name.upper())
        if m:
            extra.update(prefix=m.group(1))
    if ace and own is None:
        try:
            extra["description"] = str(layout.block.dxf.get("description", "") or "")
        except AttributeError:
            pass                        # (a model space: no description of its own)
    return M.BlockDef(name, kind, pieces, attr_texts=attrs, category="Imported",
                      own_colors=True, **extra)


def _kz_block(blk):
    """A block KanzonasCAD wrote (its description "KanzonasCAD symbol; prefix=CR; ..."): its
    kind and the rest as a dict, or None for anyone else's."""
    try:
        text = str(blk.block.dxf.get("description", "") or "")
    except AttributeError:
        return None
    if not text.startswith("KanzonasCAD "):
        return None
    parts = [t.strip() for t in text.split(";")]
    out = {"kind": parts[0].split(" ", 1)[1].strip()}
    for t in parts[1:]:
        if "=" in t:
            k, v = t.split("=", 1)
            out[k.strip()] = v.strip()
    if out["kind"] not in ("symbol", "footprint"):
        return None
    return out


def _fast_insert(de):
    """Can a block reference be placed by turning and scaling its block's drawing alone (the
    same scale both ways, not mirrored, lying flat on the page)? Else ezdxf takes it apart."""
    d = de.dxf
    xs, ys = d.get("xscale", 1.0), d.get("yscale", 1.0)
    ext = d.get("extrusion", (0.0, 0.0, 1.0))
    return xs > 0 and abs(xs - ys) <= 1e-9 * max(1.0, abs(xs)) and \
        abs(ext[0]) < 1e-12 and abs(ext[1]) < 1e-12 and ext[2] > 0 and \
        d.get("column_count", 1) <= 1 and d.get("row_count", 1) <= 1


# what a DXF's line types are read as: drawn whole, or dashed (any other with dashes)
_WHOLE_TYPES = ("", "CONTINUOUS", "BYLAYER", "BYBLOCK")
_DASHABLE = ("LINE", "CIRCLE", "ARC", "LWPOLYLINE", "POLYLINE")


def _dash_of(de, k):
    """A line's, arc's, circle's or polyline's dash length in the drawing (k: inches per
    drawing unit), from its line type (its layer's when ByLayer) and its and the drawing's
    line type scales; 0 when drawn whole (Continuous, or a pattern of dots only)."""
    doc = de.doc
    if doc is None:
        return 0.0
    name = str(de.dxf.get("linetype", "BYLAYER") or "BYLAYER")
    if name.upper() == "BYLAYER":
        lay = de.dxf.get("layer", "0") or "0"
        name = str(doc.layers.get(lay).dxf.get("linetype", "")) \
            if doc.layers.has_entry(lay) else ""
    if name.upper() in _WHOLE_TYPES or not doc.linetypes.has_entry(name):
        return 0.0
    tags = getattr(doc.linetypes.get(name), "pattern_tags", None)
    dashes = [t.value for t in (tags.tags if tags is not None else []) if t.code == 49]
    first = next((v for v in dashes if v > 1e-9), 0.0)
    if not first:
        return 0.0
    scale = float(de.dxf.get("ltscale", 1.0) or 1.0) * \
        float(doc.header.get("$LTSCALE", 1.0) or 1.0)
    return abs(first * scale * k)


def _read(de, k, out, skipped, depth, blocks=None, keep=False):
    """One DXF entity read into out (see _read_one); a line, arc, circle or polyline drawn
    with a dashed line type comes in dashed (Line type: Dashed), its dashes as long as the
    drawing's (drawing-sized: fixed)."""
    n = len(out)
    _read_one(de, k, out, skipped, depth, blocks, keep)
    if len(out) > n and de.dxftype() in _DASHABLE:
        d = _dash_of(de, k)
        if d:
            for i in range(n, len(out)):
                if M.can_dash(out[i]) and not out[i].dash:
                    out[i].dash = d
                    out[i].fixed = True


def _read_one(de, k, out, skipped, depth, blocks=None, keep=False):
    t = de.dxftype()
    layer = de.dxf.get("layer", "0") or "0"
    kw = dict(layer=layer, color=_entity_color(de))

    def P(v):
        return (v[0] * k, v[1] * k)
    try:
        ocs = _ocs(de)
        if t == "LINE":
            out.append(M.Line(P(de.dxf.start), P(de.dxf.end), **kw))
        elif t in ("CIRCLE", "ARC") and ocs is not None:
            # drawn in its own plane (a mirrored block's arcs face down: AutoCAD keeps them
            # so); seen from above: mirrored exactly, or, tilted, its points
            ext = de.dxf.extrusion
            c = P(ocs.to_wcs(de.dxf.center))
            if abs(ext[0]) < 1e-9 and abs(ext[1]) < 1e-9:
                if t == "CIRCLE":
                    out.append(M.Circle(c, de.dxf.radius * k, **kw))
                else:
                    out.append(M.Arc(c, de.dxf.radius * k, 180.0 - de.dxf.end_angle,
                                     180.0 - de.dxf.start_angle, **kw))
            else:
                pts = [P(v) for v in de.flattening(0.002 / max(k, 1e-9))]
                if len(pts) >= 2:
                    out.append(M.Polyline(pts, t == "CIRCLE", **kw))
        elif t in ("LWPOLYLINE", "POLYLINE") and ocs is not None and \
                (t == "LWPOLYLINE" or de.is_2d_polyline):
            from ezdxf import path as ezpath
            pts = [P(v) for v in ezpath.make_path(de).flattening(0.002 / max(k, 1e-9))]
            if len(pts) >= 2:
                out.append(M.Polyline(pts, False, **kw))
        elif t == "CIRCLE":
            out.append(M.Circle(P(de.dxf.center), de.dxf.radius * k, **kw))
        elif t == "ARC":
            out.append(M.Arc(P(de.dxf.center), de.dxf.radius * k, de.dxf.start_angle,
                             de.dxf.end_angle, **kw))
        elif t == "POLYLINE" and (de.is_poly_face_mesh or de.is_polygon_mesh):
            # a mesh: its edges, seen from above
            for sub in de.virtual_entities():
                _read(sub, k, out, skipped, depth + 1, blocks)
        elif t == "POLYLINE" and de.is_3d_polyline:
            # a "3D" polyline (often flat on the sheet: AutoCAD and makers' drawings save them
            # so): its points seen from above (it was left out, and with it most of a drawing)
            pts = [P(v.dxf.location) for v in de.vertices]
            if len(pts) >= 2:
                out.append(M.Polyline(pts, de.is_closed, **kw))
        elif t in ("SOLID", "TRACE", "3DFACE"):
            # a filled triangle or quadrilateral: its outline (corners 0, 1, 3, 2 for a SOLID)
            vs = [de.dxf.get(n) for n in ("vtx0", "vtx1", "vtx2", "vtx3")]
            vs = [v for v in vs if v is not None]
            if ocs is not None and t != "3DFACE":
                vs = [ocs.to_wcs(v) for v in vs]
            if t in ("SOLID", "TRACE") and len(vs) == 4:
                vs = [vs[0], vs[1], vs[3], vs[2]]
            pts = []
            for v in vs:
                q = P(v)
                if not pts or G.dist(q, pts[-1]) > 1e-9:
                    pts.append(q)
            if len(pts) >= 2:
                out.append(M.Polyline(pts, len(pts) > 2, **kw))
        elif t == "HATCH":
            # a hatch of KanzonasCAD's: its boundaries (seen from above) and its fill or
            # pattern (ANSI31/ANSI37 by name; any other: its first family of lines)
            from ezdxf import path as ezpath
            loops = []
            for p in ezpath.from_hatch(de):
                pts = [P(v) for v in p.flattening(0.002 / max(k, 1e-9))]
                if len(pts) >= 3:
                    if G.dist(pts[0], pts[-1]) < 1e-9:
                        pts = pts[:-1]
                    loops.append(pts)
            if not loops:
                skipped[t] = skipped.get(t, 0) + 1
                return
            if de.dxf.get("solid_fill", 0):
                out.append(M.Hatch(loops, "SOLID", **kw))
            else:
                name = str(de.dxf.get("pattern_name", "") or "").upper()
                scale = float(de.dxf.get("pattern_scale", 1.0) or 1.0)
                ang = float(de.dxf.get("pattern_angle", 0.0) or 0.0)
                if name in ("ANSI31", "ANSI37"):
                    out.append(M.Hatch(loops, name, ang, 0.125 * scale * k, **kw))
                else:
                    lines = de.pattern.lines if de.pattern is not None else []
                    # drawn as one family of solid lines: said in the import report when that
                    # isn't the pattern (more families, dashes, or no definition at all)
                    if len(lines) != 1 or any(ln.dash_length_items for ln in lines):
                        key = SIMPLIFIED + (name or "unnamed")
                        skipped[key] = skipped.get(key, 0) + 1
                    if lines:
                        ln = lines[0]
                        # (the space between the lines: the offset across them)
                        a = math.radians(ln.angle)
                        off = abs(-ln.offset[0] * math.sin(a) + ln.offset[1] * math.cos(a)) \
                            or 0.125
                        # (the definition's angle already includes the hatch's)
                        out.append(M.Hatch(loops, "LINES", ln.angle, off * k, **kw))
                    else:
                        out.append(M.Hatch(loops, "ANSI31", ang, 0.125 * scale * k, **kw))
        elif t in ("LWPOLYLINE", "POLYLINE"):
            if t == "POLYLINE" and not de.is_2d_polyline:
                skipped[t] = skipped.get(t, 0) + 1
                return
            has_bulge = any(abs(b) > 1e-12 for b in
                            ([v[4] for v in de.get_points("xyseb")] if t == "LWPOLYLINE"
                             else [v.dxf.get("bulge", 0) for v in de.vertices]))
            if has_bulge:
                for sub in de.virtual_entities():
                    _read(sub, k, out, skipped, depth + 1, blocks)
                    out[-1].layer, out[-1].color = layer, kw["color"]
            else:
                pts = ([P(v) for v in de.get_points("xy")] if t == "LWPOLYLINE"
                       else [P(v.dxf.location) for v in de.vertices])
                if len(pts) >= 2:
                    out.append(M.Polyline(pts, de.is_closed, **kw))
        elif t == "TEXT":
            pos = de.dxf.insert
            align = "left"
            halign = de.dxf.get("halign", 0)
            vnum = de.dxf.get("valign", 0)
            if halign in (1, 4):
                align = "center"
            elif halign == 2:
                align = "right"
            valign = {1: "bottom", 2: "middle", 3: "top"}.get(vnum, "baseline")
            if halign == 4:                         # AutoCAD's "Middle": centered both ways
                valign = "middle"
            if (halign in (1, 2, 4) or vnum) and de.dxf.hasattr("align_point"):
                pos = de.dxf.align_point
            rot = de.dxf.get("rotation", 0.0)
            if ocs is not None:
                # a mirrored block's text: where it is, seen from above, and kept readable
                # (it runs the other way: its other end at the point)
                pos = ocs.to_wcs(pos)
                d = ocs.to_wcs((math.cos(math.radians(rot)), math.sin(math.radians(rot)), 0)) \
                    - ocs.to_wcs((0, 0, 0))
                rot = math.degrees(math.atan2(d[1], d[0]))
                if 90.0 < rot % 360.0 <= 270.0:
                    rot += 180.0
                    align = {"left": "right", "right": "left"}.get(align, align)
            out.append(M.Text(P(pos), de.plain_text(), de.dxf.get("height", 0.125) * k,
                              rot, align, valign, style=_style_of(de), **kw))
        elif t == "MTEXT":
            # (a dimension's number is an MTEXT too: reading its direction as a slice of
            # ezdxf's vector raised, and every MTEXT was skipped, dimension values with them)
            h = de.dxf.get("char_height", 0.125) * k
            d = de.get_text_direction()
            ang = math.degrees(math.atan2(d[1], d[0]))
            if depth == 0:
                # one multiline text of KanzonasCAD's (in a block or a dimension: its lines)
                ap = int(de.dxf.get("attachment_point", 1) or 1)
                text, style = de.plain_text(), _style_of(de)
                out.append(M.MText(P(de.dxf.insert), text, h, ang,
                                   M.MTEXT_ATTACH[max(1, min(9, ap)) - 1],
                                   (de.dxf.get("width", 0.0) or 0.0) * k,
                                   style=style, marks=mtext_marks(de, text, style), **kw))
                return
            lines = de.plain_text().split("\n")
            x, y = P(de.dxf.insert)
            # placed by its attachment point (1-9: top/middle/bottom, left/center/right; a
            # dimension's number is middle center, on its dimension line)
            ap = int(de.dxf.get("attachment_point", 1) or 1)
            row, col = divmod(max(1, min(9, ap)) - 1, 3)
            step = h * 1.6667
            total = h + (len(lines) - 1) * step
            top = (0.0, total / 2, total)[row]          # how far its top is above the point
            align = ("left", "center", "right")[col]
            for i, line in enumerate(lines):
                if line.strip():
                    pos = G.polar((x, y), top - i * step, ang + 90)
                    out.append(M.Text(pos, line, h, ang, align, "top", **kw))
        elif t in ("ELLIPSE", "SPLINE"):
            pts = [P(v) for v in de.flattening(0.002 / max(k, 1e-9))]
            if len(pts) >= 2:
                out.append(M.Polyline(pts, False, **kw))
        elif t == "INSERT" and depth < 12 and de.mcount > 1:
            # a MINSERT (rows and columns of one block): each copy
            for one in de.multi_insert():
                _read(one, k, out, skipped, depth + 1, blocks)
        elif t == "INSERT" and keep and depth == 0 and blocks is not None and \
                _keepable(de) and _block_defn(de, k, skipped, depth, blocks) is not None:
            # kept a block: one object per copy, its attributes as KanzonasCAD's (TAG, DESC,
            # MFR, CAT; AutoCAD Electrical's P_TAG1, DESC1... mapped)
            s, r, mirror = _keepable(de)
            defn = blocks[("defn", de.dxf.name)][0]
            # (a flipped block KanzonasCAD wrote: its texts' attributes are its drawing's texts)
            own = _kz_block(de.block()) is not None
            atts = [a for a in de.attribs
                    if not (own and str(a.dxf.tag).upper().startswith(TEXT_TAG))]
            vals = {}
            for att in atts:
                name = _attr_name(att.dxf.tag)
                v = att.dxf.get("text", "")
                if name and v and v.strip("-"):
                    vals[name] = (vals[name] + " " + v) if name == "DESC" and \
                        vals.get(name) else v
                    if _shown_name(att.dxf.tag) in DESC_LINES:
                        vals[_shown_name(att.dxf.tag)] = v
            ins = M.Insert(defn.name, (de.dxf.insert[0] * k, de.dxf.insert[1] * k), r, s, mirror,
                           vals, defn, layer=layer, color=kw["color"])
            # (drawing-sized, as the texts beside it, _drawing_sized: its tag and attributes
            # kept as the program that drew it sized them, and not one of the copies whose tag
            # opening asks to size on paper, unsized_tags)
            ins.fixed = True
            # each copy's attributes as AutoCAD shows them on it (the owner's AutoCAD Electrical
            # drawing: 411 attributes hidden copy by copy were shown over the others, and moved
            # ones were drawn back on their block's spot): hidden here, or placed elsewhere
            spots = {a["attr"]: a for a in defn.attr_texts}
            hide, seen_on, at = set(), set(), {}
            for att in atts:
                name = _shown_name(att.dxf.tag)
                a = spots.get(name)
                if a is None:
                    continue
                if att.is_invisible:
                    hide.add(name)
                    continue
                seen_on.add(name)
                p, _al, _va, rot = _text_place(att)
                lx, ly = ins.to_local((p[0] * k, p[1] * k))
                rel = (rot - r) % 360.0
                if math.hypot(lx - a["pos"][0], ly - a["pos"][1]) > 1e-4 or \
                        abs((rel - a.get("angle", 0.0) + 180.0) % 360.0 - 180.0) > 1e-6:
                    at[name] = (lx, ly, rel)
            if hide - seen_on or at:
                ins = ins.copy(hidden=sorted(hide - seen_on),
                               attr_at={n: list(v) for n, v in at.items()})
            out.append(ins)
            # a value its block has no field for (no ATTDEF) still shows where it stands
            shown = {a["attr"] for a in defn.attr_texts}
            for att in atts:
                if _shown_name(att.dxf.tag) not in shown:
                    _read(att, k, out, skipped, depth + 1, blocks)
        elif t == "INSERT" and depth < 12 and blocks is not None and _fast_insert(de):
            # the block's drawing read once, then turned, scaled and moved for each copy
            # (taking each copy apart again was most of the time of opening a drawing made
            # of blocks: a panel of terminals, 100,000 pieces)
            s = de.dxf.get("xscale", 1.0)
            r = de.dxf.get("rotation", 0.0)
            ix, iy = de.dxf.insert[0] * k, de.dxf.insert[1] * k
            c, sn = math.cos(math.radians(r)), math.sin(math.radians(r))

            def place(q):
                x, y = q[0] * s, q[1] * s
                return (ix + x * c - y * sn, iy + x * sn + y * c)
            for e, on_0 in _block_parts(de, k, skipped, depth, blocks):
                w = e._map(place, rot=r, factor=s, mirror=None)
                if on_0:
                    w.layer = layer         # (layer 0 inside a block: the reference's layer)
                out.append(w)
            for att in de.attribs:
                _read(att, k, out, skipped, depth + 1, blocks)
        elif t == "LEADER" and len(de.vertices) >= 2:
            # a leader: KanzonasCAD's own (its text, an MTEXT of its own, comes in by itself)
            out.append(M.Leader([P(v) for v in de.vertices], "", False, 0.1, **kw))
        elif t in ("MLEADER", "MULTILEADER") and _mleaders(de, P, k, kw, out):
            pass
        elif t == "DIMENSION" and depth == 0 and _dimension(de, P, k, kw) is not None:
            out.append(_dimension(de, P, k, kw))
        elif t in ("INSERT", "DIMENSION", "ARC_DIMENSION", "LARGE_RADIAL_DIMENSION", "LEADER",
                   "MLEADER", "MULTILEADER", "MLINE") and depth < 12:
            # (AutoCAD's multileader is MULTILEADER: it was left out)
            for sub in de.virtual_entities():
                n = len(out)
                _read(sub, k, out, skipped, depth + 1, blocks)
                if t == "INSERT":
                    # entities on layer 0 inside a block take the block reference's layer
                    for e in out[n:]:
                        if e.layer == "0":
                            e.layer = layer
            if t == "INSERT":
                for att in de.attribs:
                    _read(att, k, out, skipped, depth + 1, blocks)
        elif t == "ATTRIB":
            if not de.is_invisible:
                p, align, valign, rot = _text_place(de)
                out.append(M.Text(P(p), de.plain_text(), de.dxf.get("height", 0.125) * k, rot,
                                  align, valign, **kw))
        elif t == "IMAGE" and _image(de, k, out, kw):
            pass
        elif t == "POINT":
            skipped[t] = skipped.get(t, 0) + 1
        elif depth < 12 and _proxy_parts(de, k, out, skipped, depth, layer):
            pass
        else:
            skipped[t] = skipped.get(t, 0) + 1
    except Exception:                   # (reported to the user: "Skipped: X (unreadable)")
        skipped[t + " (unreadable)"] = skipped.get(t + " (unreadable)", 0) + 1


def _image(de, k, out, kw):
    """An IMAGE whose picture file is there (beside the drawing, or where it says): a Picture
    kept in the project, placed, sized and turned as AutoCAD shows it (straight, not skewed).
    False when its file is missing or it can't be read (then it is counted as skipped)."""
    import base64
    import ezdxf
    try:
        name = de.image_def.dxf.filename
    except (AttributeError, ezdxf.DXFError):
        return False
    where = os.path.dirname(os.path.abspath(de.doc.filename or "")) if de.doc else ""
    path = name if os.path.isabs(name) and os.path.isfile(name) else \
        os.path.join(where, os.path.basename(name.replace("\\", "/")))
    if not os.path.isfile(path) or os.path.getsize(path) > PICTURE_MAX_BYTES:
        return False
    u, v = de.dxf.u_pixel, de.dxf.v_pixel
    px, py = de.dxf.image_size[0], de.dxf.image_size[1]
    w, h = math.hypot(u[0], u[1]) * px * k, math.hypot(v[0], v[1]) * py * k
    if w <= 0 or h <= 0 or abs(u[0] * v[0] + u[1] * v[1]) > 1e-9 * (w * h + 1):
        return False                    # (skewed: not a picture it can place)
    with open(path, "rb") as f:
        raw = f.read()
    fmt = "jpeg" if raw[:3] == b"\xff\xd8\xff" else "png" if raw[:4] == b"\x89PNG" else None
    if fmt is None:
        return False
    ins = de.dxf.insert
    out.append(M.Picture((ins[0] * k, ins[1] * k), w, h, base64.b64encode(raw).decode("ascii"),
                         fmt, math.degrees(math.atan2(u[1], u[0])), layer=kw.get("layer", "0")))
    return True


def _ocs(de):
    """A planar entity's own coordinate system when it isn't the page's (its extrusion not
    straight up: a mirrored block's arcs, circles, polylines and text), else None."""
    try:
        if not de.dxf.hasattr("extrusion"):
            return None
        ext = de.dxf.extrusion
    except AttributeError:
        return None
    if abs(ext[0]) < 1e-9 and abs(ext[1]) < 1e-9 and ext[2] > 0:
        return None
    return de.ocs()


def _proxy_parts(de, k, out, skipped, depth, layer):
    """An object of a type KanzonasCAD doesn't know (AutoCAD Electrical's, Mechanical's,
    Civil's... saved with its look, "proxy graphics"): the lines, arcs and texts of that
    look. True when it gave any."""
    if not hasattr(de, "virtual_entities"):
        return False
    try:
        subs = list(de.virtual_entities())
    except Exception:       # (no proxy graphics or unreadable: then reported as left out)
        return False
    n = len(out)
    for sub in subs:
        _read(sub, k, out, skipped, depth + 1)
    for e in out[n:]:
        if e.layer == "0":
            e.layer = layer
    return len(out) > n


# ============================================================================================
# DWG import: built in with ezdwg (MIT, R13-2018); the ODA File Converter, when installed, only
# as a fallback for a file ezdwg can't read
# ============================================================================================
class DwgError(Exception):
    """A DWG that couldn't be read, with what was tried."""


def oda_converter():
    """The ODA File Converter's program, when it is installed, else None."""
    import glob
    import shutil
    if sys.platform.startswith("win"):
        found = []
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if base:
                found += glob.glob(os.path.join(base, "ODA", "ODAFileConverter*",
                                                "ODAFileConverter.exe"))
        return sorted(found)[-1] if found else None
    return shutil.which("ODAFileConverter")


def _dwg_with_ezdwg(path, folder):
    """(the DXF ezdwg made of it, the drawing's $INSUNITS, what it left out)."""
    import ezdwg
    src = ezdwg.read(path)
    units = int(src.header_variables().get("insunits") or 0)
    out = os.path.join(folder, "drawing.dxf")
    res = ezdwg.to_dxf(src, out)
    return out, units, dict(res.skipped_by_type or {})


def _dwg_with_oda(path, folder, program):
    """The DXF the ODA File Converter made of it (it converts folders: a folder of its own)."""
    import shutil
    import subprocess
    src = os.path.join(folder, "in")
    dst = os.path.join(folder, "out")
    os.makedirs(src)
    os.makedirs(dst)
    shutil.copy(path, os.path.join(src, "drawing.dwg"))
    subprocess.run([program, src, dst, "ACAD2018", "DXF", "0", "1", "drawing.dwg"],
                   check=True, timeout=300, capture_output=True)
    out = os.path.join(dst, "drawing.dxf")
    if not os.path.isfile(out):
        raise DwgError("the ODA File Converter made no DXF")
    return out


def read_dwg(path):
    """Entities of a DWG's model space, in inches, plus the report read_dxf gives (and
    "reader": which one read it)."""
    doc, units, left, reader = dwg_document(path)
    ents, rep = read_doc(doc, units=units)
    for k, n in left.items():
        rep["skipped"][k] = rep["skipped"].get(k, 0) + n
    rep["reader"] = reader
    return ents, rep


def dwg_document(path):
    """A DWG as an ezdxf document: (document, its $INSUNITS when the document's own can't be
    trusted, else None, what was left out {type: count}, which reader read it). DwgError
    when none could."""
    import shutil
    import subprocess
    import tempfile
    folder = tempfile.mkdtemp(prefix="kzcad-dwg")
    try:
        try:
            # object by object, blocks kept (dwgread): ezdwg's own conversion to DXF
            # explodes blocks and loses their scale, attributes and parts
            from . import dwgread
            doc, units, left = dwgread.read(path)
            return doc, units, left, "KanzonasCAD"
        except ImportError:
            first = "KanzonasCAD's DWG reader (ezdwg) isn't installed"
        except Exception as ex:         # (told on the command line; the older way next)
            first = "KanzonasCAD's DWG reader couldn't read it (%s)" % ex
        try:
            dxf, units, left = _dwg_with_ezdwg(path, folder)
            return dxf_document(dxf), units, left, "ezdwg (converted to DXF: %s)" % first
        except ImportError:
            pass
        except Exception as ex:         # (any failure of the reader: told, then the fallback)
            first = "%s; converted to DXF, it failed too (%s)" % (first, ex)
        program = oda_converter()
        if program is None:
            raise DwgError("%s. If the ODA File Converter is installed, KanzonasCAD tries it "
                           "too; or save the drawing as DXF in the program that made it."
                           % first)
        try:
            doc = dxf_document(_dwg_with_oda(path, folder, program))
        except (OSError, subprocess.SubprocessError, DwgError) as ex:
            raise DwgError("%s, and the ODA File Converter failed too (%s)." % (first, ex))
        return doc, None, {}, "ODA File Converter"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def read_drawing(path):
    """A DXF or DWG's model space, or an SVG's lines (by its extension)."""
    if path.lower().endswith(".dwg"):
        return read_dwg(path)
    if path.lower().endswith(".svg"):
        from . import svg_import
        return svg_import.read_svg(path)
    return read_dxf(path)


PICTURE_TYPES = (".png", ".jpg", ".jpeg", ".bmp", ".gif")
PICTURE_MAX_BYTES = 15 * 1024 * 1024


def read_picture(path, width):
    """A picture file as a Picture (kept in the project: the owner, "pics/svgs need to be
    embedded"), width wide (its height as the picture's shape has it), its lower left at 0,0:
    PNG and JPEG kept as they are, other kinds turned into PNG. ValueError when it can't be
    read."""
    import base64
    if os.path.getsize(path) > PICTURE_MAX_BYTES:
        raise ValueError("the picture is over %d MB" % (PICTURE_MAX_BYTES // (1024 * 1024)))
    with open(path, "rb") as f:
        raw = f.read()
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QImage
    img = QImage.fromData(raw)
    if img.isNull() or img.width() < 1 or img.height() < 1:
        raise ValueError("not a picture it can read")
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        fmt = "png"
    elif raw[:3] == b"\xff\xd8\xff":
        fmt = "jpeg"
    else:
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        buf.close()
        raw, fmt = bytes(data), "png"
    height = width * img.height() / float(img.width())
    return M.Picture((0.0, 0.0), width, height, base64.b64encode(raw).decode("ascii"), fmt)


def import_picture(project, sheet, path, at=None, width=None):
    """Add a picture to a sheet, one undoable step: width wide (2" on paper to start), its
    middle at at (or at 0,0 by its lower left corner). The report as import_dxf's."""
    pic = read_picture(path, width if width is not None else 2.0 * sheet.k())
    rep = {"layers": {}, "skipped": {}, "units": "in"}
    return add_drawing(project, sheet, [pic], rep, path, at)


def import_dxf(project, sheet, path, at=None, anchor="center"):
    """Add a DXF's or DWG's model space to a sheet (one undoable step). Returns the report of
    read_dxf plus "count", "ids" (the objects added) and "bbox" (where they are). at: a point
    to put the middle of the drawing on (a file dropped on the drawing), or with anchor
    "left" the middle of its left side (the next of several dropped, beside the one before);
    None keeps the drawing's own coordinates."""
    ents, rep = read_drawing(path)
    return add_drawing(project, sheet, ents, rep, path, at, anchor)


def import_pdf(project, sheet, path, page=1, scale=1.0, filled=False, at=None,
               anchor="center"):
    """Add a PDF page's lines and text to a sheet (pdf_import.read_pdf), one undoable step;
    the report as import_dxf's. at and anchor: as import_dxf's; None: the page's lower left
    corner at 0,0."""
    from . import pdf_import
    ents, rep = pdf_import.read_pdf(path, page, scale, filled)
    return add_drawing(project, sheet, ents, rep, path, at, anchor)


def _own_blocks(ed, project, ents):
    """The imported blocks put in the project (its own copies, as a placed library block's);
    one of the same name already there and different keeps its place: the imported one is
    renamed ("name (2)"), and its references with it."""
    renamed, done = {}, {}
    out = []
    for e in ents:
        if not isinstance(e, M.Insert) or e.defn is None:
            out.append(e)
            continue
        key = id(e.defn)
        if key not in done:
            defn, name = e.defn, e.defn.name
            have = project.blocks.get(name)
            if have is not None and not have.same_as(defn):
                n = 2
                while "%s (%d)" % (name, n) in project.blocks:
                    if project.blocks["%s (%d)" % (name, n)].same_as(defn):
                        break
                    n += 1
                name = "%s (%d)" % (name, n)
                defn = M.BlockDef.from_dict(dict(defn.to_dict(), name=name))
            if name not in project.blocks:
                ed.block(defn)
            done[key] = project.blocks[name]
            renamed[key] = name
        defn = done[key]
        # (a copy pointing at the project's block, keeping all of the reference's own: its
        # attributes hidden or moved on it were lost when it was made again field by field)
        n = M.Insert._from(dict(e.to_dict(), block=defn.name), {defn.name: defn})
        n.fixed, n.keep, n.group = e.fixed, e.keep, e.group    # (_from reads the block's own only)
        out.append(n)
    return out


def add_drawing(project, sheet, ents, rep, path, at=None, anchor="center"):
    """The part of import_dxf after reading: the entities added to the sheet, one undoable
    step (their layers made when missing)."""
    bb = None
    for e in ents:
        bb = G.bbox_union(bb, e.bbox())
    if at is not None and bb is not None:
        dx = at[0] - (bb[0] if anchor == "left" else (bb[0] + bb[2]) / 2)
        dy = at[1] - (bb[1] + bb[3]) / 2
        ents = [e.moved(dx, dy) for e in ents]
        bb = (bb[0] + dx, bb[1] + dy, bb[2] + dx, bb[3] + dy)
    ids = []
    kind = os.path.splitext(path)[1].lower()
    what = {".dwg": "Import DWG", ".pdf": "Import PDF", ".svg": "Import SVG"}.get(kind)
    if kind in PICTURE_TYPES:
        what = "Insert picture"
    with project.edit(what or "Import DXF") as ed:
        for name, color in rep["layers"].items():
            if name not in project.layers:
                ed.layer(name, None, M.Layer(name, color).to_dict())
        ents = _own_blocks(ed, project, ents)
        from .groups import regroup
        regroup(sheet, ents)            # (a drawing's groups: names of this sheet's own)
        for e in ents:
            if e.layer not in project.layers:
                ed.layer(e.layer, None, M.Layer(e.layer).to_dict())
            ids.append(ed.add(sheet, e).id)
    rep["count"] = len(ents)
    rep["ids"] = ids
    rep["bbox"] = bb
    return rep


# ============================================================================================
# PDF
# ============================================================================================
@contextlib.contextmanager
def written_whole(path):
    """Write a file under another name beside it (the name given to the with), then put it in
    path's place in one step (0.26, the owner: Export to PDF over a PDF open in Adobe failed
    without a word: Qt's PDF writer doesn't say when it can't open its file). OSError when
    it can't be done, PermissionError when the file is in use in another program or the
    folder can't be written to; the file that was there is left as it was."""
    tmp = path + ".writing"
    try:
        yield tmp
        if not os.path.isfile(tmp) or os.path.getsize(tmp) == 0:
            raise PermissionError(errno.EACCES, "the file couldn't be written", path)
        os.replace(tmp, path)
    finally:
        if os.path.isfile(tmp):
            os.remove(tmp)


def export_pdf(project, path, sheets=None, line_width=0.008, mono=True, note=None, links=True):
    """One page per sheet at its real size: black on white paper (mono False keeps the
    layers' colors), each cross-reference a link to the place it names (pdf_links; links
    False: none). Returns the page count. note(message): told when the links were left out
    (no pypdf). OSError when the file can't be written (written_whole: PermissionError when
    it is open in another program)."""
    with written_whole(path) as tmp:
        n = _write_pdf(project, tmp, path, sheets, line_width, mono, note, links)
    return n


def _write_pdf(project, tmp, path, sheets, line_width, mono, note, links):
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPainter, QPageSize, QPageLayout, QPdfWriter
    from .render import SheetRenderer
    from . import pdf_forms
    sheets = list(sheets or project.sheets)
    # (each block's lines written once, its copies placing it: pdf_forms)
    forms = pdf_forms.Forms(project) if pdf_forms.available() else None
    writer = QPdfWriter(tmp)
    writer.setCreator("KanzonasCAD")
    writer.setTitle(project.fields.get("Project", "") or os.path.basename(path))
    writer.setResolution(600)
    painter = None
    try:
        for i, s in enumerate(sheets):
            w, h = s.paper_inches()
            size = QPageSize(QSizeF(w, h), QPageSize.Inch, "", QPageSize.ExactMatch)
            layout = QPageLayout(size, QPageLayout.Portrait if h > w else QPageLayout.Landscape,
                                 QMarginsF(0, 0, 0, 0))
            layout.setOrientation(QPageLayout.Portrait)
            writer.setPageLayout(layout)
            if painter is None:
                painter = QPainter(writer)
                if not painter.isActive():      # (Qt only says so on the console)
                    raise PermissionError(errno.EACCES, "the file couldn't be opened for "
                                          "writing", path)
            else:
                writer.newPage()
            painter.setRenderHint(QPainter.Antialiasing, True)
            dpi = writer.resolution()
            painter.resetTransform()
            painter.translate(0, h * dpi)
            # a scaled panel sheet: its real-size drawing shrunk onto the paper (line widths
            # stay paper widths)
            painter.scale(dpi * s.scale, -dpi * s.scale)
            with printing():            # ({Print date}: now)
                r = SheetRenderer(project, s, dark=False, mono=mono, printing=True)
                r.forms = forms
                r.paint(painter, pen_width=line_width * s.k())
    finally:
        if painter is not None and painter.isActive():
            painter.end()
    del painter, writer             # (the file closed before it is put in its place)
    from . import pdf_links
    both = None
    if forms is not None and forms.order:
        both = (forms, tmp + ".blocks")
        forms.write(both[1])
    try:
        if (links and sheets or both) and pdf_links.add_links(
                project, tmp, sheets, forms=both, links_too=links) is None and links and note:
            note("The PDF has no cross-reference links: pypdf isn't installed "
                 "(pip install pypdf).")
    finally:
        if both is not None and os.path.exists(both[1]):
            os.remove(both[1])
    return len(sheets)
