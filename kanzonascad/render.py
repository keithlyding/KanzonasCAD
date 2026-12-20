"""Drawing a sheet with QPainter, for the screen, PDF export and the self-test.

The painter's transform maps drawing inches (y up) to device pixels; everything here is in
drawing units. Entities are drawn as a few QPainterPaths per color, built once and kept in
chunks of ids: a change rebuilds only the chunks it touched, so editing a big sheet doesn't
rebuild every path (see Sheet.watchers).

Text is kept as (placement, string) items and drawn on screen with QPainter.drawText, which
draws from Qt's cache of each letter's picture at that size: filling the outlines of a sheet's
letters, smoothed, as one path took seconds a zoom step on a sheet of notes (a minute for
4,000 multi-line notes) where drawText takes a tenth of a second. A PDF and a printout get
the glyph outlines (QPainterPath.addText), the same letters as vectors; a PDF gets them as
text in an embedded font (searchable, and a third of the size: _paint_sheet).
"""

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QPainter, QPainterPath, QPen, QColor, QBrush, QFont, QFontMetricsF,
                           QTransform, QPaintEngine, QPdfWriter)

from . import model as M
from . import geometry as G
from . import railhide
from .sheetframe import (border_entities, title_block_entities, shows, frame_sig,
                         field_values, filled, has_fields)

CHUNK = 256
FONT_PX = 100.0                 # glyphs are made at this size, then scaled to the text height
MISSING_COLOR = "#ff8c00"        # devices without a footprint (missing_fp.py): orange
_font_cache = {}


def text_font(style=""):
    """The font texts are drawn in, in style (model.STYLES: bold, italic); every style is
    scaled by the plain font's capital height, so a bold text is as tall as a plain one."""
    f = _font_cache.get("font")
    if f is None:
        f = QFont()
        f.setFamilies(["Arial", "Liberation Sans", "DejaVu Sans", "Helvetica"])
        f.setPixelSize(int(FONT_PX))
        f.setHintingPreference(QFont.PreferNoHinting)
        fm = QFontMetricsF(f)
        _font_cache["font"] = f
        _font_cache["fm"] = fm
        # the text height is its capital letters' height
        _font_cache["cap"] = fm.capHeight() or fm.ascent() * 0.7
    if not style:
        return f
    got = _font_cache.get(("font", style))
    if got is None:
        got = QFont(f)
        got.setBold("b" in style)
        got.setItalic("i" in style)
        _font_cache[("font", style)] = got
        _font_cache[("fm", style)] = QFontMetricsF(got)
    return got


def _metrics(style=""):
    text_font(style)
    return _font_cache[("fm", style)] if style else _font_cache["fm"]


_advance = {}                   # (style, text) -> its advance in the font (pixels): texts repeat


def measure(text, height, style=""):
    fm = _metrics(style)
    w = _advance.get((style, text))
    if w is None:
        if len(_advance) > 50000:
            _advance.clear()        # (a bound on memory: measured again as they come)
        w = _advance[(style, text)] = fm.horizontalAdvance(text)
    if w <= 0 and text.strip():
        # no font to measure with (Qt found none: the Windows unit-test runner's offscreen
        # mode measures every text as nothing): the model's estimate, so notes still wrap and
        # texts can still be clicked
        w = len(text) * height * M.TEXT_WIDTH_FACTOR
        return w * M.BOLD_WIDER if "b" in style else w
    return w * height / _font_cache["cap"]


def install_text_measure():
    """Let the model measure text with the font it is drawn with."""
    text_font()
    M.TEXT_MEASURE = measure


def text_transform(t):
    """Where a Text entity's glyphs (made at FONT_PX, y down, baseline at 0) go in drawing
    units."""
    text_font()
    k = t.height / _font_cache["cap"]
    dx, dy = t.offset()
    tr = QTransform()
    tr.translate(t.pos[0], t.pos[1])
    tr.rotate(t.angle)
    tr.translate(dx, dy)
    tr.scale(k, -k)                 # glyphs are y-down; the drawing is y-up
    return tr


def text_path(t):
    """Outline of a Text entity in drawing units."""
    p = QPainterPath()
    p.addText(QPointF(0, 0), text_font(t.style), t.text)
    return text_transform(t).map(p)


def text_item(t):
    """A Text entity as kept for drawing: (placement, string, a box on the sheet it can't
    draw outside of: as many of the font's widest letter as it has letters, from above its
    tallest to below its lowest, placed; draw_texts leaves out the ones off the screen).
    (Measured exactly, the 2,000 texts of a sheet moved at once took half again as long.)"""
    tr = text_transform(t)
    fm = _metrics(t.style)
    box = QRectF(-fm.maxWidth(), -fm.ascent() - fm.leading(),
                 fm.maxWidth() * (len(t.text) + 2), fm.height() + 2 * fm.leading())
    if t.style:
        return (tr, t.text, tr.mapRect(box), t.style)   # (a style only when it has one)
    return (tr, t.text, tr.mapRect(box))


def to_pdf_file(dev):
    """Whether a paint device writes a PDF file: a QPdfWriter (Export PDF), or a printer
    printing into a file. (On Linux a printer's pages also go out through Qt's PDF engine:
    those keep their letters as outlines, as printed before.)"""
    if isinstance(dev, QPdfWriter):
        return True
    name = getattr(dev, "outputFileName", None)
    return bool(name and name())


def visible_rect(painter):
    """The part of the sheet a screen painter can show (drawing units), a little larger;
    None when it can't be told (then everything is drawn)."""
    inv, ok = painter.worldTransform().inverted()
    if not ok:
        return None
    dev = painter.device()
    # (the device's whole size in pixels, at least its size in the painter's units: a
    # high-dpi picture shows no more than it; 8 pixels over for antialiasing)
    r = QRectF(-8.0, -8.0, dev.width() + 16.0, dev.height() + 16.0)
    return inv.mapRect(r)


def draw_texts(painter, items, color, outlines, view=None):
    """Draw text items in one color: on screen with drawText (Qt's cached letters), those
    whose box is out of view (a QRectF on the sheet) left out; with outlines (PDF, print) as
    filled glyph outlines, all of them. (The owner's notes sheet, 10,000 texts, drew every one
    at every zoom: ten zooms took 2.2 s on the Windows build.)"""
    if not items:
        return
    f = text_font()
    if outlines:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        for it in items:
            p = QPainterPath()
            p.addText(QPointF(0, 0), text_font(it[3]) if len(it) > 3 else f, it[1])
            painter.drawPath(it[0].map(p))
        return
    painter.setPen(QPen(color))
    painter.setBrush(Qt.NoBrush)
    painter.setFont(f)
    now = ""                    # (the style the painter's font is in: bold and italic texts
    base = painter.worldTransform()     # carry theirs as a fourth item, text_item)
    origin = QPointF(0, 0)
    for it in items:
        if view is not None and not view.intersects(it[2]):
            continue
        style = it[3] if len(it) > 3 else ""
        if style != now:
            painter.setFont(text_font(style))
            now = style
        painter.setWorldTransform(it[0] * base)
        painter.drawText(origin, it[1])
    painter.setWorldTransform(base)


def hatch_path(e):
    """A solid hatch's filled area (its loops even-odd: holes stay open), as a path that any
    fill rule fills the same (simplified)."""
    hp = QPainterPath()
    hp.setFillRule(Qt.OddEvenFill)
    for lp in e.loops:
        hp.moveTo(lp[0][0], lp[0][1])
        for q in lp[1:]:
            hp.lineTo(q[0], q[1])
        hp.closeSubpath()
    return hp.simplified()


def solid_fills(e):
    """The solid hatches an entity fills: itself, or the parts of a leader (its arrowhead)."""
    if isinstance(e, M.Hatch):
        return [e] if e.solid() else []
    if isinstance(e, (M.Insert, M.Composite)):
        return [w for w in (e.world_entities() if isinstance(e, M.Insert) else e.parts())
                if isinstance(w, M.Hatch) and w.solid()]
    return []


def add_entity(path, e, dash=None):
    """Add an entity's outline to a stroke path (texts go to fill paths: see _Chunk); dash:
    its dashes' length as drawn (M.dash_length: by its layer), else its own line type (a
    block's pieces: by theirs)."""
    if dash is None:
        dash = M.dash_length(e) if M.can_dash(e) else 0.0
    if isinstance(e, M.Hatch):
        for lp in e.loops:
            path.moveTo(lp[0][0], lp[0][1])
            for p in lp[1:]:
                path.lineTo(p[0], p[1])
            path.closeSubpath()
        for a, b in e.pattern_lines():
            path.moveTo(a[0], a[1])
            path.lineTo(b[0], b[1])
    elif isinstance(e, (M.Insert, M.Composite)):
        for w in (e.world_entities() if isinstance(e, M.Insert) else e.parts()):
            if not isinstance(w, M.Text):
                add_entity(path, w)
    elif dash:
        # (Line type: Dashed, its dashes worked out in drawing units: they print and zoom as
        # drawn, on screen, on paper and in a PDF alike)
        for run in M.dash_runs(e, dash):
            if run[0] == "seg":
                path.moveTo(run[1][0], run[1][1])
                path.lineTo(run[2][0], run[2][1])
            else:
                _c, c, r, a0, a1 = run
                q = G.polar(c, r, a0)
                path.moveTo(q[0], q[1])
                path.arcTo(QRectF(c[0] - r, c[1] - r, 2 * r, 2 * r), -a0, -(a1 - a0))
    elif isinstance(e, M.Line):
        path.moveTo(e.p1[0], e.p1[1])
        path.lineTo(e.p2[0], e.p2[1])
    elif isinstance(e, M.Polyline):
        pts = e.points
        if not pts:
            return
        path.moveTo(pts[0][0], pts[0][1])
        for p in pts[1:]:
            path.lineTo(p[0], p[1])
        if e.closed:
            path.closeSubpath()
    elif isinstance(e, M.Circle):
        c, r = e.center, e.radius
        path.addEllipse(QPointF(c[0], c[1]), r, r)
    elif isinstance(e, M.Arc):
        # (Qt's own arc, not a hundred points worked out here: a maker's drive footprints with
        # 12,000 arcs took a second to light when all selected; Qt's angles turn clockwise in
        # y-down coordinates, so ours, y up, go in negated)
        c, r = e.center, e.radius
        sw = G.sweep(e.start, e.end)
        q = G.polar(c, r, e.start)
        path.moveTo(q[0], q[1])
        path.arcTo(QRectF(c[0] - r, c[1] - r, 2 * r, 2 * r), -e.start, -sw)


class Palette:
    def __init__(self, dark, mono=False):
        self.dark = dark
        self.mono = mono            # every object in the ink color (printing black on white)
        self.ink = QColor("#f0f0f0") if dark else QColor("#000000")
        self.paper = QColor("#000000") if dark else QColor("#ffffff")
        self.backdrop = QColor("#2d2d30") if dark else QColor("#9a9da3")
        self.frame = QColor("#9a9a9a") if dark else QColor("#000000")
        self.select = QColor("#3399ff")
        self.grid = QColor(255, 255, 255, 38) if dark else QColor(0, 0, 0, 30)

    def area(self, rgba):
        """A filled area's color: its own, or light gray when printing black on white (a
        solid black fill would hide the parts' outlines and texts)."""
        return QColor("#c8c8c8").rgba() if self.mono else rgba

    def color(self, project, e):
        if self.mono:
            return self.ink
        c = e.color if e.color is not None else project.layer_color(e.layer)
        if c in (None, M.ADAPTIVE):
            return self.ink
        q = QColor(c)
        if not q.isValid():
            return self.ink
        if not self.dark and q.lightness() > 215:   # white-ish on white paper: draw dark
            return self.ink
        if self.dark and q.lightness() < 40:        # black-ish on the black drawing: light
            return self.ink                         # (as AutoCAD's color 7; it prints black)
        return q


# the most elements one path drawn at once holds: a printer on Windows dropped whole paths of
# a few hundred thousand (the owner's panel, 0.18.2: a maker's drive footprints, ducts, rails
# and dimensions in one piece each came out blank on paper, right on screen and in a PDF; a
# piece of 12,000 printed)
PATH_LIMIT = 4000


class PathList:
    """Paths of one color drawn one after another, each kept under PATH_LIMIT elements: takes
    the QPainterPath calls add_entity and hatch_path make, a new path at the start of a piece
    when the one in hand is full."""
    __slots__ = ("paths", "fill_rule")

    def __init__(self, fill_rule=None):
        self.paths = []
        self.fill_rule = fill_rule

    def _cur(self):
        if not self.paths or self.paths[-1].elementCount() >= PATH_LIMIT:
            p = QPainterPath()
            if self.fill_rule is not None:
                p.setFillRule(self.fill_rule)
            self.paths.append(p)
        return self.paths[-1]

    def moveTo(self, x, y):
        self._cur().moveTo(x, y)

    def lineTo(self, x, y):
        self.paths[-1].lineTo(x, y)

    def closeSubpath(self):
        self.paths[-1].closeSubpath()

    def addEllipse(self, *a):
        self._cur().addEllipse(*a)

    def arcTo(self, *a):
        self.paths[-1].arcTo(*a)

    def addPath(self, path):
        self._cur().addPath(path)

    def __iter__(self):
        return iter(self.paths)


_PICTURES = {}                  # (a picture's data -> its QImage, decoded once: picture_image)


def picture_image(e):
    """A picture's image, decoded once for every copy of it (its data is the key); a
    broken one draws nothing."""
    from PySide6.QtGui import QImage
    img = _PICTURES.get(e.data)
    if img is None:
        import base64
        import binascii
        try:
            raw = base64.b64decode(e.data.encode("ascii"), validate=True)
        except (binascii.Error, ValueError, UnicodeEncodeError):
            raw = b""
        img = QImage.fromData(raw)
        if len(_PICTURES) > 200:
            _PICTURES.clear()
        _PICTURES[e.data] = img
    return img


def paint_pictures(painter, pictures, view=None):
    """Pictures in their place, upright as they stand (y up on the sheet, down in the image);
    those out of view (a QRectF on the sheet) left out."""
    if not pictures:
        return
    base = painter.worldTransform()
    for e in pictures:
        if view is not None:
            x0, y0, x1, y1 = e.bbox()
            if not view.intersects(QRectF(x0, y0, x1 - x0, y1 - y0)):
                continue
        img = picture_image(e)
        if img.isNull():
            continue
        painter.setWorldTransform(base)
        painter.translate(e.pos[0], e.pos[1])
        painter.rotate(e.angle)
        painter.scale(1.0, -1.0)
        painter.drawImage(QRectF(0.0, -e.height, e.width, e.height), img)
    painter.setWorldTransform(base)


class _Chunk:
    __slots__ = ("strokes", "fills", "areas", "texts", "stripes", "pictures", "thick", "forms")

    def __init__(self):
        self.forms = []         # [(rgba, insert)]: copies whose lines are their block's form
        self.pictures = []      # (pictures: drawn first, under everything)
        self.stripes = {}       # rgba -> PathList: two-color wires' stripes (BLU/WHT)
        self.strokes = {}       # rgba -> PathList
        self.thick = {}         # (rgba, width) -> PathList: dashed boxes given a thickness
        self.fills = {}         # (leaders' arrowheads)
        self.areas = {}         # (solid hatches: drawn first, under the lines, as AutoCAD's)
        self.texts = {}         # rgba -> [(placement, string)] (draw_texts)


class SheetRenderer:
    """Keeps one sheet's paths; call paint() with the painter set to drawing units."""

    def __init__(self, project, sheet, dark=False, mono=False, printing=False):
        self.project = project
        self.sheet = sheet
        self.pal = Palette(dark, mono)
        # (a print or a PDF: the layers whose Print is off left out, Layer.printed)
        self.printing = printing
        self.chunks = {}
        self.changed = set()            # (ids changed since it last looked: Sheet.watchers)
        sheet.watchers.add(self)
        self._sig = None
        self._frame = None
        self._frame_sig = None
        self._dots = None               # (sheet version, centers) of the wire junction dots
        self._xrefs = None              # (references shown, path) of the cross-references
        self._wiring = None             # (labels, their text items): terminal wire labels
        self._details = {}              # {detail id: DetailRenderer}: what each detail shows
        # texts and notes with fields in braces: their ids, the chunks they are in, and the
        # values they were last drawn with (drawn again when those change: a field typed in
        # Project properties, the sheet renumbered...)
        self.field_ids = set()
        self._field_chunks = set()
        self._field_sig = None
        self._values = None
        self._shown = {}                # id: (entity, values signature, filled copy)
        # DIN rails hidden behind parts (railhide): {rail id: (rail, the footprints over it
        # when drawn, with their blocks)}, drawn again when those change; {footprint id: (it, outline)}
        self._rails = {}
        self._outlines = {}
        # (an exported PDF: pdf_forms.Forms, each block's lines written once; else None)
        self.forms = None

    def set_dark(self, dark):
        if dark != self.pal.dark:
            self.pal = Palette(dark)
            self.chunks.clear()
            self._sig = None
            self._frame = None

    def _layer_sig(self):
        return tuple((n, l.color, l.visible, l.wire_color, l.linetype, l.plot)
                     for n, l in self.project.layers.items())

    def drawn(self, lay):
        """Are a layer's objects drawn here (lay None: a layer the project hasn't)? On the
        screen when it is on; on a print or a PDF when its Print is on too."""
        return lay is None or (lay.printed() if self.printing else lay.visible)

    def values(self):
        """The field values this sheet's texts are filled in with now."""
        if self._values is None:
            self._values = field_values(self.project, self.sheet)
        return self._values

    def shown(self, e):
        """e as drawn: a text or note with its fields filled in (sheetframe.filled), the same
        object while it and the values stay the same (the view's highlight keeps each
        object's drawing by it)."""
        if e.id not in self.field_ids or self.sheet is self.project.title_block:
            return e
        got = self._shown.get(e.id)
        if got is None or got[0] is not e or got[1] != self._field_sig:
            got = self._shown[e.id] = (e, self._field_sig, filled(e, self.values()))
        return got[2]

    def shown_near(self, box):
        """The texts and notes with fields whose filled-in box reaches box, as (entity,
        shown): a filled-in text can reach past its typed one, where the sheet's index doesn't
        look."""
        self._refresh()
        out = []
        for i in self.field_ids:
            e = self.sheet.entities.get(i)
            if e is not None:
                f = self.shown(e)
                bb = f.bbox()
                if bb[0] <= box[2] and bb[2] >= box[0] and bb[1] <= box[3] and \
                        bb[3] >= box[1]:
                    out.append((e, f))
        return out

    def _refresh(self):
        s = self.sheet
        self._values = None
        # (the sheet's scale too: objects dashed by their layer have dashes 1/16" on paper,
        # worked out by it; a scale changed, by Fit or picked, left them as they were, the
        # battery, PR #303's build, seed 1055, step 735)
        sig = (self._layer_sig(), self.pal.dark, s.k())
        if sig != self._sig:
            self._sig = sig
            self.chunks.clear()
            self.field_ids = set()
            self._field_chunks = set()
            self.changed = set()
            keys = {eid // CHUNK for eid in s.entities}
            self._rails = {}
            self._outlines = {}
        else:
            keys = {eid // CHUNK for eid in self.changed}
            self.changed = set()
            if keys and self._rails:
                # (a part moved onto, off or along a rail drawn behind parts: the rail is in
                # a chunk of its own, drawn again here)
                for rid, (rail, sig) in list(self._rails.items()):
                    if rid // CHUNK in keys:
                        continue
                    if s.entities.get(rid) is not rail or not self._same_cover(rail, sig):
                        keys.add(rid // CHUNK)
        if self._field_chunks:
            vs = tuple(sorted(self.values().items()))
            if vs != self._field_sig:
                self._field_sig = vs
                keys |= self._field_chunks
        if not keys:
            return
        by_chunk = {k: [] for k in keys}
        for eid, e in s.entities.items():
            k = eid // CHUNK
            if k in by_chunk and not isinstance(e, M.WireCross):
                by_chunk[k].append(e)
        tb = s is self.project.title_block       # (its fields are filled on each sheet)
        for k in by_chunk:
            for rid in [i for i in self._rails if i // CHUNK == k]:
                del self._rails[rid]
        for k, ents in by_chunk.items():
            self.field_ids.difference_update([i for i in self.field_ids if i // CHUNK == k])
            got = [] if tb else [e for e in ents if has_fields(e)]
            if got:
                self.field_ids.update(e.id for e in got)
                self._field_chunks.add(k)
                vals = self.values()
                # (every chunk with fields is drawn with these now: drawn again above when
                # they changed)
                self._field_sig = tuple(sorted(vals.items()))
                ents = [filled(e, vals) for e in ents]
            else:
                self._field_chunks.discard(k)
            ch = _Chunk()
            self._fill_chunk(ch, ents)
            if ch.strokes or ch.thick or ch.fills or ch.areas or ch.texts or ch.pictures or \
                    ch.forms:
                self.chunks[k] = ch
            else:
                self.chunks.pop(k, None)

    def _frame_paths(self):
        """(border lines, border texts, title block chunk): the border in the frame color,
        the title block in its own layers' colors (like any drawing)."""
        p = self.project
        s = self.sheet
        sig = (s.size, s.rotation, s.scale, s.scale_name, s.reserve, s.cols, s.rows,
               s.col_start, s.row_start, s.title,
               p.sheet_number(s),
               len(p.sheets),
               tuple(sorted(p.fields.items())), p.title_block.version, self._layer_sig(),
               self.pal.dark, frame_sig(p, s))
        if sig != self._frame_sig:
            self._frame_sig = sig
            lines, texts = QPainterPath(), []
            for e in (border_entities(s) if shows(p, s, "border") else ()):
                if isinstance(e, M.Text):
                    texts.append(text_item(e))
                else:
                    add_entity(lines, e)
            tb = _Chunk()
            if s is not p.title_block and shows(p, s, "title_block"):
                self._fill_chunk(tb, title_block_entities(p, s))
            self._frame = (lines, texts, tb)
        return self._frame

    def _same_cover(self, rail, was):
        """Are the footprints over the rail those it was drawn with (was: (footprint, its
        block) pairs, kept so: by the objects themselves, not their id(), which a footprint
        made later can have once the one drawn with is gone, its rail left drawn as before;
        the sweep, 0.40, seeds 13902 and 13903)?"""
        now = railhide.covering(self.sheet, rail)
        return len(now) == len(was) and all(
            f is g and f.defn is d for f, (g, d) in zip(sorted(now, key=lambda f: f.id), was))

    def _rail_shown(self, rail):
        """A rail drawn behind parts: its pieces outside their outlines (railhide)."""
        layers = self.project.layers
        cover = railhide.covering(self.sheet, rail)
        self._rails[rail.id] = (rail, tuple((f, f.defn) for f in sorted(cover,
                                                                        key=lambda f: f.id)))

        def counts(name):
            lay = layers.get(name)
            return lay is None or lay.printed()
        outlines = []
        for f in cover:
            if not self.drawn(layers.get(f.layer)):
                continue
            got = self._outlines.get(f.id)
            if got is None or got[0] is not f:
                got = self._outlines[f.id] = (f, railhide.outline(f, counts))
            outlines.append(got[1])
        return railhide.visible_parts(rail, outlines)

    def _fill_chunk(self, ch, ents):
        from . import wirelayers
        layers = self.project.layers
        k = self.sheet.k() or 1.0               # (ByLayer dashes 1/16" on paper)
        # (a wire layer of two colors, BLU/WHT: its wires striped in the second; not when
        # everything is printed in the ink color)
        striped = {} if self.pal.mono else {
            n: QColor(c).rgba() for n, c in
            ((n, wirelayers.stripe(lay.wire_color)) for n, lay in layers.items()) if c}
        for e in ents:
            if not self.drawn(layers.get(e.layer)):
                continue
            if isinstance(e, M.Picture):
                ch.pictures.append(e)
                continue
            if isinstance(e, M.Insert) and e.defn is not None and (e.defn.own_colors or
                                                                   e.defn.layers):
                # (an imported block: each piece in its own color, as AutoCAD shows it; one
                # with pieces on layers of its own: each drawn as its layer says, an Airgaps
                # layer left off a print when it doesn't print)
                self._fill_chunk(ch, e.world_entities())
                continue
            key = self.pal.color(self.project, e).rgba()
            if railhide.hides(e) and self.sheet.entities.get(e.id) is e:
                p = ch.strokes.get(key)
                if p is None:
                    p = ch.strokes[key] = PathList()
                for w in self._rail_shown(e):
                    add_entity(p, w)
                continue
            if isinstance(e, (M.Insert, M.Composite)):
                # (a hatch has no texts: its pattern's lines aren't made for nothing)
                texts = [] if isinstance(e, M.Hatch) else [
                    w for w in (e.world_entities() if isinstance(e, M.Insert) else e.parts())
                    if isinstance(w, M.Text)]
                solids = solid_fills(e)
                for t in texts:
                    # (each in its own color: the block's, but a footprint's labels in the
                    # color Panel settings gives them; all in the block's, the owner's labels
                    # never showed it: "Footprint label color didn't work either", 0.22.4)
                    # (its own name: k is the sheet's scale, which ByLayer dashes are
                    # worked out from: a footprint's label made every dashed object after it
                    # on the sheet dashes millions of inches long, the exhaustive battery,
                    # 0.36.10, seed 9409, step 1248)
                    tk = key if t.color == e.color else self.pal.color(self.project, t).rgba()
                    ch.texts.setdefault(tk, []).append(text_item(t))
                if solids:
                    # a hatch's fill under the lines; a leader's arrowhead with its text
                    hatch = isinstance(e, M.Hatch)
                    box = ch.areas if hatch else ch.fills
                    k2 = self.pal.area(key) if hatch else key
                    p = box.get(k2)
                    if p is None:
                        p = box[k2] = PathList(Qt.WindingFill)
                    for h in solids:
                        p.addPath(hatch_path(h))
            if isinstance(e, M.Text):
                ch.texts.setdefault(key, []).append(text_item(e))
            elif isinstance(e, M.DashBox) and e.weight:
                p = ch.thick.get((key, e.weight))
                if p is None:
                    p = ch.thick[(key, e.weight)] = PathList()
                add_entity(p, e)
            elif self.forms is not None and isinstance(e, M.Insert) and self.forms.takes(e):
                ch.forms.append((key, e))
            else:
                p = ch.strokes.get(key)
                if p is None:
                    p = ch.strokes[key] = PathList()
                d = M.dash_length(e, layers, k)
                add_entity(p, e, d)
                if striped and e.layer in striped and isinstance(e, M.Wire) and \
                        e.color is None:
                    k2 = striped[e.layer]
                    p = ch.stripes.get(k2)
                    if p is None:
                        p = ch.stripes[k2] = PathList()
                    add_entity(p, e, d)

    def _keeps(self, box):
        """Is something in box (x0, y0, x1, y1) drawn? (A detail view's: only what reaches
        its window, DetailRenderer.)"""
        return True

    def _paint_dots(self, painter):
        """Junction dots where wires join (worked out again only when the sheet changed)."""
        s = self.sheet
        if self._dots is None or self._dots[0] != s.version:
            self._dots = (s.version, _dot_points(s, self._keeps))
        points = self._dots[1]
        if not points:
            return
        color = self.pal.color(self.project, M.Wire([(0, 0), (1, 0)]))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        # (each dot filled on its own, as the missing-footprint dots: 6,000 dots spread over a
        # sheet, smoothed, took 1.2 s filled as one path and 0.034 s one by one, Qt's fill of
        # one path slowing steeply with the shapes in it)
        r = DOT_RADIUS
        for q in points:
            painter.drawEllipse(q, r, r)

    def _paint_dupes(self, painter):
        """A red frame round each duplicate tag and wire number (dupes.py): on the screen
        only, never printed."""
        from . import dupes
        boxes = dupes.marks(self.project, self.sheet)
        if not boxes:
            return
        pen = QPen(QColor("#ff2020"), 2.0)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        g = 0.03 * self.sheet.k()
        for x0, y0, x1, y1 in boxes:
            painter.drawRect(QRectF(x0 - g, y0 - g, x1 - x0 + 2 * g, y1 - y0 + 2 * g))

    def _paint_missing(self, painter):
        """An orange frame round each device without a footprint (missing_fp.py), and a dot
        at its top right corner: on the screen only, never printed; worked out once per
        change of the project, not here."""
        from . import missing_fp
        boxes = missing_fp.marks(self.project, self.sheet)
        if not boxes:
            return
        orange = QColor(MISSING_COLOR)
        pen = QPen(orange, 2.0)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        g = 0.05 * self.sheet.k()
        r = 0.045 * self.sheet.k()
        for x0, y0, x1, y1 in boxes:
            painter.drawRect(QRectF(x0 - g, y0 - g, x1 - x0 + 2 * g, y1 - y0 + 2 * g))
        # (each dot filled on its own: 1,500 of them filled as one path took 0.35 s, Qt's fill
        # slowing steeply with the shapes in one path, and 0.009 s one by one; the Trace speed
        # test's first lookup, which draws the sheet again, went over its 0.5 s on the build)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(orange))
        for _x0, _y0, x1, y1 in boxes:
            painter.drawEllipse(QPointF(x1 + g, y1 + g), r, r)

    def _paint_xrefs(self, painter, outlines, view=None):
        """Cross-references and wire numbers (worked out again only when what they show
        changed)."""
        from . import xrefs, wirenums
        shown = tuple(tuple(t) for t in xrefs.shown(self.project, self.sheet))
        nums = tuple((t.text, t.pos, t.angle, t.height)
                     for t in wirenums.labels(self.project, self.sheet) +
                     wirenums.gauge_labels(self.project, self.sheet))
        if self._xrefs is None or self._xrefs[0] != (shown, nums):
            keep = self._keeps
            refs = [text_item(t) for t in (xrefs.text_item(x) for x in shown) if keep(t.bbox())]
            # (each with the layers it shows: a wire number its wire's, a gauge label its
            # wires'; drawn while one of them is, hidden or left off a print with them)
            # (an in-line number is drawn after its gap is wiped out of the wire, _paint_jumps)
            inl = {id(g[4]) for g in wirenums.label_gaps(self.project, self.sheet)}
            items = [(text_item(t), (t.layer,))
                     for t in wirenums.labels(self.project, self.sheet)
                     if id(t) not in inl and keep(t.bbox())]
            items += [(text_item(t), lays) for t, lays in self._gauge_layers()
                      if keep(t.bbox())]
            self._xrefs = ((shown, nums), (refs, items))
        refs, items = self._xrefs[1]
        layers = self.project.layers
        items = [it for it, lays in items if any(self.drawn(layers.get(n)) for n in lays)]
        # (the cross-references on their layer XREFS: its color, and hidden with it; a
        # project without one draws them as the symbols)
        lay = self.project.layers.get("XREFS")
        if self.drawn(lay):
            draw_texts(painter, refs, self.pal.color(self.project, M.Text(
                (0, 0), "", 0.1, layer="XREFS" if lay is not None else "SYMBOLS")), outlines,
                view)
        num_color = self.pal.color(self.project, M.Text((0, 0), "", 0.1, layer="SYMBOLS"))
        draw_texts(painter, items, num_color, outlines, view)
        joined = [(a, b) for a, b in xrefs.links(self.project, self.sheet)
                  if self._keeps(_box_of(a, b))]
        if joined:
            # (a pushbutton's contact blocks in its column: the dashed line joining them, in
            # the symbols' color, as drawn in the symbols' own dashed links)
            path = QPainterPath()
            for a, b in joined:
                for q, r in xrefs.dashes(a, b, self.sheet.k()):
                    path.moveTo(QPointF(*q))
                    path.lineTo(QPointF(*r))
            pen = QPen(num_color, 0.0)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)
        hidden = {id(m) for _t, m, lays in self._gauge_owner_layers()
                  if m is not None and not any(self.drawn(layers.get(n)) for n in lays)}
        rings = [g for g in wirenums.gauge_marks(self.project, self.sheet)
                 if id(g) not in hidden and
                 self._keeps(_box_of((g[0][0] - g[1], g[0][1] - g[1]),
                                     (g[0][0] + g[1], g[0][1] + g[1]), *g[4]))]
        if rings:
            # (a group's gauge: an oval round its wires and a leader out to the label)
            path = QPainterPath()
            for (cx, cy), half, thin, up, leader in rings:
                rx, ry = (half, thin) if up else (thin, half)
                path.addEllipse(QPointF(cx, cy), rx, ry)
                path.moveTo(QPointF(*leader[0]))
                for q in leader[1:]:
                    path.lineTo(QPointF(*q))
            pen = QPen(num_color, 0.0)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)
        lead = [(a, b) for (a, b), n in zip(wirenums.label_leaders(self.project, self.sheet),
                                            wirenums.leader_layers(self.project, self.sheet))
                if self.drawn(layers.get(n)) and self._keeps(_box_of(a, b))]
        if lead:
            # (a number set off to the side of its wire: the little line back to it)
            path = QPainterPath()
            for a, b in lead:
                path.moveTo(QPointF(*a))
                path.lineTo(QPointF(*b))
            pen = QPen(num_color, 0.0)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)

    def _gauge_owner_layers(self):
        """[(gauge label, its oval or None, (layers of the wires it labels))]."""
        from . import wirenums
        ents = self.sheet.entities
        return [(t, m, tuple({ents[i].layer for run in runs for i in run if i in ents}) or
                 (t.layer,))
                for t, m, runs in wirenums.gauge_owners(self.project, self.sheet)]

    def _gauge_layers(self):
        """[(gauge label, (layers of the wires it labels))] of every gauge label."""
        from . import wirenums
        got = {id(t): lays for t, _m, lays in self._gauge_owner_layers()}
        return [(t, got.get(id(t), (t.layer,)))
                for t in wirenums.gauge_labels(self.project, self.sheet)]

    def _paint_wiring(self, painter, outlines, view=None):
        """A panel sheet's terminal wire labels (panelwiring.py: worked out once per change of
        the project, not here), in the footprint label color when the project gives one (Panel
        settings), else as the wire numbers are."""
        from . import panelwiring
        got = panelwiring.labels(self.project, self.sheet)
        if not got:
            return
        if self._wiring is None or self._wiring[0] is not got:
            self._wiring = (got, [text_item(t) for t in got])
        c = self.project.settings.get("fp_label_color") or None
        color = self.pal.color(self.project, M.Text((0, 0), "", 0.1, layer="SYMBOLS",
                                                    color=c))
        draw_texts(painter, self._wiring[1], color, outlines, view)

    def paint(self, painter, pen_width=0.0, paper=True, under=None):
        """pen_width 0: cosmetic one-pixel lines (screen); a number: that width in inches
        (PDF/print). under: drawn on the paper before anything else."""
        self._refresh()
        pal = self.pal
        w, h = self.sheet.paper()
        if paper:
            painter.fillRect(QRectF(0, 0, w, h), pal.paper)
        if under is not None:
            under(painter)              # (the grid dots: under the drawing, not over it)
        lines, texts, tb = self._frame_paths()
        self._paint_sheet(painter, pen_width, lines, texts, tb)
        self._paint_details(painter, pen_width)

    def _paint_details(self, painter, pen_width):
        """Each detail view on the sheet: its callout's sheet as it is now, inside its frame,
        that many times as big (details.py)."""
        s = self.sheet
        if not s.views:
            if self._details:
                self._details = {}
            return
        from . import details
        keep = {}
        view = visible_rect(painter) if pen_width == 0 else None
        for eid in sorted(s.views):
            det = s.entities.get(eid)
            if not isinstance(det, M.Detail):
                continue
            if not self.drawn(self.project.layers.get(det.layer)):
                continue
            src = details.source(self.project, det)
            if src is None:
                continue
            fb = det.frame()
            if view is not None and not view.intersects(
                    QRectF(fb[0], fb[1], fb[2] - fb[0], fb[3] - fb[1])):
                continue
            r = self._details.get(eid)
            if r is None or r.sheet is not src or r.pal.dark != self.pal.dark or \
                    r.pal.mono != self.pal.mono:
                r = DetailRenderer(self.project, src, self.pal, self.printing)
            if r.forms is not self.forms:
                r.forms = self.forms
                r._key = None                   # (its objects sorted again, for its forms)
            keep[eid] = r
            x0, y0, x1, y1 = det.box
            painter.save()
            try:
                clip = QPainterPath()
                if det.shape == "circle":
                    clip.addEllipse(QRectF(fb[0], fb[1], fb[2] - fb[0], fb[3] - fb[1]))
                else:
                    clip.addRect(QRectF(fb[0], fb[1], fb[2] - fb[0], fb[3] - fb[1]))
                painter.setClipPath(clip, Qt.IntersectClip)
                painter.translate(det.at[0], det.at[1])
                painter.scale(det.factor, det.factor)
                painter.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
                # (printed lines as wide as the sheet's own: thinner in the bigger drawing)
                r.show(det, painter, pen_width / det.factor)
            finally:
                painter.restore()
        self._details = keep

    def _paint_sheet(self, painter, pen_width, lines, texts, tb, screen_marks=True):
        pal = self.pal
        engine = painter.device().paintEngine().type()
        # (a PDF gets its texts as text, in an embedded font: searchable, and a third of the
        # size; the owner's 32-sheet project, Dec 2026: 15.1 MB with every letter as an
        # outline, 5.2 MB as text. A printout keeps the outlines)
        pdf = engine == QPaintEngine.Pdf and to_pdf_file(painter.device())
        outlines = not pdf and (pen_width != 0 or engine not in (
            QPaintEngine.Raster, QPaintEngine.OpenGL2))
        # (on the screen, texts and pictures out of view are left out; printed, all)
        view = None if outlines or pdf else visible_rect(painter)
        for ch in [tb] + list(self.chunks.values()):
            paint_pictures(painter, ch.pictures, view)  # (pictures under everything)
        pen = QPen(pal.frame, pen_width)
        pen.setCosmetic(pen_width == 0)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(lines)
        draw_texts(painter, texts, pal.frame, outlines, view)
        self._paint_dots(painter)
        self._paint_xrefs(painter, outlines, view)
        self._paint_wiring(painter, outlines, view)
        if pen_width == 0 and screen_marks:
            self._paint_dupes(painter)
            self._paint_missing(painter)
        smooth = painter.testRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        for ch in [tb] + list(self.chunks.values()):
            for rgba, paths in ch.areas.items():        # (fills under every line)
                painter.setBrush(QBrush(QColor.fromRgba(rgba)))
                for path in paths:
                    painter.drawPath(path)
        for ch in [tb] + list(self.chunks.values()):
            # on screen, one-pixel lines are drawn without smoothing, as AutoCAD does: a
            # smoothed line falling between two pixel rows would show at half strength
            if pen_width == 0:
                painter.setRenderHint(QPainter.Antialiasing, False)
            painter.setBrush(Qt.NoBrush)
            for rgba, paths in ch.strokes.items():
                pen = QPen(QColor.fromRgba(rgba), pen_width)
                pen.setCosmetic(pen_width == 0)
                pen.setCapStyle(Qt.RoundCap)
                pen.setJoinStyle(Qt.RoundJoin)
                painter.setPen(pen)
                for path in paths:
                    painter.drawPath(path)
            for rgba, e in ch.forms:
                self.forms.draw(painter, e, rgba, pen_width)
            for rgba, paths in ch.stripes.items():
                painter.setPen(stripe_pen(QColor.fromRgba(rgba), pen_width))
                for path in paths:
                    painter.drawPath(path)
            painter.setRenderHint(QPainter.Antialiasing, smooth)   # text stays smooth
            for (rgba, width), paths in ch.thick.items():
                # (a thickness in drawing units, as wide on paper as it was set; never thinner
                # than the ink everything else is printed with)
                pen = QPen(QColor.fromRgba(rgba), max(width, pen_width))
                pen.setCapStyle(Qt.FlatCap)
                pen.setJoinStyle(Qt.MiterJoin)
                painter.setPen(pen)
                for path in paths:
                    painter.drawPath(path)
            painter.setPen(Qt.NoPen)
            for rgba, paths in ch.fills.items():
                painter.setBrush(QBrush(QColor.fromRgba(rgba)))
                for path in paths:
                    painter.drawPath(path)
            for rgba, items in ch.texts.items():
                draw_texts(painter, items, QColor.fromRgba(rgba), outlines, view)
            painter.setPen(Qt.NoPen)
        self._paint_jumps(painter, pen_width)

    def _paint_gaps(self, painter, pen_width, gaps):
        """In-line wire numbers (wirenums.labels): the gap round each wiped out of its wire in
        the paper's color, then the number drawn in it; drawn while its wire's layer is."""
        layers = self.project.layers
        shown = [g for g in gaps if self.drawn(layers.get(g[3])) and self._keeps(g[4].bbox())]
        if not shown:
            return
        cosmetic = pen_width == 0
        wipe = QPen(self.pal.paper, 4 if cosmetic else pen_width * 4)
        wipe.setCosmetic(cosmetic)
        wipe.setCapStyle(Qt.FlatCap)
        painter.setPen(wipe)
        painter.setBrush(Qt.NoBrush)
        for (cx, cy), u, half, _lay, _t in shown:
            painter.drawLine(QPointF(cx - u[0] * half, cy - u[1] * half),
                             QPointF(cx + u[0] * half, cy + u[1] * half))
        outlines = pen_width != 0 or painter.device().paintEngine().type() not in (
            QPaintEngine.Raster, QPaintEngine.OpenGL2)
        view = None if outlines else visible_rect(painter)
        color = self.pal.color(self.project, M.Text((0, 0), "", 0.1, layer="SYMBOLS"))
        draw_texts(painter, [text_item(g[4]) for g in shown], color, outlines, view)

    def _paint_jumps(self, painter, pen_width):
        """Wire crossings drawn as gaps or loops (crossings.py): the jumping wire is wiped
        across the crossing in the paper's color, the crossed wire drawn again through it, and
        a loop's half circle added."""
        from . import crossings, wirenums
        jumps = crossings.jumps(self.project, self.sheet)
        gaps = wirenums.label_gaps(self.project, self.sheet)
        if gaps:
            self._paint_gaps(painter, pen_width, gaps)
        if not jumps:
            return
        from . import wirelayers
        r = crossings.size(self.sheet)
        default = M.Wire([(0, 0), (1, 0)])
        ents, layers = self.sheet.entities, self.project.layers
        cosmetic = pen_width == 0
        wipe = QPen(self.pal.paper, 4 if cosmetic else pen_width * 4)
        wipe.setCosmetic(cosmetic)
        wipe.setCapStyle(Qt.FlatCap)

        made = {}

        def pens(wid):
            # (each piece as its own wire draws: its layer's color, or its own, and a
            # two-color wire's stripes over it; made once per layer and color a paint)
            w = ents.get(wid, default) if wid is not None else default
            got = made.get((w.layer, w.color))
            if got is None:
                got = made[(w.layer, w.color)] = make(w)
            return got

        def make(w):
            ink = QPen(self.pal.color(self.project, w), pen_width)
            ink.setCosmetic(cosmetic)
            ink.setCapStyle(Qt.FlatCap)
            out = [ink]
            lay = layers.get(w.layer)
            c = wirelayers.stripe(lay.wire_color) if lay is not None and not \
                self.pal.mono else None
            if c:
                out.append(stripe_pen(QColor(c), pen_width))
            return out
        painter.setBrush(Qt.NoBrush)
        for (p, u, cu, st), (jid, cid) in zip(jumps, crossings.jump_wires(self.project,
                                                                          self.sheet)):
            if not self._keeps((p[0] - 2 * r, p[1] - 2 * r, p[0] + 2 * r, p[1] + 2 * r)):
                continue
            a = QPointF(p[0] - u[0] * r, p[1] - u[1] * r)
            b = QPointF(p[0] + u[0] * r, p[1] + u[1] * r)
            painter.setPen(wipe)
            painter.drawLine(a, b)
            if cu is not None:
                k = r * 1.6
                for pen in pens(cid):
                    painter.setPen(pen)
                    painter.drawLine(QPointF(p[0] - cu[0] * k, p[1] - cu[1] * k),
                                     QPointF(p[0] + cu[0] * k, p[1] + cu[1] * k))
            if st == "loop":
                pts = crossings.loop_points(p, u, r)
                path = QPainterPath(QPointF(*pts[0]))
                for q in pts[1:]:
                    path.lineTo(QPointF(*q))
                for pen in pens(jid):
                    painter.setPen(pen)
                    painter.drawPath(path)


class DetailRenderer(SheetRenderer):
    """What one detail view shows of its callout's sheet: that sheet's objects in the
    window's box, its junction dots, cross-references, wire numbers and wire jumps, without
    its border and title block, its callouts and detail views, or the screen's marks
    (duplicates, missing footprints). Its paths are made again when that sheet changes."""

    def __init__(self, project, sheet, pal, printing=False):
        super().__init__(project, sheet, pal.dark, pal.mono, printing)
        self.pal = pal
        self._key = None
        self._box = None
        self._version = None
        self._ents = ()

    def _refresh(self):
        pass

    def _keeps(self, box):
        w = self._box
        return box[0] <= w[2] and box[2] >= w[0] and box[1] <= w[3] and box[3] >= w[1]

    def show(self, det, painter, pen_width):
        from . import details
        key = (tuple(det.box), self._layer_sig(), self.pal.dark, self.sheet.k())
        if key != self._key or self.sheet.version != self._version:
            # (made again only when what it shows changed: entities are values, a changed one
            # a new object, so the same objects in its box draw the same; a line added
            # elsewhere on a sheet with 1,000 details drew all 1,000 again, 0.37.10. The
            # objects are kept, so none is freed and another made where it was)
            self._version = self.sheet.version
            ents = details.shown(self.sheet, det)
            if key != self._key or len(ents) != len(self._ents) or any(
                    a is not b for a, b in zip(ents, self._ents)):
                self._key = key
                if tuple(det.box) != self._box:
                    self._box = tuple(det.box)
                    self._dots = self._xrefs = None
                ch = _Chunk()
                self._fill_chunk(ch, ents)
                self.chunks = {0: ch}
                self._ents = ents
        empty = (QPainterPath(), [], _Chunk())
        self._paint_sheet(painter, pen_width, *empty, screen_marks=False)


DOT_RADIUS = 0.03
STRIPE = 0.06       # a two-color wire's stripes: this long, as far apart, in inches on paper
STRIPE_PX = 6       # (on screen: in pixels, the same at any zoom)


def stripe_pen(color, pen_width):
    """The pen of a two-color wire's stripes, drawn over the wire in its first color."""
    pen = QPen(color, pen_width)
    pen.setCosmetic(pen_width == 0)
    pen.setCapStyle(Qt.FlatCap)
    n = STRIPE_PX if pen_width == 0 else STRIPE / pen_width
    pen.setDashPattern([n, n])
    return pen


def _dot_points(sheet, keep):
    """The centers of the sheet's junction dots that keep(box) draws."""
    from .wires import junctions
    r = DOT_RADIUS
    return [QPointF(x, y) for x, y in junctions(sheet)
            if keep((x - r, y - r, x + r, y + r))]


def _box_of(*points):
    xs = [q[0] for q in points]
    ys = [q[1] for q in points]
    return (min(xs), min(ys), max(xs), max(ys))


def entities_path(entities):
    """(stroke path, fill path) of a few entities (selection highlight, previews)."""
    strokes, fills = QPainterPath(), QPainterPath()
    for e in entities:
        if isinstance(e, M.Text):
            fills.addPath(text_path(e))
        elif isinstance(e, M.WireCross):
            # (a mark placed by hand shows as a small circle while lit)
            strokes.addEllipse(QPointF(*e.pos), e.R, e.R)
        else:
            add_entity(strokes, e)
            if isinstance(e, (M.Insert, M.Composite)):
                for w in (e.world_entities() if isinstance(e, M.Insert) else e.parts()):
                    if isinstance(w, M.Text):
                        fills.addPath(text_path(w))
                for h in solid_fills(e):
                    fills.addPath(hatch_path(h))
    return strokes, fills


def block_pixmap(defn, size=64, dark=False):
    """A small picture of a block for the Library panel."""
    from PySide6.QtGui import QPixmap, QPainter
    pm = QPixmap(size, size)
    pal = Palette(dark)
    pm.fill(pal.paper)
    x0, y0, x1, y1 = defn.extents()
    w, h = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)
    k = (size - 8) / max(w, h)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.translate(size / 2, size / 2)
    p.scale(k, -k)
    p.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
    strokes, fills = entities_path(defn.entities)
    pen = QPen(pal.ink, 1.2)
    pen.setCosmetic(True)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(strokes)
    p.setPen(Qt.NoPen)
    p.setBrush(pal.ink)
    p.drawPath(fills)
    pin = QPen(QColor("#2f9e44"), 4)
    pin.setCosmetic(True)
    p.setPen(pin)
    for q in defn.pins:
        p.drawPoint(QPointF(q["pos"][0], q["pos"][1]))
    p.end()
    return pm


def circuit_pixmap(circuit, width=96, height=None, dark=False, dpr=1.0):
    """A picture of a saved circuit (circuits.Circuit) for its browser: its objects, its
    symbols' tags and texts, fitted in width x height pixels (on a screen of dpr device
    pixels a pixel: as sharp as it shows)."""
    from PySide6.QtGui import QPixmap
    height = height or width
    pm = QPixmap(round(width * dpr), round(height * dpr))
    pm.setDevicePixelRatio(dpr)
    pal = Palette(dark)
    pm.fill(pal.paper)
    ents = circuit.objects()
    bb = None
    for e in ents:
        bb = G.bbox_union(bb, e.bbox())
    if bb is None:
        return pm
    x0, y0, x1, y1 = bb
    w, h = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)
    k = min((width - 8) / w, (height - 8) / h)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.translate(width / 2, height / 2)
    p.scale(k, -k)
    p.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
    strokes, fills = entities_path(ents)
    pen = QPen(pal.ink, 1.0)
    pen.setCosmetic(True)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(strokes)
    p.setPen(Qt.NoPen)
    p.setBrush(pal.ink)
    p.drawPath(fills)
    p.end()
    return pm
