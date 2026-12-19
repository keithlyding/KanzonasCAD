"""AutoCAD-style commands: each is a small state machine the view feeds with picked points,
typed values and Enter. Commands talk to the view only through its context methods (prompt,
selection, pick, edit), so the self-test can drive them without a mouse.

Typed input (see parse_point): "3,4" absolute, "@1,0" relative to the last point, "@2<45"
relative polar, a plain number = that distance toward the cursor (direct distance entry).
"""

import math
import re

from . import geometry as G
from . import details
from . import model as M
from .wires import doubles_back, straighten
from .trim import trim as trim_entity

_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_RE_ABS = re.compile(r"^\s*(%s)\s*,\s*(%s)\s*$" % (_NUM, _NUM))
_RE_REL = re.compile(r"^\s*@\s*(%s)\s*,\s*(%s)\s*$" % (_NUM, _NUM))
_RE_POLAR = re.compile(r"^\s*(@?)\s*(%s)\s*<\s*(%s)\s*$" % (_NUM, _NUM))
_RE_NUM = re.compile(r"^\s*(%s)\s*$" % _NUM)


_RE_UNIT = re.compile(r"(%s)\s*(mm|cm|in|\")(?![a-z])" % _NUM, re.I)
_PER_INCH = {"mm": 1 / 25.4, "cm": 1 / 2.54, "in": 1.0, '"': 1.0}


def to_inches(text):
    """Numbers written with a unit become inches: "45mm" -> "1.7716...", 2" -> 2."""
    return _RE_UNIT.sub(lambda m: repr(float(m.group(1)) * _PER_INCH[m.group(2).lower()]),
                        text or "")


def parse_number(text):
    m = _RE_NUM.match(to_inches(text))
    return float(m.group(1)) if m else None


def parse_point(text, last=None):
    """A typed point, or None. last: the point "@" is relative to. "#x,y" is x,y itself
    (AutoCAD's absolute mark), where a command takes a plain x,y as a size."""
    t = to_inches(text).strip()
    if t.startswith("#"):
        t = t[1:].strip()
    m = _RE_ABS.match(t)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    base = last or (0.0, 0.0)
    m = _RE_REL.match(t)
    if m:
        return (base[0] + float(m.group(1)), base[1] + float(m.group(2)))
    m = _RE_POLAR.match(t)
    if m:
        origin = base if m.group(1) else (0.0, 0.0)
        return G.polar(origin, float(m.group(2)), float(m.group(3)))
    if t == "@":
        return base
    return None


class Command:
    name = ""
    title = ""
    selects = False         # asks "Select objects" first when nothing is selected
    repeatable = True

    def __init__(self, ctx):
        self.ctx = ctx
        self.base = None    # rubber-band / ortho origin
        self.last = None    # the point "@" is relative to
        self.picking = False    # clicks pick objects (Trim) instead of points

    # ---- life ----------------------------------------------------------------------------
    def start(self):
        if self.selects and not self.ctx.selection():
            self.phase = "select"
            self.ctx.prompt("Select objects (Enter when done)")
            return
        self.phase = None
        self.begin()

    def begin(self):
        pass

    def finish(self):
        self.ctx.done(self)

    # ---- input ---------------------------------------------------------------------------
    def selecting(self):
        return getattr(self, "phase", None) == "select"

    def point(self, p):
        pass

    def text(self, s):
        """Typed input that isn't a point. True when used."""
        return False

    def number(self, v):
        """A typed plain number. True when used (otherwise it is a direct distance)."""
        return False

    def enter(self):
        if self.selecting():
            if self.ctx.selection():
                self.phase = None
                self.begin()
            else:
                self.finish()
            return
        self.finish()

    def cancel(self):
        self.finish()

    def preview(self, p):
        """Entities drawn while the cursor is at p."""
        return []

    def drawn(self):
        """The pieces drawn so far that aren't on the sheet yet (a polygon's sides): snaps
        reach them as they reach the drawing."""
        return []

    def pick(self, p):
        """An object picked at p while self.picking."""

    def select_click(self, p):
        """A click at p while selecting objects, before it selects: True when the command took
        it (Scoot: a wire's gauge label, which can't be selected)."""
        return False

    def select_marks(self):
        """Entities drawn as a rubber band while selecting: what select_click took."""
        return []


def _cleanup_on(ctx):
    """Wires cleaned up as they're drawn (Project properties, Schematic)?"""
    return bool(ctx.project.settings.get("wire_cleanup", True))


def _selected(ctx):
    sheet = ctx.sheet()
    return [sheet.entities[i] for i in ctx.selection() if i in sheet.entities]


# ============================================================================================
# Draw
# ============================================================================================
class LineCmd(Command):
    name, title = "LINE", "Line"

    def begin(self):
        self.points = []
        self.made = []          # ids, for Undo inside the command
        self.ctx.prompt("Specify first point")

    def _prompt(self):
        opts = [("Undo", "U")]
        if len(self.points) >= 3:
            opts.insert(0, ("Close", "C"))
        self.ctx.prompt("Specify next point (Enter to finish)", opts)

    def point(self, p):
        if self.points:
            a = self.points[-1]
            if G.dist(a, p) < 1e-9:
                return
            with self.ctx.edit("Line") as ed:
                e = ed.add(self.ctx.sheet(), M.Line(a, p, layer=self.ctx.layer()))
            self.made.append(e.id)
        self.points.append(p)
        self.base = self.last = p
        self._prompt()

    def text(self, s):
        k = s.strip().upper()
        if k == "C" and len(self.points) >= 3:
            self.point(self.points[0])
            self.finish()
            return True
        if k == "U" and self.points:
            if self.made:
                eid = self.made.pop()
                with self.ctx.edit("Undo line") as ed:
                    ed.remove(self.ctx.sheet(), eid)
            self.points.pop()
            self.base = self.last = self.points[-1] if self.points else None
            if self.points:
                self._prompt()
            else:
                self.ctx.prompt("Specify first point")
            return True
        return False

    def preview(self, p):
        if self.points:
            return [M.Line(self.points[-1], p)]
        return []


class PolylineCmd(Command):
    name, title = "PLINE", "Polyline"

    def begin(self):
        self.points = []
        self.ctx.prompt("Specify start point")

    def point(self, p):
        if self.points and G.dist(self.points[-1], p) < 1e-9:
            return
        self.points.append(p)
        self.base = self.last = p
        opts = [("Undo", "U")] + ([("Close", "C")] if len(self.points) >= 3 else [])
        self.ctx.prompt("Specify next point (Enter to finish)", opts)

    def _make(self, closed):
        if len(self.points) >= 2:
            with self.ctx.edit("Polyline") as ed:
                ed.add(self.ctx.sheet(), M.Polyline(self.points, closed, layer=self.ctx.layer()))
        self.finish()

    def text(self, s):
        k = s.strip().upper()
        if k == "C" and len(self.points) >= 3:
            self._make(True)
            return True
        if k == "U" and self.points:
            self.points.pop()
            self.base = self.last = self.points[-1] if self.points else None
            return True
        return False

    def enter(self):
        self._make(False)

    def cancel(self):
        self._make(False)           # keeps what is drawn so far, as AutoCAD's PLINE

    def preview(self, p):
        if self.points:
            return [M.Polyline(self.points + [p], False)]
        return []

    def drawn(self):
        return _sides(self.points, self.ctx.layer())


def _sides(points, layer):
    """Lines between a run of corners clicked so far (Command.drawn)."""
    return [M.Line(a, b, layer=layer) for a, b in zip(points, points[1:])
            if G.dist(a, b) > 1e-9]


def size_typed(cmd, text):
    """A plain "x,y" typed for a box's second corner is its size from the first corner (as
    AutoCAD's dynamic input takes it; the owner: "I'm trying to make a rectangle that is
    0.19x0.15" and it's coming out as 8.76x3.76"": typed as a size, it was taken as the corner
    0.19,0.15 of the sheet). "#x,y" is that point itself; "@x,y" as always. A size typed
    without a sign goes the way the cursor is from the first corner (the owner, 0.18.2: "I set
    it to 72,72. It built the rectangle to the right dimensions but in a different direction
    than my mouse was moving"); a sign typed (-72, +72) says which way. The point, or None
    when it isn't a plain x,y."""
    t = to_inches(text).strip()
    m = _RE_ABS.match(t)
    if m is None or cmd.last is None:
        return None
    a = cmd.last
    cur = cmd.ctx.cursor_point() if hasattr(cmd.ctx, "cursor_point") else None
    out = []
    for k, raw in ((0, m.group(1)), (1, m.group(2))):
        v = float(raw)
        if raw.strip()[:1] not in "+-" and cur is not None and cur[k] < a[k] - 1e-9:
            v = -v                      # (toward the cursor)
        out.append(a[k] + v)
    return tuple(out)


class RectangleCmd(Command):
    """RECTANG: two corners; after the first, a typed width,height is its size (#x,y: a
    point), and D asks its length and width, then a click says which way it goes."""
    name, title = "RECTANG", "Rectangle"

    def begin(self):
        self.first = None
        self.dims = None                # (D: [length, width] typed so far)
        self.ctx.prompt("Specify first corner")

    @staticmethod
    def _rect(a, b):
        return M.Polyline([a, (b[0], a[1]), b, (a[0], b[1])], True)

    def _corner(self, p):
        """The other corner for the cursor at p: with both sizes typed (D), that size,
        toward p."""
        if self.dims is not None and len(self.dims) == 2:
            a = self.first
            return (a[0] + self.dims[0] * (1 if p[0] >= a[0] else -1),
                    a[1] + self.dims[1] * (1 if p[1] >= a[1] else -1))
        return p

    def text(self, s):
        if self.first is None:
            return False
        k = s.strip().upper()
        if k == "D":
            self.dims = []
            self.ctx.prompt("Specify length (across)")
            return True
        if self.dims is None:
            q = size_typed(self, s)
            if q is not None:
                self.point(q)
                return True
        return False

    def number(self, v):
        if self.dims is None or len(self.dims) >= 2 or v <= 0:
            return False
        self.dims.append(v)
        self.ctx.prompt("Specify width (up and down)" if len(self.dims) == 1 else
                        "Click on the side it goes (or Enter: up and right)")
        return True

    def enter(self):
        if self.dims is not None and len(self.dims) == 2:
            self.point((self.first[0] + 1.0, self.first[1] + 1.0))
            return
        Command.enter(self)

    def point(self, p):
        if self.first is None:
            self.first = self.last = p
            self.ctx.prompt("Specify other corner (or width,height; D for dimensions)",
                            [("Dimensions", "D")])
            return
        if self.dims is not None and len(self.dims) < 2:
            return                      # (waiting for the length and width)
        p = self._corner(p)
        if abs(p[0] - self.first[0]) < 1e-9 or abs(p[1] - self.first[1]) < 1e-9:
            return
        r = self._rect(self.first, p)
        r.layer = self.ctx.layer()
        with self.ctx.edit("Rectangle") as ed:
            ed.add(self.ctx.sheet(), r)
        self.ctx.message("Rectangle %s x %s" % (_fmt(abs(p[0] - self.first[0])),
                                                _fmt(abs(p[1] - self.first[1]))))
        self.finish()

    def preview(self, p):
        if not self.first or (self.dims is not None and len(self.dims) < 2):
            return []
        return [self._rect(self.first, self._corner(p))]


class CircleCmd(Command):
    """CIRCLE: center, then radius (D for a diameter). At the first prompt 3P, 2P and TTR
    switch to those ways, as AutoCAD's CIRCLE does."""
    name, title = "CIRCLE", "Circle"
    diameter_first = False

    def begin(self):
        self.center = None
        self.diameter = self.diameter_first
        self.ctx.prompt("Specify center point", [("3P", "3P"), ("2P", "2P"),
                                                 ("Tan, tan, radius", "TTR")])

    def _make(self, center, r):
        if r <= 1e-9:
            return
        with self.ctx.edit("Circle") as ed:
            ed.add(self.ctx.sheet(), M.Circle(center, r, layer=self.ctx.layer()))
        self.finish()

    def point(self, p):
        if self.center is None:
            self.center = self.base = self.last = p
            if self.diameter:
                self.ctx.prompt("Specify diameter (point or number)", [("Radius", "R")])
            else:
                self.ctx.prompt("Specify radius (point or number)", [("Diameter", "D")])
            return
        d = G.dist(self.center, p)
        self._make(self.center, d / 2 if self.diameter else d)

    def number(self, v):
        if self.center is None:
            return False
        self._make(self.center, v / 2 if self.diameter else v)
        return True

    def text(self, s):
        k = s.strip().upper()
        if self.center is None:
            other = {"3P": Circle3PCmd, "2P": Circle2PCmd, "TTR": CircleTTRCmd,
                     "T": CircleTTRCmd}.get(k)
            if other is not None:
                self.ctx.switch_to(other)
                return True
            return False
        if k in ("D", "R"):
            self.diameter = k == "D"
            self.ctx.prompt("Specify diameter" if self.diameter else "Specify radius")
            return True
        return False

    def preview(self, p):
        if self.center is None:
            return []
        d = G.dist(self.center, p)
        return [M.Circle(self.center, d / 2 if self.diameter else d), M.Line(self.center, p)]


class CircleDiameterCmd(CircleCmd):
    name, title = "CIRCLE", "Circle (center, diameter)"
    diameter_first = True


class Circle2PCmd(Command):
    """2-Point: the two ends of a diameter."""
    name, title = "CIRCLE", "Circle (2-point)"

    def begin(self):
        self.first = None
        self.ctx.prompt("Specify first end point of circle's diameter")

    def point(self, p):
        if self.first is None:
            self.first = self.base = self.last = p
            self.ctx.prompt("Specify second end point of circle's diameter")
            return
        if G.dist(self.first, p) < 1e-9:
            return
        c = ((self.first[0] + p[0]) / 2, (self.first[1] + p[1]) / 2)
        with self.ctx.edit("Circle") as ed:
            ed.add(self.ctx.sheet(), M.Circle(c, G.dist(self.first, p) / 2,
                                              layer=self.ctx.layer()))
        self.finish()

    def preview(self, p):
        if self.first is None or G.dist(self.first, p) < 1e-9:
            return []
        c = ((self.first[0] + p[0]) / 2, (self.first[1] + p[1]) / 2)
        return [M.Circle(c, G.dist(self.first, p) / 2), M.Line(self.first, p)]


class Circle3PCmd(Command):
    """3-Point: three points on the circle."""
    name, title = "CIRCLE", "Circle (3-point)"

    def begin(self):
        self.points = []
        self.ctx.prompt("Specify first point on circle")

    def point(self, p):
        self.points.append(p)
        self.base = self.last = p
        if len(self.points) == 1:
            self.ctx.prompt("Specify second point on circle")
        elif len(self.points) == 2:
            self.ctx.prompt("Specify third point on circle")
        else:
            r = G.circle_from_3_points(*self.points)
            if r is None:
                self.points.pop()
                self.ctx.message("The three points are in line: pick another.")
                return
            with self.ctx.edit("Circle") as ed:
                ed.add(self.ctx.sheet(), M.Circle(r[0], r[1], layer=self.ctx.layer()))
            self.finish()

    def preview(self, p):
        if len(self.points) == 2:
            r = G.circle_from_3_points(self.points[0], self.points[1], p)
            if r:
                return [M.Circle(r[0], r[1])]
        if self.points:
            return [M.Line(self.points[-1], p)]
        return []


def _tangent_shape(ent):
    """A line, circle or arc as the shape a tangent circle can touch, or None."""
    if isinstance(ent, M.Line):
        return ("line", ent.p1, ent.p2)
    if isinstance(ent, (M.Circle, M.Arc)):
        return ("circle", ent.center, ent.radius)
    if isinstance(ent, M.Polyline):
        return None
    return None


class CircleTTRCmd(Command):
    """Tan, tan, radius: pick two lines, circles or arcs near where the circle should touch
    them, then its radius. Of the circles that fit, the one touching nearest the picks."""
    name, title = "CIRCLE", "Circle (tan, tan, radius)"

    def begin(self):
        self.picks = []
        self.picking = True
        self.ctx.prompt("Specify point on object for first tangent of circle")

    def pick(self, p):
        ent = self.ctx.pick_entity(p)
        if ent is None:
            return
        if isinstance(ent, M.Polyline):
            # the segment of a polyline nearest the pick
            seg = min(ent.segments(), key=lambda s: G.dist_to_segment(p, *s))
            shape = ("line", seg[0], seg[1])
        else:
            shape = _tangent_shape(ent)
        if shape is None:
            self.ctx.message("Pick a line, polyline, circle or arc.")
            return
        self.picks.append((shape, p))
        if len(self.picks) == 1:
            self.ctx.prompt("Specify point on object for second tangent of circle")
        else:
            self.picking = False
            self.ctx.prompt("Specify radius of circle <%s>" % _fmt(
                getattr(self.ctx, "_last_ttr", 0.25)))

    def number(self, v):
        if len(self.picks) < 2 or v <= 0:
            return False
        return self._make(v)

    def point(self, p):
        # a picked radius: from the last point picked to this one
        if len(self.picks) == 2:
            self._make(G.dist(self.picks[1][1], p))

    def enter(self):
        if len(self.picks) == 2:
            self._make(getattr(self.ctx, "_last_ttr", 0.25))
        else:
            self.finish()

    def _make(self, r):
        (a, pa), (b, pb) = self.picks
        cands = G.tangent_circles(a, b, r)
        if not cands:
            self.ctx.message("Circle does not exist: no circle of that radius touches both.")
            return True
        best = min(cands, key=lambda c: G.dist(G.tangent_point(a, c), pa)
                   + G.dist(G.tangent_point(b, c), pb))
        self.ctx._last_ttr = r
        with self.ctx.edit("Circle") as ed:
            ed.add(self.ctx.sheet(), M.Circle(best, r, layer=self.ctx.layer()))
        self.finish()
        return True


class ArcCmd(Command):
    name, title = "ARC", "Arc"

    def begin(self):
        self.points = []
        self.ctx.prompt("Specify start point of arc")

    def point(self, p):
        self.points.append(p)
        self.base = self.last = p
        if len(self.points) == 1:
            self.ctx.prompt("Specify second point of arc")
        elif len(self.points) == 2:
            self.ctx.prompt("Specify end point of arc")
        else:
            r = G.arc_from_3_points(*self.points)
            if r is None:
                self.points.pop()
                self.ctx.message("The three points are in line: pick another end point.")
                return
            c, rad, s, e = r
            with self.ctx.edit("Arc") as ed:
                ed.add(self.ctx.sheet(), M.Arc(c, rad, s, e, layer=self.ctx.layer()))
            self.finish()

    def preview(self, p):
        if len(self.points) == 1:
            return [M.Line(self.points[0], p)]
        if len(self.points) == 2:
            r = G.arc_from_3_points(self.points[0], self.points[1], p)
            if r:
                return [M.Arc(*r)]
            return [M.Line(self.points[0], p)]
        return []


class TextCmd(Command):
    """TEXT: click where the text goes, type it, Enter (each Enter starts the next line below;
    an empty line ends). Its height (H), rotation (R) and justification (J) are typed before
    the click, never taken from clicks: a stray click can't make text inches high (AutoCAD's
    TEXT takes the second click as the height, a trap this avoids)."""
    name, title = "TEXT", "Text"

    JUSTIFY_PROMPT = "Justification: L, C, R (on the baseline); TL, TC, TR (top); ML, MC, MR " \
                     "(middle); BL, BC, BR (bottom)"
    MAX_PAPER = 1.0                 # a remembered height over this (paper inches) is a mistake

    def begin(self):
        self.pos = None
        self.angle = 0.0
        # a height left absurd (from an older version's click) goes back to 1/8 inch
        k = self.ctx.sheet().k()
        if self.ctx.text_height() / k > self.MAX_PAPER:
            self.ctx.set_text_height(0.125 * k)
            self.ctx.message("Text height was over %g inch on paper: set back to 1/8 inch "
                             "(type H to change it)" % self.MAX_PAPER)
        self._start_prompt()

    def _start_prompt(self):
        self.step = "pos"
        code = M.justify_code(*self.ctx.text_justify)
        self.ctx.prompt("Specify %s point of text (height %s, rotation %s, justification %s)" % (
            "start" if code in ("L", "BL") else "insertion",
            _fmt(self.ctx.text_height() / self.ctx.sheet().k()), _fmt(self.angle), code),
            [("Height", "H"), ("Rotation", "R"), ("Justify", "J")])

    def point(self, p):
        if self.step != "pos":
            return                      # (height, rotation: typed; a click changes nothing)
        self.pos = self.base = self.last = p
        self.step = "text"
        self.ctx.prompt("Enter text (Enter on an empty line ends)", typing=True)

    def number(self, v):
        if self.step == "height":
            if v <= 0:
                return False
            self.ctx.set_text_height(v * self.ctx.sheet().k())     # (typed: paper inches)
            self._start_prompt()
            return True
        if self.step == "angle":
            self.angle = v
            self._start_prompt()
            return True
        return False

    def wants_raw_text(self):
        return self.step == "text"

    def text(self, s):
        k = s.strip().upper()
        if self.step == "pos" and k in ("J", "H", "R"):
            if k == "J":
                self.step = "justify"
                self.ctx.prompt(self.JUSTIFY_PROMPT,
                                [(code, code) for code in ("TL", "TC", "TR", "ML", "MC", "MR",
                                                           "BL", "BC", "BR", "L", "C", "R")])
            elif k == "H":
                self.step = "height"
                self.ctx.prompt("Text height, in inches on paper <%s>" % _fmt(
                    self.ctx.text_height() / self.ctx.sheet().k()))
            else:
                self.step = "angle"
                self.ctx.prompt("Rotation angle, degrees <%s>" % _fmt(self.angle))
            return True
        if self.step == "justify":
            if k in M.JUSTIFY:
                self.ctx.text_justify = M.JUSTIFY[k]
                self._start_prompt()
                return True
            return False
        if self.step != "text":
            return False
        if not s:
            self.finish()
            return True
        align, valign = self.ctx.text_justify
        t = M.Text(self.pos, s, self.ctx.text_height(), self.angle, align, valign,
                   layer=self.ctx.layer())
        with self.ctx.edit("Text") as ed:
            ed.add(self.ctx.sheet(), t)
        # the next line goes below, as AutoCAD's TEXT does
        self.pos = G.polar(self.pos, self.ctx.text_height() * 1.6667, self.angle - 90)
        self.ctx.prompt("Enter text (Enter on an empty line ends)", typing=True)
        return True

    def enter(self):
        if self.step in ("height", "angle", "justify"):
            self._start_prompt()                # (Enter keeps what it was)
        else:
            self.finish()

    def preview(self, p):
        if self.step == "pos":
            return [M.Text(p, "Text", self.ctx.text_height(), self.angle,
                           *self.ctx.text_justify)]
        return []


# ============================================================================================
# Modify
# ============================================================================================
class _TwoPoint(Command):
    """Select objects, a base point, then a second point (Move, Copy) or value."""
    selects = True
    verb = ""
    copies = False                      # (Copy: the objects stay, neighbors on a rail)

    def begin(self):
        self.ents = _selected(self.ctx)
        self.from_pt = None
        self.ctx.prompt("Specify base point")

    def point(self, p):
        if self.from_pt is None:
            self.from_pt = self.base = self.last = p
            self.second_prompt()
            return
        self.apply(p)

    def second_prompt(self):
        self.ctx.prompt("Specify second point")

    def finish(self):
        # (the objects edited are let go once the command ends, as AutoCAD does: Copy first,
        # the owner, Dec 12 2026, "after copying, the object being copied needs to get
        # unselected automatically"; then Move, Rotate, Scale and Mirror, asked the same day
        # whether they should too: "Yes, all of them")
        super().finish()
        self.ctx.set_selection(set())

    def delta(self, p):
        """How far the objects go for the second point p: a footprint coming over a DIN rail
        locks onto it (CadView.rail_magnet; the same for the preview and the click)."""
        dx, dy = p[0] - self.from_pt[0], p[1] - self.from_pt[1]
        mag = getattr(self.ctx, "rail_magnet", None)
        return mag(self.ents, dx, dy, self.copies) if mag is not None else (dx, dy)

    def preview(self, p):
        if self.from_pt is None:
            return []
        return self.result(p) + [M.Line(self.from_pt, p)]


def _cut_under(ctx, ed, sheet, placed, skip=()):
    """Symbols copied, pasted or moved onto a wire cut it between their pins and land on both
    sides, as one inserted there does (the owner, 0.19.10: "I just copied this cb902 into this
    location from the line above and it didn't automatically break the wires and reattach on
    both terminations")."""
    from .wires import break_under
    names = []
    for e in placed:
        if isinstance(e, M.Insert) and e.defn is not None and e.defn.kind == "symbol" and \
                break_under(ed, sheet, e, skip):
            names.append(e.attrs.get("TAG") or e.block_name)
    if names:
        ctx.message("Wire cut to fit %s" % ", ".join(names))


def own_wires(sheet, ents):
    """Ids of the moved objects and of the wires on their pins (which follow them)."""
    own = {e.id for e in ents}
    for e in ents:
        if isinstance(e, M.Insert):
            for _n, q in e.pin_points():
                own.update(w.id for w in sheet.query_point(q, 1e-6)
                           if isinstance(w, M.Wire) and w.touches(q, 1e-6))
    return own


def detach_moved(ctx, ed, sheet, olds, moved, own):
    """Symbols moved (alone, their wires not moved with them) onto another wire leave their
    old wires joined back up behind them; elsewhere their wires follow them as before (the
    owner's choice, Dec 11 2026). olds: {id: the symbol before the move}. Call once the moved
    copies are written and before the wires are cut under them."""
    from .wires import detach, lands_on
    names, joined = [], 0
    for e in moved:
        old = olds.get(e.id)
        if not isinstance(e, M.Insert) or not isinstance(old, M.Insert) or \
                e.defn is None or e.defn.kind != "symbol" or not lands_on(sheet, e, own):
            continue
        joined += detach(ed, sheet, old)
        names.append(e.attrs.get("TAG") or e.block_name)
    if names:
        ctx.message("%s moved off its wire%s" % (
            ", ".join(names), "; %d wire(s) joined back up" % joined if joined else ""))


class MoveCmd(_TwoPoint):
    name, title = "MOVE", "Move"

    def shift(self, p):
        """(objects, dx, dy): the preview is the objects shifted (the view draws them once
        and slides the drawing, instead of rebuilding big blocks on every mouse move)."""
        if self.from_pt is None:
            return None
        dx, dy = self.delta(p)
        return self.ents, dx, dy

    def result(self, p):
        dx, dy = self.delta(p)
        return [e.moved(dx, dy) for e in self.ents]

    def apply(self, p):
        sheet = self.ctx.sheet()
        # (the moved symbols' own wires, and those moved with them, follow them: never cut;
        # a coil moved along its own wire took it for one it was dropped on, test_wires)
        own = own_wires(sheet, self.ents)
        from .wires import moved_ends, pull_on
        moved = self.result(p)
        olds = {e.id: sheet.entities.get(e.id) for e in moved if isinstance(e, M.Wire)}
        was = pins_met(sheet, olds)
        try:
            with self.ctx.edit("Move") as ed:
                ends = moved_ends(sheet, moved)
                before = {e.id: e for e in self.ents}
                for e in moved:
                    ed.change(sheet, e)
                detach_moved(self.ctx, ed, sheet, before, moved, own)
                _cut_under(self.ctx, ed, sheet, moved, own)
                # (a wire end it leaves a hair from a pin or another wire is put on it, as
                # Stretch does: the long battery, seed 5052)
                pull_on(ed, sheet, ends)
                hit = _pins_crossed(sheet, olds, was)
                if hit:
                    raise _CrossesPin(hit[0])
        except _CrossesPin as why:
            say_crossed(self.ctx, why.args[0], "move it less far, or to one side of the pin")
        self.finish()


class CopyCmd(_TwoPoint):
    name, title = "COPY", "Copy"
    copies = True
    shift = MoveCmd.shift

    def second_prompt(self):
        self.ctx.prompt("Specify second point (Enter to finish)")

    def result(self, p):
        dx, dy = self.delta(p)
        out = []
        for e in self.ents:
            c = e.moved(dx, dy)
            c.id = None
            out.append(c)
        return out

    def apply(self, p):
        from .tags import retag_copies
        from .wires import pull_on
        sheet = self.ctx.sheet()
        from . import udts
        found = udts.copied(sheet, [e.id for e in self.ents])
        try:
            with self.ctx.edit("Copy") as ed:
                made = [ed.add(sheet, e) for e in retag_copies(self.ctx.project, sheet,
                                                               self.result(p))]
                _cut_under(self.ctx, ed, sheet, made)
                # (a copied wire's end left a hair from a pin or another wire is put on it, as
                # Stretch does: the long battery, seed 5052, 0.0037" from a wire)
                pull_on(ed, sheet, [(e.id, i) for e in made if isinstance(e, M.Wire)
                                    for i in (0, -1)])
                hit = copies_cross(sheet, made)
                if hit:
                    raise _CrossesPin(hit)
                hit = copies_along(sheet, made, ed)
                if hit:
                    raise _LiesAlong(hit)
                # (a placed UDT copied whole: a placed UDT of its own, 0.30)
                udts.adopt_copies(ed, self.ctx.project, sheet, found,
                                  {e.id: c for e, c in zip(self.ents, made)})
        except _CrossesPin as why:
            say_crossed(self.ctx, why.args[0], "place the copy elsewhere", "Copied")
            return
        except _LiesAlong as why:
            say_along(self.ctx, why.args[0], "place the copy elsewhere")
            return
        self.last = p


class RotateCmd(_TwoPoint):
    name, title = "ROTATE", "Rotate"

    def second_prompt(self):
        self.ctx.prompt("Specify rotation angle (point or degrees)")

    def result(self, p, angle=None):
        if angle is None:
            angle = G.angle_of(self.from_pt, p)
        return [e.rotated(self.from_pt, angle) for e in self.ents]

    def number(self, v):
        if self.from_pt is None:
            return False
        self._do(self.result(None, v))
        return True

    def apply(self, p):
        if G.dist(p, self.from_pt) < 1e-9:
            return
        self._do(self.result(p))

    def _do(self, ents):
        sheet = self.ctx.sheet()
        with self.ctx.edit("Rotate") as ed:
            for e in ents:
                ed.change(sheet, e)
        self.finish()


class ScaleCmd(_TwoPoint):
    """Scale by a factor, or by Reference (AutoCAD's SCALE R): pick or type a length on the
    drawing as it is, then the length it should be (inches, or with mm: 45mm). This is how a
    manufacturer's drawing is brought to its real size."""
    name, title = "SCALE", "Scale"

    def begin(self):
        _TwoPoint.begin(self)
        self.step = None            # None (factor) | ref1 | ref2 | new
        if self.ctx.sheet().kind == "panel":
            # footprints are real size: scaling one by hand would make it a different part
            locked = [e for e in self.ents if isinstance(e, M.Insert) and e.defn is not None
                      and e.defn.kind == "footprint"]
            if locked:
                self.ents = [e for e in self.ents if e not in locked]
                self.ctx.message("%d footprint(s) left out: footprints are real size on a "
                                 "panel sheet and aren't scaled (the sheet's scale sets how "
                                 "big it prints)" % len(locked))
                if not self.ents:
                    self.finish()

    def second_prompt(self):
        self.step = None
        self.ctx.prompt("Specify scale factor (number, or a point: its distance in inches)",
                        [("Reference", "R")])

    def result(self, p, factor=None):
        if factor is None:
            if self.step == "new":
                factor = G.dist(self.from_pt, p) / self.ref
            else:
                factor = G.dist(self.from_pt, p)
        if factor <= 1e-9:
            return list(self.ents)
        return [e.scaled(self.from_pt, factor) for e in self.ents]

    def text(self, s):
        if self.from_pt is not None and self.step is None and s.strip().upper() == "R":
            self.step = "ref1"
            self.ctx.prompt("Specify reference length: pick its first point, or type the "
                            "length as drawn")
            return True
        return False

    def number(self, v):
        if self.from_pt is None or v <= 0:
            return False
        if self.step == "ref1":
            self._ref(v)
            return True
        if self.step == "ref2":
            return False
        if self.step == "new":
            self._do(self.result(None, v / self.ref))
            return True
        self._do(self.result(None, v))
        return True

    def _ref(self, length):
        if length <= 1e-12:
            self.ctx.message("The reference length can't be zero.")
            return
        self.ref = length
        self.step = "new"
        self.base = self.last = self.from_pt
        self.ctx.prompt("Specify new length (inches, or 45mm; or pick a point: its distance "
                        "from the base point)")

    def point(self, p):
        if self.step == "ref1":
            self.ref_a = self.base = self.last = p
            self.step = "ref2"
            self.ctx.prompt("Specify second point of the reference length")
            return
        if self.step == "ref2":
            self._ref(G.dist(self.ref_a, p))
            return
        _TwoPoint.point(self, p)

    def preview(self, p):
        if self.step in ("ref1", "ref2"):
            return [M.Line(self.ref_a, p)] if self.step == "ref2" else []
        return _TwoPoint.preview(self, p)

    def apply(self, p):
        if G.dist(p, self.from_pt) < 1e-9:
            return
        self._do(self.result(p))

    def _do(self, ents):
        sheet = self.ctx.sheet()
        with self.ctx.edit("Scale") as ed:
            for e in ents:
                ed.change(sheet, e)
        self.finish()


class MirrorCmd(_TwoPoint):
    name, title = "MIRROR", "Mirror"

    def begin(self):
        self.ents = _selected(self.ctx)
        self.from_pt = None
        self.to_pt = None
        self.ctx.prompt("Specify first point of mirror line")

    def second_prompt(self):
        self.ctx.prompt("Specify second point of mirror line")

    def result(self, p):
        if G.dist(p, self.from_pt) < 1e-9:
            return []
        out = []
        for e in self.ents:
            c = e.mirrored(self.from_pt, p)
            out.append(c)
        return out

    def apply(self, p):
        if G.dist(p, self.from_pt) < 1e-9:
            return
        self.to_pt = p
        self.ctx.prompt("Erase source objects?", [("Yes", "Y"), ("No", "N")])

    def point(self, p):
        if self.to_pt is not None:
            return
        _TwoPoint.point(self, p)

    def _do(self, erase):
        sheet = self.ctx.sheet()
        with self.ctx.edit("Mirror") as ed:
            from .tags import retag_copies
            mirrored = self.result(self.to_pt)
            if not erase:
                for e in retag_copies(self.ctx.project, sheet, mirrored):
                    ed.add(sheet, e)
            else:
                for e in mirrored:
                    ed.change(sheet, e)
        self.finish()

    def text(self, s):
        if self.to_pt is None:
            return False
        k = s.strip().upper()[:1]
        if k in ("Y", "N"):
            self._do(k == "Y")
            return True
        return False

    def enter(self):
        if self.to_pt is not None:
            self._do(False)
        else:
            _TwoPoint.enter(self)

    def preview(self, p):
        if self.from_pt is None:
            return []
        if self.to_pt is not None:
            # (asked whether to erase the originals: the mirrored objects shown where they'll
            # be meanwhile; the owner, 0.16: they didn't show until the question was answered)
            return self.result(self.to_pt) + [M.Line(self.from_pt, self.to_pt)]
        return self.result(p) + [M.Line(self.from_pt, p)]


class EraseCmd(Command):
    name, title = "ERASE", "Erase"
    selects = True

    def begin(self):
        sheet = self.ctx.sheet()
        ids = [i for i in self.ctx.selection() if i in sheet.entities]
        with self.ctx.edit("Erase") as ed:
            for i in ids:
                ed.remove(sheet, i)
        self.ctx.set_selection(set())
        self.ctx.message("Erased %d object(s)" % len(ids))
        self.finish()


TRIM_GAP = ("That cut leaves the wire's two pieces only %s apart: they would look joined and "
            "aren't. Pick a piece between cutting edges farther apart")


def _trim_gap(sheet, ent, pieces):
    """For a wire trimmed into pieces: how far apart two of the new ends would be when that is
    too little to see on paper (under wires.MISS: one wire to the eye, two circuits), else
    None. (A jumper drawn across an overload heater, trimmed between the heater's two arcs,
    whose ends are 0.01" apart; the battery, 0.32, seed 6205.)"""
    from .wires import MISS, TOL
    if not isinstance(ent, M.Wire):
        return None
    old = [tuple(ent.points[0]), tuple(ent.points[-1])]
    ends = []
    for k, w in enumerate(pieces):
        if isinstance(w, M.Wire):
            for q in (w.points[0], w.points[-1]):
                if all(G.dist(q, o) > TOL for o in old):
                    ends.append((k, tuple(q)))
    hi = MISS * sheet.k()
    best = None
    for i in range(len(ends)):
        for j in range(i + 1, len(ends)):
            if ends[i][0] != ends[j][0]:
                d = G.dist(ends[i][1], ends[j][1])
                if TOL < d < hi and (best is None or d < best):
                    best = d
    return best


class TrimCmd(Command):
    name, title = "TRIM", "Trim"

    def begin(self):
        self.picking = True
        self.ctx.set_selection(set())
        self.ctx.prompt("Select object to trim (Enter to finish)", [("Undo", "U")])
        self.done = 0

    def _cutters(self, ent):
        sheet = self.ctx.sheet()
        return [c for c in sheet.query(ent.bbox()) if c.id != ent.id
                and self.ctx.layer_visible(c.layer)]

    def _short(self, ent):
        """For a wire: its pieces end short of a wire it only crossed (wires.stop_short), so
        they don't join it (the owner, 1 Dec 2026)."""
        if not isinstance(ent, M.Wire):
            return None
        from .wires import stop_short
        sheet = self.ctx.sheet()
        return lambda pts, cum, cuts, s, way: stop_short(sheet, ent, pts, cum, cuts, s, way)

    def hover_parts(self, ent, p):
        """What a click at p on ent would cut away, lit as the cursor goes over it (CadView),
        not the whole object; [] when it can't be trimmed."""
        from .trim import trimmed_away
        return trimmed_away(ent, p, self._cutters(ent), self._short(ent)) or []

    def pick(self, p):
        ent = self.ctx.pick_entity(p)
        if ent is None:
            return
        sheet = self.ctx.sheet()
        cutters = self._cutters(ent)
        res = trim_entity(ent, p, cutters, self._short(ent))
        if res is None:
            self.ctx.message("That object can't be trimmed.")
            return
        gap = _trim_gap(sheet, ent, res)
        if gap is not None:
            self.ctx.message(TRIM_GAP % _fmt(gap))
            return
        with self.ctx.edit("Trim") as ed:
            ed.remove(sheet, ent.id)
            for e in res:
                if ent.group and not e.group:
                    e.group = ent.group     # (its pieces stay in its group, 0.37)
                ed.add(sheet, e)
        self.done += 1

    def text(self, s):
        if s.strip().upper() == "U":
            if self.done:
                self.ctx.undo()
                self.done -= 1
            return True
        return False


class GripCmd(Command):
    """Dragging a grip of a selected object (click it, then click where it goes)."""
    name, title = "GRIP", "Stretch"
    repeatable = False

    def __init__(self, ctx, ent, index, others=()):
        super().__init__(ctx)
        self.ent, self.index = ent, index
        self.base = self.last = ent.grips()[index]
        # (several grips picked with Shift: they all move the same way, the owner, 0.18;
        # [(entity, grip index)] besides this one)
        self.others = [(e, k) for e, k in others if (e.id, k) != (ent.id, index)]

    def begin(self):
        self.ctx.prompt("Specify stretch point")

    def _run(self):
        """A wire's run (the middle grip of segment k), or None."""
        e = self.ent
        if isinstance(e, M.Wire) and self.index >= len(e.points):
            return self.index - len(e.points)
        return None

    def _dragged(self, p):
        """{id: new entity} a drag of the grip to p gives (a wire's run: the wires joined to
        it too)."""
        k = self._run()
        if self.others:
            dx, dy = p[0] - self.base[0], p[1] - self.base[1]
            out = {}
            for e, i in [(self.ent, self.index)] + self.others:
                cur = out.get(e.id, e)
                g = e.grips()[i]
                out[e.id] = cur.with_grip(i, (g[0] + dx, g[1] + dy))
            return out
        if k is None:
            return {self.ent.id: self.ent.with_grip(self.index, p)}
        return _run_drag(self.ctx, self.ent, k, p)

    def point(self, p):
        sheet = self.ctx.sheet()
        got = self._dragged(p)
        if not got and self._run() is not None:
            _run_drag(self.ctx, self.ent, self._run(), p, say=True)
        if got:
            from .wires import moved_ends, pull_on, run_line
            # (a wire squeezed to nothing by the drag goes: put_changed; the long battery,
            # seed 4771)
            ends = moved_ends(sheet, list(got.values()))
            olds = {i: sheet.entities.get(i) for i in got}
            k = self._run()
            line = None if k is None or self.others else run_line(self.ent, k, p)
            _write_drag(self.ctx, "Stretch", sheet, got, olds, line,
                        lambda ed: pull_on(ed, sheet, ends))
        self.finish()

    def preview(self, p):
        return list(self._dragged(p).values())


def put_changed(ed, sheet, got):
    """Write changed copies; a wire squeezed to nothing (fewer than two points: an end moved
    onto its other end) goes instead, as Clean up wires takes wires of no length (the long
    battery: Scoot, seed 4101; Stretch, seed 3252)."""
    for e in got:
        if isinstance(e, M.Wire) and len(e.points) < 2:
            ed.remove(sheet, e.id)
        else:
            ed.change(sheet, e)


class _CrossesPin(Exception):
    """A grip drag's wires still pass through a pin they didn't touch before: (symbol, pin
    name)."""


def pins_met(sheet, olds):
    """{wire id: the pins it touches now} for the wires in olds ({id: wire}), taken before a
    Move: its symbols move too, so after it a pin a wire already ran through stands
    elsewhere and couldn't be told from one newly crossed (the long battery, seed 32305)."""
    from .wires import _met
    return {eid: _met(sheet, [tuple(q) for q in old.points], eid, inner=False)
            for eid, old in olds.items() if isinstance(old, M.Wire)}


def _pins_crossed(sheet, olds, was=None):
    """[(symbol, pin name)] of the pins the wires a grip drag wrote (olds: {id: the wire
    before}) now pass through, anywhere but their own two ends, that they didn't touch
    before (an end put on a pin lands there). was: pins_met taken before the step, when its
    symbols moved too; otherwise the pins the old wires touch where the symbols are now."""
    from .wires import _met
    out = []
    for eid, old in olds.items():
        new = sheet.entities.get(eid)
        if not isinstance(old, M.Wire) or not isinstance(new, M.Wire):
            continue
        if was is not None:
            before = was.get(eid, set())
        else:
            before = _met(sheet, [tuple(q) for q in old.points], eid, inner=False)
        for key in _met(sheet, [tuple(q) for q in new.points], eid) - before:
            if key[0] == "pin" and key[1] in sheet.entities:
                out.append((sheet.entities[key[1]], key[2]))
    return out


def _write_drag(ctx, name, sheet, got, olds, line, then=None):
    """A grip drag's wires (got: {id: new wire}; olds: {id: the wire before}) written in one
    step called name, each kept clear of the pins it would cross (_drags_clear), then(ed)
    after. A run dragged sideways (line: its new place) whose leg still passes through a pin
    it didn't touch before, no way round found, is refused and the step undone, saying which
    pin, rather than two circuits made one (the sweep, 0.32, seeds 5903 and 5909: runs
    dragged far, a leg left through a terminal's other pin). Its symbols stay, so a pin newly
    on its wires is one a leg passes through. True when written."""
    try:
        with ctx.edit(name) as ed:
            put_changed(ed, sheet, got.values())
            _drags_clear(ed, sheet, olds, line)
            if then is not None:
                then(ed)
            hit = _pins_crossed(sheet, olds) if line is not None else []
            if hit:
                raise _CrossesPin(hit[0])
    except _CrossesPin as why:
        say_crossed(ctx, why.args[0], "drag it less far, or to one side of the pin")
        return False
    return True


def copies_cross(sheet, made):
    """(symbol, pin name) of the first pin a copied or pasted wire (made: what the step
    placed) runs through, anywhere but its own two ends, of a symbol that was there before,
    or None. The Wire command refuses such a wire; a copied one lay along the wire on that
    pin and wired the two together (the battery, seed 8421: a motor lead copied half an inch
    over, across a terminal's pin, numbered a tap of the wire on the terminal's other side)."""
    from .wires import _met
    mine = {e.id for e in made}
    for w in made:
        cur = sheet.entities.get(w.id)
        if not isinstance(cur, M.Wire):
            continue
        for key in sorted(_met(sheet, [tuple(q) for q in cur.points], cur.id), key=str):
            if key[0] == "pin" and key[1] not in mine and key[1] in sheet.entities:
                return sheet.entities[key[1]], key[2]
    return None


def _arrow_wires_back(ed, project, sheet, made):
    """Cut, then Paste (a move): a source arrow put back gives its name back to the wires of
    its destination arrows of that name (the long battery, 0.38, seed 10908: Source arrow 1126
    cut, the wire on its Destination arrow 1126 renumbered 1024 while it was gone; pasted
    back, the two wires one again, numbering kept 1024 and the source followed it): every
    wire of its group, but one with a number typed on it."""
    from .wirenums import ARROWS, group_of
    names = {(e.attrs.get("TAG") or "").strip().upper() for e in made
             if isinstance(e, M.Insert) and e.block == ARROWS[0]}
    names.discard("")
    done = set()
    for name in sorted(names):
        for s in project.sheets:
            for d in list(s.inserts()):
                if d.block != ARROWS[1] or (d.attrs.get("TAG") or "").strip().upper() != name:
                    continue
                for _n, q in d.pin_points():
                    for w in s.query((q[0] - 1e-6, q[1] - 1e-6, q[0] + 1e-6, q[1] + 1e-6)):
                        if not isinstance(w, M.Wire) or not w.touches(q) or \
                                (s.id, w.id) in done:
                            continue
                        got = group_of(project, s, w)
                        for gs, gw in (got[1] if got else [(s, w)]):
                            done.add((gs.id, gw.id))
                            cur = gs.entities.get(gw.id)
                            if isinstance(cur, M.Wire) and not cur.num_lock and \
                                    (cur.num or "").strip().upper() != name:
                                ed.change(gs, cur.copy(num=name))


class _LiesAlong(Exception):
    """A copied or pasted wire lies along another wire: (the copy, the wire it lies on)."""


def copies_along(sheet, made, ed=None):
    """(copied wire, other wire) of the first copied or pasted wire (made: what the step
    placed) lying along a wire that was there before for some length, drawn over it so the
    two look like one, or None (the owner, Dec 10 2026: refused, and said why, as a copy
    through a pin is; the battery, seed 36901, a copied wire 15.5" along another). With ed,
    the step's edit, a wire it added is the copy's too: a piece of a copied wire that a copied
    symbol cut (the sweep, 0.36.10, seed 9810, step 2415: a UDT pasted in place, its terminal
    X1 cut its own run, and the piece was taken for a wire already there)."""
    from .wires import along
    mine = {e.id for e in made}
    if ed is not None:
        mine |= {op[2] for op in ed.ops if op[0] == "ent" and op[1] == sheet.id and
                 op[3] is None}
    # (each of those pieces checked too: a copied terminal cut the copied wire, and the piece
    # lying along a wire there before was a new wire, never looked at; the long battery, 0.38,
    # seed 9933)
    for wid in sorted(mine, key=str):
        cur = sheet.entities.get(wid)
        if not isinstance(cur, M.Wire):
            continue
        for o in along(sheet, [tuple(q) for q in cur.points], cur.id):
            if o.id not in mine:
                return cur, o
    return None


def say_along(ctx, hit, what, done="Copied"):
    """Says why a copy was refused: hit, (the copy, the wire it would lie on)."""
    w, o = hit

    def name(x):
        return "wire %s" % x.num if getattr(x, "num", None) else "a wire"
    ctx.message("%s there, %s would lie on top of %s for part of its length (two wires drawn "
                "as one): %s" % (done, name(w), name(o), what))


def say_crossed(ctx, hit, what, done="Moved"):
    """Says why a move was refused: hit, (symbol, pin name), a pin a moved wire's run would
    pass through and so join to it (the owner, Dec 4 2026: Move refuses that, as grip drags
    do, rather than leave a run lying on a pin); what: what to do instead."""
    e, n = hit
    ctx.message("%s there, the wire would pass through pin %s of %s and join it to the "
                "wire: %s" % (done, n, e.attrs.get("TAG") or e.block, what))


def _drags_clear(ed, sheet, olds, line=None):
    """After a grip drag wrote its wires (olds: {id: the wire before}): a dragged wire that
    now passes through a symbol's pin or another wire's end it didn't touch before takes a way
    clear of them (the owner, Dec 2026, as for a symbol's stretched wires): an end dragged, from
    the end to the rest of the wire (wires.end_drag_clear); a run dragged sideways (line: its
    new place, wires.run_line), its legs (wires.run_legs_clear), the run staying where it was
    put. One wire after another, so each sees the ways the ones before it took. The preview
    stays the plain drag (no search on a mouse move)."""
    from .wires import end_drag_clear, run_legs_clear
    settings = ed.project.settings
    for eid, old in olds.items():
        new = sheet.entities.get(eid)
        if not isinstance(old, M.Wire) or not isinstance(new, M.Wire):
            continue
        got = end_drag_clear(sheet, settings, old, new) if line is None else \
            run_legs_clear(sheet, settings, old, new, line)
        if [tuple(q) for q in got.points] != [tuple(q) for q in new.points]:
            ed.change(sheet, got)


class _Stranded(Exception):
    """A step that would leave a pin without the wire it had: its edit is put back."""


def _wired_pins(sheet, wires, only=None):
    """{(symbol id, pin's place among its pins)} of the pins on these wires (only: of these
    pins, those on any wire now)."""
    out = set()
    if only is not None:
        for sid, j in only:
            e = sheet.entities.get(sid)
            if e is None:
                continue
            q = e.pin_points()[j][1]
            if any(isinstance(w, M.Wire) and w.touches(q) for w in sheet.query(
                    (q[0] - 1e-6, q[1] - 1e-6, q[0] + 1e-6, q[1] + 1e-6))):
                out.add((sid, j))
        return out
    for w in wires:
        for e in sheet.query(w.bbox()):
            if isinstance(e, M.Insert):
                out |= {(e.id, j) for j, (_n, q) in enumerate(e.pin_points()) if w.touches(q)}
    return out


def _stretched_clear(ed, sheet, olds, had=None):
    """After Stretch wrote its wires (olds: {id: the wire before}): a wire whose ends it
    stretched (not moved whole) that now runs through a symbol's pin or another wire's end
    takes a way clear of them instead (wires.stretch_ends, as a symbol's wires dragged by
    Move: the long battery, 0.30.8, seed 202611303, a wire's corner slid up through a fuse's
    pin). The preview stays the plain stretch (no search on a mouse move). had: {wire id:
    what it met} before the step, of what moved with it (Scoot: a pin on its middle whose
    symbol moved is no new pin where it now is)."""
    from .wires import stretch_ends
    for eid, old in olds.items():
        new = sheet.entities.get(eid)
        if old is None or new is None or len(new.points) < 2:
            continue
        ends = {i: tuple(new.points[i]) for i in (0, -1)
                if G.dist(new.points[i], old.points[i]) > 1e-9}
        if not ends:
            continue
        if len(ends) == 2 and len(new.points) == len(old.points):
            # (moved whole: every point alike, not only its two ends, a wire whose middle
            # stayed outside the window has its two ends moved alike too, the long battery,
            # 0.31.3, seed 202611312, step 1439: its corner slid through a PLC module's pin)
            d0 = (ends[0][0] - old.points[0][0], ends[0][1] - old.points[0][1])
            if all(G.dist((v[0] - u[0], v[1] - u[1]), d0) <= 1e-9
                   for u, v in zip(old.points, new.points)):
                continue
        got = stretch_ends(sheet, ed.project.settings, old, ends,
                           skip=(had or {}).get(eid, ()))
        if [tuple(q) for q in got.points] != [tuple(q) for q in new.points] and \
                len(got.points) >= 2:
            ed.change(sheet, got)


def stretched(sheet, rect, dx, dy):
    """STRETCH (as AutoCAD's): what a crossing window rect (x0, y0, x1, y1) moved by dx, dy
    does: an object wholly inside moves; a wire's ends inside move, its next corner sliding
    along so it stays square (Wire.end_moved: a bus's three ends stretched together, the owner,
    0.18); a line's ends and a polyline's corners inside move; a text, circle... whose
    insertion point or center is inside moves; a symbol only wholly inside (wires on its pins
    follow it). Returns
    the changed copies."""
    x0, y0, x1, y1 = rect

    def inside(q):
        return x0 - 1e-9 <= q[0] <= x1 + 1e-9 and y0 - 1e-9 <= q[1] <= y1 + 1e-9

    out = []
    for e in sheet.query(rect):
        bb = e.bbox()
        if inside(bb[:2]) and inside(bb[2:]):
            out.append(e.moved(dx, dy))
            continue
        if isinstance(e, M.Wire):
            w = e
            for i in (0, -1):
                q = w.points[i]
                if inside(e.points[i]) and len(w.points) >= 2:
                    w = w.end_moved(i, (q[0] + dx, q[1] + dy))
            if w is not e:
                out.append(w)
        elif isinstance(e, M.Line):
            p1 = (e.p1[0] + dx, e.p1[1] + dy) if inside(e.p1) else e.p1
            p2 = (e.p2[0] + dx, e.p2[1] + dy) if inside(e.p2) else e.p2
            if (p1, p2) != (e.p1, e.p2):
                out.append(e.copy(p1=list(p1), p2=list(p2)))
        elif isinstance(e, M.Polyline):
            pts = [[q[0] + dx, q[1] + dy] if inside(q) else list(q) for q in e.points]
            if pts != [list(q) for q in e.points]:
                out.append(e.copy(points=pts))
        elif not isinstance(e, M.Insert):
            # (a symbol only wholly inside, above: the owner, Dec 11 2026, "I'm trying to
            # stretch these two wires and it's moving cr1601 with it", a window over the wires'
            # ends reaching a contact's middle)
            anchor = getattr(e, "pos", None) or getattr(e, "center", None)
            if anchor is not None and inside(anchor):
                out.append(e.moved(dx, dy))
    return out


class StretchCmd(Command):
    """STRETCH (S): a crossing window over the ends to move (two corners), then the base point
    and where it goes: what stretched() says, in one step (the owner, 0.18: "Is there a way to
    stretch a bus of wires at the same time, so I don't have to do all three individually?")."""
    name, title = "STRETCH", "Stretch"

    def begin(self):
        self.corner = self.rect = self.base = None
        self.ctx.set_selection(set())
        self.ctx.prompt("Stretch: first corner of the crossing window (around the ends to "
                        "move)")

    def point(self, p):
        if self.corner is None:
            self.corner = p
            self.ctx.prompt("Other corner")
        elif self.rect is None:
            a = self.corner
            self.rect = (min(a[0], p[0]), min(a[1], p[1]), max(a[0], p[0]), max(a[1], p[1]))
            if not self.ctx.sheet().query(self.rect):
                self.ctx.message("Nothing in that window")
                self.corner = self.rect = None
                self.ctx.prompt("Stretch: first corner of the crossing window")
                return
            self.ctx.prompt("Base point")
        elif self.base is None:
            self.base = self.last = p
            self.ctx.prompt("Second point")
        else:
            sheet = self.ctx.sheet()
            got = stretched(sheet, self.rect, p[0] - self.base[0], p[1] - self.base[1])
            if got:
                from .wires import moved_ends, pull_on
                ends = moved_ends(sheet, got)
                olds = {e.id: sheet.entities.get(e.id) for e in got if isinstance(e, M.Wire)}
                with self.ctx.edit(self.title) as ed:
                    put_changed(ed, sheet, got)
                    _stretched_clear(ed, sheet, olds)
                    pull_on(ed, sheet, ends)
            self.finish()

    def preview(self, p):
        if self.corner is not None and self.rect is None:
            a = self.corner
            return [M.Polyline([a, (p[0], a[1]), p, (a[0], p[1])], True)]
        if self.base is not None:
            return stretched(self.ctx.sheet(), self.rect, p[0] - self.base[0],
                             p[1] - self.base[1])
        return []


class PasteCmd(Command):
    name, title = "PASTE", "Paste"
    repeatable = False

    def __init__(self, ctx, ents, base, blocks=None, layers=None, udts=None, moved=False):
        super().__init__(ctx)
        self.ents, self.base_pt = ents, base
        # (what Cut took, pasted the first time: moved, everything as it was, tags, names
        # and numbers, tags.moved_back; the owner, Dec 13 2026: three cables cut and pasted
        # to move them lost their markers' names and no longer joined their other ends)
        self.moved = moved
        self.blocks = blocks or {}
        self.layers = layers or {}          # {name: Layer dict} copied with them
        self.udts = udts or []              # (the placed UDTs copied whole: udts.copied)

    def begin(self):
        self.ctx.prompt("Specify insertion point (Enter: where they were copied from)")

    def enter(self):
        """Enter (or Space, or a right-click) instead of a point: pasted at the coordinates
        they were copied from, on whatever sheet is shown (the owner, 0.26: copied from one
        sheet, pasted on another in the same spot; AutoCAD's PASTEORIG)."""
        self.point(self.base_pt)

    def result(self, p):
        dx, dy = p[0] - self.base_pt[0], p[1] - self.base_pt[1]
        out = []
        for e in self.ents:
            c = e.moved(dx, dy)
            c.id = None
            out.append(c)
        return out

    def point(self, p):
        sheet = self.ctx.sheet()
        ids = set()
        try:
            with self.ctx.edit("Paste") as ed:
                project = self.ctx.project
                # (their layers the project doesn't have, as they were where they were copied:
                # color, line type, wire size...; a layer it has keeps its own, the owner, 0.18.4)
                used = {e.layer for e in self.ents}
                for e in self.ents:
                    if isinstance(e, M.Insert) and e.block in self.blocks:
                        used.update(x.layer for x in self.blocks[e.block].entities)
                for name in sorted(used):
                    if name and name not in project.layers:
                        d = self.layers.get(name)
                        ed.layer(name, None, M.Layer.from_dict(d).to_dict() if d is not None
                                 else M.Layer(name).to_dict())
                names = {}
                for e in self.ents:
                    if isinstance(e, M.Insert) and e.block in self.blocks:
                        # (a footprint pasted where a symbol has its name: kept apart, 0.18)
                        d = self.blocks[e.block]
                        pname = M.project_block_name(project, e.block, d.kind)
                        names[e.block] = pname
                        if pname not in project.blocks:
                            ed.block(M.renamed_block(d, pname))
                from .tags import moved_back, retag_copies
                placed = []
                for e in self.result(p):
                    if isinstance(e, M.Insert):
                        e.block = names.get(e.block, e.block)
                        e.defn = project.blocks.get(e.block, e.defn)
                        e._world = None
                    placed.append(e)
                made = [ed.add(sheet, e) for e in (
                    moved_back(sheet, placed) if self.moved else
                    retag_copies(self.ctx.project, sheet, placed))]
                ids.update(e.id for e in made)
                _cut_under(self.ctx, ed, sheet, made)
                if self.moved:
                    _arrow_wires_back(ed, self.ctx.project, sheet, made)
                    # (a device cut and pasted onto another page: its tag, unless typed,
                    # follows its new page at once, as a page renumbered does (sync_pages); it
                    # kept page 43's X4303 on page 12 until some sheet's setting was next
                    # changed. The sweep, 0.38, seed 11103, step 2939)
                    from .tags import sync_children, sync_pages
                    sync_pages(ed, self.ctx.project)
                    # (its contacts left on the old page follow it now, before the step's end
                    # numbers the pages: they held its old count there, page 6 kept K6001,
                    # K6003 with K6002 gone to page xix as K25; the long battery, 0.38, seed
                    # 9972, step 1223)
                    sync_children(ed, self.ctx.project)
                hit = copies_cross(sheet, made)
                if hit:
                    raise _CrossesPin(hit)
                hit = copies_along(sheet, made, ed)
                if hit:
                    raise _LiesAlong(hit)
                # (a placed UDT copied whole: a placed UDT of its own here, 0.30)
                from .udts import adopt_copies
                adopt_copies(ed, self.ctx.project, sheet, self.udts,
                             {e.id: c for e, c in zip(self.ents, made) if e.id is not None})
        except _CrossesPin as why:
            say_crossed(self.ctx, why.args[0], "paste it elsewhere", "Pasted")
            return
        except _LiesAlong as why:
            say_along(self.ctx, why.args[0], "paste it elsewhere", "Pasted")
            return
        self.ctx.set_selection(ids)
        self.finish()

    def preview(self, p):
        return self.result(p)


class ZoomCmd(Command):
    name, title = "ZOOM", "Zoom"
    repeatable = False

    def begin(self):
        self.ctx.prompt("Zoom", [("Extents", "E"), ("Sheet", "S"), ("In", "I"), ("Out", "O")])

    def text(self, s):
        k = s.strip().upper()[:1]
        act = {"E": "extents", "A": "sheet", "S": "sheet", "I": "in", "O": "out"}.get(k)
        if act is None:
            return False
        self.ctx.zoom(act)
        self.finish()
        return True


def wire_layer(ctx):
    """The layer a wire goes on: the wire layer picked on this sheet (the Schematic tab's
    layer box, or a wire layer picked in any layer box) until a layer that isn't one is
    picked, else the sheet's default: its own (Sheet properties) or the project's (Project
    properties, Wire layers; WIRES to start). The owner, 0.16: picking WIRE BROWN and drawing
    a wire put it on WIRES; 0.21: "Picking layer 0 should revert the wires default back to
    whatever the sheet default is"."""
    from . import wirelayers
    sheet = ctx.sheet()
    pick = wire_picks(ctx).get(getattr(sheet, "id", None))
    if pick and wirelayers.is_wire_layer(ctx.project, pick):
        return pick
    return _start_layer(ctx, sheet)


def _start_layer(ctx, sheet):
    """The layer the sheet's new wires go on with none picked on it: as the project's setting
    says (wirelayers.start_layer; the owner, Dec 3 2026), the wire layer last picked on any
    sheet kept under LAST in the picks."""
    from . import wirelayers
    return wirelayers.start_layer(ctx.project, sheet, wire_picks(ctx).get(LAST))


LAST = "last"           # (wire_picks: the wire layer last picked on any sheet)


def wire_picks(ctx):
    """{sheet id: the wire layer picked there}, the view's (not saved: on opening, each sheet
    starts at its default)."""
    picks = getattr(ctx, "wire_layer_picks", None)
    if picks is None:
        picks = ctx.wire_layer_picks = {}
    return picks


def set_wire_layer(ctx, name):
    """A layer picked on this sheet: a wire layer is the one its new wires go on from now (the
    sheet's default itself: no pick); any other layer (0, to draw lines) puts wires back on
    the sheet's default. True when the layer wires go on changed."""
    from . import wirelayers
    sheet = ctx.sheet()
    if sheet is None:
        return False
    before = wire_layer(ctx)
    picks = wire_picks(ctx)
    if wirelayers.is_wire_layer(ctx.project, name):
        picks[LAST] = name                  # (wire_layer_start "stay": every sheet's now)
        if name != _start_layer(ctx, sheet):
            picks[sheet.id] = name
        else:
            picks.pop(sheet.id, None)
    else:
        picks.pop(sheet.id, None)
        picks.pop(LAST, None)
    return wire_layer(ctx) != before


def clear_wire_picks(ctx, sheet=None):
    """A default changed (Sheet properties: this sheet's; Project properties: every sheet's):
    the picks it covers are dropped, so the new default is used at once."""
    picks = wire_picks(ctx)
    if sheet is None:
        picks.clear()
    else:
        picks.pop(sheet.id, None)


def joined_layers(sheet, ends):
    """The layers of the wires the given points (a new wire's two ends) land on: on another
    wire's end or along its middle (a tap), in the order found, each once."""
    from .wires import TOL
    out = []
    for q in ends:
        for o in sheet.query_point(q, TOL):
            if getattr(o, "kind", "") == "wire" and o.touches(q, TOL) and o.layer not in out:
                out.append(o.layer)
    return out


def new_wire_layer(ctx, sheet, pts, warn=False, say=None):
    """The layer a new wire goes on: that of the wire it starts or ends on (one conductor: the
    same voltage and color; the owner, 0.19.7, "when connecting a wire to another wire... the
    new wire should automatically become the same layer"), else the one the pin it starts (or
    ends) on gives (autolayer.py: a PLC point's 24VDC BLU...), else the current wire layer. Joining
    wires of two layers, it stays on the current one and, with warn, says so (two conductors
    tied together are rarely meant)."""
    got = joined_layers(sheet, [pts[0], pts[-1]]) if len(pts) >= 2 else []
    if len(got) == 1:
        return got[0]
    if not got:
        from . import autolayer
        from .wires import TOL
        # (out of a contactor's T1 with a brown wire on its L1: brown, Benji's ask, Dec 2026;
        # Block properties, Wire layer passes through)
        through = autolayer.through_layer(ctx.project, sheet, pts, TOL)
        if through is not None:
            if warn if say is None else say:
                layer, ins, pin = through
                ctx.message("On %s, as the wire on %s terminal %s across from it (Block "
                            "properties: Wire layer passes through)"
                            % (layer, ins.attrs.get("TAG") or ins.block_name,
                               ins.pin_number(pin)))
            return through[0]
        # (started on a PLC point, a motor's terminal...: its voltage's layer, autolayer.py)
        auto = autolayer.layer_for(ctx.project, sheet, pts, TOL)
        if auto is not None:
            if warn if say is None else say:
                layer, ins, pin = auto
                ctx.message("On %s, from %s terminal %s (Project properties: A wire takes its "
                            "layer from the pin it starts on)"
                            % (layer, ins.attrs.get("TAG") or ins.block_name, pin))
            return auto[0]
    cur = wire_layer(ctx)
    if len(got) > 1 and warn:
        ctx.message("That wire joins wires on two layers (%s): drawn on %s. Check it isn't two "
                    "conductors tied together." % (", ".join(got), cur))
    return cur


def _beyond(pin, corner, out, q):
    """Is q farther out from the pin than the lead's corner (along the way out of the pin)?"""
    return (q[0] - pin[0]) * out[0] + (q[1] - pin[1]) * out[1] > \
        (corner[0] - pin[0]) * out[0] + (corner[1] - pin[1]) * out[1] + 1e-9


BACK_OVER = ("That goes straight back over the wire just drawn: click on past it or off to "
             "the side, U takes the last point back, Enter ends the wire here")
WIRE_ALONG = ("That would lie on top of %s for part of its length (two wires drawn as one): "
              "click a point off it, U takes the last point back, Enter ends the wire here")


def _wire_along(sheet, pts, ends=()):
    """The first wire already there that the path pts would lie along for some length, or
    None. A wire ending on a symbol's pin that the new wire starts or ends on (ends) is left
    out: that pin's own lead, one circuit, as Bus leaves it (a wire from a terminal's pin
    taken round the terminal leaves the pin along the wire already on it, test_pull)."""
    from .wires import along

    def own_lead(o):
        for q in (o.points[0], o.points[-1]):
            if any(G.dist(q, x) <= 1e-9 for x in ends) and any(
                    isinstance(e, M.Insert) and any(G.dist(q, r) <= 1e-9
                                                    for _n, r in e.pin_points())
                    for e in sheet.query_point(q, 1e-6)):
                return True
        return False
    return next((o for o in along(sheet, [tuple(q) for q in pts]) if not own_lead(o)), None)


BACK_OVER_OWN = ("That takes the bus's wires straight back over the wires they carry on: click "
                 "on past their ends, or off to the side")
BUS_INTO_ITSELF = ("There the bus's wires would run into each other (joined, each its own "
                   "circuit): click farther off, or U takes the last point back")
BUS_NEAR_MISS = ("There a bus wire would pass %s %s off without joining it (it would look "
                 "joined): click so it lands on it or clears it, or U takes the last point "
                 "back")


class WireCmd(Command):
    """WIRE: click where it starts (a pin, a wire, or anywhere), then where it goes: it runs
    straight across and up or down, turning one corner per click (F flips which way the
    corner goes). It ends by itself on a pin or another wire; Enter ends it anywhere."""
    name, title = "WIRE", "Wire"
    wire_snaps = True       # (pins and wire ends always pull the point: CadView.snap_modes)

    def begin(self):
        self.points = []
        self.hfirst = None              # None: the corner follows the cursor
        self.ctx.prompt("Specify start of wire (a pin, a wire, or a point)")

    def _route(self, p):
        """The points the next click at p adds: straight across and up or down, through an
        angled lead where the wire leaves (or lands on) a pin that already has a wire."""
        from .wires import route, lead
        sheet = self.ctx.sheet()
        a = self.points[-1]
        start = []
        leads = bool(self.ctx.project.settings.get("wire_lead", False))
        if len(self.points) == 1 and leads:
            pin = a
            got = lead(sheet, a, p)
            if got is not None:
                a, out = got
                start = [a]
                if self.hfirst is None:
                    # (carry on the way the lead heads when going on farther out; going back
                    # beside the pin, square off the lead at once, not past it and back: the
                    # owner, 0.19.9, a jumper S11 to S52 "needs to look like" that)
                    h = abs(out[0]) > 0
                    if not _beyond(pin, a, out, p):
                        h = not h
                    return start + route(a, p, h)
        end = lead(sheet, p, a) if leads else None
        if end is not None and G.dist(a, p) > 1e-9:
            c, out = end
            h = self.hfirst
            if h is None:
                # (arriving from farther out: along the way out of the pin, then the lead;
                # from beside the pin, square onto the lead's corner and down the lead, not
                # past it and back)
                h = not (abs(out[0]) > 0)
                if not _beyond(p, c, out, a):
                    h = not h
            return start + route(a, c, h) + [p]
        h = self.hfirst
        if h is None:
            h = abs(p[0] - a[0]) >= abs(p[1] - a[1])
        plain = route(a, p, h)
        if not start and self.ctx.project.settings.get("wire_around", True):
            # (round the symbols in the way: the owner, 0.16, a wire run through a drive)
            from .wires import route_around
            return route_around(sheet, a, p, plain, wire_clear(self.ctx))
        return start + plain

    def point(self, p):
        if self.tee is not None:
            self.ctx.message("A terminal on the tap: Enter, a strip's tag, or N for none")
            return
        if self.tapped is not None:
            self.ctx.message(self._tap_choices())
            return
        from .wires import connects_at
        if not self.points:
            self.points = [p]
            self.base = self.last = p
            self.ctx.prompt("Specify next point (ends by itself on a pin or wire; Enter "
                            "ends here)", [("Flip corner", "F"), ("Undo", "U")])
            return
        if G.dist(self.points[-1], p) < 1e-9:
            return
        new = self._route(p)
        if doubles_back(self.points[-2:] + list(new)):
            self.ctx.message(BACK_OVER)
            return
        # (a wire run through a symbol's pin is wired to it on the way: refused, as Bus's
        # are since 0.19.12; the battery saw a wire run down a PLC module's column of pins)
        sheet = self.ctx.sheet()
        hit = _through_pins(sheet, [self.points + list(new)])
        # (nor laid along a wire already there: two wires drawn as one; a wire started on
        # one's last leg and clicked on straight down it, past its end: the battery, seed
        # 9503, step 66)
        ends = (self.points[0], new[-1]) if new else self.points[:1]
        over = _wire_along(sheet, self.points[-1:] + list(new), ends)
        if (hit is not None or over is not None) and self.hfirst is None:
            # (the corner the other way, when that one keeps clear of the pins: a wire to a
            # 3-pole symbol's middle pin from beyond it came down its column of pins, through
            # L1 into L2, the battery's wire_around)
            last = self.points[-1]
            self.hfirst = not (abs(p[0] - last[0]) >= abs(p[1] - last[1]))
            try:
                other = self._route(p)
            finally:
                self.hfirst = None
            if not doubles_back(self.points[-2:] + list(other)) and \
                    _through_pins(sheet, [self.points + list(other)]) is None and \
                    _wire_along(sheet, self.points[-1:] + list(other),
                                (self.points[0],) + tuple(other[-1:])) is None:
                new, hit, over = other, None, None
        if hit is not None:
            self.ctx.message(_through_message(hit, "wire"))
            return
        if over is not None:
            self.ctx.message(WIRE_ALONG % ("wire %s" % over.num if over.num else "a wire"))
            return
        self.points += new
        self.base = self.last = p
        if connects_at(self.ctx.sheet(), p):
            self._make()

    def text(self, s):
        k = s.strip().upper()
        if self.tee is not None:
            if k in ("N", "NONE"):
                self._tee_answer(None)
                return True
            if k and not k.startswith("-") and not k.endswith("-") and " " not in k:
                self._tee_answer(k)
                return True
            return False
        if self.tapped is not None:
            if k in ("N", "S") and self.tapped_pin:
                self._pin_choice("own" if k == "N" else "same")
                self.finish()
                return True
            if k in ("N", "S"):
                from . import wirenums
                sheet = self.ctx.sheet()
                w = sheet.entities.get(self.tapped)
                mode = wirenums.tap_mode(self.ctx.project)
                if w is not None and k == "N" and mode != "own":
                    with self.ctx.edit("Wire number of its own") as ed:
                        ed.change(sheet, w.copy(own_num=True))
                    self.ctx.message("The tap takes a number of its own")
                elif w is not None and k == "S" and mode != "same":
                    # (the wire's number whatever the project's tap numbers: a ladder branch)
                    with self.ctx.edit("Same wire number") as ed:
                        ed.change(sheet, w.copy(same_num=True))
                    self.ctx.message("The tap keeps the number of the wire it taps")
                self.finish()
                return True
            return False
        if k == "F" and self.points:
            last = self.ctx.cursor_point() if hasattr(self.ctx, "cursor_point") else None
            if self.hfirst is None and last is not None:
                a = self.points[-1]
                self.hfirst = not (abs(last[0] - a[0]) >= abs(last[1] - a[1]))
            else:
                self.hfirst = not bool(self.hfirst)
            return True
        if k == "U" and len(self.points) > 1:
            self.points.pop()
            self.base = self.last = self.points[-1]
            return True
        return False

    tapped = None           # (the wire just drawn, when it taps off another: asking)

    def _make(self):
        pts = M._tidy(self.points)
        if len(pts) >= 2:
            sheet = self.ctx.sheet()
            before = set(sheet.entities)
            with self.ctx.edit("Wire") as ed:
                w = ed.add(sheet, M.Wire(pts, layer=new_wire_layer(self.ctx, sheet, pts,
                                                                    warn=True)))
                if _cleanup_on(self.ctx):
                    from .wires import tidy_new
                    if tidy_new(ed, sheet, w) == "duplicate":
                        self.ctx.message("That wire is already there: not drawn twice")
            _flag_misses(self.ctx, [pts[0], pts[-1]])
            new = set(sheet.entities) - before
            if self._ask_terminal(sheet, pts, new) or self._ask_tap(sheet, pts, new):
                return
        self.finish()

    tee = None              # (a tap just drawn with nothing there to land on: asking)

    def _ask_terminal(self, sheet, pts, new):
        """Drawn off another wire where there is no terminal or device (wires.bare_taps): offer
        a strip's terminal there, as Insert puts one on a junction (the owner, Dec 11 2026: a
        tap "should always be a terminal block or some sort of device"; asked: offered as it is
        drawn, Enter for yes). Not asked with Check project's "Wires tapped off another with no
        terminal or device there" turned off. True when asking."""
        from . import checks
        from .wires import bare_taps
        if "bare_taps" in checks.checks_off(self.ctx.project):
            return False
        ends = [tuple(pts[0]), tuple(pts[-1])]
        q = next((q for q, _ids in bare_taps(sheet) for r in ends if G.dist(q, r) <= 1e-6),
                 None)
        if q is None:
            return False
        self.tee, self.tee_asked = q, (pts, new)
        self.points = []
        tags_ = self._tee_tags()
        self.ctx.prompt("Tapped off a wire with no terminal there: a terminal on it? Enter for "
                        "<%s>, a strip's tag (as TB901), or N: none" % tags_[0],
                        [(t, t) for t in tags_] + [("None", "N")])
        return True

    def _tee_tags(self):
        """The strips' tags offered for a terminal on a tap: the one used last first (TB1 in a
        project with no strip yet)."""
        from . import strips
        have = sorted({st.tag for st in strips.find(self.ctx.project, wires=False, jumpers=False)
                       if not strips.unassigned(st)}, key=strips.natural_order)
        last = getattr(self.ctx, "tee_tag", None)
        first = last or (have[0] if have else "TB1")
        return [first] + [t for t in have if t != first][:3]

    def _tee_answer(self, tag):
        """The offer answered: a terminal of strip tag on the tap (None: none, and then the
        tap's number asked as before)."""
        sheet = self.ctx.sheet()
        q, (pts, new) = self.tee, self.tee_asked
        self.tee = None
        if tag is None:
            if not self._ask_tap(sheet, pts, new):
                self.finish()
            return
        from . import junction_terms as JT
        host = getattr(self.ctx, "host", None)
        lib = getattr(host, "library", None)
        defn = JT.terminal_block(self.ctx.project, lib) if lib is not None else \
            M.project_block(self.ctx.project, "Terminal", "symbol")
        if defn is None:
            self.ctx.message("No Terminal symbol in the library: nothing placed")
            self.finish()
            return
        with self.ctx.edit("Terminal on the tap") as ed:
            got = JT.place(ed, self.ctx.project, defn, [(sheet, q)], tag)
        self.ctx.tee_tag = tag
        if got:
            t = got[0][1]
            self.ctx.message("Terminal %s-%s put on the tap" % (t.attrs.get("TAG", tag),
                                                                t.attrs.get("TERM", "")))
        self.finish()

    def _ask_tap(self, sheet, pts, new=()):
        """Drawn off the middle of another wire (a tap) with wire numbers on: ask whether it
        keeps that wire's number (Enter) or takes a new one (N) (the owner, 0.17.2: "when I tap
        off a wire, I can either change the wire number or leave as is"). True when asking."""
        from . import wirenums
        if not wirenums.enabled(self.ctx.project):
            return False
        ends = [tuple(pts[0]), tuple(pts[-1])]
        for e in sheet.wires():
            if any(G.dist(q, r) <= 1e-9 for q in (e.points[0], e.points[-1]) for r in ends):
                other = wirenums.taps(sheet, e)
                if other is not None:
                    self.tapped = e.id
                    self.points = []
                    self.ctx.prompt("Tapped off wire %s: %s" % (other.num or "?",
                                                              self._tap_choices()),
                                    [("Same number", "S"), ("New number", "N")])
                    return True
        for e in sheet.wires():
            # (a second wire on a pin, a double landing: asked as a tap is, 0.18.5)
            if e.id not in new:
                continue
            other = wirenums.pin_partner(sheet, e)
            if other is not None:
                self.tapped, self.tapped_pin = e.id, True
                self.points = []
                self.ctx.prompt("Second wire on the pin with wire %s: %s" % (
                    other.num or "?", self._tap_choices()),
                    [("Same number", "S"), ("New number", "N")])
                return True
        return False

    tapped_pin = False      # (asking about a second wire on a pin, not a tap off a middle)

    def _pin_choice(self, how):
        """A double landing answered: numbered as a tap of the wire already on the pin, as the
        project says ("") or with the wire's number ("same") or a number of its own."""
        sheet = self.ctx.sheet()
        w = sheet.entities.get(self.tapped)
        if w is not None:
            with self.ctx.edit("Second wire on a pin") as ed:
                ed.change(sheet, w.copy(pin_tap=True, same_num=how == "same",
                                        own_num=how == "own"))

    def _tap_choices(self):
        """What Enter, S and N do at a tap: Enter, the project's tap numbers (0.18.3)."""
        from . import wirenums
        mode = wirenums.tap_mode(self.ctx.project)
        if mode == "suffix":
            return "Enter gives it the wire's number with -1, -2..., S the same number, N a new one"
        if mode == "own":
            return "Enter gives it a new number, S the wire's number"
        return "Enter keeps its number, or N for a new number"

    def enter(self):
        if self.tee is not None:
            self._tee_answer(self._tee_tags()[0])
            return
        if self.tapped is not None:
            if self.tapped_pin:
                self._pin_choice("")
            self.finish()
            return
        self._make()

    def cancel(self):
        # Esc, or starting another command, keeps what is drawn so far (as AutoCAD's PLINE)
        if self.tapped is not None or self.tee is not None:
            self.finish()
            return
        self._make()

    def preview(self, p):
        if not self.points:
            return []
        pts = self.points + self._route(p)
        return [M.Wire(pts, layer=new_wire_layer(self.ctx, self.ctx.sheet(), pts))]


def _strands_a_pin(sheet, got):
    """Would wires changed to got ({id: points}) leave a pin that one of them was on with no
    wire? (A wire tapping the dragged run, a pin on its middle, followed the run past its other
    end and left that pin behind: the battery, seed 6006.)"""
    old = [sheet.entities[i] for i in got if i in sheet.entities]
    if not old:
        return False
    new = {i: M.Wire(pts) for i, pts in got.items()}
    bb = None
    for e in old:
        bb = G.bbox_union(bb, e.bbox())
    for e in sheet.query(bb):
        if not isinstance(e, M.Insert):
            continue
        for _n, q in e.pin_points():
            if not any(x.touches(q) for x in old):
                continue
            near = [x for x in sheet.query((q[0] - 1e-6, q[1] - 1e-6, q[0] + 1e-6, q[1] + 1e-6))
                    if isinstance(x, M.Wire) and x.id not in got]
            if not any(x.touches(q) for x in list(new.values()) + near):
                return True
    return False


def _run_drag(ctx, w, k, p, say=False):
    """{id: new wire} for wire w's run k dragged to p (wires.segment_drag); {} when it can't
    move, saying why when say."""
    from .wires import doubles_back, run_line, run_through_pins, segment_drag
    sheet = ctx.sheet()
    got = segment_drag(sheet, w, k, p)
    if got is not None and any(doubles_back(pts) for pts in got.values()):
        # (onto the wire's own run beside it, the other way: the wire would run back over
        # itself, a corner hidden in what looks like one straight wire; the sweep, 0.18.2,
        # seed 704)
        if say:
            ctx.message("Moved there, the wire would run back over itself: drag the run less "
                        "far, or delete the jog and draw it again")
        return {}
    if got is not None and _strands_a_pin(sheet, got):
        got = None
    if got is None:
        if say:
            ctx.message("Moved there, the wire would leave a symbol's pin or a wire joined to "
                        "it (a pin on that run, or on the part of the run beside it that would "
                        "get shorter): move the symbol first, or drag the run less far")
        return {}
    line = run_line(w, k, p)
    hit = run_through_pins(sheet, got, line) if line is not None else []
    if hit:
        # (the run goes where it is put, so through a pin it would wire that pin in: two
        # circuits made one; the owner, Dec 2026)
        if say:
            e, n = hit[0]
            ctx.message("Moved there, the run would pass through pin %s of %s and join it to "
                        "the wire: drag it to one side of the pin" % (
                            n, e.attrs.get("TAG") or e.block))
        return {}
    return {i: sheet.entities[i].copy(points=[list(q) for q in pts])
            for i, pts in got.items() if i in sheet.entities}


def wire_clear(ctx):
    """How far wires keep from symbols going round them (paper inches; Schematic settings)."""
    from .wires import CLEAR
    try:
        v = float(ctx.project.settings.get("wire_clear", CLEAR))
    except (TypeError, ValueError):
        v = CLEAR
    return v if v > 0 else CLEAR


def _flag_misses(ctx, points):
    """Mark the wire ends just drawn that stop short of a pin or wire (CadView)."""
    flag = getattr(ctx, "flag_near_misses", None)
    if flag is not None:
        flag(points)


def _start_on(pts, pins):
    """pts with its first point put exactly on the pin it is within 1e-6 of (its first leg
    kept straight), or as it is."""
    pin = min(pins, key=lambda q: G.dist(q, pts[0]))
    if G.dist(pin, pts[0]) > 1e-6 or len(pts) < 2:
        return pts
    a, b = pts[0], pts[1]
    b = (b[0], pin[1]) if abs(a[1] - b[1]) < 1e-6 else (pin[0], b[1])
    return [pin, b] + list(pts[2:])


def bus_paths(points, count, spacing, flip=False):
    """The wires of a bus following the path `points` (straight across / up and down):
    the first runs along the path, the others beside it, each `spacing` further to the right
    of the direction of travel (to the left with flip); corners stay square, so every wire
    turns with the path and the spacing holds through each turn."""
    pts = M._tidy([list(p) for p in points])
    if len(pts) < 2:
        return []
    side = -1.0 if flip else 1.0
    normals = []
    for a, b in zip(pts, pts[1:]):
        L = G.dist(a, b)
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        normals.append((uy * side, -ux * side))       # right of travel
    out = []
    for k in range(count):
        d = k * spacing
        line = [(pts[0][0] + d * normals[0][0], pts[0][1] + d * normals[0][1])]
        for j in range(1, len(pts) - 1):
            n1, n2 = normals[j - 1], normals[j]
            line.append((pts[j][0] + d * (n1[0] + n2[0]), pts[j][1] + d * (n1[1] + n2[1])))
        line.append((pts[-1][0] + d * normals[-1][0], pts[-1][1] + d * normals[-1][1]))
        # (a leg no longer than the wire's offset leaves it a point twice: a leg of nothing)
        line = [tuple(q) for q in M._tidy(line)]
        if len(line) >= 2:
            out.append(line)
    return out


def _same_way(a, b, c):
    """Do a-b and a-c leave a the same way (across or up and down, and the same direction)?"""
    u = (b[0] - a[0], b[1] - a[1])
    w = (c[0] - a[0], c[1] - a[1])
    return u[0] * w[0] + u[1] * w[1] > 0 and abs(u[0] * w[1] - u[1] * w[0]) <= 1e-9 * max(
        1.0, abs(u[0]) + abs(u[1])) * max(1.0, abs(w[0]) + abs(w[1]))


def _apart(paths):
    """Do a bus's wires (their points) keep apart: none turns straight back along itself, and
    no two touch or cross? (A bus carried on from its open ends round a symbol had a wire's
    way round run onto another's end: joined there with a dot, the battery, seed 77.)"""
    from .wires import doubles_back
    from .trim import intersect
    if any(doubles_back(q) for q in paths):
        return False
    segs = [[("seg", a, b) for a, b in zip(q, q[1:])] for q in paths]
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            for sa in segs[i]:
                for sb in segs[j]:
                    if intersect(sa, sb):
                        return False
    return True


def _paths_cross(paths):
    """Does any piece of one of these wires (a bus's, each its own circuit) cross, overlap or
    touch a piece of another? Touching counts too: one wire's end on another's run is a T,
    joined there with a dot (the battery, seed 43: a bus carried on along the line of its own
    ends ran one wire straight through the next one's end)."""
    segs = [(i, a, b) for i, q in enumerate(paths) for a, b in zip(q, q[1:])]
    for x in range(len(segs)):
        i, a, b = segs[x]
        for y in range(x + 1, len(segs)):
            j, c, d = segs[y]
            if i == j:
                continue
            if G.segment_intersections(a, b, c, d):
                return True
            # (along each other: the same line, overlapping)
            if G.dist_to_segment(c, a, b) <= 1e-9 and G.dist_to_segment(d, a, b) <= 1e-9 or \
                    G.dist_to_segment(a, c, d) <= 1e-9 and G.dist_to_segment(b, c, d) <= 1e-9:
                return True
    return False


def _ends_on_each_other(paths):
    """Does one of a bus's wires end on another of its wires (a joint there, two circuits made
    one)? A plain crossing isn't one: phases swapped (W) cross on purpose."""
    for i, q in enumerate(paths):
        for e in (q[0], q[-1]):
            for j, r in enumerate(paths):
                if i != j and any(G.dist_to_segment(e, a, b) <= 1e-9 for a, b in zip(r, r[1:])):
                    return True
    return False


def _turns_among(paths, tap, at_start):
    """Does a bus started (or ended) on wires side by side turn among them: a wire's first (or
    last) leg not square onto its own wire, or the legs not all heading off the same way? Its
    corner is then inside the band of wires it starts on, so the wires double back past each
    other and one can't reach its own (the long battery, 0.38, seed 10011, step 911: off four
    wires 2" apart, turned 2" from the middle one, wire 2 started off its wire)."""
    if tap is None:
        return False
    k = 1 if tap[0] else 0
    ways = set()
    for pts in paths:
        if len(pts) < 2:
            return True
        a, b = (pts[0], pts[1]) if at_start else (pts[-1], pts[-2])
        if abs(a[1 - k] - b[1 - k]) > 1e-9 or abs(b[k] - a[k]) <= 1e-9:
            return True
        ways.add(b[k] > a[k])
    return len(ways) > 1


BUS_AMONG = ("There the bus would turn among the wires side by side it starts or ends on (its "
             "wires doubling back past each other): click farther off them")


BUS_ALONG_WHY = "a wire of it would lie along wire %s (the two would look like one wire): " \
    "click a point that keeps it clear first"
BUS_ALONG = "Not drawn: " + BUS_ALONG_WHY


def _bus_along(sheet, paths, tapped=False):
    """The number (or "?") of the first wire already there that a wire of the bus would lie
    along for some length, joining another circuit to it, or None. From pins whose wires
    already leave that way, the bus ran over another circuit's wire, and Clean up made the two
    circuits one (the battery, seed 8362: a drive's T1-T3 bused out along their own motor
    leads, one crossing another's lead). A wire whose circuit reaches no pin but those the bus
    wire's own does (its lead from the same pin, or a stub joined to nothing) is left to Clean
    up: it joins nothing new. tapped: the bus starts off wires side by side, where the wire
    each one starts on is no lead of its own: one along it is two wires drawn as one (from
    two wires 2" apart, a click on the other one drew a single wire up to it and along it;
    the sweep, 0.36.10, seed 9611, step 493)."""
    from .wires import along, joined
    if tapped:
        tapped = set().union(*(joined(sheet, tuple(q[0])) for q in paths if q))
        for q in paths:
            for o in along(sheet, [tuple(x) for x in q]):
                if o.id in tapped:
                    return o.num or "?"
    for q in paths:
        q = [tuple(x) for x in q]
        mine = None
        for o in along(sheet, q):
            if mine is None:
                ids = joined(sheet, q[0]) | joined(sheet, q[-1])
                mine = (ids, _circuit_pins(sheet, ids, (q[0], q[-1])))
            if o.id in mine[0]:
                continue
            if _circuit_pins(sheet, joined(sheet, o.points[0])) - mine[1]:
                return o.num or "?"
    return None


def _circuit_pins(sheet, ids, more=()):
    """{(insert id, pin name)} at the ends of the wires ids (and at the points more)."""
    from .wires import pins_on
    out = set()
    pts = list(more)
    for i in ids:
        w = sheet.entities.get(i)
        if isinstance(w, M.Wire):
            pts += [w.points[0], w.points[-1]]
    for q in pts:
        out |= {(e.id, name) for e, name in pins_on(sheet, q)}
    return out


def _bus_near_miss(sheet, paths, spacing=None):
    """What a bus's wires would pass or stop just short of without joining it, nearer than
    wires.MISS on paper (a pin, or another wire's end, beside one of its runs; one of its ends
    beside another wire): (what, how far), or None. (A bus carried up from a tap on a wire off
    the grid ran 1/128" beside a terminal's pin; the long battery, 0.32, seed 6372.) Never
    farther than a quarter of the bus's own spacing (its wires that far apart look apart: a
    drawing at full size on a sheet of 1:16 has its bus wires 1/4" apart, under 1/32" on paper
    there, and a wire's end 1/4" off was taken for a near miss; the long battery, 0.32, seed
    6409), nor, for a pin, than wires.MISS at its symbol's own size."""
    from .wires import MISS, TOL, near_misses
    hi = MISS * sheet.k()
    if spacing:
        hi = min(hi, spacing / 4.0)
    best = None
    for pts in paths:
        for a, b in zip(pts, pts[1:]):
            box = (min(a[0], b[0]) - hi, min(a[1], b[1]) - hi,
                   max(a[0], b[0]) + hi, max(a[1], b[1]) + hi)
            for e in sheet.query(box):
                # (a pin near by the symbol's own size: a symbol placed full size on a sheet
                # of 1:20 has its pins 1/2" apart, nearer than 1/32" on paper at 1:20, and a
                # bus from two of them passed the one between; the long battery, 0.32, seed
                # 6372, Bus from picked pins)
                if isinstance(e, M.Insert) and e.defn is not None and e.defn.pins:
                    qs = [("pin %s of %s" % (n, e.attrs.get("TAG") or e.block_name), q)
                          for n, q in e.pin_points()]
                    near = min(hi, MISS * abs(e.scale))
                elif isinstance(e, M.Wire):
                    qs = [("a wire's end", e.points[0]), ("a wire's end", e.points[-1])]
                    near = hi
                else:
                    continue
                for what, q in qs:
                    d = G.dist_to_segment(q, a, b)
                    if TOL < d < near and (best is None or d < best[1]):
                        best = (what, d)
        for _p, what, d in near_misses(sheet, [pts[0], pts[-1]], hi):
            if best is None or d < best[1]:
                best = (what, d)
    return best


def _through_pins(sheet, paths):
    """The first symbol pin a bus's (or a wire's) wires would run through (on a wire anywhere but its two
    ends: there it would be wired to that pin, unasked): (insert, pin name), or None. A bus
    leaving its pins through the symbol's other pins, or carried on through a symbol whose
    side it couldn't land on, joined circuits nobody drew (the battery, 0.19.11, seed 152)."""
    for pts in paths:
        ends = (tuple(pts[0]), tuple(pts[-1]))
        for a, b in zip(pts, pts[1:]):
            bb = (min(a[0], b[0]) - 1e-6, min(a[1], b[1]) - 1e-6,
                  max(a[0], b[0]) + 1e-6, max(a[1], b[1]) + 1e-6)
            for e in sheet.query(bb):
                if not isinstance(e, M.Insert) or e.defn is None:
                    continue
                for name, q in e.pin_points():
                    if any(G.dist(q, x) <= 1e-6 for x in ends):
                        continue
                    if G.dist_to_segment(q, a, b) <= 1e-6:
                        return e, name
    return None


def _through_message(hit, what="bus"):
    e, name = hit
    if what == "wire":
        return ("The wire would run through %s's pin %s (wired to it on the way): click on "
                "the pin to end there, or elsewhere" % (e.attrs.get("TAG") or e.block_name, name))
    return ("The bus would run through %s's pin %s (wired to it on the way): click elsewhere, "
            "or U takes the last point back" % (e.attrs.get("TAG") or e.block_name, name))


def _into_symbol(sheet, p, pin, way):
    """Whether going way from pin (a pin at p of a symbol on sheet) heads into that symbol's
    body: the side faces away from that way."""
    for e in sheet.query_point(p, 1e-6):
        if isinstance(e, M.Insert) and e.defn is not None and \
                any(G.dist(q, p) <= 1e-6 for _n, q in e.pin_points()):
            bb = None
            for x in e.defn.entities:
                bb = G.bbox_union(bb, x._map(e.to_world, rot=e.angle, factor=e.scale,
                                             mirror=None).bbox())
            if bb is None:
                return False
            c = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
            inward = (c[0] - pin[0], c[1] - pin[1])
            return inward[0] * way[0] + inward[1] * way[1] > 1e-9
    return False


def _grid_round(v, g, ref):
    """v on the 1/8" grid of step g that ref (a pin's coordinate) is on: the sheet's grid, or
    the same grid moved off it with ref when the drawing ref is part of is off it (a circuit
    copied by an odd base point: a bus landing there put its runs on the sheet's grid, 0.0082"
    beside the circuit's wires; the long battery, 0.30, seed 5223)."""
    if g <= 0:
        return v
    off = ref - round(ref / g) * g
    if abs(off) <= 1e-9 * max(1.0, abs(ref)):
        return round(v / g) * g
    return ref + round((v - ref) / g) * g


def pin_side(sheet, p, tol=1e-6):
    """The pins of a symbol on one side of it, in a line through the pin at p and evenly
    spaced (a 3-pole device's L1, L2, L3; a VFD's T1-T3): ([world points] in the block's pin
    order, spacing), or None. A line whose pins have the symbol's drawing on both sides of it
    (a contact's 1 and 2: its in and out) is not a side."""
    for e in sheet.query_point(p, tol):
        if not isinstance(e, M.Insert) or e.defn is None or len(e.defn.pins) < 2:
            continue
        d = e.defn
        pins = [(q["name"], q["pos"]) for q in d.pins]
        hit = [n for n, q in pins if G.dist(e.to_world(q), p) <= tol]
        if not hit:
            continue
        at = dict(pins)[hit[0]]
        boxes = [x.bbox() for x in d.entities]
        best = None
        for axis in (0, 1):             # the same x (a column of pins), the same y (a row)
            line = [(n, q) for n, q in pins if abs(q[axis] - at[axis]) <= 1e-6]
            if len(line) < 2:
                continue
            # (the evenly spaced run the pin is in, the longest when it is in two: a drive's
            # L1-L3 with its ground PE1 farther on are a side of three, 0.17.4)
            line.sort(key=lambda t: t[1][1 - axis])
            runs, cur = [], [line[0]]
            for prev, nxt in zip(line, line[1:]):
                gap = nxt[1][1 - axis] - prev[1][1 - axis]
                if len(cur) >= 2 and abs(gap - (cur[1][1][1 - axis] - cur[0][1][1 - axis])) > \
                        1e-6:
                    runs.append(cur)
                    cur = [prev]
                cur.append(nxt)
            runs.append(cur)
            mine = [r for r in runs if any(n == hit[0] for n, _q in r) and len(r) >= 2]
            if not mine:
                continue
            line = max(mine, key=len)
            line.sort(key=lambda t: [n for n, _q in pins].index(t[0]))  # (the block's order)
            along = sorted(q[1 - axis] for _n, q in line)
            gaps = [b - a for a, b in zip(along, along[1:])]
            if min(gaps) <= 1e-9 or max(gaps) - min(gaps) > 1e-6:
                continue
            c = at[axis]
            lo = min((bb[axis] for bb in boxes), default=c)
            hi = max((bb[axis + 2] for bb in boxes), default=c)
            if lo < c - 1e-6 and hi > c + 1e-6:
                continue                # (the drawing on both sides: in and out, not a side)
            world = [e.to_world(q) for _n, q in line]
            # (on the drawing too, straight across or up and down: a symbol turned at a slant
            # has no side a bus can leave square from, the battery, seed 3101: its wires were
            # laid square from the first pin, the others on no pin)
            if not any(all(abs(q[k] - world[0][k]) <= 1e-6 for q in world) for k in (0, 1)):
                continue
            if best is None or len(line) > len(best[0]):
                best = (world, gaps[0] * e.scale)
        if best is not None:
            return best
    return None


def end_side(sheet, p, tol=1e-6):
    """A bus's open end: the free ends of wires in a line through the free end at p, evenly
    spaced, the wires running out of them the same way: ([points] top to bottom or left to
    right, spacing, [their wires]), or None (the owner, 0.16: "I need to be able to extend a
    bus of wires")."""
    def free_end(q):
        got = []
        for e in sheet.query_point(q, tol):
            if isinstance(e, M.Wire):
                for i in (0, -1):
                    if G.dist(e.points[i], q) <= tol:
                        got.append((e, i))
                    elif i == 0 and e.touches(q, tol) and G.dist(e.points[-1], q) > tol:
                        got.append((e, None))           # (a wire through it: not free)
        if len(got) != 1 or got[0][1] is None:
            return None
        from .wires import pins_on
        if pins_on(sheet, q):
            return None
        w, i = got[0]
        a, b = (w.points[1], w.points[0]) if i == 0 else (w.points[-2], w.points[-1])
        L = G.dist(a, b)
        return (w, ((b[0] - a[0]) / L, (b[1] - a[1]) / L)) if L > 1e-9 else None
    me = free_end(p)
    if me is None:
        return None
    w0, out = me
    if abs(out[0]) > 1e-9 and abs(out[1]) > 1e-9:
        return None                     # (a slanted end)
    axis = 0 if abs(out[0]) > 0.5 else 1          # (ends one above another: the same x)
    reach = 12.0 * sheet.k()
    rect = (p[0] - tol, p[1] - reach, p[0] + tol, p[1] + reach) if axis == 0 else \
        (p[0] - reach, p[1] - tol, p[0] + reach, p[1] + tol)
    found = {}
    for e in sheet.query(rect):
        if not isinstance(e, M.Wire):
            continue
        for q in (e.points[0], e.points[-1]):
            if abs(q[axis] - p[axis]) > tol:
                continue
            got = free_end(q)
            if got is not None and got[0].id == e.id and \
                    abs(got[1][0] - out[0]) < 1e-9 and abs(got[1][1] - out[1]) < 1e-9:
                found[round(q[1 - axis], 9)] = (tuple(q), e)
    run = _even_run(sorted(found), round(p[1 - axis], 9))
    if run is None:
        return None
    coords, gap = run
    if axis == 0:
        coords = coords[::-1]                       # (top to bottom)
    return [found[c][0] for c in coords], gap, [found[c][1] for c in coords]


def _even_run(coords, c0):
    """The evenly spaced run of sorted coords containing c0 (its nearest neighbours' gap):
    ([coords], gap), or None when fewer than two."""
    if c0 not in coords or len(coords) < 2:
        return None
    i = coords.index(c0)
    gaps = [abs(coords[j] - c0) for j in (i - 1, i + 1) if 0 <= j < len(coords)]
    gap = min(gaps)
    if gap <= 1e-9:
        return None
    lo = hi = i
    while lo > 0 and abs((coords[lo] - coords[lo - 1]) - gap) < 1e-6:
        lo -= 1
    while hi < len(coords) - 1 and abs((coords[hi + 1] - coords[hi]) - gap) < 1e-6:
        hi += 1
    run = coords[lo:hi + 1]
    return (run, gap) if len(run) >= 2 else None


def tap_lines(sheet, p, tol=1e-6):
    """Wires running side by side through a point on the middle of one (three phases across
    a sheet): straight runs parallel to the one at p, evenly spaced, all going past p's place
    along them: (across, [their y, or x when they run up and down], spacing), or None. A bus
    started or ended there takes or lands on one each (the owner, 0.16: "add a vertical 3ph
    wire bus to horizontal 3 ph wires")."""
    seg = None
    for e in sheet.query_point(p, tol):
        if not isinstance(e, M.Wire):
            continue
        if G.dist(e.points[0], p) <= tol or G.dist(e.points[-1], p) <= tol:
            return None                 # (an end: that's carrying a wire on)
        for a, b in zip(e.points, e.points[1:]):
            if G.dist_to_segment(p, a, b) <= tol and G.dist(p, a) > tol and \
                    G.dist(p, b) > tol:
                if abs(a[1] - b[1]) < 1e-9:
                    seg = (True, a[1])
                elif abs(a[0] - b[0]) < 1e-9:
                    seg = (False, a[0])
    if seg is None:
        return None
    across = seg[0]
    reach = 12.0 * sheet.k()
    rect = (p[0] - tol, p[1] - reach, p[0] + tol, p[1] + reach) if across else \
        (p[0] - reach, p[1] - tol, p[0] + reach, p[1] + tol)
    found = set()
    for e in sheet.query(rect):
        if not isinstance(e, M.Wire):
            continue
        for a, b in zip(e.points, e.points[1:]):
            if across and abs(a[1] - b[1]) < 1e-9 and min(a[0], b[0]) < p[0] - tol and \
                    max(a[0], b[0]) > p[0] + tol:
                found.add(round(a[1], 9))
            elif not across and abs(a[0] - b[0]) < 1e-9 and min(a[1], b[1]) < p[1] - tol \
                    and max(a[1], b[1]) > p[1] + tol:
                found.add(round(a[0], 9))
    run = _even_run(sorted(found), round(seg[1], 9))
    if run is None:
        return None
    return across, run[0], run[1]


# the Bus command's layer choices (the wires in order; past the list's end, its last layer)
BUS_LAYERS = [
    ("Wires (the WIRES layer)", ["WIRES"]),
    ("Brown, orange, yellow (480 V)", ["WIRE BROWN", "WIRE ORANGE", "WIRE YELLOW", "WIRE GRAY"]),
    ("Black, red, blue (208/240 V)", ["WIRE BLACK", "WIRE RED", "WIRE BLUE", "WIRE WHITE"]),
    ("All black", ["WIRE BLACK"]),
]
# their colors, for layers the project hasn't got yet ("7": black on paper, white on screen)
WIRE_LAYER_COLORS = {"WIRE BROWN": "#a0522d", "WIRE ORANGE": "#ff8c00", "WIRE YELLOW": "#ffd700",
                     "WIRE GRAY": "#909090", "WIRE BLACK": "7", "WIRE RED": "#ff3030",
                     "WIRE BLUE": "#3070ff", "WIRE WHITE": "#e0e0e0"}


# the insulation color each of them stands for (the wire color the layer's wires show)
WIRE_COLOR_NAMES = {"WIRE BROWN": "BRN", "WIRE ORANGE": "ORG", "WIRE YELLOW": "YEL",
                    "WIRE GRAY": "GRY", "WIRE BLACK": "BLK", "WIRE RED": "RED",
                    "WIRE BLUE": "BLU", "WIRE WHITE": "WHT"}


def bus_layer_list(layers, count):
    """A layer for each of count wires from a choice (its last one again past its end)."""
    layers = list(layers) or ["WIRES"]
    return [layers[min(i, len(layers) - 1)] for i in range(count)]


def bus_leads(sheet, pts):
    """A bus wire's points with a 45-degree lead where it starts or ends on a pin that already
    has a wire (as the Wire command draws a double landing; the owner, 0.18.5: drops tapped
    off a disconnect's line side with Bus, the setting on, came straight off the pins). The
    lead bends toward where the wire turns next, so the bus's wires keep apart; its first
    piece runs beside the wire already there, its next corner moved over to stay square."""
    from .wires import lead
    pts = [tuple(q) for q in pts]
    for at_end in (False, True):
        if len(pts) < 2:
            break
        seq = pts[::-1] if at_end else pts
        p0, p1 = seq[0], seq[1]
        toward = seq[2] if len(seq) > 2 else p1
        got = lead(sheet, p0, toward)
        if got is None:
            continue
        corner, out = got
        if len(seq) < 3:
            # (one leg: the corner moved over to stay square would be its other end, taken off
            # the pin or point it is on; the sweep, 0.33, seed 6909: a bus landed on pins with
            # wires, its start moved off its symbol's pins, two of its wires made one)
            continue
        along = (p1[0] - p0[0], p1[1] - p0[1])
        if abs(along[0] * out[1] - along[1] * out[0]) > 1e-9 or \
                along[0] * out[0] + along[1] * out[1] <= 0:
            continue                    # (not leaving the pin the way the lead does)
        if out[0]:                      # (across: the piece moved up or down to the corner)
            q1 = (p1[0], corner[1])
        else:
            q1 = (corner[0], p1[1])
        if G.dist(corner, p0) >= G.dist(p1, p0):
            continue                    # (a piece shorter than the lead: left as it is)
        seq = [p0, corner, q1] + seq[2:]
        pts = seq[::-1] if at_end else seq
    return [tuple(q) for q in M._tidy(pts)]


class BusCmd(Command):
    """BUS: several wires side by side (three phases, say). Start it on a symbol's pin and it
    takes that side's pins (a disconnect's L1, L2, L3: how many and how far apart, the others
    landing on their pins whichever way it goes); anywhere else, the last count and spacing (N,
    D to change them). Then click the path as for a wire: across and up or down, turning 90
    degrees at each click, all the wires turning together (V or H: the next leg leaves up or
    down, or across, not as the pointer says); S runs it straight instead (each
    click straight across or straight up or down from the last, no corner). L picks each
    wire's layer (brown, orange, yellow...). F puts the other wires on the other side; W swaps
    phases 1 and 3 where the bus lands on a device's pins (L1 on its third pin, L3 on its
    first: a motor run backward), the two wires crossing over just before the pins; Enter (or
    Esc) ends it. A right-click offers the options in a menu, Enter first."""
    name, title = "BUS", "Bus"
    wire_snaps = True       # (pins and wire ends always pull the point: CadView.snap_modes)
    right_menu = True       # (a right-click: Enter, the options, Cancel)

    def begin(self):
        self.count = int(getattr(self.ctx, "_bus_count", 3))
        self.spacing = float(getattr(self.ctx, "_bus_spacing", 0.5))
        # (the last spacing is the same on paper on a sheet of another scale: kept in that
        # sheet's units, a 1/2" bus from a 1:24 sheet was 12" apart on a 1:1 one, too wide to
        # find a way round a symbol, and ran through it: the battery, seed 433)
        # (and the 1/2" to start is on paper too, as the manual says: taken as 0.5 drawing units
        # on a 1:50 sheet, the first bus there was 0.01" apart on paper, and went on to a 1:1
        # sheet as 0.01", a bus round a symbol leaving each end 0.01" from the next wire, the
        # battery's seed 614)
        then = getattr(self.ctx, "_bus_k", None) or 1.0
        self.spacing *= self.ctx.sheet().k() / then
        # (the spacing kept for the next bus: the one chosen (typed, or kept from before), not
        # one taken from the pins or wires a bus started on: 1/2" between a drive's pins on a
        # 1:58 sheet, carried to a 1:1 one as the same on paper, put the next bus's wires
        # 0.0086" apart, the battery's seed 4421)
        self.chosen = self.spacing
        self.layers = list(getattr(self.ctx, "_bus_layers", ["WIRES"]))
        self.straight = bool(getattr(self.ctx, "_bus_straight", False))
        self.blocked = None             # (the symbol a click couldn't go round: _around)
        self.flip = False
        self.swap = False               # (W: phases 1 and 3 swapped where it lands on pins)
        self._fan_leg = None            # (a landing fanned onto pins: its last leg, (a, S))
        self.toward = None              # started on a symbol's pins: where its others are
        self.side_pins = []             # ...and those pins, each wire starting exactly on one
        self.from_wires = []            # started on a bus's open ends: its wires (_back_over_own)
        self.land_pins = []             # the pins a landed bus ends on, each wire ending on one
        self.tap_start = None           # started on wires side by side: (across, [lines])
        self._among = False             # (its corner among them: _turns_among)
        self.first_to = None            # the end of its first click's leg or legs
        self.tap_end = None             # ...ended on them
        self.offset = (0.0, 0.0)        # started on a pin or end not the first: from it to
                                        # the first (later clicks are where the one clicked goes)
        self.points = []
        self.picked = []                # Pick pins: (insert, pin name, point) clicked
        self.hfirst = None
        # (V or H: the next leg leaves up or down, or across, whichever way the pointer is; for
        # the leg after the point count it was typed at only (the owner, Dec 11 2026: "For bus
        # wiring starting from nowhere, I want to be able to specify whether it runs vertically
        # or horizontally")
        self.heading = None             # True across, False up or down, None the pointer's
        self.heading_at = 0
        self._ask_start()

    def _options(self):
        opts = [("Vertical", "V"), ("Horizontal", "H"),
                ("Straight" if not self.straight else "Corners", "S"), ("Layers", "L"),
                ("Other side", "F")]
        if self.count >= 3:
            opts.append(("Swap 1 and 3" if not self.swap else "Phases in order", "W"))
        if self.points:
            return opts + [("Undo", "U")]
        return [("Pick pins", "P"), ("Wires", "N"), ("Spacing", "D")] + opts

    def _ask_pick(self):
        self.step = "pick"
        n = len(self.picked)
        self.ctx.prompt("Click the pins the bus starts from, one at a time (%d picked; a pin "
                        "again leaves it out; Enter goes on)" % n if n else
                        "Click the pins the bus starts from, one at a time (Enter goes on)")

    def _pick(self, p):
        """A pin clicked while picking: added, or left out again when picked already. They
        must be one symbol's, in a line (the owner, 0.19.8: "I'd like to be able to specify
        by clicking on the location of each wire start... tap off S52, S12, S21, and S22")."""
        sheet = self.ctx.sheet()
        got = None
        for e in sheet.query_point(p, 1e-6):
            if isinstance(e, M.Insert) and e.defn is not None:
                for name, q in e.pin_points():
                    if G.dist(q, p) <= 1e-6:
                        got = (e, name, tuple(q))
                        break
            if got is not None:
                break
        if got is None:
            self.ctx.message("That isn't a pin: click on a pin's end")
            return
        e, name, q = got
        for i, (oe, _n, oq) in enumerate(self.picked):
            if oe is e and G.dist(oq, q) <= 1e-6:
                del self.picked[i]
                self._ask_pick()
                return
        if self.picked:
            first = self.picked[0]
            if first[0] is not e:
                self.ctx.message("The pins must all be on one symbol")
                return
            xs = {round(o[2][0], 6) for o in self.picked} | {round(q[0], 6)}
            ys = {round(o[2][1], 6) for o in self.picked} | {round(q[1], 6)}
            if len(xs) > 1 and len(ys) > 1:
                self.ctx.message("The pins must be in one line, one side of the symbol")
                return
        self.picked.append((e, name, q))
        self._ask_pick()

    def _picked_done(self):
        """Enter after picking: the bus starts from those pins, as from a side of them."""
        if len(self.picked) < 2:
            self.ctx.message("Pick two pins or more (or Esc)")
            return
        e = self.picked[0][0]
        order = [pp["name"] for pp in e.defn.pins]
        line = [q for _e, _n, q in sorted(self.picked, key=lambda t: order.index(t[1]))]
        along = 0 if len({round(q[1], 6) for q in line}) == 1 else 1   # (a row: along x)
        pos = sorted(q[along] for q in line)
        gaps = [b - a for a, b in zip(pos, pos[1:])]
        if min(gaps) <= 1e-9 or max(gaps) - min(gaps) > 1e-6:
            self.ctx.message("Those pins aren't evenly spaced: a bus keeps its wires the same "
                             "distance apart. Pick pins evenly spaced (draw an odd one as a "
                             "wire).")
            return
        # (in the block's pin order, as a side picked by one click is: the first wire from the
        # first of them)
        a, z = line[0], line[-1]
        L = G.dist(a, z)
        self.count, self.spacing = len(line), gaps[0]
        self.toward = ((z[0] - a[0]) / L, (z[1] - a[1]) / L)
        self.side_pins = list(line)
        self.offset = (0.0, 0.0)
        self.points = [a]
        self.base = self.last = a
        self.ctx.message("%d wires, %s apart, from the pins picked" % (
            self.count, _fmt(self.spacing)))
        self._ask_start()

    def _ask_start(self):
        self.step = "path"
        self.ctx._bus_count, self.ctx._bus_spacing = self.count, self.chosen
        self.ctx._bus_k = self.ctx.sheet().k()
        if self.points:
            self.ctx.prompt("Specify next %s (Enter ends the bus)" % (
                "point" if self.straight else "corner"), self._options())
        else:
            self.ctx.prompt("Specify start of the bus: a symbol's pin takes its poles (else %d "
                            "wires, %s apart)" % (self.count, _fmt(self.spacing)),
                            self._options())

    def number(self, v):
        if self.step in ("count", "path") and not self.points and \
                (self.step == "count" or v == int(v)):
            if v < 2 or v != int(v) or v > 50:
                self.ctx.message("A bus has 2 to 50 wires.")
                return True
            self.count = int(v)
            self._ask_spacing()          # (typed: how far apart next, as it always asked)
            return True
        if self.step == "spacing":
            if v <= 0:
                return False
            self.spacing = self.chosen = v
            self._ask_start()
            return True
        return False

    def _ask_spacing(self):
        self.step = "spacing"
        self.ctx.prompt("Spacing between wires <%s> (inches, or 12mm)" % _fmt(self.spacing))

    def enter(self):
        if self.step in ("count", "spacing"):
            self._ask_start()
        elif self.step == "pick":
            self._picked_done()
        else:
            self._kept = None                   # (refused: the points stay, for U)
            self._make()

    def cancel(self):
        self._make(closing=True)

    def _route(self, p):
        """The points the next click at p adds (none repeating the one before)."""
        out, last = [], self.points[-1]
        for q in self._route_raw(p):
            if G.dist(q, last) > 1e-9:
                out.append(q)
                last = q
        return out

    def _route_raw(self, p):
        a = self.points[-1]
        if self.tap_start is not None and len(self.points) == 1:
            # (off wires side by side: square off them, each wire from its own)
            across = not self.tap_start[0]
            if abs(p[0] - a[0] if across else p[1] - a[1]) < 1e-9:
                return []
            if self.straight:
                return [(p[0], a[1])] if across else [(a[0], p[1])]
            from .wires import route
            return route(a, p, across)
        if self.toward is not None and len(self.points) == 1:
            # (off a symbol's pins: the first leg leaves them square, each wire from its pin;
            # a click in line with the pins can't be reached so: nothing)
            across = abs(self.toward[1]) >= abs(self.toward[0])     # (pins one above another)
            if abs(p[0] - a[0] if across else p[1] - a[1]) < 1e-9:
                return []
            if self.straight:
                return [(p[0], a[1])] if across else [(a[0], p[1])]
            from .wires import route
            return route(a, p, across)
        h = self._heading()
        if self.straight:
            # straight across or straight up or down from the last point: no corner
            if h is None:
                h = abs(p[0] - a[0]) >= abs(p[1] - a[1])
            return [(p[0], a[1])] if h else [(a[0], p[1])]
        if h is None:
            h = self.hfirst
        if h is None:
            h = abs(p[0] - a[0]) >= abs(p[1] - a[1])
        from .wires import route
        return route(a, p, h)

    def _heading(self):
        """True (across) or False (up or down) when V or H was typed for this leg, else None."""
        if self.heading is not None and self.heading_at == len(self.points):
            return self.heading
        return None

    def _flip_for(self, pts):
        """Which side the other wires go: started on a symbol's pins, the side its other pins
        are on, whichever way the bus heads off; started anywhere else (in open space, or off
        wires side by side), wire 1 on top when it heads across and on the left when it heads
        up or down, the others below it or to its right, each corner after turning them with
        it (the owner, Dec 10 2026: "by default always keep line 1 on top (or left) and line
        3 on the bottom (or right)": his page 8 bus off another bus had L1 on the right going
        down). Which way it heads: off wires, square off them; else toward its first click
        (toward the pointer before it), so a route around a symbol doesn't turn it over. F
        turns it the other way."""
        if self.toward is None and len(pts) >= 2:
            if self.tap_start is not None:
                k = 1 if self.tap_start[0] else 0           # (square off the wires)
                up_down, d = k == 1, pts[1][k] - pts[0][k]
            else:
                q = self.first_to if self.first_to is not None and len(self.points) >= 2 \
                    else pts[-1]
                dx, dy = q[0] - pts[0][0], q[1] - pts[0][1]
                up_down = abs(dy) > abs(dx)
                d = dy if up_down else dx
            if abs(d) <= 1e-9:
                return self.flip
            # (bus_paths puts the others to the right of travel: flipped heading down, where
            # that is the left, or heading left, where it is above)
            return (d < 0) != self.flip
        if self.toward is not None and len(pts) >= 2:
            a, b = pts[0], pts[1]
            L = G.dist(a, b)
            if L > 1e-9:
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                right = uy * self.toward[0] - ux * self.toward[1]
                if abs(right) > 1e-9:
                    return (right < 0) != self.flip
        return self.flip

    def point(self, p):
        if self.step == "pick":
            self._pick(p)
            return
        if self.step != "path":
            return
        if not self.points:
            sheet = self.ctx.sheet()
            got = pin_side(sheet, p)
            what = "the symbol's pins"
            if got is None:
                ends = end_side(sheet, p)
                if ends is not None:
                    # (a bus's open end: carried on, each wire on its own layer)
                    got = ends[:2]
                    self.layers = [w.layer for w in ends[2]]
                    self.from_wires = list(ends[2])
                    what = "the bus's ends"
            if got is not None:
                line, gap = got
                self.count, self.spacing = len(line), gap
                a, z = line[0], line[-1]
                L = G.dist(a, z)
                self.toward = ((z[0] - a[0]) / L, (z[1] - a[1]) / L)
                self.side_pins = list(line)
                self.offset = (a[0] - p[0], a[1] - p[1])
                p = a                   # (the first wire from the first of its pins)
                self.ctx.message("%d wires, %s apart, from %s" % (
                    self.count, _fmt(self.spacing), what))
            else:
                tap = tap_lines(sheet, p)
                if tap is not None:
                    self.tap_start = (tap[0], tap[1])
                    self.count, self.spacing = len(tap[1]), tap[2]
                    self.ctx.message("%d wires, %s apart, one off each wire" % (
                        self.count, _fmt(self.spacing)))
            self.points = [p]
            self.base = self.last = p
            self._ask_start()
            return
        sheet = self.ctx.sheet()
        land = self._landing(sheet, p)
        clicked = p
        self._kept = (list(self.points), self.tap_end)     # (put back if _make refuses)
        self.land_pins = pin_side(sheet, p)[0] if land is not None else []
        if land is None:
            # (on or near a device: its nearest pins, wire for wire, jogging in when they are
            # spaced otherwise; the owner, 0.17.1)
            fan = self._fan(sheet, p)
            if fan is not None:
                self._make(fan)
                return
        why = self._why_not_landed(sheet, p)
        if why:
            self.ctx.message(why)
        tap = tap_lines(sheet, p) if land is None and (self.tap_start is None or
                                                       len(self.points) > 1) else None
        p = land if land is not None else (p[0] + self.offset[0], p[1] + self.offset[1])
        if G.dist(self.points[-1], p) < 1e-9:
            return
        if tap is not None:
            # (ended on wires side by side: the last leg square onto them, each wire landing
            # on its own, and the bus is done)
            a = self.points[-1]
            if len(self.points) == 1 and (self.toward is not None or
                                          self.tap_start is not None):
                new = self._route(p)            # (still leaving its pins or wires square)
            elif self.straight:
                new = [(a[0], p[1])] if tap[0] else [(p[0], a[1])]
            else:
                from .wires import route
                new = route(a, p, tap[0])
            new = [q for q in new if G.dist(q, a) > 1e-9]
            last = ([a] + new)[-2:] if new else None
            if last is not None and abs(last[0][0 if tap[0] else 1] -
                                        last[1][0 if tap[0] else 1]) > 1e-9:
                new = []                        # (it can't land square on them: a plain click)
            if new and doubles_back(self.points[-2:] + new):
                self.ctx.message(BACK_OVER)
                return
            if new:
                if len(self.points) == 1:
                    self.first_to = new[-1]     # (where the first click took it: _flip_for)
                self.points += new
                self.tap_end = (tap[0], tap[1])
                self._make()
                return
        new = self._route(p)
        if land is not None:
            # (onto a symbol's pins as many and as far apart: wire for wire, then done; the side
            # the clicked pin is on, not the first pin's: two symbols overlapping share a pin,
            # and the first pin's side was the other symbol's, the bus landing one pin over:
            # the quick battery, seed 12)
            # (routed for the pin clicked, as _landing did: from the side's first pin, shared
            # with the overlapping symbol, the route was taken as coming at that one through
            # it and dropped, and the bus went on without landing; the sweep, 0.18.2, seed
            # 708)
            got = pin_side(sheet, clicked)
            new = self._land_route(sheet, clicked, got[0]) if got is not None else None
            if new and not doubles_back(self.points[-2:] + list(new)):
                if len(self.points) == 1:
                    self.first_to = new[-1]     # (where the first click took it: _flip_for)
                self.points += new
                self._make()
                return
            new = self._route(p)
        new = self._around(new)
        if new and doubles_back(self.points[-2:] + list(new)):
            self.ctx.message(BACK_OVER)
            return
        if new and len(self.points) == 1 and \
                self._back_over_own(self._paths(self.points + list(new))):
            # (carried on from its open ends: none goes straight back over the wire it carries
            # on, a hidden corner; the battery, seed 41, step 809)
            self.ctx.message(BACK_OVER_OWN)
            return
        if not new:
            if self.toward is not None and len(self.points) == 1:
                self.ctx.message("Click off the line of the symbol's pins: the bus leaves them "
                                 "square")
            return
        hit = _through_pins(sheet, self._paths(self.points + list(new)))
        if hit is not None:
            self.ctx.message(_through_message(hit))
            return
        if self.blocked is not None:
            # (after the pins: through a pin says which pin)
            e = self.blocked
            self.ctx.message(
                "The bus can't go round %s from here with its %d wires %s apart (it would run "
                "through it): click farther from it, or Esc and start again with fewer wires "
                "(N) or closer ones (D)" % (
                    e.attrs.get("TAG") or e.block_name, self.count, _fmt(self.spacing)))
            return
        if len(self.points) == 1:
            self.first_to = new[-1]     # (where the first click took it: _flip_for)
        self.points += new
        self.base = self.last = self.points[-1]

    def text(self, s):
        k = s.strip().upper()
        if self.step != "path":
            return False
        if k == "P" and not self.points:
            self.picked = []
            self._ask_pick()
            return True
        if k == "F":
            self.flip = not self.flip
            return True
        if k in ("V", "H"):
            if self.points and len(self.points) == 1 and (self.toward is not None or
                                                          self.tap_start is not None):
                self.ctx.message("The bus leaves %s square: it goes the way they point" % (
                    "the pins" if self.toward is not None else "the wires"))
                return True
            # (typed before the start: for the first leg, from the start)
            self.heading, self.heading_at = k == "H", max(1, len(self.points))
            self.ctx.message("The bus %s from %s" % (
                "runs across" if k == "H" else "runs up or down",
                "its start" if not self.points else "this point"))
            return True
        if k == "W":
            if self.count < 3:
                self.ctx.message("Swap 1 and 3: the bus has %d wires (it takes three or more)"
                                 % self.count)
                return True
            self.swap = not self.swap
            self.ctx.message("Phases 1 and 3 swapped where the bus lands on a device's pins "
                             "(L1 on its third pin, L3 on its first)" if self.swap else
                             "Phases land in order (L1 on the first pin)")
            self._ask_start()
            return True
        if k == "S":
            self.straight = self.ctx._bus_straight = not self.straight
            self._ask_start()
            return True
        if k == "L":
            ask = getattr(self.ctx.host, "ask_bus_layers", None)
            got = ask(self.count, self.layers) if ask is not None else None
            if got:
                self.layers = self.ctx._bus_layers = list(got)
            self._ask_start()
            return True
        if k == "N" and not self.points:
            self.step = "count"
            self.ctx.prompt("Number of wires <%d>" % self.count)
            return True
        if k == "D" and not self.points:
            self._ask_spacing()
            return True
        if k == "U" and len(self.points) > 1:
            self.points.pop()
            self.base = self.last = self.points[-1]
            return True
        return False

    def _on_pins(self, paths):
        """Started on a symbol's pins: each wire starts exactly on its pin (its first leg kept
        straight), not where the spacing puts it, a hair off on a turned symbol; landed on a
        symbol's pins, each ends exactly on its pin the same way (the long battery, seed 4212:
        a turned symbol's pin at y 0.5000000000000002, the wire ending at 0.5)."""
        land = self.land_pins
        if not self.side_pins and not land:
            return paths
        out = []
        for pts in paths:
            if self.side_pins:
                pts = _start_on(pts, self.side_pins)
            if land:
                pts = list(reversed(_start_on(list(reversed(pts)), land)))
            out.append(pts)
        return out

    def _landing(self, sheet, p):
        """A click on a pin of a symbol's side with as many pins as the bus has wires, as far
        apart: where the first wire goes (onto the side's first pin: T1 lands on L1, whichever
        of its pins was clicked), or None."""
        got = pin_side(sheet, p)
        if got is None or len(got[0]) != self.count or abs(got[1] - self.spacing) > 1e-6:
            return None
        if self._land_route(sheet, p, got[0]) is None:
            return None
        return got[0][0]

    def _around(self, new):
        """The points a click adds, going round the symbols in the bus's way (the owner,
        0.16: "Bus needs to go around objects as well"): its first wire routed with room for
        the others beside it (wires.route_around, the clearance plus the bus's width), kept
        only when then none of its wires runs through a symbol; new as it is otherwise, with
        self.blocked the symbol in the way when no way round was found (point refuses the
        click then: a bus much wider than the room beside a symbol had run straight through
        it, the battery, seed 433)."""
        self.blocked = None
        if not new or not self.points or \
                not self.ctx.project.settings.get("wire_around", True) or \
                (len(self.points) == 1 and self.tap_start is not None):
            return new
        from .wires import route_around, _boxes, _crosses
        sheet = self.ctx.sheet()
        paths = self._paths(self.points + new)
        if not paths:
            return new
        bb = None
        for q in paths:
            bb = G.bbox_union(bb, G.bbox_of(q))
        k = sheet.k()
        width = max(0, self.count - 1) * self.spacing
        pad = 3.0 * k + width
        boxes = _boxes(sheet, (bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad), k)
        # (only the leg being added counts: what is drawn so far stays as it is)
        tail = [q[len(self.points) - 1:] for q in paths]
        if not boxes or not any(_crosses(q, boxes) for q in tail):
            return new
        # (tight first: the other wires may be on the outside of every turn; then the bus's
        # width kept clear on the side its other wires are on, the right of the way it goes
        # unless flipped; then all round)
        side = -1 if self._flip_for(self.points + new) else 1
        for extra, on in (((0.0, None), (width, side), (width, None)) if width > 0
                          else ((0.0, None),)):
            got = route_around(sheet, self.points[-1], new[-1], new, wire_clear(self.ctx),
                               extra, on)
            if got is new:
                continue
            if len(self.points) == 1 and getattr(self, "side_pins", None) and \
                    not _same_way(self.points[0], new[0], got[0]):
                # (a bus leaving pins or carried on from its ends leaves them square, the way
                # it was clicked: a way round turning across them ran onto its own ends,
                # the battery, seed 77)
                continue
            paths = self._paths(self.points + got)
            tail = [q[len(self.points) - 1:] for q in paths]
            if not any(_crosses(q, boxes) for q in tail) and _apart(tail):
                return got
        paths = self._paths(self.points + new)
        tail = [q[len(self.points) - 1:] for q in paths]
        self.blocked = next((e for e, bb in boxes if any(_crosses(q, [(e, bb)]) for q in tail)),
                            None)
        return new

    def _near_sides(self, sheet, p):
        """[(distance, pins, k, s)]: on a symbol the click is on or near (its drawing's box, a
        quarter inch out on paper), each run of as many pins as the bus has wires on one of its
        sides (every k-th coordinate the same; s: the side's way out, away from the drawing),
        nearest the click first (the owner, 0.17.1: "These need to connect to the nearest 3
        points on the device")."""
        from .wires import body_box
        near = 0.25 * sheet.k()
        out = []
        seen = set()
        for e in sheet.query((p[0] - near, p[1] - near, p[0] + near, p[1] + near)):
            if not isinstance(e, M.Insert) or e.defn is None or e.defn.kind != "symbol" or \
                    len(e.defn.pins) < self.count:
                continue
            bb = body_box(e)
            if bb is None or not (bb[0] - near <= p[0] <= bb[2] + near and
                                  bb[1] - near <= p[1] <= bb[3] + near):
                continue
            c = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
            for _n, q in e.pin_points():
                got = pin_side(sheet, q)
                if got is None:
                    continue
                line = got[0]
                key = tuple(sorted((round(x[0], 9), round(x[1], 9)) for x in line))
                if key in seen or len(line) < self.count:
                    continue
                seen.add(key)
                k = 0 if all(abs(x[0] - line[0][0]) <= 1e-6 for x in line) else 1
                s = 1.0 if line[0][k] >= c[k] else -1.0
                along = sorted(line, key=lambda x: x[1 - k])
                for i in range(len(along) - self.count + 1):
                    win = along[i:i + self.count]
                    mid = (sum(x[0] for x in win) / len(win), sum(x[1] for x in win) / len(win))
                    out.append((G.dist(p, mid), win, k, s))
        out.sort(key=lambda t: t[0])
        return out

    def _fan(self, sheet, p):
        """Every wire's points (the whole bus) landing on the run of pins nearest the click p
        on a side facing the bus, each wire on its own pin, wires and pins in the same order
        across: the bus comes square at the side, and where the pins are closer together or
        farther apart than its wires, each wire jogs over to its pin, nearer the pins the
        farther along they go (so none crosses another); or None. When the plain landing
        (_landing: a side of exactly the bus's pins, as far apart) can't."""
        if not self.points or self.count < 1:
            return None
        a = self.points[-1]
        g = 0.125 * sheet.k()
        n = self.count
        for _d, win, k, s in self._near_sides(sheet, p)[:12]:
            m = 1 - k
            side = win[0][k]
            h0 = 2 * g
            far = h0 + (n + 1) * g
            if (a[k] - side) * s < far - 1e-9:
                continue                # (the bus must come at the side from out in front)
            pins = sorted(win, key=lambda q: q[m])
            # the bus's first wire comes in at S; where its others come in, across, is
            # measured (they lie to one side or the other however it turned), and S moved so
            # the bus is centered on the pins: the fewest jogs
            # (started from in line with where the bus is, or with the pins' middle: whichever
            # has a way there; then centered from how its wires lie, and each way there tried)
            for start in (a[m], sum(q[m] for q in pins) / n):
                stage = [None, None]
                stage[k], stage[m] = side + s * far, start
                for _try in range(3):
                    S = tuple(stage)
                    paths = next(self._fan_mains(S, k, m), None)
                    if paths is None:
                        break
                    offs = [q[-1][m] - S[m] for q in paths]
                    want = sum(q[m] for q in pins) / n - sum(offs) / n
                    want = _grid_round(want, g, pins[0][m])
                    if abs(want - stage[m]) <= 1e-9:
                        break
                    stage[m] = want
                got = self._fan_onto(sheet, tuple(stage), pins, k, s, h0)
                if got is not None:
                    return got
        return None

    def _fan_onto(self, sheet, S, pins, k, s, h0):
        """The first way to S that, with each wire's jog onto its pin, crosses neither another
        wire of the bus nor a symbol: every wire's points, or None."""
        from .wires import _boxes, _crosses
        m = 1 - k
        n = self.count
        g = 0.125 * sheet.k()
        side = pins[0][k]
        for paths in self._fan_mains(S, k, m):
            if any(abs(q[-1][k] - S[k]) > 1e-6 for q in paths):
                continue
            order = sorted(range(n), key=lambda i: paths[i][-1][m])
            right_movers = [i for i in order if pins[order.index(i)][m] > paths[i][-1][m] + 1e-9]
            left_movers = [i for i in reversed(order)
                           if pins[order.index(i)][m] < paths[i][-1][m] - 1e-9]
            height = {}
            for rank, i in enumerate(right_movers):
                height[i] = h0 + rank * g
            for rank, i in enumerate(left_movers):
                height[i] = h0 + rank * g
            out = []
            for i in range(n):
                pin = pins[order.index(i)]
                pts = list(paths[i])
                w = pts[-1]
                if i in height:
                    v = side + s * height[i]
                    j1, j2 = [None, None], [None, None]
                    j1[m], j1[k] = w[m], v
                    j2[m], j2[k] = pin[m], v
                    pts += [tuple(j1), tuple(j2)]
                pts.append(tuple(pin))
                # (no jog that goes over and straight back along the same line: a hidden
                # corner, a dot with nothing tapped off; the battery, 0.17.5, seed 12, and a
                # 3/4" bus onto 1/2" poles)
                out.append([tuple(q) for q in M._tidy(straighten(pts))])
            if _paths_cross(out) or self._back_over_own(out):
                continue
            bb = None
            for q in out:
                bb = G.bbox_union(bb, G.bbox_of(q))
            boxes = _boxes(sheet, (bb[0] - 1, bb[1] - 1, bb[2] + 1, bb[3] + 1), sheet.k())
            tails = [q[len(self.points) - 1:] for q in out]
            if any(_crosses(q, boxes) for q in tails):
                continue
            return out
        return None

    def _back_over_own(self, paths):
        """Carried on from a bus's open ends: does any wire leave its end straight back along
        the wire it carries on (drawn over it, a hidden corner; the battery, seed 43)?"""
        from .wires import doubles_back
        for w in self.from_wires:
            for end, nxt in ((w.points[0], w.points[1]), (w.points[-1], w.points[-2])):
                for q in paths:
                    if len(q) > 1 and G.dist(q[0], end) <= 1e-9 and \
                            doubles_back([nxt, end, q[1]]):
                        return True
        return False

    def _fan_mains(self, S, k, m):
        """Every wire's points from the bus's start to S, its last leg coming square at the
        side (along k), for each way there in turn: the usual route, a Z (square on, across
        halfway, square in), across first, and the way round the symbols in between; leaving
        pins or wires it started on square, as the usual route does."""
        from .wires import route_around
        a = self.points[-1]
        sheet = self.ctx.sheet()
        first = self._route(S)
        c1 = [None, None]
        c1[m], c1[k] = S[m], a[k]
        n = self.count
        g = 0.125 * sheet.k()
        mid = _grid_round((a[k] + S[k]) / 2, g, S[k])
        z1, z2 = [None, None], [None, None]
        z1[k], z1[m] = mid, a[m]
        z2[k], z2[m] = mid, S[m]
        width = max(0, n - 1) * self.spacing
        tries = [first, [tuple(z1), tuple(z2), S], [tuple(c1), S]]
        for t in list(tries):
            if not t:
                continue
            side = -1 if self._flip_for(self.points + t) else 1
            for extra, on in ((0.0, None), (width, side)):
                got = route_around(sheet, a, S, t, wire_clear(self.ctx), extra, on)
                if got is not t:
                    tries.append(got)
        for new in tries:
            new = [q for i, q in enumerate(new) if G.dist(q, ([a] + new)[i]) > 1e-9]
            if not new:
                continue
            if len(self.points) == 1 and (self.toward is not None or
                                          self.tap_start is not None):
                # (still leaving its pins or wires square: the first leg as the usual one)
                if not first or (abs(new[0][1] - a[1]) < 1e-9) != \
                        (abs(first[0][1] - a[1]) < 1e-9):
                    continue
            last = ([a] + new)[-2]
            if abs(last[m] - S[m]) > 1e-9:
                continue                # (its last leg isn't square at the side)
            paths = self._paths(self.points + new)
            if len(paths) == n:
                self._fan_leg = (tuple(last), tuple(new[-1]))   # (for a swap: _swapped)
                yield paths

    def _land_route(self, sheet, p, pins):
        """The points that take the bus onto a side of pins wire for wire (each wire on its
        own pin, arriving square from outside the symbol): the usual route, else one with a
        corner more (a Z: leaving square and arriving square, the owner, 0.16: "will wires
        automatically snap to the correct location?"), or None."""
        for new, fault in self._land_tries(sheet, p, pins):
            if fault is None:
                return new
        return None

    def _land_tries(self, sheet, p, pins):
        """[(route, why it doesn't land or None)] for the routes onto a side of pins: the usual
        one, then the Zs. Every one that doesn't land says why (_why_not_landed shows the
        first: a bus that neither landed nor said why, seed 289 on CI)."""
        if not self.points:
            return []
        a, b = self.points[-1], pins[0]
        first = self._route(b)
        cands = [first]
        for across in (True, False):
            m = (a[0] + b[0]) / 2 if across else (a[1] + b[1]) / 2
            k = 0.125 * sheet.k()
            on = _grid_round(m, k, b[0] if across else b[1])
            if abs(on - m) < abs((b[0] - a[0]) if across else (b[1] - a[1])) / 2:
                m = on
            z = [(m, a[1]), (m, b[1]), b] if across else [(a[0], m), (b[0], m), b]
            z = [q for i, q in enumerate(z) if G.dist(q, ([a] + z)[i]) > 1e-9]
            cands.append(z)
        out = []
        square = "leaving its pins square, the bus can't come at that side square: click a " \
            "point on the way first"
        for new in cands:
            if not new:
                out.append((new, square))
                continue
            if len(self.points) == 1 and (self.toward is not None or
                                          self.tap_start is not None):
                # (still leaving its pins or wires square: the first leg as the usual one)
                if not first or (abs(new[0][1] - a[1]) < 1e-9) != \
                        (abs(first[0][1] - a[1]) < 1e-9):
                    out.append((new, square))
                    continue
            out.append((new, self._landing_fault(sheet, p, pins, new)))
        return out

    def _landing_fault(self, sheet, p, pins, new=None):
        """Why the bus, ended on a side of pins as many and as far apart as its wires, would
        still not land wire for wire, or None: its wires arrive in the other order (the symbol
        turned the other way: only the first would land, the others on nothing), or it comes
        at that side through the symbol (the side faces away). Found by hand on a 3-pole fuse
        block turned round (0.16.3)."""
        if not self.points:
            return None
        main = self.points + (self._route(pins[0]) if new is None else new)
        if len(main) < 2:
            return None
        paths = self._paths(main)
        ends = [q[-1] for q in paths]
        if len(ends) != len(pins) or any(G.dist(a, b) > 1e-6 for a, b in zip(ends, pins)):
            return "its poles run the other way from the bus's wires (wire 1 would land on " \
                "its first pin, the others on nothing): turn or flip it (Rotate, Mirror) or " \
                "come at it from its other end"
        # every wire runs the way the bus does on every leg: a turn closer to the pins than
        # the wires are apart sends the others backward, across each other (the battery, seed
        # 292: a bus landed with wire 2 crossing wire 3)
        for q in paths:
            if len(q) != len(main):
                return "the bus turns too close to the pins for its spacing: click a point " \
                    "farther out first"
            for j in range(len(q) - 1):
                u = (q[j + 1][0] - q[j][0], q[j + 1][1] - q[j][1])
                w = (main[j + 1][0] - main[j][0], main[j + 1][1] - main[j][1])
                if u[0] * w[0] + u[1] * w[1] <= 1e-9:
                    return "the bus turns too close to the pins for its spacing: click a " \
                        "point farther out first"
        a, b = main[-2], main[-1]
        if _into_symbol(sheet, p, pins[0], (a[0] - b[0], a[1] - b[1])):
            return "that side of it faces away from the bus (the wires would run " \
                "through it): come at it from the other side"
        # (and at its start: a bus leaving a symbol's pins into the symbol ran its wires
        # through it, cut under it, and left its pins bare though it said it had landed, the
        # long battery, 0.19, seed 3542)
        if _into_symbol(sheet, main[0], main[0], (main[1][0] - main[0][0],
                                                  main[1][1] - main[0][1])):
            return "it leaves its first pins through their own symbol (that side faces away " \
                "from where it goes): start from the symbol's other side, or click a point " \
                "out from the pins first"
        # (nor through another symbol's pins on the way: wired to them, 0.19.11)
        hit = _through_pins(sheet, paths)
        if hit is not None:
            return "it would run through %s's pin %s on the way: click a point that goes " \
                "round it first" % (hit[0].attrs.get("TAG") or hit[0].block_name, hit[1])
        # (nor pass something just short of joining it: the click would be refused for it, a
        # landing claimed and not made; the sweep, 0.34, seed 8303, a wire's end 0.0625" off)
        near = _bus_near_miss(sheet, paths, self.spacing if len(paths) > 1 else None)
        if near is not None:
            return "a wire of it would pass %s %s off without joining it (it would look " \
                "joined): click a point that keeps it clear first" % (near[0], _fmt(near[1]))
        over = _bus_along(sheet, paths, self.tap_start is not None)
        if over is not None:
            return BUS_ALONG_WHY % over
        return None

    def _why_not_landed(self, sheet, p):
        """A click on a symbol's side of pins that the bus can't land on wire for wire: why
        (the owner, 0.16: "the bus says why it can't land"), or None."""
        got = pin_side(sheet, p)
        if got is None or self._landing(sheet, p) is not None:
            return None
        pins, gap = got
        if len(pins) == self.count and abs(gap - self.spacing) <= 1e-6:
            tries = self._land_tries(sheet, p, pins)
            # (the usual route's reason first, else a Z's)
            faults = [f for _r, f in tries if f]
            if not faults:
                return None
            return "Not landed wire for wire: %s" % faults[0]
        what = []
        if len(pins) != self.count:
            what.append("that side has %d pins, the bus %d wires" % (len(pins), self.count))
        if abs(gap - self.spacing) > 1e-6:
            what.append("its pins are %s\" apart, the bus's wires %s\"" % (
                _fmt(gap), _fmt(self.spacing)))
        return "Not landed wire for wire: %s (N and D change the bus's count and spacing)" % \
            " and ".join(what)

    @staticmethod
    def _onto(paths, tap, at_start, main):
        """Wires side by side at the bus's start (or end): each wire's first (or last) point
        moved along its leg onto its own wire, in the order they are met along the bus's path
        (main: its points)."""
        if tap is None or len(main) < 2:
            return paths
        across, lines = tap
        k = 1 if across else 0          # (the coordinate the lines differ in)
        # (from the start: the farthest back first; at the end: the first met)
        going = main[1][k] - main[0][k] if at_start else main[-1][k] - main[-2][k]
        order = sorted(lines, reverse=going < 0)
        out = []
        for i, pts in enumerate(paths):
            pts = list(pts)
            if len(pts) >= 2:
                a, b = (pts[0], pts[1]) if at_start else (pts[-1], pts[-2])
                if abs(a[1 - k] - b[1 - k]) < 1e-9:            # (a leg square to them)
                    if i < len(order):
                        q = list(a)
                        q[k] = order[i]
                        if at_start:
                            pts[0] = tuple(q)
                        else:
                            pts[-1] = tuple(q)
            out.append([tuple(q) for q in M._tidy(pts)])
        return [p for p in out if len(p) >= 2]

    def _paths(self, pts):
        paths = self._on_pins(bus_paths(pts, self.count, self.spacing, self._flip_for(pts)))
        paths = self._onto(self._onto(paths, self.tap_start, True, pts), self.tap_end, False,
                           pts)
        self._among = len(pts) >= 2 and (_turns_among(paths, self.tap_start, True) or
                                         _turns_among(paths, self.tap_end, False))
        if self.ctx.project.settings.get("wire_lead", False):
            paths = [bus_leads(self.ctx.sheet(), q) for q in paths]
        return paths

    def _make(self, fan=None, closing=False):
        made = 0
        if self.step == "path" and (len(self.points) >= 2 or fan):
            paths = fan if fan else self._paths(self.points)
            sheet = self.ctx.sheet()
            project = self.ctx.project
            # (landed: on the pins it was clicked on, wire for wire, or fanned onto them)
            landed = bool(fan) or bool(self.land_pins and paths and G.dist(
                paths[0][-1], self.land_pins[0]) <= 1e-6)
            if self.swap and landed:
                got = self._swapped(paths, self._fan_leg if fan else self.points[-2:])
                if got is None:
                    self.ctx.message(SWAP_ROOM % _fmt(4 * SWAP_STEP * sheet.k()))
                    if closing:
                        self.finish()
                        return
                    self._put_back()
                    return
                paths = got
            elif self.swap and not closing:
                self.ctx.message("Phases 1 and 3 swap only where the bus lands on a device's "
                                 "pins: these wires are in order")
            hit = _through_pins(sheet, paths)
            back = hit is None and self._back_over_own(paths)
            # (turned into its own band, one wire ending on the next: a carried-on bus of four
            # whose corner was clicked two wires in, the battery, 0.32, seed 6204)
            into = hit is None and not back and _ends_on_each_other(paths)
            near = None if hit is not None or back or into else \
                _bus_near_miss(sheet, paths, self.spacing if len(paths) > 1 else None)
            over = None if hit is not None or back or into or near is not None else \
                _bus_along(sheet, paths, self.tap_start is not None)
            # (its corner among the wires side by side it starts or ends on: said only when
            # nothing more particular is, a wire along one of them say)
            among = hit is None and not back and not into and near is None and \
                over is None and not fan and self._among
            if among:
                self.ctx.message(BUS_AMONG)
                if closing:
                    self.finish()               # (Esc: nothing drawn)
                    return
                self._put_back()
                return
            if hit is not None or back or into or near is not None or over is not None:
                # (back over the wires it carries on, whichever way it was drawn: onto wires
                # side by side too; the battery, 0.22.4, seed 468)
                self.ctx.message(_through_message(hit) if hit is not None else
                                 BACK_OVER_OWN if back else BUS_INTO_ITSELF if into else
                                 BUS_NEAR_MISS % (near[0], _fmt(near[1])) if near is not None
                                 else BUS_ALONG % over)
                if closing:
                    self.finish()               # (Esc: nothing drawn)
                    return
                self._put_back()
                return
            # (left at the WIRES layer: the current wire layer, as a wire's)
            default = self.layers == ["WIRES"]
            chosen = self.layers if not default else [wire_layer(self.ctx)]
            layers = bus_layer_list(chosen, len(paths))
            if default:
                # (left at the default: each wire that taps or carries on another takes its
                # layer, as a wire does, 0.19.7; a layer picked for the bus is kept)
                layers = [new_wire_layer(self.ctx, sheet, q, warn=True, say=False)
                          for q in paths]
            with self.ctx.edit("Bus") as ed:
                for pts, layer in zip(paths, layers):
                    if layer not in project.layers:
                        ed.layer(layer, None, M.Layer(
                            layer, WIRE_LAYER_COLORS.get(layer, "#ff3030"),
                            wire_color=WIRE_COLOR_NAMES.get(layer, "")).to_dict())
                    w = ed.add(sheet, M.Wire(pts, layer=layer))
                    made += 1
                    if _cleanup_on(self.ctx):
                        from .wires import tidy_new
                        tidy_new(ed, sheet, w)
        if made:
            self.ctx.message("Bus of %d wires" % made)
            _flag_misses(self.ctx, [q for pts in paths for q in (pts[0], pts[-1])])
        self.finish()

    def _put_back(self):
        """A landing refused: the bus as it was before the click (U and clicks go on)."""
        kept = getattr(self, "_kept", None)
        if kept is not None:
            self.points, self.tap_end = list(kept[0]), kept[1]
            self.base = self.last = self.points[-1]
            self._kept = None
        self.land_pins = []
        self._ask_start()

    def _swapped(self, paths, leg):
        """The landing's wires with phases 1 and 3 swapped (W): wire 1 over to the third pin's
        lane and wire 3 to the first's, just before the pins (or before the jogs onto them),
        on the last straight leg of the bus (leg: its last two points, the first wire's), in
        square steps a grid step apart: wire 3 across to the first lane, wire 1 out to a lane
        of its own beside the first, past it and back across to the third, so no two wires
        lie on each other and every crossing is a plain cross, no joint. None when the leg
        is too short for it (it needs four grid steps of straight run)."""
        if leg is None or len(leg) < 2 or len(paths) < 3:
            return None
        c, e = leg[-2], leg[-1]
        L = G.dist(c, e)
        g = SWAP_STEP * self.ctx.sheet().k()
        if L < 1e-9:
            return None
        t = ((e[0] - c[0]) / L, (e[1] - c[1]) / L)     # (the way the bus goes)
        n = (t[1], -t[0])

        def on(path, q):
            return any(G.dist_to_segment(q, a, b) <= 1e-6 for a, b in zip(path, path[1:]))
        if not on(paths[1], (e[0] + n[0] * self.spacing, e[1] + n[1] * self.spacing)):
            n = (-n[0], -n[1])

        def z(lane, h):
            return (e[0] + n[0] * lane * self.spacing - t[0] * h,
                    e[1] + n[1] * lane * self.spacing - t[1] * h)
        top = 4 * g
        seg = []
        for i in range(3):
            p = paths[i]
            j = next((j for j in range(len(p) - 1)
                      if G.dist_to_segment(z(i, 0.0), p[j], p[j + 1]) <= 1e-6 and
                      G.dist_to_segment(z(i, top), p[j], p[j + 1]) <= 1e-6), None)
            if j is None:
                return None
            seg.append(j)
        a, b = paths[0], paths[2]
        ja, jb = seg[0], seg[2]
        one = a[:ja + 1] + [z(0, 3 * g), z(-1, 3 * g), z(-1, g), z(2, g), z(2, 0.0)] + \
            b[jb + 1:]
        three = b[:jb + 1] + [z(2, 2 * g), z(0, 2 * g), z(0, 0.0)] + a[ja + 1:]
        out = list(paths)
        out[0] = [tuple(q) for q in M._tidy(one)]
        out[2] = [tuple(q) for q in M._tidy(three)]
        return out

    def preview(self, p):
        if self.step == "pick":
            # (each pin picked so far shown by a short stub leaving it, out of the symbol)
            out = []
            for e, _n, q in self.picked:
                bb = e.bbox()
                cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
                dx, dy = q[0] - cx, q[1] - cy
                if abs(dx) >= abs(dy):
                    end = (q[0] + (0.25 if dx >= 0 else -0.25), q[1])
                else:
                    end = (q[0], q[1] + (0.25 if dy >= 0 else -0.25))
                out.append(M.Wire([q, end]))
            return out
        if self.step != "path":
            return []
        if not self.points:
            got = pin_side(self.ctx.sheet(), p)
            if got is not None:
                return [M.Wire([q, (q[0] - 0.25, q[1])]) for q in got[0]]
            return [M.Wire(q) for q in bus_paths([p, (p[0] + 0.25, p[1])], self.count,
                                                 self.spacing, self.flip)]
        sheet = self.ctx.sheet()
        land = self._landing(sheet, p)
        if land is not None:
            # (the side of the pin pointed at, as the click takes it; near one, the first's)
            at = p if pin_side(sheet, p) is not None else land
            got = pin_side(sheet, at)
            new = self._land_route(sheet, at, got[0]) if got is not None else None
            if new:
                main = self.points + new
                paths = self._paths(main)
                if self.swap:
                    paths = self._swapped(paths, main[-2:]) or paths
                return [M.Wire(q) for q in paths]
        else:
            fan = self._fan(sheet, p)
            if fan is not None:
                if self.swap:
                    fan = self._swapped(fan, self._fan_leg) or fan
                return [M.Wire(q) for q in fan]
        p = land if land is not None else (p[0] + self.offset[0], p[1] + self.offset[1])
        pts = self.points + self._around(self._route(p))
        return [M.Wire(q) for q in self._paths(pts)]


SWAP_STEP = 0.125           # (a phase swap's steps apart, on paper: BusCmd._swapped)
SWAP_ROOM = "Swap 1 and 3: the bus needs %s\" of straight run before the pins to cross its " \
    "wires over: click a point farther out first, or W to land in order"


class MakeBlockCmd(Command):
    """BLOCK: selected objects become a symbol or footprint in your library: base point, the
    details (name, kind...), then for a symbol its pins in order and where its tag goes, for a
    footprint where its label goes."""
    name, title = "BLOCK", "Make block"
    selects = True
    repeatable = False

    def begin(self):
        self.ents = [e for e in _selected(self.ctx)]
        self.step = "base"
        self.ctx.prompt("Specify base point (the point the block is placed by)")

    def point(self, p):
        if self.step == "base":
            self.base_pt = self.base = self.last = p
            details = self.ctx.host.ask_block_details(self.ents)
            if details is None:
                self.finish()
                return
            self.details = details
            if details["kind"] == "symbol":
                self.pins = []
                self.step = "pins"
                self._pin_prompt()
            else:
                # (the owner, 0.34.11: a new footprint's label in the middle meant going back
                # into Edit block every time to move it)
                self.step = "tag"
                self.ctx.prompt("Pick where the label goes (Enter: above the footprint)")
        elif self.step == "pins":
            self.pins.append(p)
            self._pin_prompt()
        elif self.step == "tag":
            self._make(p)

    def _pin_prompt(self):
        names = self.details.get("pin_names") or []
        n = len(self.pins)
        nxt = names[n] if n < len(names) else str(n + 1)
        self.ctx.prompt("Pick pin %s, where a wire attaches (Enter when all are picked)" % nxt)

    def enter(self):
        if self.selecting():
            return Command.enter(self)
        if self.step == "pins":
            self.step = "tag"
            self.ctx.prompt("Pick where the tag goes (Enter: above the symbol)")
        elif self.step == "tag":
            self._make(None)
        else:
            self.finish()

    def _make(self, tag_pt):
        d = self.details
        bx, by = self.base_pt
        ents = []
        for e in self.ents:
            if isinstance(e, M.Insert):
                parts = e.exploded()
            else:
                parts = [e]
            for q in parts:
                c = q.moved(-bx, -by)
                c.id = None
                c.layer = "0"           # (its own color kept: own_colors, 0.25)
                ents.append(c)
        names = d.get("pin_names") or []
        pins = []
        for i, p in enumerate(getattr(self, "pins", [])):
            pins.append({"name": names[i] if i < len(names) else str(i + 1),
                         "pos": (p[0] - bx, p[1] - by)})
        defn = M.BlockDef(d["name"], d["kind"], ents, pins, None, 0.1, d.get("category", ""),
                          d.get("description", ""), d.get("role", "device"),
                          d.get("contact", ""), d.get("prefix", ""),
                          wiring=d.get("wiring", ""), manufacturer=d.get("manufacturer", ""),
                          family=d.get("family", ""), series=d.get("series", ""),
                          catalog=d.get("catalog", ""),
                          show_pins=bool(d.get("show_pins", False)),
                          own_colors=any(c.color is not None for c in ents),
                          phases=d.get("phases", ""),
                          no_fp=d["kind"] == "symbol" and bool(d.get("no_fp", False)),
                          pass_layer=d.get("pass_layer", "") if d["kind"] == "symbol" else "")
        if tag_pt is not None:
            defn.tag_pos = (tag_pt[0] - bx, tag_pt[1] - by)
        elif d["kind"] == "symbol":
            x0, _y0, x1, y1 = defn.extents()
            defn.tag_pos = ((x0 + x1) / 2, y1 + 0.06)
        else:
            defn.tag_pos = self._label_above(defn)
        if d["kind"] == "footprint":
            on = self._rail_under(defn)
            if on is not None:
                defn.rail_pos = (on[0] - bx, on[1] - by)
        if not self.ctx.host.save_block_to_library(defn):
            self.finish()
            return
        if d.get("replace", True):
            sheet = self.ctx.sheet()
            project = self.ctx.project
            with self.ctx.edit("Make block") as ed:
                # (the project's block of that name and kind replaced: a symbol of the name a
                # new footprint has stays a symbol, the footprint kept as "name (footprint)")
                got = M.project_block(project, defn.name, defn.kind)
                pname = got.name if got is not None else M.project_block_name(
                    project, defn.name, defn.kind)
                ed.block(M.renamed_block(defn, pname))
                for e in self.ents:
                    ed.remove(sheet, e.id)
                # (a device's copy tagged as Insert tags one: CR601 and its hidden id; up to
                # 0.25 it had neither, so nothing could link to it as its device)
                from . import tags
                pdef = project.blocks[pname]
                ins = M.Insert(
                    pname, self.base_pt, defn=pdef,
                    attrs=tags.new_attrs(project, sheet, pdef, {}),
                    tag_h=project.settings.get("tag_height") *
                    project.text_factor(sheet, defn=pdef) if pdef.kind == "symbol" else None,
                    layer=self.ents[0].layer if self.ents else "0")
                show = M.label_to_start(project.settings, pdef)
                if pdef.kind == "footprint" and show:
                    # (its label as a footprint placed shows it: its tag to start, "?" until
                    # it has one; Project properties, New footprints show)
                    ins = ins.copy(label=show, tag_h=self._label_h(pdef))
                ins = ed.add(sheet, ins)
            self.ctx.set_selection({ins.id})
        self.ctx.message("Saved %s %s to your library" % (
            "symbol" if d["kind"] == "symbol" else "footprint", defn.name))
        self.finish()

    def _label_h(self, defn=None):
        """A footprint label's height on this sheet (Panel settings' size on paper), for a
        copy of block defn (its text's rule, Project.text_factor)."""
        return float(self.ctx.project.settings.get("fp_label_height", 0.08)) * \
            self.ctx.project.text_factor(self.ctx.sheet(), defn=defn)

    def _label_above(self, defn):
        """A footprint's label spot to start (Enter): just above the middle of its top edge,
        in the block's coordinates."""
        x0, _y0, x1, y1 = defn.extents()
        return ((x0 + x1) / 2, y1 + 0.75 * self._label_h(defn))

    def _rail_under(self, defn):
        """Where the DIN rail under the drawing crosses it, on the sheet: the middle of the
        drawing taken square onto the centerline of a rail (not one of the objects made into
        the block) that runs across the drawing's box, the nearest when several; None with no
        rail there. The block's rail point then sits where the rail was, and the part lands
        on a rail as it was drawn on one (the owner, 0.34.11: its middle wasn't the rail's)."""
        bx, by = self.base_pt
        m = defn.middle()
        m = (m[0] + bx, m[1] + by)
        x0, y0, x1, y1 = defn.extents()
        box = (x0 + bx, y0 + by, x1 + bx, y1 + by)
        mine = {e.id for e in self.ents}
        best = None
        for e in self.ctx.sheet().query(box):
            if not isinstance(e, M.Rail) or e.id in mine:
                continue
            (ux, uy), (nx, ny) = e.axes()
            vx, vy = m[0] - e.p1[0], m[1] - e.p1[1]
            s, t = vx * ux + vy * uy, vx * nx + vy * ny
            if s < 0 or s > e.length():
                continue
            q = (m[0] - nx * t, m[1] - ny * t)
            if not (box[0] <= q[0] <= box[2] and box[1] <= q[1] <= box[3]):
                continue
            if best is None or abs(t) < best[0]:
                best = (abs(t), q)
        return best[1] if best is not None else None


PAIR_LIST, PAIR_PICK = "*LIST", "*PICK"     # (an arrow's pairing buttons: no name is either)


class SaveCircuitCmd(Command):
    """Save circuit: the selected objects (symbols, wires, text, a ladder...) kept in the
    library as a circuit to place again whole (Insert circuit...): its base point (Enter: the
    lower left corner of what is selected, on the grid of its pins: circuits.corner), then its
    name and category (circuits.py)."""
    name, title = "SAVECIRCUIT", "Save circuit"
    selects = True
    repeatable = False

    def begin(self):
        self.ents = _selected(self.ctx)
        if not self.ents:
            self.finish()
            return
        self.ctx.prompt("Specify base point (the point the circuit is placed by; Enter: its "
                        "lower left corner)")

    def enter(self):
        if self.selecting():
            return Command.enter(self)
        from .circuits import corner
        # (on the grid of 1/8" on paper)
        self.point(corner(self.ents, self.ctx.sheet().k() / 8.0))

    def point(self, p):
        self.base = p
        host = getattr(self.ctx, "host", None)
        if host is not None and hasattr(host, "save_circuit_from"):
            host.save_circuit_from(self.ents, p)
        self.finish()


class InsertCircuitCmd(Command):
    """Place a saved circuit (Insert circuit...) by its base point: R turns it 90 degrees, S
    gives it a scale. One undoable step: its devices retagged for this sheet, its contacts
    linked to its own devices' new copies, its wires numbered as this sheet's
    (circuits.place)."""
    name, title = "INSERTCIRCUIT", "Insert circuit"
    repeatable = True       # (Enter: the same circuit again)

    def __init__(self, ctx, circuit):
        super().__init__(ctx)
        self.repeat_args = (circuit,)
        self.circuit = circuit
        self.angle, self.scale = 0.0, 1.0
        self.asking_scale = False
        self._shown = None              # ((angle, scale, revision), objects around (0, 0))

    def begin(self):
        self._ask()

    def _ask(self):
        if self.asking_scale:
            self.ctx.prompt("Scale factor <%g>" % self.scale)
            return
        self.ctx.prompt("Specify insertion point for circuit %s" % self.circuit.name,
                        [("Rotate 90", "R"), ("Scale", "S")])

    def text(self, s):
        k = s.strip().upper()
        if self.asking_scale:
            return False
        if k == "R":
            from .circuits import turned
            self.angle = turned(self.angle)
            return True
        if k == "S":
            self.asking_scale = True
            self._ask()
            return True
        return False

    def number(self, v):
        if not self.asking_scale:
            return False
        from .circuits import fits
        if fits(v):
            self.scale = float(v)
            self.asking_scale = False
            self._ask()
        else:
            self.ctx.message("A scale from 0.001 to 1000")
        return True

    def enter(self):
        if self.asking_scale:
            self.asking_scale = False       # (Enter: the scale as it was)
            self._ask()
            return
        self.finish()

    def _around(self):
        """The circuit turned and scaled as it is now, around (0, 0) (kept while those and
        the project stay the same: a mouse move only slides it)."""
        key = (self.angle, self.scale, self.ctx.project.revision)
        if self._shown is None or self._shown[0] != key:
            from .circuits import preview
            self._shown = (key, preview(self.ctx.project, self.circuit, (0.0, 0.0), self.angle,
                                        self.scale))
        return self._shown[1]

    def shift(self, p):
        """(objects, dx, dy): the preview slid to p (drawn once, not rebuilt per move)."""
        if self.asking_scale:
            return None
        self.from_pt = p                # (the view's rubber band line: none, it ends here)
        return self._around(), p[0], p[1]

    def preview(self, p):
        return []

    def point(self, p):
        if self.asking_scale:
            return
        from .circuits import place
        sheet = self.ctx.sheet()
        with self.ctx.edit("Insert circuit %s" % self.circuit.name) as ed:
            made = place(ed, self.ctx.project, sheet, self.circuit, p, self.angle, self.scale)
            _cut_under(self.ctx, ed, sheet, made)
        self.ctx.set_selection({e.id for e in made if e.id in sheet.entities})
        self.ctx.message("Circuit %s placed: %d object(s)" % (self.circuit.name, len(made)))
        self.finish()


class InsertUdtCmd(InsertCircuitCmd):
    """Place a UDT (Insert UDT...) with the choices and values picked for it, by its base
    point: R turns it 90 degrees, S gives it a scale. One undoable step: its members placed
    as a circuit's are, then kept together as a placed UDT (udts.place)."""
    name, title = "INSERTUDT", "Insert UDT"

    def __init__(self, ctx, udt, choices=None, values=None, strip=None):
        super().__init__(ctx, udt.circuit(choices))
        self.repeat_args = (udt, choices, values, strip)
        self.udt, self.choices, self.values = udt, choices, values
        self.strip = strip      # (its terminals' strip: a tag, "" none yet, None not asked)

    def _ask(self):
        if self.asking_scale:
            return InsertCircuitCmd._ask(self)
        self.ctx.prompt("Specify insertion point for UDT %s" % self.udt.name,
                        [("Rotate 90", "R"), ("Scale", "S")])

    def point(self, p):
        if self.asking_scale:
            return
        from .udts import STRIP_SETTING, place
        sheet = self.ctx.sheet()
        project = self.ctx.project
        with self.ctx.edit("Insert UDT %s" % self.udt.name) as ed:
            _gid, made = place(ed, project, sheet, self.udt, p, self.angle,
                               self.scale, self.choices, self.values, self.strip or "")
            _cut_under(self.ctx, ed, sheet, made)
            if self.strip is not None and project.settings.get(STRIP_SETTING, "") != \
                    self.strip:
                # (the project's last choice of strip: offered first at the next insert)
                ed.project_settings({STRIP_SETTING: self.strip})
        self.ctx.set_selection({e.id for e in made if e.id in sheet.entities})
        self.ctx.message("UDT %s placed: %d object(s); UDT properties... changes its "
                         "choices, values and ratings" % (self.udt.name, len(made)))
        self.finish()


class MakeUdtCmd(SaveCircuitCmd):
    """Make UDT: the selected objects made a UDT (a circuit type with choices, optional parts
    and ratings): its base point (Enter: the lower left corner of what is selected), then
    the UDT editor."""
    name, title = "MAKEUDT", "Make UDT"

    def begin(self):
        self.ents = _selected(self.ctx)
        if not self.ents:
            self.finish()
            return
        self.ctx.prompt("Specify base point (the point the UDT is placed by; Enter: its "
                        "lower left corner)")

    def point(self, p):
        host = getattr(self.ctx, "host", None)
        if host is not None and hasattr(host, "make_udt_from"):
            host.make_udt_from(self.ents, p)
        self.finish()


class InsertCmd(Command):
    """Place a symbol or footprint (from the Library panel): pick where; R turns it 90
    degrees, F flips it side to side, V upside down. A symbol with pins is held by its first pin (L1, 1, A1...), so the
    point picked is where that pin lands, on the pin or wire it is to join (the owner: a 3-pole
    fuse grabbed by its middle met the disconnect's pins with its middle); B moves the hold to
    the next pin, then the block's own base point. A contact then asks which device it belongs
    to: a typed tag takes that device (the nearest one with its prefix is offered as a
    button), L lists them, P picks it on the drawing; Enter places it on its own."""
    name, title = "INSERT", "Insert"
    repeatable = True       # (Enter: the same symbol again, the owner, 0.16)

    def __init__(self, ctx, defn, attrs=None):
        super().__init__(ctx)
        # (as given: a repeat starts from these again, its tag and links worked out anew)
        self.repeat_args = (defn, dict(attrs or {}))
        self.defn, self.attrs = defn, dict(attrs or {})
        if getattr(defn, "manufacturer", "") and not self.attrs.get("MFR"):
            # the block says who makes it: the copy's MFR, as a part's would (a part's own
            # manufacturer, given in attrs, wins)
            self.attrs["MFR"] = defn.manufacturer
        if getattr(defn, "catalog", "") and not self.attrs.get("CAT"):
            self.attrs["CAT"] = defn.catalog         # (its catalog number, as a part's)
        self.angle, self.mirror = 0.0, False
        # where the block is held: its pins in order, then its own base point (None)
        self.holds = [(p["name"], p["pos"]) for p in defn.pins] + [(None, (0.0, 0.0))] \
            if defn.kind == "symbol" and defn.pins else [(None, (0.0, 0.0))]
        self.hold = 0
        self.pending = None             # a contact's point, waiting for its device
        self.cands = []
        self.footprint_of = False       # (the device asked for is a footprint's)
        self.link_name = None           # an off-sheet connector's name offered
        self.placed_mirror = None       # flipped as placed (_fit), once a point is picked
        self.by_hand = False            # turned or flipped by hand (R, F, V): kept as typed
        self.slot_wait = None           # a PLC module's footprint: (point, attrs, device)
        self.slot = None                # its slot as answered (None: the module's left as is)
        self.slot_asked = False         # (asked once a placing)
        self.prefix_wait = None         # a device with no tag prefix: (point, attrs)
        self.prefix_asked = False
        self.new_prefix = None          # the prefix typed for it (None: placed with no tag)

    def begin(self):
        self._ask()

    def _ask(self):
        name = self.holds[self.hold][0]
        opts = [("Rotate 90", "R"), ("Flip horizontal", "F"), ("Flip vertical", "V")]
        if len(self.holds) > 1:
            nxt = self.holds[(self.hold + 1) % len(self.holds)][0]
            opts.append(("Base point: %s" % ("pin " + nxt if nxt else "center"), "B"))
        self.ctx.prompt("Specify insertion point for %s%s" % (
            self.defn.name, " (where pin %s goes)" % name if name else ""), opts)

    def origin(self, p, mirror=None, angle=None):
        """The block's insertion point for its hold (a pin, or its base point) at p, as it is
        turned and flipped now (or flipped as mirror says, turned as angle says)."""
        q = self.holds[self.hold][1]
        if q == (0.0, 0.0):
            return p
        w = M.Insert(self.defn.name, (0.0, 0.0), self.angle if angle is None else angle, 1.0,
                     self.mirror if mirror is None else mirror, {}, self.defn).to_world(q)
        return (p[0] - w[0], p[1] - w[1])

    def _tee_fit(self, p):
        """(insertion point, angle) of a strip's terminal (a 2-pin symbol numbered on a strip)
        picked on or near a junction of wires (a tee, or a + joined with a dot), or None: its
        middle (the circle) exactly on the junction, in the dot's place, and every wire there
        landing on it, none cut (the owner, Dec 1 2026; it replaces 0.31.1's pin on the tee,
        the branch cut beside it). Turned along the run, the way nearer the way it points now;
        turned or flipped by hand first (R, F, V), as turned. Near: a junction within the
        terminal's length of the point picked (the nearest)."""
        d = self.defn
        if d.kind != "symbol" or len(d.pins) != 2 or \
                not any(a.get("attr") == "TERM" for a in d.attr_texts):
            return None
        from .wires import TOL, junction_ways, run_way
        a0, b0 = d.pins[0]["pos"], d.pins[1]["pos"]
        mid = ((a0[0] + b0[0]) / 2.0, (a0[1] + b0[1]) / 2.0)
        flat = M.Insert(d.name, (0.0, 0.0), 0.0, 1.0, self.mirror, {}, d)
        fa, fb = flat.to_world(a0), flat.to_world(b0)
        reach = G.dist(fa, fb)
        if reach <= TOL:
            return None
        sheet = self.ctx.sheet()
        near = [(0.0, p)]
        r = reach + TOL
        for e in sheet.query((p[0] - r, p[1] - r, p[0] + r, p[1] + r)):
            if isinstance(e, M.Wire):
                for q in (e.points[0], e.points[-1]):
                    if TOL < G.dist(p, q) <= r:
                        near.append((G.dist(p, q), tuple(q)))
        near.sort()
        for _d, j in near:
            if junction_ways(sheet, j) is not None:
                break
        else:
            return None
        turn = self.angle
        k = run_way(sheet, j)
        if k is not None and not self.by_hand:
            base = math.degrees(math.atan2(fb[1] - fa[1], fb[0] - fa[0]))
            want = math.degrees(math.atan2(k[1], k[0]))
            turns = [round((want - base) % 360.0, 9) % 360.0,
                     round((want + 180.0 - base) % 360.0, 9) % 360.0]
            turn = min(turns, key=lambda t: (min(abs(t - self.angle), 360 - abs(t - self.angle)),
                                             t))
        if self.by_hand:
            w = M.Insert(d.name, (0.0, 0.0), turn, 1.0, self.mirror, {}, d).to_world(mid)
            return (j[0] - w[0], j[1] - w[1]), turn
        # (either way along the run, the one whose tag and number lie on fewer wires: the
        # owner, Dec 2026, a terminal on the right of the ladder had its tag over the rungs)
        from .tagside import clearest
        tag_h = self.ctx.project.settings.get("tag_height") * \
            self.ctx.project.text_factor(sheet, defn=d)
        cands = []
        for t in (turn, (turn + 180.0) % 360.0):
            w = M.Insert(d.name, (0.0, 0.0), t, 1.0, self.mirror, {}, d).to_world(mid)
            at = (j[0] - w[0], j[1] - w[1])
            cands.append((M.Insert(d.name, at, t, 1.0, self.mirror, self._ghost_attrs() or
                                   self.attrs, d, tag_h), (at, t)))
        return clearest(sheet, cands)[1]

    def _landed(self, sheet, q, tol=1e-6):
        """A pin at q would join something: a wire through or ending at q, or a pin there."""
        for e in sheet.query_point(q, tol):
            if isinstance(e, M.Wire):
                if any(G.dist_to_segment(q, a, b) <= tol
                       for a, b in zip(e.points, e.points[1:])):
                    return True
            elif isinstance(e, M.Insert) and any(G.dist(q, r) <= tol
                                                 for _n, r in e.pin_points()):
                return True
        return False

    def _fit(self, p):
        """Where it goes for a point picked (the insertion point), whether it is flipped and
        its angle: as turned and flipped, unless flipped the other way more of its pins land
        on wires or pins (the owner, 0.16: "I want to be able to orient it either direction
        and still connect to wires or devices properly": a 3-pole symbol turned to run down a
        vertical bus had its poles off the bus, only L1 on it); a strip's terminal held at a
        tee turned along its branch, a pin on the junction (_tee_fit)."""
        here = self.mirror
        d = self.defn
        got = self._tee_fit(p)
        if got is not None:
            return got[0], here, got[1]
        if d.kind != "symbol" or len(d.pins) < 3 or self.holds[self.hold][0] is None:
            return self.origin(p), here, self.angle
        sheet = self.ctx.sheet()

        def count(m):
            ins = M.Insert(d.name, self.origin(p, m), self.angle, 1.0, m, {}, d)
            return sum(1 for _n, q in ins.pin_points() if self._landed(sheet, q))
        if count(not here) > count(here):
            here = not here
        return self.origin(p, here), here, self.angle

    def text(self, s):
        k = s.strip().upper()
        if self.slot_wait is not None:
            return self._slot_typed(k)
        if self.prefix_wait is not None:
            return self._prefix_typed(k)
        if self.pending is not None and self.link_name is not None:
            # (paired with a chosen one, from a list or clicked on any sheet: the owner,
            # 0.18.5, "AutoCAD allows for specific ones, but I have to tell it where it is, by
            # either selecting it from a drop down or navigating to the sheet and clicking")
            host = getattr(self.ctx, "host", None)
            if k == PAIR_LIST:
                pick = getattr(host, "pick_connector", None)
                got = pick(self._pair_candidates()) if pick is not None else None
                if got is not None:
                    self._pair_with(got[1])
                return True
            if k == PAIR_PICK and host is not None and hasattr(host, "pick_device_for"):
                return self._pick_pair_on_drawing(host)
            self._place(self.pending, dict(self.attrs, TAG=k))
            return True
        if self.pending is not None:
            from . import strips, tags
            host = getattr(self.ctx, "host", None)
            if k == "P" and host is not None and hasattr(host, "pick_device_for"):
                # (picked on the drawing, on any sheet: placed once it is)
                return self._pick_on_drawing(host)
            if k == "L":
                pick = getattr(self.ctx.host, "pick_parent", None)
                got = pick(self.cands) if pick is not None else None
                if got is not None:
                    self._place(self.pending, self._link(got[1]))
                return True
            if self.footprint_of and k == "N":
                self._place(self.pending, self.attrs)       # (none: a footprint of its own)
                return True
            got = tags.find_tag(self.ctx.project, k)
            term = self._terminal_of(k) if got is None and (
                self.footprint_of or self._is_terminal()) else None
            alone = got is None and term is None and self._numbered_terminal() and (
                strips.looks_like_strip(k, self.defn) or
                strips.held(self.ctx.project, self.defn.kind == "footprint", k))
            if got is not None:
                self._place(self.pending, self._link(got[1]))
            elif term is not None and term[0] is not None:
                # (a terminal block's footprint: TB1-4 typed, terminal 4 of strip TB1, 0.28; a
                # terminal so typed too, 0.31.1)
                attrs = self._number_checked(dict(self._link(term[0]), TERM=term[1]))
                if attrs is not None:
                    self._place(self.pending, attrs)
            elif term is not None:
                # (no Terminal strip of that tag: the strip goes by its tag, 0.31.1)
                attrs = self._number_checked(dict(
                    {x: y for x, y in self.attrs.items() if x != "PARENT"},
                    TAG=term[2], TERM=term[1]))
                if attrs is not None:
                    self._place(self.pending, attrs)
                    self.ctx.message("No Terminal strip is tagged %s: terminal %s of strip %s, "
                                     "by its tag" % (term[2], attrs["TERM"], term[2]))
            elif alone:
                # (a strip's tag alone, TB902, no Terminal strip so tagged: the strip goes by
                # its tag, and the terminal takes its lowest free number; the owner, Dec 7
                # 2026: "I would like terminal numbers to automatically choose the next one
                # available")
                tag = k.strip().upper()
                num = strips.free_number(self.ctx.project, self.defn.kind == "footprint", tag)
                self._place(self.pending, dict(
                    {x: y for x, y in self.attrs.items() if x != "PARENT"}, TAG=tag, TERM=num))
                self.ctx.message("No Terminal strip is tagged %s: terminal %s of strip %s, by "
                                 "its tag (its lowest free number)" % (tag, num, tag))
            elif self.footprint_of:
                self._place(self.pending, dict(self.attrs, TAG=k))
                self.ctx.message("No device is tagged %s: the footprint shows it, linked to "
                                 "none" % k)
            else:
                # no device has that tag yet: the contact keeps it and links itself to the
                # device that gets it
                self._place(self.pending, dict(self.attrs, TAG=k))
                self.ctx.message("No device is tagged %s yet: the contact links to it once "
                                 "one is" % k)
            return True
        if k == "R":
            self.angle = (self.angle + 90.0) % 360.0
            self.by_hand = True
            return True
        if k in ("F", "V"):
            self.by_hand = True
            # flipped as it is on the drawing, however turned (the owner, 0.17: "Symbols need
            # to be able to flip horizontally and vertically when inserting"). A copy's mirror
            # turns it upside down before its angle turns it: turned a, upside down again is
            # turned -a; left and right swapped is turned 180 - a (until 0.17, F was only the
            # mirror: upside down when not turned)
            self.mirror = not self.mirror
            self.angle = ((180.0 if k == "F" else 0.0) - self.angle) % 360.0
            return True
        if k == "B" and len(self.holds) > 1:
            self.hold = (self.hold + 1) % len(self.holds)
            self._ask()
            return True
        return False

    def _pair_candidates(self):
        """[(sheet, connector)] this one may pair with: of the other kind (a destination for a
        source arrow, a source for a destination), or any for an off-sheet connector; those
        still waiting for their other half first, then in sheet order."""
        from .wirenums import ARROWS, connectors
        want = {ARROWS[0]: ARROWS[1], ARROWS[1]: ARROWS[0]}.get(self.defn.name)
        ends = connectors(self.ctx.project)
        out = []
        for name, es in ends.items():
            for s, c in es:
                if want is None or c.block == want:
                    waiting = not any(oc is not c and (want is None or oc.block != want)
                                      for _os, oc in es)
                    out.append((not waiting, self.ctx.project.sheets.index(s)
                                if s in self.ctx.project.sheets else 0, name, s, c))
        out.sort(key=lambda t: t[:3])
        return [(s, c) for _w, _i, _n, s, c in out]

    def _pair_with(self, other):
        name = other.attrs.get("TAG", "").strip().upper()
        if not name:
            self.ctx.message("That one has no name yet: give it one first")
            return
        attrs = dict(self.attrs, TAG=name)
        from .wirenums import ARROWS, link_to
        if self.defn.name == ARROWS[1] and other.block == ARROWS[0]:
            # (a destination keeps the very source arrow chosen, not only its name: renumbered,
            # it follows it; only that arrow gone loses it, the owner, 0.19.11)
            sh = next((x for x in self.ctx.project.sheets
                       if x.entities.get(other.id) is other), None)
            if sh is not None:
                attrs["FROM"] = link_to(sh, other)
        self._place(self.pending, attrs)
        self.ctx.message("Paired with %s %s" % (other.block.lower(), name))

    def _pick_pair_on_drawing(self, host):
        """The arrow (or connector) this one pairs with, clicked on any sheet: back on this
        sheet, it is placed with that one's name."""
        ctx, at, defn, attrs = self.ctx, self.pending, self.defn, dict(self.attrs)
        angle, mirror = self.angle, self.placed_mirror

        def done(other):
            if other is None:
                return
            cmd = ctx.run(InsertCmd, defn, attrs)
            cmd.angle, cmd.placed_mirror = angle, mirror
            cmd.pending = at
            cmd._pair_with(other)
        host.pick_device_for(done, kind="connector")
        return True

    def _pick_on_drawing(self, host):
        """The device this contact (or footprint) belongs to, clicked on the drawing: back on
        this sheet, it is placed as it was going to be, linked to it."""
        ctx, at, defn, attrs = self.ctx, self.pending, self.defn, dict(self.attrs)
        angle, mirror, footprint = self.angle, self.placed_mirror, self.footprint_of

        def done(dev):
            if dev is None:
                return
            cmd = ctx.run(InsertCmd, defn, attrs)
            cmd.angle, cmd.placed_mirror, cmd.footprint_of = angle, mirror, footprint
            cmd._place(at, cmd._link(dev))
        host.pick_device_for(done)
        return True

    def enter(self):
        if self.slot_wait is not None:
            self._slot_typed("")
            return
        if self.prefix_wait is not None:
            self._prefix_typed("")
            return
        if self.pending is not None and self.link_name is not None:
            self._place(self.pending, dict(self.attrs, TAG=self.link_name))
            return
        if self.pending is not None and self.footprint_of:
            # (Enter: the first device offered; with none offered, a footprint of its own)
            self._place(self.pending, self._link(self.cands[0][1]) if self.cands else
                        self.attrs)
            return
        if self.pending is not None and self.cands:
            self._place(self.pending, self.attrs)
            self.ctx.message("%s placed on its own, linked to no device (double-click it to "
                             "link it later)" % self.defn.name)
            return
        super().enter()

    def _footprint_part(self, project, defn, attrs):
        """(attrs, warning or None) of a footprint about to be placed (the owner, Dec 1 2026:
        "Inserting a footprint must give the placed copy the footprint's catalog number"):
        its catalog number, manufacturer and description as given (a part's) or as its block
        says, the project's copy first (Block properties set there; the library's may have
        none), never a linked device's blank one over them. Linked to a device with another
        catalog number: the device's kept, and a warning (its manufacturer with it: the
        device's, or none). Not for a strip's terminal block: its strip's number isn't the
        block's."""
        from . import strips, tags
        out = dict(attrs)
        own = {k: (self.attrs.get(k) or tags.own_default(defn, k) or
                   tags.own_default(self.defn, k)).strip() for k in tags.OWN_FIELDS}
        got = tags.devices(project).get(out.get("PARENT") or "")
        dev = got[1] if got is not None and not strips.is_strip_device(got[1]) else None
        warn = None
        if dev is not None and out.get("ADDON"):
            # (an extra part's footprint: the part's catalog number, not the device's)
            dev = None
            warn = "The footprint of %s's %s" % (got[1].attrs.get("TAG") or "the device",
                                                 out["ADDON"])
        dcat = (dev.attrs.get("CAT") or "").strip() if dev is not None else ""
        if dcat and own["CAT"] and dcat.upper() != own["CAT"].upper():
            out["CAT"] = dcat
            # (its maker with it: the device's, or none, never the footprint's beside the
            # device's number)
            if (dev.attrs.get("MFR") or "").strip():
                out["MFR"] = dev.attrs["MFR"]
            else:
                out.pop("MFR", None)
            warn = ("%s's catalog number is %s, the footprint's %s: the device's kept on the "
                    "footprint (change one of them so they agree)" % (
                        dev.attrs.get("TAG") or "The device", dcat, own["CAT"]))
            own = {k: v for k, v in own.items() if k not in ("CAT", "MFR")}
        for k, v in own.items():
            if v and not (out.get(k) or "").strip():
                out[k] = v
        return out, warn

    def _is_terminal(self):
        """A strip's terminal symbol (numbered on its strip: TERM)."""
        d = self.defn
        return d.kind == "symbol" and any(a.get("attr") == "TERM" for a in d.attr_texts)

    def _numbered_terminal(self):
        """A strip's terminal symbol, or a terminal block's footprint."""
        from .panelwiring import terminal_block
        return self._is_terminal() or self.defn.kind == "footprint" and \
            terminal_block(self.defn)

    def _number_checked(self, attrs):
        """attrs with a terminal number typed that its strip already holds as asked (the
        lowest free one, or as typed), or None: cancelled (MainWindow.terminal_number_checked;
        as typed with no window to ask)."""
        check = getattr(getattr(self.ctx, "host", None), "terminal_number_checked", None)
        if check is None:
            return attrs
        return check(self.ctx.project, None, attrs, self.defn)

    def _terminal_of(self, typed):
        """(strip device or None, terminal number, strip tag) of a terminal typed as TB1-4
        (its strip's tag, a dash, its number), or None. A terminal block's footprint takes a
        number of any kind on a strip symbol (TB1-4A, as since 0.28); otherwise the number is
        digits (strips.split_typed)."""
        from . import strips, tags
        tag, dash, num = (typed or "").strip().rpartition("-")
        if not dash or not tag or not num.strip():
            return None
        dev = strips.strip_named(self.ctx.project, tag)
        if dev is not None and self.footprint_of:
            return dev, num.strip(), tag.strip().upper()
        got = strips.split_typed(self.ctx.project, typed)
        if got is None:
            return None
        return strips.strip_named(self.ctx.project, got[0]), got[1], got[0]

    def _link(self, device):
        """Its attributes as device's contact (or, a footprint, as device's footprint)."""
        from . import tags
        if self.footprint_of:
            # (what its block says comes first: the project's copy of it when there is one,
            # Block properties set there and maybe not in the library's; seed 9401, step 507:
            # a strip's catalog number taken over the project copy's)
            defn = M.project_block(self.ctx.project, self.defn.name, "footprint") or self.defn
            attrs = tags.link_footprint(self.attrs, device, defn)
            # (the device has its own footprint: this one draws its extra part of the
            # footprint's catalog number, the 4th pole beside its disconnect; addparts.py)
            from . import addparts
            part = addparts.slot_for(self.ctx.project, device,
                                     self.attrs.get("CAT") or defn.catalog)
            return addparts.link(attrs, part) if part is not None else attrs
        return tags.link_attrs(self.attrs, device)

    def _make(self, p, defn, mirror=None, attrs=None, angle=None):
        layer = "SYMBOLS" if self.defn.kind == "symbol" else "PANEL"
        tag_h = self.ctx.project.settings.get("tag_height") * \
            self.ctx.project.text_factor(self.ctx.sheet(), defn=defn) \
            if self.defn.kind == "symbol" else None
        return M.Insert(defn.name, p, self.angle if angle is None else angle, 1.0,
                        self.mirror if mirror is None else mirror,
                        self.attrs if attrs is None else attrs, defn, tag_h, layer=layer)

    def _ghost_attrs(self):
        """The attributes the ghost shows: with no tag yet, in a project of IEC symbols, the
        project's letter and "?" (K?, as the copy placed shows it: Project.sync_tag_letters;
        the block from the library still says CR?)."""
        d = self.defn
        if d.kind != "symbol" or not d.prefix or self.attrs.get("TAG"):
            return None
        from . import tags
        pre = tags.prefix_for(self.ctx.project, d)
        return None if pre == d.prefix else dict(self.attrs, TAG=pre + "?")

    def _on_rail(self, p):
        """A footprint's insertion point, its rail point locked onto a DIN rail it comes
        over (CadView.rail_magnet)."""
        mag = getattr(self.ctx, "rail_magnet", None)
        if self.defn.kind != "footprint" or mag is None:
            return p
        dx, dy = mag([self._make(p, self.defn)], 0.0, 0.0)
        return (p[0] + dx, p[1] + dy)

    def preview(self, p):
        if self.pending is not None:
            return [self._make(self.pending, self.defn, self.placed_mirror, self._ghost_attrs())]
        at, m, turn = self._fit(p)
        return [self._make(self._on_rail(at), self.defn, m, self._ghost_attrs(), turn)]

    def _sized_to_bus(self, p):
        """A power distribution block (or its outlet) picked on a bus whose phases are spaced
        other than the block's: the block drawn to fit them (the owner: "it would have to
        automatically resize based on the spacing of the wires"); a "(0.75" poles)" variant."""
        d = self.defn
        if d.wiring != "pdb" or len(d.pins) < 2:
            return
        got = tap_lines(self.ctx.sheet(), p)
        if got is None or len(got[1]) < len(d.pins):
            return
        pole = round(abs(d.pins[0]["pos"][1] - d.pins[1]["pos"][1]), 9)
        if abs(got[2] - pole) < 1e-9:
            return
        from .symbols_jic import pdb_symbols
        new = pdb_symbols(got[2])[1 if d.role == "child" else 0]
        hold = self.holds[self.hold][0]
        self.defn = new
        self.holds = [(q["name"], q["pos"]) for q in new.pins] + [(None, (0.0, 0.0))]
        self.hold = next((i for i, h in enumerate(self.holds) if h[0] == hold), 0)
        self.ctx.message("%s drawn to fit the bus: its phases %g\" apart" % (new.name, got[2]))

    def point(self, p):
        if self.pending is not None:
            return                      # (waiting for the contact's device)
        self._sized_to_bus(p)
        at, self.placed_mirror, turn = self._fit(p)
        if self._tee_fit(p) is not None:
            # (on a junction, in its dot's place: placed so, and said)
            self.angle = turn
            self.ctx.message("%s on the junction, in place of its dot: every wire there lands "
                             "on it, the run on one side, the branch on the other; no wire "
                             "is cut" % self.defn.name)
        p = self._on_rail(at)
        d = self.defn
        if d.wiring == "link" and not self.attrs.get("TAG") and d.name == "Source arrow":
            # (a source arrow on a numbered wire is named by the wire's number, unless another
            # source has it: the owner, 0.18.4, "I have to type in the wire name for source
            # symbols. That should intuitively grab the wire number of what I attach it to")
            from .wirenums import number_at, connectors
            num = number_at(self.ctx.sheet(), self._make(p, d, self.placed_mirror))
            taken = any(c.block == d.name for _s, c in
                        connectors(self.ctx.project).get(num.upper(), []))
            if num and not taken:
                self.ctx.message("Source arrow %s: a destination arrow named %s continues it"
                                 % (num, num))
                self._place(p, dict(self.attrs, TAG=num.upper()))
                return
        if d.wiring == "link" and not self.attrs.get("TAG"):
            # an off-sheet connector: its name pairs it with the other end
            from .wirenums import next_name, connectors
            self.pending = p
            self.link_name = next_name(self.ctx.project, self.ctx.sheet())
            waiting = self.link_name in connectors(self.ctx.project)
            self.ctx.prompt("Connector name: Enter for %s (%s), type a name, or pick the one "
                            "it pairs with" % (self.link_name, "continues the wire from "
                                               "another sheet" if waiting else "a new one"),
                            [("List...", PAIR_LIST), ("Pick on drawing", PAIR_PICK)])
            return
        if d.kind == "symbol" and d.role == "child" and not self.attrs.get("PARENT") \
                and not self.attrs.get("TAG"):
            from . import tags
            project = self.ctx.project
            self.cands = tags.candidates(project, self.ctx.sheet(), d.prefix, p, d.contact)
            if self.cands:
                # (Enter places it on its own: linking is a choice, the owner, 0.17: "I don't
                # want parent symbols to try to be children by default"; the nearest device is
                # offered as a button)
                self.pending = p
                s, e = self.cands[0]
                tag = e.attrs.get("TAG", "?")
                # (the default in angle brackets, first among the options: with the nearest
                # device first in the brackets, it read as the default, the owner, 1 Dec 2026)
                # (the nearest with no contact of this kind yet, when there is one)
                free = d.contact and not any(
                    c.attrs.get("PARENT") == e.attrs.get("DEV") and tags.is_child(c) and
                    c.defn.contact == d.contact for sh in project.sheets for c in sh.inserts())
                self.ctx.prompt("Belongs to <on its own>: type a tag, or pick %s (%s, the "
                                "nearest%s)" % (tag, project.zone_text(s, e.pos[0], e.pos[1])
                                                or "?", " with no %s contact yet" % d.contact
                                                if free else ""),
                                [("On its own", ""), ("%s (nearest)" % tag, tag),
                                 ("List", "L"), ("Pick on drawing", "P")])
                return
            self.ctx.message("Nothing to link this %s to yet (a %s device): placed unlinked "
                             "(double-click it to link it later)"
                             % (d.name.lower(), tags.prefix_for(project, d) or "parent"))
        from .panelwiring import end_piece
        if d.kind == "footprint" and not self.attrs.get("TAG") and \
                not self.attrs.get("PARENT") and not end_piece(d):
            # which schematic device it is: its tag shows on it, and follows it (a strip's
            # end plate or end stop is no device's: placed as it is)
            from . import tags
            project = self.ctx.project
            self.cands = tags.footprint_candidates(project, self.attrs.get("CAT") or d.catalog,
                                                   addons=True)
            from . import panelwiring, strips
            # (any strip, also one whose tag another device has: tags.devices keeps one device
            # per tag; seed 10804)
            if self.cands or (panelwiring.terminal_block(d) and any(
                    strips.is_strip_device(e) for sh in project.sheets for e in sh.inserts())):
                self.pending, self.footprint_of = p, True
                if not self.cands:
                    # (every device has its footprint: a terminal block's footprint can still
                    # be a strip's terminal, typed)
                    self.ctx.prompt("Which terminal is it: type it as TB1-4, or Enter for none",
                                    [("None", "N")])
                    return
                s, e = self.cands[0]
                desc = e.attrs.get("DESC", "") or e.defn.description or e.defn.name
                from . import addparts
                part = addparts.slot_for(project, e, self.attrs.get("CAT") or d.catalog)
                who = e.attrs.get("TAG", "?")
                if part is not None:
                    # (its extra part's footprint: "DS201's 194R-30-NJ, 4th pole")
                    who, desc = "%s's %s" % (who, part["cat"]), part["desc"] or desc
                self.ctx.prompt("Which device is it: Enter for %s (%s, %s), type a tag (a "
                                "terminal: TB1-4), or N for none" % (who, desc,
                                          project.zone_text(s, e.pos[0], e.pos[1]) or "?"),
                                [("List", "L"), ("None", "N")])
                return
        self._place(p, self.attrs)

    def _needs_prefix(self, attrs):
        """Whether the symbol about to be placed is a device with no tag prefix (in the
        project's copy of its block, else the library's) that would otherwise be placed with
        no tag: one of its own wiring (not an arrow, connector or distribution block), with a
        tag spot and two pins or more, not a UDT (the owner, Dec 10 2026: an IO Link Master
        placed with no tag; "Ask once, remember it")."""
        d = self.ctx.project.blocks.get(self.defn.name) or self.defn
        return d.kind == "symbol" and d.role in ("device", "parent") and not d.prefix and \
            not d.wiring and d.tag_pos is not None and len(d.pins or ()) >= 2 and \
            not (getattr(d, "category", "") or "").upper().endswith("UDT") and \
            not (attrs.get("TAG") or "").strip()

    def _prefix_typed(self, k):
        """The tag prefix answered for a device whose block has none: letters (then letters
        or digits), kept in the project's copy of its block; Enter places it with no tag."""
        import re
        p, attrs = self.prefix_wait
        if k and not re.fullmatch(r"[A-Z][A-Z0-9]{0,7}", k):
            self.ctx.message("A tag prefix is a letter, then letters or digits (IOL, CR, VFD)")
            return True
        self.prefix_wait = None
        self.new_prefix = k or None
        self._place(p, attrs)
        return True

    def _slot_device(self, attrs):
        """(sheet, device) of a footprint about to be placed linked to a PLC module (its
        block has a SLOT spot), else None."""
        from . import tags
        if self.defn.kind != "footprint" or not attrs.get("PARENT"):
            return None
        got = tags.devices(self.ctx.project).get(attrs["PARENT"])
        if got is None or got[1].defn is None or \
                not any(a.get("attr") == "SLOT" for a in got[1].defn.attr_texts):
            return None
        return got

    def _slot_offered(self, dev):
        """The slot offered for PLC module dev: its own, else the lowest whole number from 1
        no other module of the project has (slot 0: the controller's)."""
        own = (dev.attrs.get("SLOT") or "").strip()
        if own:
            return own
        used = set()
        for s in self.ctx.project.sheets:
            for e in s.inserts():
                if e.id != dev.id and e.defn is not None and e.defn.kind == "symbol":
                    v = (e.attrs.get("SLOT") or "").strip()
                    if v.isdigit():
                        used.add(int(v))
        n = 1
        while n in used:
            n += 1
        return str(n)

    def _slot_typed(self, k):
        """The slot answered for the PLC module whose footprint is being placed: Enter the one
        offered, a number typed, N the module left as it is; then placed, in one step."""
        p, attrs, (_s, dev) = self.slot_wait
        if k == "N":
            self.slot = None
        elif not k:
            self.slot = self._slot_offered(dev)
        elif k.isdigit():
            self.slot = str(int(k))
            others = [e.attrs.get("TAG") or e.block for s in self.ctx.project.sheets
                      for e in s.inserts() if e.id != dev.id and e.defn is not None and
                      e.defn.kind == "symbol" and (e.attrs.get("SLOT") or "").strip().isdigit()
                      and int(e.attrs["SLOT"]) == int(k)]
            if others:
                # (allowed: modules on another rack or adapter can share a slot number)
                self.ctx.message("Slot %s is also %s's" % (self.slot, ", ".join(others)))
        else:
            self.ctx.message("A slot is a number (0, 1, 2...)")
            return True
        self.slot_wait = None
        self._place(p, attrs)
        return True

    def _place(self, p, attrs):
        project = self.ctx.project
        sheet = self.ctx.sheet()
        if not self.prefix_asked and self.defn.kind == "symbol" and self._needs_prefix(attrs):
            # (asked once: the prefix kept in the project's block, so the next one has it)
            self.prefix_wait = (p, attrs)
            self.prefix_asked = True
            self.ctx.prompt("%s has no tag prefix: type one for its tag (IOL makes IOL1601), "
                            "or Enter to place it with no tag" % self.defn.name)
            return
        dev = None if self.slot_asked else self._slot_device(attrs)
        if dev is not None:
            # (a PLC module's footprint: its slot asked as it is placed, the module's SLOT, what
            # its points' addresses are made from; the owner, Dec 10 2026: "When I place a plc
            # io card footprint, it needs to prompt me for what slot number it is")
            self.slot_wait = (p, attrs, dev)
            self.slot_asked = True
            tag = dev[1].attrs.get("TAG") or dev[1].block
            have = (dev[1].attrs.get("SLOT") or "").strip()
            self.ctx.prompt("Slot of %s: Enter for %s%s, type its slot, or N to leave it %s" % (
                tag, self._slot_offered(dev[1]), " (its slot now)" if have else "",
                "as it is" if have else "without one"), [("None", "N")])
            return
        warn = None
        with self.ctx.edit("Insert %s" % self.defn.name) as ed:
            if self.slot is not None:
                ds, d = self._slot_device(attrs)
                cur = ds.entities.get(d.id, d)
                if (cur.attrs.get("SLOT") or "").strip() != self.slot:
                    ed.change(ds, cur.copy(attrs=dict(cur.attrs, SLOT=self.slot)))
            # the project keeps its own copy (a block already in it stays as it was), under
            # its name, or "name (footprint)" when a symbol already has that name (0.18)
            defn = M.ensure_block(ed, project, self.defn)
            from . import tags
            if self.new_prefix and defn.kind == "symbol" and not defn.prefix:
                ed.block(M.BlockDef.from_dict(dict(defn.to_dict(), prefix=self.new_prefix)))
                defn = project.blocks[defn.name]
            if defn.kind == "footprint":
                attrs, warn = self._footprint_part(project, defn, attrs)
            ins = self._make(p, defn, self.placed_mirror).copy(attrs=attrs)
            ins = ins.copy(attrs=tags.new_attrs(project, sheet, defn, ins.attrs))
            if tags.is_contact_block(ins) and not (ins.attrs.get("CAT") or "").strip():
                # (a contact block placed with no part: the part of the last one of its kind,
                # said on the command line, the owner, Dec 15 2026)
                got = tags.last_contact_part(project, defn.name)
                if got:
                    ins = ins.copy(attrs=dict(ins.attrs, **got))
                    said = "%s: catalog number %s, as the last one (double-click it to " \
                        "change it)" % (defn.name, got["CAT"])
                else:
                    said = "%s has no catalog number: double-click it to give it one, so it " \
                        "is on the bill of materials" % defn.name
                warn = "%s. %s" % (warn, said) if warn else said
            if defn.kind == "footprint":
                # its label to start (Project properties, New footprints show): its tag, "?"
                # until it has one (the owner, 0.34.11: one with no tag showed its block's name,
                # and kept showing it once tagged)
                show = M.label_to_start(project.settings, defn)
                if show:
                    ins = ins.copy(label=show, tag_h=float(project.settings.get(
                        "fp_label_height", 0.08)) * project.text_factor(sheet, defn=defn))
                from .panelwiring import terminal_block
                if terminal_block(defn) and not any(a["attr"] == "TERM"
                                                    for a in defn.attr_texts):
                    # (its tag alone, TB1, its number kept for panel wiring: the owner, Dec
                    # 12 2026, "I just don't need a single level to have a -1 on the label";
                    # ticked again in its window, Terminal number on the tag line)
                    ins = ins.copy(hidden=sorted(set(ins.hidden) | {"TERM"}))
            if ins.layer not in project.layers:
                ed.layer(ins.layer, None, M.Layer(ins.layer, M.ADAPTIVE).to_dict())
            from .wires import on_junction
            j = on_junction(sheet, ins) if defn.kind == "symbol" else None
            if j is not None and not self.by_hand:
                # (on a junction, with its tag and number as they now are: the way and the
                # side that put them on the fewest wires, tagside.placed_clear)
                from .tagside import placed_clear
                ins = placed_clear(sheet, ins, j)
            ed.add(sheet, ins)
            if defn.wiring == "link" and ins.attrs.get("TAG"):
                # (a destination arrow's wire takes its source's layer, 0.18.4)
                from .wirenums import match_arrow_layers
                match_arrow_layers(ed, project, ins.attrs["TAG"].strip().upper())
            if self.defn.kind == "symbol":
                # placed on a wire: the wire is cut between its pins (not a strip's terminal
                # on a junction: wires.break_under)
                from .wires import break_under
                if break_under(ed, sheet, ins):
                    self.ctx.message("Wire cut to fit %s" % self.defn.name)
        if warn:
            self.ctx.message(warn)
        if defn.kind == "footprint" and (ins.attrs.get("TERM") or "").strip():
            # (a strip's terminal whose block has no pins: said once per block, 0.31.1)
            from .panelwiring import pinless_note
            note = pinless_note([defn])
            if note:
                self.ctx.message(note)
        self.slot, self.slot_asked = None, False
        self.new_prefix, self.prefix_asked = None, False
        self.ctx.set_selection(set())
        self.finish()


class DashBoxCmd(Command):
    """DASHBOX: a dashed box (the owner, 0.16): two opposite corners, then its window: a note
    to write in it (several lines, or none) and the device it belongs to (none; typed or
    picked from the project's devices; or Pick on drawing..., on any sheet)."""
    name, title = "DASHBOX", "Dashed box"

    def begin(self):
        self.first = None
        self.ctx.prompt("Specify first corner of the dashed box")

    def text(self, s):
        q = size_typed(self, s) if self.first is not None else None
        if q is not None:
            self.point(q)
            return True
        return False

    def point(self, p):
        if self.first is None:
            self.first = self.base = self.last = p
            self.ctx.prompt("Specify opposite corner (or width,height)")
            return
        if abs(p[0] - self.first[0]) < 1e-9 or abs(p[1] - self.first[1]) < 1e-9:
            self.ctx.message("A box needs width and height: pick a corner across from the first")
            return
        _ask_and_add_box(self, M.DashBox.from_corners(self.first, p, height=self._height()))

    def _height(self):
        return float(self.ctx.project.settings.get("tag_height", 0.1)) * self.ctx.sheet().text_k()

    def preview(self, p):
        if self.first is None or abs(p[0] - self.first[0]) < 1e-9 or \
                abs(p[1] - self.first[1]) < 1e-9:
            return []
        return [M.DashBox.from_corners(self.first, p, height=self._height())]


class DashPolygonCmd(Command):
    """DASHPOLY: a dashed polygon (the owner, 0.26: "Dashed polygon in addition to the dashed
    box"): its corners clicked one by one, as a polyline's (U takes the last back), then Enter
    or C closes it and its window opens, a dashed box's: a note and the device it belongs to."""
    name, title = "DASHPOLY", "Dashed polygon"

    def begin(self):
        self.points = []
        self.ctx.prompt("Specify first corner of the dashed polygon")

    def _ask(self):
        n = len(self.points)
        opts = [("Undo", "U")] + ([("Close", "C")] if n >= 3 else [])
        self.ctx.prompt("Specify next corner (Enter or C closes it)" if n >= 3 else
                        "Specify next corner", opts)

    def point(self, p):
        if self.points and G.dist(self.points[-1], p) < 1e-9:
            return
        self.points.append(p)
        self.base = self.last = p
        self._ask()

    def text(self, s):
        k = s.strip().upper()
        if k == "C" and self.points:
            self.enter()
            return True
        if k == "U" and self.points:
            self.points.pop()
            self.base = self.last = self.points[-1] if self.points else None
            if self.points:
                self._ask()
            else:
                self.begin()
            return True
        return False

    def enter(self):
        pts = M._tidy([list(q) for q in self.points])
        if len(pts) > 1 and G.dist(pts[0], pts[-1]) < 1e-9:
            pts.pop()                   # (its last corner clicked on its first: closed there)
        if len(pts) < 3 or _area(pts) < 1e-12:
            if not self.points:
                self.finish()
                return
            self.ctx.message("A dashed polygon needs three corners not in a line: click "
                             "another, or Esc")
            return
        _ask_and_add_box(self, M.DashPolygon(pts, height=self._height()))

    def _height(self):
        return float(self.ctx.project.settings.get("tag_height", 0.1)) * self.ctx.sheet().text_k()

    def preview(self, p):
        if not self.points:
            return []
        pts = self.points + [p]
        if len(pts) < 3:
            return [M.Line(pts[0], pts[1])]
        return [M.DashPolygon(pts, height=self._height())]

    def drawn(self):
        return _sides(self.points, self.ctx.layer())


def _area(pts):
    """The area a closed run of points goes round (its sign: which way round)."""
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2.0


def _ask_and_add_box(cmd, box):
    """A dashed box's (or polygon's) window, then the box added: belonging to the device
    chosen, or to one picked on the drawing (on any sheet) after; Cancel, or Esc while
    picking, adds none."""
    host = cmd.ctx.host
    got = host.ask_dash_box(box) if host is not None else {"text": "", "device": None}
    cmd.finish()
    if got is None:
        return
    if got.get("pick"):
        # (the device picked on the drawing, on any sheet: the box is made after)
        sheet_id = cmd.ctx.sheet().id
        host.pick_device_for(lambda dev: dev is not None and _add_box(
            cmd.ctx, sheet_id, box, got["text"], dev, got.get("just")))
        return
    _add_box(cmd.ctx, cmd.ctx.sheet().id, box, got["text"], got.get("device"), got.get("just"))


class LadderCmd(Command):
    """LADDER: a ladder (the owner, 0.22: ladder references): the top of its left rail, the
    top of its right rail (or its width typed), then its bottom (or how many rungs, or Enter: to
    the bottom of the sheet's room). Its rungs are numbered from the page (600, 601... on page
    6; Project properties sets 6-01 instead), carrying on from the ladder to its left; F sets a
    first number of its own, S the rungs' spacing."""
    name, title = "LADDER", "Ladder"

    def begin(self):
        k = self.ctx.sheet().k()
        self.spacing = float(getattr(self.ctx, "_ladder_spacing", None) or
                             self.ctx.project.settings.get("ladder_spacing", 0.5)) * k
        self.first = None
        self.a = self.b = None
        self.asking = None
        self._ask()

    def _ask(self):
        if self.asking == "first":
            self.ctx.prompt("First rung number (Enter: worked out from the page)")
        elif self.asking == "spacing":
            self.ctx.prompt("Rungs this far apart, inches on paper <%s>" % _fmt(
                self.spacing / self.ctx.sheet().k()))
        elif self.a is None:
            self.ctx.prompt("Specify top of the left rail", [("First number", "F"),
                                                             ("Spacing", "S")])
        elif self.b is None:
            self.ctx.prompt("Specify top of the right rail (or type the width)")
        else:
            self.ctx.prompt("Specify bottom of the ladder (or type how many rungs; Enter: %d)"
                            % self._fill())

    def _fill(self):
        """How many rungs reach the bottom of the sheet's room from the top rung."""
        from .scalefit import room
        k = self.ctx.sheet().k()
        bottom = room(self.ctx.project, self.ctx.sheet())[0][1] * k
        return max(1, int((self.a[1] - bottom) / self.spacing + 1e-9) + 1)

    def _ladder(self, rungs):
        k = self.ctx.sheet().k()
        return M.Ladder(self.a, self.b, rungs, self.spacing, self.first,
                        height=float(self.ctx.project.settings.get("tag_height", 0.1)) *
                        self.ctx.sheet().text_k())

    def text(self, s):
        k = s.strip().upper()
        if self.asking == "first":
            self.asking = None
            if k:
                try:
                    self.first = int(k)
                except ValueError:
                    self.ctx.message("Type a whole number (603), or Enter")
                    self.asking = "first"
            self._ask()
            return True
        if self.a is None and k in ("F", "S"):
            self.asking = {"F": "first", "S": "spacing"}[k]
            self._ask()
            return True
        return False

    def number(self, v):
        if self.asking == "spacing":
            if v <= 0:
                return False
            self.spacing = v * self.ctx.sheet().k()
            self.ctx._ladder_spacing = v
            self.asking = None
            self._ask()
            return True
        if self.asking == "first":
            if int(v) != v:
                return False
            self.first = int(v)
            self.asking = None
            self._ask()
            return True
        if self.a is not None and self.b is None and v > 0:
            self.point((self.a[0] + v * self.ctx.sheet().k(), self.a[1]))
            return True
        if self.b is not None and v >= 1 and int(v) == v:
            self._make(int(v))
            return True
        return False

    def point(self, p):
        if self.asking:
            return
        if self.a is None:
            self.a = self.base = self.last = p
        elif self.b is None:
            if p[0] - self.a[0] <= 1e-9:
                self.ctx.message("The right rail goes to the right of the left one")
                return
            # (square: the rails' tops level)
            self.b = self.last = (p[0], self.a[1])
        else:
            down = self.a[1] - p[1]
            self._make(max(1, int(round(down / self.spacing)) + 1))
            return
        self._ask()

    def enter(self):
        if self.asking:
            self.asking = None
            self._ask()
            return
        if self.b is not None:
            self._make(self._fill())
            return
        Command.enter(self)

    def _make(self, rungs):
        lad = self._ladder(rungs)
        project = self.ctx.project
        with self.ctx.edit("Ladder") as ed:
            if lad.layer not in project.layers:
                ed.layer(lad.layer, None, M.Layer(lad.layer, M.ADAPTIVE).to_dict())
            lad = ed.add(self.ctx.sheet(), lad)
        lad = self.ctx.sheet().entities.get(lad.id, lad)
        nums = lad.numbers()
        note = ""
        if project.referencing(self.ctx.sheet()) != "ladder":
            note = " (places still read by grid: Project properties, References, Ladder)"
        self.ctx.message("Ladder, rungs %s to %s%s" % (nums[0], nums[-1], note))
        self.finish()

    def preview(self, p):
        if self.asking or self.a is None:
            return []
        if self.b is None:
            if p[0] - self.a[0] <= 1e-9:
                return []
            self.b = (p[0], self.a[1])
            try:
                return [self._ladder(self._fill())]
            finally:
                self.b = None
        return [self._ladder(max(1, int(round((self.a[1] - p[1]) / self.spacing)) + 1))]


def _add_box(ctx, sheet_id, box, text, device, just=None):
    """Add a dashed box (with its note, justified as just, belonging to device or to none) to
    its sheet."""
    from . import tags
    project = ctx.project
    sheet = next((s for s in project.sheets if s.id == sheet_id), None)
    if sheet is None:
        return None
    attrs = tags.link_attrs({}, device) if device is not None else {}
    b = box.copy(text=text or "", attrs=attrs, just=just or box.just)
    what = "Dashed polygon" if isinstance(box, M.DashPolygon) else "Dashed box"
    with ctx.edit(what) as ed:
        if b.layer not in project.layers:
            ed.layer(b.layer, None, M.Layer(b.layer, M.ADAPTIVE).to_dict())
        b = ed.add(sheet, b)
    ctx.message("%s%s" % (what, " belonging to %s" % device.attrs.get("TAG", "?")
                          if device is not None else ""))
    return b


class PickDeviceCmd(Command):
    """Pick a device on the drawing, on any sheet (go to another sheet and click it): then
    got(device), or got(None) when Esc stops it. Run by MainWindow.pick_device_for, which
    starts it again on the sheet shown when the sheet changes."""
    name, title = "PICKDEVICE", "Pick device"
    repeatable = False

    def __init__(self, ctx, got, kind="device"):
        super().__init__(ctx)
        self.got = got
        self.kind = kind                # "device", or "connector" (an arrow, off-sheet)

    # (clicks pick an object, with the pick box, and only what it can take lights up under
    # the cursor: the owner, 0.19.2, "the cursor looks more like I'm drawing a line somewhere
    # and doesn't highlight the parent when I browse over it")
    hover_only = M.Insert

    def hover_ok(self, e):
        """Whether e is what a click here would take (the view lights only that)."""
        from . import tags
        if self.kind == "connector":
            return e.defn is not None and e.defn.wiring == "link"
        return tags.is_device(e) and bool(e.attrs.get("DEV"))

    def begin(self):
        self.picking = True
        if self.kind == "connector":
            self.ctx.prompt("Click the arrow or off-sheet connector to pair it with (go to any "
                            "sheet first if it's on another; Esc stops)")
        else:
            self.ctx.prompt("Click the device it belongs to (go to any sheet first if it's on "
                            "another; Esc stops)")

    def pick(self, p):
        self.point(p)

    def point(self, p):
        from . import tags
        e = self.ctx.pick_entity(p, M.Insert) if hasattr(self.ctx, "pick_entity") else None
        if self.kind == "connector":
            if e is None or e.defn is None or e.defn.wiring != "link":
                self.ctx.message("That isn't an arrow or off-sheet connector: click one")
                return
        elif e is None or not tags.is_device(e) or not e.attrs.get("DEV"):
            self.ctx.message("That isn't a device with a tag: click a coil, a breaker, a "
                             "distribution block...")
            return
        got, self.got = self.got, None
        self.finish()
        got(e)

    def cancel(self):
        got, self.got = self.got, None
        Command.cancel(self)
        if got is not None:
            got(None)


class ArrayCmd(Command):
    """ARRAY: copies of the selected objects in rows and columns (R, to start) or round a
    center (P), as AutoCAD's ARRAY. Rectangular: rows, columns, then the distance between
    rows (up; negative: down) and between columns (across; negative: left). Polar: the
    center, how many in all, and the angle they fill (360 to start), each turned with it.
    Copies are new objects: devices get tags of their own, as Copy gives them."""
    name, title = "ARRAY", "Array"
    selects = True

    def begin(self):
        self.ents = _selected(self.ctx)
        self.mode = None
        self.vals = []
        self.center = None
        self.ctx.prompt("Rectangular or Polar? (Enter: Rectangular)",
                        [("Rectangular", "R"), ("Polar", "P")])

    QUESTIONS = {"R": ["Number of rows (up and down)", "Number of columns (across)",
                       "Distance between rows (up; negative: down)",
                       "Distance between columns (across; negative: left)"],
                 "P": ["Number of items in all", "Angle to fill (degrees; Enter: 360)"]}

    def finish(self):
        # (its objects let go once it ends, as Move and Copy do: the owner, Dec 12 2026)
        super().finish()
        self.ctx.set_selection(set())

    def _ask(self):
        q = self.QUESTIONS[self.mode]
        if self.mode == "P" and self.center is None:
            self.ctx.prompt("Specify center point of the array")
            return
        if len(self.vals) < len(q):
            self.ctx.prompt(q[len(self.vals)])

    def text(self, s):
        k = s.strip().upper()
        if self.mode is None and k in ("R", "P"):
            self.mode = k
            self._ask()
            return True
        return False

    def enter(self):
        if self.selecting():
            return Command.enter(self)
        if self.mode is None:
            self.mode = "R"
            self._ask()
            return
        if self.mode == "P" and len(self.vals) == 1:
            self.number(360.0)
            return
        self.finish()

    def point(self, p):
        if self.mode is None:
            self.mode = "R"
        if self.mode == "P" and self.center is None:
            self.center = self.base = self.last = p
            self._ask()

    def number(self, v):
        if self.mode is None:
            return False
        if self.mode == "P" and self.center is None:
            return False
        i = len(self.vals)
        if i < 2 and self.mode == "R" or i == 0 and self.mode == "P":
            if v < 1 or abs(v - round(v)) > 1e-9 or v > 1000:
                self.ctx.message("A whole number from 1 to 1000")
                return True
            v = int(round(v))
        self.vals.append(v)
        need = len(self.QUESTIONS[self.mode])
        if len(self.vals) >= need:
            self._make()
        else:
            self._ask()
        return True

    def copies(self, vals=None):
        """[(dx, dy, angle)] of the copies (not the original)."""
        vals = self.vals if vals is None else vals
        out = []
        if self.mode == "R":
            rows, cols, dr, dc = (list(vals) + [0, 0, 0, 0])[:4]
            for r in range(int(rows)):
                for c in range(int(cols)):
                    if r or c:
                        out.append((c * dc, r * dr, 0.0))
        elif self.mode == "P" and vals:
            n = int(vals[0])
            fill = vals[1] if len(vals) > 1 else 360.0
            step = fill / n if abs(abs(fill) - 360.0) < 1e-9 else \
                (fill / (n - 1) if n > 1 else 0.0)
            for i in range(1, n):
                out.append((0.0, 0.0, step * i))
        return out

    def _placed(self, e, dx, dy, ang):
        c = e.rotated(self.center, ang) if ang else e.moved(dx, dy)
        c.id = None
        return c

    def _make(self):
        from .tags import retag_copies
        from .groups import regroup
        sheet = self.ctx.sheet()
        made = []
        for dx, dy, a in self.copies():
            # (each copy of a group a group of its own, not one group of them all)
            made += regroup(sheet, [self._placed(e, dx, dy, a) for e in self.ents])
        if not made:
            self.ctx.message("One row and one column: nothing to copy")
            self.finish()
            return
        sheet = self.ctx.sheet()
        from . import arrays
        n = len(self.ents)
        with self.ctx.edit("Array") as ed:
            ids = [ed.add(sheet, e).id for e in retag_copies(self.ctx.project, sheet, made)]
            # (kept as an array: Edit array changes its spacing or counts later)
            arrays.record(ed, sheet, self.mode, self.vals, self.center,
                          [e.id for e in self.ents],
                          {i: ids[i * n:(i + 1) * n] for i in range(len(ids) // n)})
        self.ctx.message("Array: %d copies (Edit array changes it later)" % (len(made) // max(1, n)))
        self.finish()

    def preview(self, p):
        if self.mode == "R" and len(self.vals) == 3:
            # (the column spacing still to type: shown toward the cursor)
            got = self.copies(self.vals + [p[0] - self._origin()[0]])
        elif self.mode == "R" and len(self.vals) == 2:
            got = self.copies(self.vals + [p[1] - self._origin()[1], 0.0])
        else:
            return []
        if len(got) * len(self.ents) > 2000:
            return []
        return [self._placed(e, dx, dy, a) for dx, dy, a in got for e in self.ents]

    def _origin(self):
        bb = None
        for e in self.ents:
            bb = G.bbox_union(bb, e.bbox())
        return (bb[0], bb[1]) if bb else (0.0, 0.0)


class ArrayEditCmd(Command):
    """ARRAYEDIT (Edit array): an array made with Array changed (the owner, Nov 2026): select
    any object of it, then its numbers again, each offered as it is (Enter keeps it): rows,
    columns and their spacing, or how many round its center and the angle they fill. Copies
    that are still the array's move, new ones take tags of their own, those past the new count
    go; a copy edited on its own has left the array and stays. U unlinks it: the copies stay
    where they are, objects of their own."""
    name, title = "ARRAYEDIT", "Edit array"
    selects = True

    def begin(self):
        from . import arrays
        sheet = self.ctx.sheet()
        self.aid = None
        for e in _selected(self.ctx):
            self.aid = arrays.find(sheet, e.id)
            if self.aid is not None:
                break
        if self.aid is None:
            self.ctx.message("Edit array: select an object of an array made with Array")
            self.finish()
            return
        a = sheet.arrays[self.aid]
        self.mode, self.old, self.vals = a["mode"], list(a["vals"]), []
        self._ask()

    def _ask(self):
        q = ArrayCmd.QUESTIONS[self.mode][len(self.vals)]
        v = self.old[len(self.vals)] if len(self.vals) < len(self.old) else None
        self.ctx.prompt("%s (Enter keeps %s)" % (q, "%g" % v if v is not None else "it"),
                        [("Unlink", "U")] if not self.vals else [])

    def text(self, s):
        if s.strip().upper() == "U" and not self.vals:
            from . import arrays
            sheet = self.ctx.sheet()
            with self.ctx.edit("Unlink array") as ed:
                arrays.unlink(ed, sheet, self.aid)
            self.ctx.message("The array is unlinked: its copies are objects of their own")
            self.finish()
            return True
        return False

    def enter(self):
        i = len(self.vals)
        if i < len(self.old):
            self.number(self.old[i])

    def number(self, v):
        i = len(self.vals)
        if i < 2 and self.mode == "R" or i == 0 and self.mode == "P":
            if v < 1 or abs(v - round(v)) > 1e-9 or v > 1000:
                self.ctx.message("A whole number from 1 to 1000")
                return True
            v = int(round(v))
        self.vals.append(v)
        if len(self.vals) >= len(ArrayCmd.QUESTIONS[self.mode]):
            from . import arrays
            sheet = self.ctx.sheet()
            with self.ctx.edit("Edit array") as ed:
                moved, added, erased = arrays.edit(ed, self.ctx.project, sheet, self.aid,
                                                   self.vals)
            self.ctx.message("Edit array: %d moved, %d added, %d erased" % (moved, added,
                                                                            erased))
            self.finish()
        else:
            self._ask()
        return True


def offset_entity(e, d, side):
    """A copy of e d away on the side of the point side (OFFSET), or (None, why)."""
    if isinstance(e, M.Wire) or not isinstance(e, (M.Line, M.Polyline, M.Circle, M.Arc)):
        return None, "Offset works on lines, polylines and rectangles, circles and arcs"
    if isinstance(e, M.Line):
        a, b = e.p1, e.p2
        L = G.dist(a, b)
        if L < 1e-12:
            return None, "That line has no length"
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        sgn = 1.0 if (side[0] - a[0]) * nx + (side[1] - a[1]) * ny >= 0 else -1.0
        c = e.copy(p1=[a[0] + nx * d * sgn, a[1] + ny * d * sgn],
                   p2=[b[0] + nx * d * sgn, b[1] + ny * d * sgn])
        c.id = None
        return c, None
    if isinstance(e, (M.Circle, M.Arc)):
        inside = G.dist(side, e.center) < e.radius
        r = e.radius - d if inside else e.radius + d
        if r <= 1e-9:
            return None, "Too far inside: the %s would vanish" % e.kind
        c = e.copy(radius=r)
        c.id = None
        return c, None
    pts = list(e.points)
    if len(pts) < 2:
        return None, "That polyline has one point"
    segs = e.segments()
    # the side: left or right of the side nearest the point picked
    best = min(range(len(segs)), key=lambda i: G.dist_to_segment(side, *segs[i]))
    a, b = segs[best]
    cross = (b[0] - a[0]) * (side[1] - a[1]) - (b[1] - a[1]) * (side[0] - a[0])
    s = d if cross >= 0 else -d                 # (left of travel: positive)
    lines = []
    for a, b in segs:
        L = G.dist(a, b)
        if L < 1e-12:
            continue
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        lines.append(((a[0] + nx * s, a[1] + ny * s), (b[0] + nx * s, b[1] + ny * s)))
    if not lines:
        return None, "That polyline has no length"

    def meet(l1, l2):
        (p1, p2), (p3, p4) = l1, l2
        d1 = (p2[0] - p1[0], p2[1] - p1[1])
        d2 = (p4[0] - p3[0], p4[1] - p3[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-12:
            return p2                           # (straight on: the shared point)
        t = ((p3[0] - p1[0]) * d2[1] - (p3[1] - p1[1]) * d2[0]) / den
        return (p1[0] + d1[0] * t, p1[1] + d1[1] * t)
    if e.closed:
        new = [meet(lines[i - 1], lines[i]) for i in range(len(lines))]
    else:
        new = [lines[0][0]] + [meet(lines[i - 1], lines[i]) for i in range(1, len(lines))] + \
            [lines[-1][1]]
    # each side must still run the way it did (else it was offset past its own width)
    sides = list(zip(new, new[1:] + ([new[0]] if e.closed else [])))
    for (p, q), (a, b) in zip(sides, lines):
        if (q[0] - p[0]) * (b[0] - a[0]) + (q[1] - p[1]) * (b[1] - a[1]) <= 1e-12:
            return None, "Too far: the shape would turn inside out"
    c = e.copy(points=[list(q) for q in new])
    c.id = None
    return c, None


class OffsetCmd(Command):
    """OFFSET: a copy of a line, polyline (a rectangle), circle or arc, a set distance away on
    the side you click, as AutoCAD's OFFSET (the owner, 0.16: "duplicate a shape either
    larger or smaller than the one selected"): type the distance (or T: through a point),
    then pick the object and click the side; it goes on with the same distance until
    Enter."""
    name, title = "OFFSET", "Offset"

    def begin(self):
        self.dist = getattr(self.ctx, "_offset_dist", None)
        self.through = False
        self.ent = None
        self.ctx.set_selection(set())
        self._ask_dist()

    def _ask_dist(self):
        self.picking = False
        last = " (Enter: %s)" % _fmt(self.dist) if self.dist else ""
        self.ctx.prompt("Specify offset distance%s" % last, [("Through", "T")])

    def _ask_object(self):
        self.picking = True
        self.ent = None
        self.ctx.prompt("Select object to offset (Enter to finish)")

    def text(self, s):
        if s.strip().upper() == "T" and not self.picking and self.ent is None:
            self.through = True
            self._ask_object()
            return True
        return False

    def number(self, v):
        if self.picking or self.ent is not None:
            return False
        if v <= 0:
            self.ctx.message("The distance must be more than 0")
            return True
        self.dist = v
        self.ctx._offset_dist = v
        self._ask_object()
        return True

    def enter(self):
        if not self.picking and self.ent is None and self.dist:
            self._ask_object()
            return
        self.finish()

    def pick(self, p):
        e = self.ctx.pick_entity(p)
        if e is None:
            return
        got, why = offset_entity(e, 1e-6, p)       # (can it be offset at all)
        if got is None:
            self.ctx.message(why)
            return
        self.ent = e
        self.picking = False
        self.ctx.prompt("Specify point %s" % ("to offset through" if self.through else
                                              "on side to offset"))

    def _distance(self, p):
        if not self.through:
            return self.dist
        e = self.ent
        if isinstance(e, (M.Circle, M.Arc)):
            return abs(G.dist(p, e.center) - e.radius)
        return e.distance(p)

    def point(self, p):
        if self.ent is None:
            return
        d = self._distance(p)
        got, why = offset_entity(self.ent, d, p) if d > 1e-9 else (None, "That's on it")
        if got is None:
            self.ctx.message(why)
            return
        sheet = self.ctx.sheet()
        got.group = None                # (a new object beside it, in no group: as AutoCAD's)
        with self.ctx.edit("Offset") as ed:
            ed.add(sheet, got)
        self._ask_object()

    def preview(self, p):
        if self.ent is None:
            return []
        d = self._distance(p)
        got, _why = offset_entity(self.ent, d, p) if d > 1e-9 else (None, None)
        return [got] if got is not None else []


class NumberCmd(Command):
    """NUMBER: the selected texts numbered in order (numbering.py; the owner, 0.16: "select
    whatever text boxes and then choose 1,2,3...; A,B,C...; S1, S2, S3...; A1, B2,C3..."), or
    an attribute of the selected blocks (the owner, Dec 8 2026: an IP address's last number on
    22 drives' footprints, "either left to right, top to bottom or top to bottom, left to
    right"): a window says how (what to number, the sequence, its start and step, a prefix and
    suffix, the order, replacing what is there or put before or after it); one edit, one
    Undo."""
    name, title = "NUMBER", "Number texts or attributes"
    selects = True

    def begin(self):
        from . import numbering as N
        from . import tags
        sel = _selected(self.ctx)
        texts = [e for e in sel if isinstance(e, (M.Text, M.MText))]
        blocks = [e for e in sel if isinstance(e, M.Insert) and e.defn is not None]
        # (devices, and footprints standing for theirs: their tags in order; the owner, Dec 9
        # 2026: "a lot of footprint naming conventions and tag naming conventions go in
        # sequential order")
        tagged = [e for e in blocks if tags.is_device(e) or tags.is_footprint(e)]
        attrs = {"TAG": len(tagged)} if tagged else {}
        for e in blocks:
            for a in e.defn.attr_texts:
                n = a["attr"]
                if n not in N.NOT_NUMBERED:
                    attrs[n] = attrs.get(n, 0) + 1
        if not texts and not attrs:
            self.ctx.message("Select texts to number (single-line or multi-line texts), or "
                             "blocks with an attribute to number")
            self.finish()
            return
        host = self.ctx.host
        how = None
        if host is not None:
            how = host.ask_numbering(len(texts), attrs) if attrs else \
                host.ask_numbering(len(texts))
        if how is None:
            self.finish()
            return
        name = how.get("attr")
        if name == "TAG":
            self._number_tags(N.ordered(tagged, how.get("order", "down")), how)
            self.finish()
            return
        if name:
            things = [e for e in blocks if any(a["attr"] == name for a in e.defn.attr_texts)]
        else:
            things = texts
        things = N.ordered(things, how.get("order", "down"))
        names = N.labels(len(things), how.get("sequence", "number"), how.get("start", "1"),
                         int(how.get("step", 1)), int(how.get("digits", 0)),
                         how.get("prefix", ""), how.get("suffix", ""),
                         how.get("letter_start", "A"))
        sheet = self.ctx.sheet()
        mode = how.get("mode", "replace")
        if name:
            # (through the attributes window's own steps: a footprint's linked rating goes
            # to its device too)
            with self.ctx.edit("Number %s" % name) as ed:
                for e, label in zip(things, names):
                    cur = sheet.entities[e.id]
                    attrs_ = dict(cur.attrs)
                    attrs_[name] = N.apply_to(cur.attrs.get(name, ""), label, mode)
                    for sh, x in host.attribute_changes(self.ctx.project, sheet, cur, attrs_,
                                                        {}):
                        ed.change(sh, x)
            self.ctx.message("Numbered %s on %d blocks: %s ... %s" % (
                name, len(things), names[0], names[-1]))
            self.finish()
            return
        with self.ctx.edit("Number texts") as ed:
            for e, label in zip(things, names):
                ed.change(sheet, e.copy(text=N.apply_to(e.text, label, mode)))
        self.ctx.message("Numbered %d texts: %s ... %s" % (len(things), names[0], names[-1]))
        self.finish()


    def _number_tags(self, things, how):
        """things' tags (devices, and footprints standing for their devices) numbered in their
        order: each device renamed as typing its tag in Properties renames it (locked, its
        contacts and footprints following it); a footprint of no device gets the tag itself.
        Refused, said, when a tag would be blank, given twice, or is another device's."""
        from . import numbering as N
        from . import tags
        p, sheet, host = self.ctx.project, self.ctx.sheet(), self.ctx.host
        index = tags.devices(p)
        targets, seen = [], set()
        for e in things:
            got = tags.parent_of(p, e, index) if tags.is_footprint(e) else None
            s_, t = got if got is not None else (sheet, e)
            key = t.attrs.get("DEV") or ("block", t.id)
            if key not in seen:             # (two footprints of one device: numbered once)
                seen.add(key)
                targets.append((s_, t))
        names = N.labels(len(targets), how.get("sequence", "number"), how.get("start", "1"),
                         int(how.get("step", 1)), int(how.get("digits", 0)),
                         how.get("prefix", ""), how.get("suffix", ""),
                         how.get("letter_start", "A"))
        mode = how.get("mode", "replace")
        new = [N.apply_to(t.attrs.get("TAG", ""), label, mode).strip()
               for (_s, t), label in zip(targets, names)]
        why = None
        mine = {t.attrs.get("DEV") for _s, t in targets if t.attrs.get("DEV")}
        if any(not n for n in new):
            why = "a tag would be blank"
        elif len({n.upper() for n in new}) < len(new):
            why = "two would get the same tag"
        else:
            for n in new:
                got = tags.find_tag(p, n)
                if got is not None and got[1].attrs.get("DEV") not in mine:
                    why = "%s is already a device's tag (sheet %s)" % (
                        got[1].attrs.get("TAG"), p.sheet_number(got[0]))
                    break
        if why:
            self.ctx.message("Tags not numbered: " + why)
            return
        # (devices first: a footprint of no device given a tag looks for a device of it, and
        # must not find one that is being renamed away from it)
        steps = sorted(zip(targets, new), key=lambda st: not tags.is_device(st[0][1]))
        with self.ctx.edit("Number tags") as ed:
            for (s_, t), n in steps:
                cur = s_.entities[t.id]
                attrs = dict(cur.attrs, TAG=n.upper() if M.caps_tagged(cur) else n)
                if tags.is_device(cur):
                    attrs["TAG_LOCK"] = "1"     # (a tag given is meant, as one typed)
                for sh, x in host.attribute_changes(p, s_, cur, attrs, {}):
                    ed.change(sh, x)
        self.ctx.message("Numbered the tags of %d device%s: %s ... %s" % (
            len(new), "" if len(new) == 1 else "s", new[0], new[-1]))


class PickWindowCmd(Command):
    """Two corners picked on the drawing (the Print window's Window): then got(rect), the
    rectangle (x0, y0, x1, y1) in drawing units, or got(None) when cancelled."""
    name, title = "PRINTWINDOW", "Print window"
    repeatable = False

    def __init__(self, ctx, got):
        super().__init__(ctx)
        self.got = got
        self.first = None
        self.rect = None

    def begin(self):
        self.ctx.prompt("Specify first corner of the area to print")

    def point(self, p):
        if self.first is None:
            self.first = self.base = self.last = p
            self.ctx.prompt("Specify opposite corner")
            return
        a = self.first
        if abs(p[0] - a[0]) < 1e-9 or abs(p[1] - a[1]) < 1e-9:
            return                      # (no area: pick another corner)
        self.rect = (min(a[0], p[0]), min(a[1], p[1]), max(a[0], p[0]), max(a[1], p[1]))
        self.finish()

    def preview(self, p):
        if self.first is None:
            return []
        a = self.first
        return [M.Polyline([a, (p[0], a[1]), p, (a[0], p[1])], True)]

    def finish(self):
        got, self.got = self.got, None
        super().finish()
        if got is not None:
            got(self.rect)


class ExplodeCmd(Command):
    """EXPLODE: block references become their lines, arcs and texts."""
    name, title = "EXPLODE", "Explode"
    selects = True

    def begin(self):
        sheet = self.ctx.sheet()
        n = 0
        new = set()
        with self.ctx.edit("Explode") as ed:
            for e in _selected(self.ctx):
                if isinstance(e, M.Insert):
                    ed.remove(sheet, e.id)
                    for q in e.exploded():
                        new.add(ed.add(sheet, q).id)
                    n += 1
        self.ctx.set_selection(new)
        self.ctx.message("Exploded %d block(s)" % n if n else "Nothing to explode: select "
                         "symbols or footprints")
        self.finish()


class GroupCmd(Command):
    """GROUP (0.37; the owner, Dec 11 2026: "the ability to group objects"; asked: as AutoCAD's
    GROUP): the selected objects become one group, picked, moved, copied and erased together
    (groups.py); one step of Undo."""
    name, title = "GROUP", "Group"
    selects = True

    def begin(self):
        from . import groups
        sheet = self.ctx.sheet()
        ids = {e.id for e in _selected(self.ctx)}
        if len(ids) < 2:
            self.ctx.message("A group needs two objects or more: select them, then Group")
            self.finish()
            return
        with self.ctx.edit("Group") as ed:
            groups.group(ed, sheet, ids)
        self.ctx.set_selection(ids)
        self.ctx.message("Grouped %d objects: a click picks them all (Ctrl+Shift+A picks "
                         "them one by one)" % len(ids))
        self.finish()


class UngroupCmd(Command):
    """UNGROUP (0.37): the groups of the selected objects taken apart, one step of Undo."""
    name, title = "UNGROUP", "Ungroup"
    selects = True

    def begin(self):
        from . import groups
        sheet = self.ctx.sheet()
        ids = {e.id for e in _selected(self.ctx)}
        with self.ctx.edit("Ungroup") as ed:
            n = groups.ungroup(ed, sheet, ids)
        self.ctx.message("Ungrouped %d group(s)" % n if n else "Nothing selected is in a group")
        self.finish()


class JoinCmd(Command):
    """JOIN (the owner, 0.26: "Unite / join lines"): the selected lines, arcs and polylines that
    touch end to end become one object (join.py): lines in a line one line, arcs of one circle
    one arc, other chains one polyline; in one step of Undo, and what couldn't be joined (gaps,
    overlaps, branches, an arc on a line, wires) said on the command line."""
    name, title = "JOIN", "Join"
    selects = True

    def begin(self):
        from . import join
        sheet = self.ctx.sheet()
        ents = [e for e in _selected(self.ctx) if not self.ctx.layer_locked(e.layer)]
        made, notes = join.plan(ents, sheet.k())
        new = set()
        if made:
            with self.ctx.edit("Join") as ed:
                for e, old in made:
                    for i in old:
                        ed.remove(sheet, i)
                    new.add(ed.add(sheet, e).id)
            took = sum(len(old) for _e, old in made)
            kinds = {}
            for e, _old in made:
                n = {"line": "line", "arc": "arc", "circle": "circle"}.get(e.kind, "polyline")
                if e.kind == "polyline" and e.closed:
                    n = "closed polyline"
                kinds[n] = kinds.get(n, 0) + 1
            self.ctx.message("Joined %d objects into %d: %s" % (
                took, len(made), ", ".join("%d %s%s" % (c, n, "" if c == 1 else "s")
                                           for n, c in sorted(kinds.items()))))
        elif not notes:
            self.ctx.message("Nothing to join: select lines, arcs or polylines whose ends "
                             "touch")
        else:
            self.ctx.message("Nothing joined")
        for line in notes:
            self.ctx.message(line)
        self.ctx.set_selection(new)
        self.finish()


class SimplifyCmd(Command):
    """SIMPLIFY (0.35; the owner, Dec 8 2026: manufacturers' drawings "have so much unneeded
    detail"): the selected objects simplified as the Simplify window says (simplify.py):
    duplicates and overlaps, small details, or only the outline and its mounting holes. What
    would go is selected while the window is open; one step of Undo."""
    name, title = "SIMPLIFY", "Simplify"
    selects = True

    def begin(self):
        ents = [e for e in _selected(self.ctx) if not self.ctx.layer_locked(e.layer)]
        if not ents:
            self.ctx.message("Nothing to simplify: select the drawing's lines first")
            self.finish()
            return
        simplify_objects(self.ctx, ents)
        self.finish()


def simplify_objects(ctx, ents):
    """Asks the window (host.ask_simplify) how, then simplifies ents in one edit. Returns the
    Plan, or None when cancelled."""
    from . import simplify
    host = getattr(ctx, "host", None)
    ask = getattr(host, "ask_simplify", None)
    keep = set(ctx.selection())

    def show(opts):
        got = simplify.plan(ents, **opts)
        ctx.set_selection(set(got.remove))
        return got
    opts = ask(len(ents), show) if ask is not None else None
    if opts is None:
        ctx.set_selection(keep)
        ctx.message("Simplify: nothing changed")
        return None
    got = simplify.plan(ents, **opts)
    if not got.remove and not got.add:
        ctx.set_selection(keep)
        ctx.message("Simplify: nothing to remove")
        return got
    sheet = ctx.sheet()
    with ctx.edit("Simplify") as ed:
        for i in got.remove:
            ed.remove(sheet, i)
        new = {ed.add(sheet, e).id for e in got.add}
    ctx.set_selection(new)
    ctx.message("Simplified: %d object(s) fewer, of %d (%s)" % (
        len(got.remove) - len(got.add), len(ents), got.say()))
    return got


def _fmt(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def _layer_shown(ctx, ed, name, color=None):
    """In edit ed, the layer an object about to be added goes on: made when the project has
    none, turned on when it is off, said on the command line (0.34.10, the owner: "They
    disappear when I click on where to put the measurement": the drawing's DIMENSIONS layer
    was off, so each dimension vanished as it was placed). One Undo step with the object."""
    lay = ctx.project.layers.get(name)
    if lay is None:
        ed.layer(name, None, M.Layer(name, color).to_dict() if color else
                 M.Layer(name).to_dict())
        return
    before = lay.to_dict()
    if not before.get("visible", True):
        ed.layer(name, before, dict(before, visible=True))
        ctx.message("Layer %s was off: turned on to show it" % name)


# name -> (class, aliases); the command line accepts the name or any alias
class DimLinearCmd(Command):
    """DIMLINEAR: a dimension across or up and down. Pick the two points it measures, then
    where its line goes: it reads the true distance (real size on a panel sheet), and its text
    is paper-sized (it prints the same at any scale)."""
    name, title = "DIMLINEAR", "Linear dimension"
    mode = "linear"

    def begin(self):
        self.pts = []
        self.ctx.prompt("Specify first extension line origin")

    def _height(self):
        return float(self.ctx.project.settings.get("dim_height", 0.1)) * self.ctx.sheet().text_k()

    def _units(self):
        return M.dim_units(self.ctx.project.settings.get("dim_units", "decimal"))

    # (its two points follow Ortho and Polar as any point does, an object snap near the mouse
    # first: the owner, 0.17.4, "Linear measurement is not following polar or ortho"; until
    # then they went where picked)
    snap_at_mouse = True

    def point(self, p):
        self.pts.append(p)
        self.base = self.last = p
        if len(self.pts) == 1:
            self.ctx.prompt("Specify second extension line origin")
        elif len(self.pts) == 2:
            self.ctx.prompt("Specify dimension line location")
        else:
            d = M.Dimension(self.pts[0], self.pts[1], p, self.mode, self._height(),
                            units=self._units())
            with self.ctx.edit(self.title) as ed:
                _layer_shown(self.ctx, ed, d.layer, "#00c8c8")
                ed.add(self.ctx.sheet(), d)
            self.ctx.message("%s %s" % (self.title, d.label()))
            self.finish()

    def preview(self, p):
        if len(self.pts) == 1:
            return [M.Line(self.pts[0], p)]
        if len(self.pts) == 2:
            return [M.Dimension(self.pts[0], self.pts[1], p, self.mode, self._height(),
                                units=self._units())]
        return []


class DimAlignedCmd(DimLinearCmd):
    """DIMALIGNED: a dimension along the line between the two points (slanted ones too)."""
    name, title = "DIMALIGNED", "Aligned dimension"
    mode = "aligned"


class UseTitleBlockCmd(Command):
    """Use as title block: the selected objects (a title block from another program's
    drawing: a block with attributes, or its lines and texts) become the project's title
    block, where they are; their attributes become fields. One step: Undo puts the old one
    back."""
    name, title = "USETITLEBLOCK", "Use as title block"
    selects = True

    def begin(self):
        from .sheetframe import use_as_title_block
        ents = _selected(self.ctx)
        sheet = self.ctx.sheet()
        if not ents or sheet is self.ctx.project.title_block:
            self.ctx.message("Use as title block: select the title block's objects on a sheet "
                             "first")
            self.finish()
            return
        try:
            with self.ctx.edit(self.title) as ed:
                made = use_as_title_block(ed, self.ctx.project, sheet, ents)
        except ValueError as ex:
            self.ctx.message("Use as title block: %s" % ex)
            self.finish()
            return
        self.ctx.set_selection(set())
        fields = sorted({f for _t, f in made})
        self.ctx.message("The project's title block now: %d object(s)%s. Undo puts the old one "
                         "back; Project properties fills its fields."
                         % (len(ents), ", fields " + ", ".join(fields) if fields else ""))
        self.finish()


class MTextCmd(Command):
    """MTEXT: click a corner of the text's box, then the opposite corner (its width: lines
    wrap there), or Enter after the first for no wrapping; then type the text, several lines,
    in a box. Its height is the text height (H types another first)."""
    name, title = "MTEXT", "Multiline text"

    def begin(self):
        self.p1 = None
        self.height = None
        self.ctx.prompt("Specify the first corner of the text (H: height)", [("Height", "H")])

    def _height(self):
        return self.height or self.ctx.text_height()

    def text(self, s):
        if s.strip().upper() == "H" and self.p1 is None:
            self.asking = True
            self.ctx.prompt("Text height (paper inches: it reads that high on paper)",
                            typing=True)
            return True
        return False

    def number(self, v):
        if getattr(self, "asking", False) and v > 0:
            self.height = float(v) * self.ctx.sheet().k()
            self.asking = False
            self.begin_again()
            return True
        return False

    def begin_again(self):
        self.ctx.prompt("Specify the first corner of the text (H: height)", [("Height", "H")])

    def point(self, p):
        if self.p1 is None:
            self.p1 = self.base = self.last = p
            self.ctx.prompt("Specify the opposite corner (lines wrap at its width), or Enter "
                            "for no wrapping")
            return
        self._ask(p)

    def enter(self):
        if self.p1 is not None:
            self._ask(None)
        else:
            self.finish()

    def _ask(self, p2):
        x0, y0 = self.p1
        if p2 is not None:
            left, top = min(x0, p2[0]), max(y0, p2[1])
            width = abs(p2[0] - x0)
        else:
            left, top, width = x0, y0, 0.0
        host = getattr(self.ctx, "host", None)
        ask = getattr(host, "ask_mtext", None)
        text = ask("") if ask is not None else None
        if text:
            mt = M.MText((left, top), text, self._height(), 0.0, "TL", width,
                         layer=self.ctx.layer())
            with self.ctx.edit(self.title) as ed:
                ed.add(self.ctx.sheet(), mt)
            self.ctx.message("Multiline text: %d line(s)" % len(mt.lines()))
        self.finish()

    def preview(self, p):
        if self.p1 is None:
            return []
        x0, y0 = self.p1
        return [M.Polyline([(x0, y0), (p[0], y0), (p[0], p[1]), (x0, p[1])], True)]


def closed_loop(e):
    """A closed shape's outline as points (a closed polyline or rectangle, a circle as 72
    sides), or None."""
    if isinstance(e, M.Polyline) and e.closed and len(e.points) >= 3:
        return [tuple(q) for q in e.points]
    if isinstance(e, M.Circle):
        return [G.polar(e.center, e.radius, i * 5.0) for i in range(72)]
    return None


def _loop_area(lp):
    a = 0.0
    for i in range(len(lp)):
        (x0, y0), (x1, y1) = lp[i], lp[(i + 1) % len(lp)]
        a += x0 * y1 - x1 * y0
    return abs(a) / 2


def boundary_at(sheet, p, visible=lambda e: True):
    """The loops of the area around p: the smallest closed shape around it, and the closed
    shapes inside that one (holes: islands), or None."""
    best = None
    for e in sheet.query((p[0], p[1], p[0], p[1])):
        lp = closed_loop(e) if visible(e) else None
        if lp is not None and M.point_in_loops(p, [lp]):
            a = _loop_area(lp)
            if best is None or a < best[0]:
                best = (a, e, lp)
    if best is None:
        return None
    _a, outer, lp = best
    loops = [lp]
    bb = outer.bbox()
    for e in sheet.query(bb):
        if e.id == outer.id or not visible(e):
            continue
        inner = closed_loop(e)
        if inner is not None and all(M.point_in_loops(q, [lp]) for q in inner) and \
                not M.point_in_loops(p, [inner]):
            loops.append(inner)
    return loops


class HatchCmd(Command):
    """HATCH: click inside a closed shape (a closed polyline, a rectangle, a circle) to fill
    it: solid, lines at 45 degrees (ANSI31), crosshatch (ANSI37) or level lines; closed
    shapes inside it stay open (islands). Click more areas, Enter to finish. The pattern, its
    spacing and angle are remembered."""
    name, title = "HATCH", "Hatch"
    OPTIONS = [("Solid", "SOLID"), ("45 lines", "ANSI31"), ("Crosshatch", "ANSI37"),
               ("Level lines", "LINES"), ("Spacing", "SP"), ("Angle", "AN")]

    def begin(self):
        v = self.ctx
        self.pattern = getattr(v, "hatch_pattern", "ANSI31")
        self.angle = getattr(v, "hatch_angle", 0.0)
        self.spacing = getattr(v, "hatch_spacing", None) or 0.125 * v.sheet().k()
        self.asking = None
        self.made = 0
        self._prompt()

    def _prompt(self):
        what = M.HATCH_PATTERNS[self.pattern][0]
        extra = "" if self.pattern == "SOLID" else ", %s in apart, at %g degrees" % (
            _fmt(self.spacing), self.angle)
        self.ctx.prompt("Click inside a closed shape to hatch it (%s%s); Enter to finish"
                        % (what, extra), self.OPTIONS)

    def _remember(self):
        self.ctx.hatch_pattern, self.ctx.hatch_angle = self.pattern, self.angle
        self.ctx.hatch_spacing = self.spacing

    def text(self, s):
        k = s.strip().upper()
        if k in M.HATCH_PATTERNS:
            self.pattern = k
            self._remember()
            self._prompt()
            return True
        if k == "SP":
            self.asking = "spacing"
            self.ctx.prompt("Space between the lines (inches, real size)", typing=True)
            return True
        if k == "AN":
            self.asking = "angle"
            self.ctx.prompt("Angle of the pattern (degrees)", typing=True)
            return True
        return False

    def number(self, v):
        if self.asking == "spacing" and v > 0:
            self.spacing = float(v)
        elif self.asking == "angle":
            self.angle = float(v) % 180.0
        else:
            return False
        self.asking = None
        self._remember()
        self._prompt()
        return True

    def point(self, p):
        sheet = self.ctx.sheet()
        loops = boundary_at(sheet, p, lambda e: self.ctx.layer_visible(e.layer))
        if loops is None:
            self.ctx.message("No closed shape around that point: hatch fills a closed "
                             "polyline, rectangle or circle")
            return
        h = M.Hatch(loops, self.pattern, self.angle, self.spacing, layer=self.ctx.layer())
        with self.ctx.edit(self.title) as ed:
            ed.add(sheet, h)
        self.made += 1
        self.ctx.message("Hatched (%s)%s" % (M.HATCH_PATTERNS[self.pattern][0],
                                             ", %d island(s) left open" % (len(loops) - 1)
                                             if len(loops) > 1 else ""))

    def enter(self):
        if self.asking:
            self.asking = None
            self._prompt()
            return
        self.finish()


def next_balloon(project):
    """The next item number for a balloon: one more than the highest on any sheet."""
    n = 0
    for sh in project.sheets:
        for e in sh.entities.values():
            if isinstance(e, M.Leader) and e.balloon:
                try:
                    n = max(n, int(e.text.strip()))
                except ValueError:
                    pass
    return n + 1


class LeaderCmd(Command):
    """LEADER (AutoCAD's LEADER and MLEADER in one): pick the arrow's point, then where the
    line bends, Enter; then type the note, or B for a balloon with an item number (Enter
    takes the next one). Its text is paper-sized, as a dimension's."""
    name, title = "LEADER", "Leader"

    def begin(self):
        self.pts = []
        self.step = "points"
        self.ctx.prompt("Specify the arrow's point")

    def _height(self):
        return float(self.ctx.project.settings.get("dim_height", 0.1)) * self.ctx.sheet().text_k()

    def point(self, p):
        if self.step != "points":
            return
        self.pts.append(p)
        self.base = self.last = p
        if len(self.pts) == 1:
            self.ctx.prompt("Specify where the line goes")
        else:
            self.ctx.prompt("Next point, or Enter for the text")

    def enter(self):
        if self.step == "points":
            if len(self.pts) < 2:
                self.finish()
                return
            self.step = "text"
            self.ctx.prompt("Type the note (Enter: none), or B for a balloon", [("Balloon", "B")],
                            typing=True)
            return
        if self.step == "text":
            self._make("", False)
        elif self.step == "number":
            self._make(str(next_balloon(self.ctx.project)), True)

    def text(self, s):
        if self.step == "text":
            if s.strip().upper() == "B":
                self.step = "number"
                self.ctx.prompt("Item number: Enter for %d, or type one"
                                % next_balloon(self.ctx.project), typing=True)
                return True
            self._make(s, False)
            return True
        if self.step == "number":
            self._make(s.strip() or str(next_balloon(self.ctx.project)), True)
            return True
        return False

    def _make(self, text, balloon):
        ld = M.Leader(self.pts, text, balloon, self._height())
        with self.ctx.edit(self.title) as ed:
            _layer_shown(self.ctx, ed, ld.layer, "#00c8c8")
            ed.add(self.ctx.sheet(), ld)
        self.ctx.message("Leader with %s" % ("balloon %s" % text if balloon
                                             else ("note \"%s\"" % text if text else "no text")))
        self.finish()

    def preview(self, p):
        if self.step != "points" or not self.pts:
            return []
        return [M.Leader(self.pts + [p], "", False, self._height())]


def _one_leader(ctx):
    """The one leader selected, or None."""
    sh = ctx.sheet()
    got = [sh.entities[i] for i in ctx.selection() if i in sh.entities]
    return got[0] if len(got) == 1 and isinstance(got[0], M.Leader) else None


class LeaderAddCmd(Command):
    """Add leader (AutoCAD's Add leader of a multileader; the owner, Dec 13 2026: "I need to be
    able to add additional leaders"): pick a leader (or have one selected), then click where
    each new arrow points; each runs straight from there to the leader's note. One step to
    undo each; Enter or Esc ends."""
    name, title = "LEADERADD", "Add leader"

    def begin(self):
        self.ld = _one_leader(self.ctx)
        if self.ld is None:
            self.picking = True
            self.ctx.prompt("Select a leader")
        else:
            self._ask()

    def _ask(self):
        self.picking = False
        self.base = self.last = self.ld.points[-1]
        self.ctx.prompt("Specify the new arrow's point (Enter: done)")

    def pick(self, p):
        ent = self.ctx.pick_entity(p, M.Leader)
        if ent is None:
            self.ctx.message("Pick a leader.")
            return
        self.ld = ent
        self._ask()

    def point(self, p):
        if self.picking or self.ld is None:
            return
        ld = self.ctx.sheet().entities.get(self.ld.id)
        if ld is None:
            self.finish()
            return
        if G.dist(p, ld.points[-1]) < 1e-9:
            self.ctx.message("The new arrow's point is the note's end: pick another.")
            return
        new = ld.with_arm(p)
        with self.ctx.edit(self.title) as ed:
            ed.change(self.ctx.sheet(), new)
        self.ld = new
        self.ctx.message("Leader added (%d arrows)" % (1 + len(new.extra)))

    def preview(self, p):
        if self.picking or self.ld is None:
            return []
        ld = self.ctx.sheet().entities.get(self.ld.id)
        return [ld.with_arm(p)] if ld is not None and G.dist(p, ld.points[-1]) > 1e-9 else []


class LeaderRemoveCmd(Command):
    """Remove leader: click an added arrow of a leader to take it off (its first arrow, the
    one it was drawn with, stays). One step to undo each; Enter or Esc ends."""
    name, title = "LEADERREMOVE", "Remove leader"

    def begin(self):
        self.picking = True
        self.ctx.prompt("Click an added arrow of a leader to remove it (Enter: done)")

    def pick(self, p):
        ent = self.ctx.pick_entity(p, M.Leader)
        near = ent.arm_near(p) if ent is not None else None
        if near is None:
            self.ctx.message("Click an added arrow of a leader (its first one stays).")
            return
        k, d = near
        main = list(ent.points)
        d_main = min(G.dist_to_segment(p, a, b) for a, b in zip(main, main[1:]))
        # (the added arrow is what was clicked when it is the nearest piece of the leader,
        # give or take its arrowhead, not its first arrow or its note)
        if d_main < d or d > ent.distance(p) + ent.height * 0.5:
            self.ctx.message("That's the leader's first arrow: it stays. Click an added one.")
            return
        with self.ctx.edit(self.title) as ed:
            ed.change(self.ctx.sheet(), ent.without_arm(k))
        self.ctx.message("Leader removed (%d arrows left)" % len(ent.extra))


def parse_duct_size(text):
    """2x3, 2 x 3, 1.5x3 (inches) or 50x75mm -> (width, depth) in inches, or None."""
    import re
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[xX*]\s*(\d+(?:\.\d+)?)\s*(mm)?\s*", text or "")
    if not m:
        return None
    w, d = float(m.group(1)), float(m.group(2))
    if m.group(3):
        w, d = w / 25.4, d / 25.4
    return (w, d) if w > 0 and d > 0 else None


class _RunCmd(Command):
    """Draw a straight real-size piece: its start, then its end (or a typed length toward
    the cursor). Size options before the first click."""
    kind = None

    def begin(self):
        self.p1 = None
        self._prompt_start()

    def _straight(self, p):
        """The end point straight across or up and down from the start, whichever way the
        point lies (rail and duct go straight: a snap off the line only sets the length)."""
        a = self.p1
        if abs(p[0] - a[0]) >= abs(p[1] - a[1]):
            return (p[0], a[1])
        return (a[0], p[1])

    def point(self, p):
        if self.p1 is None:
            self.p1 = self.base = self.last = p
            self.end_prompt()
            return
        p = self._straight(p)
        if G.dist(self.p1, p) < 1e-6:
            return
        e = self.place(self.p1, p)
        with self.ctx.edit(self.title) as ed:
            _layer_shown(self.ctx, ed, e.layer)
            ed.add(self.ctx.sheet(), e)
        self.ctx.message("%s, %s long" % (e.name(), M.fmt_inches(e.length())))
        self.finish()

    def preview(self, p):
        if self.p1 is None:
            return []
        raw = p
        p = self._straight(p)
        if G.dist(self.p1, p) < 1e-6:
            return []
        self.side_from(raw, p)
        return [self.place(self.p1, p)]

    def end_prompt(self):
        self.ctx.prompt("Specify end point, or type the length (toward the cursor)")

    def side_from(self, raw, p):
        """(where the cursor is off the line: a duct's side)"""

    def place(self, a, b):
        return self.make(a, b)


class RailCmd(_RunCmd):
    """DINRAIL: DIN rail at real size, from one end to the other. Profiles: 7.5 (TS35 x 7.5
    mm, to start), 15 (TS35 x 15 mm), MINI (TS15)."""
    name, title = "DINRAIL", "DIN rail"
    PICK = {"7.5": "TS35x7.5", "TS35X7.5": "TS35x7.5", "15": "TS35x15", "TS35X15": "TS35x15",
            "MINI": "TS15", "TS15": "TS15"}

    def _profile(self):
        key = self.ctx.project.settings.get("rail_profile", "TS35x7.5")
        return key if key in M.RAIL_PROFILES else "TS35x7.5"

    def _prompt_start(self):
        self.ctx.prompt("Specify start point (%s)" % M.RAIL_PROFILES[self._profile()][0],
                        [("TS35 x 7.5", "7.5"), ("TS35 x 15", "15"), ("TS15 mini", "MINI")])

    def text(self, s):
        key = self.PICK.get(s.strip().upper())
        if key is None or self.p1 is not None:
            return False
        self.ctx.project.settings["rail_profile"] = key
        self._prompt_start()
        return True

    def make(self, a, b):
        key = self._profile()
        _n, w, d = M.RAIL_PROFILES[key]
        # (drawn behind the parts on it: railhide; Properties... turns it off)
        return M.Rail(a, b, key, w, d, attrs={"HIDE": "1"})


JUMPER_PITCHES = ("5.2", "6.2", "8.2", "10.2")    # (mm: common terminal block widths)


class JumperCmd(_RunCmd):
    """JUMPER (0.37; the owner, Dec 11 2026: "a jumper maker (panel drawing), similar to the
    way din rail and wire duct works"): a jumper across terminal blocks, a hatched bar whole
    poles long (model.Jumper). Click the first pole's center, then the last's (or type how
    many poles, toward the cursor); before the first click, P and a pitch (P5.2mm, P0.25) or W
    and a width (W0.2) set them, kept in the project for the next one (saved with the jumper,
    in its step of Undo)."""
    name, title = "JUMPER", "Jumper"

    def _setting(self, key, default):
        typed = getattr(self, "typed", {})
        return float(typed.get(key, self.ctx.project.settings.get(key, default)))

    def _pitch(self):
        return self._setting("jumper_pitch", 5.2 / 25.4)

    def _width(self):
        return self._setting("jumper_width", 0.2)

    def _prompt_start(self):
        self.ctx.prompt("Specify the first pole's center (pitch %s, width %s; or type P and a "
                        "pitch: P5.2mm, or W and a width: W0.2)" % (
                            M.fmt_inches(self._pitch()), M.fmt_inches(self._width())),
                        [("%s mm" % mm, "P%smm" % mm) for mm in JUMPER_PITCHES])

    def end_prompt(self):
        self.ctx.prompt("Specify the last pole's center, or type how many poles (toward the "
                        "cursor)")

    def text(self, s):
        t = s.strip().upper()
        if self.p1 is None and t[:1] in ("P", "W") and len(t) > 1:
            v = parse_number(t[1:].lower())
            if v is None or v <= 0:
                return False
            # (kept here and saved with the jumper: a setting changed outside an edit isn't
            # undone or redone with it)
            self.typed = dict(getattr(self, "typed", {}))
            self.typed["jumper_pitch" if t[0] == "P" else "jumper_width"] = v
            self._prompt_start()
            return True
        if self.p1 is not None and t.isdigit() and int(t) >= 1:
            cur = getattr(self.ctx, "cursor", None)
            aim = self._straight(self.ctx.resolve(cur)) if cur is not None else None
            if aim is None or G.dist(self.p1, aim) < 1e-9:
                aim = (self.p1[0] + 1.0, self.p1[1])
            self._add(self.make(self.p1, aim, int(t)))
            return True
        return False

    def point(self, p):
        if self.p1 is None:
            _RunCmd.point(self, p)
            return
        p = self._straight(p)
        if G.dist(self.p1, p) < 1e-6:
            return
        self._add(self.make(self.p1, p))

    def _add(self, e):
        settings = self.ctx.project.settings
        changed = {k: v for k, v in getattr(self, "typed", {}).items() if settings.get(k) != v}
        with self.ctx.edit(self.title) as ed:
            _layer_shown(self.ctx, ed, e.layer)
            ed.add(self.ctx.sheet(), e)
            if changed:
                ed.project_settings(changed)
        self.ctx.message("%s at %s (%s long)" % (e.name(), M.fmt_inches(e.pitch),
                                                 M.fmt_inches(e.length())))
        self.finish()

    def make(self, a, b, poles=None):
        """From the first pole's center a toward b: the last pole's center (its count rounded,
        two at least), or poles of them."""
        pitch = self._pitch()
        d = G.dist(a, b)
        n = poles if poles else max(2, int(round(d / pitch)) + 1)
        ux, uy = ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d > 1e-12 else (1.0, 0.0)
        return M.Jumper((a[0] - ux * pitch / 2, a[1] - uy * pitch / 2),
                        (a[0] + ux * (n - 0.5) * pitch, a[1] + uy * (n - 0.5) * pitch),
                        pitch, self._width())


class CableMarkCmd(Command):
    """CABLEMARK (0.38; the owner, Dec 15 2026: a 480V circuit drawn as wires from a terminal
    block in the panel to a disconnect and a motor in the field is a four-conductor cable in
    fact): a line drawn across a cable's conductors where they are drawn as wires, its name and
    type past its second point (model.CableMark). Click one side of the wires, then the other;
    then the cable's name (Enter: the next free one, W and the page; or a cable marked on
    another page, to mark its other end), then its type (4C 12AWG; Enter: none, or the type
    that cable has). One mark on a page names the cable there; marks of one name are one
    cable."""
    name, title = "CABLEMARK", "Cable mark"

    def begin(self):
        self.p1 = self.p2 = None
        self.step = "p1"
        self.ctx.prompt("Specify a point on one side of the cable's wires")

    def _height(self):
        return float(self.ctx.project.settings.get("tag_height", 0.1)) * self.ctx.sheet().k()

    def _mark(self, p2, cable="", ctype=""):
        return M.CableMark(self.p1, p2, cable, ctype, self._height())

    def point(self, p):
        from . import cablemarks
        if self.step == "p1":
            self.p1 = self.base = self.last = p
            self.step = "p2"
            self.ctx.prompt("Specify a point on the other side of the wires")
            return
        if self.step != "p2" or G.dist(self.p1, p) < 1e-6:
            return
        got = cablemarks.crossed(self.ctx.sheet(), self._mark(p))
        if not got:
            self.ctx.message("The line crosses no wire: draw it across the cable's wires")
            return
        self.p2, self.n = p, len(got)
        self._ask_name()

    def _ask_name(self):
        from . import cablemarks, fans
        project, sheet = self.ctx.project, self.ctx.sheet()
        have = cablemarks.cables(project)
        # (cables marked on other pages only: this mark may be their other end)
        elsewhere = [c for c in sorted(have, key=lambda c: (len(c), c))
                     if all(s is not sheet for s, _m in have[c]["marks"])]
        self.offer = fans.next_cable(project, sheet)
        self.step = "name"
        self.ctx.prompt("%d conductor(s): the cable's name <%s>, or type one" % (
            self.n, self.offer), [(c, c) for c in [self.offer] + elsewhere[-3:]])

    def _ask_type(self):
        from . import cablemarks
        self.type_offer = cablemarks.cables(self.ctx.project).get(
            self.cable, {}).get("type", "")
        self.step = "type"
        self.ctx.prompt("Cable %s: its type, as 4C 12AWG (Enter: %s)" % (
            self.cable, self.type_offer or "none"), typing=True)

    def text(self, s):
        t = s.strip()
        if self.step == "name" and t:
            name = t.upper()
            if " " in name or name.startswith("-") or name.endswith("-"):
                return False
            self.cable = name
            self._ask_type()
            return True
        if self.step == "type":
            self._add(t or self.type_offer)
            return True
        return False

    def enter(self):
        if self.step == "name":
            self.cable = self.offer
            self._ask_type()
            return
        if self.step == "type":
            self._add(self.type_offer)
            return
        self.finish()

    def _add(self, ctype):
        e = self._mark(self.p2, self.cable, ctype)
        with self.ctx.edit(self.title) as ed:
            _layer_shown(self.ctx, ed, e.layer)
            ed.add(self.ctx.sheet(), e)
        self.ctx.message("Cable %s marked across %d wire(s)" % (e.cable, self.n))
        self.finish()

    def preview(self, p):
        if self.step == "p2" and G.dist(self.p1, p) > 1e-6:
            return [self._mark(p, "?")]
        if self.step in ("name", "type"):
            return [self._mark(self.p2, getattr(self, "cable", "") or self.offer)]
        return []


class DuctCmd(_RunCmd):
    """DUCT: wire duct at real size, from one end to the other. Type its size first: width x
    depth, 2x3 (inches) or 50x75mm."""
    name, title = "DUCT", "Wire duct"

    def _size(self):
        got = self.ctx.project.settings.get("duct_size", [2.0, 3.0])
        return float(got[0]), float(got[1])

    def _prompt_start(self):
        # (the standard sizes as buttons too: width x depth, inches)
        self.ctx.prompt("Specify start corner (%s; or a size: width x depth, 2x3, 1.5x3, "
                        "50x75mm)" % M.size_text(*self._size()),
                        [(M.size_text(w, d), "%gx%g" % (w, d)) for w, d in M.DUCT_SIZES])

    def text(self, s):
        if s.strip().upper() == "F" and self.p1 is not None:
            self.side = -self.side
            return True
        got = parse_duct_size(s)
        if got is None or self.p1 is not None:
            return False
        self.ctx.project.settings["duct_size"] = [got[0], got[1]]
        self._prompt_start()
        return True

    def make(self, a, b):
        w, d = self._size()
        hatch = {"HATCH": "1"} if self.ctx.project.settings.get("duct_hatch") else None
        return M.Duct(a, b, "", w, d, attrs=hatch)

    # (from a corner, not its middle: the owner, 0.18, "For adding wire duct, the start point
    # needs to be at the corner, not the middle": the two points are one edge, corner to
    # corner, the duct on the side of it the cursor is on, F the other side)
    side = 1.0

    def end_prompt(self):
        self.ctx.prompt("Specify the other corner along this edge, or type the length (the "
                        "duct goes on the side the cursor is; F: the other side)",
                        [("Other side", "F")])

    def side_from(self, raw, p):
        a = self.p1
        L = G.dist(a, p)
        if L <= 1e-9:
            return
        n = (-(p[1] - a[1]) / L, (p[0] - a[0]) / L)          # (left of the way it goes)
        off = (raw[0] - a[0]) * n[0] + (raw[1] - a[1]) * n[1]
        if abs(off) > 1e-9:
            self.side = 1.0 if off > 0 else -1.0

    def place(self, a, b):
        w, _d = self._size()
        L = G.dist(a, b)
        n = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)
        k = self.side * w / 2.0
        return self.make((a[0] + n[0] * k, a[1] + n[1] * k), (b[0] + n[0] * k, b[1] + n[1] * k))


class ScootCmd(_TwoPoint):
    """SCOOT (AutoCAD Electrical's): select devices, a base point, then where to. They move
    with everything attached to them (the owner, 0.17.3: "I need to be able to scoot a motor
    and everything attached to it gets scooted with it. Same thing if I scoot a vfd"): the
    symbols wired to them and the wires between, straight across or up and down; a wire
    leaving that branch onto a bus slides along it, or stretches when the move isn't along
    it (scoot.branch_moved). O: only these devices, sliding along their own wire as before
    (across a rung, or up and down a vertical wire), the wires on their pins stretching and
    shortening, stopping short of a wire's far end or corner."""
    name, title = "SCOOT", "Scoot"
    only = False
    ACROSS = ("A wire runs through a pin of what would move, across the way it goes: scoot "
              "along that wire, or cut it at the pin first (Trim wire)")
    STRANDS = ("A wire would come off a pin: it runs on through a pin of a device (one that "
               "stays, or one that moves while the wire's far end stays). Cut it at the pin "
               "first (Trim wire), or scoot that device too")
    why = ACROSS

    def begin(self):
        from . import scoot
        sel = _selected(self.ctx)
        self.devs = scoot.devices(sel)
        self.run = None
        if not self.devs:
            # a wire's run instead: picked, then where it goes (the owner, 0.16: AutoCAD
            # Electrical's Scoot drags a wire too, the wires joined to it following)
            self.ents = []
            self.from_pt = None
            self.picking = True
            self.ctx.set_selection(set())
            self.gauge = None
            self.num_pick = None
            self.ctx.prompt("Scoot: click the run of wire to move, a wire number, or a wire's "
                            "gauge and color label (or select symbols on a wire first)",
                            [("Reset", "R")])
            return
        self.ax = scoot.axis(self.devs[0])
        self.ents = self.devs
        self.from_pt = None
        self._ask_base()

    def _ask_base(self):
        self.ctx.prompt("Specify base point (%s)" % (
            "only these, along their wire" if self.only else
            "with everything attached to them"),
            [("Everything attached", "A") if self.only else ("Only these", "O")])

    def text(self, s):
        k = s.strip().upper()
        if not getattr(self, "devs", None) and k == "R" and (self.picking or
                                                             self.selecting()):
            self._gauge_reset()
            return True
        if self.devs and k in ("O", "A"):
            self.only = k == "O"
            if self.from_pt is None:
                self._ask_base()
            return True
        return False

    def _branch_delta(self, p):
        """Straight across or up and down, whichever the cursor is more."""
        dx, dy = p[0] - self.from_pt[0], p[1] - self.from_pt[1]
        return (dx, 0.0) if abs(dx) >= abs(dy) else (0.0, dy)

    def _slide(self, p):
        from . import scoot
        d = (p[0] - self.from_pt[0]) * self.ax[0] + (p[1] - self.from_pt[1]) * self.ax[1]
        sheet = self.ctx.sheet()
        for e in self.devs:                 # (all together: as far as the tightest allows)
            if scoot.axis(e) == self.ax:
                d = scoot.clamp(sheet, e, self.ax, d)
        return d

    def result(self, p):
        from . import scoot
        if not self.only:
            dx, dy = self._branch_delta(p)
            sheet = self.ctx.sheet()
            got = scoot.branch_moved(sheet, self.devs, dx, dy)
            self.why = self.ACROSS
            if got is not None and scoot.strands(sheet, got, (dx, dy)):
                self.why = self.STRANDS
                return None
            return got
        d = self._slide(p)
        return [e.moved(self.ax[0] * d, self.ax[1] * d) if scoot.axis(e) == self.ax else e
                for e in self.devs]

    def apply(self, p):
        if self.only:
            d = self._slide(p)
        else:
            dx, dy = self._branch_delta(p)
            d = abs(dx) + abs(dy)
        sheet = self.ctx.sheet()
        got = self.result(p)
        if got is None:
            self.ctx.message(self.why)
            self.finish()
            return
        olds = {e.id: sheet.entities[e.id] for e in got
                if isinstance(e, M.Wire) and e.id in sheet.entities}
        # (the pins on a stretched wire's middle whose symbols move with the branch: still
        # on it where they go, not pins it would newly cross; the long battery, 0.38, seed
        # 10809: an overload moving with one wire, its other pin on the middle of one leaving
        # the branch, which then took a way round it and left it without its wire)
        from .wires import _met
        moving = {e.id for e in got if isinstance(e, M.Insert)}
        had = {eid: {k for k in _met(sheet, old.points, eid) if k[0] == "pin" and
                     k[1] in moving} for eid, old in olds.items()}
        wired = _wired_pins(sheet, olds.values())
        try:
            with self.ctx.edit(self.title) as ed:
                # (a wire squeezed to nothing between what moves and what stays goes)
                put_changed(ed, sheet, got)
                # (a wire stretched by the branch moving, its end and the run beside it slid,
                # keeps clear of the pins it would cross, as with Move and Stretch: the
                # battery, seed 603, step 864, a run slid through a terminal block's pins)
                _stretched_clear(ed, sheet, olds, had)
                # (and where no way kept every pin it was on, nothing moves: two symbols
                # stacked on a slanted wire's middle, the long battery, 0.38, seed 10809)
                if _wired_pins(sheet, (), wired) != wired:
                    raise _Stranded()
        except _Stranded:
            self.ctx.message(self.STRANDS)
            self.finish()
            return
        self.ctx.message("Scooted %s%s" % (M.fmt_inches(abs(d)), "" if self.only else
                                           " with everything attached (%d objects)"
                                           % len(got)))
        self.finish()

    def start(self):
        Command.start(self)
        if self.selecting():
            self.ctx.prompt("Select objects, or click a wire number or a wire's gauge and color "
                            "label to slide it (Enter when done)")

    def select_click(self, p):
        runs = self._gauge_at(p)
        num = None if runs is not None else self._number_at(p)
        if runs is None and num is None:
            return False
        self.phase = None
        self.devs, self.run, self.ents, self.from_pt = [], None, [], None
        if runs is not None:
            self._gauge_pick(p, runs)
        else:
            self._number_pick(p, num)
        return True

    # ---- a gauge and color label ----------------------------------------------------------
    # (the owner, 0.32: "I'd like to be able to reposition the loop thingy that says what
    # gauge the wires are and color... normally they're stationary and I can't select them,
    # but if I click scoot, then I can": it slides along its own wire, kept as
    # Wire.gauge_at, the distance along the wire it sits at)
    def _gauge_at(self, p):
        """The runs ([[wire ids]]) of the gauge label or oval under p, or None."""
        from . import wirenums
        r = 5.0 / max(getattr(self.ctx, "scale", 1.0), 1e-9)
        best = None
        for t, mark, runs in wirenums.gauge_owners(self.ctx.project, self.ctx.sheet()):
            boxes = [t.bbox()] if t is not None and t.bbox() else []
            if mark is not None:
                (cx, cy), half, thin, up, _leader = mark
                w, h = (half, thin) if up else (thin, half)
                boxes.append((cx - w, cy - h, cx + w, cy + h))
            for b in boxes:
                dx = max(b[0] - p[0], 0.0, p[0] - b[2])
                dy = max(b[1] - p[1], 0.0, p[1] - b[3])
                d = (dx * dx + dy * dy) ** 0.5
                if d <= r and (best is None or d < best[0]) and any(runs):
                    best = (d, runs)
        return best[1] if best else None

    def _gauge_put(self, p, runs, reset=False):
        """The wires of each run with the label at p (on the run's wire nearest it; a label
        shared by several runs, side by side with it: wirenums.bundle_spot), the run's other
        wires cleared: [(old, new)] of the wires that change; None when the runs of a shared
        label don't run side by side at p."""
        from . import wirenums
        sheet = self.ctx.sheet()
        spot = None
        if not reset and len(runs) > 1:
            spot = wirenums.bundle_spot(sheet, runs, p)
            if spot is None:
                return None
        out = []
        for ids in runs:
            ws = [sheet.entities[i] for i in ids if isinstance(sheet.entities.get(i), M.Wire)]
            if not ws:
                continue
            near = None if reset or spot is not None else min(ws, key=lambda w: w.distance(p))
            for w in ws:
                if spot is not None:
                    want = [spot[w.id]] if w.id in spot else []
                else:
                    want = [round(w.length_at(p), 6)] if w is near else []
                if list(w.gauge_at) != want:
                    out.append((w, w.copy(gauge_at=want)))
        return out

    def _gauge_reset(self):
        """R: every gauge label and wire number on the sheet back where the program puts it
        (a number placed by Wire number label stays where it was put)."""
        sheet = self.ctx.sheet()
        ws = [w for w in sheet.entities.values() if isinstance(w, M.Wire) and
              (w.gauge_at or w.num_at)]
        ng = sum(1 for w in ws if w.gauge_at)
        nn = sum(1 for w in ws if w.num_at)
        if ws:
            with self.ctx.edit("Scoot: labels back") as ed:
                for w in ws:
                    ed.change(sheet, w.copy(gauge_at=[], num_at=[]))
        self.ctx.message("%d gauge label(s) and the numbers of %d wire(s) put back where the "
                         "program places them" % (ng, nn)
                         if ws else "No gauge label or wire number on this sheet was moved")
        self.finish()

    def _gauge_pick(self, p, runs):
        t = next((t for t, _m, rr in self._owners() if rr == runs), None)
        self.gauge = (runs, t.text if t is not None else "", t.height if t else 0.1)
        self.num_pick = None
        self.picking = False
        self.base = self.last = p
        self.ctx.prompt("Specify where the label goes along its wire")

    def _gauge_preview(self, p):
        from .model import Text as _T
        return [_T(p, self.gauge[1], self.gauge[2], 0.0, "center")]

    # ---- a wire number ---------------------------------------------------------------------
    # (Benji, Dec 14 2026: "move the wire numbers along the wire"; the owner: "just make it so
    # the current scoot can also do the wire label"): a number slides along its own wire, as
    # a gauge label does. One placed by Wire number label is moved where it is (Wire.labels);
    # one the program placed is kept where Scoot put it (Wire.num_at), and the other numbers
    # of its part where they show now
    def _number_at(self, p):
        """(which of wirenums.number_owners, it) of the wire number under p, or None: in its
        box, or nearer it than its wire (a click on the wire beside it is on the wire)."""
        from . import wirenums
        r = 5.0 / max(getattr(self.ctx, "scale", 1.0), 1e-9)
        sheet = self.ctx.sheet()
        best = None
        for n, got in enumerate(wirenums.number_owners(self.ctx.project, sheet)):
            b = got[0].bbox()
            if not b:
                continue
            dx = max(b[0] - p[0], 0.0, p[0] - b[2])
            dy = max(b[1] - p[1], 0.0, p[1] - b[3])
            d = (dx * dx + dy * dy) ** 0.5
            w = sheet.entities.get(got[2])
            if d > 0.0 and w is not None and w.distance(p) <= d:
                continue
            if d <= r and (best is None or d < best[0]):
                best = (d, (n, got))
        return best[1] if best else None

    def _number_pick(self, p, num):
        self.num_pick = num
        self.gauge = None
        self.picking = False
        self.base = self.last = p
        self.ctx.prompt("Specify where the number goes along its wire")

    def _number_put(self, p):
        """The wires that change with the picked number at p along its own wire."""
        from . import wirenums
        sheet = self.ctx.sheet()
        n, (t, part, wid, kind, idx) = self.num_pick
        w = sheet.entities.get(wid)
        if not isinstance(w, M.Wire):
            return []
        at = round(w.length_at(p), 6)
        if kind == "placed":
            if idx >= len(w.labels):
                return []
            labs = list(w.labels)
            labs[idx] = at
            return [w.copy(labels=labs)] if sorted(labs) != list(w.labels) else []
        spots = {}
        for m, (t2, part2, wid2, kind2, _i) in enumerate(
                wirenums.number_owners(self.ctx.project, sheet)):
            w2 = sheet.entities.get(wid2)
            if part2 != part or kind2 != "auto" or not isinstance(w2, M.Wire):
                continue
            b = t2.bbox()
            here = ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            spots.setdefault(wid2, []).append(at if m == n else round(w2.length_at(here), 6))
        out = []
        for i, ts in spots.items():
            old = sheet.entities[i]
            new = old.copy(num_at=ts)
            if new.num_at != old.num_at:
                out.append(new)
        return out

    # ---- a wire's run ----------------------------------------------------------------------
    def pick(self, p):
        runs = self._gauge_at(p)
        if runs is not None:
            self._gauge_pick(p, runs)
            return
        num = self._number_at(p)
        if num is not None:
            self._number_pick(p, num)
            return
        w = self.ctx.pick_entity(p, M.Wire)
        if w is None:
            self.ctx.message("Click a wire")
            return
        k = min(range(len(w.points) - 1),
                key=lambda i: G.dist_to_segment(p, w.points[i], w.points[i + 1]))
        a, b = w.points[k], w.points[k + 1]
        if abs(a[0] - b[0]) > 1e-9 and abs(a[1] - b[1]) > 1e-9:
            self.ctx.message("That run is slanted: Scoot moves runs across or up and down")
            return
        self.run = (w, k)
        self.picking = False
        self.base = self.last = p
        self.ctx.prompt("Specify where the run goes (%s)" % (
            "up or down" if abs(a[1] - b[1]) < 1e-9 else "left or right"))

    def _run_moved(self, p):
        w, k = self.run
        return _run_drag(self.ctx, w, k, p)

    def _owners(self):
        from . import wirenums
        return wirenums.gauge_owners(self.ctx.project, self.ctx.sheet())

    def point(self, p):
        if getattr(self, "num_pick", None) is not None:
            got = self._number_put(p)
            if got:
                sheet = self.ctx.sheet()
                with self.ctx.edit("Scoot wire number") as ed:
                    for new in got:
                        ed.change(sheet, new)
                self.ctx.message("Wire number moved")
            self.finish()
            return
        if getattr(self, "gauge", None) is not None:
            got = self._gauge_put(p, self.gauge[0])
            if got is None:
                self.ctx.message("Those wires don't run side by side there: pick a point where "
                                 "they do, or Esc")
                return
            if got:
                sheet = self.ctx.sheet()
                with self.ctx.edit("Scoot label") as ed:
                    for _old, new in got:
                        ed.change(sheet, new)
                self.ctx.message("Gauge label moved")
            self.finish()
            return
        if self.run is None:
            return _TwoPoint.point(self, p)
        got = self._run_moved(p)
        if not got:
            w, k = self.run
            _run_drag(self.ctx, w, k, p, say=True)
        if got:
            from .wires import run_line
            sheet = self.ctx.sheet()
            w, k = self.run
            olds = {i: sheet.entities.get(i) for i in got}
            _write_drag(self.ctx, self.title, sheet, got, olds, run_line(w, k, p))
        self.finish()

    def preview(self, p):
        if getattr(self, "num_pick", None) is not None:
            t = self.num_pick[1][0]
            return [M.Text(p, t.text, t.height, t.angle, "center")]
        if getattr(self, "gauge", None) is not None:
            return self._gauge_preview(p)
        if self.run is None:
            if not self.devs or self.from_pt is None:
                return []
            return (self.result(p) or []) + [M.Line(self.from_pt, p)]
        return list(self._run_moved(p).values())


class AlignDevicesCmd(Command):
    """AEALIGN (AutoCAD Electrical's Align): click the device to line up with, then the
    devices to line up; Enter. Each slides along its own wire (as Scoot) until it is in line:
    in the same column on rungs across, in the same row on wires up and down."""
    name, title = "AEALIGN", "Align devices"
    repeatable = True

    def begin(self):
        self.picking = True
        self.ref = None
        self.targets = []
        self.ctx.prompt("Click the device to line up with")

    def pick(self, p):
        from . import scoot
        e = self.ctx.pick_entity(p)
        if not (isinstance(e, M.Insert) and scoot.axis(e) is not None):
            self.ctx.message("Click a symbol on a wire")
            return
        if self.ref is None:
            self.ref = e
            self.ctx.prompt("Click the devices to line up (Enter when done)")
            self.ctx.set_selection({e.id})
            return
        if e.id != self.ref.id and all(t.id != e.id for t in self.targets):
            self.targets.append(e)
            self.ctx.set_selection({self.ref.id} | {t.id for t in self.targets})

    def enter(self):
        from . import scoot
        if self.ref is None or not self.targets:
            self.finish()
            return
        sheet = self.ctx.sheet()
        short = 0
        with self.ctx.edit(self.title) as ed:
            for t in self.targets:
                cur = sheet.entities.get(t.id, t)
                ax = scoot.axis(cur)
                want = (self.ref.pos[0] - cur.pos[0]) * ax[0] + \
                    (self.ref.pos[1] - cur.pos[1]) * ax[1]
                d = scoot.clamp(sheet, cur, ax, want)
                if abs(d - want) > 1e-9:
                    short += 1
                if abs(d) > 1e-12:
                    ed.change(sheet, cur.moved(ax[0] * d, ax[1] * d))
        self.ctx.set_selection(set())
        self.ctx.message("Lined up %d device(s)%s" % (
            len(self.targets) - short, "; %d stopped where their wire ends" % short
            if short else ""))
        self.finish()

    def cancel(self):
        self.ctx.set_selection(set())


class AlignObjectsCmd(Command):
    """ALIGNOBJ: line up the selected objects (footprints, DIN rail, duct...) by an edge or
    their middles, as drawing programs' Align does: Left, Center, Right, Top, Middle or Bottom,
    then click the object to line them up with (Enter: the selection's own outer edge, or
    its middle). Each moves straight across (Left, Center, Right) or straight up and down
    (Top, Middle, Bottom); one undoable step; wires on a moved symbol's pins follow."""
    name, title = "ALIGNOBJ", "Align objects"
    selects = True
    WAYS = {"L": "left", "C": "center", "R": "right", "T": "top", "M": "middle",
            "B": "bottom"}

    def begin(self):
        self.ents = _selected(self.ctx)
        self.way = None
        if len(self.ents) < 2:
            self.ctx.message("Select two or more objects to line up")
            self.finish()
            return
        self.ctx.prompt("Line them up by", [("Left", "L"), ("Center", "C"), ("Right", "R"),
                                            ("Top", "T"), ("Middle", "M"), ("Bottom", "B")])

    def text(self, s):
        k = s.strip().upper()[:1]
        if self.way is None and k in self.WAYS:
            self.way = self.WAYS[k]
            self.picking = True
            self.ctx.prompt("Click the object to line them up with (Enter: the selection's "
                            "own %s)" % ("middle" if self.way in ("center", "middle")
                                         else "%s edge" % self.way))
            return True
        return False

    @staticmethod
    def _at(bb, way):
        """The edge or middle of a box that `way` lines up."""
        return {"left": bb[0], "right": bb[2], "center": (bb[0] + bb[2]) / 2,
                "bottom": bb[1], "top": bb[3], "middle": (bb[1] + bb[3]) / 2}[way]

    def pick(self, p):
        e = self.ctx.pick_entity(p)
        if e is None:
            self.ctx.message("Click an object (Enter: line them up with the selection's "
                             "own edge)")
            return
        self._apply(e.bbox(), keep=e.id)

    def enter(self):
        if self.selecting():
            return Command.enter(self)
        if self.way is None:
            self.finish()
            return
        boxes = [e.bbox() for e in self.ents]
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        x1 = max(b[2] for b in boxes)
        y1 = max(b[3] for b in boxes)
        self._apply((x0, y0, x1, y1))

    def _apply(self, ref, keep=None):
        target = self._at(ref, self.way)
        across = self.way in ("left", "center", "right")
        sheet = self.ctx.sheet()
        moved = 0
        with self.ctx.edit(self.title) as ed:
            for e in self.ents:
                cur = sheet.entities.get(e.id)
                if cur is None or cur.id == keep:
                    continue
                d = target - self._at(cur.bbox(), self.way)
                if abs(d) <= 1e-9:
                    continue
                ed.change(sheet, cur.moved(d, 0.0) if across else cur.moved(0.0, d))
                moved += 1
        self.ctx.message("Lined up %d object(s) by their %s" % (
            moved, self.way if self.way in ("center", "middle") else self.way + " edges"))
        self.finish()


class DistributeCmd(Command):
    """DISTRIBUTE: spread the selected objects (three or more) evenly, as drawing programs'
    Distribute does: Horizontally or Vertically, the two outermost staying where they are and
    the others moved straight across (or up and down) so the gaps between them are equal.
    With Snap on, each move is rounded to the snap spacing (pins stay on the grid, so wires
    still meet them; the gaps then differ by up to one snap step). One undoable step; wires on
    a moved symbol's pins follow."""
    name, title = "DISTRIBUTE", "Distribute objects"
    selects = True

    def begin(self):
        self.ents = _selected(self.ctx)
        if len(self.ents) < 3:
            self.ctx.message("Select three or more objects to spread out")
            self.finish()
            return
        self.ctx.prompt("Spread them out", [("Horizontally", "H"), ("Vertically", "V")])

    def text(self, s):
        k = s.strip().upper()[:1]
        if k not in ("H", "V"):
            return False
        self._apply(0 if k == "H" else 1)
        return True

    def _apply(self, axis):
        sheet = self.ctx.sheet()
        boxes = [(e, e.bbox()) for e in self.ents]
        # (by their middles; objects on top of each other, a hatch and its outline, in the
        # order they were drawn)
        boxes.sort(key=lambda t: ((t[1][axis] + t[1][axis + 2]) / 2, t[0].id))
        first, last = boxes[0][1], boxes[-1][1]
        sizes = sum(b[axis + 2] - b[axis] for _e, b in boxes)
        gap = ((last[axis + 2] - first[axis]) - sizes) / (len(boxes) - 1)
        snap = self.ctx.snap_spacing if getattr(self.ctx, "snap_on", False) else 0.0
        at = first[axis + 2] + gap
        moved = 0
        with self.ctx.edit(self.title) as ed:
            for e, b in boxes[1:-1]:
                d = at - b[axis]
                if snap > 0:
                    d = round(d / snap) * snap
                at += (b[axis + 2] - b[axis]) + gap
                cur = sheet.entities.get(e.id)
                if cur is None or abs(d) <= 1e-9:
                    continue
                ed.change(sheet, cur.moved(d, 0.0) if axis == 0 else cur.moved(0.0, d))
                moved += 1
        self.ctx.message("Spread %d object(s) out %s" % (
            len(boxes), "across" if axis == 0 else "up and down"))
        self.finish()


class FanCmd(Command):
    """FAN (Fan in/out; the owner, Dec 2 2026): a cable's conductors fanned in at one end
    (fans.py). The wires selected each end on a numbered marker at their end nearer the
    cable's point, with a line from each to that point; then the cable's name (Enter: the one
    offered, a cable waiting for its other end on another sheet, else the next free W<page>01).
    At the cable's other end, the same name: markers of the same numbers are one wire. One
    Undo step. A connector's pins can be the conductors too (0.32.1; the owner, Dec 3 2026: an
    IO-Link master's M12 ports, "a prime candidate for fan in/fan out"): a click on a pin
    while selecting picks its connector's pins (a click on a picked pin drops it); each gets a
    short wire out from the connector and its marker there, numbered by the pin."""
    name, title = "FAN", "Fan in/out"

    def start(self):
        self.ws, self.items, self.q, self.step, self.pins = [], [], None, None, []
        if self._from_selection():
            return
        self.phase = "select"
        self.ctx.prompt("Select the wires of the cable's conductors, or click a connector's "
                        "pins (Enter when done)")

    def _from_selection(self):
        ws = [e for e in _selected(self.ctx) if isinstance(e, M.Wire)]
        if not ws and not self.pins:
            return False
        self.phase = None
        self.ws = ws
        self.step = "point"
        what = ["%d wire(s)" % len(ws)] if ws else []
        what += ["%d pin(s)" % len(self.pins)] if self.pins else []
        self.ctx.prompt("%s: the cable's point, where they meet" % " and ".join(what))
        return True

    def _pin_at(self, p):
        """(insert, pin index) of the pin under p, or None."""
        r = 5.0 / max(getattr(self.ctx, "scale", 1.0), 1e-9)
        best = None
        for e in self.ctx.sheet().query_point(p, r):
            if not isinstance(e, M.Insert):
                continue
            for k, (_n, q) in enumerate(e.pin_points()):
                d = math.hypot(q[0] - p[0], q[1] - p[1])
                if d <= r and (best is None or d < best[0]):
                    best = (d, e, k)
        return best[1:] if best is not None else None

    def select_click(self, p):
        got = self._pin_at(p)
        if got is None:
            return False
        from . import fans
        e, k = got
        if (e.id, k) in self.pins:
            self.pins.remove((e.id, k))
        else:
            self.pins += [(e.id, x) for x in fans.connector(e, k) if (e.id, x) not in self.pins]
        self.ctx.message("%d pin(s) picked: Enter when done (a click on a picked pin drops it)"
                         % len(self.pins))
        return True

    def _items(self, p):
        from . import fans
        sheet = self.ctx.sheet()
        got = fans.ends(sheet, self.ws, p)
        pins = [sheet.entities[eid].pin_points()[k][1] for eid, k in self.pins
                if eid in sheet.entities and 0 <= k < len(sheet.entities[eid].pin_points())]
        u = fans.way(got, pins, p)
        return got + fans.stubs(sheet, self.pins, p, wire_layer(self.ctx), u)

    def enter(self):
        if self.selecting():
            if not self._from_selection():
                self.finish()
            return
        if self.step == "cable":
            self._apply(self.offer)
            return
        self.finish()

    def point(self, p):
        if self.step != "point":
            return
        self.items = self._items(p)
        if not self.items:
            self.ctx.message("Each selected wire has a fan in/out marker on that end already, "
                             "and each pin a wire: nothing to fan in")
            self.finish()
            return
        self.q = p
        self._ask_cable()

    def _ask_cable(self):
        from . import fans
        project, sheet = self.ctx.project, self.ctx.sheet()
        got = fans.markers(project)
        waiting = [c for c in sorted(got, key=lambda c: (len(c), c))
                   if all(len(ms) == 1 for ms in got[c].values())]
        elsewhere = [c for c in waiting if all(s is not sheet for ms in got[c].values()
                                                for s, _m in ms)]
        self.offer = elsewhere[0] if elsewhere else fans.next_cable(project, sheet)
        opts = [self.offer] + [c for c in waiting if c != self.offer][:3]
        self.step = "cable"
        self.ctx.prompt("%d conductor(s): the cable's name <%s>, or type one" % (
            len(self.items), self.offer), [(c, c) for c in opts])

    def text(self, s):
        t = s.strip().upper()
        if self.step == "cable" and t and not t.startswith("-") and not t.endswith("-"):
            self._apply(t)
            return True
        return False

    def select_marks(self):
        # (the pins picked so far: a ring round each)
        r = 4.0 / max(getattr(self.ctx, "scale", 1.0), 1e-9)
        sheet = self.ctx.sheet()
        out = []
        for eid, k in self.pins:
            e = sheet.entities.get(eid)
            pins = e.pin_points() if isinstance(e, M.Insert) else []
            if 0 <= k < len(pins):
                out.append(M.Circle(pins[k][1], r))
        return out

    def drawn(self):
        # (the middle of the conductors' ends nearer the cursor: a Midpoint snap for the
        # cable's point)
        from . import fans
        p = getattr(self.ctx, "cursor", None)
        if self.step != "point" or p is None:
            return []
        m = fans.middle(self._items(p))
        return [m] if m is not None else []

    def preview(self, p):
        from . import fans
        if self.step != "point":
            return []
        out = []
        items = self._items(p)
        ends = [x.end if isinstance(x, fans.Stub) else x[1] for x in items]
        u = fans.items_way(items, p)
        paths = fans.routes(ends, p, self.ctx.sheet().k(), u) if items else None
        for j, x in enumerate(items):
            if isinstance(x, fans.Stub):
                out.append(M.Polyline(x.path))
            out.append(M.Polyline(paths[j]) if paths is not None and len(paths[j]) > 2
                       else M.Line(ends[j], p))
        if items and u is not None:
            # (the jacket's outline and the cable's line past it)
            v = (-u[1], u[0])
            at = lambda a, b: (p[0] + u[0] * a + v[0] * b, p[1] + u[1] * a + v[1] * b)
            L, H = fans.JACKET_L, fans.JACKET_H / 2
            out.append(M.Polyline([at(0, -H), at(L, -H), at(L, H), at(0, H)], True))
            out.append(M.Line(at(L, 0), at(L + fans.TAIL, 0)))
        return out

    def _apply(self, cable):
        from . import fans
        project, sheet = self.ctx.project, self.ctx.sheet()
        host = getattr(self.ctx, "host", None)
        lib = getattr(host, "library", None)
        defn = M.project_block(project, fans.MARKER, "symbol")
        if defn is None and lib is not None:
            defn = lib.get("symbol", fans.MARKER)
        if defn is None:
            self.ctx.message("No Fan in/out marker in the library: nothing placed")
            self.finish()
            return
        fresh = lib.get("symbol", fans.MARKER) if lib is not None else None
        before = fans.markers(project).get(cable.upper(), {})
        theirs = fans.other_end(project, cable)
        with self.ctx.edit(self.title) as ed:
            jacket = fans.current_jacket(ed, project, lib.get("symbol", fans.JACKET)
                                         if lib is not None else None)
            if fans.old_marker(defn) and fresh is not None and not fans.old_marker(fresh):
                # (a project's marker from before 0.37.6, a circle that looked like a
                # terminal: its markers all show only their number from now on)
                ed.block(M.renamed_block(fresh, defn.name))
                defn = project.blocks[defn.name]
            got = fans.place(ed, project, sheet, defn, self.items, self.q, cable,
                             jacket=jacket, theirs=theirs)
        one, many = fans.unmatched(project, cable)
        said = "%d conductor(s) of %s fanned in" % (len(got), cable.upper())
        if before:
            said += "; %d matched to its other end" % len(
                [m for m in got if (m.attrs.get("COND") or "").strip() in before])
        if one:
            said += "; waiting for the other end: %s" % ", ".join(one)
        if many:
            said += "; more than two ends: %s" % ", ".join(many)
        self.ctx.message(said)
        self.ctx.set_selection(set())
        self.finish()


class TerminalsOnJunctionsCmd(Command):
    """TERMJ (Terminals on junctions; the owner, Dec 1 2026): a strip's terminals put on many
    wire junctions at once (junction_terms.py), as Insert puts one on a junction, numbered in
    order along each bus and jumpered by the strip. The junctions: those the selected wires
    branch off from, on this sheet; or (L) on sheets picked from a list, every junction on the
    wire numbers typed there. Then the strip's tag and the first number (Enter: the lowest
    free). One Undo step."""
    name, title = "TERMJ", "Terminals on junctions"

    def start(self):
        self.items, self.tag, self.step = [], None, None
        if self._from_selection():
            return
        self.phase = "select"
        self.ctx.prompt("Select the wires that branch off where terminals go (Enter when done), "
                        "or L: sheets from a list", [("Sheets from a list...", "L")])

    def _from_selection(self):
        from . import junction_terms as JT
        sheet = self.ctx.sheet()
        ws = [e for e in _selected(self.ctx) if isinstance(e, M.Wire)]
        if not ws:
            return False
        self.phase = None
        got = JT.branch_junctions(sheet, ws)
        if not got:
            self.ctx.message("None of the selected wires branches off a junction without a "
                             "terminal: select the drops (the wires leaving the bus)")
            self.finish()
            return True
        self._found([(sheet, q) for q in got])
        return True

    def _from_list(self):
        host = getattr(self.ctx, "host", None)
        ask = getattr(host, "ask_junction_sheets", None)
        got = ask(self.ctx.project, self.ctx.sheet()) if ask is not None else None
        if not got:
            return
        sheets, numbers = got
        from . import junction_terms as JT
        items = [(s, q) for s in sheets for q in JT.numbered_junctions(s, numbers)]
        if not items:
            self.ctx.message("No junction without a terminal on %s on the %d sheet(s) picked"
                             % (", ".join(numbers), len(sheets)))
            self.finish()
            return
        self.phase = None
        self._found(items)

    def _found(self, items):
        from . import junction_terms as JT, strips
        self.items = JT.ordered(self.ctx.project, items)
        tags_ = sorted({st.tag for st in strips.find(self.ctx.project, wires=False,
                                                     jumpers=False)
                        if not strips.unassigned(st)}, key=strips.natural_order)
        self.step = "tag"
        self.ctx.prompt("%d junction(s) on %d sheet(s): the strip's tag (as TB901)" % (
            len(self.items), len({s.id for s, _q in self.items})),
            [(t, t) for t in tags_[:4]])

    def _ask_start(self):
        from . import junction_terms as JT
        self.step = "start"
        free = JT.lowest_free(JT.free_numbers(self.ctx.project, self.tag))
        self.ctx.prompt("Number from <%d> (the lowest free on %s), or type a number"
                        % (free, self.tag), [(str(free), str(free))])

    def text(self, s):
        t = s.strip().upper()
        if self.selecting() and t == "L":
            self._from_list()
            return True
        if self.step == "tag" and t and not t.startswith("-") and not t.endswith("-"):
            self.tag = t
            self._ask_start()
            return True
        if self.step == "start" and t.isdigit() and int(t) >= 1:
            self._apply(int(t))
            return True
        return False

    def enter(self):
        if self.selecting():
            if not self._from_selection():
                self.finish()
            return
        if self.step == "start":
            self._apply(None)
            return
        self.finish()

    def _apply(self, start):
        from . import junction_terms as JT
        from . import holes
        project = self.ctx.project
        host = getattr(self.ctx, "host", None)
        lib = getattr(host, "library", None)
        defn = JT.terminal_block(project, lib) if lib is not None else \
            M.project_block(project, "Terminal", "symbol")
        if defn is None:
            self.ctx.message("No Terminal symbol in the library: nothing placed")
            self.finish()
            return
        with self.ctx.edit(self.title) as ed:
            got = JT.place(ed, project, defn, self.items, self.tag, start)
        nums = list(dict.fromkeys(e.attrs.get("TERM", "") for _s, e in got))
        self.ctx.message("%d terminal(s) of %s on %d junction(s) (%s, %d hole(s) each, the "
                         "source in the first), on %d sheet(s); those on one wire are "
                         "jumpered" % (len(nums), self.tag, len(got), ", ".join(nums),
                                       holes.per_terminal(defn),
                                       len({s.id for s, _e in got})))
        self.ctx.set_selection(set())
        self.finish()


class TagSideCmd(Command):
    """TAGSIDE (Tag side; the owner, Dec 2026: a terminal's tag written over the wires, "and
    there's no way to bulk change the justification either"; asked, both): the selected
    symbols' tags, and a strip terminal's number with its tag, put on one side of each symbol
    (Left, Right, Above, Below), read across and justified away from it, or back where their
    block puts them (Default); or J: their justification alone (Left, Center, Right), where
    they are. One Undo step."""
    name, title = "TAGSIDE", "Tag side"
    selects = True
    SIDES = {"L": "left", "R": "right", "A": "above", "B": "below", "D": "default"}

    def begin(self):
        self.ents = [e for e in _selected(self.ctx) if isinstance(e, M.Insert) and
                     e.defn is not None and e.defn.kind == "symbol" and e.tag_text() is not None]
        self.justify = False
        if not self.ents:
            self.ctx.message("Select symbols that show a tag")
            self.finish()
            return
        self.ctx.prompt("Tag side for %d symbol(s): Left, Right, Above, Below, Default, or J to "
                        "justify them where they are" % len(self.ents),
                        [("Left", "L"), ("Right", "R"), ("Above", "A"), ("Below", "B"),
                         ("Default", "D"), ("Justify...", "J")])

    def text(self, s):
        from . import tagside as TS
        t = s.strip().upper()[:1]
        if self.selecting() or not t:
            return False
        if self.justify:
            got = {"L": "left", "C": "center", "R": "right"}.get(t)
            if got is None:
                return False
            self._apply(lambda e: TS.tag_justified(e, got), "justified %s" % got)
            return True
        if t == "J":
            self.justify = True
            self.ctx.prompt("Justify the tags: Left, Center or Right",
                            [("Left", "L"), ("Center", "C"), ("Right", "R")])
            return True
        side = self.SIDES.get(t)
        if side is None:
            return False
        self._apply(lambda e: TS.tag_on_side(e, side), "on the %s" % side if side in
                    ("left", "right") else side if side != "default" else
                    "where their blocks put them")
        return True

    def _apply(self, change, said):
        sheet = self.ctx.sheet()
        n = 0
        with self.ctx.edit(self.title) as ed:
            for e in self.ents:
                new = change(e)
                if new is not e:
                    ed.change(sheet, new)
                    n += 1
        self.ctx.message("Tags of %d symbol(s) %s" % (n, said))
        self.finish()


class NumberFootprintsCmd(Command):
    """TERMNUM (Number terminal footprints, Panel tab: Terminals): the selected terminal block
    footprints of one strip numbered in order along their DIN rail (fpnumber.py), each then
    that terminal of the strip (TB901-1, TB901-2...), linked to the schematic terminal of its
    number when there is one; one Undo step. Asked on the command line: the strip's tag when
    none of them has one; Renumber or Skip those numbered already (Enter: Skip); the first
    number (Enter: the lowest no other footprint of the strip has)."""
    name, title = "TERMNUM", "Number terminal footprints"
    selects = True

    def begin(self):
        from . import fpnumber, strips, tags
        ents = _selected(self.ctx)
        self.ents = [e for e in ents if fpnumber.is_terminal_footprint(e)]
        self.renumber = True
        self.step = None
        if not self.ents:
            self.ctx.message("Select terminal block footprints to number (a footprint whose "
                             "block's name or category says Terminal)")
            self.finish()
            return
        if len(self.ents) < len(ents):
            self.ctx.message("%d selected object(s) aren't terminal footprints: left as they "
                             "are" % (len(ents) - len(self.ents)))
        devs = tags.devices(self.ctx.project)
        found = sorted({t for t in (fpnumber.strip_tag(e, devs) for e in self.ents) if t},
                       key=strips.natural_order)
        if len(found) > 1:
            self.ctx.message("These footprints are of %d strips (%s): select one strip's "
                             "footprints" % (len(found), ", ".join(found)))
            self.finish()
            return
        if not found:
            self.step = "tag"
            self.ctx.prompt("Strip tag for these footprints (as TB1)")
            return
        self.tag = found[0]
        self._ask_numbered()

    def _ask_numbered(self):
        done = sum(1 for e in self.ents if (e.attrs.get("TERM") or "").strip())
        if done:
            self.step = "numbered"
            self.ctx.prompt("%d of the %d footprints %s numbered already: Renumber them, or "
                            "Skip them (Enter: Skip, their numbers kept)" % (
                                done, len(self.ents), "is" if done == 1 else "are"),
                            [("Renumber", "R"), ("Skip", "S")])
            return
        self._ask_start()

    def _free(self):
        from . import fpnumber
        skip = {e.id for e in self.ents if self.renumber or
                not (e.attrs.get("TERM") or "").strip()}
        return fpnumber.lowest_free(fpnumber.taken(self.ctx.project, self.tag, skip))

    def _ask_start(self):
        if not self.renumber and all((e.attrs.get("TERM") or "").strip() for e in self.ents):
            self.ctx.message("Every footprint selected is numbered already: nothing numbered")
            self.finish()
            return
        self.step = "start"
        free = self._free()
        self.ctx.prompt("Number from: Enter for %d (the lowest free on %s), or type a number"
                        % (free, self.tag), [(str(free), str(free))])

    def text(self, s):
        t = s.strip().upper()
        if self.step == "tag" and t:
            if t.endswith("-") or t.startswith("-"):
                return False
            self.tag = t
            self._ask_numbered()
            return True
        if self.step == "numbered" and t[:1] in ("R", "S"):
            self.renumber = t[:1] == "R"
            self._ask_start()
            return True
        if self.step == "start" and t.isdigit() and int(t) >= 1:
            self._apply(int(t))
            return True
        return False

    def enter(self):
        if self.selecting():
            return Command.enter(self)
        if self.step == "numbered":
            self.renumber = False
            self._ask_start()
            return
        if self.step == "start":
            self._apply(None)
            return
        self.finish()

    def _apply(self, start):
        from . import fpnumber, panelwiring
        sheet = self.ctx.sheet()
        with self.ctx.edit(self.title) as ed:
            res = fpnumber.number(ed, self.ctx.project, sheet, self.ents, self.tag, start,
                                  self.renumber)
        self.ctx.message(fpnumber.report(res, self.tag))
        note = panelwiring.pinless_note(res.pinless)
        if note:
            self.ctx.message(note)
        self.finish()


class DeleteDotCmd(Command):
    """DELDOT: click a junction dot and it goes (the wires still join there; Undo, or a click
    on the same spot again, brings it back). Keep clicking; Enter ends. A dot goes where three
    wire ends meet, or a wire ends on another wire's middle or bend (the owner, 0.16: "I need
    to be able to delete the connection dots if needed")."""
    name, title = "DELDOT", "Delete dot"

    def begin(self):
        self.picking = True
        self.ctx.set_selection(set())
        self.ctx.prompt("Click a junction dot to delete (where one was deleted: back again; "
                        "Enter to finish)")

    def pick(self, p):
        from . import wires
        sheet = self.ctx.sheet()
        r = max(10.0 / max(self.ctx.scale, 1e-9), 0.05 * sheet.k())
        # (the nearest to the click, shown or deleted: two dots side by side are each theirs)
        near = [(G.dist(q, p), 0, q) for q in wires.junctions(sheet) if G.dist(q, p) <= r]
        near += [(G.dist(q, p), 1, q) for q in sheet.no_dots
                 if G.dist(q, p) <= r and wires._dot_at(sheet, q)]
        best = min(near) if near else None
        if best is not None and best[1] == 0:
            q = best[2]
            with self.ctx.edit(self.title) as ed:
                ed.sheet_meta(sheet, no_dots=[list(t) for t in sheet.no_dots] + [list(q)])
            self.ctx.message("Dot deleted (the wires still join there)")
        elif best is not None:
            q = best[2]
            with self.ctx.edit("Restore dot") as ed:
                ed.sheet_meta(sheet, no_dots=[list(t) for t in sheet.no_dots if tuple(t) != q])
            self.ctx.message("Dot back")
        else:
            self.ctx.message("No junction dot there")


class WireLabelCmd(Command):
    """WIRELABEL (Wire number label): click a wire where its number shows again, as many as
    you like (the owner, 0.17.2: "On long stretches of wire, I need to be able to insert wire
    labels in multiple places ... also manually. But don't freeze the wire number"). Each
    shows the wire's own number, whatever it becomes (kept as a place along the wire, not as
    text); a click on one already shown moves it there instead of laying a second over it;
    R then a click takes the nearest one off; U undoes the last."""
    name, title = "WIRELABEL", "Wire number label"

    def begin(self):
        self.picking = True
        self.removing = False
        self.done = 0
        self.ctx.set_selection(set())
        self._ask()

    def _ask(self):
        self.ctx.prompt("Click a wire where its number %s (Enter to finish)" %
                        ("label goes off" if self.removing else "shows again"),
                        [("Remove", "R"), ("Undo", "U")])

    def pick(self, p):
        sheet = self.ctx.sheet()
        w = _pick_wire(self.ctx, p)
        if w is None:
            self.ctx.message("Click a wire")
            return
        t = w.length_at(p)
        if self.removing:
            if not w.labels:
                self.ctx.message("That wire has no label placed by hand")
                return
            near = min(w.labels, key=lambda x: abs(x - t))
            new = [x for x in w.labels if x != near]
        else:
            new = self._added(sheet, w, t)
            if new is None:
                return
        with self.ctx.edit(self.title) as ed:
            ed.change(sheet, w.copy(labels=new))
        self.done += 1

    def _added(self, sheet, w, t):
        """w's labels with one at t; a label of its own already there moved to t instead, and
        None (said why) when its number already shows there (Benji, Dec 14 2026: clicked
        again, a second number was laid over the first)."""
        from . import wirenums
        q = w.at_length(t)[0]
        mine = [x for x in wirenums.number_owners(self.ctx.project, sheet) if x[2] == w.id]
        parts = {x[1] for x in mine}
        for tx, part, wid, kind, idx in wirenums.number_owners(self.ctx.project, sheet):
            if part not in parts:
                continue
            b = tx.bbox()
            g = tx.height
            if not (b[0] - g <= q[0] <= b[2] + g and b[1] - g <= q[1] <= b[3] + g):
                continue
            if kind == "placed" and wid == w.id and idx < len(w.labels):
                labs = list(w.labels)
                labs[idx] = t
                return labs
            self.ctx.message("Its number already shows there (Scoot slides it along the wire)")
            return None
        return w.labels + [t]

    def text(self, s):
        k = s.strip().upper()
        if k == "R":
            self.removing = not self.removing
            self._ask()
            return True
        if k == "U":
            if self.done:
                self.ctx.project.undo()
                self.done -= 1
            return True
        return False

    def enter(self):
        self.finish()


class SignalArrowsCmd(Command):
    """SIGARROW (Source/destination arrows, as AutoCAD Electrical's signal arrows; the owner,
    0.18: "I would like source and destination arrows for wire cross references"): click the
    end of a wire where it leaves (a Source arrow goes there), then the end where it arrives,
    on this sheet or another (go to it in the Sheets panel: the command goes on), and a
    Destination arrow goes there. They are a pair of one new name: one wire, the source's
    number on both, each showing the wire's number and the other's place (2046 / 7-A2). Goes
    on with the next pair until Enter or Esc. A cable's line carries on the same way (0.37.7):
    click the open end of the line past its jacket, then where it arrives (fans.arrive): the
    pair takes the cable's name, and no wire is numbered."""
    name, title = "SIGARROW", "Source/destination arrows"
    across_sheets = True

    def begin(self):
        self.src = None
        self.src_cable = None
        self.done = 0
        self.ctx.set_selection(set())
        self._ask()

    def _ask(self):
        if self.src is None:
            self.ctx.prompt("Click the end of the wire or cable where it leaves (the source "
                            "arrow goes there); Enter to finish")
        else:
            self.ctx.prompt("Click the end of the wire where it arrives (the destination "
                            "arrow), here or on another sheet (Sheets panel); Esc cancels")

    def _end(self, p):
        from . import wirenums
        from .wires import connects_at
        w = _pick_wire(self.ctx, p)
        if w is None:
            self.ctx.message("Click a wire near its end")
            return None
        got = wirenums.wire_end(self.ctx.sheet(), w, p)
        if connects_at(got[0], got[1], exclude=w.id):
            self.ctx.message("That end is connected to something: click the open end of a "
                             "wire (the end where it leaves or arrives)")
            return None
        return got, w

    def _cable_end(self, p):
        """(cable name, (sheet, end, direction out)) of a cable's line's open end at p, or
        None (fans.cable_end): the end itself clicked first, then a wire there (a wire's end
        beside a cable's line is that wire's), then anywhere on the cable."""
        from . import fans
        r = 6.0 / max(getattr(self.ctx, "scale", 1.0), 1e-9)
        got = fans.cable_end(self.ctx.sheet(), p, r, anywhere=False)
        if got is not None or _pick_wire(self.ctx, p) is not None:
            return got
        return fans.cable_end(self.ctx.sheet(), p, r)

    def _cable_pick(self, p):
        """A click while a cable's source end is picked: its destination there, at the open end
        of the same cable's line, or anywhere free with a short line and a jacket of its own
        (fans.arrive; the owner, Dec 13 2026: one jacket on each page the cable is on)."""
        from . import fans, wirenums
        project, sheet = self.ctx.project, self.ctx.sheet()
        cable, (s_sheet, s_q, s_d) = self.src_cable
        got = self._cable_end(p)
        if got is not None and got[0] != cable:
            self.ctx.message("That is cable %s's line: click the end of %s's line, or where %s "
                             "arrives" % (got[0], cable, cable))
            return
        if got is None and _pick_wire(self.ctx, p) is not None:
            self.ctx.message("Cable %s: click where it arrives, away from wires, or the end "
                             "of its line" % cable)
            return
        if got is not None and got[1][0] is s_sheet and got[1][1] == s_q:
            self.ctx.message("That is the end the source arrow goes on: click where %s "
                             "arrives" % cable)
            return
        lib = getattr(self.ctx.window(), "library", None)
        defs = [M.project_block(project, n, "symbol") or (
            lib.get("symbol", n) if lib is not None else None) for n in wirenums.ARROWS]
        jacket_lib = lib.get("symbol", fans.JACKET) if lib is not None else None
        if None in defs:
            self.ctx.message("The Source arrow and Destination arrow symbols aren't in the "
                             "library")
            self.finish()
            return
        layer = self.src_layer
        with self.ctx.edit(self.title) as ed:
            if got is not None:
                there = got[1]
            else:
                jacket = fans.current_jacket(ed, project, jacket_lib)
                if jacket is None:
                    self.ctx.message("No Cable jacket in the library: nothing placed")
                    return
                there = fans.arrive(ed, project, sheet, p, cable, jacket, layer)
            wirenums._arrow(ed, project, (s_sheet, s_q, s_d), defs[0], cable)
            wirenums._arrow(ed, project, there, defs[1], cable)
        self.done += 1
        self.ctx.message("Arrows %s: cable %s from %s to %s (Undo takes them back)%s" % (
            cable, cable, project.zone_text(s_sheet, *s_q) or "?",
            project.zone_text(there[0], *there[1]) or "?",
            "" if got is not None else "; Fan in/out from its jacket's point there"))
        self.src = None
        self.src_cable = None
        self._ask()

    def pick(self, p):
        from . import wirenums
        project = self.ctx.project
        if getattr(self, "src_cable", None) is not None:
            self._cable_pick(p)
            return
        if self.src is None:
            got = self._cable_end(p)
            if got is not None:
                cable, end = got
                if any(e.block == wirenums.ARROWS[0] and
                       e.attrs.get("TAG", "").strip().upper() == cable
                       for s in project.sheets for e in s.inserts()):
                    self.ctx.message("Cable %s has a source arrow already" % cable)
                    return
                line = next(e for e in end[0].query_point(end[1], 1e-6)
                            if getattr(e, "kind", "") in ("line", "polyline"))
                self.src_cable, self.src_layer = got, line.layer
                self.ctx.message("Source: cable %s. Now click where it arrives, here or on "
                                 "another sheet (Sheets panel)" % cable)
                self.ctx.prompt("Click where cable %s arrives (anywhere free, or the end of "
                                "its line), here or on another sheet; Esc cancels" % cable)
                return
        got = self._end(p)
        if got is None:
            return
        (end, w) = got
        if self.src is None:
            self.src = (end, w)
            self.ctx.message("Source: wire %s. Now the end where it arrives" % (w.num or "?"))
            self._ask()
            return
        (s_end, s_w) = self.src
        a = wirenums.group_of(project, s_end[0], s_end[0].entities.get(s_w.id, s_w))
        b = wirenums.group_of(project, end[0], w)
        if a is not None and b is not None and a[0] == b[0]:
            self.ctx.message("That is the same wire: click the end of the wire it goes on to")
            return
        lib = getattr(self.ctx.window(), "library", None)
        defs = [M.project_block(project, n, "symbol") or (
            lib.get("symbol", n) if lib is not None else None) for n in wirenums.ARROWS]
        if None in defs:
            self.ctx.message("The Source arrow and Destination arrow symbols aren't in the "
                             "library")
            self.finish()
            return
        src_sheet = s_end[0]
        num = src_sheet.entities[s_w.id].num if s_w.id in src_sheet.entities else None
        with self.ctx.edit(self.title) as ed:
            name = wirenums.cross_reference(ed, project, s_end, end, defs[0], defs[1], True)
            wirenums.match_arrow_layers(ed, project, name)
            if num and wirenums.enabled(project):
                wirenums.sync(ed, project)
                cur = src_sheet.entities[s_w.id]
                if cur.num != num:
                    # (the destination takes the source's number: numbering would give the
                    # pair the number of the sheet first in order)
                    wirenums.set_number(ed, project, src_sheet, cur, num, True)
        self.done += 1
        self.ctx.message("Arrows %s: wire %s from %s to %s (Undo takes them back)" % (
            name, num or "?", project.zone_text(src_sheet, *s_end[1]) or "?",
            project.zone_text(end[0], *end[1]) or "?"))
        self.src = None
        self._ask()

    def enter(self):
        self.finish()


class NumberSourceCmd(Command):
    """NUMSOURCE (Numbering source): click the symbol the sheet's wires start from (a
    disconnect, say): numbering on this sheet then follows the wires from it (Sheet properties:
    Along the wires; tags.wire_walk), as the owner asked, 0.18: "Can it track my bus?". One
    step; Renumber sheet or Update numbers then numbers it that way."""
    name, title = "NUMSOURCE", "Numbering source"

    def begin(self):
        self.ctx.set_selection(set())
        self.ctx.prompt("Click the symbol the wires start from (a disconnect, say)")

    def pick(self, p):
        e = self.ctx.pick_entity(p, M.Insert)
        if e is None or not e.pin_points():
            self.ctx.message("Click a symbol with pins")
            return
        # (a sheet of a project numbered along the wires follows it, as the project; else it
        # is numbered along the wires on its own, Sheet properties' "Numbering order")
        how = None if self.ctx.project.settings.get("number_order") == "wires" else "wires"
        with self.ctx.edit(self.title) as ed:
            ed.sheet_meta(self.ctx.sheet(), number_order=how, number_from=e.id)
        self.ctx.message("Numbering on this sheet follows the wires from %s: Renumber sheet or "
                         "Update numbers numbers it so" % (e.attrs.get("TAG") or e.block_name))
        self.finish()


class TrimWireCmd(Command):
    """TRIMWIRE (AutoCAD Electrical's Trim Wire): click a wire and the piece clicked goes, up
    to the nearest wire or pin on either side (to its end when there is none). No cutting
    edges to choose; only wires are trimmed."""
    name, title = "TRIMWIRE", "Trim wire"

    def begin(self):
        self.picking = True
        self.done = 0
        self.ctx.set_selection(set())
        self.ctx.prompt("Click the piece of wire to trim (Enter to finish)", [("Undo", "U")])

    def pick(self, p):
        from . import wires
        sheet = self.ctx.sheet()
        w = _pick_wire(self.ctx, p)
        if w is None:
            self.ctx.message("Click a wire")
            return
        pieces, ends = wires.trim_wire(sheet, w, p)
        with self.ctx.edit(self.title) as ed:
            ed.remove(sheet, w.id)
            for e in pieces:
                ed.add(sheet, e)
            if _cleanup_on(self.ctx):
                wires.join_at(ed, sheet, ends)
        self.done += 1

    def text(self, s):
        if s.strip().upper() == "U":
            if self.done:
                self.ctx.undo()
                self.done -= 1
            return True
        return False


def _pick_wire(ctx, p):
    """The wire under p (a wire even where a symbol's line is nearer), or None."""
    return ctx.pick_entity(p, M.Wire)


def wire_gauge(text):
    """A gauge typed for Wire size, as kept ("12", "1/0", "250 kcmil"), or None when it isn't
    one: 0000 to 40 AWG, 1/0 to 4/0, or kcmil (MCM) sizes."""
    import re
    t = " ".join(str(text or "").strip().upper().split())
    if t.endswith("AWG"):
        t = t[:-3].strip()
    m = re.fullmatch(r"(\d{2,4})\s*(KCMIL|MCM)", t)
    if m:
        return "%s kcmil" % int(m.group(1))
    m = re.fullmatch(r"([1-4])/0", t)
    if m:
        return t
    if re.fullmatch(r"\d{1,2}", t) and 0 < int(t) <= 40:
        return str(int(t))
    return None


class WireSizeCmd(Command):
    """WIRESIZE (Wire size): the selected wires, or wires clicked one by one, given a gauge
    of their own in place of their layer's (the owner, 0.18.2: "per wire, with the layer as
    default"), or back to their layer's (L). Their gauge label shows it."""
    name, title = "WIRESIZE", "Wire size"

    def begin(self):
        self.wires = [e.id for e in _selected(self.ctx) if isinstance(e, M.Wire)]
        if self.wires:
            self._ask_size()
            return
        self.picking = True
        self.ctx.set_selection(set())
        self.ctx.prompt("Click the wires to size (Enter when done)")

    def pick(self, p):
        w = _pick_wire(self.ctx, p)
        if w is None:
            self.ctx.message("Click a wire")
            return
        if w.id not in self.wires:
            self.wires.append(w.id)
            self.ctx.set_selection(set(self.wires))

    def _ask_size(self):
        self.picking = False
        sheet = self.ctx.sheet()
        ws = [sheet.entities[i] for i in self.wires if i in sheet.entities]
        own = sorted({w.awg for w in ws})
        layer = sorted({(self.ctx.project.layers.get(w.layer).awg
                         if self.ctx.project.layers.get(w.layer) else "") for w in ws})
        now = M.gauge_text(own[0]) if len(own) == 1 and own[0] else \
            ("the layer's (%s)" % (M.gauge_text(layer[0]) or "none")
             if len(own) == 1 and len(layer) == 1 else "mixed")
        self.ctx.prompt("Gauge (AWG) for %d wire(s), now %s: type it (14, 1/0, 250 kcmil), "
                        "or L for the layer's" % (len(ws), now), [("Layer's", "L")])

    def text(self, s):
        if self.picking:
            return False
        k = s.strip().upper()
        if k in ("L", "LAYER", "BYLAYER"):
            got = ""
        else:
            got = wire_gauge(s)
            if got is None:
                self.ctx.message("Not a wire gauge: type 14, 1/0 or 250 kcmil, or L for the "
                                 "layer's")
                return True
        sheet = self.ctx.sheet()
        ws = [sheet.entities[i] for i in self.wires if i in sheet.entities]
        changed = [w for w in ws if w.awg != got]
        if changed:
            with self.ctx.edit(self.title) as ed:
                for w in changed:
                    ed.change(sheet, w.copy(awg=got))
        self.ctx.message("%d wire(s): %s" % (len(ws), M.gauge_text(got) or
                                             "the layer's gauge"))
        self.ctx.set_selection(set())
        self.finish()
        return True

    def enter(self):
        if self.picking and self.wires:
            self._ask_size()
            return
        self.finish()


class WireColorLabelCmd(Command):
    """WIRECOLOR (Wire color label): the selected wires, or wires clicked one by one, write
    their insulation color in their gauge label too (12 AWG BRN), or stop (the owner, 0.18.4:
    the color "can be a toggle-able option on a per-wire basis"). On when any of them is off,
    else off."""
    name, title = "WIRECOLOR", "Wire color label"

    def begin(self):
        self.wires = [e.id for e in _selected(self.ctx) if isinstance(e, M.Wire)]
        if self.wires:
            self._apply()
            return
        self.ctx.set_selection(set())
        self.ctx.prompt("Click the wires to show or hide their color (Enter when done)")

    def pick(self, p):
        w = _pick_wire(self.ctx, p)
        if w is None:
            self.ctx.message("Click a wire")
            return
        if w.id not in self.wires:
            self.wires.append(w.id)
            self.ctx.set_selection(set(self.wires))

    def _apply(self):
        sheet = self.ctx.sheet()
        ws = [sheet.entities[i] for i in self.wires if i in sheet.entities]
        # (each as it shows now: its own choice, else the project's; turned the other way)
        dflt = bool(self.ctx.project.settings.get("wire_color_shown", False))
        on = any(not (w.show_color if w.show_color is not None else dflt) for w in ws)
        if ws:
            with self.ctx.edit(self.title) as ed:
                for w in ws:
                    if w.show_color != on:
                        ed.change(sheet, w.copy(show_color=on))
        self.ctx.message("%d wire(s): color %s in the gauge label" % (len(ws), "shown" if on
                                                                       else "not shown"))
        self.ctx.set_selection(set())
        self.finish()

    def enter(self):
        if self.wires:
            self._apply()
            return
        self.finish()


class DimUnitsCmd(Command):
    """DIMUNITS (Dimension units): the selected dimensions, or dimensions clicked one by one,
    read decimal (12.50") or fractional (1-9/16"; the owner, 0.18.4: "change dimensions to
    decimal or fractional"). D: decimal; F: fractional, to the project's precision (1/16
    unless it says otherwise); or type the precision: 1/8, 1/16, 1/32, 1/64."""
    name, title = "DIMUNITS", "Dimension units"

    def begin(self):
        self.dims = [e.id for e in _selected(self.ctx) if isinstance(e, M.Dimension)]
        if self.dims:
            self._ask()
            return
        self.picking = True
        self.ctx.set_selection(set())
        self.ctx.prompt("Click the dimensions to change (Enter when done)")

    def pick(self, p):
        e = self.ctx.pick_entity(p, M.Dimension)
        if e is None:
            self.ctx.message("Click a dimension")
            return
        if e.id not in self.dims:
            self.dims.append(e.id)
            self.ctx.set_selection(set(self.dims))

    def _ask(self):
        self.picking = False
        sheet = self.ctx.sheet()
        now = sorted({sheet.entities[i].units for i in self.dims if i in sheet.entities})
        self.ctx.prompt("Units for %d dimension(s), now %s: D decimal, F fractional, or 1/8, "
                        "1/16, 1/32, 1/64" % (len(self.dims), now[0] if len(now) == 1
                                               else "mixed"),
                        [("Decimal", "D"), ("Fractional", "F")])

    def text(self, s):
        if self.picking:
            return False
        k = s.strip().upper()
        if k in ("D", "DECIMAL"):
            got = "decimal"
        elif k in ("F", "FRACTIONAL", "FRACTION"):
            st = M.dim_units(self.ctx.project.settings.get("dim_units", "decimal"))
            got = st if st != "decimal" else "1/16"
        elif s.strip() in M.DIM_UNITS[1:]:
            got = s.strip()
        else:
            self.ctx.message("Type D (decimal), F (fractional), or 1/8, 1/16, 1/32 or 1/64")
            return True
        sheet = self.ctx.sheet()
        ds = [sheet.entities[i] for i in self.dims if i in sheet.entities]
        changed = [d for d in ds if d.units != got]
        if changed:
            with self.ctx.edit(self.title) as ed:
                for d in changed:
                    ed.change(sheet, d.copy(units=got))
        self.ctx.message("%d dimension(s): %s" % (len(ds), "decimal" if got == "decimal"
                                                   else "fractional, to %s\"" % got))
        self.ctx.set_selection(set())
        self.finish()
        return True

    def enter(self):
        if self.picking and self.dims:
            self._ask()
            return
        self.finish()


class DeleteWireCmd(Command):
    """DELWIRE (AutoCAD Electrical's Delete Wires): the selected wires go (anything else
    selected stays), or click wires one by one. Wires left meeting end to end become one."""
    name, title = "DELWIRE", "Delete wire"

    def begin(self):
        sel = [e for e in _selected(self.ctx) if isinstance(e, M.Wire)]
        if sel:
            self._delete(sel)
            self.ctx.set_selection(set())
            self.finish()
            return
        self.picking = True
        self.ctx.prompt("Click the wires to delete (Enter to finish)")

    def pick(self, p):
        w = _pick_wire(self.ctx, p)
        if w is None:
            self.ctx.message("Click a wire")
            return
        self._delete([w])

    def _delete(self, ws):
        from . import wires
        sheet = self.ctx.sheet()
        with self.ctx.edit(self.title) as ed:
            for w in ws:
                ed.remove(sheet, w.id)
            if _cleanup_on(self.ctx):
                wires.join_at(ed, sheet, wires._ends(ws))
        self.ctx.message("Deleted %d wire(s)" % len(ws))


class DeleteComponentCmd(Command):
    """DELCOMP (AutoCAD Electrical's Delete Component): the selected symbols go (anything
    else selected stays), or click them one by one, and the wire each sat on is joined back
    up through where it was. Erase (the Delete key) leaves the gap."""
    name, title = "DELCOMP", "Delete component"

    def begin(self):
        sel = [e for e in _selected(self.ctx) if isinstance(e, M.Insert)]
        if sel:
            self._delete(sel)
            self.ctx.set_selection(set())
            self.finish()
            return
        self.picking = True
        self.ctx.prompt("Click the components to delete (Enter to finish)")

    def pick(self, p):
        e = self.ctx.pick_entity(p, M.Insert)
        if e is None:
            self.ctx.message("Click a symbol")
            return
        self._delete([e])

    def _delete(self, items):
        from . import wires
        sheet = self.ctx.sheet()
        joined = 0
        with self.ctx.edit(self.title) as ed:
            for e in items:
                ed.remove(sheet, e.id)
            for e in items:
                joined += wires.heal(ed, sheet, e)
        self.ctx.message("Deleted %d component(s)%s" % (
            len(items), "; %d wire(s) joined back up" % joined if joined else ""))


class CleanWiresCmd(Command):
    """WIRECLEAN: clean up the selected wires, or every wire on the sheet: wires of no length,
    repeated or in-line points, a wire drawn over another, and wires meeting end to end (made
    one). Then says how many wire ends connect to nothing."""
    name, title = "WIRECLEAN", "Clean up wires"
    repeatable = False

    def begin(self):
        from . import wires
        sheet = self.ctx.sheet()
        sel = [e for e in _selected(self.ctx) if isinstance(e, M.Wire)]
        with self.ctx.edit(self.title) as ed:
            got = wires.cleanup(ed, sheet, sel or None)
        self.ctx.set_selection(set())
        done = ["%d %s" % (got[k], label) for k, label in (
            ("joined", "joined end to end"), ("duplicates", "drawn twice, removed"),
            ("empty", "of no length, removed"), ("tidied", "with extra points, tidied"),
            ("split", "cut at a corner another wire carries on from (its turn a tap)"))
            if got[k]]
        self.ctx.message("Clean up wires (%s): %s. %s" % (
            "selected wires" if sel else "this sheet", ", ".join(done) if done else
            "nothing to clean up",
            "%d wire end(s) connect to nothing." % got["loose"] if got["loose"]
            else "Every wire end connects to something."))
        self.finish()


class WireCrossCmd(Command):
    """WIRECROSS: a wire crossing placed by hand. Click a wire where it should jump (on a
    crossing, or anywhere else on it); G, L or N first for a gap, a loop or none (none hides a
    crossing found by itself). Erase the mark to take it away."""
    name, title = "WIRECROSS", "Wire crossing"
    NAMES = {"G": "gap", "L": "loop", "N": "none"}

    def begin(self):
        st = self.ctx.project.settings.get("wire_crossing", "plain")
        self.style = st if st in ("gap", "loop") else "loop"
        self._prompt()

    def _prompt(self):
        self.ctx.prompt("Click a wire where it should jump (%s)" % {
            "gap": "a gap", "loop": "a loop", "none": "none: hides a crossing"}[self.style],
            [("Gap", "G"), ("Loop", "L"), ("None", "N")])

    def text(self, s):
        k = self.NAMES.get(s.strip().upper())
        if k is None:
            return False
        self.style = k
        self._prompt()
        return True

    def point(self, p):
        from . import crossings
        sheet = self.ctx.sheet()
        tol = 0.1 * sheet.k()
        at = crossings.place_at(self.ctx.project, sheet, p, tol)
        if at is None:
            self.ctx.message("No wire there: click on a wire (or where two cross)")
            return
        with self.ctx.edit(self.title) as ed:
            # (one mark per spot: a new one replaces the old)
            for e in sheet.query((at[0] - 1e-3, at[1] - 1e-3, at[0] + 1e-3, at[1] + 1e-3)):
                if isinstance(e, M.WireCross) and G.dist(e.pos, at) < 1e-3:
                    ed.remove(sheet, e.id)
            ed.add(sheet, M.WireCross(at, self.style))
        self.ctx.message("Wire crossing: %s" % self.style)
        self._prompt()


# ---- layers, quickly (AutoCAD's LAYOFF, LAYISO, LAYON, LAYLCK, LAYULK) --------------------------
def set_layers(ctx, name, changes):
    """One undoable step: {layer name: {"visible": ..., "locked": ...}}. Returns how many
    changed."""
    p = ctx.project
    n = 0
    with ctx.edit(name) as ed:
        for lname, ch in changes.items():
            lay = p.layers.get(lname)
            if lay is None:
                continue
            before = lay.to_dict()
            after = dict(before, **ch)
            if after != before:
                ed.layer(lname, before, after)
                n += 1
    return n


class _LayerPickCmd(Command):
    """Acts on the layers of the selected objects, or of an object clicked."""
    verb = ""

    def begin(self):
        sel = _selected(self.ctx)
        if sel:
            self.act({e.layer for e in sel})
            self.ctx.set_selection(set())
            self.finish()
            return
        self.picking = True
        self.ctx.prompt("Select an object on the layer to %s" % self.verb)

    def pick(self, p):
        e = self.ctx.pick_entity(p)
        if e is None:
            self.ctx.message("Nothing there: click an object")
            return
        self.act({e.layer})
        self.finish()


class LayerOffCmd(_LayerPickCmd):
    """LAYOFF: hide the layer of an object (clicked, or selected)."""
    name, title, verb = "LAYOFF", "Hide layer", "hide"

    def act(self, names):
        n = set_layers(self.ctx, self.title, {k: {"visible": False} for k in names})
        self.ctx.message("Hidden: %s (Show all layers brings it back)" % ", ".join(sorted(names))
                         if n else "Already hidden")


class LayerIsoCmd(_LayerPickCmd):
    """LAYISO: show only the layer of an object (clicked, or the selected objects' layers)."""
    name, title, verb = "LAYISO", "Show only this layer", "show alone"

    def act(self, names):
        ch = {k: {"visible": k in names} for k in self.ctx.project.layers}
        set_layers(self.ctx, self.title, ch)
        self.ctx.message("Showing only: %s (Show all layers brings the others back)"
                         % ", ".join(sorted(names)))


class LayerLockCmd(_LayerPickCmd):
    """LAYLCK: lock the layer of an object (clicked, or selected)."""
    name, title, verb = "LAYLCK", "Lock layer", "lock"

    def act(self, names):
        set_layers(self.ctx, self.title, {k: {"locked": True} for k in names})
        self.ctx.message("Locked: %s (Unlock all layers frees it)" % ", ".join(sorted(names)))


class LayerOnCmd(Command):
    """LAYON: show every layer."""
    name, title = "LAYON", "Show all layers"
    repeatable = False

    def begin(self):
        n = set_layers(self.ctx, self.title, {k: {"visible": True}
                                              for k in self.ctx.project.layers})
        self.ctx.message("All layers shown" if n else "Every layer was already shown")
        self.finish()


class AddPinCmd(Command):
    """ADDPIN (Add pin, in a block's tab): click where a pin goes, then its name (Enter takes
    the one offered: one more than the highest number); again for the next, Enter or Esc
    ends. A pin is a text on BLOCK PINS: its insertion point is where a wire attaches."""
    name, title = "ADDPIN", "Add pin"

    def begin(self):
        from . import block_editor as BE
        self.BE = BE
        self.sess = getattr(self.ctx, "block_session", None)
        if self.sess is None:
            self.ctx.message("Add pin works in a block's tab (Edit block... opens one)")
            self.finish()
            return
        self._ask_point()

    def _offered(self):
        return self.BE.next_pin_name(self.BE.pin_names(self.ctx.project, self.sess))

    def _ask_point(self):
        self.step, self.at = "pos", None
        self.ctx.prompt("Pin location (pin %s; Enter or Esc ends)" % self._offered())

    def point(self, p):
        if self.step != "pos":
            return
        self.at = self.base = self.last = p
        self.step = "name"
        self.ctx.prompt("Pin name <%s>" % self._offered(), typing=True)

    def wants_raw_text(self):
        return self.step == "name"

    def text(self, s):
        if self.step != "name":
            return False
        name = s.strip() or self._offered()
        if name in self.BE.pin_names(self.ctx.project, self.sess):
            self.ctx.message("There's already a pin %s: type another name" % name)
            self.ctx.prompt("Pin name <%s>" % self._offered(), typing=True)
            return True
        with self.ctx.edit("Add pin") as ed:
            ed.add(self.ctx.sheet(), self.BE.pin_marker(self.sess, self.at, name))
        self.ctx.message("Pin %s added" % name)
        self._ask_point()
        return True

    def enter(self):
        if self.step == "name":
            self.text("")
        else:
            self.finish()

    def preview(self, p):
        if self.step == "pos":
            return [self.BE.pin_marker(self.sess, p, self._offered())]
        return [self.BE.pin_marker(self.sess, self.at, self._offered())]


class AddAttrCmd(Command):
    """ADDATTR (Add attribute, in a block's tab; AutoCAD's ATTDEF): an attribute's name (HP,
    VOLTS, FLA...), then click where its value shows on the symbol, or S to put it under the
    block's ratings, in their stack; again for the next, Enter or Esc ends. An attribute is a
    text on BLOCK ATTRIBUTES; each copy of the block gets its own value in Properties... (the
    owner, Nov 2026: "there is no way to add additional ones when creating or editing a
    block")."""
    name, title = "ADDATTR", "Add attribute"

    def begin(self):
        from . import block_editor as BE
        self.BE = BE
        self.sess = getattr(self.ctx, "block_session", None)
        if self.sess is None:
            self.ctx.message("Add attribute works in a block's tab (Edit block... opens one)")
            self.finish()
            return
        self._ask_name()

    def _ask_name(self):
        self.step, self.attr = "name", None
        self.ctx.prompt("Attribute name (HP, VOLTS, FLA...; Enter or Esc ends)", typing=True)

    def wants_raw_text(self):
        return self.step == "name"

    def _stack(self):
        return self.BE.stack_end(self.ctx.project, self.sess)

    def text(self, s):
        if self.step == "name":
            name = s.strip().upper()
            if not name:
                self.finish()
                return True
            why = self.BE.attr_problem(self.ctx.project, self.sess, name)
            if why:
                self.ctx.message(why)
                self._ask_name()
                return True
            self.attr = name
            self.step = "pos"
            self.ctx.prompt("Where %s shows%s" % (
                name, " [Stack: under the ratings]" if self._stack() else ""))
            return True
        if self.step == "pos" and s.strip().upper() in ("S", "STACK"):
            got = self._stack()
            if got is None:
                self.ctx.message("This block has no ratings to stack it under: click where it "
                                 "shows")
                return True
            self._add(got[0], got[1], got[2])
            return True
        return False

    def point(self, p):
        if self.step == "pos":
            self._add(p)

    def _add(self, at, align="center", height=None):
        h = height if height is not None else self.BE.ATTR_HEIGHT
        with self.ctx.edit("Add attribute") as ed:
            ed.add(self.ctx.sheet(), self.BE.attr_marker(self.sess, at, self.attr, align, h))
        self.ctx.message("Attribute %s added: give it a value in a copy's Properties..."
                         % self.attr)
        self._ask_name()

    def enter(self):
        self.finish()

    def preview(self, p):
        if self.step == "pos":
            return [self.BE.attr_marker(self.sess, p, self.attr)]
        return []


class LayerUnlockAllCmd(Command):
    """LAYULK: unlock every layer."""
    name, title = "LAYULK", "Unlock all layers"
    repeatable = False

    def begin(self):
        n = set_layers(self.ctx, self.title, {k: {"locked": False}
                                              for k in self.ctx.project.layers})
        self.ctx.message("All layers unlocked" if n else "No layer was locked")
        self.finish()


class DetailCmd(Command):
    """DETAIL (Detail view, 0.33; the owner, Dec 4 2026: a blowup of a part of a panel that
    follows whatever its parent does): the window round the part to show, a rectangle (two
    corners) or a circle (C: its middle, then its radius); the detail's scale (Enter: twice
    the sheet's); then where the detail goes, on this sheet or another (go to it in the
    Sheets panel: the command goes on). A callout goes round the window, its bubble lettered
    and naming the detail's page; the detail shows the window as the sheet is now
    (details.py)."""
    name, title = "DETAIL", "Detail view"
    across_sheets = True

    def begin(self):
        self.shape = "rect"
        self.first = None
        self.box = None
        self.src = None
        self.ratio = None
        self.ctx.set_selection(set())
        if self.ctx.sheet() not in self.ctx.project.sheets:
            self.ctx.message("A detail view shows a part of one of the project's sheets, not "
                             "of the title block")
            self.finish()
            return
        self._ask()

    def _ask(self):
        if self.box is None and self.first is None:
            if self.shape == "rect":
                self.ctx.prompt("Specify first corner of the detail's window",
                                [("Circle", "C")])
            else:
                self.ctx.prompt("Specify center of the detail's window",
                                [("Rectangle", "R")])
        elif self.box is None:
            self.ctx.prompt("Specify opposite corner" if self.shape == "rect" else
                            "Specify radius (point or number)")
        elif self.ratio is None:
            self.ctx.prompt("Scale of the detail, as 2:1, 1:4 or 3x the sheet's <%s>" %
                            details.ratio(self._default()), typing=True)
        else:
            # (a scale typed now changes it, as often as wanted, before the click: the owner,
            # Dec 5 2026, "a way of customizing it even after I've already selected the scale")
            self.ctx.prompt("Click where the detail goes, here or on another sheet (Sheets "
                            "panel), or type a new scale <%s>; Esc cancels"
                            % details.ratio(self.ratio), typing=True)

    def _default(self):
        return 2.0 * self.src.scale

    def _window(self, p):
        if self.shape == "circle":
            r = G.dist(self.first, p)
            return (self.first[0] - r, self.first[1] - r, self.first[0] + r,
                    self.first[1] + r) if r > 1e-9 else None
        if abs(p[0] - self.first[0]) < 1e-9 or abs(p[1] - self.first[1]) < 1e-9:
            return None
        return (self.first[0], self.first[1], p[0], p[1])

    def _set_window(self, box):
        if box is None:
            self.ctx.message("A detail's window needs width and height" if self.shape == "rect"
                             else "A detail's window needs a radius")
            return
        self.box = M.Callout(self.shape, box).box
        self.src = self.ctx.sheet()
        self.base = None
        self._ask()

    def point(self, p):
        if self.box is None:
            if self.first is None:
                self.first = self.base = self.last = p
                self._ask()
                return
            self._set_window(self._window(p))
            return
        if self.ratio is None:
            self.ratio = self._default()
        self._place(p)

    def number(self, v):
        if self.box is None and self.first is not None and self.shape == "circle":
            r = abs(float(v))
            self._set_window((self.first[0] - r, self.first[1] - r, self.first[0] + r,
                              self.first[1] + r) if r > 1e-9 else None)
            return True
        if self.box is not None:
            return self.text(str(v))
        return False

    def text(self, s):
        k = s.strip().upper()
        if self.box is None and self.first is None and k in ("C", "R", "CIRCLE", "RECTANGLE"):
            self.shape = "circle" if k.startswith("C") else "rect"
            self._ask()
            return True
        if self.box is None and self.first is not None and self.shape == "rect":
            q = size_typed(self, s)
            if q is not None:
                self.point(q)
                return True
            return False
        if self.box is not None and s.strip():
            v = details.parse_ratio(s, self.src.scale)
            if v is None and self.ratio is not None:
                from . import osnap
                if (parse_point(s, self.last) is not None or
                        s.strip().upper() in osnap.TYPED):
                    return False    # (its place typed, or a snap for it)
            if v is None:
                self.ctx.message("Type a scale such as 2:1, 1:4, 0.5 or 3x (three times the "
                                 "sheet's)")
                return True
            self.ratio = v
            self._ask()
            return True
        return False

    def enter(self):
        if self.box is not None and self.ratio is None:
            self.ratio = self._default()
            self._ask()
            return
        self.finish()

    def _detail(self, p):
        sheet = self.ctx.sheet()
        h = float(self.ctx.project.settings.get("tag_height", 0.1)) * sheet.text_k()
        return M.Detail(self.shape, self.box, p, self.ratio / sheet.scale, height=h)

    def _place(self, p):
        project = self.ctx.project
        here = self.ctx.sheet()
        src = self.src
        if project.sheet_by_id(src.id) is not src:
            self.ctx.message("The window's sheet is gone")
            self.finish()
            return
        if here not in project.sheets:
            self.ctx.message("A detail view goes on one of the project's sheets, not on the "
                             "title block")
            return
        det = self._detail(p)
        h = float(project.settings.get("tag_height", 0.1)) * src.text_k()
        with self.ctx.edit(self.title) as ed:
            link = details.new_link(project)
            lt = details.free_letter(project)
            c = ed.add(src, M.Callout(self.shape, self.box, lt, link, height=h))
            d = ed.add(here, det.copy(link=link, letter=lt, src=src.id))
        c, d = src.entities.get(c.id), here.entities.get(d.id)
        if c is not None and d is not None:
            self.ctx.message("Detail %s: %s, its callout on sheet %s (double-click either "
                             "to go to the other)" % (d.letter, d.sub or d.title,
                                                      project.sheet_number(src)))
        self.finish()

    def preview(self, p):
        if self.box is None:
            if self.first is None:
                return []
            box = self._window(p)
            if box is None:
                return []
            return [M.Callout(self.shape, box).parts()[0]] + (
                [M.Line(self.first, p)] if self.shape == "circle" else [])
        if self.ratio is None:
            return []
        return [self._detail(p)]


COMMANDS = {
    "LINE": (LineCmd, ["L"]),
    "PLINE": (PolylineCmd, ["PL"]),
    "RECTANG": (RectangleCmd, ["REC", "RECTANGLE"]),
    "CIRCLE": (CircleCmd, ["C"]),
    "ARC": (ArcCmd, ["A"]),
    "TEXT": (TextCmd, ["T", "DT", "DTEXT"]),
    "MOVE": (MoveCmd, ["M"]),
    "COPY": (CopyCmd, ["CO", "CP"]),
    "ROTATE": (RotateCmd, ["RO"]),
    "SCALE": (ScaleCmd, ["SC"]),
    "MIRROR": (MirrorCmd, ["MI"]),
    "ERASE": (EraseCmd, ["E"]),
    "TRIM": (TrimCmd, ["TR"]),
    "ZOOM": (ZoomCmd, ["Z"]),
    "BLOCK": (MakeBlockCmd, ["B"]),
    "WIRE": (WireCmd, ["W"]),
    "BUS": (BusCmd, ["BU"]),
    "EXPLODE": (ExplodeCmd, ["X"]),
    "JOIN": (JoinCmd, ["J"]),
    "GROUP": (GroupCmd, ["G"]),
    "UNGROUP": (UngroupCmd, ["UG"]),
    "SIMPLIFY": (SimplifyCmd, ["SIMP"]),
    "DIMLINEAR": (DimLinearCmd, ["DLI", "DIM"]),
    "HATCH": (HatchCmd, ["H", "BHATCH", "BH", "FILL"]),
    "MTEXT": (MTextCmd, ["MT", "T2", "NOTE"]),
    "USETITLEBLOCK": (UseTitleBlockCmd, ["USETB", "TBUSE"]),
    "LEADER": (LeaderCmd, ["LE", "LEAD", "MLEADER", "MLD", "QLEADER", "BALLOON"]),
    "LEADERADD": (LeaderAddCmd, ["MLEADERADD", "ADDLEADER", "AIMLEADEREDITADD"]),
    "LEADERREMOVE": (LeaderRemoveCmd, ["MLEADERREMOVE", "REMOVELEADER", "AIMLEADEREDITREMOVE"]),
    "DASHBOX": (DashBoxCmd, ["DB", "DBOX", "BOX"]),
    "DETAIL": (DetailCmd, ["DV", "DETAILVIEW"]),
    "DASHPOLY": (DashPolygonCmd, ["DPOLY", "DP", "DASHPOLYGON"]),
    "LADDER": (LadderCmd, ["LAD", "LADR"]),
    "ARRAY": (ArrayCmd, ["AR", "ARRAYRECT", "ARRAYPOLAR"]),
    "ARRAYEDIT": (ArrayEditCmd, ["AE"]),
    "OFFSET": (OffsetCmd, ["O"]),
    "NUMBER": (NumberCmd, ["NUM", "TCOUNT"]),
    "DIMALIGNED": (DimAlignedCmd, ["DAL"]),
    "DINRAIL": (RailCmd, ["RAIL", "DR"]),
    "JUMPER": (JumperCmd, ["JMP"]),
    "DUCT": (DuctCmd, ["WIREWAY", "WD", "PANDUIT"]),     # (what people call it)
    "SCOOT": (ScootCmd, ["AESCOOT"]),
    "ADDPIN": (AddPinCmd, ["PIN", "AP"]),
    "ADDATTR": (AddAttrCmd, ["ATTDEF", "ATT", "AA"]),
    "AEALIGN": (AlignDevicesCmd, ["ALIGNDEV"]),
    "DISTRIBUTE": (DistributeCmd, ["DIST"]),
    "DELDOT": (DeleteDotCmd, ["DD"]),
    "ALIGNOBJ": (AlignObjectsCmd, ["ALO"]),
    "TERMNUM": (NumberFootprintsCmd, ["NTF"]),
    "TAGSIDE": (TagSideCmd, ["TSD"]),
    "TERMJ": (TerminalsOnJunctionsCmd, ["TJ"]),
    "FAN": (FanCmd, ["FANINOUT", "FIO"]),
    "CABLEMARK": (CableMarkCmd, ["CMARK"]),
    "LAYOFF": (LayerOffCmd, []),
    "LAYISO": (LayerIsoCmd, []),
    "LAYON": (LayerOnCmd, []),
    "LAYLCK": (LayerLockCmd, []),
    "LAYULK": (LayerUnlockAllCmd, []),
    "WIRECROSS": (WireCrossCmd, ["WX"]),
    "TRIMWIRE": (TrimWireCmd, ["AETRIM", "TW"]),
    "WIRELABEL": (WireLabelCmd, ["WL", "WNL"]),
    "WIRESIZE": (WireSizeCmd, ["WSZ"]),
    "DIMUNITS": (DimUnitsCmd, ["DU"]),
    "WIRECOLOR": (WireColorLabelCmd, ["WCL"]),
    "STRETCH": (StretchCmd, ["S"]),
    "NUMSOURCE": (NumberSourceCmd, ["NSRC"]),
    "SIGARROW": (SignalArrowsCmd, ["SDA", "SOURCEARROW", "XARROW"]),
    "DELWIRE": (DeleteWireCmd, ["DW"]),
    "WIRECLEAN": (CleanWiresCmd, ["CLEANWIRES"]),
    "DELCOMP": (DeleteComponentCmd, ["AEERASECOMP"]),
    "SAVECIRCUIT": (SaveCircuitCmd, ["CIRCSAVE", "AECIRCSAVE"]),
    "MAKEUDT": (MakeUdtCmd, ["UDTMAKE"]),
}

# commands the command line runs that aren't drawing commands (the window handles them)
OTHER = {"U": "undo", "UNDO": "undo", "REDO": "redo", "QSAVE": "save", "SAVE": "save",
         "OPEN": "open", "NEW": "new", "QUIT": "quit", "EXIT": "quit",
         "INSERTCIRCUIT": "insert_circuit", "CIRCUIT": "insert_circuit",
         "AECIRCUIT": "insert_circuit", "INSERTUDT": "insert_udt", "UDT": "insert_udt",
         "UDTPROPS": "udt_props", "UPDATEUDT": "update_udt", "DETACHUDT": "detach_udt"}


def lookup(text):
    """The command class for a typed name or alias, or None."""
    t = (text or "").strip().upper()
    for name, (cls, aliases) in COMMANDS.items():
        if t == name or t in aliases:
            return cls
    return None
