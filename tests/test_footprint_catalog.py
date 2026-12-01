"""Inserting a footprint gives the placed copy its catalog number, manufacturer and description
(the owner, Dec 1 2026: "Inserting a footprint must give the placed copy the footprint's catalog
number (CAT) by default. It doesn't for me"). The cause: set on the project's copy of the block
(Block properties), not on the library's, Insert took them from the library's block it was
handed and placed the project's. Linked to a device with another catalog number, the device's
is kept and the command line warns."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M

FP = "Breaker 1-pole (DIN)"
PART = dict(catalog="1489-M1C100", manufacturer="Allen-Bradley", description="Breaker 10 A")


class FootprintCatalogTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.ask_tag_digits = lambda _project, _full, _width: False
        self.v.osnap_on = self.v.snap_on = self.v.ortho_on = self.v.polar_on = False
        self.p = self.v.project
        self.sch = self.v.sheet()
        self.lib = self.win.library
        self.msgs = []
        self.v.messaged.connect(self.msgs.append)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def block(self, **kw):
        d = M.BlockDef.from_dict(dict(self.lib.get("footprint", FP).to_dict(), **kw))
        d.kind = "footprint"
        return d

    def device(self, at, attrs=None):
        self.v.run(C.InsertCmd, self.lib.get("symbol", "Circuit breaker 1-pole"),
                   dict(attrs or {}))
        type_in(self.v, at)
        while self.v.cmd is not None:
            self.v.cmd.enter()
        return max(self.sch.inserts(), key=lambda e: e.id)

    def panel(self):
        ps = self.p.make_sheet("Panel")
        ps.kind = "panel"
        with self.p.edit("panel") as ed:
            ed.add_sheet(ps)
        self.v.show_sheet(ps.id)
        return ps

    def put(self, ps, defn, at, answer="N"):
        self.v.run(C.InsertCmd, defn, {})
        type_in(self.v, at)
        if self.v.cmd is not None:
            type_in(self.v, answer)
        self.assertIsNone(self.v.cmd)
        e = max(ps.inserts(), key=lambda x: x.id)
        return {k: e.attrs.get(k) for k in ("CAT", "MFR", "DESC")}

    def test_unlinked_takes_the_blocks(self):
        ps = self.panel()
        self.assertEqual(self.put(ps, self.block(**PART), "2,2"),
                         {"CAT": "1489-M1C100", "MFR": "Allen-Bradley", "DESC": "Breaker 10 A"})

    def test_set_on_the_projects_copy_only(self):
        # (the owner's case: Block properties on the project's copy; the library's has none)
        ps = self.panel()
        lib_block = self.lib.get("footprint", FP)
        self.assertEqual(lib_block.catalog, "")
        self.put(ps, lib_block, "2,2")
        pc = M.project_block(self.p, FP, "footprint")
        with self.p.edit("Block properties") as ed:
            ed.block(M.BlockDef.from_dict(dict(pc.to_dict(), **PART)))
        self.assertEqual(self.put(ps, lib_block, "4,2"),
                         {"CAT": "1489-M1C100", "MFR": "Allen-Bradley", "DESC": "Breaker 10 A"})

    def test_a_linked_devices_blank_catalog_doesnt_take_over(self):
        dev = self.device("3,5")
        self.assertFalse(dev.attrs.get("CAT"))
        ps = self.panel()
        got = self.put(ps, self.block(**PART), "2,2", dev.attrs["TAG"])
        self.assertEqual(got["CAT"], "1489-M1C100")
        self.assertEqual(got["MFR"], "Allen-Bradley")

    def test_a_linked_devices_other_catalog_kept_and_said(self):
        dev = self.device("3,5", {"CAT": "OTHER-123"})
        ps = self.panel()
        got = self.put(ps, self.block(**PART), "2,2", dev.attrs["TAG"])
        self.assertEqual(got["CAT"], "OTHER-123")
        self.assertIsNone(got["MFR"])           # (not the footprint's maker beside it)
        self.assertEqual(got["DESC"], "Breaker 10 A")
        self.assertTrue(any("OTHER-123" in m and "1489-M1C100" in m for m in self.msgs),
                        self.msgs)

    def test_the_same_catalog_no_warning(self):
        dev = self.device("3,5", {"CAT": "1489-m1c100", "MFR": "Allen-Bradley"})
        ps = self.panel()
        got = self.put(ps, self.block(**PART), "2,2", dev.attrs["TAG"])
        self.assertEqual(got["CAT"].upper(), "1489-M1C100")
        self.assertFalse(any("catalog number is" in m for m in self.msgs), self.msgs)


if __name__ == "__main__":
    unittest.main()
