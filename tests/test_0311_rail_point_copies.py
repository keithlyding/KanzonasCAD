"""A footprint's DIN rail point changed in Edit block (the owner, 0.31.1: the placed copies
kept their insertion points and ended up off the rail): saving it, after Yes to updating the
copies, asks "N copies of ... sit on a DIN rail. Keep them on it?"; Yes moves each copy on a
rail (on every sheet, turned or flipped) so its new rail point lands where its old one was,
in the same step as the update, its wires following; No leaves them; copies off a rail are
never moved or counted; no question when the rail point stays."""
import tempfile
import unittest

from PySide6.QtWidgets import QMessageBox

from tests.util import window

from kanzonascad import block_editor as BE
from kanzonascad import model as M
from kanzonascad import railsnap as RS

W = 35 * M.MM_IN
NAME = "Rail test breaker"
ASK = "on a DIN rail. Keep"


def box(rail_pos=None):
    """A 2 x 4 footprint with a pin at the middle of its top and bottom."""
    return M.BlockDef(NAME, "footprint", [M.Polyline([(0, 0), (2, 0), (2, 4), (0, 4)], True)],
                      [{"name": "1", "pos": (1.0, 4.0)}, {"name": "2", "pos": (1.0, 0.0)}],
                      rail_pos=rail_pos)


class RailPointCopiesTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.library.folder = tempfile.mkdtemp()
        self.lib = self.win.library
        self.questions = []
        self.answers = {}
        self._q = QMessageBox.question

        def question(_parent, _title, text, *a, **k):
            self.questions.append(text)
            for key, ans in self.answers.items():
                if key in text:
                    return ans
            raise AssertionError("question not answered: %s" % text)
        QMessageBox.question = staticmethod(question)

    def tearDown(self):
        QMessageBox.question = self._q
        for i in range(self.win.tabs.count()):
            p = self.win.tabs.widget(i).project
            p.saved_at = len(p.undo_stack)
        self.win.library_dialog.hide()
        self.win.close()

    def project(self, rail_pos=None):
        """Two panel sheets: on the first a rail across with a copy on it, a flipped copy on
        it and a copy off it (with a wire on its pin 1); on the second a rail up and down with
        a copy turned 90 degrees on it, a wire on its pin 1."""
        b = box(rail_pos)
        self.lib.save_block(b)
        p = self.win.doc().project
        with p.edit("set up") as ed:
            ed.block(M.BlockDef.from_dict(b.to_dict()))
            defn = p.blocks[NAME]
            s1 = p.sheets[0]
            ed.sheet_meta(s1, kind="panel")
            s2 = ed.add_sheet(M.Sheet(title="Panel 2"))
            ed.sheet_meta(s2, kind="panel")
            r1 = ed.add(s1, M.Rail((0, 5), (20, 5), "TS35x7.5", W, 7.5 * M.MM_IN))
            r2 = ed.add(s2, M.Rail((8, 0), (8, 15), "TS35x7.5", W, 7.5 * M.MM_IN))

            def put(sheet, at, angle=0.0, mirror=False):
                ins = M.Insert(NAME, (0, 0), angle, 1.0, mirror, {}, defn, None, layer="PANEL")
                if at is not None:
                    q = RS.rail_point(ins)
                    ins = ins.moved(at[0] - q[0], at[1] - q[1])
                return ed.add(sheet, ins)
            on1 = put(s1, (3.0, 5.0))
            flip = put(s1, (9.0, 5.0), mirror=True)
            off = put(s1, (14.0, 11.0))
            on2 = put(s2, (8.0, 6.0), angle=90.0)
            w1 = ed.add(s1, M.Wire([dict(on1.pin_points())["1"], (3.0, 12.0)], layer="WIRES"))
            w2 = ed.add(s2, M.Wire([dict(on2.pin_points())["1"], (1.0, 6.0)], layer="WIRES"))
        self.assertTrue(RS.on_rail(s1, on1) and RS.on_rail(s1, flip) and RS.on_rail(s2, on2))
        self.assertFalse(RS.on_rail(s1, off))
        self.p, self.s1, self.s2 = p, s1, s2
        self.ids = {"on1": (s1, on1.id), "flip": (s1, flip.id), "off": (s1, off.id),
                    "on2": (s2, on2.id), "w1": (s1, w1.id), "w2": (s2, w2.id)}
        self.rails = (r1, r2)

    def ent(self, key):
        s, eid = self.ids[key]
        return s.entities[eid]

    def snapshot(self):
        return {k: self.ent(k).to_dict() for k in self.ids}

    def edit(self, change):
        """Edit block on the footprint, change(sheet, rail marker, editor project), Save
        block."""
        d = self.win.edit_block("footprint", NAME)
        s = d.view.sheet()
        mark = [e for e in s.entities.values() if e.layer == BE.LAYER_RAIL][0]
        with d.project.edit("edit") as ed:
            change(ed, s, mark)
        self.assertTrue(self.win.save_block())

    def rail_points(self):
        return {k: RS.rail_point(self.ent(k)) for k in ("on1", "flip", "off", "on2")}

    def close(self, a, b):
        self.assertAlmostEqual(a[0], b[0], places=9)
        self.assertAlmostEqual(a[1], b[1], places=9)

    def test_yes_keeps_copies_on_their_rail_on_every_sheet(self):
        self.project()
        before = self.rail_points()
        pos_off = self.ent("off").pos
        pin1 = {k: dict(self.ent(k).pin_points())["1"] for k in ("on1", "on2")}
        steps = len(self.p.undo_stack)
        snap = self.snapshot()
        self.answers = {"Update": QMessageBox.Yes, ASK: QMessageBox.Yes}
        # the DIN RAIL text moved up 1 (from the middle of the drawing: None to set)
        self.edit(lambda ed, s, m: ed.change(s, m.moved(0, 1.0)))
        self.assertEqual(self.lib.get("footprint", NAME).rail_pos, (1.0, 3.0))
        self.assertEqual(self.questions[-1],
                         "3 copies of %s sit on a DIN rail. Keep them on it?" % NAME)
        self.assertEqual(len(self.p.undo_stack), steps + 1)        # (one step with the update)
        self.assertEqual(self.p.blocks[NAME].rail_pos, (1.0, 3.0))
        after = self.rail_points()
        for k in ("on1", "flip", "on2"):
            self.close(after[k], before[k])
        self.assertTrue(RS.on_rail(self.s1, self.ent("on1")))
        self.assertTrue(RS.on_rail(self.s1, self.ent("flip")))
        self.assertTrue(RS.on_rail(self.s2, self.ent("on2")))
        # moved by the rail point's change, turned as each copy is
        self.close(self.ent("on1").pos, (snap["on1"]["pos"][0], snap["on1"]["pos"][1] - 1))
        self.close(self.ent("flip").pos, (snap["flip"]["pos"][0], snap["flip"]["pos"][1] + 1))
        self.close(self.ent("on2").pos, (snap["on2"]["pos"][0] + 1, snap["on2"]["pos"][1]))
        # the copy off the rail stays where it was (and kept its new rail point off it)
        self.assertEqual(self.ent("off").pos, pos_off)
        # the wires on the moved copies' pins followed
        self.close(self.ent("w1").points[0], (pin1["on1"][0], pin1["on1"][1] - 1))
        self.close(self.ent("w2").points[0], (pin1["on2"][0] + 1, pin1["on2"][1]))
        self.close(self.ent("w1").points[0], dict(self.ent("on1").pin_points())["1"])
        self.close(self.ent("w2").points[0], dict(self.ent("on2").pin_points())["1"])
        self.assertIn("3 moved to stay on their DIN rail", self.win.cmdline.history.toPlainText())
        # Undo takes back both the update and the moves
        self.p.undo()
        self.assertEqual(self.snapshot(), snap)
        self.assertIsNone(self.p.blocks[NAME].rail_pos)

    def test_no_leaves_them(self):
        self.project()
        snap = self.snapshot()
        self.answers = {"Update": QMessageBox.Yes, ASK: QMessageBox.No}
        self.edit(lambda ed, s, m: ed.change(s, m.moved(0, 1.0)))
        self.assertIn(ASK, self.questions[-1])
        self.assertEqual(self.p.blocks[NAME].rail_pos, (1.0, 3.0))   # (updated all the same)
        self.assertEqual(self.snapshot(), snap)
        self.assertFalse(RS.on_rail(self.s1, self.ent("on1")))

    def test_erased_marker_back_to_the_middle(self):
        # set to None: the rail point goes back to the middle of the drawing; Yes moves the
        # copies the other way
        self.project(rail_pos=(1.0, 3.0))
        before = self.rail_points()
        self.answers = {"Update": QMessageBox.Yes, ASK: QMessageBox.Yes}
        self.edit(lambda ed, s, m: ed.remove(s, m.id))
        self.assertIsNone(self.p.blocks[NAME].rail_pos)
        self.assertIn("3 copies", self.questions[-1])
        after = self.rail_points()
        for k in ("on1", "flip", "on2"):
            self.close(after[k], before[k])

    def test_no_question_when_the_rail_point_stays(self):
        self.project(rail_pos=(1.0, 3.0))
        snap = self.snapshot()
        self.answers = {"Update": QMessageBox.Yes}         # (the rail question would raise)
        self.edit(lambda ed, s, m: ed.add(s, M.Line((s.entities[m.id].pos[0] - 0.5,
                                                     s.entities[m.id].pos[1] - 1.0),
                                                    (s.entities[m.id].pos[0] + 0.5,
                                                     s.entities[m.id].pos[1] - 1.0))))
        self.assertEqual(len(self.questions), 1)
        self.assertEqual(len(self.p.blocks[NAME].entities), 2)       # (updated)
        self.assertEqual(self.snapshot(), snap)

    def test_no_question_without_copies_on_a_rail_or_without_update(self):
        self.project()
        with self.p.edit("off the rails") as ed:
            for r, s in zip(self.rails, (self.s1, self.s2)):
                ed.remove(s, r.id)
        snap = self.snapshot()
        self.answers = {"Update": QMessageBox.Yes}
        self.edit(lambda ed, s, m: ed.change(s, m.moved(0, 1.0)))
        self.assertEqual(len(self.questions), 1)
        self.assertEqual(self.snapshot(), snap)
        # No to updating the copies: nothing more asked
        self.p.undo()
        self.p.undo()
        self.questions.clear()
        self.answers = {"Update": QMessageBox.No}
        self.edit(lambda ed, s, m: ed.change(s, m.moved(0, -0.5)))
        self.assertEqual(len(self.questions), 1)

    def test_rail_copies_model(self):
        # (no window: the copies on a rail, only when the rail point moves)
        self.project()
        new = box((1.0, 3.0))
        got = BE.rail_copies(self.p, NAME, new)
        self.assertEqual(sorted((s.id, e.id) for s, e in got),
                         sorted([(self.s1.id, self.ids["on1"][1]),
                                 (self.s1.id, self.ids["flip"][1]),
                                 (self.s2.id, self.ids["on2"][1])]))
        self.assertEqual(BE.rail_copies(self.p, NAME, box()), [])


if __name__ == "__main__":
    unittest.main()
