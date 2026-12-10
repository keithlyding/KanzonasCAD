"""The wire layer a new wire takes from the pin it starts on (the owner, 0.22.1: "Yes, on the
auto wire layer", to the mapping offered: PLC I/O on 24VDC BLU, commons on BLU-WHT, motor and
drive terminals on 480 V, 120 V control on 120V RED; and per-pin defaults in the block editor).

A pin's own wire layer (Pins..., in a block's tab) comes first; else the block's kind says:
  - a PLC module's input or output point (or a PLC input or output symbol), its V or +VDC:
    24VDC BLU; its common (C, COM, DC COM 1, GND-0, RTN-n, ANLG Com, 0V, -V): 24VDC BLU-WHT;
  - a motor's or drive's power terminal (L1-L3, T1-T3, U, V, W): 480V BLK; its ground (PE,
    GND): 480V GRN;
  - a control transformer's H terminals: 480V BLK; X1: 120V RED; X2: 120V WHT;
  - a power supply's L: 120V RED; N: 120V WHT; +: 24VDC BLU; -: 24VDC BLU-WHT.
Only a layer the project has is used (Add wire layers puts the preset's in), and only while
Project properties' "A wire takes its layer from the pin it starts on" is on.

Before those, a wire started (or ended) on a pin of a block the current passes straight through
(Block properties, Wire layer passes through: Benji, Dec 2026, brown, orange and yellow wires
into a contactor's L1-L3 come out of T1-T3 the same) takes the layer of the wire on the pin
across from it (through_layer). On by default for contacts, fuses, breakers, disconnects,
overloads, reactors, distribution blocks, terminals and starters; never for a transformer, a
power supply, a drive or a PLC module, where the conductor changes (the owner, Dec 10 2026).

No Qt here."""

import re

from . import geometry as G

_TERMINAL = re.compile(r"^(\S+)\s+(.+)$")
# (an analog channel's voltage or current terminal too, V IN 0+, IOUT-2; and the Allen-Bradley
# modules' commons and supplies as Rockwell prints them, 0.29: DC COM 1, GND-0, RTN OUT-0,
# ANLG COM, DC NEUT, LA-, an analog return, I RTN-0, V/I IN 0-; +VDC, DC-0(+), +24V DC, LA+)
_POINT = re.compile(r"^([VI] ?)?(IN|OUT)([ -]?\d+)?\+?$")
_COMMON = re.compile(r"^(C|COM\S*|DC ?COM( \d+)?|RTN\S*|RTN OUT-\d+|I RTN-\d+|V/I IN \d+-|"
                     r"GND-\d+|ANLG COM|DC NEUT|LA-|0 ?V|-V|DC-|V-)$")
_SUPPLY = re.compile(r"^(V|\+V|V\+|24 ?V|\+24 ?V( DC)?|\+?VDC|DC\+|DC-\d+\(\+\)|LA\+)$")
_POWER = re.compile(r"^([LT][1-3]|[UVW][12]?)$")
_GROUND = re.compile(r"^(PE\d*|GND|G|GRD)$")


def enabled(project):
    return bool(project.settings.get("wire_layer_auto", True))


def _terminal_texts(defn):
    """{pin name: what the block's text beside it says it is} ("3  IN 3": IN 3)."""
    names = {p["name"] for p in defn.pins}
    out = {}
    for e in defn.entities:
        if getattr(e, "kind", "") == "text":
            m = _TERMINAL.match(e.text.strip())
            if m and m.group(1) in names:
                out.setdefault(m.group(1), m.group(2).strip().upper())
    return out


def block_layer(defn, pin):
    """The layer the block's kind gives a wire on pin (its name), or None."""
    pre = (defn.prefix or "").upper()
    name = str(pin).strip().upper()
    if pre == "PLC":
        what = _terminal_texts(defn).get(pin, name)
        if _POINT.match(what) or _SUPPLY.match(what):
            return "24VDC BLU"
        if _COMMON.match(what):
            return "24VDC BLU-WHT"
        return None
    if pre in ("MTR", "VFD"):
        if _GROUND.match(name):
            return "480V GRN"
        return "480V BLK" if _POWER.match(name) else None
    if pre == "T":
        if name.startswith("H"):
            return "480V BLK"
        return {"X1": "120V RED", "X2": "120V WHT"}.get(name)
    if pre == "PS":
        return {"L": "120V RED", "L1": "120V RED", "N": "120V WHT", "+": "24VDC BLU",
                "-": "24VDC BLU-WHT"}.get(name)
    return None


# kinds (tag prefixes) the current passes straight through, and those it never does
PASS_KINDS = ("FU", "CB", "DS", "OL", "LR", "DB", "TB", "M")
NEVER_PASS = ("T", "PS", "VFD", "PLC")
_COIL_PIN = re.compile(r"^A\d+$")
_SIDE_TOL = 1e-6


def passes_by_kind(defn):
    """Whether a block of this kind passes a wire's layer through when not set on it: a
    contact (not a lamp), or a fuse, breaker, disconnect, overload, reactor, distribution
    block, terminal or starter that isn't a coil (A1, A2)."""
    pre = (defn.prefix or "").upper()
    if pre in NEVER_PASS:
        return False
    if defn.contact and defn.contact != "LAMP":
        return True
    return pre in PASS_KINDS and not any(_COIL_PIN.match(p["name"].upper()) for p in defn.pins)


def passes(defn):
    """Whether a wire on one of the block's pins takes the layer of the one across (Block
    properties, Wire layer passes through; never for a transformer, power supply, drive or PLC
    module)."""
    if defn is None or defn.kind != "symbol" or (defn.prefix or "").upper() in NEVER_PASS:
        return False
    if defn.pass_layer:
        return defn.pass_layer == "on"
    return passes_by_kind(defn)


def across(defn, pin):
    """The names of the pins across the block from pin (L1: T1; a fuse's 1: 2; a
    distribution block's IN: every OUT, an OUT: IN), by where they are: its pins on its two
    sides, the pin straight across, or all of the other side when one side has a single pin."""
    pins = [(p["name"], p["pos"]) for p in defn.pins]
    if len(pins) < 2:
        return []
    xs = [q[0] for _n, q in pins]
    left, right = min(xs), max(xs)
    if right - left <= _SIDE_TOL:
        return []
    sides = ([(n, q) for n, q in pins if abs(q[0] - left) <= _SIDE_TOL],
             [(n, q) for n, q in pins if abs(q[0] - right) <= _SIDE_TOL])
    for i, side in enumerate(sides):
        me = next((q for n, q in side if n == pin), None)
        if me is None:
            continue
        other = sides[1 - i]
        if len(side) == 1 or len(other) == 1:
            return [n for n, _q in other]
        return [n for n, q in other if abs(q[1] - me[1]) <= _SIDE_TOL]
    return []


def through_layer(project, sheet, pts, tol):
    """(layer, insert, pin across) a wire through pts takes from the wire on the pin across
    from its start's pin (else its end's) on a block that passes it through; None when there
    is none (or Project properties' setting is off)."""
    if not enabled(project) or len(pts) < 2:
        return None
    for q in (pts[0], pts[-1]):
        for ins, name in pins_at(sheet, q, tol):
            if not passes(ins.defn):
                continue
            where = dict(ins.pin_points())
            for other in across(ins.defn, name):
                p = where.get(other)
                if p is None:
                    continue
                for o in sheet.query_point(p, tol):
                    if getattr(o, "kind", "") == "wire" and o.touches(p, tol) and \
                            o.layer in project.layers:
                        return o.layer, ins, other
    return None


def pin_layer(project, defn, pin):
    """The layer a wire started on this pin goes on, or None: the pin's own, else the block's
    kind's, either only when the project has that layer."""
    if defn is None:
        return None
    own = next((p.get("layer") for p in defn.pins if p["name"] == pin), None)
    for name in (own, block_layer(defn, pin)):
        if name and name in project.layers:
            return name
    return None


def pins_at(sheet, q, tol):
    """[(insert, pin name)] of the symbols' pins at q."""
    out = []
    for o in sheet.query_point(q, tol):
        if getattr(o, "kind", "") != "insert" or getattr(o, "defn", None) is None:
            continue
        for name, p in o.pin_points():
            if G.dist(p, q) <= tol:
                out.append((o, name))
    return out


def layer_for(project, sheet, pts, tol):
    """(layer, insert, pin) a wire through pts takes from its start's pin, else its end's;
    None when neither says (or the setting is off)."""
    if not enabled(project) or len(pts) < 2:
        return None
    for q in (pts[0], pts[-1]):
        for ins, name in pins_at(sheet, q, tol):
            got = pin_layer(project, ins.defn, name)
            if got is not None:
                return got, ins, name
    return None
