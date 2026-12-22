"""Wire numbers (no Qt): the page number and a count on that page, one per connected group of
wires. The count has the project's digits (digits(), the setting "wire_digits"): two in a new
project (601, 602 on page 6), three (6001) or four (60001) once switched (set_digits; the owner,
Nov 30 2026: "Start at 2, ask for 3, then 4"). A project saved before 0.31 has no such setting
and keeps three digits (Project.from_dict). Numbering never gives a count that doesn't fit
(the 100th on a page with two digits would be 6100, read as page 61's): the group is left
unnumbered and its page kept in Project.wires_full, which the window asks about when the edit
ends (switch the project to the next digits?).

- A group is every wire joined end to end or end to middle (a T). A symbol's pins don't join
  wires: the number changes through a device or a terminal.
- Off-sheet connectors (blocks whose wiring is "link") with the same name join their wires
  into one group, whatever sheets they're on: it keeps the number of the sheet it starts on
  (the first in the project's order).
- Through a distribution block (wiring "distribution"), the wires on its other pins take the
  number of the wire on its first pin with A, B, C... added (6001A, 6001B... Z, AA, AB...).
- Numbers are given in each sheet's numbering order (wire_order: its own or the project's,
  across then down, down then across or along the wires) and kept: drawing more doesn't renumber what's there. A group without one takes the lowest
  free number of its page (deleted numbers come back). When two groups join, the lower
  number stays; when a group splits, the part later in order takes a new one. A number whose
  page isn't its group's page any more (the sheet was renumbered) follows, like device tags.
- A number typed by hand is locked (Wire.num_lock): numbering leaves it alone.
- Renumber sheet numbers the sheet's unlocked groups again, 01, 02... (001... with three
  digits) in order.

The number shows above the group's longest straight piece on each sheet it's on (labels()).
Project setting "wire_numbers" (on to start) turns all of it off.

- Project setting "wire_numbers_io" (off to start; the owner, 0.21: "wire numbers for wires
  connecting to a PLC input or output (not power) should have the option of being numbered
  according to its I/O point"): a group on a PLC module's input or output point (its terminal
  says IN n, OUT n or IN-n; not V, C, RTN) takes the point's address as its number, as a
  number typed would: the module's ADDRn (Import I/O list writes it), else "I:<slot>/<n>" or
  "O:<slot>/<n>" from its SLOT (a continued piece: its module's). A PLC input or PLC output
  point symbol's wire takes its ADDR. A locked number stays; no address, normal numbering.
"""

import math
import re
from functools import lru_cache

from . import geometry as G
from . import tags
from .fans import MARKER as FAN_MARKER
from .model import PAGE_RE, page_of, Text

TOL = 1e-6
_NUM = {w: re.compile(r"(%s)(\d{%d})([A-Z]*)" % (PAGE_RE, w)) for w in (2, 3, 4)}

# the project setting: the digits of a wire number's count on its page (2, 3 or 4)
DIGITS = "wire_digits"
WIDTHS = (2, 3, 4)


def digits(project):
    """The digits of a wire number's count in project: 2 (601 on page 6), 3 (6001) or 4
    (60001). A project without the setting (from before 0.31) has three: Project.from_dict
    sets it; anything else read is taken as three too."""
    w = project.settings.get(DIGITS, 3) if project is not None else 3
    return w if w in WIDTHS else 3


def enabled(project):
    return bool(project.settings.get("wire_numbers", True))


def by_io_address(project):
    """Wires on PLC input and output points numbered by the point's address (wire_numbers_io)."""
    return bool(project.settings.get("wire_numbers_io", False))


# a module's terminal text: its pin's name, then its point as Rockwell prints it, of any case:
# IN 0, OUT-3, In 0; an analog one's voltage or current terminal, V in 0+, I out 1+, VOUT-2,
# IOUT-2 (both the channel's point); never a return or common (V/I in 0-, i RTN-0, RTN OUT-0)
_IO_TEXT = re.compile(r"^(\S+)\s+(?:([VI]) ?)?(IN|OUT)[ -](\d+)\+?$", re.IGNORECASE)


def io_points(defn):
    """{pin name: ("I" or "O", point number)} of a PLC module's input and output points: the
    terminals whose text is "n  IN n", "n  OUT n", "n  IN-n", an analog channel's "n  V in
    n+", "n  IOUT-n" (_IO_TEXT; not V, C, RTN-n, power or common terminals). Empty for any
    other block."""
    if defn is None or defn.prefix != "PLC":
        return {}
    return point_terminals(defn)


def point_terminals(defn):
    """io_points of any block, a PLC one or not (Import I/O list reads a module's points)."""
    names = {p["name"] for p in defn.pins}
    out = {}
    for e in defn.entities:
        if isinstance(e, Text):
            m = _IO_TEXT.match(e.text.strip())
            if m and m.group(1) in names:
                out.setdefault(m.group(1), ("I" if m.group(3).upper() == "IN" else "O",
                                            int(m.group(4))))
    return out


def io_letters(defn):
    """{pin name: ("V" or "I", the other terminal's pin name)} of a PLC module's analog points
    whose channel has both a voltage and a current terminal (a 1756-OF8's VOUT-4 and IOUT-4,
    both channel 4's point): with wires on both, each takes its address and that letter,
    O:7/4V and O:7/4I (the owner, Dec 11 2026; a channel's return keeps a page number).
    Empty where a channel has one terminal."""
    if defn is None or defn.prefix != "PLC":
        return {}
    names = {p["name"] for p in defn.pins}
    seen = {}
    for e in defn.entities:
        if isinstance(e, Text):
            m = _IO_TEXT.match(e.text.strip())
            if m and m.group(1) in names and m.group(2):
                pt = (m.group(3).upper(), int(m.group(4)))
                seen.setdefault(pt, {}).setdefault(m.group(2).upper(), m.group(1))
    return {pin: (v, got["I" if v == "V" else "V"]) for got in seen.values() if len(got) == 2
            for v, pin in got.items()}


def io_page(project):
    """Wires numbered by a PLC address carry the page of the module's point in front, 6-O:7/4
    (wire_numbers_io_page, on to start; the owner, Dec 11 2026: "some way of knowing what page
    it was on")."""
    return bool(project.settings.get("wire_numbers_io_page", True))


def io_number(project, sheet, addr, letter=""):
    """The wire number of an address on sheet: the address and its letter (io_letters), the
    sheet's page in front when io_page."""
    a = addr + letter
    return "%s-%s" % (project.sheet_number(sheet), a) if io_page(project) else a


def is_io_point_symbol(defn):
    """A PLC input or PLC output point symbol (a PLC block with an ADDR attribute shown): the
    wire on its pin is numbered by its ADDR."""
    return defn is not None and defn.prefix == "PLC" and any(
        a["attr"] == "ADDR" for a in defn.attr_texts)


def io_address(kind, n, attrs, module=None):
    """The address of point n (kind "I" or "O") of a module whose attributes are attrs: its
    ADDRn as written, else kind:SLOT/n; a continued piece's from its module's attributes
    (module). "" without either."""
    for a in (attrs, module or {}):
        got = (a.get("ADDR%d" % n) or "").strip()
        if got:
            return got
    for a in (attrs, module or {}):
        slot = (a.get("SLOT") or "").strip()
        if slot:
            return "%s:%s/%d" % (kind, slot, n)
    return ""


def slotless(project):
    """The PLC modules [(sheet, module)] with a wire on an input or output point that has no
    address: no ADDRn on it and no SLOT on the module (nor on its module, a continued piece),
    so with wire_numbers_io its wires take page numbers (the owner, Dec 2 2026: PLC1503 and
    PLC1504 had no SLOT, and a new wire on one "took on the page number instead of the plc
    point"). Empty with wire_numbers_io off; kept until a sheet or the setting changes."""
    if not by_io_address(project):
        return []
    sig = tuple((s.uid, s.version) for s in project.sheets)
    got = getattr(project, "_slotless", None)
    if got is not None and got[0] == sig:
        return got[1]
    from . import tags
    devs = tags.devices(project)
    out = []
    for s in project.sheets:
        roots = None
        for ins in s.inserts():
            pts = io_points(ins.defn)
            if not pts:
                continue
            par = ins.attrs.get("PARENT", "") if ins.defn.role == "child" else ""
            module = devs[par][1].attrs if par in devs else None
            if roots is None:
                roots = _sheet_groups(s)
            wired = _pin_groups(s, ins, roots)
            if any(name in pts and rs and not io_address(pts[name][0], pts[name][1], ins.attrs,
                                                        module)
                   for name, rs in wired.items()):
                out.append((s, ins))
    project._slotless = (sig, out)
    return out


@lru_cache(maxsize=65536)
def split(num, width):
    """(page, count, suffix) of a wire number made as numbering makes them with width digits
    (the project's: digits()), or None."""
    m = _NUM[width].fullmatch(num or "")
    return (page_of(m.group(1)), int(m.group(2)), m.group(3)) if m else None


def make(page, count, suffix, width):
    return "%s%0*d%s" % (page, width, count, suffix)


def letters(i):
    """0 -> A, 25 -> Z, 26 -> AA, 27 -> AB..."""
    out = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        out = chr(65 + r) + out
    return out


def tap_suffix(style, i, depth=1):
    """What the i-th tap (from 0) adds to the number it taps, depth taps down (1: off a wire,
    2: off a tap...), in style "-1", "a" or "-a" (model.TAP_STYLES): the style's kind (a number,
    or lowercase letters) at depths 1, 3..., the other kind at 2, 4... (the owner, 0.22.4: "In
    addition to -1, can we add a, b, c, etc for wire taps? Also -a, -b, -c", alternating, in
    lowercase so a tap isn't taken for a distribution outlet's 6001A). Style -1: 6001-1, 6001-1a,
    6001-1a1; a: 6001a, 6001a1, 6001a1a; -a: 6001-a, 6001-a1, 6001-a1a."""
    numbers = (style == "-1") == (depth % 2 == 1)
    text = "%d" % (i + 1) if numbers else letters(i).lower()
    return ("-" if depth == 1 and style.startswith("-") else "") + text


# ---- groups ---------------------------------------------------------------------------------
class _Union:
    def __init__(self):
        self.up = {}

    def find(self, a):
        self.up.setdefault(a, a)
        while self.up[a] != a:
            self.up[a] = self.up[self.up[a]]
            a = self.up[a]
        return a

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.up[rb] = ra


def _touching(sheet, p):
    return sheet.query_point(p, TOL)


def _same_pt(p, q):
    return abs(p[0] - q[0]) <= TOL and abs(p[1] - q[1]) <= TOL


def _unit(p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]
    d = (dx * dx + dy * dy) ** 0.5
    return (dx / d, dy / d) if d > 1e-12 else None


def _legs(w, p):
    """The ways w leaves p (unit vectors), and how p is on w: "end", "corner" (one of its
    bends) or "middle" (along a straight piece)."""
    pts = w.points
    if _same_pt(p, pts[0]) or _same_pt(p, pts[-1]):
        seq = pts if _same_pt(p, pts[0]) else pts[::-1]
        for q in seq[1:]:
            u = _unit(p, q)
            if u is not None:
                return [u], "end"
        return [], "end"
    for q in pts[1:-1]:
        if _same_pt(p, q):
            k = next(i for i, r in enumerate(pts) if _same_pt(p, r))
            legs = [u for u in (_unit(p, pts[k - 1]), _unit(p, pts[k + 1])) if u is not None]
            return legs, "corner"
    for q, r in zip(pts, pts[1:]):
        if G.dist_to_segment(p, q, r) <= TOL:
            u = _unit(q, r)
            if u is not None:
                return [u, (-u[0], -u[1])], "middle"
    return [], "middle"


def _straight(u, v):
    return u[0] * v[0] + u[1] * v[1] < -0.999


def tap_at(sheet, a, p, b, runs_at=None):
    """a's end p, on wire b: is a tapped off b there? On b's middle, yes. On one of b's
    bends, unless a carries straight on from b's piece there (b then is the one turning off:
    both one run). End to end, a is a tap when two other ends there make a straight run
    through p and b is one of them (a bus ending at a drop and going on: the owner's
    drawing, 0.18.3, M207's L1). runs_at: a dict keeping the runs through each point found,
    for many questions about one sheet as it is (_meet)."""
    la, _ = _legs(a, p)
    lb, how = _legs(b, p)
    if how == "end" and a.pin_tap and not b.pin_tap:
        # (a double landing: the wire asked to be a tap of the one already on the pin; by the
        # wires alone, so what is kept of their connections stays right when the symbol
        # moves or goes)
        return True
    if how == "middle":
        return True
    if not la:
        return False
    if how == "corner":
        return not any(_straight(la[0], u) for u in lb)
    runs = None if runs_at is None else runs_at.get((p[0], p[1]))
    if runs is None:
        ends = []
        for o in _touching(sheet, p):
            if o.kind == "wire" and (_same_pt(p, o.points[0]) or _same_pt(p, o.points[-1])):
                got, _ = _legs(o, p)
                if got:
                    ends.append((o.id, got[0]))
        runs = [(x, y) for i, (x, u) in enumerate(ends) for y, v in ends[i + 1:]
                if _straight(u, v)]
        if runs_at is not None:
            runs_at[(p[0], p[1])] = runs
    if len(runs) != 1:
        return False
    return a.id not in runs[0] and b.id in runs[0]


def _adjacent(sheet, w, split_taps=False, tapped_out=None):
    """Ids of the wires w connects with: one whose middle or end w ends on, or one that ends
    on w (its middle or end). split_taps: a wire tapped off another (tap_at) is not joined to
    it (numbered apart: tap_numbers "suffix" or "own") unless it keeps that wire's number
    (same_num). tapped_out: a dict given {(tap id, tapped id): the tap's end there} of the
    taps kept apart, w's own and those off w. (A whole sheet's at once: _adjacency.)"""
    near = {}
    for p in (w.points[0], w.points[-1]):
        for o in _touching(sheet, p):
            if o is not w and o.kind == "wire" and o.touches(p, TOL):
                near[o.id] = o
    x0, y0, x1, y1 = w.bbox()
    for o in sheet.query((x0 - TOL, y0 - TOL, x1 + TOL, y1 + TOL)):
        if o is not w and o.kind == "wire" and o.id not in near and any(
                w.touches(q, TOL) for q in (o.points[0], o.points[-1])):
            near[o.id] = o
    out = set()
    for o in near.values():
        # (each place they meet: joined there unless one is tapped off the other; one end
        # joined and the other tapping is a tap too, the battery, 0.18.3, seed 37)
        pts = [p for p in (w.points[0], w.points[-1]) if o.touches(p, TOL)]
        pts += [q for q in (o.points[0], o.points[-1]) if w.touches(q, TOL) and
                not any(_same_pt(q, r) for r in pts)]
        (joined, taps_apart), = _meet(sheet, w, o, pts, (split_taps,), ({}, {}))
        if tapped_out is not None:
            for k, q in taps_apart:
                _note_tap(tapped_out, k, q)
        if joined:
            out.add(o.id)
    return out


def _meet(sheet, w, o, pts, modes, memo):
    """Wires w and o meeting at pts: for each mode (split_taps, as _adjacent's), (whether they
    are joined, [((tap id, tapped id), the tap's end)] of the taps kept apart there). memo:
    ({(wire id, x, y, wire id): tap_at's answer}, tap_at's runs_at), what other calls on the
    sheet as it is already worked out."""
    tapped, runs_at = memo

    def tap(a, p, b):
        k = (a.id, p[0], p[1], b.id)
        got = tapped.get(k)
        if got is None:
            got = tapped[k] = bool(tap_at(sheet, a, p, b, runs_at))
        return got
    w_end = [_same_pt(p, w.points[0]) or _same_pt(p, w.points[-1]) for p in pts]
    o_end = [_same_pt(p, o.points[0]) or _same_pt(p, o.points[-1]) for p in pts]
    res = []
    for split in modes:
        # (a's end p tapped off b, a with a number of its own: not one group for numbering,
        # the owner, 0.17.2)
        w_apart = w.own_num or (split and not w.same_num)
        o_apart = o.own_num or (split and not o.same_num)
        joined, notes = False, []
        for p, we, oe in zip(pts, w_end, o_end):
            tw = we and w_apart and tap(w, p, o)
            to = oe and o_apart and tap(o, p, w)
            # (kept at the tap's own end, not the point as the other wire has it: the two
            # can differ by a hair, and which is seen first depends on the order, seed 44)
            if tw:
                notes.append(((w.id, o.id), _own_end(w, p)))
            if to:
                notes.append(((o.id, w.id), _own_end(o, p)))
            if not tw and not to:
                joined = True
        res.append((joined, notes))
    return res


def _adjacency(sheet, cur, modes):
    """_adjacent of every wire of a sheet (cur: {id: wire}), for each mode (split_taps):
    [({wire id: ids it connects with}, {(tap id, tapped id): the tap's end})], the same as
    asking wire by wire, in a third of the time: each wire end's wires looked up once (for
    the wire ending there and for the wires it ends on), the taps worked out once for both
    modes and both wires of a pair (the first wire-group build of a sheet, 0.30.6: the
    terminal plan of 5,000 terminals read the 10,000 wires' groups afresh, 0.3 s)."""
    at = {}                     # wire id -> ({ids touching its first end}, {...its last end})
    on = {}                     # wire id -> [wires with an end on it]
    lookup, ents = sheet.index.query_point, sheet.entities      # (as _touching, by id)
    for i, w in cur.items():
        sets = []
        for p in (w.points[0], w.points[-1]):
            got = set()
            x, y = p[0], p[1]
            for j in lookup(p, TOL):
                o = cur.get(j)
                if o is None or j == i or o is not ents.get(j):
                    continue
                b = o.bbox()            # (most wires in the cells looked in are farther)
                if b[0] - TOL <= x <= b[2] + TOL and b[1] - TOL <= y <= b[3] + TOL and \
                        o.touches(p, TOL):
                    got.add(j)
                    on.setdefault(j, []).append(w)
            sets.append(got)
        at[i] = sets
    memo = ({}, {})
    res = [({}, {}) for _m in modes]
    for i, w in cur.items():
        mine = at[i]
        if not mine[0] and not mine[1] and i not in on:
            for adj, _pairs in res:     # (on its own: from a pin to a pin, most often)
                adj[i] = set()
            continue
        ends = (w.points[0], w.points[-1])
        near = {}
        for k in (0, 1):
            for j in mine[k]:
                near[j] = cur[j]
        for o in on.get(i, ()):
            near.setdefault(o.id, o)
        outs = [set() for _m in modes]
        for j, o in near.items():
            pts = [p for k, p in enumerate(ends) if j in mine[k]]
            theirs = at[j]
            pts += [q for k, q in enumerate((o.points[0], o.points[-1])) if i in theirs[k] and
                    not any(_same_pt(q, r) for r in pts)]
            for (joined, notes), out, (_adj, pairs) in zip(
                    _meet(sheet, w, o, pts, modes, memo), outs, res):
                for key, q in notes:
                    _note_tap(pairs, key, q)
                if joined:
                    out.add(j)
        for out, (adj, _pairs) in zip(outs, res):
            adj[i] = out
    return res


def _own_end(w, p):
    """w's end at p (within TOL)."""
    return w.points[0] if _same_pt(p, w.points[0]) else w.points[-1]


def _note_tap(found, k, p):
    """A tap (tap id, tapped id) at p kept, at the lower of its ends when both tap: the same
    whichever wire is looked at first."""
    p = tuple(p)
    q = found.get(k)
    if q is None or p < q:
        found[k] = p


def taps(sheet, w):
    """The wire w taps off (tap_at, at one of w's ends), or None."""
    for p in (w.points[0], w.points[-1]):
        for o in _touching(sheet, p):
            if o is w or o.kind != "wire" or o.id == w.id or not o.touches(p, TOL):
                continue
            if tap_at(sheet, w, p, o):
                return o
    return None


def pin_partner(sheet, w):
    """Another wire with an end on the same pin as one of w's ends (a double landing), or
    None."""
    from .wires import pins_on
    for p in (w.points[0], w.points[-1]):
        if not pins_on(sheet, p):
            continue
        for o in _touching(sheet, p):
            if o is not w and o.kind == "wire" and o.id != w.id and \
                    (_same_pt(p, o.points[0]) or _same_pt(p, o.points[-1])):
                return o
    return None


def wire_choice(w):
    """How a wire is numbered by its own choice, as the Wire number window says it: "own" a
    number of its own, "same" the number of the wire it taps, "term" from the terminal it
    leaves, "" as the project says."""
    return "own" if w.own_num else "same" if w.same_num else "term" if w.from_term else ""


def terminal_left(sheet, w):
    """(the terminal's name, TB903-1, the number of a wire on its other side, "" when none,
    and the terminal's own way of numbering them, Insert.wire_nums) of a terminal symbol a wire
    has an end on, for the Wire number window's choice of how a wire leaving a terminal is
    numbered; None when neither end is on one."""
    from .pull import is_terminal
    from .reports import pole_numbers, terminal_poles
    from .wires import pins_on
    for p in (w.points[0], w.points[-1]):
        for ins, pin in pins_on(sheet, p):
            if ins.defn is None or ins.defn.kind != "symbol" or not is_terminal(ins):
                continue
            poles = terminal_poles(ins)
            nums = pole_numbers(ins) if len(poles) > 1 else [
                (ins.attrs.get("TERM") or "").strip()]
            k = next((i for i, pole in enumerate(poles) if pin in pole), None)
            if k is None:
                continue
            term = (nums[k] if k < len(nums) else "") or ""
            tag = (ins.attrs.get("TAG") or "").strip()
            name = "%s-%s" % (tag, term) if tag and term else tag or term or "the terminal"
            at = dict(ins.pin_points())
            other = ""
            for n in poles[k]:
                if n is None or n not in at:
                    continue
                for o in _touching(sheet, at[n]):
                    if o.kind == "wire" and o.id != w.id and o.num and o.num != w.num and \
                            (_same_pt(at[n], o.points[0]) or _same_pt(at[n], o.points[-1])):
                        other = other or o.num
            return name, other, ins.wire_nums
    return None


def tap_mode(project):
    """How a wire tapped off another is numbered: "same", "suffix" or "own"."""
    m = project.settings.get("tap_numbers", "same")
    return m if m in ("same", "suffix", "own") else "same"


TERMINAL_MODES = ("jumpered", "suffix", "own")
# (a terminal's own: as the project (""), and "count", off the feeding wire with -1, -2...)
TERMINAL_OWN_MODES = ("count", "suffix", "own")


def terminal_mode(project):
    """How a wire leaving a terminal is numbered: "jumpered" (off the wire feeding terminals
    jumpered together, -1, -2..., a number of its own off any other: the owner, Dec 11 2026,
    "the ones that need to have the -1, -2, etc are the ones that are jumpered together to make
    a bus"), "suffix" (the feeding wire's number and the terminal's, 8012-1) or "own" (a number
    of its own)."""
    m = project.settings.get("terminal_numbers", "own")
    return m if m in TERMINAL_MODES else "own"


def terminal_numbering(project, ins):
    """How a terminal numbers the wires leaving it: its own (Insert.wire_nums: "count",
    "suffix" or "own"), else the project's (terminal_mode)."""
    return ins.wire_nums or terminal_mode(project)


def kept_jumpers(project):
    """{(strip key, terminal number): (strip key, jumper index)} of the jumpers Terminal
    strips keeps (strips.layout): terminals jumpered together in line, for "jumpered" and
    "count" numbering."""
    from .strips import SETTING
    out = {}
    for key, lay in (project.settings.get(SETTING) or {}).items():
        if not isinstance(lay, dict):
            continue
        for j, g in enumerate(lay.get("jumpers") or ()):
            for n in g or ():
                out[(key, str(n))] = (key, j)
    return out


def _terminal_poles(sheet, ins, roots):
    """[([sheet-local group roots], the pole's terminal number)] of a terminal's poles (a
    two-pin terminal one, a block of several one each): the wires on its pins, a pole's groups
    together, those with any (one alone: a terminal jumpered to the one it is fed on)."""
    from .reports import pole_numbers, terminal_poles
    at = _pin_groups(sheet, ins, roots)
    out = []
    poles = terminal_poles(ins)
    nums = pole_numbers(ins) if len(poles) > 1 else [(ins.attrs.get("TERM") or "").strip()]
    for (a, b), num in zip(poles, nums + [""] * len(poles)):
        rs = []
        for n in (a, b):
            for r in at.get(n, ()) if n else ():
                if r not in rs:
                    rs.append(r)
        if rs:
            out.append((rs, (num or "").strip()))
    return out


def _through_terminal(sheet, ins, roots):
    """([run's roots], [branch's roots]) of a strip's terminal (two pins) with a wire running
    on through one of its pins (the pin on its middle: a bus stretched through it, the owner,
    Dec 11 2026), the wires on its other pin the branch; else None. As on a junction, the run
    feeds it and the branch leaves it, whatever the numbering order says (the bus's far end
    would else put it after the branch, and the bus take the terminal's number)."""
    from .wires import terminal_middle
    if terminal_middle(ins) is None:
        return None
    pts = ins.pin_points()
    for j, (_n, q) in enumerate(pts):
        run = [roots[o.id] for o in wires_on(sheet, q) if o.id in roots and
               not any(abs(e[0] - q[0]) <= 1e-6 and abs(e[1] - q[1]) <= 1e-6
                       for e in (o.points[0], o.points[-1]))]
        if not run:
            continue
        other = pts[1 - j][1]
        branch = [roots[o.id] for o in wires_on(sheet, other) if o.id in roots]
        run = list(dict.fromkeys(run))
        branch = [r for r in dict.fromkeys(branch) if r not in run]
        return (run, branch) if branch else None
    return None


def _junction_terminal(sheet, ins, roots):
    """([run's roots], [branch's roots]) of a strip's terminal on a junction (strips.
    junction_sides: the run in, the branch out), or None."""
    from .strips import junction_sides
    got = junction_sides(sheet, ins)
    if got is None:
        return None
    run, branch = ([], [])
    for out, (_pin, ws) in zip((run, branch), got):
        for w in ws:
            r = roots.get(w.id)
            if r is not None and r not in out:
                out.append(r)
    return (run, branch) if run and branch else None


def _sheet_groups(sheet, split_taps=False):
    """Wires of one sheet joined end to end / end to middle: {wire id: root id} (kept per
    sheet version). Which wires connect is kept per sheet and brought up to date for the
    wires an edit added, changed or removed only (entities are values: a changed wire is a
    new object), so an edit on a big sheet doesn't measure every wire again."""
    sfx = "_split" if split_taps else ""
    got = getattr(sheet, "_wire_groups" + sfx, None)
    if got is not None and got[0] == sheet.version:
        return got[1]
    cur = {w.id: w for w in sheet.wires()}
    st = getattr(sheet, "_wire_adj" + sfx, None)
    if st is None:
        # (the other way of joining taps worked out with it, when it hasn't been yet: the
        # wire numbers ask for one, a terminal's or a pull list's wires the other, and most of
        # the work is the same; brought up to date edit by edit as this one is)
        other = "" if split_taps else "_split"
        both = getattr(sheet, "_wire_adj" + other, None) is None
        got = _adjacency(sheet, cur, (split_taps, not split_taps) if both else (split_taps,))
        adj, pairs = got[0]
        if both:
            setattr(sheet, "_wire_adj" + other, (cur,) + got[1])
    else:
        old, adj, pairs = st
        # (a wire whose points are the same, its number changed say, connects the same)
        stale = [i for i, w in cur.items() if old.get(i) is not w and
                 (old.get(i) is None or old[i].points != w.points or
                  old[i].own_num != w.own_num or old[i].same_num != w.same_num or
                  old[i].pin_tap != w.pin_tap)]
        stale += [i for i in old if i not in cur]
        # (and the wires ending where they end, before and after: whether a drop there is a
        # tap depends on every end there, a run straight through; tap_at)
        more = set()
        for i in stale:
            for x in (old.get(i), cur.get(i)):
                if x is None:
                    continue
                for q in (x.points[0], x.points[-1]):
                    more.update(o.id for o in _touching(sheet, q)
                                if o.kind == "wire" and o.id in cur)
        have = set(stale)
        stale += [i for i in more if i not in have]
        for i in stale:
            for n in adj.pop(i, ()):
                ns = adj.get(n)
                if ns is not None:
                    ns.discard(i)
        if pairs and stale:
            gone = set(stale)
            for k in [k for k in pairs if k[0] in gone or k[1] in gone]:
                del pairs[k]
        for i in stale:
            w = cur.get(i)
            if w is None:
                continue
            a = _adjacent(sheet, w, split_taps, pairs)
            adj[i] = a
            for n in a:
                adj.setdefault(n, set()).add(i)
    setattr(sheet, "_wire_adj" + sfx, (cur, adj, pairs))
    out = {}
    for i in cur:                       # (each group named by its lowest wire id)
        if i in out:
            continue
        comp, todo = [i], [i]
        out[i] = i
        while todo:
            for n in adj.get(todo.pop(), ()):
                if n not in out:
                    out[n] = i
                    comp.append(n)
                    todo.append(n)
        root = min(comp)
        if root != i:
            for n in comp:
                out[n] = root
    setattr(sheet, "_wire_groups" + sfx, (sheet.version, out))
    return out


def _pole(pin):
    """The phase a power distribution block's pin is on (L1, T1: 1), or 0."""
    t = str(pin or "")
    return int(t[1:]) if len(t) >= 2 and t[0] in "LT" and t[1:].isdigit() else 0


def _outlet(ins):
    """An outlet's number on its block (OUTLET 3: 3), or 0 while it has none."""
    v = (ins.attrs.get("OUTLET", "") or "").strip()
    return int(v) if v.isdigit() else 0


def _pin_wires(sheet, ins, roots):
    """{pin name: sheet-local group root} of the wires ending on each of the symbol's pins
    (the first group on a pin: _pin_groups has them all)."""
    return {name: rs[0] for name, rs in _pin_groups(sheet, ins, roots).items()}


def wires_on(sheet, p):
    """The wires touching point p (a pin), in one order whatever order the sheet's index
    keeps them in: those ending at p first, then by id. (A connector's pin on one wire's end
    and another's middle: the numbering and the cross-references take the same wire, the one
    ending there; the battery, 0.32, seed 6104: the source's number on one, the
    cross-reference read from the other.)"""
    got = [o for o in _touching(sheet, p)
           if getattr(o, "kind", "") == "wire" and o.touches(p, TOL)]
    got.sort(key=lambda o: (not (_same_pt(o.points[0], p) or _same_pt(o.points[-1], p)), o.id))
    return got


def _pin_groups(sheet, ins, roots):
    """{pin name: [sheet-local group roots]} of the wires on each of the symbol's pins, every
    group once (a pin doesn't join wires: two wires on one terminal are two groups)."""
    out = {}
    for name, p in ins.pin_points():
        for o in wires_on(sheet, p):
            if o.id in roots:
                got = out.setdefault(name, [])
                if roots[o.id] not in got:
                    got.append(roots[o.id])
    return out


def wire_order(project, sheet):
    """The numbering order wire numbers take on a sheet: the tags' (Project.number_order: the
    sheet's own or the project's), or across and down when the sheet (or, as it says, the
    project) has them not follow it."""
    how = project.number_order(sheet)
    follow = sheet.wire_order_tags
    if follow is None:
        follow = bool(project.settings.get("wire_order_tags", True))
    if follow or how != "wires":
        return how
    return "across"


def _summary(sheet, how, taps_mode, width, term_mode="own"):
    """What numbering needs to know of one sheet, kept until the sheet changes: its local
    groups {root: (sort key, [wires], [numbers], locked number or None)}, its off-sheet
    connectors' groups [(name, root)], its distribution blocks [(input root, [output
    roots])], its taps [(tapped root, tap root, sort key of where it taps)] (tap_numbers
    "suffix": numbered from the wire they tap) and, terminal_numbers "suffix", its terminals'
    poles [([roots on the pole], sort key of the terminal)] (numbered from the wire feeding
    it)."""
    sig = (sheet.version, how, sheet.size, sheet.cols, sheet.rows,
           sheet.col_start, sheet.row_start, sheet.number_from, taps_mode, width, term_mode)
    got = getattr(sheet, "_num_summary", None)
    if got is not None and got[0] == sig:
        return got[1]
    roots = _sheet_groups(sheet, taps_mode != "same")
    zsig = sig[1:] + (sheet.scale, sheet.reserve, sheet.rotation) + (
        (sheet.version,) if how == "wires" else ()) + (
        tuple((lad.a, lad.b, lad.rungs, lad.spacing) for lad in sheet.ladders())
        if how == "down" else ())       # (down then across goes down each ladder: 0.37.5)
    cache = getattr(sheet, "_num_keys", None)
    if cache is None or cache[0] != zsig:
        cache = sheet._num_keys = (zsig, {})
    known = cache[1]
    key = tags.order_key(sheet, how)
    local = {}
    for w in sheet.wires():
        r = roots[w.id]
        q = min(w.points[0], w.points[-1])
        k = known.get(q)
        if k is None:
            k = known[q] = key(q)
        g = local.get(r)
        if g is None:
            local[r] = [k, [w], set(), None]
        else:
            if k < g[0]:
                g[0] = k
            g[1].append(w)
        g = local[r]
        if w.num:
            g[2].add(w.num)
            if w.num_lock and g[3] is None:
                g[3] = w.num
    count = (lambda n: _count(n, width))
    local = {r: (g[0], g[1], sorted(g[2], key=count), g[3]) for r, g in local.items()}
    links, dists, named, unnamed = [], [], [], []
    pdbs = []                   # (power distribution blocks: [(DEV or PARENT, outlet, {pole: root})])
    ios = []                    # (PLC points: [(root, kind, point, attrs, PARENT, V or I)]; point None: its ADDR)
    mods = []                   # (PLC modules: [(DEV, attrs)], for their continued pieces)
    terms = []                  # (terminals' poles, numbered from the terminal by the project,
    #                             the terminal or a wire on the sheet: [([roots], None, its
    #                             number, sort key, "suffix" or "own": the terminal's own or
    #                             the project's)]; on a junction ([run's], [branch's], ...))
    want_terms = term_mode != "own" or any(w.from_term for w in sheet.wires())
    from .pull import is_terminal
    from .strips import TAG_KEY, key_of
    for ins in sheet.inserts():
        d = ins.defn
        if d is not None and d.prefix == "PLC":
            _plc_summary(sheet, ins, roots, ios, mods)
        if d is not None and d.kind == "symbol" and (
                want_terms or ins.wire_nums in ("suffix", "count")) and is_terminal(ins):
            jt = _junction_terminal(sheet, ins, roots) or _through_terminal(sheet, ins, roots)
            got = [(jt[0], jt[1], (ins.attrs.get("TERM") or "").strip())] if jt else [
                (rs, None, num) for rs, num in _terminal_poles(sheet, ins, roots)]
            if got:
                q = ins.pos
                k = known.get(q)
                if k is None:
                    k = known[q] = key(q)
                tm = ins.wire_nums or term_mode
                # (the keys its strip keeps its jumpers by: its strip device's, else its tag's)
                keys = (key_of(ins),
                        TAG_KEY + (ins.attrs.get("TAG") or "").strip().upper())
                terms += [(rs, br, num, k, tm, keys) for rs, br, num in got]
        if d is None or not d.wiring:
            continue
        at = _pin_wires(sheet, ins, roots)
        if d.wiring == "pdb":
            # (a 3-pole power distribution block, PDB1, its phases in, or one of its outlets,
            # PDB1-1..., its phases out: each outlet's wires take their phase's number with a
            # letter, the outlet's own: the owner, "append A-Z on each child wire")
            poles = {_pole(n): r for n, r in at.items() if _pole(n)}
            if d.role == "child":
                pdbs.append((ins.attrs.get("PARENT", ""), _outlet(ins), poles))
            else:
                pdbs.append((ins.attrs.get("DEV", ""), None, poles))
            continue
        if d.wiring == "link":
            name = ins.attrs.get("TAG", "").strip().upper()
            if name:
                links += [(name, r) for r in at.values()]
                named.append((name, ins.id, d.name, tuple(at.values())))
            elif d.name == ARROWS[0] and at:
                # (a source arrow with no name on a wire: named by its wire's number, sync)
                unnamed.append((ins.id, tuple(at.values())))
        elif d.wiring == "distribution" and d.pins and d.pins[0]["name"] in at:
            dists.append((at[d.pins[0]["name"]],
                          [at[p["name"]] for p in d.pins[1:] if p["name"] in at]))
    tapl = []
    if taps_mode == "suffix":
        # (the taps kept apart, found with the wires' connections: only the wires an edit
        # touched are looked at again; one per tap, off the lowest id it taps)
        ws = sheet.entities
        one = {}
        for (a, b), q in sheet._wire_adj_split[2].items():
            if a in roots and b in roots and (a not in one or b < one[a][0]):
                one[a] = (b, q)
        for a, (b, q) in one.items():
            if ws[a].own_num or roots[a] == roots[b]:
                continue                # (a number of its own, asked for: not from the wire)
            k = known.get(q)
            if k is None:
                k = known[q] = key(q)
            tapl.append((roots[b], roots[a], k))
    out = (local, links, dists, tapl, named, pdbs, ios, mods, unnamed, terms)
    sheet._num_summary = (sig, out)
    return out


def _plc_summary(sheet, ins, roots, ios, mods):
    """A PLC block's points with a wire on them (ios) and, a module, its DEV (mods)."""
    d = ins.defn
    pts = io_points(d)
    if pts and d.role != "child" and ins.attrs.get("DEV"):
        mods.append((ins.attrs["DEV"], ins.attrs))
    point = is_io_point_symbol(d)
    if not pts and not point:
        return
    # (every wire on a point, not the first only: a second wire on IN 6 kept a page number,
    # the battery, seed 435)
    letters = io_letters(d) if pts else {}
    on = _pin_groups(sheet, ins, roots)
    for name, rs in on.items():
        for r in rs:
            if point:
                ios.append((r, "", None, ins.attrs, "", ""))
            elif name in pts:
                kind, n = pts[name]
                ios.append((r, kind, n, ins.attrs,
                            ins.attrs.get("PARENT", "") if d.role == "child" else "",
                            letters[name][0] if name in letters and on.get(letters[name][1])
                            else ""))


def _count(num, width):
    got = split(num, width)
    return got[1] if got else 0


def groups(project):
    """({group key: [(sheet, wire)...]}, distribution links [(input group, [output groups in
    pin order])]) of the whole project."""
    gs, _info, dist, _taps, _names = _assemble(project)
    return {k: [(s, w) for s, ws in nodes for w in ws] for k, nodes in gs.items()}, dist


def _assemble(project):
    """_assemble_all without the PLC points' addresses."""
    return _assemble_all(project)[:5]


def _assemble_all(project):
    """Local groups joined across sheets by off-sheet connectors: {group key: [(sheet,
    [wires])]}, {group key: [home order, page sheet, numbers, locked]}, distribution links,
    taps [(tapped group, tap group, (sheet index, sort key))], off-sheet connectors {name:
    [group key or None, [(sheet, connector id, block name, on a wire)]]}, and {group key:
    [addresses of the PLC points it is on]} (wire_numbers_io)."""
    u = _Union()
    names = {}
    named = {}
    src_at = []
    sums = []
    unnamed = []
    plc_points, modules = [], {}
    mode = tap_mode(project)
    tmode = terminal_mode(project)
    width = digits(project)
    count = (lambda n: _count(n, width))
    every = []
    for i, s in enumerate(project.sheets):
        local, _links, dists, tapl, ins_named, pdbs, ios, mods, nameless, terms = _summary(
            s, wire_order(project, s), mode, width, tmode)
        unnamed += [(s, iid, (s.id, rs[0])) for iid, rs in nameless]
        sums.append((i, s, local, dists, tapl, pdbs, terms))
        plc_points += [(s,) + t for t in ios]
        for dev, attrs in mods:
            modules.setdefault(dev, attrs)
        every += [(i, s, local, t) for t in ins_named]
    # (a wire has one source arrow: a second source of a name on a wire of its own is one
    # whose name went stale, a copy's of 0.30.7 and before, the owner's photo, 0.30.8: it
    # doesn't join its wire to the first's, and is named by its own wire's number as one
    # with no name, _name_unnamed; the one that keeps the name is the one on a wire whose
    # number was typed as it, else the first in numbering order)
    sources = {}
    # (a source on a wire that a destination of its name is on too carries the wire on to
    # the next sheet, a chain: not a second source)
    chain = {(name, (s.id, r)) for i, s, local, (name, iid, block, rs) in every
             if block == ARROWS[1] for r in rs}
    for i, s, local, (name, iid, block, rs) in every:
        if block == ARROWS[0] and rs and (name, (s.id, rs[0])) not in chain:
            r = rs[0]
            typed = r in local and (local[r][3] or "").strip().upper() == name
            sources.setdefault(name, []).append(
                ((not typed, i, local[r][0] if r in local else ()), (s.id, r), s, iid))
    stale = {}
    for name, got in sources.items():
        if len({n for _k, n, _s, _i in got}) < 2:
            continue
        got.sort(key=lambda t: t[0])
        keep = got[0][1]
        for _k, node, sh, iid in got[1:]:
            if node != keep:
                stale[(sh.id, iid)] = (sh, node, keep)
    for i, s, local, (name, iid, block, rs) in every:
        if (s.id, iid) in stale:
            continue
        for r in rs:
            names.setdefault(name, []).append((s.id, r))
    for nodes in names.values():
        for n in nodes[1:]:
            u.join(nodes[0], n)
    find = (lambda n: u.find(n) if n in u.up else n)
    for key, (sh, node, keep) in list(stale.items()):
        if find(node) == find(keep):
            # (its wire one with the first's all the same, through other arrows: one wire,
            # its name not stale)
            del stale[key]
        else:
            unnamed.append((sh, key[1], node))
    for i, s, local, (name, iid, block, rs) in every:
        if (s.id, iid) in stale:
            continue
        named.setdefault(name, []).append((s, iid, block, bool(rs)))
        if block == ARROWS[0]:
            for r in rs:
                if r in local:
                    src_at.append(((s.id, r), (i, local[r][0]), s))
    gs, info = {}, {}
    locks = {}                                  # group -> [(sheet, its locked number)]
    for i, s, local, _d, _t, _p, _x in sums:
        for r, (k, ws, nums, locked) in local.items():
            g = find((s.id, r))
            gs.setdefault(g, []).append((s, ws))
            if locked:
                locks.setdefault(g, []).append((s, (s.id, r), locked))
            order = (i, k)
            cur = info.get(g)
            if cur is None:
                info[g] = [order, s, list(nums), locked]
            else:
                if order < cur[0]:
                    cur[0], cur[1] = order, s
                cur[2] = sorted(set(cur[2]) | set(nums), key=count)
                cur[3] = cur[3] or locked
    # a wire carried on by arrows is numbered where its source arrow is, whatever sheet its
    # destinations are on: the destinations follow the source (the owner, 0.18.6: "Only
    # sources should follow the wire number. Destination need to follow their source")
    home = {}
    for node, order, s in src_at:
        g = find(node)
        if g in info and (g not in home or order < home[g][0]):
            home[g] = (order, s, node)
    # (the wires destination arrows are on)
    dst_at = {(s.id, r) for _i, s, _l, (_n, _d, block, rs) in every if block == ARROWS[1]
              for r in rs}
    for g, (order, s, node) in home.items():
        info[g][0], info[g][1] = order, s
        # (and only a number locked on the source's page holds it: one locked on a
        # destination's wire, before the arrows joined them, doesn't take the source's wire
        # over; the source gets a number of its own page and its destinations follow, the
        # owner, 0.19.11: "it defaulted to a page 11, which it should never do. It is the
        # source, so it should have defaulted to another number for page 2"; the source's own
        # wire's first, and never one on a destination's wire on the source's page either,
        # whichever numbering met first, 0.30.9: "Destination arrows and wire numbers need to
        # always get their numbers from their sources")
        here = [(at, n) for ls, at, n in locks.get(g, ()) if ls is s and
                (at == node or at not in dst_at)]
        info[g][3] = next((n for at, n in here if at == node), here[0][1] if here else None)
    dist, tapped = [], []
    feeds, outlets = {}, {}
    term_at = []
    for i, s, local, dists, tapl, pdbs, terms in sums:
        for a, bs in dists:
            dist.append((find((s.id, a)), [find((s.id, b)) for b in bs]))
        for a, b, k in tapl:
            tapped.append((find((s.id, a)), find((s.id, b)), (i, k)))
        term_at += [(i, s, local) + t for t in terms]
        for dev, n, poles in pdbs:
            if not dev:
                continue
            got = {j: find((s.id, r)) for j, r in poles.items()}
            if n is None:
                feeds.setdefault(dev, got)
            elif n > 0:
                outlets.setdefault(dev, {}).setdefault(n, got)
    for dev, ins in feeds.items():
        outs = outlets.get(dev, {})
        top = max(outs) if outs else 0
        for j, g in ins.items():
            # (outlet n's wire on phase j: the phase's number and the n-th letter, whatever
            # outlets are left out; None where outlet n has no wire there)
            dist.append((g, [outs.get(n, {}).get(j) for n in range(1, top + 1)]))
    if term_at:
        _terminal_outputs(term_at, find, info, dist, tapped, kept_jumpers(project))
    conns = {name: [find(names[name][0]) if name in names else None, ends]
             for name, ends in named.items()}
    io = {}
    for s, r, kind, n, attrs, parent, letter in plc_points:
        if n is None:
            a = (attrs.get("ADDR") or "").strip()
        else:
            a = io_address(kind, n, attrs, modules.get(parent) if parent else None)
        if a:
            a = io_number(project, s, a, letter)
        g = find((s.id, r))
        if a and g in info and a not in io.get(g, ()):
            io.setdefault(g, []).append(a)
    unnamed = [(s, iid, find(node)) for s, iid, node in unnamed]
    return gs, info, dist, tapped, conns, io, unnamed


# ---- numbered by device (a wire layer's Named by device) ----------------------------------------
# between the two devices' tags of a cable joining two (VFD201 / VFD202)
TAG_SEP = " / "
# in a project with no device called a switch (SWITCH_WORD), a device with this many cables of
# such layers is a hub (an Ethernet switch): a cable to it is named by the device at its other
# end alone
HUB_CABLES = 3
# a device whose block, its description or its DESC attribute says "switch" with a network
# word (Ethernet, network, managed, port...) is an Ethernet switch (the owner, Dec 10 2026: a
# PLC with three cables counted as one, and its cable to the switch read ETH102 / PLC1401,
# "Eth shouldn't be on there"); "switch" alone would take a limit or selector switch for one
SWITCH_WORD = re.compile(r"\bswitch(es)?\b", re.I)
NETWORK_WORD = re.compile(r"\b(ethernet|network|managed|unmanaged|ports?|poe|lan)\b", re.I)


def tag_named(project, w):
    """Is the wire w named by device: its own Named by device (Wire.by_device), else its
    layer's (Layer.tag_numbers)?"""
    if w.by_device is not None:
        return w.by_device
    lay = project.layers.get(w.layer)
    return lay is not None and lay.tag_numbers


def cable_named(project, ws):
    """Is the cable of wires ws named by device: a wire of it set to No makes it No, one set
    to Yes Yes (Properties, Named by device), else any of its wires' layers'."""
    own = [w.by_device for w in ws if w.by_device is not None]
    if own:
        return all(own)
    return any(tag_named(project, w) for w in ws)


def is_switch(ins):
    """Is the device of this insert an Ethernet switch (SWITCH_WORD and NETWORK_WORD in its
    block's name, description and DESC attribute: 16-Port Ethernet Switch, Switch 16-port)?"""
    d = ins.defn
    words = " ".join(t or "" for t in (ins.block, d.description if d is not None else "",
                                      ins.attrs.get("DESC") or ""))
    return SWITCH_WORD.search(words) is not None and NETWORK_WORD.search(words) is not None


def end_devices(sheet, w):
    """[(0 or -1: which end of wire w, the insert whose pin that end is on)]."""
    out = []
    for i in (0, -1):
        q = w.points[i]
        for o in sheet.query_point(q, TOL):
            if o.kind == "insert" and o.defn is not None and o.defn.pins and \
                    any(_same_pt(pq, q) for _n, pq in o.pin_points()):
                out.append((i, o))
                break
    return out


def device_ends(project, gs, switches=None):
    """{group: [the tags of the devices it lands on, in the order met]} of the groups (gs, as
    _assemble_all gives them) named by device (cable_named). A contact, port or footprint
    carries its device's tag: its tag is the device's. switches: a set the tags of the
    switches among them (is_switch) are added to."""
    from . import pull
    out = {}
    seen = {}
    for g, nodes in gs.items():
        if not cable_named(project, [w for _s, ws in nodes for w in ws]):
            continue
        tags = []
        for s, ws in nodes:
            if s.id not in seen:
                seen[s.id] = (pull._sheet_landings(s), _sheet_groups(s))
            table, roots = seen[s.id]
            for r in sorted({roots[w.id] for w in ws}):
                for ins, _pin in table.get(r, ()):
                    t = (ins.attrs.get("TAG") or "").strip()
                    if t and switches is not None and is_switch(ins):
                        switches.add(t)
                    if t and t not in tags:
                        tags.append(t)
        out[g] = tags
    return out


def device_numbers(project, gs, fixed, info):
    """{group: its number} of the groups on layers named by device (the owner, Dec 10 2026: the
    team marked each drive's Ethernet cable with the drive's tag at both ends, "I actually
    like that idea"), those with a locked number (fixed) left out:
    - a cable on one device, or from one to a switch, takes the device's tag: VFD201. A switch
      is a device called one (is_switch); in a project with none, a device with HUB_CABLES or
      more such cables;
    - a cable between two devices that aren't hubs (drives in a daisy chain or a ring), or
      two hubs, takes both: VFD201 / VFD202, each end shown with its own device first
      (labels);
    - a cable on no device numbers as any other wire.
    The same number for two cables (a drive with two cables to the switch): -1, -2 after it, in
    numbering order."""
    switches = set()
    ends = device_ends(project, gs, switches)
    count = {}
    for tags in ends.values():
        for t in tags:
            count[t] = count.get(t, 0) + 1
    names = {}
    from .pull import _natural
    for g in sorted(ends, key=lambda g: info[g][0]):
        tags = ends[g]
        if g in fixed or not tags:
            continue
        if len(tags) == 1:
            names[g] = tags[0]
            continue
        plain = [t for t in tags if t not in switches] if switches else \
            [t for t in tags if count[t] < HUB_CABLES]
        if len(plain) == 1:
            names[g] = plain[0]
        else:
            two = sorted(plain if len(plain) >= 2 else tags, key=_natural)[:2]
            names[g] = TAG_SEP.join(two)
    taken = set(fixed.values())
    by = {}
    for g, n in names.items():
        by.setdefault(n, []).append(g)
    out = {}
    for n, groups in by.items():
        if len(groups) == 1 and n not in taken:
            out[groups[0]] = n
            continue
        k = 0
        for g in groups:
            k += 1
            while "%s-%d" % (n, k) in taken:
                k += 1
            out[g] = "%s-%d" % (n, k)
    return out


def end_label(num, tag):
    """A cable's number as shown at its end on the device tagged tag: that device first
    (VFD202 / VFD201 at VFD202's end of VFD201 / VFD202), or num as it is."""
    parts = num.split(TAG_SEP)
    if len(parts) != 2:
        return num
    a, b = parts
    rest = ""
    m = re.match(r"^(.*?)(-\d+)$", b)
    if m is not None:
        b, rest = m.group(1), m.group(2)
    if tag == b:
        return b + TAG_SEP + a + rest
    return num


# ---- numbering -------------------------------------------------------------------------------
def io_numbers(io, fixed, info):
    """{group: its number} of the groups on PLC points (io: {group: [addresses]}), those with
    a locked number (fixed) left out: an address of its points, as a number typed would be.
    A group on one point takes its address. A group on two or more takes the first, in
    sorted order, that no other group has taken (its number from before when that is one of
    them), the groups with fewer points choosing first: a wire on I:7/2 and I:7/3 beside
    one on I:7/2 alone is I:7/3, not a second I:7/2 (the battery, seed 30: two such wires
    both took I:7/2). Two groups with no other choice (two modules both slot 3, two wires
    on one terminal) both take it and dupes.py flags them: never joined."""
    used = set(fixed.values())
    out = {}
    for g in sorted((g for g in io if g not in fixed),
                    key=lambda g: (len(io[g]), info[g][0])):
        addrs = sorted(io[g])
        free = [a for a in addrs if a not in used]
        had = [n for n in info[g][2] if n in free]
        out[g] = had[0] if had else free[0] if free else addrs[0]
        used.add(out[g])
    return out


def link_to(sheet, src):
    """A destination arrow's link to the source arrow it was paired with: "sheet id:id"."""
    return "%s:%s" % (sheet.id, src.id)


def linked_source(project, dest):
    """(sheet, source arrow) a destination arrow was paired with by hand (its FROM: List..., Pick
    on drawing, or Comes from in its attributes), or None: not linked, or that source arrow is
    gone (the link is lost only with it; the owner, 0.19.11: "I would want it to be locked to
    the wire I chose. And the only way it would lose it is if I deleted the wire")."""
    got = (dest.attrs.get("FROM") or "").split(":")
    if len(got) != 2:
        return None
    try:
        sid, iid = int(got[0]), int(got[1])
    except ValueError:
        return None
    sh = project.sheet_by_id(sid)
    src = sh.entities.get(iid) if sh is not None else None
    if src is None or getattr(src, "block", None) != ARROWS[0]:
        return None
    return sh, src


def follow_links(ed, project):
    """Destination arrows linked to a source arrow take its name (the wire's number), whatever
    it becomes: a renumbered wire keeps its linked destinations. How many it renamed."""
    moved = 0
    for s in project.sheets:
        for d in list(s.inserts()):
            if d.block != ARROWS[1] or not d.attrs.get("FROM"):
                continue
            got = linked_source(project, d)
            if got is None:
                continue
            name = (got[1].attrs.get("TAG") or "").strip().upper()
            if name and name != (d.attrs.get("TAG") or "").strip().upper():
                ed.change(s, d.copy(attrs=dict(d.attrs, TAG=name)))
                moved += 1
    return moved


def unlink_renamed(project, ins, attrs):
    """attrs, the attributes typed for a placed block, without its link to a source arrow when
    it is a destination arrow linked by hand, its link left as it was, and given a name other
    than that source's: the link would put the source's name back (follow_links), so the name
    typed is meant to pair it with another source, by name, as Automatic does (the battery,
    0.26, seed 202611263). A source chosen in the same answer (Comes from) keeps its link."""
    if ins.block != ARROWS[1] or not attrs.get("FROM") or \
            attrs.get("FROM") != ins.attrs.get("FROM"):
        return attrs
    typed = (attrs.get("TAG") or "").strip().upper()
    if typed == (ins.attrs.get("TAG") or "").strip().upper():
        return attrs
    got = linked_source(project, ins)
    if got is not None and typed == (got[1].attrs.get("TAG") or "").strip().upper():
        return attrs
    return {k: x for k, x in attrs.items() if k != "FROM"}


def renumbers(project, sheet, ins, typed):
    """The wire a name typed for the placed block ins renumbers, or None: a source arrow on a
    numbered wire is named by the wire's number (the owner, 0.18.6), so a name typed for it is
    the wire's new number, typed as on the wire (the owner, Nov 27 2026: "Renumber the wire").
    None when wire numbers are off, it isn't a source arrow on a numbered wire, or the name
    typed is the one it has."""
    if ins.block != ARROWS[0] or not enabled(project) or \
            (typed or "").strip().upper() == (ins.attrs.get("TAG") or "").strip().upper():
        return None
    return numbered_wire(sheet, ins)


class NameRefused(ValueError):
    """A name typed for an arrow that numbering would put back (name_refused)."""


def name_refused(ed, project, sheet, iid, typed):
    """None when the arrow (or off-sheet connector) iid, just given the name typed in ed, keeps
    it once numbering has run; else why not (never put back silently: the battery, 0.26, seed
    202611263). A source arrow on a numbered wire doesn't come here: its name renumbers the
    wire (renumbers). The caller undoes the step (raises NameRefused) and says why."""
    sync(ed, project)
    e = sheet.entities.get(iid)
    now = (e.attrs.get("TAG") or "").strip().upper() if e is not None else ""
    want = (typed or "").strip().upper()
    if e is None or now == want:
        return None
    return "numbering names it %s" % now


def name_taken_text(project, sheet, arrow, num, wire=None, crossref=False):
    """Why the source arrow on sheet can't be named num with its wire numbered num: connectors
    of that name (in any case) on another wire, which the name would join to it (a wire number
    6010a, its arrows named 6010A: the long battery, 0.30, seed 5243). What it advises is what
    works (the owner, 0.31.1): with wire (the arrow's), when other wires are numbered num (the
    cross-reference question was asked and answered "just the same number") and the
    connectors are on them, Source or Destination joins the two; connectors on a wire of
    another number (a third wire), or no wire numbered num (nothing was asked): another name,
    or those connectors renamed first. crossref: asked as a cross-reference and answered Source
    or Destination, with those connectors on a third wire (refused then too: taking the name
    would join that wire as well)."""
    key = (num or "").strip().upper()
    mine = linked_pair(project, sheet, arrow)
    there = [(s, c) for s, c in connectors(project).get(key, ())
             if (s.id, c.id) not in mine]
    where = ""
    if there:
        s, c = there[0]
        where = " (at %s)" % (project.zone_text(s, c.pos[0], c.pos[1]) or
                               "sheet %s" % project.sheet_number(s))
    third = ("%s is also the name of connectors on another wire%s, not the one numbered %s: "
             "the source arrow can't take it without joining that wire too, whichever answer "
             "is given. Type another name, or rename or erase those connectors first."
             % (key, where, key))
    if crossref:
        return third
    others = others_numbered(project, sheet, wire, num) if wire is not None else []
    ends = {(s.id, _end_key(q)) for _k, ws in others for s, w in ws
            for q in (w.points[0], w.points[-1])}
    on_numbered = bool(there) and all(
        any((s.id, _end_key(q)) in ends for _n, q in c.pin_points()) for s, c in there)
    head = ("%s is the name of connectors on another wire%s: the source arrow can't take it "
            "without joining the two wires" % (key, where))
    if others and on_numbered:
        return head + (". Type it again and answer Source or Destination to make it a "
                       "cross-reference, or type another name.")
    if others:
        return third
    return head + ". Type another name, or rename or erase those connectors first."


def _end_key(q):
    """A point as a key that a wire's end and a pin on it share (rounded past drawing slop)."""
    return (round(q[0], 6), round(q[1], 6))


def linked_pair(project, sheet, arrow):
    """{(sheet id, id)} of the source arrow on sheet and the connectors paired with it: its
    name's, and destination arrows linked to it by hand."""
    name = (arrow.attrs.get("TAG") or "").strip().upper()
    link = link_to(sheet, arrow)
    out = {(sheet.id, arrow.id)}
    for s, c in connectors(project).get(name, ()):
        out.add((s.id, c.id))
    for s in project.sheets:
        for d in s.inserts():
            if d.block == ARROWS[1] and d.attrs.get("FROM") == link:
                out.add((s.id, d.id))
    return out


def sync(ed, project, renumber=None):
    """Give every group its number (see the module's notes); renumber: a sheet (or several:
    Update numbers and cross-references, 0.18) whose
    unlocked groups are numbered again from 01 (001 with three digits). A group with no count
    left on its page in the project's digits is left unnumbered, and its page kept in
    project.wires_full when that is news (the group was numbered, or the edit drew or changed
    one of its wires): the window asks about it when the edit ends."""
    follow_links(ed, project)
    if not enabled(project):
        return
    # (a source whose name went stale, named by its wire's number at the end of a pass, takes
    # the destinations linked to it along, follow_links: they leave the wire of the source
    # whose name they had, so the wires are grouped and numbered again; the long battery,
    # 0.30.8, seed 202611304: two sources typed alike, the linked one renumbered, its
    # destinations' wires kept the other's number)
    for _ in range(3):
        if not _sync_pass(ed, project, renumber):
            break


def _sync_pass(ed, project, renumber):
    """One pass of sync: True when, at its end, destinations took their linked source's new
    name (follow_links), which changes which wires are one: a pass is needed again."""
    width = digits(project)
    top = 10 ** width
    gs, info, dist, tapped, conns, io, unnamed = _assemble_all(project)
    again = [] if renumber is None else [renumber] if not isinstance(renumber, (list, tuple,
                                                                               set)) \
        else list(renumber)
    order = sorted(info, key=lambda g: info[g][0])
    page = {}
    taken = {}                                  # page -> counts used
    fixed = {}                                  # group -> number (locked)
    for g in order:
        page[g] = project.sheet_number(info[g][1])
        locked = info[g][3]
        if locked:
            fixed[g] = locked
            got = split(locked, width)
            # (only a plain number holds its count: a locked 1103A, a distribution output of
            # 1103, or a tap's 1103-1 leaves 1103 to the wire it comes from; the sweep, 0.39,
            # seed 11901, step 369: 1103A locked, its feeder moved to 1107)
            if got and not got[2]:
                taken.setdefault(got[0], set()).add(got[1])
    outputs = tap_outputs(dist, tapped, info)
    want = dict(fixed)
    if by_io_address(project):
        want.update(io_numbers(io, fixed, info))
        for g in io:
            if g not in fixed:
                outputs.pop(g, None)
    # (wires on a layer named by device: by the devices they connect; an I/O address first)
    for g, n in device_numbers(project, gs, fixed, info).items():
        if g not in want:
            want[g] = n
            outputs.pop(g, None)
    # groups keep a number of theirs when it's right (of their page, a count from 01, not taken
    # earlier)
    todo = []
    for g in order:
        if g in want or g in outputs:
            continue
        pg = page[g]
        mine = taken.setdefault(pg, set())
        have = [] if info[g][1] in again else info[g][2]
        for n in have:
            got = split(n, width)
            if got and got[0] == pg and not got[2] and got[1] not in mine and got[1] >= 1:
                want[g] = n
                mine.add(got[1])
                break
        else:
            todo.append(g)
    # a group whose page was renumbered (a sheet added before it, a list growing a page) keeps
    # its count on its new page when that is free, as device tags do: 1510 becomes 1610 (the
    # sweep, 0.33, seed 7208: every page after a bill of materials that grew moved up one and
    # 1510 became 1611). After the groups whose number is right, so none takes a count from one
    # still to move away. Never a count of 00 (a typed 9000, page 90's 00 with two digits,
    # unlocked on page 21 became 2100: the sweep, 0.33, seed 7707)
    moved = []
    for g in todo:
        have = [] if info[g][1] in again else info[g][2]
        mine = taken.setdefault(page[g], set())
        for n in have:
            got = split(n, width)
            if got and got[0] != page[g] and not got[2] and got[1] not in mine and \
                    1 <= got[1] < top:
                want[g] = make(page[g], got[1], "", width)
                mine.add(got[1])
                break
        else:
            moved.append(g)
    todo = moved
    nxt = {}
    full = []                                   # (groups no count is left for: none)
    for g in todo:                              # (in order: the lowest free numbers)
        pg = page[g]
        used = taken.setdefault(pg, set())
        n = nxt.get(pg, 1)
        while n in used:
            n += 1
        nxt[pg] = n + 1
        if n >= top:
            # (the 100th of a page with two digits would be 6100, page 61's count 00: never
            # given; left unnumbered, its page asked about: the owner, Nov 30 2026)
            want[g] = ""
            full.append(g)
            continue
        used.add(n)
        want[g] = make(pg, n, "", width)
    if full:
        _note_full(ed, project, gs, page, full)
    # distribution outputs: the input's number with a letter (chains follow, in order)
    def depth(o):
        # (1 for a tap off a wire, 2 for a tap off that tap...: a distribution outlet starts
        # again, and so does a wire with a typed number, a tap of it 105-a whatever that wire
        # taps: counted through it, a tap of a typed 105 that a bus made a tap took 105 and a
        # bare 1 for its second level, 1051, another wire's number on page 1; the long
        # battery, 0.31.3, seed 4602, step 857)
        d, seen = 0, set()
        while o in outputs and len(outputs[o]) >= 3 and o not in seen:
            seen.add(o)
            d += 1
            o = outputs[o][0]
            if o in fixed:
                break
        return d

    def style(o):
        for _s, ws in gs.get(o, ()):
            for w in ws:
                if w.tap_style:
                    return w.tap_style
        return project.tap_style(info[o][1] if o in info else None)

    # (a tap's number held by a locked wire, or by another tap given it in the same pass, is
    # passed over for the next free one: a wire tapped off 2001 on a page whose numbers were
    # locked took 2001-3, which a locked tap there had; the owner, Dec 5 2026, "it does know
    # they're duplicates, but it shouldn't be handing those out")
    held = {v for v in fixed.values() if v}
    for _ in range(len(outputs) + 1):
        changed = False
        given = set()
        for o, how in outputs.items():
            if o in fixed:
                continue
            src = how[0]
            base = want.get(src)
            if base == "":
                # (a tap or an outlet of a wire left unnumbered with no count left on its
                # page: none either, till it is typed or a count frees up)
                if want.get(o) != "":
                    want[o] = ""
                    changed = True
            elif base:
                if len(how) == 4:
                    # (a wire leaving a numbered terminal: the feeder's number, a dash and the
                    # terminal's, 2011-31; two from one wire through terminals of one number,
                    # 2011-31a; the owner, Dec 7 2026: "tb902-11 needs to be 2011-11". Through
                    # a second terminal, the first wire's number and the last terminal's:
                    # 2011 through TB902-11 then TB903-4 is 2011-4, "should follow the last
                    # tb"; a number typed or locked on a wire between stands as its feeder)
                    r, seen = src, {o}
                    while len(outputs.get(r, ())) == 4 and r not in seen and r not in fixed:
                        seen.add(r)
                        r = outputs[r][0]
                    base = want.get(r) or base
                    v, j = base + "-" + how[3], 0
                    while v in held or v in given:
                        v = base + "-" + how[3] + letters(j).lower()
                        j += 1
                    given.add(v)
                elif len(how) == 3:             # (a tap: -1, a or -a...; off a tap the other)
                    i, st, dp = how[1], style(o), depth(o)
                    v = base + tap_suffix(st, i, dp)
                    while v in held or v in given:
                        i += 1
                        v = base + tap_suffix(st, i, dp)
                    given.add(v)
                else:
                    v = base + how[1]
                if want.get(o) != v:
                    want[o] = v
                    changed = True
        if not changed:
            break
    for g, nodes in gs.items():
        num = want.get(g)
        if num is None:
            continue
        if num == "":
            # (blank: a group with no count left on its page; its numbers cleared, unlocked)
            for s, ws in nodes:
                for w in ws:
                    if w.num:
                        ed.change(s, w.copy(num=None, num_lock=False))
            continue
        nums = info[g][2]
        if len(nums) == 1 and nums[0] == num and all(
                w.num == num for _s, ws in nodes for w in ws):
            continue
        for s, ws in nodes:
            for w in ws:
                if w.num != num:
                    ed.change(s, w.copy(num=num, num_lock=w.num_lock and g in fixed))
    used = _follow_numbers(ed, conns, want)
    _name_unnamed(ed, used, unnamed, want)
    return follow_links(ed, project) > 0


def _note_full(ed, project, gs, page, full):
    """The pages of the groups in full (no count left for them) kept in project.wires_full,
    when that is news: the group had a number (taken away now), or edit ed drew or changed one
    of its wires. A group left unnumbered before, which the edit didn't touch, says nothing
    again (every edit numbers the whole project)."""
    touched = None
    for g in full:
        pg = page[g]
        if pg in project.wires_full:
            continue
        nodes = gs[g]
        if any(w.num for _s, ws in nodes for w in ws):
            project.wires_full.add(pg)
            continue
        if touched is None:
            touched = {(op[1], op[2]) for op in ed.ops if op[0] == "ent"}
            touched |= {("sheet", op[3].get("id")) for op in ed.ops
                        if op[0] == "sheet" and op[3]}      # (a sheet added: all of it)
        if any((s.id, w.id) in touched or ("sheet", s.id) in touched
               for s, ws in nodes for w in ws):
            project.wires_full.add(pg)


def over(project, width):
    """[pages] (in the project's order) whose groups numbering numbers by page don't fit
    width digits: more of them, with the counts locked numbers hold there, than width digits
    count (99 for two). Project properties refuses to go down to width while there are some
    (the owner, Nov 30 2026)."""
    gs, info, dist, tapped, _conns, io, _unnamed = _assemble_all(project)
    outputs = tap_outputs(dist, tapped, info)
    ios = set(io) if by_io_address(project) else set()
    need, held = {}, {}
    for g in info:
        locked = info[g][3]
        if locked:
            got = split(locked, width)
            if got:
                held.setdefault(got[0], set()).add(got[1])
        elif g not in outputs and g not in ios:
            pg = project.sheet_number(info[g][1])
            need[pg] = need.get(pg, 0) + 1
    pages = [project.sheet_number(s) for s in project.sheets]
    return [pg for pg in pages if need.get(pg, 0) + len(held.get(pg, set()) - {0}) >=
            10 ** width]


def set_digits(ed, project, width):
    """Switch the project's wire numbers to counts of width digits (2, 3 or 4), in edit ed (one
    step of Undo): every number numbering gave (unlocked, its page's, the page and a count in
    the old digits) keeps its page and count in the new ones (601 becomes 6001; 6001 becomes
    60001). Taps and distribution outlets follow the number they come from (601-1 becomes
    6001-1). A locked number (typed) stays as it is, and holds the count it reads as in the
    new digits: a group whose count it is takes the lowest free one. A count that doesn't fit
    (going down) is numbered again (sync, at the edit's end). Returns how many wires
    changed."""
    old = digits(project)
    if width == old or width not in WIDTHS:
        return 0
    gs, info, _dist, _tapped, _conns, _io, _unnamed = _assemble_all(project)
    plan = []
    for g, nodes in gs.items():
        if info[g][3]:
            continue                            # (a number typed: as it is)
        pg = project.sheet_number(info[g][1])
        nums = {w.num for _s, ws in nodes for w in ws if w.num}
        if len(nums) != 1:
            continue                            # (none, or two to choose from: numbering's)
        num = nums.pop()
        got = split(num, old)
        if got is None or got[0] != pg or got[2]:
            continue                            # (a tap's, an outlet's, an address...)
        plan.append((nodes, make(pg, got[1], "", width) if got[1] < 10 ** width else None))
    ed.project_settings({DIGITS: width})
    n = 0
    for nodes, num in plan:
        for s, ws in nodes:
            for w in ws:
                if w.num != num and not w.num_lock:
                    ed.change(s, w.copy(num=num))
                    n += 1
    return n


def _follow_numbers(ed, conns, want):
    """A source arrow's pair named by its wire's number, kept so (the owner, 0.18.6: "Source
    tags need to auto-follow their respective wire numbers"): renumbered, the source arrow and
    its destination arrows take the new number. Not when that would join two wires into one:
    another pair has the name already, or two pairs would take it, on wires of their own (two
    pairs on one wire take it together, the battery, 0.18.7, seed 2804). Returns {name the
    pairs go by now: the group of its wire}."""
    moves = {}
    used = {name: g for name, (g, _ends) in conns.items()}
    for name, (g, ends) in conns.items():
        num = (want.get(g) or "").strip().upper() if g is not None else ""
        # (a source arrow on a wire of its own: one on nothing has no number to follow)
        if num and num != name and any(b == ARROWS[0] and on for _s, _i, b, on in ends):
            moves[name] = num
    if not moves:
        return used
    claimed = {}
    for name, num in moves.items():
        claimed.setdefault(num, set()).add(conns[name][0])
    # (a pair may take a name another pair has only when that one moves off it: and it may
    # not, its own new name taken; until none more is held back. A new pair took 110 from one
    # held at 110 on a wire now 109, as another pair had 109, and the two wires became one:
    # the long battery, 0.34, seed 8203)
    held = set()
    while True:
        more = {name for name, num in moves.items() if name not in held and (
            len(claimed[num]) > 1 or (num in conns and conns[num][0] != conns[name][0] and
                                      (num not in moves or num in held)))}
        if not more:
            break
        held |= more
    gone = [name for name in moves if name not in held]
    for name in gone:
        used.pop(name, None)
    for name in gone:
        num, g = moves[name], conns[name][0]
        used[num] = g
        for s, iid, _b, _on in conns[name][1]:
            ins = s.entities.get(iid)
            if ins is not None:
                ed.change(s, ins.copy(attrs=dict(ins.attrs, TAG=num)))
    return used


def _name_unnamed(ed, used, unnamed, want):
    """A source arrow with no name on a numbered wire takes its wire's number (a copy's,
    whose name was cleared, tags.retag_copies: the owner, 0.30.8, "The source arrow, when not
    locked, needs to take on the wire number of what it's attached to"), and so does a second
    source of a name on a wire of its own (_assemble_all: its name stale). Not a name another
    pair has on another wire (that would join the two wires: one on the same wire goes by it
    too; the sweep, 0.33, seed 7510: 9036 typed on a wire of 706, its pair renamed 9036, a
    second source of 706 on that same wire kept 706), nor one two of them would take on wires
    of their own; one on a blank wire stays without (shown "?"). used: {the name a pair goes
    by now: its wire's group} (_follow_numbers)."""
    def free(num, g):
        return num and (num not in used or used[num] == g)
    claimed = {}
    for s, iid, g in unnamed:
        num = (want.get(g) or "").strip().upper()
        if free(num, g):
            claimed.setdefault(num, set()).add(g)
    for s, iid, g in unnamed:
        num = (want.get(g) or "").strip().upper()
        if not free(num, g) or len(claimed.get(num, ())) > 1:
            continue
        ins = s.entities.get(iid)
        if ins is not None and (ins.attrs.get("TAG") or "").strip().upper() != num:
            ed.change(s, ins.copy(attrs=dict(ins.attrs, TAG=num)))


def _terminal_outputs(term_at, find, info, dist, tapped, jumps=None):
    """Wires leaving a terminal (as the terminal numbers them, its own Insert.wire_nums or else
    the project's terminal_numbers: "suffix" each, "count" each, "jumpered" each where the
    terminal is jumpered (jumps, kept_jumpers: the feeder is the first wire in the numbering
    order on any terminal of the jumper, the others leave it); otherwise only those whose Wire
    number window says "from the terminal", Wire.from_term), added to tapped as (feeder, group,
    (sheet's order, the terminal's place), "terminal", the terminal's number): on each pole,
    the wire first in the numbering order feeds it and the others leave it; on a junction the
    run feeds it and the branch leaves it ("junction": the tap it is marked with the number).
    A wire given a number of its own, N, keeps it and feeds nothing; a wire numbered from the
    terminal is never the one feeding it while another one there isn't. A pole whose wires are one net already
    through taps or outlets (a wire leaving the terminal and tapping back onto its feeder) is
    left alone: numbered from each other both ways, one would take the other's number and
    Terminal count would see neither as a tap (the battery, seed 34404)."""
    up = {}

    def root(g):
        while up.get(g, g) != g:
            up[g] = up.get(up[g], up[g])
            g = up[g]
        return g

    def join(a, b):
        if a is not None and b is not None:
            up[root(a)] = root(b)
    for src, outs in dist:
        for o in outs:
            join(src, o)
    for t in tapped:
        join(t[0], t[1])

    def groups(s, rs):
        out = []
        for r in rs:
            g = find((s.id, r))
            if g in info and g not in out:
                out.append(g)
        return out

    def own(s, local, rs, g):
        return any(w.own_num for r in rs if find((s.id, r)) == g for w in local[r][1])

    def asked(s, local, rs, g):
        return any(w.from_term for r in rs if find((s.id, r)) == g for w in local[r][1])

    def leaves(s, local, rs, g, every):
        return not own(s, local, rs, g) and (every or asked(s, local, rs, g))
    jumps = jumps or {}
    bridged = {}
    for i, s, local, rs, br, num, k, tm, keys in term_at:
        if br is None and tm in ("jumpered", "count"):
            # (in line on a jumper: numbered with the jumper's other terminals, below; a
            # terminal on a junction is numbered as a tap, as Tap numbers says)
            j = jumps.get((keys[0], num)) or jumps.get((keys[1], num))
            if j is not None:
                bridged.setdefault(j, []).append((i, s, local, rs, k, num))
                continue
        every = tm == "suffix" or tm == "count" and br is None
        if tm == "count":
            num = ""                    # (-1, -2... as taps end, not the terminal's number)
        if br is not None:
            if not num:
                # (a terminal with no number on a junction: its branch numbered as the project
                # numbers taps, as before 0.34.4; one of their own stayed 3016, not 3015-1: the
                # battery, seed 722, step 980)
                continue
            runs, outs = groups(s, rs), groups(s, br)
            if not runs:
                continue
            feed = min(runs, key=lambda g: info[g][0])
            for g in outs:
                if g in runs or not leaves(s, local, br, g, every):
                    continue
                marked = False
                for j, t in enumerate(tapped):
                    if t[1] == g and t[0] in runs:
                        tapped[j] = (t[0], g, t[2], "junction", num)
                        marked = True
                if not marked and root(g) != root(feed):
                    tapped.append((feed, g, (i, k), "junction", num))
                    join(feed, g)
            continue
        gsx = groups(s, rs)
        if len(gsx) < 2:
            continue
        # (the first in the numbering order feeds it, but one asked to be numbered from the
        # terminal leaves it whichever comes first, and one with a number of its own neither
        # feeds it nor leaves it: chosen on the wire feeding it, the wire on the other side
        # isn't numbered from it either)
        mine = [g for g in gsx if not own(s, local, rs, g)]
        plain = [g for g in mine if not asked(s, local, rs, g)]
        feed = min(plain or mine or gsx, key=lambda g: info[g][0])
        for g in gsx:
            if g == feed or root(g) == root(feed) or not leaves(s, local, rs, g, every):
                continue
            tapped.append((feed, g, (i, k), "terminal", num))
            join(feed, g)
    for _j, ents in sorted(bridged.items(), key=lambda t: (str(t[0][0]), t[0][1])):
        # (terminals jumpered together: one bus; the first wire on any of them in the
        # numbering order feeds it, every other wire on them leaves it, -1, -2... in order)
        at = []
        for i, s, local, rs, k, num in ents:
            for g in groups(s, rs):
                if g not in [x[0] for x in at]:
                    at.append((g, i, s, local, rs, k, num))
        if len(at) < 2:
            continue
        mine = [x for x in at if not own(x[2], x[3], x[4], x[0])]
        plain = [x for x in mine if not asked(x[2], x[3], x[4], x[0])]
        feed = min(plain or mine or at, key=lambda x: info[x[0]][0])[0]
        for g, i, s, local, rs, k, num in at:
            if g == feed or root(g) == root(feed) or own(s, local, rs, g):
                continue
            # (a wire asking to be numbered from the terminal: the feeder's and its terminal's)
            tapped.append((feed, g, (i, k), "terminal", num if asked(s, local, rs, g) else ""))
            join(feed, g)


def tap_outputs(dist, tapped, info):
    """{group: (the group it is numbered from, letter)} for distribution outlets and
    {group: (that group, index, "tap")} for taps (tap_numbers "suffix": the tapped wire's
    number with -1, -2... in the numbering order of where they tap; a tap off a tap, a, b...),
    and (that group, index, "tap", its number) for a wire leaving a numbered terminal,
    loops broken: what numbering gives each its number from, and Terminal count its family
    from (it worked that out its own way, and put a tap with two wires to choose from in the
    other's row; the long battery, seed 4773)."""
    outputs = {}
    for src, outs in dist:
        for i, o in enumerate(outs):
            if o is not None and o != src:
                outputs.setdefault(o, (src, letters(i)))
    by_src = {}
    term = {}
    for src, o, _k, *how in sorted(tapped, key=lambda t: t[2]):
        if o != src and o not in outputs and o not in by_src.get(src, ()):
            by_src.setdefault(src, []).append(o)
            if len(how) > 1 and how[1]:
                term[o] = how[1]
    for src, outs in by_src.items():
        for i, o in enumerate(outs):
            # (a wire leaving a numbered terminal: (..., "tap", the terminal's number))
            outputs.setdefault(o, (src, i, "tap", term[o]) if o in term else (src, i, "tap"))
    _break_loops(outputs, info)
    return outputs


def _break_loops(outputs, info):
    """Outputs whose numbers come from each other round a loop (two wires each tapping the
    other's middle) would have none: the first of the loop in numbering order is numbered as
    a wire of its own (the battery, 0.18.3, seed 37)."""
    done = set()
    for o in sorted(outputs, key=lambda g: info[g][0]):
        path, x = [], o
        while x in outputs and x not in done and x not in path:
            path.append(x)
            x = outputs[x][0]
        if x in path:
            loop = path[path.index(x):]
            first = min(loop, key=lambda g: info[g][0])
            del outputs[first]
        done.update(path)


def set_number(ed, project, sheet, wire, num, lock=True):
    """A number typed for the group of wire, locked (or not: numbering may change it, the
    owner, 0.17.5: "should there be a checkbox to check locked or unlocked?"), or "" to give
    it back to numbering."""
    gs, _dist = groups(project)
    for ws in gs.values():
        if any(s is sheet and w.id == wire.id for s, w in ws):
            for s, w in ws:
                ed.change(s, w.copy(num=num or None, num_lock=bool(num) and lock))
            return


def set_locks(ed, sheet, wires, lock):
    """Lock (or unlock) the numbers of these wires' groups as they are: Wire.num_lock, as the
    Wire number window's "Lock this number" (a group is one number: all its wires). Returns
    how many wires changed."""
    n = 0
    for w in wires:
        cur = sheet.entities.get(w.id, w)
        if cur.num and cur.num_lock != lock:
            ed.change(sheet, cur.copy(num_lock=lock))
            n += 1
    return n


# ---- a number typed that another wire has: a cross-reference (0.17.5) ------------------------
def group_of(project, sheet, wire):
    """(group key, [(sheet, wire)]) of the group wire is in, or None."""
    gs, _dist = groups(project)
    for k, ws in gs.items():
        if any(s is sheet and w.id == wire.id for s, w in ws):
            return k, ws
    return None


def others_numbered(project, sheet, wire, num):
    """The groups other than wire's whose wires carry num: [(group key, [(sheet, wire)])]."""
    gs, _dist = groups(project)
    mine = group_of(project, sheet, wire)
    return [(k, ws) for k, ws in gs.items() if (mine is None or k != mine[0])
            and any(w.num == num for _s, w in ws)]


def open_end(nodes, first=None):
    """(sheet, point, direction out) of a wire end in nodes ([(sheet, wire)]) that connects
    to nothing (no pin, no other wire): where a connector goes. first: (sheet, wire), the
    wire to look at before the others (the one double-clicked; by its sheet too, ids being a
    sheet's own: a wire of the same id on another sheet came first and took the arrow, the
    sweep, 0.41, seed 14911). None when every end is connected."""
    from .wires import connects_at
    order = sorted(nodes, key=lambda t: 0 if first is not None and t[0] is first[0] and
                   t[1].id == first[1].id else 1)
    for s, w in order:
        for i, j in ((-1, -2), (0, 1)):
            q, r = w.points[i], w.points[j]
            if not connects_at(s, q, exclude=w.id):
                L = math.hypot(q[0] - r[0], q[1] - r[1]) or 1.0
                return s, tuple(q), ((q[0] - r[0]) / L, (q[1] - r[1]) / L)
    return None


ARROWS = ("Source arrow", "Destination arrow")


def number_at(sheet, ins):
    """The number of the wire on a connector's pin ("" when none)."""
    w = numbered_wire(sheet, ins)
    return w.num if w is not None else ""


def numbered_wire(sheet, ins):
    """The numbered wire on a connector's pin, or None."""
    for _n, q in ins.pin_points():
        for w in wires_on(sheet, q):
            if w.num:
                return w
    return None


def match_arrow_layers(ed, project, name):
    """The wires at a pair's destination arrows (name) take the layer of the wire at its
    source arrow: the wire they continue (the owner, 0.18.4: "if I add a destination arrow,
    not only should the wire number change, but its layer needs to match the source layer
    as well"). All of each one's joined wires on its sheet. Returns how many changed."""
    ends = connectors(project).get(name, [])
    src = None
    for s, c in ends:
        if c.block == ARROWS[0]:
            src = next((w for _n, q in c.pin_points() for w in wires_on(s, q)), None)
            if src is not None:
                break
    if src is None:
        return 0
    n = 0
    for s, c in ends:
        if c.block != ARROWS[1]:
            continue
        roots = _sheet_groups(s)
        mine = {roots.get(w.id) for _n, q in c.pin_points() for w in s.query_point(q, TOL)
                if getattr(w, "kind", "") == "wire" and w.touches(q, TOL)}
        for w in list(s.wires()):
            if roots.get(w.id) in mine and w.layer != src.layer:
                ed.change(s, w.copy(layer=src.layer))
                n += 1
    return n


def wire_end(sheet, wire, p):
    """(sheet, end point, direction out) of the end of wire nearer p."""
    a, b = wire.points[0], wire.points[-1]
    if math.hypot(p[0] - a[0], p[1] - a[1]) <= math.hypot(p[0] - b[0], p[1] - b[1]):
        q, r = a, wire.points[1]
    else:
        q, r = b, wire.points[-2]
    L = math.hypot(q[0] - r[0], q[1] - r[1]) or 1.0
    return sheet, tuple(q), ((q[0] - r[0]) / L, (q[1] - r[1]) / L)


def new_link_name(project):
    """The lowest connector name nobody uses yet (A, B... Z, AA...)."""
    got = connectors(project)
    i = 0
    while letters(i) in got:
        i += 1
    return letters(i)


def sources_of(nodes):
    """[(sheet, Source arrow)] on the wires of nodes ([(sheet, wire)]): a wire has one."""
    from .wires import TOL
    by = {}
    for s, w in nodes:
        by.setdefault(s.id, (s, set()))[1].add(w.id)
    out = []
    for s, ids in by.values():
        for e in s.inserts():
            if e.block == ARROWS[0] and any(
                    w.id in ids and getattr(w, "kind", "") == "wire" and w.touches(q, TOL)
                    for _n, q in e.pin_points() for w in s.query_point(q, TOL)):
                out.append((s, e))
    return out


def _arrow(ed, project, at, defn, name):
    """A connector of block defn named name on the wire end at (sheet, point, direction
    out), turned to point along the wire."""
    from .model import Insert, Layer, ADAPTIVE, ensure_block
    s, q, d = at
    d2 = ensure_block(ed, project, defn)
    tag_h = project.settings.get("tag_height", 0.1) * project.text_factor(s, defn=d2)
    ins = Insert(d2.name, q, math.degrees(math.atan2(d[1], d[0])) % 360.0, 1.0, False,
                 {"TAG": name}, d2, tag_h, layer="SYMBOLS")
    if ins.layer not in project.layers:
        ed.layer(ins.layer, None, Layer(ins.layer, ADAPTIVE).to_dict())
    ed.add(s, ins)


def cross_reference(ed, project, here, there, out_def, in_def, source):
    """Join two wire ends by a pair of off-sheet connectors of a new name: here and there are
    (sheet, point, direction out) (open_end); source: here is where the wire leaves (an
    Source arrow, pointing out) and there where it arrives (Destination arrow);
    else the other way round. Each sits on its end, turned to point along the wire. Returns
    the name."""
    name = new_link_name(project)
    for at, defn in ((here, out_def if source else in_def),
                     (there, in_def if source else out_def)):
        _arrow(ed, project, at, defn, name)
    return name


def destination_of(ed, project, here, in_def, name):
    """A Destination arrow named name on the wire end here: the wire arrives from the source
    arrow of that name a wire has already (a wire has one source)."""
    _arrow(ed, project, here, in_def, name)
    return name


# ---- showing ---------------------------------------------------------------------------------
def labels(project, sheet):
    """The wire numbers shown on a sheet: one per group part, above (or left of, when
    upright) its longest straight piece; a wire of it longer than the project's
    "wire_label_ends" (paper inches; 0: off) shows it near both its ends instead (the owner,
    0.17.2: "On long stretches of wire, I need to be able to insert wire labels in multiple
    places, preferably automatically but also manually"); and each wire again where Wire
    number label put one (Wire.labels). Where Scoot put a part's numbers (Wire.num_at), they
    show there instead. Worked out, never stored: the number is always the wire's own."""
    if not enabled(project) or sheet is project.title_block:
        sheet._num_leaders = (None, [])
        sheet._num_clear = (None, set())
        sheet._num_gaps = (None, [])
        sheet._num_owners = (None, [])
        return []
    got = getattr(sheet, "_num_labels", None)
    ends_at = float(project.settings.get("wire_label_ends", 6.0) or 0.0)
    # (the cross-references shown: worked out, not on the sheet, so the sheet's objects don't
    # have them; a number kept clear of them as of anything else on the sheet, the owner,
    # Dec 12 2026: "we need to make wire numbers try to avoid other things if at all possible.
    # In this case, it's covering a cross reference". They change with other sheets too)
    from . import xrefs
    refs = tuple(tuple(x) for x in xrefs.shown(project, sheet))
    sig = (sheet.version, sheet.scale, sheet.text_k(),
           project.wire_text_height(sheet, "wire_number_height"),
           ends_at, tuple(sorted(n for n, lay in project.layers.items() if lay.tag_numbers)),
           refs, project.num_spot(sheet))
    if got is not None and got[0] == sig:
        return got[1]
    k = sheet.k()
    h = project.wire_text_height(sheet, "wire_number_height") * sheet.text_k()
    roots = _sheet_groups(sheet)
    parts = {}
    for w in sheet.wires():
        if w.num:
            parts.setdefault((roots[w.id], w.num), []).append(w)
    out = []
    leaders = []
    leader_layers = []                  # (each leader's wire's layer: hidden or not printed
                                        # with it)
    taken = []                          # (the numbers placed so far: boxes)
    roomy = set()                       # (ids of those place() found clear room for: the
                                        # battery checks they are clear of what's shown)
    held = [xrefs.text_item(x).bbox() for x in refs]    # (the cross-references: boxes)
    busy = _busy_points(sheet)
    gaps = []                           # (in-line numbers' gaps: (center, direction, half
                                        # length, wire layer, the number), wiped out of
                                        # their wire)
    spot_of = {}
    owners = []                         # ((the number, its part, its wire's id, "placed" or
                                        # "auto", which of the wire's labels)): what Scoot
                                        # can slide (number_owners)
    cur = [None]                        # (the part being placed: its numbers' owner, or None
                                        # for those Scoot leaves alone: a cable's device ends,
                                        # a fan's)

    def own(t, wid, kind="auto", idx=None):
        if cur[0] is not None and t is not None:
            owners.append((t, cur[0], wid, kind, idx))

    def inline(w):
        got = spot_of.get(w.id)
        if got is None:
            got = spot_of[w.id] = project.num_spot(sheet, w) == "inline"
        return got

    def text_at(num, q, a, b, side=1.0, off=0.4, layer="0"):
        """The number beside the piece a-b at q: over it (side 1) or under it (-1), left of
        or right of it when it runs up and down, off text heights away; side 0: centered on
        the wire (in line); on the layer of the wire it is on (not drawn when that layer is
        off, nor printed when its Print is off)."""
        if side == 0:
            if abs(a[1] - b[1]) > abs(a[0] - b[0]):
                return Text((q[0] + h * 0.5, q[1]), num, h, 90.0, "center", layer=layer)
            return Text((q[0], q[1] - h * 0.5), num, h, 0.0, "center", layer=layer)
        if abs(a[1] - b[1]) > abs(a[0] - b[0]):
            return Text((q[0] - side * h * off, q[1]), num, h, 90.0, "center", layer=layer)
        return Text((q[0], q[1] + side * h * off - (h if side < 0 else 0.0)), num, h, 0.0,
                    "center", layer=layer)

    def gap(t, q, a, b, layer):
        """The gap round an in-line number t in its wire's piece a-b: as long as the number
        and a little more each side (wiped out of the wire on the screen, printed, and cut out
        of it in a DXF)."""
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        x0, y0, x1, y1 = t.bbox()
        along = (y1 - y0) if abs(u[1]) > abs(u[0]) else (x1 - x0)
        gaps.append((tuple(q), u, along / 2.0 + 0.25 * h, layer, t))

    def put(num, q, a, b, layer, w=None, kind="auto", idx=None):
        t = text_at(num, q, a, b, 0.0 if w is not None and inline(w) else 1.0, layer=layer)
        out.append(t)
        taken.append(t.bbox())
        if w is not None:
            own(t, w.id, kind, idx)
        if w is not None and inline(w):
            gap(t, q, a, b, layer)

    def clear(box, skip=()):
        """Does nothing on the sheet (another wire, a symbol and its texts, a line) or a number
        placed already come into box?"""
        g = 0.1 * h
        r = (box[0] - g, box[1] - g, box[2] + g, box[3] + g)
        for o in taken + held:
            if o[0] < r[2] and o[2] > r[0] and o[1] < r[3] and o[3] > r[1]:
                return False
        for e in sheet.query(r):
            if e.id not in skip and e.crosses(r):
                return False
        return True

    def place(num, ws, around=None):
        """The number of the wires ws where it comes into nothing (the owner, 0.18.1: "wire
        numbers need to try to move to be out of the way. If no room, a little line and wire
        number off the wire line can be used"): along their straight pieces, longest first
        (around: the point it should be near), over then under each; else set off to the side
        with a short line back to the wire; else where it always went."""
        mine = {w.id for w in ws}
        # (on the wires placed as the first is: a number whose wires differ, joined from
        # wires set apart, goes by the first, in line on an in-line wire only)
        inl = inline(ws[0])
        pieces = [(a, b, w.layer, w.id) for w in ws if inline(w) == inl
                  for a, b in zip(w.points, w.points[1:])
                  if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1e-9]
        if inl:
            # (in line: centered on the wire, a gap round it; where something else crosses
            # it, the next spot along; else the first, as a number above goes where it always
            # went: never set off to the side)
            return place_inline(num, mine, pieces, around)
        if not pieces:
            return
        if around is None:
            pieces.sort(key=lambda ab: -(abs(ab[0][0] - ab[1][0]) + abs(ab[0][1] - ab[1][1])))
        else:
            pieces.sort(key=lambda ab: _seg_dist(around, ab[0], ab[1]))
        pieces = pieces[:6]
        first = None
        for a, b, lay, wid in pieces:
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            mid = _clear_spot(a, b, busy) if around is None else \
                _closest_on(around, a, b)
            spots = [mid] + [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                             for f in (0.3, 0.7, 0.15, 0.85) if L * f > 2 * h]
            for q in spots:
                for side in (1.0, -1.0):
                    t = text_at(num, q, a, b, side, layer=lay)
                    if first is None:
                        first = (t, wid)
                    if clear(t.bbox(), mine):
                        out.append(t)
                        taken.append(t.bbox())
                        roomy.add(id(t))
                        own(t, wid)
                        return
        # no room beside it: off to the side, a little line back to the wire
        a, b, lay, wid = pieces[0]
        q = _clear_spot(a, b, busy) if around is None else _closest_on(around, a, b)
        for off in (2.5, 4.0, 6.0):
            for side in (1.0, -1.0):
                t = text_at(num, q, a, b, side, off, layer=lay)
                if clear(t.bbox(), mine):
                    out.append(t)
                    taken.append(t.bbox())
                    roomy.add(id(t))
                    own(t, wid)
                    tb = t.bbox()
                    # (from the wire to the number's near edge)
                    if abs(a[1] - b[1]) > abs(a[0] - b[0]):
                        end = (tb[2], q[1]) if side > 0 else (tb[0], q[1])
                    else:
                        end = (q[0], tb[1]) if side > 0 else (q[0], tb[3])
                    leaders.append((tuple(q), end))
                    leader_layers.append(lay)
                    return
        out.append(first[0])
        taken.append(first[0].bbox())
        own(first[0], first[1])

    def place_inline(num, mine, pieces, around):
        if not pieces:
            return
        if around is None:
            pieces.sort(key=lambda ab: -(abs(ab[0][0] - ab[1][0]) + abs(ab[0][1] - ab[1][1])))
        else:
            pieces.sort(key=lambda ab: _seg_dist(around, ab[0], ab[1]))
        first = None
        for a, b, lay, wid in pieces[:6]:
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            mid = _clear_spot(a, b, busy) if around is None else _closest_on(around, a, b)
            for q in [mid] + [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                              for f in (0.3, 0.7, 0.15, 0.85) if L * f > 2 * h]:
                t = text_at(num, q, a, b, 0.0, layer=lay)
                fits = gap_fits(t, q, a, b)
                if first is None:
                    first = (t, q, a, b, lay, wid)
                if fits and clear(t.bbox(), mine):
                    out.append(t)
                    taken.append(t.bbox())
                    roomy.add(id(t))
                    gap(t, q, a, b, lay)
                    own(t, wid)
                    return
        t, q, a, b, lay, wid = first
        out.append(t)
        taken.append(t.bbox())
        gap(t, q, a, b, lay)
        own(t, wid)

    def gap_fits(t, q, a, b):
        """Does the gap round an in-line number at q stay inside the piece a-b (its ends
        joined to pins and other wires drawn whole)?"""
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        x0, y0, x1, y1 = t.bbox()
        along = (y1 - y0) if abs(a[1] - b[1]) > abs(a[0] - b[0]) else (x1 - x0)
        half = along / 2.0 + 0.25 * h
        d = math.hypot(q[0] - a[0], q[1] - a[1])
        return d - half > 0 and d + half < L
    fan_at = {}                         # (a fan in/out marker's point: the way its line goes)
    for e in sheet.inserts():
        if e.block != FAN_MARKER:
            continue
        m = e.pin_points()[0][1] if e.pin_points() else None
        if m is None:
            continue
        for o in sheet.query_point(m, 1e-6):
            pts = o.points if o.kind == "polyline" else [o.p1, o.p2] if o.kind == "line" \
                else None
            if pts and len(pts) >= 2 and math.hypot(pts[0][0] - m[0], pts[0][1] - m[1]) <= 1e-6:
                dx, dy = pts[1][0] - m[0], pts[1][1] - m[1]
                d = math.hypot(dx, dy)
                if d > 1e-9:
                    fan_at[(round(m[0], 6), round(m[1], 6))] = (m, dx / d, dy / d)
                break

    def by_fan(num, ws):
        """The number of wires ws ending on a fan in/out marker: just past the marker, over
        its line toward the cable's point, reading away from it (the owner, Dec 4 2026: a
        port's numbers were printed over each other on its short wires)."""
        for w in ws:
            for q in (w.points[0], w.points[-1]):
                got = fan_at.get((round(q[0], 6), round(q[1], 6)))
                if got is None:
                    continue
                m, ux, uy = got
                gap = h * 1.2
                if abs(ux) >= abs(uy):
                    t = Text((m[0] + ux * gap, m[1] + h * 0.4), num, h, 0.0,
                             "left" if ux > 0 else "right")
                else:
                    t = Text((m[0] - h * 0.4, m[1] + uy * gap), num, h, 90.0,
                             "left" if uy > 0 else "right")
                out.append(t)
                taken.append(t.bbox())
                return True
        return False
    def by_device_ends(num, ws):
        """A cable between two devices (VFD201 / VFD202, a layer named by device): near each
        end on a device, its number with that device first (the owner, Dec 10 2026: "the
        side it starts on would be vfd201, vfd202. Then the finishing side of vfd202 would
        say vfd202, vfd201"), however short the cable is."""
        done = False
        for w in ws:
            L = w.length()
            d = min(1.0 * k, L / 4.0)
            for i, o in end_devices(sheet, w):
                tag = (o.attrs.get("TAG") or "").strip()
                # (its own text typed for this end, Properties: the owner, Dec 10 2026)
                text = w.end_texts.get(str(o.id)) or (end_label(num, tag) if tag else "")
                if not text:
                    continue
                at, _i = w.at_length(d if i == 0 else L - d)
                place(text, [w], around=at)
                done = True
        return done
    for key, ws in parts.items():
        num = key[1]
        cur[0] = key
        # (where Wire number label put one, on any wire: a cable between two devices too, the
        # battery, 0.36.4, seed 36401)
        for w in ws:
            for n, t in enumerate(w.labels):
                if t <= w.length() + 1e-9:
                    q, i = w.at_length(t)
                    put(num, q, w.points[i], w.points[i + 1], w.layer, w, "placed", n)
        cur[0] = None
        if ((TAG_SEP in num and cable_named(project, ws)) or
                any(w.end_texts for w in ws)) and by_device_ends(num, ws):
            continue
        cur[0] = key
        if any(w.num_at for w in ws):
            # (where Scoot put them: there, as a hand-placed label goes, and nowhere else)
            for w in ws:
                for t in w.num_at:
                    q, i = w.at_length(min(t, w.length()))
                    put(num, q, w.points[i], w.points[i + 1], w.layer, w)
            cur[0] = None
            continue
        ended = False
        if ends_at > 0:
            for w in ws:
                L = w.length()
                if L <= ends_at * k:
                    continue
                # (near each end: an inch in on paper, or a quarter of a shorter run's way)
                d = min(1.0 * k, L / 4.0)
                for t in (d, L - d):
                    q, i = w.at_length(t)
                    place(num, [w], around=q)
                ended = True
        if ended:
            cur[0] = None
            continue
        cur[0] = None
        if by_fan(num, ws):
            continue
        cur[0] = key
        place(num, ws)
        cur[0] = None
    sheet._num_labels = (sig, out)
    sheet._num_leaders = (sig, leaders, leader_layers)
    sheet._num_clear = (sig, roomy)
    sheet._num_gaps = (sig, gaps)
    sheet._num_owners = (sig, owners)
    return out


def number_owners(project, sheet):
    """[(the number shown (a Text of labels'), its numbering part, its wire's id, "placed" (by
    Wire number label) or "auto", which of the wire's labels)]: the numbers Scoot can slide
    along their wires (a cable's numbers by its devices and a fan's are left out)."""
    labels(project, sheet)
    got = getattr(sheet, "_num_owners", None)
    return got[1] if got is not None else []


def label_gaps(project, sheet):
    """[(center, direction, half length, layer, number)]: the gaps in-line wire numbers make in
    their wires (labels), each with its number (a Text of labels')."""
    labels(project, sheet)
    got = getattr(sheet, "_num_gaps", None)
    return got[1] if got is not None else []


def label_leaders(project, sheet):
    """[(from, to)]: the short lines from a wire to its number where it had to be set off to
    the side (labels)."""
    labels(project, sheet)
    got = getattr(sheet, "_num_leaders", None)
    return got[1] if got is not None else []


def leader_layers(project, sheet):
    """The layer of the wire of each of label_leaders', in the same order."""
    labels(project, sheet)
    got = getattr(sheet, "_num_leaders", None)
    return got[2] if got is not None and len(got) > 2 else []


def _seg_dist(p, a, b):
    q = _closest_on(p, a, b)
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _closest_on(p, a, b):
    """The point of the piece a-b nearest p."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    if L2 < 1e-18:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return (a[0] + t * dx, a[1] + t * dy)


def gauge_labels(project, sheet):
    """A wire layer's gauge (Layers: AWG) beside its wires, and its insulation color (Wire
    color) where a wire is set to show it (Wire color label): one label per run of joined wires
    on the layer, on its longest straight piece, on the other side of the wire from its
    number (under it, or right of it when upright), smaller (Gauge label height; the owner,
    0.18.4: "Maybe text size needs to be smaller. And I don't think we need to include the
    wire color")."""
    if not project.settings.get("wire_gauge_shown", True) or sheet is project.title_block:
        sheet._gauge_labels = sheet._gauge_marks = sheet._gauge_owners = (None, [])
        return []
    shown = {n: lay.wire_label() for n, lay in project.layers.items()
             if lay.wire_label() and lay.gauge_shown}
    h = project.wire_text_height(sheet, "wire_number_height") * sheet.text_k()
    gh = project.wire_text_height(sheet, "wire_gauge_height") * sheet.text_k()
    every = project.settings.get("wire_gauge_each", "group") == "each"
    colors = bool(project.settings.get("wire_color_shown", False))
    sig = (sheet.version, sheet.scale, h, gh, tuple(sorted(shown.items())), every, colors,
           tuple(sorted((n, lay.wire_color) for n, lay in project.layers.items())),
           page_bounds(project, sheet))
    got = getattr(sheet, "_gauge_labels", None)
    if got is not None and got[0] == sig:
        return got[1]
    # (a wire of a size of its own, Wire size, shows it in place of its layer's: one label
    # for each run of joined wires of one layer and one size)
    from .model import gauge_text
    labeled = []
    for w in sheet.wires():
        # (its own choice, Gauge in its label, over its layer's: off, its color alone if
        # shown; on, its gauge even where its layer's is hidden)
        if not (w.awg or w.layer in shown or w.show_gauge):
            continue
        lay = project.layers.get(w.layer)
        g = "" if w.show_gauge is False else \
            str(w.awg or (lay.awg if lay is not None else "")).strip()
        on = w.show_color if w.show_color is not None else colors
        color = lay.wire_color if lay is not None and on else ""
        if g or color:
            labeled.append((w, gauge_text(g) if g else "", color or ""))
    if not labeled:
        # (the ovals and owners too: what Scoot and the drawing read must not outlive them)
        sheet._gauge_labels = sheet._gauge_marks = sheet._gauge_owners = (sig, [])
        return []
    roots = _sheet_groups(sheet)
    parts = {}
    for w, g, color in labeled:
        parts.setdefault((roots.get(w.id, w.id), w.layer, g, color), []).append(w)
    busy = _busy_points(sheet)
    out = []
    bests = []
    at_of = {}              # (the piece a label was put on by Scoot: the point, Wire.gauge_at)
    owners_of = {}          # (each piece's runs: [[wire ids]], for Scoot to pick the label by;
                            # two runs' pieces can lie exactly over each other, the long
                            # battery, 0.32.3, seed 32306: each one listed once)
    for (_r, _layer, g, color), ws in parts.items():
        best = None
        for w in ws:
            # (as the sheet has it now: the runs are kept until the wiring changes, and moving
            # a label alone changes no wiring)
            w = sheet.entities.get(w.id, w)
            if w.gauge_at:
                q, i = w.at_length(w.gauge_at[0])
                best = (None, w.points[i], w.points[i + 1])
                at_of[(best[1], best[2])] = q
                break
            for a, b in zip(w.points, w.points[1:]):
                d = abs(a[0] - b[0]) + abs(a[1] - b[1])
                if best is None or d > best[0]:
                    best = (d, a, b)
        if best is not None:
            bests.append((g, [color], best[1], best[2]))
            # (by its gauge too, a bundle being of one gauge: two wires of two sizes exactly
            # over each other each named by its own label; the sweep, 0.39, seed 12503, step
            # 144: a 16 AWG wire under a 12 AWG one, both labels named the 16 AWG one)
            owners_of.setdefault((best[1], best[2], g), []).append([w.id for w in ws])
    bests = _one_per_bundle(bests, BUNDLE_GAP * sheet.k()) if not every else \
        [(g, c, a, b, [(a, b)]) for g, c, a, b in bests]
    beside = _beside_numbers(project, sheet, h)
    pages = page_bounds(project, sheet)
    marks = []
    owners = []
    used = {}               # (each run given to one label only, across the labels)
    for g, colors, a, b, members in bests:
        text = " ".join(t for t in (g, ", ".join(c for c in colors if c)) if t)
        runs = []
        for m in members:
            key = (tuple(m[0]), tuple(m[1]), g)
            got = owners_of.get(key, [])
            j = used.get(key, 0)
            runs.append(got[j] if j < len(got) else [])
            used[key] = j + 1
        at = next((at_of[tuple(m)] for m in members if tuple(m) in at_of), None)
        if at is not None:
            # (on the piece of the wire that holds it, not another of the bundle's)
            a, b = next(tuple(m) for m in members if tuple(m) in at_of)
        if len(members) > 1:
            got = _ring(sheet, members, text, gh,
                        lambda box, m=members[0]: beside.taken(box, m), out, at)
            if got is not None:
                out.append(got[0])
                marks.append(got[1])
                owners.append((got[0], got[1], runs))
                continue
        got = beside(text, gh, a, b)
        if got is not None and at is not None:
            # (where Scoot put it: as far from the wire as the program puts it, slid along)
            up = abs(a[1] - b[1]) > abs(a[0] - b[0])
            q = _closest_on(at, a, b)
            bb = got.bbox()
            d = q[1] - (bb[1] + bb[3]) / 2 if up else q[0] - (bb[0] + bb[2]) / 2
            got = got.copy(pos=(got.pos[0], got.pos[1] + d) if up else
                           (got.pos[0] + d, got.pos[1]))
        if got is not None:
            out.append(got)
            owners.append((got, None, runs))
            continue
        mx, my = _clear_spot(a, b, busy) if at is None else _closest_on(at, a, b)
        up = abs(a[1] - b[1]) > abs(a[0] - b[0])
        first = None
        # (across the wire from its number; slid along the piece, a little at a time, off
        # another wire's number or label: the owner, 0.18.4, "the wire number is on top of the
        # wire labels from the other wires")
        lo, hi = sorted((a[1], b[1]) if up else (a[0], b[0]))
        for k in range(0, 13 if at is None else 1):     # (where Scoot put it: there)
            step = (k + 1) // 2 * (1 if k % 2 else -1) * gh * 2.0
            cx, cy = (mx, my + step) if up else (mx + step, my)
            if not lo <= (cy if up else cx) <= hi:
                continue
            q = Text((cx + h * 0.4 + gh, cy), text, gh, 90.0, "center") if up else \
                Text((cx, cy - h * 0.4 - gh), text, gh, 0.0, "center")
            box = q.bbox()
            # (no clear spot: the first on the page, else the first)
            if first is None or off_page(first.bbox(), *pages) and not off_page(box, *pages):
                first = q
            if not beside.taken(box, (a, b)) and not any(o.bbox() and o.bbox()[0] < box[2] and
                                                 o.bbox()[2] > box[0] and
                                                 o.bbox()[1] < box[3] and o.bbox()[3] > box[1]
                                                 for o in out):
                first = q
                break
        if at is None and off_page(first.bbox(), *pages):
            first = _onto_page(first, *pages)
        out.append(first)
        owners.append((first, None, runs))
    sheet._gauge_labels = (sig, out)
    sheet._gauge_marks = (sig, marks)
    sheet._gauge_owners = (sig, owners)
    return out


def gauge_owners(project, sheet):
    """[(label Text, its oval or None, [[wire ids of each run it labels]])] of the sheet's
    gauge labels (gauge_labels): what Scoot slides along when one is clicked."""
    gauge_labels(project, sheet)
    got = getattr(sheet, "_gauge_owners", None)
    return got[1] if got is not None else []


def gauge_marks(project, sheet):
    """The ovals round groups of wires that share a gauge label and the leader from each to
    its label: [(center, half width across, half length along, upright, [leader points])],
    worked out with gauge_labels (the owner, 0.18.5: "can we have like a 3d circle that goes
    around the 3 wires to say what gauge they all are?", asked: an oval and a leader line)."""
    gauge_labels(project, sheet)
    got = getattr(sheet, "_gauge_marks", None)
    return got[1] if got is not None else []


def _ring(sheet, members, text, gh, taken, placed, at=None):
    """(label Text, mark) for a group of wires side by side: an oval across them where they
    run along each other, clear of crossings, a leader from its outside end out at 45 degrees
    and a short tail, the label level after it; or None when there's no clear spot. at: the
    point Scoot put it at (Wire.gauge_at): the oval there (within the stretch side by side),
    the leader whichever way is clear, else up or right."""
    from .geometry import segment_hits_rect
    from .model import text_width
    up = abs(members[0][0][1] - members[0][1][1]) > abs(members[0][0][0] - members[0][1][0])
    across = sorted(a[0] if up else a[1] for a, _b in members)
    lo = max(min(a[1], b[1]) if up else min(a[0], b[0]) for a, b in members)
    hi = min(max(a[1], b[1]) if up else max(a[0], b[0]) for a, b in members)
    if hi - lo < 3 * gh:
        return None                     # (too short a stretch side by side)
    pad, thin = 1.2 * gh, 1.0 * gh
    c_across = (across[0] + across[-1]) / 2.0
    half = (across[-1] - across[0]) / 2.0 + pad
    w = text_width(text, gh)
    L = 3.0 * gh
    tail = 1.5 * gh

    def hits(box):
        if taken(box) or any(box[0] < q[2] and box[2] > q[0] and box[1] < q[3] and
                             box[3] > q[1] for q in (t.bbox() for t in placed)):
            return True
        return any(segment_hits_rect(p0, p1, box) for o in sheet.query(box)
                   if getattr(o, "kind", "") == "wire"
                   for p0, p1 in zip(o.points, o.points[1:]))
    fs = (0.5, 0.35, 0.65, 0.2, 0.8, 0.1, 0.9)
    if at is not None:
        fs = (min(1.0, max(0.0, ((at[1] if up else at[0]) - lo) / (hi - lo))),)
    first = None
    for f in fs:
        along = lo + (hi - lo) * f
        for sgn in (1.0, -1.0):         # (the leader up / right first, then the other way)
            if up:
                start = (c_across + half, along)
                bend = (start[0] + L, along + sgn * L)
                end = (bend[0] + tail, bend[1])
                t = Text((end[0] + 0.4 * gh + w / 2.0, end[1] - gh / 2.0), text, gh, 0.0,
                         "center")
                ring_box = (c_across - half, along - thin, c_across + half, along + thin)
            else:
                start = (along, c_across - half)
                bend = (along + sgn * L, start[1] - L)
                end = (bend[0] + sgn * tail, bend[1])
                t = Text(((end[0] + sgn * (0.4 * gh + w / 2.0)), end[1] - gh / 2.0), text, gh,
                         0.0, "center")
                ring_box = (along - thin, c_across - half, along + thin, c_across + half)
            mark = ((c_across, along) if up else (along, c_across), half, thin, up,
                    [start, bend, end])
            if first is None:
                first = (t, mark)
            box = t.bbox()
            if hits(box):
                continue
            # (the oval not on a wire's number or a crossing: it sits on the group's wires
            # only, which it is drawn round)
            if taken(ring_box):
                continue
            return t, mark
    return first if at is not None else None


def _beside_numbers(project, sheet, h):
    """A function (text, height, a, b) -> Text or None: the gauge label in line with the wire
    number on the piece a-b, just after it (right of it across, above it upright) or else just
    before it, when the piece is long enough and nothing else is in the way (the owner,
    0.18.4: "I would like the verbiage of the awg and color to be intuitively side-by-side if
    there's enough room"). None: no number on that piece, or no room."""
    from .geometry import segment_hits_rect
    from .model import text_width
    cell = 4.0 * h
    nums = {}
    taken = _text_boxes(labels(project, sheet), cell)
    page, tb = page_bounds(project, sheet)
    for t in labels(project, sheet):
        x0, y0, x1, y1 = t.bbox()
        up = abs(t.angle - 90.0) < 1e-6
        if not up and abs(t.angle) > 1e-6:
            continue
        across = (x0 + x1) / 2.0 if up else (y0 + y1) / 2.0
        nums.setdefault((up, int(across // cell)), []).append(t)
    gap = 0.6 * h

    def place(text, gh, a, b):
        up = abs(a[1] - b[1]) > abs(a[0] - b[0])
        if up and abs(a[0] - b[0]) > 1e-9 or not up and abs(a[1] - b[1]) > 1e-9:
            return None
        line = a[0] if up else a[1]
        lo, hi = sorted((a[1], b[1]) if up else (a[0], b[0]))
        best = None
        k = int(line // cell)
        for kk in (k - 1, k, k + 1):
            for t in nums.get((up, kk), ()):
                x0, y0, x1, y1 = t.bbox()
                across = (x0 + x1) / 2.0 if up else (y0 + y1) / 2.0
                along0, along1 = (y0, y1) if up else (x0, x1)
                d = abs(across - line)
                if d <= 2.5 * h and along0 >= lo - 1e-9 and along1 <= hi + 1e-9 and \
                        (best is None or d < best[0]):
                    best = (d, t, across, along0, along1)
        if best is None:
            return None
        _d, t, across, along0, along1 = best
        w = text_width(text, gh)
        probe = Text((0.0, 0.0), text, gh, 90.0 if up else 0.0, "center").bbox()
        off = ((probe[0] + probe[2]) / 2.0, (probe[1] + probe[3]) / 2.0)
        for c in (along1 + gap + w / 2.0, along0 - gap - w / 2.0):
            if c - w / 2.0 < lo + gap or c + w / 2.0 > hi - gap:
                continue                # (past the piece's end: no room)
            cx, cy = (across, c) if up else (c, across)
            q = Text((cx - off[0], cy - off[1]), text, gh, 90.0 if up else 0.0, "center")
            box = q.bbox()
            if any(o.kind == "wire" and any(segment_hits_rect(p0, p1, box)
                                            for p0, p1 in zip(o.points, o.points[1:]))
                   for o in sheet.query(box)) or blocked(box, (a, b)):
                continue                # (another wire, its own bend, a number or a symbol
                                        # in the way)
            return q
        return None

    def blocked(box, piece=None):
        """Is box on a wire number or a symbol (its drawing and texts: the owner, Dec 7 2026,
        a gauge label over a drive's "Dig Com")? A block the labeled piece (a-b) runs inside,
        a border or frame put in as a block, doesn't count."""
        if taken(box) or off_page(box, page, tb):
            return True
        mid = None if piece is None else ((piece[0][0] + piece[1][0]) / 2.0,
                                          (piece[0][1] + piece[1][1]) / 2.0)
        for o in sheet.query(box):
            if getattr(o, "kind", "") != "insert":
                continue
            b = o.bbox()
            if not b or not (box[0] < b[2] and box[2] > b[0] and box[1] < b[3] and
                             box[3] > b[1]):
                continue
            if mid is not None and b[0] < mid[0] < b[2] and b[1] < mid[1] < b[3]:
                continue
            return True
        return False
    place.taken = blocked
    return place


def page_bounds(project, sheet):
    """(the zone frame: inside the border and its zone strips, a title block strip left out;
    the corner title block's box or None) of sheet: where its gauge labels may go (the owner,
    Dec 11 2026: "the wire gauge and color label should avoid the border. It should treat
    inside the title block as page bounds"; a bundle's label went out over the row letters)."""
    # (kept till the project changes: it reads the title block's extents, and gauge_labels'
    # cache check asks for it on every call, three a sheet per detail view drawn: 0.34 s more
    # for 1,000 of them, the self-test's "detail views" budget)
    key = (id(project), id(sheet), project.revision)
    got = getattr(sheet, "_page_bounds", None)
    if got is not None and got[0] == key:
        return got[1]
    from .sheetframe import title_block_rect
    tb = None
    if not sheet.reserve and sheet is not project.title_block:
        tb = title_block_rect(project, sheet)
    out = (sheet.zone_frame(), tb)
    sheet._page_bounds = (key, out)
    return out


_IN = 1e-9


def _onto_page(t, page, tb):
    """The label t slid the least way onto the page and off the title block, when no spot
    along its wire is (a label longer than the room beside its wire: the sweep, 0.39, seed
    12409, step 1544, texts sized for 1:12 on a 1:2 sheet, an 11" label 2.6" in from the edge,
    half of it off the sheet). Where it can't fit, its left or bottom edge at the page's."""
    x0, y0, x1, y1 = t.bbox()
    # (each slide goes _IN further, so that rounding the moved box can't leave it a hair
    # outside: on Windows' letter widths one came to rest at 0.6249999999999996, the border
    # at 0.625, and off_page still found it off the page)
    dx = page[0] - x0 + _IN if x0 < page[0] or x1 - x0 > page[2] - page[0] else \
        min(0.0, page[2] - x1 - _IN)
    dy = page[1] - y0 + _IN if y0 < page[1] or y1 - y0 > page[3] - page[1] else \
        min(0.0, page[3] - y1 - _IN)
    x0, y0, x1, y1 = x0 + dx, y0 + dy, x1 + dx, y1 + dy
    if tb is not None and x0 < tb[2] and x1 > tb[0] and y0 < tb[3] and y1 > tb[1]:
        # (onto the title block: above it, else left of it, whichever moves it less and
        # stays on the page)
        ways = [(abs(tb[3] - y0), 0.0, tb[3] - y0 + _IN)
                if tb[3] + (y1 - y0) + _IN <= page[3] else None,
                (abs(x1 - tb[0]), tb[0] - x1 - _IN, 0.0)
                if tb[0] - (x1 - x0) - _IN >= page[0] else None]
        ways = [w for w in ways if w is not None]
        if ways:
            _d, ex, ey = min(ways)
            dx, dy = dx + ex, dy + ey
    return t.copy(pos=(t.pos[0] + dx, t.pos[1] + dy))


def off_page(box, page, tb):
    """Is box (x0, y0, x1, y1) not wholly inside page, or on the title block tb?"""
    if box[0] < page[0] or box[1] < page[1] or box[2] > page[2] or box[3] > page[3]:
        return True
    return tb is not None and box[0] < tb[2] and box[2] > tb[0] and box[1] < tb[3] and \
        box[3] > tb[1]


def _text_boxes(texts, cell):
    """A function box -> True when it overlaps one of the texts (kept in cells of cell)."""
    grid = {}
    for t in texts:
        b = t.bbox()
        for i in range(int(b[0] // cell), int(b[2] // cell) + 1):
            for j in range(int(b[1] // cell), int(b[3] // cell) + 1):
                grid.setdefault((i, j), []).append(b)

    def hits(box):
        for i in range(int(box[0] // cell), int(box[2] // cell) + 1):
            for j in range(int(box[1] // cell), int(box[3] // cell) + 1):
                for b in grid.get((i, j), ()):
                    if box[0] < b[2] and box[2] > b[0] and box[1] < b[3] and box[3] > b[1]:
                        return True
        return False
    return hits


BUNDLE_GAP = 0.75      # wires side by side this close (paper inches) share one gauge label


def bundle_spot(sheet, runs, p):
    """Where Scoot puts a label shared by the runs of a bundle (their oval) when p is clicked:
    {wire id: distance along it} of one wire of each run, the run nearest p at the point of
    its piece nearest p and every other run at that point across, on its piece side by side
    with it (so they stay one bundle, _one_per_bundle); None when they don't all run side by
    side there (battery seed 631: each run's own nearest spot split the oval in two)."""
    wires_of = [[sheet.entities[i] for i in ids
                 if getattr(sheet.entities.get(i), "kind", "") == "wire"] for ids in runs]
    if not all(wires_of):
        return None
    ref = min((w for ws in wires_of for w in ws), key=lambda w: w.distance(p))
    a, b = min(zip(ref.points, ref.points[1:]), key=lambda ab: _seg_dist(p, *ab))
    up = abs(a[1] - b[1]) > abs(a[0] - b[0])
    if up and abs(a[0] - b[0]) > 1e-6 or not up and abs(a[1] - b[1]) > 1e-6:
        return None                     # (slanted: never in a bundle)
    q = _closest_on(p, a, b)
    along, across = (q[1], q[0]) if up else (q[0], q[1])
    reach = BUNDLE_GAP * sheet.k() * len(runs)
    out, pieces = {}, []
    for ws in wires_of:
        best = None
        for w in ws:
            for c, d in zip(w.points, w.points[1:]):
                if (abs(c[1] - d[1]) > abs(c[0] - d[0])) != up:
                    continue
                x = c[0] if up else c[1]
                if abs((d[0] if up else d[1]) - x) > 1e-6 or abs(x - across) > reach:
                    continue
                lo, hi = sorted((c[1], d[1]) if up else (c[0], d[0]))
                if not lo - 1e-9 <= along <= hi + 1e-9:
                    continue
                if best is None or abs(x - across) < best[0]:
                    best = (abs(x - across), w, c, d, (x, along) if up else (along, x))
        if best is None:
            return None
        _d, w, c, d, at = best
        out[w.id] = round(w.length_at(at), 6)
        pieces.append(("", [""], c, d))
    if len(_one_per_bundle(pieces, BUNDLE_GAP * sheet.k())) != 1:
        return None
    return out


def _one_per_bundle(bests, gap):
    """Of the runs' labeled pieces [(gauge, [color], a, b)], one for each bundle: runs of one
    gauge whose pieces run side by side, the same way, no farther apart than gap and along
    each other for at least half the shorter one (the conductors from a starter to a drive,
    a bus). The bundle's label goes on its outside wire (the rightmost of upright ones, the
    lowest of those across: labels go right of upright wires and under the others) and names
    their colors once each, in order across the bundle (top to bottom, left to right): 12 AWG
    BRN, ORG, YEL. The owner, 0.18.4: "I don't need 12awg black on every wire ... Can this
    intuitively mark the gauge and color of one wire instead of all of them?"; for a bus of
    three colors, "one label per group", the colors listed."""
    rows = {}
    for i, (g, _c, a, b) in enumerate(bests):
        up = abs(a[1] - b[1]) > abs(a[0] - b[0])
        if up and abs(a[0] - b[0]) > 1e-6 or not up and abs(a[1] - b[1]) > 1e-6:
            continue                    # (slanted: labeled on its own)
        across = a[0] if up else a[1]   # (where it is, across its way)
        lo, hi = sorted((a[1], b[1]) if up else (a[0], b[0]))
        rows.setdefault((g, up), []).append((across, lo, hi, i))
    up_ = list(range(len(bests)))

    def find(i):
        while up_[i] != i:
            up_[i] = up_[up_[i]]
            i = up_[i]
        return i
    for items in rows.values():
        items.sort()
        for k, (x, lo, hi, i) in enumerate(items):
            for x2, lo2, hi2, j in items[k + 1:]:
                if x2 - x > gap:
                    break
                if min(hi, hi2) - max(lo, lo2) >= 0.5 * min(hi - lo, hi2 - lo2) > 0:
                    up_[find(j)] = find(i)
    members = {}
    for i, (g, colors, a, b) in enumerate(bests):
        up = abs(a[1] - b[1]) > abs(a[0] - b[0])
        # (the outside one: farthest right, or lowest; the colors in order across)
        members.setdefault(find(i), []).append((a[0] if up else -a[1], i))
    out = []
    for r in sorted(members, key=lambda r: min(i for _s, i in members[r])):
        ms = sorted(members[r])
        g, _c, a, b = bests[ms[-1][1]]
        colors = []
        for _s, i in ms:
            for c in bests[i][1]:
                if c not in colors:
                    colors.append(c)
        out.append((g, colors, a, b, [bests[i][2:4] for _s, i in ms]))
    return out


_CELL = 0.5


def _busy_points(sheet):
    """Where wires cross or join on a sheet, in cells of _CELL inches: {cell: [point]}."""
    from . import crossings, wires
    out = {}
    pts = [p for p, _s, _o in crossings.found(sheet)] + list(wires.junctions(sheet))
    for p in pts:
        out.setdefault((int(p[0] // _CELL), int(p[1] // _CELL)), []).append(p)
    return out


def _clear_spot(a, b, busy):
    """The middle of the longest stretch of the piece a-b with no crossing or junction on it
    (so a wire number doesn't sit on a crossing's gap or loop, or on a dot); the middle of the
    piece when nothing is on it."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    if L < 1e-9:
        return a
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    ts = [0.0, L]
    i0, i1 = sorted((int(a[0] // _CELL), int(b[0] // _CELL)))
    j0, j1 = sorted((int(a[1] // _CELL), int(b[1] // _CELL)))
    if (i1 - i0 + 3) * (j1 - j0 + 3) > len(busy):
        # (a piece longer than the cells in use: those cells, not every one along it; a wire
        # a million inches long took two million steps on every repaint, the Linux build's
        # battery, seed 306)
        near = [q for (i, j), qs in busy.items()
                if i0 - 1 <= i <= i1 + 1 and j0 - 1 <= j <= j1 + 1 for q in qs]
    else:
        near = [q for i in range(i0 - 1, i1 + 2) for j in range(j0 - 1, j1 + 2)
                for q in busy.get((i, j), ())]
    for q in near:
        t = (q[0] - a[0]) * ux + (q[1] - a[1]) * uy
        if 1e-6 < t < L - 1e-6 and abs((q[0] - a[0]) * uy - (q[1] - a[1]) * ux) <= 1e-6:
            ts.append(t)
    if len(ts) == 2:
        return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    ts.sort()
    gaps = [(ts[k + 1] - ts[k], -abs((ts[k] + ts[k + 1]) / 2 - L / 2), k)
            for k in range(len(ts) - 1)]
    _g, _c, k = max(gaps)
    t = (ts[k] + ts[k + 1]) / 2
    return (a[0] + ux * t, a[1] + uy * t)


# ---- off-sheet connectors -------------------------------------------------------------------
def connectors(project):
    """{name: [(sheet, connector)]} of the project's off-sheet connectors."""
    out = {}
    for s in project.sheets:
        for e in s.inserts():
            if e.defn is not None and e.defn.wiring == "link":
                name = e.attrs.get("TAG", "").strip().upper()
                if name:
                    out.setdefault(name, []).append((s, e))
    return out


def next_name(project, sheet):
    """The name offered for a new connector: one waiting for its other end on another sheet
    (the first in order), else the lowest unused A, B... Z, AA..."""
    got = connectors(project)
    for name in sorted(got, key=lambda n: (len(n), n)):
        ends = got[name]
        # (a fan in/out marker waiting for its other end is the FAN command's: fans.py)
        if len(ends) == 1 and ends[0][0] is not sheet and ends[0][1].block != FAN_MARKER:
            return name
    i = 0
    while letters(i) in got:
        i += 1
    return letters(i)
