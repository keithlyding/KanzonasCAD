"""A report drawn on a sheet put in before others lists their device tags as they are once
the sheets after it are renumbered (tags follow their pages, in the same step): it listed
the tags from before (the battery, 0.32.2, seed 7101: a list of devices without a
footprint, a terminal plan)."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import report_sheets
from kanzonascad import tags as tags_mod


class ReportAfterRenumberTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.first = self.v.sheet()
        d = M.BlockDef("Relay", "symbol", [M.Circle((0, 0), 0.2)],
                       pins=[{"name": "A1", "pos": (0.0, 0.2)}], prefix="CR",
                       tag_pos=(0.0, 0.5), role="device")
        self.second = self.p.make_sheet("Second", "schematic")
        with self.p.edit("x") as ed:
            ed.add_sheet(self.second)
            ed.block(d)
            defn = self.p.blocks["Relay"]
            self.relay = ed.add(self.second, M.Insert(
                "Relay", (3, 3), defn=defn,
                attrs=tags_mod.new_attrs(self.p, self.second, defn, {})))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_missing_footprints_list_the_renumbered_tag(self):
        was = self.second.entities[self.relay.id].attrs["TAG"]
        self.v.show_sheet(self.first.id)
        made = self.win.report_sheet("missing_fp")
        self.assertTrue(made)
        now = self.second.entities[self.relay.id].attrs["TAG"]
        self.assertNotEqual(now, was)                   # (its page went from 2 to 3)
        texts = {e.text for m in made for e in m.entities.values() if isinstance(e, M.Text)}
        self.assertIn(now, texts)
        self.assertNotIn(was, texts)
        self.assertFalse(report_sheets.stale(self.p, "missing_fp"))
        self.p.undo()
        self.assertEqual(self.second.entities[self.relay.id].attrs["TAG"], was)
        self.assertFalse(any(s.report for s in self.p.sheets))


if __name__ == "__main__":
    unittest.main()
