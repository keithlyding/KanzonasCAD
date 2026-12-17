"""End plates and end stops placed before 0.39.3 (numbered then as terminals of their strip,
with its tag) lose that tag and number when their project is opened (the owner, Dec 17 2026:
"end plates should lose their old strip tag"), in one step Undo takes back; a project saved
since opens as it was saved."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import strips

TB = "Terminal block 2.5 mm2 (#12 AWG)"
PLATE = "Terminal end plate"
STOP = "End stop"


class OldEndPlateTags(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        lib = self.win.library
        self.tb, self.plate, self.stop = (lib.get("footprint", n) for n in (TB, PLATE, STOP))
        with self.p.edit("panel") as ed:
            self.s = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
            for d in (self.tb, self.plate, self.stop):
                ed.block(d)
        bb = self.tb.entities[0].bbox()
        w = bb[2] - bb[0]
        with self.p.edit("strip") as ed:
            for i in range(3):
                ed.add(self.s, M.Insert(TB, (5.0 + i * w, 5.0), defn=self.p.blocks[TB],
                                        attrs={"TAG": "TB101", "TERM": str(i + 1)}, label="tag"))
            self.plate_id = ed.add(self.s, M.Insert(
                PLATE, (5.0 + 3 * w, 5.0), defn=self.p.blocks[PLATE],
                attrs={"TAG": "TB101", "TERM": "4", "CAT": "PLATE-1"}, label="tag")).id
            self.stop_id = ed.add(self.s, M.Insert(
                STOP, (9.0, 5.0), defn=self.p.blocks[STOP],
                attrs={"TAG": "TB101"}, label="tag")).id
            self.mine_id = ed.add(self.s, M.Insert(
                STOP, (10.0, 5.0), defn=self.p.blocks[STOP],
                attrs={"TAG": "ES1"}, label="tag")).id

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def opened(self, saved_by):
        d = self.p.to_dict()
        d["saved_by"] = saved_by
        return M.Project.from_dict(d)

    def ent(self, p, eid):
        return next(s.entities[eid] for s in p.sheets if eid in s.entities)

    def test_one_saved_before_loses_the_strips_tag_and_number(self):
        p = self.opened("0.39.2")
        plate, stop = self.ent(p, self.plate_id), self.ent(p, self.stop_id)
        for e in (plate, stop):
            self.assertNotIn("TAG", e.attrs)
            self.assertNotIn("TERM", e.attrs)
            self.assertNotIn("PARENT", e.attrs)
        self.assertEqual(plate.attrs.get("CAT"), "PLATE-1", "its own part number went too")
        self.assertEqual(sorted(strips.held(p, True, "TB101")), ["1", "2", "3"])

    def test_a_tag_of_its_own_no_terminal_has_stays(self):
        p = self.opened("0.39.2")
        self.assertEqual(self.ent(p, self.mine_id).attrs.get("TAG"), "ES1")

    def test_undo_puts_it_back_as_saved(self):
        p = self.opened("0.39.2")
        self.assertEqual(p.undo_stack[-1].name, "End plates lose their strip's tag")
        p.undo()
        plate = self.ent(p, self.plate_id)
        self.assertEqual((plate.attrs.get("TAG"), plate.attrs.get("TERM")), ("TB101", "4"))

    def test_terminals_keep_theirs(self):
        p = self.opened("")
        tbs = [e for s in p.sheets for e in s.inserts() if e.block == TB]
        self.assertEqual(sorted(e.attrs.get("TERM") for e in tbs), ["1", "2", "3"])
        self.assertTrue(all(e.attrs.get("TAG") == "TB101" for e in tbs))

    def test_one_saved_since_opens_as_saved(self):
        p = self.opened("0.39.4")
        self.assertEqual(self.ent(p, self.plate_id).attrs.get("TAG"), "TB101")
        self.assertFalse(p.undo_stack)


if __name__ == "__main__":
    unittest.main()
