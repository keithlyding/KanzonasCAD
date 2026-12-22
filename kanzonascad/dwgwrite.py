"""A sheet written as a DWG (0.41): the drawing Export to DXF makes (fileio.dxf_drawing),
copied object by object into a DWG with ezdwg's writer (MIT), in AutoCAD 2000 format.

AutoCAD 2000 is the newest format ezdwg writes hatches and pictures in, and every AutoCAD
since opens it. It has no true colors: a color that isn't one of AutoCAD's 255 is written as
the nearest of them (export_dwg lists them). No Qt here; ezdwg is imported only when a DWG
is written."""
import collections
import os
import re

VERSION = "AC1015"                  # (AutoCAD 2000)
_PLAIN_LINETYPES = {"BYLAYER", "BYBLOCK", "CONTINUOUS"}


def export_dwg(project, sheet, path, include_frame=True, blocks=True):
    """Write one sheet to path as a DWG; returns (lost, colors): what the DWG doesn't hold as
    the sheet has it, as sentences for the user (groups, objects left out), and the colors
    written as the nearest of AutoCAD 2000's 255 ["#FF3030 became #FF3F00", ...]."""
    from . import fileio
    doc = fileio.dxf_drawing(project, sheet, path, include_frame, blocks)
    drawing, notes = to_drawing(doc)
    tmp = path + ".tmp"
    try:
        result = drawing.save(tmp, strict=False)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return notes, rounded_colors(result.diagnostics)


def to_drawing(doc):
    """An ezdwg Drawing holding what the ezdxf document doc holds, and notes on what it
    doesn't: (drawing, [note...])."""
    import ezdwg
    d = ezdwg.new(VERSION)
    d.header["insunits"] = int(doc.header.get("$INSUNITS", 0) or 0)
    d.header["ltscale"] = float(doc.header.get("$LTSCALE", 1.0) or 1.0)
    w = _Writer(doc, d)
    w.tables()
    for blk in doc.blocks:
        if blk.name.startswith("*"):
            continue                    # (model and paper space; no anonymous blocks here)
        out = d.blocks.new(blk.name, base_point=tuple(blk.block.dxf.base_point),
                           description=blk.block.dxf.get("description", "") or "")
        for e in blk:
            w.entity(e, out)
    for e in doc.modelspace():
        w.entity(e, d.modelspace())
    w.styles_and_linetypes()
    notes = []
    if len(doc.groups):
        notes.append("%d group(s) came out as their objects, ungrouped: AutoCAD 2000 "
                     "drawings written here keep no groups." % len(doc.groups))
    if w.skipped:
        notes.append("Left out: " + ", ".join(
            "%d %s" % (n, t) for t, n in sorted(w.skipped.items())) + ".")
    return d, notes


_APPROX = re.compile(r"true color (#[0-9A-Fa-f]{6}) is written as ACI \d+ \((#[0-9A-Fa-f]{6})\)")


def rounded_colors(diagnostics):
    """The colors ezdwg wrote as the nearest of AutoCAD 2000's 255 (its diagnostics), each
    once: ["#FF3030 became #FF3F00", ...]."""
    colors = set()
    for dg in diagnostics:
        m = _APPROX.search(dg.message) if dg.action == "approximated" else None
        if m and m.group(1).upper() != m.group(2).upper():
            colors.add("%s became %s" % (m.group(1).upper(), m.group(2).upper()))
    return sorted(colors)


class _Writer:
    def __init__(self, doc, drawing):
        self.doc = doc
        self.d = drawing
        self.used_linetypes = set()
        self.used_styles = set()
        self.skipped = collections.Counter()

    # ------------------------------------------------------------------ tables
    def tables(self):
        for dl in self.doc.layers:
            row = {"color_index": abs(dl.color) or 7, "off": not dl.is_on(),
                   "plot": bool(dl.dxf.get("plot", 1)), "frozen": dl.is_frozen(),
                   "locked": dl.is_locked()}
            if dl.has_dxf_attrib("true_color"):
                row["true_color"] = dl.dxf.true_color
            lt = dl.dxf.get("linetype", "Continuous")
            if lt.upper() not in _PLAIN_LINETYPES:
                row["linetype"] = lt
                self.used_linetypes.add(lt)
            lw = dl.dxf.get("lineweight", -3)
            if lw >= 0:
                row["lineweight"] = lw
            self.d.layers[dl.dxf.name] = row

    def styles_and_linetypes(self):
        """The text styles and line types the drawing uses (ezdxf's standard ones it doesn't
        use stay out); a line type as its dashes (+) and gaps (-)."""
        for name in sorted(self.used_styles):
            st = self.doc.styles.get(name)
            self.d.text_styles[st.dxf.name] = {"font": st.dxf.get("font") or "txt"}
        for name in sorted(self.used_linetypes):
            lt = self.doc.linetypes.get(name)
            # (its DXF pattern's lengths, signed: a dash +, a gap -; ezdxf's
            # simplified_line_pattern gives them all +, a solid line in AutoCAD)
            dashes = [float(t.value) for t in lt.pattern_tags.tags if t.code == 49]
            self.d.linetypes[lt.dxf.name] = {"description": lt.dxf.get("description", ""),
                                             "dashes": dashes}

    # ------------------------------------------------------------------ objects
    def common(self, e):
        out = {"layer": e.dxf.get("layer", "0")}
        c = e.dxf.get("color", 256)
        if c != 256:
            out["color_index"] = c
        if e.dxf.hasattr("true_color"):
            out["true_color"] = e.dxf.true_color
        lt = e.dxf.get("linetype", "BYLAYER")
        if lt.upper() != "BYLAYER":
            out["linetype"] = lt.upper() if lt.upper() in _PLAIN_LINETYPES else lt
            if lt.upper() not in _PLAIN_LINETYPES:
                self.used_linetypes.add(lt)
        s = e.dxf.get("ltscale", 1.0)
        if s != 1.0:
            out["linetype_scale"] = s
        lw = e.dxf.get("lineweight", -1)
        if lw != -1:
            out["lineweight"] = lw
        return out

    def text_placement(self, e):
        """A TEXT's (or attribute's) own settings beyond its insert point and height."""
        out = {"rotation": e.dxf.get("rotation", 0.0)}
        h, v = e.dxf.get("halign", 0), e.dxf.get("valign", 0)
        if h or v:
            out.update(halign=h, valign=v, align_point=tuple(e.dxf.get("align_point",
                                                                       e.dxf.insert)))
        w = e.dxf.get("width", 1.0)
        if w != 1.0:
            out["width"] = w
        st = e.dxf.get("style", "Standard")
        if st.upper() != "STANDARD":
            out["style"] = st
            self.used_styles.add(st)
        return out

    def entity(self, e, out):
        t = e.dxftype()
        kw = self.common(e)
        if t == "LINE":
            out.add_line(tuple(e.dxf.start), tuple(e.dxf.end), **kw)
        elif t == "CIRCLE":
            out.add_circle(tuple(e.dxf.center), e.dxf.radius, **kw)
        elif t == "ARC":
            out.add_arc(tuple(e.dxf.center), e.dxf.radius, e.dxf.start_angle,
                        e.dxf.end_angle, **kw)
        elif t == "LWPOLYLINE":
            pts = list(e.get_points("xyseb"))
            kw["closed"] = e.closed
            if any(p[4] for p in pts):
                kw["bulges"] = [p[4] for p in pts]
            if any(p[2] or p[3] for p in pts):
                kw["widths"] = [(p[2], p[3]) for p in pts]
            cw = e.dxf.get("const_width", 0.0)
            if cw:
                kw["const_width"] = cw
            out.add_lwpolyline([(p[0], p[1]) for p in pts], **kw)
        elif t == "TEXT":
            kw.update(self.text_placement(e))
            out.add_text(e.dxf.text, tuple(e.dxf.insert), e.dxf.height, **kw)
        elif t == "MTEXT":
            kw.update(attachment_point=e.dxf.get("attachment_point", 1),
                      text_direction=tuple(e.get_text_direction()))
            if e.dxf.get("width"):
                kw["rect_width"] = e.dxf.width
            st = e.dxf.get("style", "Standard")
            if st.upper() != "STANDARD":
                kw["style"] = st
                self.used_styles.add(st)
            out.add_mtext(e.text, tuple(e.dxf.insert), e.dxf.char_height, **kw)
        elif t == "HATCH":
            self.hatch(e, out, kw)
        elif t == "SOLID":
            pts = [tuple(e.dxf.get(v)) for v in ("vtx0", "vtx1", "vtx2", "vtx3")]
            out.add_solid(pts, **kw)
        elif t == "INSERT":
            self.insert(e, out, kw)
        elif t == "ATTDEF":
            kw.update(self.text_placement(e))
            out.add_attdef(e.dxf.tag, e.dxf.get("text", ""), tuple(e.dxf.insert), e.dxf.height,
                           prompt=e.dxf.get("prompt", ""),
                           attribute_flags=e.dxf.get("flags", 0), **kw)
        elif t == "IMAGE":
            self.image(e, out, kw)
        else:
            self.skipped[t] += 1

    def insert(self, e, out, kw):
        ref = out.add_blockref(e.dxf.name, tuple(e.dxf.insert),
                               scale=(e.dxf.get("xscale", 1.0), e.dxf.get("yscale", 1.0),
                                      e.dxf.get("zscale", 1.0)),
                               rotation=e.dxf.get("rotation", 0.0), **kw)
        for a in e.attribs:
            akw = self.common(a)
            akw.update(self.text_placement(a))
            out.add_attrib(ref, a.dxf.tag, a.dxf.text, tuple(a.dxf.insert), a.dxf.height,
                           attribute_flags=a.dxf.get("flags", 0), **akw)

    def hatch(self, e, out, kw):
        from ezdxf.entities.boundary_paths import BoundaryPathType
        paths = []
        for p in e.paths:
            if p.type != BoundaryPathType.POLYLINE:
                self.skipped["HATCH outline of curves"] += 1
                continue
            path = {"points": [(v[0], v[1]) for v in p.vertices], "closed": True}
            if any(v[2] for v in p.vertices):
                path["bulges"] = [v[2] for v in p.vertices]
            paths.append(path)
        if not paths:
            self.skipped["HATCH"] += 1
            return
        if e.dxf.solid_fill:
            out.add_hatch(paths, **kw)
            return
        name = e.dxf.pattern_name
        if name == "_USER" or e.dxf.get("pattern_type", 1) == 0:
            rows = [(ln.angle, ln.base_point[0], ln.base_point[1])
                    + _along_across(ln.angle, ln.offset) + (list(ln.dash_length_items),)
                    for ln in e.pattern.lines]
            out.add_hatch(paths, pattern=rows, pattern_name="_USER", **kw)
            return
        out.add_hatch(paths, pattern=name, pattern_angle=e.dxf.get("pattern_angle", 0.0),
                      pattern_scale=e.dxf.get("pattern_scale", 1.0), **kw)

    def image(self, e, out, kw):
        idef = e.image_def
        if idef is None:
            self.skipped["IMAGE"] += 1
            return
        name = os.path.splitext(os.path.basename(idef.dxf.filename))[0] or "image"
        if name not in self.d.image_defs:
            self.d.image_defs[name] = {"file_path": idef.dxf.filename,
                                       "size": tuple(idef.dxf.image_size)[:2]}
        out.add_image(name, tuple(e.dxf.insert), u_vector=tuple(e.dxf.u_pixel),
                      v_vector=tuple(e.dxf.v_pixel), **kw)


def _along_across(angle, offset):
    """A hatch line's offset from the next, as DXF and DWG keep it (turned with the line), as
    ezdwg's writer takes it: along the line and across it, as a .pat file gives it (ezdwg
    turns it by the line's angle; given as kept, a 45-degree LINES hatch 0.125" apart came out
    0.088" apart: the battery sweep, seed 14412)."""
    import math
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    x, y = offset[0], offset[1]
    return (x * c + y * s, -x * s + y * c)
