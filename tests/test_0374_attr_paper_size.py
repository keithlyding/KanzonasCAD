"""A symbol's attribute texts are paper-sized like its tag (the owner, Dec 12 2026: the block
editor said 0.06, the Properties panel "0.03 block" on a page at 1:2; asked, "Both (C)": they
print at their block's size on any sheet scale, and the panel says which size is which). One
read from a DXF (no paper-sized tag) keeps the sizes its program drew. And a new project Tag
height keeps each sheet's scale: up to 0.37.1 a 1:2 sheet's tags were set to half that on
paper."""
import unittest

from kanzonascad import model as M
from kanzonascad import props_panel as PP


def block():
    return M.BlockDef("RELAYX", kind="symbol", entities=[M.Line((0.0, 0.0), (0.0, 0.5))],
                      pins=[{"name": "1", "pos": (0.0, 0.0)}, {"name": "2", "pos": (0.0, 0.5)}],
                      tag_pos=(0.3, 0.3), tag_height=0.1, prefix="CR",
                      attr_texts=[{"attr": "RATING", "pos": (0.3, 0.1), "height": 0.06}])


def rating_height(ins):
    return [a["height"] * ins.scale for n, _q, _a, a in ins.attr_spots() if n == "RATING"][0]


class AttrPaperSizeTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        with self.p.edit("block") as ed:
            ed.block(block())
        self.d = self.p.blocks["RELAYX"]

    def put(self, sheet, tag_h=True):
        """A copy placed as the Insert command places one (its tag paper-sized), or, tag_h
        False, as a DXF brings one in."""
        h = self.p.settings.get("tag_height") * sheet.k() if tag_h else None
        with self.p.edit("put") as ed:
            return ed.add(sheet, M.Insert("RELAYX", (2.0, 2.0), defn=self.d, tag_h=h,
                                          attrs={"TAG": "CR1", "RATING": "24VDC"}))

    def half_scale_sheet(self):
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 0.5)
        self.assertEqual(self.s.k(), 2.0)

    def test_on_a_sheet_at_one_to_one_nothing_changes(self):
        ins = self.put(self.s)
        self.assertAlmostEqual(rating_height(ins), 0.06)

    def test_on_a_sheet_at_one_to_two_it_prints_at_its_blocks_size(self):
        self.half_scale_sheet()
        ins = self.put(self.s)
        # (0.12 drawing units at 2 per paper inch: 0.06 printed, as the tag's 0.2 prints 0.1)
        self.assertAlmostEqual(rating_height(ins), 0.12)
        self.assertAlmostEqual(ins.tag_text().height, 0.2)
        self.assertAlmostEqual(PP._text_size(ins, self.s, "RATING"), 0.06)
        self.assertAlmostEqual(PP._text_size(ins, self.s, "TAG"), 0.1)

    def test_it_follows_the_sheets_scale_with_the_tag(self):
        ins = self.put(self.s)
        self.half_scale_sheet()
        now = self.s.entities[ins.id]
        self.assertAlmostEqual(rating_height(now), 0.12)
        self.assertAlmostEqual(now.tag_text().height, 0.2)
        # (saved and opened, the same)
        again = M.Project.from_dict(self.p.to_dict())
        back = again.sheet_by_id(self.s.id).entities[ins.id]
        self.assertAlmostEqual(rating_height(back), 0.12)

    def test_an_old_project_on_a_sheet_at_one_to_two_is_put_right_when_opened(self):
        self.half_scale_sheet()
        ins = self.put(self.s)
        d = self.p.to_dict()
        for sd in d["sheets"]:
            for ed_ in sd["entities"]:
                ed_.pop("label_k", None)        # (as 0.37.1 saved it)
        again = M.Project.from_dict(d)
        back = again.sheet_by_id(self.s.id).entities[ins.id]
        self.assertAlmostEqual(rating_height(back), 0.12)

    def test_one_read_from_a_dxf_keeps_its_drawn_size(self):
        self.half_scale_sheet()
        ins = self.put(self.s, tag_h=False)
        self.assertFalse(ins.paper_attrs())
        self.assertAlmostEqual(rating_height(ins), 0.06)

    def test_its_own_size_still_wins(self):
        self.half_scale_sheet()
        ins = self.put(self.s)
        with self.p.edit("size") as ed:
            ins = ed.change(self.s, ins.copy(label_sizes={"RATING": 0.09}))
        self.assertAlmostEqual(rating_height(self.s.entities[ins.id]), 0.18)

    def test_a_new_tag_height_keeps_each_sheets_scale(self):
        self.half_scale_sheet()
        ins = self.put(self.s)
        st = dict(self.p.settings)
        st["tag_height"] = 0.125
        with self.p.edit("settings") as ed:
            ed.project_settings(st)
        self.assertAlmostEqual(self.s.entities[ins.id].tag_text().height, 0.25)

    def test_the_blank_says_whose_size_it_is(self):
        self.assertEqual(PP.size_blank(0.06, 0.06, "the block's"), "0.06, the block's")
        self.assertEqual(PP.size_blank(0.03, 0.06, "the block's"), "0.03 (the block's 0.06)")
        self.assertEqual(PP.size_blank(0.1, 0.1, "the project's"), "0.1, the project's")


if __name__ == "__main__":
    unittest.main()
