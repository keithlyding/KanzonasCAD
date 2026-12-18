"""Each block's lines written once in an exported PDF (the owner, Dec 14 2026: the 32-sheet
project's PDF was 5.2 MB, 4.4 MB of it the panel's footprints, every copy written out piece
by piece: 115 terminal blocks of 369 pieces, 22 drives of 636, two 5069-IO of 3,806).

QPdfWriter can't place one drawing many times, but it writes a picture drawn many times
once (one image object, a Do of it per copy, each with its own transform). So export_pdf
draws, in place of each copy's lines, a placeholder picture over the block's box, in the
copy's place, turn, scale and mirror, at its place in the drawing order; then the
placeholders are swapped, with pypdf, for form objects of the block's lines drawn once each
(one per color and line width: a detail view's lines are thinner in its bigger drawing).
Texts (tags, labels, attributes) and solid fills are drawn as before, copy by copy.

A block is drawn this way only when it is worth it and drawn exactly the same: lines,
polylines, circles and arcs with no dashes of their own (a dash's length is the sheet's,
not the block's), no pieces in colors or on layers of their own (render draws those piece
by piece), and with enough lines, used often enough at one scale, that writing them once
saves more than the form costs (worth). Its lines are drawn after the other
lines of their chunk of the sheet instead of among them: only which of two crossing lines
is on top can change, never what is under a fill or over a text.
"""

import math

from . import geometry as G
from . import model as M

FORM_COST = 60               # a form's own bytes, in a copy's pieces (as measured, compressed)
PLACE_COST = 4               # a copy's placement, in pieces
TAG_W = 9973                 # placeholder pictures: TAG_W + n pixels wide, one high
PAGE = 10.0                  # a block's form drawn on a page this many inches square

_SHAPES = (M.Line, M.Polyline, M.Circle, M.Arc)


def available():
    """Can the placeholders be swapped (pypdf installed)? Else export_pdf draws every copy's
    lines as before."""
    try:
        import pypdf  # noqa: F401  (only asked whether it is there)
    except ImportError:
        return False
    return True


def weight(e):
    """About how many path pieces a block's piece writes (a circle: four curves)."""
    if isinstance(e, M.Polyline):
        return max(1, len(e.points) - (0 if e.closed else 1))
    if isinstance(e, M.Circle):
        return 4
    if isinstance(e, M.Arc):
        return 2
    return 1


def worth(pieces, copies):
    """Does writing a block's lines once, placed copies times, make the PDF smaller?"""
    return copies > 1 and pieces * (copies - 1) > FORM_COST + PLACE_COST * copies


def _square(bb, pad):
    """bb padded by pad, made square about its middle (a thin block's page isn't a sliver)."""
    cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
    half = max(bb[2] - bb[0], bb[3] - bb[1]) / 2.0 + pad
    return (cx - half, cy - half, cx + half, cy + half)


class Forms:
    """The blocks of one export drawn once each: render.SheetRenderer asks takes() while
    sorting a sheet's objects and draw() where a copy's lines go; export_pdf then writes the
    forms (write) and swaps them in (swap)."""

    def __init__(self, project):
        self.project = project
        self._ok = {}           # block name: (defn, path in block units, box, pieces) or None
        self.variants = {}      # (block name, rgba, width): index
        self.order = []         # [(block name, rgba, width, box)]
        self._images = []
        uses = {}
        for s in project.sheets:
            for e in s.inserts():
                k = (e.block, e.scale)
                uses[k] = uses.get(k, 0) + 1
        self._uses = uses       # (block name, scale): copies in the project

    def _block(self, d):
        got = self._ok.get(d.name, False)
        if got is not False and (got is None or got[0] is d):
            return got
        got = None
        if not d.own_colors and not d.layers:
            shapes = [e for e in d.entities if not isinstance(e, M.Text)]
            if shapes and all(
                    type(e) in _SHAPES and not (M.can_dash(e) and M.dash_length(e))
                    for e in shapes):
                from PySide6.QtGui import QPainterPath
                from .render import add_entity
                path = QPainterPath()
                bb = None
                for e in shapes:
                    add_entity(path, e, 0.0)
                    bb = G.bbox_union(bb, e.bbox())
                r = path.boundingRect()         # (an arc's box as Qt draws it, too)
                bb = G.bbox_union(bb, (r.left(), r.top(), r.right(), r.bottom()))
                if bb is not None and bb[2] - bb[0] + bb[3] - bb[1] > 1e-9:
                    got = (d, path, bb, sum(weight(e) for e in shapes))
        self._ok[d.name] = got
        return got

    def takes(self, e):
        """Is this copy's lines drawn as its block's form (draw), not piece by piece?"""
        d = e.defn
        if not isinstance(e, M.Insert) or d is None or not e.scale or e.scale <= 0:
            return False
        got = self._block(d)
        return got is not None and worth(got[3], self._uses.get((e.block, e.scale), 0))

    def draw(self, painter, e, rgba, pen_width):
        """In place of e's lines: its block's placeholder picture, where they'd be drawn."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QTransform
        bb = self._ok[e.defn.name][2]
        width = pen_width / e.scale                     # (in the block's own units)
        key = (e.defn.name, rgba, round(width, 12))
        n = self.variants.get(key)
        if n is None:
            n = self.variants[key] = len(self.order)
            box = _square(bb, max(width, 1e-6))
            self.order.append(key + (box,))
            img = QImage(TAG_W + n, 1, QImage.Format_Grayscale8)
            img.fill(0)
            self._images.append(img)        # (the same picture each time: written once)
        box = self.order[n][3]
        a = math.radians(e.angle)
        c, s, k = math.cos(a) * e.scale, math.sin(a) * e.scale, -1.0 if e.mirror else 1.0
        painter.save()
        try:
            painter.setTransform(QTransform(c, s, -s * k, c * k, e.pos[0], e.pos[1]), True)
            painter.drawImage(QRectF(box[0], box[1], box[2] - box[0], box[3] - box[1]),
                              self._images[n])
        finally:
            painter.restore()

    def write(self, path):
        """The forms, one page each in order, written to path (a PDF of its own)."""
        from PySide6.QtCore import QMarginsF, QSizeF, Qt
        from PySide6.QtGui import (QColor, QPageLayout, QPageSize, QPainter, QPdfWriter,
                                   QPen)
        writer = QPdfWriter(path)
        writer.setResolution(600)
        size = QPageSize(QSizeF(PAGE, PAGE), QPageSize.Inch, "", QPageSize.ExactMatch)
        writer.setPageLayout(QPageLayout(size, QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))
        painter = None
        try:
            for i, (name, rgba, width, box) in enumerate(self.order):
                if painter is None:
                    painter = QPainter(writer)
                    if not painter.isActive():
                        raise OSError("the PDF's blocks couldn't be written")
                else:
                    writer.newPage()
                painter.setRenderHint(QPainter.Antialiasing, True)
                dpi = writer.resolution()
                f = PAGE / (box[2] - box[0])            # (inches a block unit)
                painter.resetTransform()
                painter.translate(0, PAGE * dpi)
                painter.scale(dpi * f, -dpi * f)
                painter.translate(-box[0], -box[1])
                pen = QPen(QColor.fromRgba(rgba), width)
                pen.setCapStyle(Qt.RoundCap)
                pen.setJoinStyle(Qt.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawPath(self._ok[name][1])
        finally:
            if painter is not None and painter.isActive():
                painter.end()
        del painter, writer

    def swap(self, writer, path):
        """Swap the placeholder pictures in the PDF being written (a pypdf PdfWriter) for
        the forms written to path. Returns how many."""
        from pypdf import PdfReader
        from pypdf.generic import (ArrayObject, FloatObject, NameObject, NumberObject,
                                   StreamObject)
        if not self.order:
            return 0
        forms = PdfReader(path)
        pt = PAGE * 72.0
        done = set()
        shared = {}             # (every form's resources alike, as Qt writes them: one object)
        for page in writer.pages:
            res = page.get("/Resources")
            xo = res.get_object().get("/XObject") if res is not None else None
            if xo is None:
                continue
            for _name, ref in list(xo.get_object().items()):
                if not hasattr(ref, "idnum") or ref.idnum in done:
                    continue
                img = ref.get_object()
                n = img.get("/Width", 0) - TAG_W
                if img.get("/Subtype") != "/Image" or img.get("/Height") != 1 or \
                        not 0 <= n < len(self.order):
                    continue
                src = forms.pages[n]
                res = src["/Resources"].get_object()
                key = repr(sorted((k, getattr(v, "idnum", repr(v))) for k, v in res.items()))
                if key not in shared:
                    shared[key] = writer._add_object(res.clone(writer))
                form = StreamObject()
                form.set_data(src.get_contents().get_data())
                form.update({
                    NameObject("/Type"): NameObject("/XObject"),
                    NameObject("/Subtype"): NameObject("/Form"),
                    NameObject("/BBox"): ArrayObject([NumberObject(0), NumberObject(0),
                                                      FloatObject(pt), FloatObject(pt)]),
                    # (the form's page onto the picture's unit square, upside down as the
                    # picture's rows go: Qt places a picture's first row at its box's y0)
                    NameObject("/Matrix"): ArrayObject([
                        FloatObject(1.0 / pt), NumberObject(0), NumberObject(0),
                        FloatObject(-1.0 / pt), NumberObject(0), NumberObject(1)]),
                    NameObject("/Resources"): shared[key],
                })
                writer._replace_object(ref, form.flate_encode())
                done.add(ref.idnum)
        return len(done)
