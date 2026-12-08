"""Each label line of a footprint placed in its block (the owner, Dec 8 2026: "I also need to
be able to move the attributes in the block editing, so I don't have to manually move them
one by one. Right now, the only attribute I can relocate is the label"; then "For each label
line in block editing, I would like the attributes placed separately so all copies follow").

Edit block shows a marker for each line (TAG, the block's own attributes and joined lines) on
layer BLOCK LABEL LINES. One moved goes there on every copy, turned and flipped with it; the
other lines close up at the label spot; a line a copy has dragged keeps its own place. One left
where it opened, or erased, stays in the label's stack."""
import tempfile
import unittest

from PySide6.QtWidgets import QMessageBox

from tests.util import APP, window

from kanzonascad import block_editor as BE
from kanzonascad import model as M

FP = "Spots drive 0835"


def drive(label_at=None):
    return M.BlockDef(FP, "footprint", [M.Polyline([(0, 0), (3, 0), (3, 4), (0, 4)], True)],
                      tag_pos=(1.5, 2.0), category="Mine",
                      attr_texts=[{"attr": "IPNET", "pos": (0.0, -1.0), "height": 0.08},
                                  {"attr": "IPHOST", "pos": (0.0, -1.2), "height": 0.08}],
                      label_joins={"IP": "{IPNET}.{IPHOST}"}, label_at=label_at)


def copy(defn, pos=(10, 10), angle=0.0, **kw):
    return M.Insert(defn.name, pos, angle=angle, defn=defn, label="tag,IP", tag_h=0.1,
                    attrs={"TAG": "VFD1", "IPNET": "10.0.0", "IPHOST": "5"}, **kw)


def where(e):
    return {k: tuple(round(c, 9) for c in t.pos) for k, t in e.label_texts()}


class Model(unittest.TestCase):
    def test_a_placed_line_goes_there_on_every_copy(self):
        d = drive({"IP": (1.5, 0.5)})
        a, b = copy(d), copy(d, (20, 10), angle=90.0)
        self.assertEqual(where(a)["IP"], (11.5, 10.5))
        self.assertEqual(where(b)["IP"], (19.5, 11.5))     # (turned with its copy)
        # (the tag alone at the label spot: the stack closed up)
        self.assertEqual(where(a)["tag"], (11.5, 12.0))

    def test_none_placed_stacks_as_before(self):
        a = copy(drive())
        ys = [p[1] for p in where(a).values()]
        self.assertAlmostEqual((ys[0] + ys[1]) / 2, 12.0)
        self.assertGreater(ys[0], ys[1])

    def test_a_line_dragged_on_a_copy_keeps_its_place(self):
        a = copy(drive({"IP": (1.5, 0.5)}), attr_at={"@IP": (2.5, 3.5, 0.0)})
        self.assertEqual(where(a)["IP"], (12.5, 13.5))

    def test_kept_with_the_block(self):
        d = drive({"ip": (1.5, 0.5), "TAG": [0, 1], "bad key": (0, 0), "CAT": ("x", 1)})
        self.assertEqual(d.label_at, {"IP": (1.5, 0.5), "TAG": (0.0, 1.0)})
        self.assertEqual(M.BlockDef.from_dict(d.to_dict()).label_at, d.label_at)
        self.assertNotIn("label_at", drive().to_dict())


class BlockEditor(unittest.TestCase):
    def marks(self, s):
        return {e.text: e for e in s.entities.values() if e.layer == BE.LAYER_LINES}

    def test_a_marker_for_each_line_and_saved_unchanged(self):
        d = drive({"CAT": (0.5, 4.5)})
        proj, sess = BE.open_block(d)
        self.assertEqual(sorted(self.marks(proj.sheets[0])),
                         ["CAT", "IP", "IPHOST", "IPNET", "TAG"])
        res = BE.to_block(proj, sess)
        self.assertEqual(res.defn.to_dict(), d.to_dict())
        self.assertEqual(res.warnings, [])

    def test_moved_erased_and_typed(self):
        d = drive({"CAT": (0.5, 4.5)})
        proj, sess = BE.open_block(d)
        s = proj.sheets[0]
        m = self.marks(s)
        before = m["IP"].pos
        with proj.edit("move") as ed:
            ed.change(s, m["IP"].moved(0.25, -3.0))
            ed.remove(s, m["CAT"].id)
        got = BE.to_block(proj, sess).defn.label_at
        ox, oy = sess.offset
        self.assertEqual(set(got), {"IP"})
        self.assertAlmostEqual(got["IP"][0], before[0] + 0.25 - ox)
        self.assertAlmostEqual(got["IP"][1], before[1] - 3.0 - oy)
        # (a marker copied and typed another line's key places that one; one that isn't a
        # key, or a second of one, is left out with a word)
        with proj.edit("typed") as ed:
            ed.add(s, M.Text((ox + 1, oy + 4.5), "desc", 0.06, layer=BE.LAYER_LINES))
            ed.add(s, M.Text((ox, oy), "no good", 0.06, layer=BE.LAYER_LINES))
            ed.add(s, M.Text((ox + 2, oy), "IP", 0.06, layer=BE.LAYER_LINES))
        res = BE.to_block(proj, sess)
        self.assertEqual(set(res.defn.label_at), {"IP", "DESC"})
        self.assertEqual(res.defn.label_at["DESC"], (1.0, 4.5))
        self.assertEqual(len(res.warnings), 2, res.warnings)

    def test_a_symbol_has_none(self):
        sym = M.BlockDef("Spots coil", "symbol", [M.Circle((0, 0), 0.1)], tag_pos=(0, 0.2))
        proj, _sess = BE.open_block(sym)
        self.assertEqual(self.marks(proj.sheets[0]), {})


class EditBlock(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.win.library.folder = tempfile.mkdtemp()
        self.win.library.save_block(drive())
        self.p = self.v.project
        with self.p.edit("blocks") as ed:
            ed.block(drive())
            self.panel = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
        with self.p.edit("copies") as ed:
            self.a = ed.add(self.panel, copy(self.p.blocks[FP]))
            self.b = ed.add(self.panel, copy(self.p.blocks[FP], (20, 10), angle=90.0))
        self.v.show_sheet(self.panel.id)
        self._q = QMessageBox.question
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

    def tearDown(self):
        QMessageBox.question = self._q
        for i in range(self.win.tabs.count()):
            p = self.win.tabs.widget(i).project
            p.saved_at = len(p.undo_stack)
        self.win.library_dialog.hide()
        self.win.close()
        self.assertTrue(APP)

    def test_every_copy_follows(self):
        d = self.win.edit_block("footprint", FP)
        s = d.view.sheet()
        m = {e.text: e for e in s.entities.values() if e.layer == BE.LAYER_LINES}
        ox, oy = d.block_session.offset
        with d.project.edit("move") as ed:
            ed.change(s, m["IP"].moved(ox + 1.5 - m["IP"].pos[0], oy + 0.5 - m["IP"].pos[1]))
        self.assertTrue(self.win.save_block())
        self.assertEqual(self.win.library.get("footprint", FP).label_at, {"IP": (1.5, 0.5)})
        a, b = self.panel.entities[self.a.id], self.panel.entities[self.b.id]
        self.assertEqual(where(a)["IP"], (11.5, 10.5))
        self.assertEqual(where(b)["IP"], (19.5, 11.5))
        self.p.undo()
        self.assertNotEqual(where(self.panel.entities[self.a.id])["IP"], (11.5, 10.5))


if __name__ == "__main__":
    unittest.main()
