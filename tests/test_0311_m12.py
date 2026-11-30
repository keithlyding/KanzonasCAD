"""0.31.1: the M12 5-pin A-coded connector (connectors.py; the owner, Nov 30 2026): a schematic
symbol with pins 1-5, face-view footprints male and female with their contacts as pins, and a
part a gender linking them. The layouts are checked against what the makers' drawings say
(Phoenix Contact 1422985, binder 99 3441 200 05 / 99 3442 458 05, Murrelektronik
7000-12041-6150300: see connectors.py), worked out here from angles, not from the code's
table."""
import math
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import connectors as CN
from kanzonascad import missing_fp
from kanzonascad import model as M
from kanzonascad import panelwiring as PW
from kanzonascad import symbols_iec as IEC
from kanzonascad import tags
from kanzonascad.library import Library

MM = 1.0 / 25.4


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


class M12BlocksTest(unittest.TestCase):
    def setUp(self):
        self.lib = Library(tempfile.mkdtemp())

    def test_male_face_counterclockwise_key_up(self):
        f = self.lib.builtins("footprint")[CN.MALE]
        r = 2.5             # (the contacts on a 5 mm circle)
        self.assertEqual(where(f.pins), {"1": ("UR", r), "2": ("UL", r), "3": ("LL", r),
                                         "4": ("LR", r), "5": ("C", 0.0)})
        self.assertEqual(turning(f.pins), 1)
        for p in f.pins[:4]:            # (45 degrees off the key's line, as the makers draw)
            self.assertAlmostEqual(abs(p["pos"][0]), abs(p["pos"][1]))

    def test_female_face_clockwise_as_the_owners_drawing(self):
        f = self.lib.builtins("footprint")[CN.FEMALE]
        self.assertEqual(where(f.pins), {"1": ("UL", 2.5), "2": ("UR", 2.5),
                                         "3": ("LR", 2.5), "4": ("LL", 2.5),
                                         "5": ("C", 0.0)})
        self.assertEqual(turning(f.pins), -1)
        # (the female face is the male's mirror image: mating, pin n meets socket n)
        male = {p["name"]: p["pos"] for p in self.lib.builtins("footprint")[CN.MALE].pins}
        for p in f.pins:
            self.assertAlmostEqual(p["pos"][0], -male[p["name"]][0])
            self.assertAlmostEqual(p["pos"][1], male[p["name"]][1])

    def test_faces_drawn_to_scale_key_on_top_tag_under(self):
        for name in (CN.MALE, CN.FEMALE):
            f = self.lib.builtins("footprint")[name]
            self.assertEqual((f.kind, f.builtin, f.rail_pos), ("footprint", True, None))
            radii = sorted(round(e.radius / MM, 3) for e in f.entities
                           if isinstance(e, M.Circle) and e.center == (0.0, 0.0))
            self.assertEqual(radii[-2:], [6.0, 7.4])        # (M12 thread, 14.8 mm nut)
            # (the coding notch: an arc centered on the top of the carrier, between 1 and 2)
            notch = [e for e in f.entities if isinstance(e, M.Arc) and e.center[1] > 0]
            self.assertEqual(len(notch), 1)
            self.assertAlmostEqual(notch[0].center[0], 0.0)
            self.assertLess(f.tag_pos[1], -7.4 * MM)
            nums = sorted(e.text for e in f.entities if isinstance(e, M.Text))
            self.assertEqual(nums, ["1", "2", "3", "4", "5"])
            self.assertFalse(PW.terminal_block(f), "asked which terminal of a strip")
            self.assertEqual(f.category, "Generic/Connectors")

    def test_symbol_pins_tag_and_both_standards(self):
        syms = self.lib.builtins("symbol")
        s = syms[CN.SYMBOL]
        self.assertEqual([p["name"] for p in s.pins], ["1", "2", "3", "4", "5"])
        xs = {p["pos"][0] for p in s.pins}
        self.assertEqual(len(xs), 1)                    # (wires land on one side)
        ys = [p["pos"][1] for p in s.pins]
        self.assertEqual(ys, sorted(ys, reverse=True))  # (1 on top)
        for p in s.pins:
            for c in p["pos"]:
                self.assertAlmostEqual(round(c / 0.125) * 0.125, c)
        self.assertEqual((s.role, s.prefix, s.no_fp), ("device", "X", False))
        self.assertIn("1 BN, 2 WH, 3 BU, 4 BK, 5 GY", s.description)
        # (offered in a JIC and an IEC project alike; X in both)
        self.assertNotIn(CN.SYMBOL, IEC.hidden_builtins("iec") | IEC.hidden_builtins("jic"))
        self.assertEqual(tags.prefix_for(None, s, "iec"), "X")
        self.assertEqual(tags.prefix_for(None, s, "jic"), "X")
        # (its footprints' pins are its own pins' names: panel wiring finds them)
        for name in (CN.MALE, CN.FEMALE):
            fp = self.lib.builtins("footprint")[name]
            self.assertEqual({p["name"] for p in fp.pins}, {p["name"] for p in s.pins})

    def test_a_part_a_gender(self):
        got = {p.footprint: p for p in self.lib.parts() if p.symbol == CN.SYMBOL}
        self.assertEqual(set(got), {CN.MALE, CN.FEMALE})
        for fp, p in got.items():
            self.assertTrue(p.builtin)
            self.assertIn(fp.split()[-1], p.description)
            self.assertEqual(p.label(), p.description)      # (no maker: its description)
            self.assertIsNotNone(self.lib.get("footprint", p.footprint))
        self.assertEqual(self.lib.part("generic-m12-5p-female").footprint, CN.FEMALE)


class M12WiredTest(unittest.TestCase):
    """Placed and wired: tagged X, needing a footprint, and its footprint's contacts labeled
    with the wires on the symbol's pins."""

    def setUp(self):
        self.win, self.v = window()
        self.p = p = self.v.project
        self.s = s = self.v.sheet()
        lib = self.win.library
        self.sym = lib.get("symbol", CN.SYMBOL)
        self.fp = lib.get("footprint", CN.FEMALE)
        with p.edit("blocks") as ed:
            for b in (self.sym, self.fp):
                ed.block(b)
            ed.sheet_meta(s, location="MCP")
            self.x = ed.add(s, M.Insert(self.sym.name, (5, 5), defn=p.blocks[self.sym.name],
                                        attrs=tags.new_attrs(p, s, self.sym, {})))
            xp = dict(self.x.pin_points())
            ed.add(s, M.Wire([xp["1"], (xp["1"][0] - 1, xp["1"][1])]))
            ed.add(s, M.Wire([xp["3"], (xp["3"][0] - 1, xp["3"][1])]))
            self.ps = p.make_sheet("Panel", "panel")
            ed.add_sheet(self.ps)
            ed.sheet_meta(self.ps, location="MCP")
        p.undo_stack.clear()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_tagged_x_and_needs_a_footprint_until_it_has_one(self):
        x = self.s.entities[self.x.id]
        self.assertTrue(x.attrs["TAG"].startswith("X"), x.attrs)
        self.assertIn(self.x.id, {e.id for _s, e in missing_fp.find(self.p).missing})
        with self.p.edit("footprint") as ed:
            f = ed.add(self.ps, M.Insert(self.fp.name, (5, 5), defn=self.p.blocks[self.fp.name],
                                         attrs=tags.link_footprint({}, x)))
        self.assertNotIn(self.x.id, {e.id for _s, e in missing_fp.find(self.p).missing})
        # (the wiring list puts pins 1 and 3 on the footprint's contacts 1 and 3)
        tag = x.attrs["TAG"]
        rows = {r[1]: r for r in PW.rows(self.p) if r[0] == tag}
        self.assertEqual(sorted(rows), ["1", "2", "3", "4", "5"])
        fq = dict(self.ps.entities[f.id].pin_points())
        for pin in ("1", "3"):
            self.assertEqual(rows[pin][9], self.p.zone_text(self.ps, *fq[pin]))
        with self.p.edit("labels") as ed:
            ed.sheet_meta(self.ps, terminal_labels=True)
        got = PW.labels(self.p, self.ps)
        self.assertEqual(len(got), 2)
        # (each label starts beside its contact: 1 upper left, 3 lower right on the female)
        for t in got:
            near = min(fq, key=lambda n: math.dist(fq[n], t.pos))
            self.assertIn(near, ("1", "3"))


if __name__ == "__main__":
    unittest.main()
