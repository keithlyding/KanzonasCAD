"""0.31.1: the M12 connectors (connectors.py; the owner, Nov 30 2026): A-coded 5-pin and D-coded
4-pin (Ethernet), each a schematic symbol with its contacts as pins, face-view footprints male
and female with their contacts as pins, and a part a gender linking them. The layouts are
checked against what the makers' drawings say (A: Phoenix Contact 1422985, binder
99 3441 200 05 / 99 3442 458 05, Murrelektronik 7000-12041-6150300; D: binder
86 0536 1000 00404, Murrelektronik 7000-44511 / 7000-44851, Conec 43-03920: see
connectors.py), worked out here from places and turning, not from the code's tables."""
import math
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import missing_fp
from kanzonascad import model as M
from kanzonascad import panelwiring as PW
from kanzonascad import symbols_iec as IEC
from kanzonascad import tags
from kanzonascad.library import Library

MM = 1.0 / 25.4
NAMES = {"A": {"symbol": "M12 connector 5-pin A-coded", "male": "M12 A-coded 5-pin male",
               "female": "M12 A-coded 5-pin female", "pins": ["1", "2", "3", "4", "5"]},
         "D": {"symbol": "M12 connector 4-pin D-coded", "male": "M12 D-coded 4-pin male",
               "female": "M12 D-coded 4-pin female", "pins": ["1", "2", "3", "4"]}}
# (mating side, key up, as the makers draw them; 2.5 mm out: a 5 mm circle)
FACES = {"male": {"1": ("UR", 2.5), "2": ("UL", 2.5), "3": ("LL", 2.5), "4": ("LR", 2.5)},
         "female": {"1": ("UL", 2.5), "2": ("UR", 2.5), "3": ("LR", 2.5), "4": ("LL", 2.5)}}


def where(pins):
    """{pin: (quadrant, how far from the middle in mm)}: "UL", "UR", "LL", "LR" or "C"."""
    out = {}
    for p in pins:
        x, y = p["pos"]
        r = math.hypot(x, y) / MM
        if r < 1e-9:
            out[p["name"]] = ("C", 0.0)
        else:
            out[p["name"]] = (("U" if y > 0 else "L") + ("R" if x > 0 else "L"), round(r, 6))
    return out


def turning(pins):
    """+1 when 1-2-3-4 go counterclockwise round the middle, -1 clockwise."""
    q = {p["name"]: p["pos"] for p in pins}
    total = 0.0
    for a, b in (("1", "2"), ("2", "3"), ("3", "4"), ("4", "1")):
        d = math.atan2(q[b][1], q[b][0]) - math.atan2(q[a][1], q[a][0])
        total += (d + math.pi) % (2 * math.pi) - math.pi
    return round(total / (2 * math.pi))


def bearing(q):
    return math.degrees(math.atan2(q[1], q[0])) % 360.0


def between(angle, a, b):
    """Whether angle lies on the shorter way round from a to b."""
    span = (b - a) % 360.0
    if span > 180.0:
        a, span = b, 360.0 - span
    return 0.0 < (angle - a) % 360.0 < span


def square_keys(f):
    """The D-coded carrier's keys (three-sided notches): [(bearing of its middle, width mm)],
    the widest first."""
    out = []
    for e in f.entities:
        if isinstance(e, M.Polyline) and not e.closed and len(e.points) == 4:
            a, d = e.points[0], e.points[3]
            out.append((bearing(((a[0] + d[0]) / 2, (a[1] + d[1]) / 2)),
                        round(math.dist(a, d) / MM, 3)))
    return sorted(out, key=lambda k: -k[1])


class M12BlocksTest(unittest.TestCase):
    def setUp(self):
        self.lib = Library(tempfile.mkdtemp())
        self.fps = self.lib.builtins("footprint")
        self.syms = self.lib.builtins("symbol")

    def test_faces_male_counterclockwise_female_clockwise(self):
        for code, n in NAMES.items():
            center = {"5": ("C", 0.0)} if "5" in n["pins"] else {}
            for gender, turn in (("male", 1), ("female", -1)):
                f = self.fps[n[gender]]
                self.assertEqual(where(f.pins), dict(FACES[gender], **center), (code, gender))
                self.assertEqual(turning(f.pins), turn, (code, gender))
                for p in f.pins:            # (45 degrees off the key's line)
                    self.assertAlmostEqual(abs(p["pos"][0]), abs(p["pos"][1]))
            # (the female face is the male's mirror image: mating, pin n meets socket n)
            male = {p["name"]: p["pos"] for p in self.fps[n["male"]].pins}
            for p in self.fps[n["female"]].pins:
                self.assertAlmostEqual(p["pos"][0], -male[p["name"]][0])
                self.assertAlmostEqual(p["pos"][1], male[p["name"]][1])

    def test_drawn_to_scale_tag_under_numbered(self):
        for code, nut in (("A", 7.4), ("D", 7.75)):
            for gender in ("male", "female"):
                f = self.fps[NAMES[code][gender]]
                self.assertEqual((f.kind, f.builtin, f.rail_pos, f.category),
                                 ("footprint", True, None, "Generic/Connectors"))
                radii = sorted(round(e.radius / MM, 3) for e in f.entities
                               if isinstance(e, M.Circle) and e.center == (0.0, 0.0))
                self.assertEqual(radii[-2:], [6.0, nut])    # (M12 thread, the nut)
                self.assertLess(f.tag_pos[1], -nut * MM)
                nums = sorted(e.text for e in f.entities if isinstance(e, M.Text))
                self.assertEqual(nums, NAMES[code]["pins"])
                self.assertFalse(PW.terminal_block(f), "asked which terminal of a strip")

    def test_a_coded_key_on_top(self):
        for gender in ("male", "female"):
            f = self.fps[NAMES["A"][gender]]
            notch = [e for e in f.entities if isinstance(e, M.Arc) and e.center[1] > 0]
            self.assertEqual(len(notch), 1)
            self.assertAlmostEqual(notch[0].center[0], 0.0)
            self.assertEqual(square_keys(f), [])

    def test_d_coded_keys(self):
        got = {}
        for gender in ("male", "female"):
            f = self.fps[NAMES["D"][gender]]
            pins = {p["name"]: bearing(p["pos"]) for p in f.pins}
            keys = square_keys(f)
            self.assertEqual(len(keys), 2, keys)
            (main, wide), (small, narrow) = keys
            self.assertGreater(wide, narrow)
            self.assertAlmostEqual(main, 90.0)                  # (on top, between 1 and 2)
            self.assertTrue(between(main, pins["1"], pins["2"]))
            # (binder 876: the small one 61.5 degrees past 2, toward 3)
            self.assertTrue(between(small, pins["2"], pins["3"]), (gender, small, pins))
            self.assertAlmostEqual(min((small - pins["2"]) % 360, (pins["2"] - small) % 360),
                                   61.5)
            got[gender] = small
        self.assertAlmostEqual((180.0 - got["female"]) % 360.0, got["male"])   # (mirror)
        self.assertTrue(between(got["female"], 300.0, 360.0))   # (female: right, just below)

    def test_symbols_pins_tag_and_both_standards(self):
        for code, n in NAMES.items():
            s = self.syms[n["symbol"]]
            self.assertEqual([p["name"] for p in s.pins], n["pins"])
            self.assertEqual(len({p["pos"][0] for p in s.pins}), 1)    # (wires on one side)
            ys = [p["pos"][1] for p in s.pins]
            self.assertEqual(ys, sorted(ys, reverse=True))             # (1 on top)
            for p in s.pins:
                for c in p["pos"]:
                    self.assertAlmostEqual(round(c / 0.125) * 0.125, c)
            self.assertEqual((s.role, s.prefix, s.no_fp), ("device", "X", False))
            self.assertNotIn(s.name, IEC.hidden_builtins("iec") | IEC.hidden_builtins("jic"))
            self.assertEqual(tags.prefix_for(None, s, "iec"), "X")
            self.assertEqual(tags.prefix_for(None, s, "jic"), "X")
            for gender in ("male", "female"):
                fp = self.fps[n[gender]]
                self.assertEqual({p["name"] for p in fp.pins}, set(n["pins"]))
                self.assertIn(code + "-coded", fp.name)
        self.assertIn("1 BN, 2 WH, 3 BU, 4 BK, 5 GY", self.syms[NAMES["A"]["symbol"]].description)
        d = self.syms[NAMES["D"]["symbol"]]
        self.assertIn("1 TD+, 2 RD+, 3 TD-, 4 RD-", d.description)
        self.assertIn("1 YE, 2 WH, 3 OG, 4 BU", d.description)
        shown = sorted(e.text for e in d.entities if isinstance(e, M.Text))
        for sig in ("TD+", "RD+", "TD-", "RD-"):
            self.assertIn(sig, shown)

    def test_a_part_a_coding_and_gender(self):
        for code, n in NAMES.items():
            got = {p.footprint: p for p in self.lib.parts() if p.symbol == n["symbol"]}
            self.assertEqual(set(got), {n["male"], n["female"]})
            for fp, p in got.items():
                self.assertTrue(p.builtin)
                self.assertIn(fp.split()[-1], p.description)
                self.assertIn(code + "-coded", p.description)
                self.assertEqual(p.label(), p.description)      # (no maker: its description)
                self.assertIsNotNone(self.lib.get("footprint", p.footprint))
        self.assertEqual(self.lib.part("generic-m12d-4p-female").footprint,
                         NAMES["D"]["female"])


class M12WiredTest(unittest.TestCase):
    """Placed and wired: tagged X, needing a footprint, and its footprint's contacts labeled
    with the wires on the symbol's pins."""

    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.s = self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def check(self, code, gender):
        p, s, lib = self.p, self.s, self.win.library
        sym = lib.get("symbol", NAMES[code]["symbol"])
        fp = lib.get("footprint", NAMES[code][gender])
        with p.edit("blocks") as ed:
            for b in (sym, fp):
                ed.block(b)
            ed.sheet_meta(s, location="MCP")
            x = ed.add(s, M.Insert(sym.name, (5, 5), defn=p.blocks[sym.name],
                                   attrs=tags.new_attrs(p, s, sym, {})))
            xp = dict(x.pin_points())
            for pin in ("1", "3"):
                ed.add(s, M.Wire([xp[pin], (xp[pin][0] - 1, xp[pin][1])]))
            ps = p.make_sheet("Panel", "panel")
            ed.add_sheet(ps)
            ed.sheet_meta(ps, location="MCP")
        x = s.entities[x.id]
        self.assertTrue(x.attrs["TAG"].startswith("X"), x.attrs)
        self.assertIn(x.id, {e.id for _s, e in missing_fp.find(p).missing})
        with p.edit("footprint") as ed:
            f = ed.add(ps, M.Insert(fp.name, (5, 5), defn=p.blocks[fp.name],
                                    attrs=tags.link_footprint({}, x)))
        self.assertNotIn(x.id, {e.id for _s, e in missing_fp.find(p).missing})
        # (the wiring list puts pins 1 and 3 on the footprint's contacts 1 and 3)
        rows = {r[1]: r for r in PW.rows(p) if r[0] == x.attrs["TAG"]}
        self.assertEqual(sorted(rows), NAMES[code]["pins"])
        fq = dict(ps.entities[f.id].pin_points())
        for pin in ("1", "3"):
            self.assertEqual(rows[pin][9], p.zone_text(ps, *fq[pin]))
        with p.edit("labels") as ed:
            ed.sheet_meta(ps, terminal_labels=True)
        got = PW.labels(p, ps)
        self.assertEqual(len(got), 2)
        for t in got:                   # (each label starts beside its contact)
            self.assertIn(min(fq, key=lambda n: math.dist(fq[n], t.pos)), ("1", "3"))

    def test_a_coded_female(self):
        self.check("A", "female")

    def test_d_coded_male(self):
        self.check("D", "male")


if __name__ == "__main__":
    unittest.main()
