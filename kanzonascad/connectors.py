"""The program's own M12 connectors (0.31.1; the owner, Nov 30 2026: an M12 5-pin A-coded
connector, "a schematic symbol and face-view panel footprints, male and female", then an M12
4-pin D-coded one for Ethernet): for each coding one schematic symbol with its contacts as
pins, a face-view footprint for each gender with its contacts as the block's pins (so Terminal
wire labels and the Device wiring list find them), and a part for each gender tying the two
together. No Qt here; the library lists them with the other built-in blocks
(library.Library.builtins, builtin_parts).

What the drawings follow (found Nov 30 2026; IEC 61076-2-101 itself, sold by the IEC, not read).

A-coded, 5-pin:
- Contact arrangement, viewed from the mating side (the face that plugs in), key up. Three
  makers' drawings agree:
  Phoenix Contact 1422985 (SAC-5P-M12MS/1,2-PUR/M12FS, data sheet pages 5 and 6, "Pin
  assignment M12 socket, 5-pos., A-coded, socket side view" and "... male connector ... male
  side"; https://www.phoenixcontact.com/in/products/1422985, read as
  https://docs.rs-online.com/5e66/A700000014270722.pdf), binder 99 3441 200 05 (male) and
  99 3442 458 05 (female), "Contact arrangement (Plug-in side)"
  (https://docs.rs-online.com/35d1/A700000015166715.pdf,
  https://docs.rs-online.com/8f30/A700000015333958.pdf), and Murrelektronik 7000-12041-6150300
  (male, https://docs.rs-online.com/2799/A700000016091525.pdf):
    male (pins):     1 upper right, 2 upper left, 3 lower left, 4 lower right
                     (1-2-3-4 counterclockwise), 5 in the middle;
    female (sockets): 1 upper left, 2 upper right, 3 lower right, 4 lower left
                     (1-2-3-4 clockwise, the male's mirror image), 5 in the middle;
  the coding key (male) or keyway (female) between 1 and 2, 45 degrees from each. The owner's
  own drawing (1 upper left, 2 upper right, 3 lower right, 4 lower left, the notch on top) is
  the female face, or the male seen from its wiring side.
- Sizes: contacts on a 5 mm circle, 90 degrees apart (binder 99 3441 200 05, conductor layout:
  "Ø 5", PCB holes Ø 1.3 mm for its pins, so the pins about 1 mm); the coupling nut Ø 14.8 mm
  (Phoenix Contact 1422985's dimension drawings); the thread M12 x 1. The contact carrier's
  Ø 9 mm and the key's width (1.4 mm) are drawn by eye from those drawings, not dimensioned
  in any of them.
- Wire colors (IEC 60947-5-2's for sensor cables): 1 brown, 2 white, 3 blue, 4 black, 5 gray,
  as Amphenol LTW's MPronto-12 5-wire cordsets give them (AutomationDirect's catalog page,
  https://cdn.automationdirect.com/static/specs/mprontom12acodepigtail.pdf). Phoenix Contact
  1422985 and Murrelektronik's 7000-12041 cordsets have green-yellow on 5 instead (their data
  sheets above): the description says so.

D-coded, 4-pin (Ethernet 100 Mbit/s: PROFINET, EtherNet/IP, EtherCAT):
- Contact arrangement, mating side, main key up: the same places as the A-coded 1 to 4 (male
  1 upper right, 2 upper left, 3 lower left, 4 lower right, counterclockwise; female the
  mirror image, clockwise), no middle contact, the main key between 1 and 2, wider than the
  A-coded one, and a second, small key 106.5 degrees round from it, between 2 and 3
  (clockwise from the main key on the female's face, counterclockwise on the male's: its
  mirror image). binder 86 0536 1000 00404
  (female, series 876, "Contact arrangement (Plug-in side)": 1 left, 2 top, 3 right, 4 bottom,
  the main keyway 45 degrees from 2 toward 1, the small one 61.5 degrees from 2 toward 3;
  https://docs.rs-online.com/7ecf/A700000015165703.pdf) and Murrelektronik 7000-44511-6590500
  (male) and 7000-44851-7940065 (female) (https://docs.rs-online.com/e27c/A700000016092033.pdf,
  https://docs.rs-online.com/253d/A700000016092133.pdf), drawn key down, agree.
- Sizes: contacts on a 5 mm circle (Conec 43-03920, D-coded female, PCB drilling "Ø5" at 45
  degrees; https://docs.rs-online.com/3a93/A700000012928486.pdf), pins Ø 1 mm (binder 876:
  "4+5pol. Ø 1"); the knurled nut Ø 15.5 mm (Murrelektronik 7000-44511's dimension drawing).
  The keys' widths and depths are drawn by eye.
- Signals: 1 TD+, 2 RD+, 3 TD-, 4 RD- (a device's port, MDI). Murrelektronik 7000-44851's
  M12-to-RJ45 wiring diagram takes M12 1, 2, 3, 4 to RJ45 1, 3, 2, 6, the RJ45's TD+, RD+,
  TD-, RD- in 10/100BASE-TX; a switch's port (MDI-X) swaps TD and RD.
- Wire colors (PROFINET): 1 yellow, 2 white, 3 orange, 4 blue (Murrelektronik 7000-44511 and
  7000-44851 above). Other makers' Ethernet cordsets may use other colors: the description
  says to check the cordset's data sheet.
"""

import math

from .footprints_generic import MM, _fp
from .library import Part
from .model import Arc, Circle, Line, Polyline, Text
from .symbols_jic import PIN, ROW, _box, _sym

PREFIX = "X"            # (the owner tags them X01; X is IEC 81346-2's class for connectors too)
PITCH = 5.0 * MM        # the contacts' circle (its diameter), both codings
PIN_D = 1.0 * MM        # a contact's diameter
THREAD = 12.0 * MM      # M12 x 1
INSERT = 9.0 * MM       # the contact carrier (drawn by eye)
NUM_H = 1.0 * MM        # the contacts' numbers' height (real size, as the face)
# where contacts 1-4 are on the face, viewed from the mating side with the (main) key up:
# degrees counterclockwise from the right (A-coded and D-coded alike)
ANGLES = {"male": {"1": 45.0, "2": 135.0, "3": 225.0, "4": 315.0},
          "female": {"1": 135.0, "2": 45.0, "3": 315.0, "4": 225.0}}
SECOND_KEY = 106.5      # the D-coded small key: degrees round from the main key, clockwise
                        # on the female's face, counterclockwise on the male's


class Coding:
    """One M12 coding: its symbol's, footprints' and parts' names, contacts, signals, colors
    and drawing."""

    def __init__(self, letter, contacts, nut, signals, colors, color_note, key):
        self.letter = letter
        self.names = tuple(str(i + 1) for i in range(contacts))
        self.symbol = "M12 connector %d-pin %s-coded" % (contacts, letter)
        self.male = "M12 %s-coded %d-pin male" % (letter, contacts)
        self.female = "M12 %s-coded %d-pin female" % (letter, contacts)
        self.nut = nut
        self.signals = signals          # {contact: what it carries} (none: not shown)
        self.colors = colors
        self.color_note = color_note
        self.key = key                  # "round": A's notch; "D": a wide one and a small one

    def footprint(self, gender):
        return self.male if gender == "male" else self.female

    def what(self):
        return "M12 connector, %s-coded, %d-pin (IEC 61076-2-101)" % (self.letter,
                                                                         len(self.names))

    def wiring_text(self):
        bits = []
        if self.signals:
            bits.append("Signals: " + ", ".join("%s %s" % (n, self.signals[n])
                                                for n in self.names))
        bits.append(self.color_note % ", ".join("%s %s" % (n, self.colors[n])
                                               for n in self.names))
        return ". ".join(bits)


A = Coding("A", 5, 14.8 * MM, {}, {"1": "BN", "2": "WH", "3": "BU", "4": "BK", "5": "GY"},
           "Sensor cable colors (IEC 60947-5-2): %s (some 5-wire cordsets have GN/YE on 5: "
           "check the cordset's data sheet)", "round")
D = Coding("D", 4, 15.5 * MM, {"1": "TD+", "2": "RD+", "3": "TD-", "4": "RD-"},
           {"1": "YE", "2": "WH", "3": "OG", "4": "BU"},
           "PROFINET cable colors: %s (other Ethernet cordsets may differ: check the "
           "cordset's data sheet); a switch's port swaps TD and RD", "D")
CODINGS = (A, D)
KEY = 1.4 * MM          # A: the round notch's width (drawn by eye)
D_KEYS = ((2.6 * MM, 0.8 * MM), (1.0 * MM, 0.6 * MM))   # D: (width, depth) of the main
                                                         # and the small key (drawn by eye)


def face_pins(coding, gender):
    """The footprint's pins: each contact's name and place, in inches, mating side, key up."""
    r = PITCH / 2.0
    out = [{"name": n, "pos": (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))}
           for n, a in sorted(ANGLES[gender].items())]
    if "5" in coding.names:
        out.append({"name": "5", "pos": (0.0, 0.0)})
    return out


def key_angles(coding, gender):
    """Where the carrier's keys are (degrees counterclockwise from the right): the main one on
    top; a D-coded one's small one 106.5 degrees round (clockwise on the female's face)."""
    if coding.key != "D":
        return [90.0]
    return [90.0, 90.0 + (SECOND_KEY if gender == "male" else -SECOND_KEY)]


def _round_notch():
    """A: the carrier's circle with a round notch at the top: the circle (of radius R) left
    open where a circle of the key's half width centered on its top cuts it, and that circle's
    part inside it."""
    big, k = INSERT / 2.0, KEY / 2.0
    phi = math.degrees(2.0 * math.asin(k / (2.0 * big)))
    right = math.radians(90.0 - phi)
    a = math.degrees(math.atan2(big * math.sin(right) - big, big * math.cos(right)))
    return [Arc((0.0, 0.0), big, 90.0 + phi, 90.0 - phi), Arc((0.0, big), k, 180.0 - a, a)]


def _square_notches(angles):
    """D: the carrier's circle with a square-sided notch at each angle (D_KEYS' sizes, in
    order): the circle's arcs between them and each notch's three sides."""
    big = INSERT / 2.0
    cuts, out = [], []
    for ang, (w, depth) in zip(angles, D_KEYS):
        half = math.degrees(math.asin(w / 2.0 / big))
        t = math.radians(ang)
        u, v = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
        edge = math.sqrt(big * big - w * w / 4.0)

        def at(radial, side, u=u, v=v):
            return (u[0] * radial + v[0] * side, u[1] * radial + v[1] * side)
        out.append(Polyline([at(edge, -w / 2.0), at(edge - depth, -w / 2.0),
                             at(edge - depth, w / 2.0), at(edge, w / 2.0)]))
        cuts.append((ang - half, ang + half))
    cuts.sort(key=lambda c: c[0] % 360.0)
    for i, (_a0, a1) in enumerate(cuts):
        nxt = cuts[(i + 1) % len(cuts)][0]
        out.append(Arc((0.0, 0.0), big, a1, nxt))
    return out


def _face(coding, gender):
    """The nut, the thread, the carrier with its keys, each contact (a pin: two rings, drawn
    solid in the makers' drawings; a socket: its opening) and its number: 1-4 out on the
    diagonal between the carrier and the thread, 5 under the middle."""
    ents = [Circle((0.0, 0.0), coding.nut / 2.0), Circle((0.0, 0.0), THREAD / 2.0)]
    ents += _round_notch() if coding.key == "round" else _square_notches(
        key_angles(coding, gender))
    out = (INSERT + THREAD) / 4.0
    for p in face_pins(coding, gender):
        x, y = p["pos"]
        if gender == "male":
            ents += [Circle(p["pos"], PIN_D / 2.0), Circle(p["pos"], PIN_D / 4.0)]
        else:
            ents.append(Circle(p["pos"], PIN_D * 0.65))
        if p["name"] == "5":
            at = (0.0, -PIN_D * 0.75 - NUM_H)
        else:
            k = out / math.hypot(x, y)
            at = (x * k, y * k - NUM_H / 2.0)
        ents.append(Text(at, p["name"], NUM_H, align="center"))
    return ents


def _turning(gender):
    if gender == "male":
        return "pins: 1 upper right, 2 upper left, 3 lower left, 4 lower right (counterclockwise)"
    return "sockets: 1 upper left, 2 upper right, 3 lower right, 4 lower left (clockwise)"


def footprints():
    out = []
    for c in CODINGS:
        for gender in ("male", "female"):
            name = c.footprint(gender)
            b = _fp(name, "Connectors", c.nut, c.nut, (), rail=False,
                    pins=face_pins(c, gender))
            b.entities = _face(c, gender)           # (round: no square outline)
            b.tag_pos = (0.0, -c.nut / 2.0 - 0.15)  # (the tag under it, as the owner draws it)
            keys = "the key on top, between 1 and 2"
            if c.key == "D":
                keys = "the main key on top, between 1 and 2, a small one between 2 and 3"
            b.description = (
                "%s, %s, face view from the mating side: %s%s; %s. Coupling nut %g mm, "
                "contacts on a 5 mm circle. %s" % (
                    c.what(), gender, _turning(gender),
                    ", 5 in the middle" if "5" in c.names else "", keys,
                    round(c.nut / MM, 1), c.wiring_text()))
            out.append(b)
    return out


def symbols():
    """A schematic symbol a coding: a column of contacts, 1/4" apart, wires landing on the left
    (as the drive's control terminals), each contact's number in the box (and what it carries,
    for the D-coded one) and its mating side on the right."""
    out = []
    for c in CODINGS:
        o, pins = [], []
        right = 0.125 + (0.25 if c.signals else 0.0)
        top, bottom = ROW / 2.0, -(len(c.names) - 0.5) * ROW
        o.append(_box(-0.125, bottom, right, top))
        if c.signals:
            o.append(Line((0.125, top), (0.125, bottom)))
        for i, n in enumerate(c.names):
            y = -i * ROW
            if i:
                o.append(Line((-0.125, y + ROW / 2.0), (right, y + ROW / 2.0)))
            o += [Line((-PIN, y), (-0.125, y)), Text((0.0, y - 0.035), n, 0.07, align="center"),
                  Line((right, y), (right + 0.0625, y)),
                  Line((right + 0.125, y + 0.0625), (right + 0.0625, y)),
                  Line((right + 0.0625, y), (right + 0.125, y - 0.0625))]
            if c.signals:
                o.append(Text((0.25, y - 0.03), c.signals[n], 0.06, align="center"))
            pins.append({"name": n, "pos": (-PIN, y)})
        mid = (right - 0.125) / 2.0
        o.append(Text((mid, bottom - 0.11), "M12 " + c.letter, 0.07, align="center"))
        out.append(_sym(c.symbol, "JIC/Wiring", o, "device", "", PREFIX, pins,
                        tag=(mid, top + 0.1),
                        description="%s: contacts %s. %s. Its footprints: %s, %s (the parts "
                                    "of those names)" % (
                                        c.what(), "1-4 around, 5 in the middle"
                                        if "5" in c.names else "1-4 around", c.wiring_text(),
                                        c.male, c.female)))
    return out


def parts():
    """A part a coding and gender, each the symbol with its footprint (no maker: any M12
    connector of that coding and gender)."""
    out = []
    for c in CODINGS:
        for g in ("male", "female"):
            out.append(Part("generic-m12%s-%dp-%s" % (c.letter.lower(), len(c.names), g),
                            builtin=True, description="M12 %d-pin %s-coded connector, %s (%s)"
                            % (len(c.names), c.letter, g, "pins" if g == "male" else
                               "sockets"),
                            symbol=c.symbol, footprint=c.footprint(g),
                            notes="Any maker's M12 %s-coded %d-pin connector of this gender: "
                                  "put the one you buy in its catalog number. %s" % (
                                      c.letter, len(c.names), c.wiring_text())))
    return out
