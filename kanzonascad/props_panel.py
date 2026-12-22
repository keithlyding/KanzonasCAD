"""The Properties panel (Ctrl+1; the owner, Nov 2026: "Can text properties be in the block panel,
so I don't have to right click it each time?", and asked what it shows: "Everything of the
selection"), as AutoCAD's Properties palette: docked at the right (or the left, the bottom, or
floating, put back where it was left), it shows what is selected, grouped (General: its kind,
layer, color, position and rotation; then a symbol's or footprint's tag, description,
attributes and text lines, a wire's number, gauge and color label, a text's wording and
height, a line's length and angle...), and a change made in it applies at once, as one step
of Undo.

- Several selected: a field they all have shows their one value, or *varies*; set, it is set
  on all of them in one step. Objects of different kinds show General only.
- Edits apply on Enter or when the field loses focus (number boxes then too, never at every
  key); ticks and lists at once. A placed block's fields go through the attributes window's
  own code (MainWindow.attribute_changes), a wire's number through the Wire number window's
  (MainWindow.apply_wire_number), so the two always do the same.
- It follows the selection as Trace does: a click only starts a short timer, and the panel is
  filled once the selection has settled, from what is selected only (never a walk of the
  sheet); nothing at all while it is closed. The owner's rule for Trace holds for it too:
  "make sure that the loading ... doesn't prevent any interaction with the sheet itself".
- It refreshes after Undo, Redo and changes made anywhere else.

A mixin of MainWindow (main_window.py), as trace_panel.py is; the fields are worked out here
(fields_for), a field's widget named "prop_" + its key, so tests and the battery find it."""

import math

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDockWidget, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QScrollArea,
                               QVBoxLayout, QWidget)

from . import cablemarks, fans, panelwiring
from .fit_label import FitLabel
from . import model as M
from .inchbox import InchBox

NAME = "Properties"
VARIES = "*varies*"
HINT = "Select something on the drawing to see its properties here"
FOLLOW_MS = 40              # the panel filled this long after the last selection change
REFRESH_MS = 120            # ...and this long after the last change to the project
NA = object()               # (a field an object doesn't have)
OTHER = "__other__"         # (the color list's Other...)
COLORS = (("ByLayer", M.BYLAYER), ("White/black", M.ADAPTIVE), ("Red", "#ff0000"),
          ("Yellow", "#ffff00"), ("Green", "#00ff00"), ("Cyan", "#00ffff"),
          ("Blue", "#0000ff"), ("Magenta", "#ff00ff"))
COLOR_LABELS = (("As the project", None), ("Shown", True), ("Off", False))
GAUGE_LABELS = (("As its layer", None), ("Shown", True), ("Off", False))
# where a wire's number shows (Wire.num_spot)
NUM_SPOTS = (("As the sheet", None), ("Above the wire", "above"), ("In line", "inline"))
# how a terminal numbers the wires leaving it (Insert.wire_nums; the owner, Dec 11 2026)
TERMINAL_NUMS = (("As the project", ""), ("Off the feeding wire (2011-1, -2...)", "count"),
                 ("The feeding wire's and the terminal's (2011-11)", "suffix"),
                 ("Numbers of their own", "own"))
BY_DEVICE = (("As its layer", None), ("Yes", True), ("No", False))
KIND_NAMES = {"symbol": "Symbol", "footprint": "Footprint", "block": "Block", "wire": "Wire",
              "text": "Text", "mtext": "Multiline text", "line": "Line", "circle": "Circle",
              "arc": "Arc", "polyline": "Polyline", "dimension": "Dimension",
              "hatch": "Hatch", "leader": "Leader", "dashbox": "Dashed box",
              "dashpoly": "Dashed polygon", "callout": "Detail callout",
              "detail": "Detail view",
              "ladder": "Ladder", "rail": "DIN rail", "duct": "Wire duct", "jumper": "Jumper",
              "cablemark": "Cable mark", "picture": "Picture", "wirecross": "Wire crossing"}


# what a text, tag or label does when its sheet's scale changes (0.38.1: M.own_rule)
KEEP_CHOICES = (("Automatic", "auto"), ("Keeps its printed size", "print"),
                ("Keeps its size in the drawing", "drawing"))
KEEP_TIP = ("What its text does when the sheet's scale changes. Automatic: as its block says "
            "(Block properties), else as its sheet says (Sheet properties, else Project "
            "properties); text that came with a DXF or DWG keeps its size in the drawing. "
            "Keeps its printed size: it grows or shrinks in the drawing so it prints the same "
            "size. Keeps its size in the drawing: it prints bigger or smaller with the drawing")


class Field:
    """One property: its key (the widget's name is "prop_" + key), label, widget kind ("text",
    "size": a paper size or blank, "number", "check", "choice", "info"), how it reads an
    object (get: its value, or NA when it hasn't one) and how it is set (put(ed, s, cur, value),
    inside the panel's one step; or alone(cur, value), a step of its own: a wire's number, or
    a source arrow's name renumbering its wire, with it selected alone: one that also has a
    put returns False when it leaves the value to put); refuse(ents, value): why the value
    can't be set on these objects together, or None, asked before any is changed; order(ents,
    value): the objects in the order put sets them, when it matters."""

    def __init__(self, key, label, kind, get, put=None, alone=None, choices=(), lo=-1e9,
                 hi=1e9, step=0.125, decimals=4, suffix="", tip="", blank="", row=None,
                 single=False, refuse=None, order=None):
        self.key, self.label, self.kind = key, label, kind
        self.get, self.put, self.alone, self.refuse = get, put, alone, refuse
        self.order = order
        self.choices = tuple(choices)
        self.lo, self.hi, self.step, self.decimals = lo, hi, step, decimals
        self.suffix, self.tip, self.blank = suffix, tip, blank
        self.row = row              # (fields of one row: a text line's Shown, size, angle...)
        self.single = single        # (only set with one object selected: shown, not set, else)

    def editable(self, n):
        return (self.put is not None or self.alone is not None) and not (self.single and n > 1)


def kind_of(e):
    """An object's kind for the panel: symbol, footprint, wire, text, line..."""
    if isinstance(e, M.Insert):
        if e.defn is None:
            return "block"
        return "footprint" if e.defn.kind == "footprint" else "symbol"
    return e.kind


def kind_name(e):
    k = kind_of(e)
    return KIND_NAMES.get(k, k.capitalize())


def common(values):
    """(value, varies) of a field over the selection: their one value, or (None, True)."""
    first = values[0]
    for x in values[1:]:
        if x != first:
            return None, True
    return first, False


# ---- the fields ------------------------------------------------------------------------------
def _position(e):
    if isinstance(e, (M.Insert, M.Text, M.MText)):
        return e.pos
    if isinstance(e, M.Circle):
        return e.center
    return None


def _angle(e):
    return e.angle if isinstance(e, (M.Insert, M.Text, M.MText)) else NA


POS_DECIMALS = 4        # (Position X and Y as the panel shows them)


def _moved_to(cur, axis, value):
    """cur moved so its position along axis shows as value: by what was changed from what the
    panel showed, so the part of the position finer than it shows is kept (a circuit copied by
    an odd base point sits off the grid, its wires with it: a coil typed 0.5 over, from the
    68.7582 shown to 69.2582, went to exactly that, 0.000008" beside the wire it was put on;
    the long battery, 0.30, seed 5223)."""
    d = value - round(_position(cur)[axis], POS_DECIMALS)
    return cur.moved(d, 0.0) if axis == 0 else cur.moved(0.0, d)


def general_fields(project):
    from . import wirelayers
    layers = [(n, n) for n in wirelayers.names(project)]

    def put_layer(ed, s, cur, value):
        if cur.layer != value:
            ed.change(s, cur.copy(layer=value))

    def put_color(ed, s, cur, value):
        if cur.color != value:
            ed.change(s, cur.copy(color=value))

    def pos_get(axis):
        return lambda e: (_position(e)[axis] if _position(e) is not None else NA)

    def pos_put(axis):
        def put(ed, s, cur, value):
            if abs(round(_position(cur)[axis], POS_DECIMALS) - value) > 1e-12:
                ed.change(s, _moved_to(cur, axis, value))
        return put

    def put_angle(ed, s, cur, value):
        d = (value - cur.angle + 180.0) % 360.0 - 180.0
        if abs(d) > 1e-9:
            ed.change(s, cur.rotated(_position(cur), d))

    def type_get(e):
        if not M.can_dash(e):
            return NA
        if e.dash is None:
            return "bylayer"
        return "dashed" if e.dash else "continuous"

    def put_type(ed, s, cur, value):
        if value == type_get(cur):
            return
        # (dashes 1/16" long on paper, at the sheet's scale; one brought in with a DXF or DWG
        # keeps the drawing's)
        k = 1.0 if cur.fixed else (s.k() or 1.0)
        ed.change(s, cur.copy(dash={"bylayer": None, "continuous": 0.0}.get(
            value, M.DASH_PAPER * k)))

    def keep_get(e):
        if not M.has_text(e):
            return NA
        return {None: "auto", True: "print", False: "drawing"}[e.keep]

    def keep_put(ed, s, cur, value):
        want = {"auto": None, "print": True, "drawing": False}[value]
        if cur.keep is not want:
            ed.change(s, cur.copy(keep=want))

    return [
        Field("kind", "Kind", "info", kind_name),
        Field("layer", "Layer", "choice", lambda e: e.layer, put_layer, choices=layers,
              tip="The layer it is on (its color, if ByLayer, and whether it shows)"),
        Field("color", "Color", "choice", lambda e: e.color, put_color, choices=COLORS,
              tip="ByLayer: its layer's color; or a color of its own (Other...: any)"),
        Field("linetype", "Line type", "choice", type_get, put_type,
              choices=(("ByLayer", "bylayer"), ("Continuous", "continuous"),
                       ("Dashed", "dashed")),
              tip="ByLayer: its layer's line type (Layers); or its own: drawn whole, or "
                  "dashed (1/16 inch dashes and gaps on paper, as a symbol's link between "
                  "poles). A wire, line, polyline, arc or circle, in a drawing or a block"),
        Field("keep", "When the scale changes", "choice", keep_get, keep_put,
              choices=KEEP_CHOICES, tip=KEEP_TIP),
        Field("x", "Position X", "number", pos_get(0), pos_put(0), suffix=" in",
              decimals=POS_DECIMALS,
              tip="Where it is on the sheet, in drawing inches (its insertion point)"),
        Field("y", "Position Y", "number", pos_get(1), pos_put(1), suffix=" in",
              decimals=POS_DECIMALS),
        Field("rotation", "Rotation", "number", _angle, put_angle, lo=0.0, hi=359.99,
              step=90.0, decimals=2, suffix=" deg",
              tip="Its angle on the sheet; turned about its insertion point"),
    ]


def _attr_put(win, project, k):
    """A put changing one attribute of a placed block through the attributes window's code
    (Location left blank: none of its own, its sheet's)."""
    from . import tags, wirenums

    def put(ed, s, cur, value):
        attrs = dict(cur.attrs)
        value = (value or "").strip()
        if k == "CABLE" and value and fans.is_marker(cur):
            j = fans.jacket_of(s, cur)
            if j is not None:
                # (a marker in a jacket carries the jacket's cable, fans.sync_marker_cables:
                # its Cable typed renames the jacket's, which renames the cable's markers,
                # other jackets and arrows with it, fans.sync_cable_names)
                if (j.attrs.get("CABLE") or "").strip().upper() != value.upper():
                    ed.change(s, j.copy(attrs=dict(j.attrs, CABLE=value.upper())))
                return
        if k == "TAG" and M.caps_tagged(cur):
            value = value.upper()           # (tags are always in capitals)
        attrs[k] = value
        if k == "LOC" and not value:
            attrs.pop(k)
        if k == "TAG" and tags.is_device(cur) and attrs.get("TAG") != cur.attrs.get("TAG"):
            attrs["TAG_LOCK"] = "1"         # (a tag typed is meant: as in the window)
        shown = {}
        par = tags.parent_of(project, cur) if tags.is_footprint(cur) else None
        if par is not None and k in tags.linked_keys(par[1]):
            shown["device"] = {k: value}    # (a linked footprint's rating is its device's)
        if k == "TAG" and wirenums.renumbers(project, s, cur, value) is not None:
            # (a source arrow's name renumbers its wire, a step of its own: tag_alone, with
            # it selected alone)
            raise ValueError("a source arrow's name is its wire's number: select it alone to "
                             "renumber the wire")
        apply_changes(ed, win.attribute_changes(project, s, cur, attrs, shown))
        if k in ("TERM", "TAG"):
            win.say_pinless_terminal(cur, attrs)    # (a pinless terminal footprint: said)
        if k == "TAG" and cur.defn is not None and cur.defn.wiring == "link" and \
                value.upper() != (cur.attrs.get("TAG") or "").strip().upper():
            # (a name numbering would put back: refused, the step undone, with the reason;
            # never put back silently, the battery, 0.26, seed 202611263)
            why = wirenums.name_refused(ed, project, s, cur.id, value)
            if why:
                raise wirenums.NameRefused(why)
    return put


def _shown_put(win, project, n):
    def put(ed, s, cur, value):
        hidden = set(cur.hidden)
        (hidden.discard if value else hidden.add)(n)
        apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                {"hidden": frozenset(hidden)}))
    return put


def _angle_put(win, project, n, label=False):
    def put(ed, s, cur, value):
        name = "@" + n if label else n
        if abs((value - cur.attr_angle(name) + 180.0) % 360.0 - 180.0) <= 1e-9:
            return
        shown = {"label_angles" if label else "angles": {name: value}}
        apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                shown))
    return put


def _terminal_tag_put(win, project):
    """The Tag put for a schematic terminal: the strip it is on (the owner, Dec 11 2026, several
    terminals selected: "Why isn't tag name on here? I need to mass change the TB"). A strip's
    tag typed moves it to that strip, linked to its Terminal strip symbol when there is one,
    keeping its number unless the strip has it already (then the strip's lowest free number);
    TB901-1 typed goes as in its window (strips.typed_terminal); anything else is as typed."""
    from . import pull, strips, tags
    plain = _attr_put(win, project, "TAG")

    def put(ed, s, cur, value):
        value = (value or "").strip().upper()
        if cur.defn is None or cur.defn.kind != "symbol" or not pull.is_terminal(cur) or \
                not value or strips.split_typed(project, value) is not None:
            plain(ed, s, cur, value)
            return
        if value == (cur.attrs.get("TAG") or "").strip().upper():
            return
        attrs = dict(cur.attrs, TAG=value)
        num = (attrs.get("TERM") or "").strip()
        if num and strips.number_taken(project, False, value, num, (s, cur.id)):
            attrs["TERM"] = strips.free_number(project, False, value, (s, cur.id))
        attrs = tags.link_attrs(attrs, strips.strip_named(project, value))
        apply_changes(ed, win.attribute_changes(project, s, cur, attrs, {}))
    return put


def _terminals_keeping_first(project):
    """The order terminals moved to a strip together are set in: those whose number the strip
    has free first, so each keeps it, then the others, given the strip's lowest free numbers
    after them (one given 4 first left a later 4, free on the strip, 6; the sweep, 0.37, seed
    10212, step 364). Of several moved with one number, the first keeps it and the others
    come last (a second 2 given 3 first left the 3 moved with them 4; the sweep, 0.37, seed
    10312, step 2162)."""
    from . import strips

    def order(ents, value):
        tag = (value or "").strip().upper()
        seen = set()

        def must_change(e):
            num = (e.attrs.get("TERM") or "").strip().upper()
            if not num:
                return False
            again = num in seen
            seen.add(num)
            return again or bool(strips.number_taken(project, False, tag, num, e))
        keys = [must_change(e) for e in ents]
        return [e for _k, _i, e in sorted(zip(keys, range(len(ents)), ents))]
    return order


def apply_changes(ed, changes):
    for sh, e in changes:
        ed.change(sh, e)


def _text_size(e, sheet, n):
    """A symbol's text line's size on paper as its project or block gives it (its tag's: the
    project's Tag height; an attribute's: its block's), without a size of its own."""
    d = e.defn
    k = sheet.k() or 1.0
    if n == "TAG":
        return round((e.tag_h or d.tag_height) * e.scale / k, 4)
    for a in d.attr_texts:
        if a["attr"] == n:
            grown = e.label_k if e.paper_attrs() and e.label_k else 1.0
            return round(a["height"] * e.scale * grown / k, 4)
    return NA


def _source_size(project, e, n):
    """What a symbol's text line's size comes from, in paper inches: the project's Tag height
    for its tag, its block's spot for an attribute (NA: none)."""
    if n == "TAG":
        return float(project.settings.get("tag_height") or 0.1)
    for a in e.defn.attr_texts:
        if a["attr"] == n:
            return a["height"]
    return NA


DRAWING_HI = 100000.0
DRAWING_TIP = ("How tall it is in the drawing, in the sheet's own inches: its printed height "
               "times the sheet's scale (0.08 on paper is 0.16 on a 1:2 sheet). Type either "
               "one and the other follows")


def drawing_size(key, title, project, sheet, paper_put, paper_get, paper_blank, whose):
    """A text line's size on the drawing beside its size on paper (the owner, Dec 15 2026: "I
    want to be able to see and also edit both, and then when I edit one, the other one
    automatically converts"): its own size on paper times its copy's drawing inches per paper
    inch (label_k, else what the edit will give it: Project.text_factor, its text rule's);
    blank, as on paper: the size it is drawn at without one (paper_blank: on paper, at the
    sheet's scale) and whose that is."""
    k = sheet.k() or 1.0

    def per(e):
        # (not the sheet's scale for a copy with no label_k yet: Edit.add stamps the text
        # rule's, and where text keeps its drawing size that differs; the sweep, 0.39, seed
        # 12704, step 541: 0.06 typed on the drawing kept as 0.02)
        return e.label_k or project.text_factor(sheet, e) or k

    def get(e):
        v = paper_get(e)
        if v is NA or not v:
            return v
        return round(v * per(e), 4)

    def put(ed, s, cur, value):
        paper_put(ed, s, cur, value / per(cur) if value else None)
    blank = "%g, %s" % (round(paper_blank * k, 4), whose) if isinstance(
        paper_blank, float) else whose
    return Field(key, title, "size", get, put, blank=blank, row=title,
                 tip="The same size on the drawing, in the sheet's own inches: on paper times "
                     "the sheet's scale (0.08 on paper is 0.16 on a 1:2 sheet). Type either "
                     "one and the other follows; blank: as on paper")


def size_blank(on_paper, source, whose):
    """The text a size field shows when blank: the size on paper and whose it is ("0.06, the
    block's"), and when it prints at another size than that (a copy brought from a sheet of
    another scale), both ("0.03 (the block's 0.06)"): the owner, Dec 12 2026, the panel said
    "0.03 block" where the block editor said 0.06."""
    if on_paper is NA:
        return "%s" % whose
    if source is NA or abs(on_paper - source) <= 1e-6:
        return "%g, %s" % (on_paper, whose)
    return "%g (%s %g)" % (on_paper, whose, source)


def block_fields(win, project, sheet, ents):
    """A symbol's or footprint's fields (every selected one a symbol, or every one a
    footprint)."""
    from . import missing_fp, tags, wirenums
    fp = kind_of(ents[0]) == "footprint"
    out = [Field("block", "Block", "info", lambda e: e.block_name)]
    names = {"TAG": "Tag", "DESC": "Description", "MFR": "Manufacturer",
             "CAT": "Catalog number"}

    from . import pull

    def terminal(e):
        return e.defn is not None and e.defn.kind == "symbol" and pull.is_terminal(e)

    def tag_get(e):
        # (a contact's tag is its device's; a terminal's is its strip's, typed here to move it)
        return NA if tags.is_child(e) and not terminal(e) else e.attrs.get("TAG", "")
    def tag_alone(cur, value):
        # (a source arrow on a numbered wire: its name typed is the wire's new number, as
        # typed on the wire; the owner, Nov 27 2026: "Renumber the wire")
        if wirenums.renumbers(project, sheet, cur, (value or "").strip()) is None:
            return False
        win.arrow_renumbers(win.view(), cur, value)
        return True

    def tag_refuse(ents_, value):
        # (several with a source arrow on a numbered wire: that one reason, whichever object
        # comes first, not another arrow's "numbering names it" when that one came first; the
        # long battery, seed 202611270, step 669)
        if len(ents_) > 1 and any(wirenums.renumbers(project, sheet, e, (value or "").strip())
                                  is not None for e in ents_):
            return "a source arrow's name is its wire's number: select it alone to renumber " \
                "the wire"
        return None
    out.append(Field("TAG", "Tag", "text", tag_get, _terminal_tag_put(win, project),
                     alone=tag_alone, refuse=tag_refuse,
                     order=_terminals_keeping_first(project),
                     tip="Its device tag; typed, it is locked (numbering leaves it alone). A "
                     "terminal's is its strip's: a strip's tag typed moves it to that strip"
                     if not fp else "The device it is: typed, the device with that tag"))
    from . import outside
    out.append(Field(outside.KEY, "Comes from / Goes to", "text",
                     lambda e: e.attrs.get(outside.KEY, "") if e.block in wirenums.ARROWS
                     else NA, _attr_put(win, project, outside.KEY),
                     tip="Where the wire comes from or goes beyond these drawings (PLANT "
                     "POWER MDP-1, CABINET B SW1 PORT 4): shown on the arrow, which then "
                     "needs no other half here", blank="(in this project)"))
    out.append(Field("parent", "Belongs to", "info",
                     lambda e: (e.attrs.get("TAG", "") or "?") if tags.is_child(e) and
                     not terminal(e) else NA,
                     tip="A contact's device (its attributes window chooses it)"))

    def has_desc_lines(e):
        return any(a["attr"] in ("DESC1", "DESC2", "DESC3") for a in e.defn.attr_texts)
    for k in ("DESC", "MFR", "CAT"):
        def get(e, k=k):
            if k == "DESC" and has_desc_lines(e):
                return NA
            return e.attrs.get(k, "")
        blank = ""
        if fp and k in tags.OWN_FIELDS:
            own = {tags.own_default(e.defn, k) for e in ents}
            if len(own) == 1 and next(iter(own)):
                blank = "%s (the footprint's)" % next(iter(own))
        out.append(Field(k, names[k], "text", get, _attr_put(win, project, k), blank=blank))
    # each attribute's value (a terminal's number, a PLC point's address, ratings...)
    seen = set(names)
    attr_names = []
    for e in ents:
        for a in e.defn.attr_texts:
            if a["attr"] not in seen and a["attr"] not in e.defn.label_joins:
                seen.add(a["attr"])
                attr_names.append(a["attr"])
    if fp and "TERM" not in seen and all(panelwiring.terminal_block(e.defn) for e in ents):
        # (a terminal footprint keeps its number whether or not its drawing shows it: the
        # owner, Dec 2 2026, "I thought terminal number was in the properties panel")
        seen.add("TERM")
        attr_names.append("TERM")
    if "CABLE" not in seen and all(fans.is_marker(e) for e in ents):
        # (a cable marker's cable, typed: the owner, Dec 15 2026, "I still wasn't able to
        # change the cable number")
        seen.add("CABLE")
        attr_names.append("CABLE")
    if fp:
        # (a linked footprint: its device's ratings, edited here or on the device: the same)
        for e in ents:
            got = tags.parent_of(project, e)
            if got is None:
                continue
            for k in tags.linked_keys(got[1]):
                if k not in seen and (got[1].attrs.get(k) or any(
                        a["attr"] == k for a in (got[1].defn.attr_texts if got[1].defn
                                                 else []))):
                    seen.add(k)
                    attr_names.append(k)
    for k in attr_names:
        def get(e, k=k):
            if any(a["attr"] == k for a in e.defn.attr_texts) or \
                    k == "TERM" and panelwiring.terminal_block(e.defn) or \
                    k == "CABLE" and fans.is_marker(e):
                return e.attrs.get(k, "")
            if fp:
                got = tags.parent_of(project, e)
                if got is not None and (k in got[1].attrs or any(
                        a["attr"] == k for a in (got[1].defn.attr_texts if got[1].defn
                                                 else []))):
                    return got[1].attrs.get(k, "")
            return NA
        unit = M.RATING_FIELDS.get(k)
        label = {"TERM": "Terminal number", "ADDR": "Address", "RATING": "Rating",
                 "CABLE": "Cable", "CTYPE": "Cable type", "CLOCS": "Locations",
                 "COND": "Conductor"}.get(
            k, unit[0] if unit else k)
        if k == "CLOCS":
            # (a cable jacket's locations: worked out from its sheets' Locations each time,
            # fans.sync_jackets, so shown, not typed; typed, the next step put them back, the
            # battery, seed 37134)
            out.append(Field("attr_" + k, label, "info", get, tip="From the Location of "
                             "each sheet the cable is on (Sheet properties)"))
            continue
        out.append(Field("attr_" + k, label, "text", get, _attr_put(win, project, k),
                         blank=("a number shows as %s" % M.attr_display(k, "5"))
                         if unit else ""))
    if not fp and all(panelwiring.block_poles(e) for e in ents):
        # (a terminal block of several poles: a number for each, its footprints matched by
        # them; the owner, Dec 2 2026, TB201 and its four footprints)
        from .reports import parse_pole_numbers, pole_numbers
        terms_put = _attr_put(win, project, "TERMS")

        def poles_put(ed, s, cur, value):
            terms_put(ed, s, cur, parse_pole_numbers(cur, value))
        out.append(Field("terms", "Terminal numbers", "text",
                         lambda e: ", ".join(pole_numbers(e)), poles_put, single=True,
                         tip="A number for each terminal of this block, in its own pin order "
                             "(1, 2, 3, 4 to start; 5, 6, 7, 8 on a strip, say): each matches "
                             "the terminal footprint of the same number linked to the block"))
    from . import pinnumbers

    def pins_put(ed, s, cur, value):
        nums = pinnumbers.parse(value)
        if nums is None:
            return                          # (not two numbers: left as they were)
        apply_changes(ed, win.attribute_changes(
            project, s, cur, pinnumbers.typed(cur.attrs, nums), {}))
    out.append(Field("pin_numbers", "Pin numbers", "text",
                     lambda e: pinnumbers.text(e) if pinnumbers.numberable(e) else NA,
                     pins_put, blank="its block's: 1-2", single=True,
                     tip="A contact's two pin numbers (13-14 NO, 21-22 NC...), numbered on its "
                         "device as it was placed; typed, kept as typed"))
    if not fp:
        out.append(Field("LOC", "Location", "text", lambda e: e.attrs.get("LOC", ""),
                         _attr_put(win, project, "LOC"),
                         blank="its sheet's: %s" % (sheet.location or "(none)"),
                         tip="Where this device is when it isn't where its sheet is (Cables "
                             "between locations; Devices without a footprint leaves the "
                             "field out)"))

    if not fp:
        from .pull import is_terminal

        def nums_put(ed, s, cur, value):
            if cur.wire_nums != (value or ""):
                ed.change(s, cur.copy(wire_nums=value or ""))
        out.append(Field("wire_nums", "Wires leaving it", "choice",
                         lambda e: e.wire_nums if is_terminal(e) else NA, nums_put,
                         choices=TERMINAL_NUMS,
                         tip="How the wires leaving this terminal are numbered: as Project "
                             "properties says (Wires leaving a terminal are numbered), off the "
                             "feeding wire with -1, -2... (with the terminals jumpered to it, "
                             "one count), the feeding wire's number and the terminal's, or "
                             "numbers of their own; a wire's own choice (its Wire number "
                             "window) comes first. On a junction its branch is numbered as a "
                             "tap unless it says the feeding wire's and the terminal's"))

    def lock_put(ed, s, cur, value):
        attrs = dict(cur.attrs)
        if value:
            attrs["TAG_LOCK"] = "1"
        else:
            attrs.pop("TAG_LOCK", None)
        apply_changes(ed, win.attribute_changes(project, s, cur, attrs, {}))

    def dev_get(fn):
        return lambda e: fn(e) if tags.is_device(e) else NA
    out.append(Field("lock", "Lock this tag", "check",
                     dev_get(lambda e: e.attrs.get("TAG_LOCK") == "1"), lock_put,
                     tip="Automatic numbering leaves its tag alone"))

    def nofp_put(ed, s, cur, value):
        apply_changes(ed, win.attribute_changes(project, s, cur,
                                                missing_fp.with_flag(
                                                    cur.attrs, value,
                                                    missing_fp.block_says(cur)), {}))
    out.append(Field("nofp", "No footprint needed", "check", dev_get(missing_fp.not_needed),
                     nofp_put, tip="Not listed or marked as a device without a footprint "
                                   "(one that goes on no panel)"))
    return out


def symbol_lines(win, project, sheet, ents):
    """A symbol's text lines (its tag, each attribute it can show): Shown, Text size (paper
    inches, its own on this copy; blank: the project's Tag height for its tag, its block's for
    an attribute) and Angle."""
    names = []
    for e in ents:
        for n in e.shown_names():
            if n not in names:
                names.append(n)
    out = []
    for n in names:
        title = "Pin names" if n == "PINS" else n
        out.append(Field("shown_" + n, title, "check",
                         lambda e, n=n: (n not in e.hidden) if n in e.shown_names() else NA,
                         _shown_put(win, project, n), row=title,
                         tip="Shown on the drawing (ticked)"))
        if n == "PINS":
            continue
        key = M.label_size_key(n)

        def size_put(ed, s, cur, value, key=key):
            sizes = dict(cur.label_sizes)
            if value:
                sizes[key] = value
            else:
                sizes.pop(key, None)
            apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                    {"label_sizes": sizes}))
        whose = "the project's" if n == "TAG" else "the block's"
        plain = {(_text_size(e, sheet, n), _source_size(project, e, n))
                 for e in ents if n in e.shown_names()}
        if len(plain) == 1 and next(iter(plain))[0] is not NA:
            blank = size_blank(*next(iter(plain)), whose)
        else:
            blank = whose
        out.append(Field("size_" + n, title, "size",
                         lambda e, n=n, key=key: e.label_sizes.get(key)
                         if n in e.shown_names() else NA, size_put, blank=blank, row=title,
                         tip="Text size on paper for this copy. Blank: the project's Tag "
                             "height (Project properties) for its tag, or its block's (Edit "
                             "block) for an attribute, the same printed at any sheet scale"))
        drawn = {_text_size(e, sheet, n) for e in ents if n in e.shown_names()}
        out.append(drawing_size(
            "dwg_size_" + n, title, project, sheet, size_put,
            lambda e, n=n, key=key: e.label_sizes.get(key) if n in e.shown_names() else NA,
            next(iter(drawn)) if len(drawn) == 1 else NA, whose))
        out.append(Field("angle_" + n, title, "number",
                         lambda e, n=n: round(e.attr_angle(n), 2) % 360.0
                         if n in e.shown_names() else NA,
                         _angle_put(win, project, n), lo=0.0, hi=359.99, step=90.0,
                         decimals=2, suffix=" deg", row=title,
                         tip="The angle it is drawn at; once turned, it turns with the symbol"))
    return out


def footprint_lines(win, project, sheet, ents):
    """A footprint's label lines (as its attributes window's Shown on it): Shown, Text size
    (paper inches; blank: its block's, else the project's), Angle, Keep readable."""
    from . import tags
    offer = list(M.LABELS)
    for e in ents:
        got = tags.parent_of(project, e)
        for k in (tags.linked_keys(got[1]) if got is not None else tags.LINKED_ATTRS):
            if k not in offer and (e.attrs.get(k) or (got is not None and got[1].attrs.get(k))):
                offer.append(k)
        for k in M.footprint_attrs(e.defn) + M.label_keys(e.label):
            if k not in offer:
                offer.append(k)
    proj_h = float(project.settings.get("fp_label_height", 0.08))
    out = []
    for k in offer:
        key = M.label_size_key(k)
        title = M.label_name(k)

        def shown_put(ed, s, cur, value, k=k):
            keys = M.label_keys(cur.label)
            if value and k not in keys:
                keys.append(k)
            elif not value and k in keys:
                keys.remove(k)
            apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                    {"label": ",".join(keys)}))

        def size_put(ed, s, cur, value, key=key):
            sizes = dict(cur.label_sizes)
            if value:
                sizes[key] = value
            else:
                sizes.pop(key, None)
            apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                    {"label_sizes": sizes}))

        def readable_put(ed, s, cur, value, key=key):
            apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                    {"label_readable": {key: bool(value)}}))
        blocks = {e.defn.label_sizes.get(key) for e in ents}
        if len(blocks) == 1 and next(iter(blocks)):
            blank = "%g, the block's" % next(iter(blocks))
        elif len(blocks) == 1:
            blank = "%g, Panel settings'" % proj_h
        else:
            blank = "the block's"
        blank_whose = blank.split(", ", 1)[-1]
        heights = {round(e.label_height(k) / (sheet.k() or 1.0), 4) for e in ents}
        drawn_fp = next(iter(heights)) if len(heights) == 1 else NA
        out += [
            Field("label_" + k, title, "check", lambda e, k=k: k in M.label_keys(e.label),
                  shown_put, row=title, tip="Shown on it (ticked)"),
            Field("label_size_" + key, title, "size",
                  lambda e, key=key: e.label_sizes.get(key), size_put, blank=blank, row=title,
                  tip="Its text size on paper on this copy; blank: its block's (Block "
                      "properties), else Panel settings' Footprint label height"),
            drawing_size("dwg_label_size_" + key, title, project, sheet, size_put,
                         lambda e, key=key: e.label_sizes.get(key), drawn_fp, blank_whose),
            Field("label_angle_" + key, title, "number",
                  lambda e, key=key: round(e.attr_angle("@" + key), 2) % 360.0,
                  _angle_put(win, project, key, label=True), lo=0.0, hi=359.99, step=90.0,
                  decimals=2, suffix=" deg", row=title,
                  tip="The angle it is drawn at; once turned, it turns with the footprint"),
            Field("label_readable_" + key, title, "check",
                  lambda e, key=key: e.label_readable(key), readable_put, row=title,
                  tip="Keep readable. Ticked: turned upside down or to read from the left, drawn facing "
                      "you (180 as 0, 270 as 90); unticked: exactly at its angle"),
        ]
    from .panelwiring import terminal_block
    if all(terminal_block(e.defn) and not any(a["attr"] == "TERM" for a in e.defn.attr_texts)
           for e in ents):
        # (TB1-4 or TB1, its number kept either way: the owner, Dec 12 2026)
        def term_put(ed, s, cur, value):
            hidden = set(cur.hidden)
            (hidden.discard if value else hidden.add)("TERM")
            apply_changes(ed, win.attribute_changes(project, s, cur, dict(cur.attrs),
                                                    {"hidden": frozenset(hidden)}))
        out.append(Field("label_TERMNUM", "Terminal number", "check",
                         lambda e: "TERM" not in e.hidden, term_put,
                         tip="Its terminal number on the tag line (TB1-4); unticked, the tag "
                             "alone (TB1). The number is kept either way"))
    return out


def wire_fields(win, project, sheet, ents):
    from . import wirenums
    from .commands import wire_gauge

    def num_alone(cur, value):
        if not wirenums.enabled(project):
            raise ValueError("Wire numbers are off (Project properties, Schematic)")
        num = (value or "").strip()
        lock = cur.num_lock if num == (cur.num or "") else bool(num)
        v = win.view()
        was = wirenums.wire_choice(cur)
        win.apply_wire_number(v, cur, num, lock, was, was)

    def lock_put(ed, s, cur, value):
        # (its number's: every wire of its group, as the Wire number window's lock; one left
        # locked would keep the group's number locked)
        got = wirenums.group_of(project, s, cur)
        for sh, w in (got[1] if got is not None else [(s, cur)]):
            now = sh.entities.get(w.id)
            if now is not None and now.num and now.num_lock != bool(value):
                ed.change(sh, now.copy(num_lock=bool(value)))

    def gauge_put(ed, s, cur, value):
        value = (value or "").strip()
        got = "" if not value or value.upper() in ("L", "LAYER", "BYLAYER") else \
            wire_gauge(value)
        if got is None:
            raise ValueError("Not a wire gauge: type 14, 1/0 or 250 kcmil (blank: the "
                             "layer's)")
        if cur.awg != got:
            ed.change(s, cur.copy(awg=got))

    def color_put(ed, s, cur, value):
        if cur.show_color != value:
            ed.change(s, cur.copy(show_color=value))

    def gauge_label_put(ed, s, cur, value):
        if cur.show_gauge != value:
            ed.change(s, cur.copy(show_gauge=value))

    def by_device_put(ed, s, cur, value):
        # (its cable's: every wire of its group, as Lock number)
        got = wirenums.group_of(project, s, cur)
        for sh, w in (got[1] if got is not None else [(s, cur)]):
            now = sh.entities.get(w.id)
            if now is not None and now.by_device != value:
                ed.change(sh, now.copy(by_device=value))

    def spot_put(ed, s, cur, value):
        # (its number's: every wire of its group, as Lock number)
        got = wirenums.group_of(project, s, cur)
        for sh, w in (got[1] if got is not None else [(s, cur)]):
            now = sh.entities.get(w.id)
            if now is not None and now.num_spot != value:
                ed.change(sh, now.copy(num_spot=value))

    def end_field(n, ins):
        tag = (ins.attrs.get("TAG") or "").strip() or "its device"
        key = str(ins.id)

        def put(ed, s, cur, value):
            texts = dict(cur.end_texts)
            if (value or "").strip():
                texts[key] = value.strip()
            else:
                texts.pop(key, None)
            if texts != cur.end_texts:
                ed.change(s, cur.copy(end_texts=texts))
        auto = wirenums.end_label(ents[0].num, tag) if ents[0].num else ""
        return Field("end_text_%d" % n, "Label at %s" % tag, "text",
                     lambda e: e.end_texts.get(key, ""), put, single=True,
                     blank=auto or "(its number)",
                     tip="The text shown at this end instead of the cable's own; blank: "
                         "the cable's")
    ends = []
    if len(ents) == 1:
        ends = [end_field(n, ins) for n, (_i, ins) in
                enumerate(wirenums.end_devices(sheet, ents[0]))]
    layer_g = {(project.layers[e.layer].awg if e.layer in project.layers else "")
               for e in ents}
    blank = "the layer's (%s)" % (M.gauge_text(next(iter(layer_g))) or "none") \
        if len(layer_g) == 1 else "the layer's"
    return [
        Field("wire_num", "Wire number", "text", lambda e: e.num or "", alone=num_alone,
              single=True, blank="(numbered by itself)",
              tip="Typed, it is locked; cleared, numbering gives it one (one wire at a time)"),
        Field("wire_lock", "Lock number", "check",
              lambda e: e.num_lock if e.num else NA, lock_put,
              tip="Numbering leaves its number alone (every wire of its number)"),
        Field("num_spot", "Number placed", "choice", lambda e: e.num_spot, spot_put,
              choices=NUM_SPOTS,
              tip="Where its number shows: as its sheet says (Sheet properties), above the "
                  "wire (left of it when upright), or in line: in the wire, with a gap round "
                  "the number (every wire of its number)"),
        Field("gauge", "Gauge", "text", lambda e: M.gauge_text(e.awg), gauge_put,
              blank=blank, tip="Its own size (14, 1/0, 250 kcmil); blank: its layer's"),
        Field("gauge_label", "Gauge in its label", "choice", lambda e: e.show_gauge,
              gauge_label_put, choices=GAUGE_LABELS,
              tip="Its gauge written in its gauge label: as its layer shows it (Layers), or "
                  "this wire's own; off, the label shows its color alone, if that's shown"),
        Field("color_label", "Color in its label", "choice", lambda e: e.show_color,
              color_put, choices=COLOR_LABELS,
              tip="Its insulation color written in its gauge label: as Project properties "
                  "says, or this wire's own"),
        Field("by_device", "Named by device", "choice", lambda e: e.by_device,
              by_device_put, choices=BY_DEVICE,
              tip="Its cable named by the devices it connects (VFD201) or numbered by page: "
                  "as its layer's Named by device, or this cable's own"),
    ] + ends + [
        Field("wire_length", "Length", "info", lambda e: round(e.length(), 4)),
    ]


def text_fields(win, project, sheet, ents):
    k = sheet.k() or 1.0

    def text_put(ed, s, cur, value):
        if not value.strip():
            raise ValueError("A text can't be empty (Erase takes it away)")
        if cur.text != value:
            ed.change(s, cur.copy(text=value))

    def height_get(e):
        return round(e.height / k, 4)

    def height_put(ed, s, cur, value):
        drawing_put(ed, s, cur, value * k)

    def drawing_put(ed, s, cur, h):
        if abs(cur.height - h) > 1e-12:
            ed.change(s, cur.copy(height=h))
    out = []
    if all(isinstance(e, M.Text) for e in ents):
        out.append(Field("text", "Text", "text", lambda e: e.text, text_put))
    else:
        out.append(Field("mtext", "Text", "info",
                         lambda e: " / ".join(e.text.splitlines()) or "",
                         tip="Double-click it to edit its lines where it is"))
    out.append(Field("height", "Height (printed)", "number", height_get, height_put,
                     lo=0.001, hi=100.0, step=0.025, suffix=" in",
                     tip="How tall it prints. Height (in the drawing) follows it"))
    out.append(Field("dwg_height", "Height (in the drawing)", "number",
                     lambda e: round(e.height, 4), drawing_put, lo=0.001, hi=DRAWING_HI,
                     step=0.025 * k, suffix=" in", tip=DRAWING_TIP))
    return out + style_fields(win, project, sheet, ents)


STYLED = (M.Text, M.MText, M.Leader)


def style_fields(win, project, sheet, ents):
    """Bold and Italic, the whole text of a text, multi-line text or leader's note (the owner,
    Dec 14 2026: "Put both on the roadmap, whole text first"): several selected set at once,
    *varies* when they differ. A note with words of their own style (its marks) is ticked when
    all of it is; ticked or unticked, every word follows, the other style of each kept."""
    def field(key, label, letter):
        def get(e):
            if not isinstance(e, STYLED):
                return NA
            if getattr(e, "marks", None):
                return all(letter in st for st in e.char_styles())
            return letter in e.style

        def turned(st, value):
            bold = ("b" in st) if letter != "b" else bool(value)
            italic = ("i" in st) if letter != "i" else bool(value)
            return M.text_style(bold, italic)

        def put(ed, s, cur, value):
            style = turned(cur.style, value)
            if getattr(cur, "marks", None):
                styles = [turned(st, value) for st in cur.char_styles()]
                new = cur.copy(style=style, marks=M.marks_of(styles, style))
                if new.to_dict() != cur.to_dict():
                    ed.change(s, new)
            elif style != cur.style:
                ed.change(s, cur.copy(style=style))
        return Field(key, label, "check", get, put,
                     tip="The whole text in %s (on screen, printed, in a PDF and a DXF)"
                     % label.lower())
    return [field("bold", "Bold", "b"), field("italic", "Italic", "i")]


def line_fields(win, project, sheet, ents):
    def length_put(ed, s, cur, value):
        L = math.dist(cur.p1, cur.p2)
        if L < 1e-12 or value <= 0 or abs(L - value) < 1e-12:
            return
        f = value / L
        p2 = (cur.p1[0] + (cur.p2[0] - cur.p1[0]) * f, cur.p1[1] + (cur.p2[1] - cur.p1[1]) * f)
        ed.change(s, cur.copy(p2=list(p2)))

    def angle_get(e):
        return round(math.degrees(math.atan2(e.p2[1] - e.p1[1], e.p2[0] - e.p1[0])) % 360.0, 4)

    def angle_put(ed, s, cur, value):
        L = math.dist(cur.p1, cur.p2)
        if abs((value - angle_get(cur) + 180.0) % 360.0 - 180.0) < 1e-9:
            return
        a = math.radians(value)
        p2 = (cur.p1[0] + L * math.cos(a), cur.p1[1] + L * math.sin(a))
        ed.change(s, cur.copy(p2=list(p2)))
    return [Field("length", "Length", "number", lambda e: round(math.dist(e.p1, e.p2), 6),
                  length_put, lo=0.0, suffix=" in", tip="Kept from its first point"),
            Field("line_angle", "Angle", "number", angle_get, angle_put, lo=0.0, hi=359.99,
                  step=90.0, decimals=2, suffix=" deg", tip="Turned about its first point")]


def circle_fields(win, project, sheet, ents):
    def put(ed, s, cur, value):
        if value > 0 and abs(cur.radius - value) > 1e-12:
            ed.change(s, cur.copy(radius=value))
    return [Field("radius", "Radius", "number", lambda e: e.radius, put, lo=0.0,
                  suffix=" in")]


def detail_fields(win, project, sheet, ents):
    """A detail view's scale, typed as when it was made (2:1, 1:4, 0.5, 3x the sheet's): the
    detail grows or shrinks about its middle, its title following (the owner, Dec 5 2026: "it
    is too difficult to edit the size/scale after I've already typed it in")."""
    from . import details

    def base(cur):
        src = project.sheet_by_id(cur.src) if cur.src is not None else None
        return (src or sheet).scale

    def get(e):
        return details.ratio(details.scale_of(sheet, e)) if isinstance(e, M.Detail) else NA

    def refuse(ents_, value):
        if all(details.parse_ratio(str(value), base(e)) for e in ents_):
            return None
        return "Type a scale such as 2:1, 1:4, 0.5 or 3x (three times the sheet's)"

    def put(ed, s, cur, value):
        v = details.parse_ratio(str(value), base(cur))
        if v and abs(v / s.scale - cur.factor) > 1e-12:
            ed.change(s, cur.copy(factor=v / s.scale))
    return [Field("detail_scale", "Scale", "text", get, put, refuse=refuse,
                  tip="The detail's scale to real size: 2:1, 1:4, 0.5, or 3x the sheet's")]


def dash_fields(win, project, sheet, ents):
    """A dashed box's or polygon's: its note's justification (Dec 10 2026), and its note's text
    height and its dashes' thickness, on paper (the owner, Dec 8 2026: "I need to be able to
    edit the size of the text for dashed boxes and dashed polylines", "the thickness of the
    dashed lines both poly and rectangle")."""
    k = sheet.k() or 1.0

    def per(e):
        return 1.0 if e.fixed else k

    def text_h_put(ed, s, cur, value):
        text_dwg_put(ed, s, cur, value * k)

    def text_dwg_put(ed, s, cur, h):
        if abs(cur.note_height() - h) > 1e-12:
            ed.change(s, cur.copy(text_h=h))

    def weight_put(ed, s, cur, value):
        w = (value or 0.0) * per(cur)
        if abs(cur.weight - w) > 1e-12:
            ed.change(s, cur.copy(weight=w))

    def just_put(ed, s, cur, value):
        if cur.just != value:
            ed.change(s, cur.copy(just=value))
    return [
        Field("dash_just", "Justification", "choice", lambda e: e.just, just_put,
              choices=tuple((M.NOTE_JUSTIFY_NAMES[c], c) for c in M.NOTE_JUSTIFY),
              tip="Where its note sits inside it: top, middle or bottom; left, center or "
                  "right"),
        Field("dash_text_h", "Text height (printed)", "number",
              lambda e: round(e.note_height() / k, 4), text_h_put, lo=0.001, hi=100.0,
              step=0.025, suffix=" in", tip="Its note's and its tag's height on paper; its "
              "dashes keep their length. Text height (in the drawing) follows it"),
        Field("dwg_dash_text_h", "Text height (in the drawing)", "number",
              lambda e: round(e.note_height(), 4), text_dwg_put, lo=0.001, hi=DRAWING_HI,
              step=0.025 * k, suffix=" in", tip=DRAWING_TIP),
        Field("dash_weight", "Line thickness (on paper)", "size",
              lambda e: round(e.weight / per(e), 4) if e.weight else None, weight_put,
              blank="thin", tip="How thick its dashes print, in inches on paper (0.02 is "
              "about half a millimeter); blank: the thin line everything else is drawn with"),
    ]


def cablemark_fields(win, project, sheet, ents):
    """A cable mark's (CABLEMARK) cable name, type and text height. A type is the cable's: it
    goes on every mark of that name, on every sheet (marks of one name are one cable); a name
    goes on the marks selected only (so one marked by mistake can be given another)."""
    k = sheet.k() or 1.0

    def name_put(ed, s, cur, value):
        v = value.strip().upper()
        if " " in v:
            raise ValueError("A cable's name has no spaces (W1401)")
        if cur.cable != v:
            ed.change(s, cur.copy(cable=v))

    def type_put(ed, s, cur, value):
        v = value.strip()
        for sh, e in cablemarks.marks(project):
            now = sh.entities.get(e.id, e)
            if (now is cur or (cur.cable and now.cable == cur.cable)) and now.ctype != v:
                ed.change(sh, now.copy(ctype=v))

    def height_put(ed, s, cur, value):
        if abs(cur.height - value * k) > 1e-12:
            ed.change(s, cur.copy(height=value * k))
    return [Field("cable", "Cable", "text", lambda e: e.cable, name_put,
                  tip="The cable's name (W1401): the pull list names the wires it crosses by "
                  "it"),
            Field("cable_type", "Cable type", "text", lambda e: e.ctype, type_put,
                  tip="As 4C 12AWG: on every mark of this cable"),
            Field("height", "Text height (on paper)", "number",
                  lambda e: round(e.height / k, 4), height_put, lo=0.001, hi=100.0,
                  step=0.025, suffix=" in")]


GROUPS = {"symbol": ("Symbol", block_fields, symbol_lines),
          "footprint": ("Footprint", block_fields, footprint_lines),
          "wire": ("Wire", wire_fields, None),
          "text": ("Text", text_fields, None),
          "mtext": ("Text", text_fields, None),
          "leader": ("Leader", style_fields, None),
          "line": ("Line", line_fields, None),
          "circle": ("Circle", circle_fields, None),
          "detail": ("Detail view", detail_fields, None),
          "dashbox": ("Dashed box", dash_fields, None),
          "dashpoly": ("Dashed polygon", dash_fields, None),
          "cablemark": ("Cable mark", cablemark_fields, None)}


def fields_for(win, project, sheet, ents):
    """[(group title, [(field, value, varies)])] for the selected objects ents: General, and
    for objects all of one kind that kind's own (with its text lines, for a symbol or a
    footprint). A field shows when every one of them has it."""
    def shown(fields):
        out = []
        for f in fields:
            vals = [f.get(e) for e in ents]
            if any(x is NA for x in vals):
                continue
            value, varies = common(vals)
            out.append((f, value, varies))
        return out
    groups = [("General", shown(general_fields(project)))]
    kinds = {kind_of(e) for e in ents}
    if len(kinds) == 1 and next(iter(kinds)) in GROUPS:
        title, own, lines = GROUPS[next(iter(kinds))]
        groups.append((title, shown(own(win, project, sheet, ents))))
        if lines is not None:
            groups.append(("Text lines", shown(lines(win, project, sheet, ents))))
    elif kinds == {"text", "mtext"}:
        groups.append(("Text", shown(text_fields(win, project, sheet, ents))))
    elif kinds <= {"text", "mtext", "leader"}:
        # (texts and leaders together: their notes' Bold and Italic)
        groups.append(("Text", shown(style_fields(win, project, sheet, ents))))
    elif kinds == {"dashbox", "dashpoly"}:
        groups.append(("Dashed boxes", shown(dash_fields(win, project, sheet, ents))))
    return [(t, fs) for t, fs in groups if fs]


# ---- the widgets -----------------------------------------------------------------------------
class _Text(QLineEdit):
    """A text field: committed on Enter or when it loses focus, if typed in."""
    committed = Signal(object)

    def __init__(self, size=False):
        super().__init__()
        self.size = size
        self.varies = False
        self._shown = ""
        self.editingFinished.connect(self._done)

    def set_value(self, value, varies, blank):
        if self.hasFocus() and self.isModified():
            return                      # (being typed in: left alone)
        self.blockSignals(True)
        if varies or value is None:
            text = ""
        elif self.size:
            text = "%g" % value
        else:
            text = str(value)
        self.setText(text)
        self.setPlaceholderText(VARIES if varies else blank)
        self.setModified(False)
        self.varies = varies
        self._shown = text
        self.blockSignals(False)

    def _done(self):
        # (typed in: a *varies* field left blank sets them all blank)
        if not self.isModified() or (self.text() == self._shown and not self.varies):
            return
        self.setModified(False)
        self.varies = False
        self._shown = self.text()
        if self.size:
            t = self.text().strip().replace('"', "")
            if not t:
                self.committed.emit(None)
                return
            try:
                x = float(t)
            except ValueError:
                self.committed.emit(ValueError("Not a size: type it in inches (0.1), or "
                                               "leave it blank"))
                return
            self.committed.emit(x if x > 0 else None)
            return
        self.committed.emit(self.text())


class _Number(InchBox):
    """A number: typed, committed on Enter or when it loses focus (never at every key); stepped
    by its arrows, the arrow keys or the wheel, committed at each step (the owner, Dec 2 2026:
    "If I use the arrows, I'd like the change to take effect immediately")."""
    committed = Signal(object)

    def __init__(self, f):
        super().__init__()
        self.f = f
        self.setKeyboardTracking(False)
        self.setDecimals(f.decimals)
        self.setSingleStep(f.step)
        self.setSuffix(f.suffix)
        self.setRange(f.lo, f.hi)
        self.varies = False
        self._shown = None
        self.editingFinished.connect(self._done)
        # (with keyboard tracking off, valueChanged comes at a step, not at a key typed)
        self.valueChanged.connect(lambda _x: self._done())

    def set_value(self, value, varies, _blank):
        if self.hasFocus() and self.lineEdit().isModified():
            return
        self.blockSignals(True)
        self.varies = varies
        if varies:
            self.setRange(self.f.lo - self.f.step, self.f.hi)
            self.setSpecialValueText(VARIES)
            self.setValue(self.minimum())
        else:
            self.setSpecialValueText("")
            # (a value outside the field's range shown as it is, not clamped: a text scaled
            # down to 0.0003" showed 0.001, the sweep, 0.33, seed 7404; typing one in keeps
            # to the range, _done)
            x = float(value)
            self.setRange(min(self.f.lo, x), max(self.f.hi, x))
            self.setValue(x)
        self._shown = self.value()
        self.blockSignals(False)

    def _done(self):
        x = self.value()
        if abs(x - self._shown) < 0.5 * 10 ** -self.decimals():
            return
        if self.varies and x < self.f.lo:
            return
        if not self.f.lo <= x <= self.f.hi:
            # (stepped or typed past the range a value outside it widened: back to the range)
            x = min(max(x, self.f.lo), self.f.hi)
            if abs(x - self._shown) < 0.5 * 10 ** -self.decimals():
                return
        self._shown = x
        self.committed.emit(x)


class _Check(QCheckBox):
    """A tick: set at once; *varies* shows it half ticked, a click then ticks it."""
    committed = Signal(object)

    def __init__(self, text=""):
        super().__init__(text)
        self.clicked.connect(lambda: self.committed.emit(self.checkState() == Qt.Checked))

    def nextCheckState(self):       # slop-ok: Qt calls it (QAbstractButton's own)
        self.setCheckState(Qt.Unchecked if self.checkState() == Qt.Checked else Qt.Checked)

    def set_value(self, value, varies, _blank):
        self.blockSignals(True)
        self.setTristate(varies)
        self.setCheckState(Qt.PartiallyChecked if varies else
                           Qt.Checked if value else Qt.Unchecked)
        self.blockSignals(False)


def _same(a, b):
    return type(a) is type(b) and a == b


class _Choice(QComboBox):
    """A list: set at once when picked; *varies* its first item. (Its values are kept here,
    not as the items' data: None and True would not come back as they went in.)"""
    committed = Signal(object)

    def __init__(self, f):
        super().__init__()
        self.f = f
        self.datas = []
        self._shown = -1
        self.activated.connect(self._picked)

    def _add(self, text, data):
        self.addItem(text)
        self.datas.append(data)

    def set_value(self, value, varies, _blank):
        self.blockSignals(True)
        self.clear()
        self.datas = []
        if varies:
            self._add(VARIES, NA)
        for text, data in self.f.choices:
            self._add(text, data)
        if not varies and not any(_same(d, value) for d in self.datas):
            self._add(str(value), value)       # (a color of its own, a layer gone...)
        if self.f.key == "color":
            self._add("Other...", OTHER)
        i = 0 if varies else next(j for j, d in enumerate(self.datas) if _same(d, value))
        self.setCurrentIndex(i)
        self._shown = i
        self.blockSignals(False)

    def value(self):
        return self.datas[self.currentIndex()]

    def _picked(self, i):
        data = self.datas[i]
        if data is NA or i == self._shown:
            return
        if data == OTHER:
            from . import no_wheel
            c = no_wheel.get_color(QColor("#ffffff"), self, "Color")
            if not c.isValid():
                self.setCurrentIndex(self._shown)
                return
            data = c.name()
        self._shown = i
        self.committed.emit(data)


class _Info(FitLabel):
    def __init__(self):
        super().__init__()
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)

    def set_value(self, value, varies, _blank):
        if varies:
            self.setText(VARIES)
        elif isinstance(value, bool):
            self.setText("Yes" if value else "No")
        elif isinstance(value, float):
            self.setText("%g" % value)
        else:
            self.setText(str(value if value is not None else ""))


def make_widget(f, n):
    if not f.editable(n) or f.kind == "info":
        return _Info()
    if f.kind in ("text", "size"):
        return _Text(size=f.kind == "size")
    if f.kind == "number":
        return _Number(f)
    if f.kind == "check":
        return _Check()
    return _Choice(f)


class PropsPanel(QWidget):
    """What the dock holds: a line saying what is selected, and its fields in groups."""
    applyRequested = Signal(object, object)          # field, value (or a ValueError)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        self.header = FitLabel(HINT)
        self.header.setObjectName("props_header")
        f = self.header.font()
        f.setBold(True)
        self.header.setFont(f)
        lay.addWidget(self.header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        lay.addWidget(self.scroll, 1)
        self.body = None
        self.widgets = {}           # key -> widget
        self.fields = {}            # key -> the field it sets, as filled last
        self.sig = None

    def show_groups(self, header, groups, n):
        """The fields shown (made again only when which fields they are changed; else their
        values put in the widgets there, so a field being used keeps its place)."""
        self.header.setText(header)
        sig = tuple((t, tuple((f.key, f.kind, f.editable(n), f.choices if f.key != "layer"
                               else len(f.choices)) for f, _v, _x in fs)) for t, fs in groups)
        if sig != self.sig:
            self._build(groups, n)
            self.sig = sig
        for _t, fs in groups:
            for f, value, varies in fs:
                # (a widget kept from the last fill sets the field of this one: a field knows
                # its sheet, a text's height its scale; the sweep, 0.33, seed 6808: a text's
                # height set on a 1:1 sheet was made 16 times too big, as on the 1:16 sheet
                # whose text was shown before)
                self.fields[f.key] = f
                w = self.widgets[f.key]
                if isinstance(w, (_Choice, _Number)):
                    w.f = f             # (the layer list, a number's range, as they are now)
                w.set_value(value, varies, f.blank)

    def clear(self, header=HINT):
        self.header.setText(header)
        self._build([], 0)
        self.sig = None

    def _build(self, groups, n):
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 0, 0)
        self.widgets = {}
        self.fields = {}
        for title, fs in groups:
            box = QGroupBox(title)
            box.setObjectName("props_group_" + title.lower().replace(" ", "_"))
            form = QFormLayout(box)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            rows = {}
            for f, _value, _varies in fs:
                w = make_widget(f, n)
                w.setObjectName("prop_" + f.key)
                if f.tip:
                    w.setToolTip(f.tip)
                if hasattr(w, "committed"):
                    w.committed.connect(lambda value, k=f.key: self.applyRequested.emit(
                        self.fields[k], value))
                self.widgets[f.key] = w
                self.fields[f.key] = f
                if f.row is None:
                    form.addRow(f.label, w)
                    continue
                if f.row not in rows:
                    line = QWidget()
                    h = QHBoxLayout(line)
                    h.setContentsMargins(0, 0, 0, 0)
                    rows[f.row] = h
                    form.addRow(f.row, line)
                if isinstance(w, (_Text, _Number)):
                    w.setMinimumWidth(64)
                rows[f.row].addWidget(w, 0 if isinstance(w, _Check) else 1)
            if title == "Text lines":
                head = QLabel("Shown, text size printed, in the drawing, angle" + (", keep readable" if any(
                    f.key.startswith("label_readable_") for f, _v, _x in fs) else "") +
                    " (hold the mouse over one for more)")
                head.setWordWrap(True)
                form.insertRow(0, head)
            v.addWidget(box)
        v.addStretch(1)
        old = self.scroll.takeWidget()
        self.scroll.setWidget(body)
        if old is not None:
            old.deleteLater()
        self.body = body


def header_for(ents):
    """"Footprint (100-C09)", "3 selected: 2 Symbol, 1 Wire"."""
    if len(ents) == 1:
        e = ents[0]
        name = kind_name(e)
        return "%s (%s)" % (name, e.block_name) if isinstance(e, M.Insert) else name
    by = {}
    for e in ents:
        by[kind_name(e)] = by.get(kind_name(e), 0) + 1
    return "%d selected: %s" % (len(ents), ", ".join(
        "%d %s" % (n, k) for k, n in sorted(by.items(), key=lambda kv: (-kv[1], kv[0]))))


class Properties:
    """MainWindow's Properties panel: the dock, following the selection, applying a field."""

    def _build_props(self):
        self.props_panel = PropsPanel()
        self.props_panel.applyRequested.connect(self.props_apply)
        dock = self.props_dock = QDockWidget(NAME, self)
        dock.setObjectName("properties")
        dock.setWidget(self.props_panel)
        dock.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.LeftDockWidgetArea |
                             Qt.RightDockWidgetArea)
        dock.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable |
                         QDockWidget.DockWidgetFloatable)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)
        self.resizeDocks([dock], [340], Qt.Horizontal)
        dock.hide()
        dock.visibilityChanged.connect(self._props_shown)
        dock.visibilityChanged.connect(self._props_checked)
        self._props_ids = []                # (what the panel shows: ids on _props_sheet)
        self._props_sheet = None
        self._props_wait = QTimer(self, singleShot=True, interval=FOLLOW_MS)
        self._props_wait.timeout.connect(self.props_fill)

    def properties(self):
        """Properties (Ctrl+1): the panel opened, or brought to the front, and filled with
        what is selected. It never closes it."""
        dock = self.props_dock
        dock.show()
        dock.raise_()
        self._props_wait.stop()
        self.props_fill()
        self._props_checked()

    def toggle_props(self, _checked=False):
        """The Properties button (View tab's Panels, the View menu): the panel closed when it
        is open and in sight; otherwise opened or raised (a tab behind another panel), as
        Trace's button. Returns whether it is open."""
        dock = self.props_dock
        if not dock.isHidden() and self._props_in_sight():
            dock.hide()
        else:
            self.properties()
        self._props_checked()
        return not dock.isHidden()

    def _props_in_sight(self):
        dock = self.props_dock
        return dock.isVisible() and not self.isMinimized() and \
            not dock.visibleRegion().isEmpty()

    def _props_checked(self, _on=None):
        a = getattr(self, "acts", {}).get("props_panel")
        if a is not None:
            a.setChecked(not self.props_dock.isHidden())

    def _props_shown(self, on):
        if on:
            self._props_wait.start(FOLLOW_MS)
        else:
            self._props_wait.stop()         # (closed: nothing more to fill)

    def props_busy(self):
        return self._props_wait.isActive()

    def _props_follow(self):
        """The selection changed: while the panel is open, filled shortly (a newer change
        starts the wait again), never inside the click; nothing when it is closed."""
        if self.props_dock.isVisible():
            self._props_wait.start(FOLLOW_MS)

    def _props_changed(self, project):
        """The project changed (an edit, Undo, Redo): the panel filled again shortly."""
        v = self.view()
        if v is not None and v.project is project and self.props_dock.isVisible():
            self._props_wait.start(REFRESH_MS)

    def props_fill(self):
        """The panel filled from the view's selection (only it is read)."""
        v = self.view()
        if v is None:
            self._props_ids, self._props_sheet = [], None
            self.props_panel.clear()
            return
        s = v.sheet()
        ents = [s.entities[i] for i in sorted(v.sel) if i in s.entities]
        self._props_ids, self._props_sheet = [e.id for e in ents], s
        if not ents:
            self.props_panel.clear()
            return
        groups = fields_for(self, v.project, s, ents)
        self.props_panel.show_groups(header_for(ents), groups, len(ents))

    def props_apply(self, f, value):
        """A field set in the panel: on every object it shows, one step (a wire's number its
        own step, through the Wire number window's code); a value that can't be taken is said
        on the command line and in the status bar, and the field shows what is there again."""
        v = self.view()
        s = self._props_sheet
        if v is None or s is None or v.sheet() is not s:
            return
        ents = [s.entities[i] for i in self._props_ids if i in s.entities]
        if not ents:
            return
        if f.key in ("attr_TERM", "attr_TAG") and len(ents) == 1 and \
                not isinstance(value, ValueError):
            # (a terminal number its strip already holds: asked here, before the step starts,
            # not from inside it with the step half done; the owner, Dec 10 2026, the program
            # closing on them twice after choosing the next free number in this panel)
            value = self._terminal_asked(v.project, ents[0], f.key[5:], value)
            if value is None:
                self.props_fill()
                return
        try:
            if isinstance(value, ValueError):
                raise value
            why = f.refuse(ents, value) if f.refuse is not None else None
            if why:
                raise ValueError(why)
            taken = f.alone is not None and (f.put is None or len(ents) == 1) and \
                f.alone(ents[0], value) is not False
            if not taken:
                with v.project.edit("Properties: %s" % f.label) as ed:
                    s = s
                    for e in (f.order(ents, value) if f.order is not None else ents):
                        cur = s.entities.get(e.id)
                        if cur is not None:
                            f.put(ed, s, cur, value)
        except ValueError as ex:
            self._say("%s: %s" % (f.label, ex), 8000)
            self.statusBar().showMessage("%s: %s" % (f.label, ex), 8000)
        finally:
            self._terminal_settled = set()
        self.props_fill()

    def _terminal_asked(self, project, cur, k, value):
        """The value of attribute k (TERM, or TAG typed as TB1-4) to set on terminal cur once
        a number its strip already holds has been asked about (MainWindow.
        terminal_number_checked): the lowest free one, or as typed (noted in
        _terminal_settled, so the step doesn't ask again); None: cancelled."""
        from .strips import typed_terminal
        text = (value or "").strip()
        if k == "TAG" and M.caps_tagged(cur):
            text = text.upper()
        attrs = typed_terminal(project, cur, dict(cur.attrs, **{k: text}))
        got = self.terminal_number_checked(project, cur, attrs)
        if got is None:
            return None
        tag = (attrs.get("TAG") or "").strip().upper()
        num = (got.get("TERM") or "").strip()
        if num != (attrs.get("TERM") or "").strip():
            # (the lowest free number taken: typed as TB1-4, the tag carries it)
            return num if k == "TERM" else "%s-%s" % (attrs.get("TAG", "").strip(), num)
        self._terminal_settled = {(cur.id, tag, num)}
        return value
