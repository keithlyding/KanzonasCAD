"""A terminal strip's end plates and end stops aren't terminals (the owner, Dec 17 2026: "End
stops and end plates should definitely not count as terminals"): they take no terminal number on
the strip, and Check project doesn't count one as a device, also one placed before 0.39.3 that
kept its strip's tag and a terminal number."""
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import dupes
from kanzonascad import panelwiring
from kanzonascad import strips
from kanzonascad import tags

TB = "Terminal block 2.5 mm2 (#12 AWG)"
PLATE = "Terminal end plate"
STOP = "End stop"


class EndPieces(unittest.TestCase):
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
        self.w = bb[2] - bb[0]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, d, x, attrs):
        with self.p.edit("add") as ed:
            return ed.add(self.s, M.Insert(d.name, (x, 5.0), defn=self.p.blocks[d.name],
                                           attrs=dict(attrs), label="tag"))

    def strip(self):
        """Terminals TB101-1 to 3, then an end plate and an end stop as placed before 0.39.3
        (the strip's tag, the plate numbered 4 and the stop 5)."""
        for i in range(3):
            self.place(self.tb, 5.0 + i * self.w, {"TAG": "TB101", "TERM": str(i + 1)})
        plate = self.place(self.plate, 5.0 + 3 * self.w, {"TAG": "TB101", "TERM": "4"})
        stop = self.place(self.stop, 9.0, {"TAG": "TB101", "TERM": "5"})
        return plate, stop

    def test_the_built_in_end_pieces_are_not_terminals(self):
        self.assertTrue(panelwiring.terminal_block(self.tb))
        self.assertFalse(panelwiring.terminal_block(self.plate))
        self.assertFalse(panelwiring.terminal_block(self.stop))

    def test_an_end_piece_given_a_terminal_number_of_its_own_is_one(self):
        d = M.BlockDef.from_dict(self.plate.to_dict())
        d.name = "End plate numbered"
        d.attr_texts = list(d.attr_texts) + [{"attr": "TERM", "pos": (0.0, 0.0), "height": 0.08}]
        self.assertTrue(panelwiring.terminal_block(d))

    def test_end_pieces_hold_no_number_on_the_strip(self):
        self.strip()
        self.assertEqual(sorted(strips.held(self.p, True, "TB101")), ["1", "2", "3"])
        self.assertEqual(strips.free_number(self.p, True, "TB101"), "4")
        self.assertNotIn("TB101-4 (panel)", dupes.terminals(self.p))

    def test_check_project_counts_no_end_piece_as_a_device(self):
        plate, stop = self.strip()
        self.place(self.plate, 12.0, {"TAG": "TB101", "TERM": "4"})
        ends = {plate.id, stop.id}
        self.assertFalse([e for _s, e, *_x in dupes.lost_footprints(self.p) if e.id in ends],
                         "an end piece read as a footprint of no device")
        self.assertNotIn("TB101", dupes.footprints(self.p),
                         "two end plates of one strip read as one device's footprint twice")

    def test_an_end_piece_is_not_linked_to_a_device_of_its_tag(self):
        sch = self.p.sheets[0]
        light = self.win.library.get("symbol", "Pilot light")
        with self.p.edit("device") as ed:
            d = M.ensure_block(ed, self.p, light)
            ed.add(sch, M.Insert(d.name, (2.0, 2.0), defn=d,
                                 attrs=dict(tags.new_attrs(self.p, sch, d, {}), TAG="LT1")))
        stop = self.place(self.stop, 9.0, {"TAG": "LT1"})
        # (an edit links a footprint of a device's tag to it as it ends: tags.link_orphans)
        self.assertNotIn("PARENT", self.s.entities[stop.id].attrs,
                         "an end stop linked to LT1 as its footprint")
        self.assertFalse([e for _s, e, _dev in tags.orphan_footprints(self.p)
                          if e.block == STOP], "an end stop offered as LT1's footprint")


if __name__ == "__main__":
    unittest.main()
