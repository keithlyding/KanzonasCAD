"""Number texts or attributes on blocks (the owner, Dec 8 2026: "I'd also like to be able to
auto-number the 4th octet automatically, either left to right, top to bottom or top to bottom,
left to right (selectable)", an IP address's last number on 22 drives' footprints): the
selected blocks' attribute numbered in the order picked, blocks of different sizes and base
points lined up by their boxes, one Undo."""
import unittest
from unittest import mock

from PySide6.QtWidgets import QComboBox, QDialog

from tests.util import APP, window

from kanzonascad import commands as C
from kanzonascad import dialogs
from kanzonascad import model as M

BIG = "Test drive 0835 big"
SMALL = "Test drive 0835 small"


def _fp(name, x0, y0, w, h):
    # (drawn round its base point as given: the big one's at its lower left corner, the
    # small one's in its middle)
    return M.BlockDef(name, "footprint",
                      [M.Polyline([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)],
                                  True)],
                      tag_pos=(x0 + w / 2, y0 + h / 2),
                      attr_texts=[{"attr": "IPHOST", "pos": (x0, y0 - 0.2), "height": 0.08}])


class NumberAttribute(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        with self.p.edit("blocks") as ed:
            ed.block(_fp(BIG, 0.0, 0.0, 3.0, 4.0))
            ed.block(_fp(SMALL, -1.0, -1.5, 2.0, 3.0))
            self.panel = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
        # two rows on rails at y 20 and y 8 (their middles), three columns at x 1.5, 6.5, 11.5
        # (their middles); the big ones' base points 2" below their middles, the small ones'
        # on them: by insertion point, neither the rows nor the columns line up
        self.at = {}
        with self.p.edit("footprints") as ed:
            for r, my in enumerate((20.0, 8.0)):
                for c, mx in enumerate((1.5, 6.5, 11.5)):
                    big = (r + c) % 2 == 0
                    name = BIG if big else SMALL
                    pos = (mx - 1.5, my - 2.0) if big else (mx, my)
                    e = ed.add(self.panel, M.Insert(name, pos, defn=self.p.blocks[name],
                                                    attrs={"TAG": "VFD%d%d" % (r, c)},
                                                    label="tag"))
                    self.at[e.id] = (r, c)
            # (a text selected too: left alone when an attribute is numbered)
            self.note = ed.add(self.panel, M.Text((30.0, 30.0), "NOTE", 0.2))
        self.v.show_sheet(self.panel.id)

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def number(self, order, start="21", step=1):
        how = {"attr": "IPHOST", "sequence": "number", "start": start, "step": step,
               "digits": 0, "prefix": "", "suffix": "", "letter_start": "A", "order": order,
               "mode": "replace"}
        seen = {}

        def ask(n, attrs=None):
            seen["texts"], seen["attrs"] = n, attrs
            return dict(how)
        self.win.ask_numbering = ask
        try:
            self.v.set_selection(set(self.at) | {self.note.id})
            self.v.run(C.NumberCmd)
        finally:
            del self.win.ask_numbering
        return seen

    def got(self):
        return {self.at[i]: self.panel.entities[i].attrs.get("IPHOST") for i in self.at}

    def test_left_to_right_then_top_to_bottom(self):
        steps = len(self.p.undo_stack)
        seen = self.number("across")
        # (footprints: their tags offered too, 0.35.6)
        self.assertEqual(seen, {"texts": 1, "attrs": {"TAG": 6, "IPHOST": 6}})
        self.assertEqual(self.got(), {(0, 0): "21", (0, 1): "22", (0, 2): "23",
                                      (1, 0): "24", (1, 1): "25", (1, 2): "26"})
        self.assertEqual(self.panel.entities[self.note.id].text, "NOTE")
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.p.undo()
        self.assertEqual(set(self.got().values()), {None})

    def test_top_to_bottom_then_left_to_right(self):
        self.number("down", start="10", step=2)
        self.assertEqual(self.got(), {(0, 0): "10", (1, 0): "12", (0, 1): "14",
                                      (1, 1): "16", (0, 2): "18", (1, 2): "20"})

    def test_the_window_offers_the_attribute(self):
        seen = {}

        def answer(dlg):
            what = dlg.findChild(QComboBox, "number_what")
            seen["items"] = [what.itemText(i) for i in range(what.count())]
            what.setCurrentIndex(what.findData("IPHOST"))
            order = dlg.findChild(QComboBox, "number_order")
            order.setCurrentIndex(order.findData("across"))
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            got = dialogs.numbering_dialog(self.win, 1, None, {"IPHOST": 6})
        self.assertEqual(seen["items"], ["The 1 selected text", "IPHOST of the 6 selected "
                                         "blocks"])
        self.assertEqual((got["attr"], got["order"]), ("IPHOST", "across"))
        # (texts alone: as before, no choice)
        with mock.patch.object(QDialog, "exec", lambda dlg: QDialog.Accepted):
            got = dialogs.numbering_dialog(self.win, 3)
        self.assertIsNone(got["attr"])


if __name__ == "__main__":
    unittest.main()
