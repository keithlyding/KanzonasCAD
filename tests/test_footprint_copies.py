"""A footprint copied (the owner, Dec 8 2026: "When copying panel footprints, the new one takes
the same tag number. And also when it does this, there's no indication that it's duplicated"):
the copy becomes the next device of its catalog number with no footprint yet, else no device's
("?"); two footprints of one device are marked red, said on the command line and listed by
Check project. A terminal's footprints share their strip's tag and are left alone."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import checks
from kanzonascad import commands as C
from kanzonascad import dupes
from kanzonascad import missing_fp as MF
from kanzonascad import model as M
from kanzonascad import tags


class FootprintCopies(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        self.coil = lib.get("symbol", "Relay coil")
        self.light = lib.get("symbol", "Pilot light")
        self.fpdef = lib.get("footprint", "Breaker 1-pole (DIN)")
        with self.p.edit("blocks") as ed:
            for d in (self.coil, self.light, self.fpdef):
                ed.block(d)
            self.panel = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
        self.said = []
        self.win._say = lambda msg, ms=6000: self.said.append(msg)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def add(self, defn, at, sheet=None, **attrs):
        with self.p.edit("add") as ed:
            return ed.add(sheet or self.s, M.Insert(defn.name, at, defn=self.p.blocks[defn.name],
                                                    attrs=attrs))

    def footprint(self, device, at=(5, 5)):
        attrs = tags.link_footprint({}, device, self.p.blocks[self.fpdef.name])
        return self.add(self.fpdef, at, self.panel, **attrs)

    def copy(self, fp, to):
        self.v.show_sheet(self.panel.id)
        self.v.set_selection({fp.id})
        before = set(self.panel.entities)
        self.v.run(C.CopyCmd)
        type_in(self.v, "%g,%g" % fp.pos, "%g,%g" % to, "")
        new = [e for i, e in self.panel.entities.items() if i not in before]
        self.assertEqual(len(new), 1)
        return new[0]

    def test_the_copy_is_the_next_device_of_its_part(self):
        c1 = self.add(self.coil, (2, 8), TAG="CR1", DEV="c1", CAT="700-HA")
        self.add(self.light, (4, 8), TAG="LT1", DEV="l1", CAT="800T")
        c2 = self.add(self.coil, (6, 8), TAG="CR2", DEV="c2", CAT="700-HA")
        fp = self.footprint(c1)
        got = self.copy(fp, (9, 5))
        self.assertEqual((got.attrs.get("TAG"), got.attrs.get("PARENT")), ("CR2", "c2"))
        self.assertEqual(c2.attrs["TAG"], "CR2")
        # (every CR footprinted: the next copy is no device's)
        got = self.copy(fp, (13, 5))
        self.assertFalse(got.attrs.get("TAG") or got.attrs.get("PARENT"), got.attrs)
        self.assertEqual(dupes.footprints(self.p), {})
        self.assertFalse([m for m in self.said if "footprints of" in m], self.said)

    def test_two_footprints_of_one_device_warned(self):
        c1 = self.add(self.coil, (2, 8), TAG="CR1", DEV="c1")
        self.footprint(c1, (5, 5))
        self.assertEqual(dupes.footprints(self.p), {})
        self.footprint(c1, (9, 5))
        got = dupes.footprints(self.p)
        self.assertEqual(list(got), ["CR1"])
        self.assertEqual(len(got["CR1"]), 2)
        self.assertEqual(len(dupes.marks(self.p, self.panel)), 2)        # (both red)
        self.assertTrue(any("2 footprints of CR1" in m for m in self.said), self.said)
        found = [x for x in checks.run(self.p) if x.check == "dup_footprints"]
        self.assertEqual(len(found), 2)
        self.assertIn("CR1", found[0].text)
        self.p.undo()
        self.assertEqual(dupes.footprints(self.p), {})

    def test_a_footprint_tagged_as_no_device_is_warned(self):
        # (the owner, Dec 8 2026: "some sort of notification if I have tagged a footprint
        # that doesn't belong to a schematic symbol")
        fp = self.add(self.fpdef, (5, 5), self.panel, TAG="CR9")
        self.assertEqual([(e.id, t, w) for _s, e, t, w in dupes.lost_footprints(self.p)],
                         [(fp.id, "CR9", "device")])
        # (framed orange, as non-existent, not red: the owner, "Red is for duplicates")
        self.assertEqual(dupes.marks(self.p, self.panel), [])
        self.assertEqual(MF.marks(self.p, self.panel), [fp.bbox()])
        self.assertTrue(any("(marked orange)" in m for m in self.said), self.said)
        self.assertTrue(any("Footprint CR9: no device CR9" in m for m in self.said),
                        self.said)
        found = [x for x in checks.run(self.p) if x.check == "lost_device"]
        self.assertEqual([x.ids for x in found], [(fp.id,)])
        # (a device given that tag: no longer)
        self.add(self.coil, (2, 8), TAG="CR9", DEV="c9")
        self.assertEqual(dupes.lost_footprints(self.p), [])
        self.assertEqual(MF.marks(self.p, self.panel), [])

    def test_terminal_footprints_share_their_strip(self):
        tb = self.win.library.get("footprint", "Terminal block 2.5 mm2 (#12 AWG)")
        with self.p.edit("blocks") as ed:
            ed.block(tb)
        for x, n in ((3, "1"), (4, "2")):
            self.add(tb, (x, 3), self.panel, TAG="TB1", TERM=n)
        self.assertEqual(dupes.footprints(self.p), {})


if __name__ == "__main__":
    unittest.main()
