"""The program's own M12 connector (0.31.1; the owner, Nov 30 2026: an M12 5-pin A-coded
connector, "a schematic symbol and face-view panel footprints, male and female"): one schematic
symbol with pins 1 to 5, a face-view footprint for each gender with its contacts as the
block's pins (so Terminal wire labels and the Device wiring list find them), and a part for
each gender tying the two together. No Qt here; the library lists them with the other built-in
blocks (library.Library.builtins, builtin_parts).

What the drawings follow (found Nov 30 2026; IEC 61076-2-101 itself, sold by the IEC, not read):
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
"""

import math

from .footprints_generic import MM, _fp
from .library import Part
from .model import Arc, Circle, Line, Text
from .symbols_jic import PIN, ROW, _box, _sym

SYMBOL = "M12 connector 5-pin"
MALE, FEMALE = "M12 5-pin male", "M12 5-pin female"
PREFIX = "X"            # (the owner tags them X01; X is IEC 81346-2's class for connectors too)
NAMES = ("1", "2", "3", "4", "5")
COLORS = {"1": "BN", "2": "WH", "3": "BU", "4": "BK", "5": "GY"}

# where each contact is on the face, viewed from the mating side with the key up: degrees
# counterclockwise from the right (5 in the middle)
ANGLES = {"male": {"1": 45.0, "2": 135.0, "3": 225.0, "4": 315.0},
          "female": {"1": 135.0, "2": 45.0, "3": 315.0, "4": 225.0}}
PITCH = 5.0 * MM        # the contacts' circle (its diameter)
PIN_D = 1.0 * MM        # a contact's diameter
NUT = 14.8 * MM         # the coupling nut's diameter
THREAD = 12.0 * MM      # M12 x 1
INSERT = 9.0 * MM       # the contact carrier (drawn by eye)
KEY = 1.4 * MM          # the key's (keyway's) width (drawn by eye)

COLOR_TEXT = ("Sensor cable colors (IEC 60947-5-2): 1 BN, 2 WH, 3 BU, 4 BK, 5 GY (some "
              "5-wire cordsets have GN/YE on 5: check the cordset's data sheet)")


def face_pins(gender):
    """The footprint's pins: each contact's name and place, in inches, mating side, key up."""
    r = PITCH / 2.0
    out = [{"name": n, "pos": (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))}
           for n, a in sorted(ANGLES[gender].items())]
    return out + [{"name": "5", "pos": (0.0, 0.0)}]


def _carrier():
    """The contact carrier's circle with the coding notch at the top: the circle (of radius R)
    left open where a circle of the key's half width centered on its top cuts it, and that
    circle's part inside it."""
    big, k = INSERT / 2.0, KEY / 2.0
    phi = math.degrees(2.0 * math.asin(k / (2.0 * big)))
    right = math.radians(90.0 - phi)
    a = math.degrees(math.atan2(big * math.sin(right) - big, big * math.cos(right)))
    return [Arc((0.0, 0.0), big, 90.0 + phi, 90.0 - phi), Arc((0.0, big), k, 180.0 - a, a)]


NUM_H = 1.0 * MM        # the contacts' numbers' height (real size, as the face)


def _face(gender):
    """The nut, the thread, the carrier with its notch, each contact (a pin: two rings, drawn
    solid in the makers' drawings; a socket: its opening) and its number: 1-4 out on the
    diagonal between the carrier and the thread, 5 under the middle."""
    ents = [Circle((0.0, 0.0), NUT / 2.0), Circle((0.0, 0.0), THREAD / 2.0)] + _carrier()
    out = (INSERT + THREAD) / 4.0
    for p in face_pins(gender):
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


def footprints():
    out = []
    for name, gender, what in ((MALE, "male", "pins: 1 upper right, 2 upper left, 3 lower "
                                               "left, 4 lower right (counterclockwise)"),
                               (FEMALE, "female", "sockets: 1 upper left, 2 upper right, 3 "
                                                  "lower right, 4 lower left (clockwise)")):
        b = _fp(name, "Connectors", NUT, NUT, (), rail=False, pins=face_pins(gender))
        b.entities = _face(gender)          # (round: no square outline)
        b.tag_pos = (0.0, -NUT / 2.0 - 0.15)    # (the tag under it, as the owner draws it)
        b.description = (
            "M12 connector, A-coded, 5-pin, %s (IEC 61076-2-101), face view from the mating "
            "side, key up: %s, 5 in the middle. Coupling nut 14.8 mm, contacts on a 5 mm "
            "circle. %s" % (gender, what, COLOR_TEXT))
        out.append(b)
    return out


def symbols():
    """The schematic symbol: a column of contacts 1 to 5, 1/4" apart, wires landing on the
    left (as the drive's control terminals), each contact's number in the box and its mating
    side on the right."""
    o, pins = [], []
    top, bottom = ROW / 2.0, -(len(NAMES) - 0.5) * ROW
    o.append(_box(-0.125, bottom, 0.125, top))
    for i, n in enumerate(NAMES):
        y = -i * ROW
        if i:
            o.append(Line((-0.125, y + ROW / 2.0), (0.125, y + ROW / 2.0)))
        o += [Line((-PIN, y), (-0.125, y)), Text((0.0, y - 0.035), n, 0.07, align="center"),
              Line((0.125, y), (0.1875, y)), Line((0.25, y + 0.0625), (0.1875, y)),
              Line((0.1875, y), (0.25, y - 0.0625))]
        pins.append({"name": n, "pos": (-PIN, y)})
    o.append(Text((0.0, bottom - 0.11), "M12", 0.07, align="center"))
    return [_sym(SYMBOL, "JIC/Wiring", o, "device", "", PREFIX, pins, tag=(0.0, top + 0.1),
                 description="M12 connector, A-coded, 5-pin (IEC 61076-2-101): contacts 1-4 "
                             "around, 5 in the middle. %s. Its footprints: %s, %s (the parts "
                             "of those names)" % (COLOR_TEXT, MALE, FEMALE))]


def parts():
    """A part a gender, each the symbol with its footprint (no maker: any M12 A-coded 5-pin
    connector of that gender)."""
    return [Part("generic-m12-5p-" + g, builtin=True, description="M12 5-pin A-coded "
                 "connector, %s (%s)" % (g, "pins" if g == "male" else "sockets"),
                 symbol=SYMBOL, footprint=fp, notes="Any maker's M12 A-coded 5-pin "
                 "connector of this gender: put the one you buy in its catalog number. "
                 + COLOR_TEXT)
            for g, fp in (("male", MALE), ("female", FEMALE))]
