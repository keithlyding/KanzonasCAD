"""A wire's gauge in its gauge label turned on or off for that wire alone, as its color is
(the owner, Dec 11 2026: "I can turn off color in a wire's label individually but not gauge
size. Can i be able to turn that off as well?"): Properties, Wire, Gauge in its label, As its
layer / Shown / Off. Off, the label shows the wire's color alone when that's shown, else no
label; Shown, its gauge even where its layer's gauge is hidden."""
import os
import tempfile
import unittest

from PySide6.QtTest import QTest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import props_panel as PP
from kanzonascad import wirenums


class GaugeLabelPerWireTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        with self.p.edit("layer") as ed:
            ed.layer("WIRE BLU", None, M.Layer("WIRE BLU", "#0000ff", awg="16",
                                               wire_color="BLU").to_dict())
            self.top = ed.add(self.s, M.Wire([(1.0, 8.0), (9.0, 8.0)], layer="WIRE BLU"))
            self.low = ed.add(self.s, M.Wire([(1.0, 4.0), (9.0, 4.0)], layer="WIRE BLU"))

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def labels(self):
        return sorted(t.text for t in wirenums.gauge_labels(self.p, self.s))

    def set(self, w, **kw):
        with self.p.edit("wire") as ed:
            ed.change(self.s, self.s.entities[w.id].copy(**kw))

    def test_off_leaves_its_label_out(self):
        self.assertEqual(self.labels(), ["16 AWG", "16 AWG"])
        self.set(self.top, show_gauge=False)
        self.assertEqual(self.labels(), ["16 AWG"])
        self.p.undo()
        self.assertEqual(self.labels(), ["16 AWG", "16 AWG"])

    def test_off_with_its_color_shows_the_color_alone(self):
        self.set(self.top, show_gauge=False, show_color=True)
        self.assertEqual(self.labels(), ["16 AWG", "BLU"])

    def test_off_with_a_size_of_its_own(self):
        self.set(self.top, awg="12", show_gauge=False)
        self.assertEqual(self.labels(), ["16 AWG"])

    def test_shown_where_its_layer_hides_it(self):
        with self.p.edit("layer") as ed:
            lay = self.p.layers["WIRE BLU"]
            d = lay.to_dict()
            d["gauge_shown"] = False
            ed.layer("WIRE BLU", lay.to_dict(), d)
        self.assertEqual(self.labels(), [])
        self.set(self.low, show_gauge=True)
        self.assertEqual(self.labels(), ["16 AWG"])

    def test_kept_through_save_and_open_and_a_cut(self):
        self.set(self.top, show_gauge=False)
        self.set(self.low, show_gauge=True)
        d = tempfile.mkdtemp()
        path = os.path.join(d, "g.kzcad")
        self.p.save(path)
        q = M.Project.load(path)
        got = sorted((w.points[0][1], w.show_gauge) for w in q.sheets[0].wires())
        self.assertEqual(got, [(4.0, True), (8.0, False)])
        # (a wire cut in two by a symbol placed on it keeps it on both pieces)
        from kanzonascad import wires
        d = M.BlockDef("Cut test", "symbol", [M.Line((0, 0), (0.5, 0))],
                       pins=[{"name": "1", "pos": (0.0, 0.0)}, {"name": "2", "pos": (0.5, 0.0)}],
                       prefix="X")
        with self.p.edit("place") as ed:
            ed.block(d)
            ins = ed.add(self.s, M.Insert(d.name, (4.0, 8.0), 0.0, 1.0, False, {}, d))
            wires.break_under(ed, self.s, ins)
        top = [w for w in self.s.wires() if w.points[0][1] == 8.0]
        self.assertEqual(len(top), 2)
        self.assertTrue(all(w.show_gauge is False for w in top))

    def settle(self):
        for _i in range(500):
            if not self.win.props_busy():
                return
            QTest.qWait(5)
        self.fail("the panel never filled")

    def test_properties_panel(self):
        self.win.properties()
        self.v.set_selection({self.top.id})
        self.settle()
        w = self.win.props_panel.widgets["gauge_label"]
        self.assertEqual(w.currentText(), "As its layer")
        i = next(j for j, x in enumerate(w.datas) if PP._same(x, False))
        n = len(self.p.undo_stack)
        w.setCurrentIndex(i)
        w.activated.emit(i)
        self.settle()
        self.assertIs(self.s.entities[self.top.id].show_gauge, False)
        self.assertEqual(len(self.p.undo_stack), n + 1)
        self.assertEqual(self.labels(), ["16 AWG"])
        # (two wires, one off and one as its layer: *varies*)
        self.v.set_selection({self.top.id, self.low.id})
        self.settle()
        self.assertEqual(self.win.props_panel.widgets["gauge_label"].currentText(), PP.VARIES)

    def test_two_sizes_one_over_the_other(self):
        # (the sweep, 0.39, seed 12503, step 144: a 16 AWG wire and a 12 AWG one drawn exactly
        # over each other, each its own label; both labels named the 16 AWG wire, so Scoot
        # picked the wrong one and the 12 AWG wire had a 16 AWG label as its own)
        with self.p.edit("wire") as ed:
            over = ed.add(self.s, M.Wire([(1.0, 8.0), (9.0, 8.0)], layer="WIRE BLU", awg="12"))
        named = {}
        for t, _mark, runs in wirenums.gauge_owners(self.p, self.s):
            for run in runs:
                for i in run:
                    named.setdefault(i, set()).add(t.text.split(" AWG")[0])
        self.assertEqual(named.get(over.id), {"12"})
        self.assertEqual(named.get(self.top.id), {"16"})


if __name__ == "__main__":
    unittest.main()
