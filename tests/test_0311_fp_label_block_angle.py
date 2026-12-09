"""A footprint's label lines turned in its block (the owner, 0.31.1: "I need to be able to edit
a block and have its labels able to change rotation at the block level, like a breaker.
Breakers are mounted close to each other, so I want all of them to be vertical not
horizontal"): Block properties, Label lines, an Angle and Keep readable per line, kept with
the block (library and project); every copy without its own angle takes it, turned from the
footprint's own direction as a copy's own angle is; a copy turned on its own keeps its own."""
import json
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QCheckBox, QDialog, QDoubleSpinBox, QMessageBox, QTableWidget

from tests.test_0241_fp_label_sizes import NAME, Base, block

from kanzonascad import model as M


def turned_block(rot, as_set=()):
    return M.BlockDef.from_dict(dict(block().to_dict(), label_rot=rot,
                                     label_as_set=list(as_set)))


class Model(Base):
    def angles(self, e=None):
        return {k: t.angle for k, t in (e or self.now()).label_texts()}

    def set_block(self, rot, as_set=()):
        with self.p.edit("block angle") as ed:
            ed.block(M.BlockDef.from_dict(dict(self.p.blocks[NAME].to_dict(),
                                               label_rot=rot, label_as_set=list(as_set))))

    def place(self, **kw):
        with self.p.edit("place") as ed:
            ed.change(self.s, self.now().copy(**kw))


class BlockAngleTest(Model):
    def test_every_copy_takes_it_existing_ones_too(self):
        with self.p.edit("more") as ed:
            other = ed.add(self.s, self.now().copy(id=None, pos=(30, 10)))
        self.set_block({"TAG": 90.0})
        self.assertEqual(self.angles(), {"tag": 90.0, "HP": 0.0, "VOLTS": 0.0})
        self.assertEqual(self.angles(self.s.entities[other.id])["tag"], 90.0)
        # (drawn so: a repaint draws world_entities)
        self.assertIn(90.0, [t.angle for t in self.now().world_entities()
                             if isinstance(t, M.Text) and t.text == "M1"])
        self.assertEqual(self.now().attr_rot, {})       # (nothing of the copy's own)

    def test_turned_from_the_footprints_own_direction(self):
        self.set_block({"TAG": 90.0})
        # (a breaker placed turned keeps its line along the part, read from the bottom or
        # the right)
        for a, want in ((0.0, 90.0), (90.0, 0.0), (180.0, 90.0), (270.0, 0.0)):
            self.place(angle=a)
            self.assertAlmostEqual(self.angles()["tag"], want, msg=a)
            self.assertAlmostEqual(self.now().attr_angle("@TAG"), (a + 90.0) % 360.0, msg=a)
        # flipped: as a copy's own angle is
        self.place(angle=0.0, mirror=True)
        self.assertAlmostEqual(self.now().attr_angle("@TAG"), 270.0)
        self.assertAlmostEqual(self.angles()["tag"], 90.0)

    def test_keep_readable_unticked_in_the_block(self):
        self.set_block({"TAG": 90.0}, as_set=["TAG"])
        self.place(angle=180.0)
        self.assertAlmostEqual(self.angles()["tag"], 270.0)
        self.assertFalse(self.now().label_readable("tag"))
        self.set_block({"TAG": 90.0})
        self.assertAlmostEqual(self.angles()["tag"], 90.0)

    def test_a_copy_turned_on_its_own_keeps_its_own(self):
        e = self.now().with_attr_angle("@TAG", 180.0)       # (drawn at 0: readable)
        with self.p.edit("own") as ed:
            ed.change(self.s, e)
        self.set_block({"TAG": 90.0})
        self.assertEqual(self.angles()["tag"], 0.0)
        # its angle typed as the block's: following the block again
        with self.p.edit("follow") as ed:
            ed.change(self.s, self.now().with_attr_angle("@TAG", 90.0))
        self.assertEqual(self.now().attr_rot, {})
        self.set_block({"TAG": 270.0}, as_set=["TAG"])
        self.assertEqual(self.angles()["tag"], 270.0)

    def test_a_copys_keep_readable_makes_the_line_its_own(self):
        self.set_block({"TAG": 90.0})
        self.place(angle=90.0)
        g = self.now().with_label_readable("tag", False)
        self.assertEqual(g.attr_rot, {"@TAG": 90.0})
        self.assertEqual(g.label_as_set, {"TAG"})
        self.assertAlmostEqual(dict(g.label_texts())["tag"].angle, 180.0)
        # (as the block's already: nothing changes)
        self.assertIs(self.now().with_label_readable("tag", True), self.now())

    def test_undo_and_redo(self):
        self.set_block({"TAG": 90.0})
        self.p.undo()
        self.assertEqual(self.angles()["tag"], 0.0)
        self.p.redo()
        self.assertEqual(self.angles()["tag"], 90.0)

    def test_kept_clean(self):
        d = turned_block({"tag": 450.0, "HP": 0.0, "CAT": "x"}, as_set=["hp"])
        self.assertEqual(d.label_rot, {"TAG": 90.0})
        self.assertEqual(d.label_as_set, {"HP"})
        self.assertNotIn("label_rot", block().to_dict())      # (an old block reads the same)


class FilesTest(Model):
    def test_save_and_open(self):
        self.set_block({"TAG": 90.0, "HP": 180.0}, as_set=["HP"])
        before = self.angles()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.kzcad")
            self.p.save(path)
            q = M.Project.load(path)
        self.assertEqual(q.blocks[NAME].label_rot, {"TAG": 90.0, "HP": 180.0})
        self.assertEqual(q.blocks[NAME].label_as_set, {"HP"})
        self.assertEqual(self.angles(q.sheets[0].entities[self.fp.id]), before)

    def test_library(self):
        self.lib.save_block(turned_block({"TAG": 90.0}, as_set=["TAG"]))
        got = self.lib.get("footprint", NAME)
        self.assertEqual((got.label_rot, got.label_as_set), ({"TAG": 90.0}, {"TAG"}))
        with open(self.lib._path("footprint", NAME), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["label_rot"], {"TAG": 90.0})

    def test_dxf_rotation(self):
        import ezdxf
        from kanzonascad import fileio
        self.set_block({"TAG": 90.0, "HP": 270.0}, as_set=["HP"])
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.dxf")
            fileio.export_dxf(self.p, self.s, path)
            doc = ezdxf.readfile(path)
        ref = [i for i in doc.modelspace().query("INSERT") if i.dxf.name.startswith("Battery")]
        got = {a.dxf.tag: round(a.dxf.rotation, 6) for a in ref[0].attribs
               if not a.is_invisible}
        self.assertEqual((got["TAG"], got["HP"], got["VOLTS"]), (90.0, 270.0, 0.0))


class LibraryTest(Model):
    def test_update_blocks_from_library(self):
        own = self.now().with_attr_angle("@HP", 180.0)      # (drawn at 0: readable)
        with self.p.edit("own") as ed:
            ed.change(self.s, own)
        self.lib.save_block(turned_block({"TAG": 90.0, "HP": 90.0}))
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            self.assertEqual(self.win.update_blocks_from_library(), 1)
        self.assertEqual(self.p.blocks[NAME].label_rot, {"TAG": 90.0, "HP": 90.0})
        self.assertEqual(self.angles(), {"tag": 90.0, "HP": 0.0, "VOLTS": 0.0})
        self.p.undo()
        self.assertEqual(self.angles(), {"tag": 0.0, "HP": 0.0, "VOLTS": 0.0})

    def test_block_properties(self):
        self.lib.save_block(block())
        seen = {}

        def answer(dlg):
            t = dlg.findChild(QTableWidget, "label_sizes")
            seen["head"] = [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())]
            a = dlg.findChild(QDoubleSpinBox, "label_angle_TAG")
            seen["blank"] = a.text()
            a.setValue(90.0)
            dlg.findChild(QCheckBox, "label_readable_HP").setChecked(False)
            return QDialog.Accepted
        steps = len(self.p.undo_stack)
        with mock.patch.object(QDialog, "exec", answer), \
                mock.patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            new = self.win.block_properties("footprint", NAME)
        self.assertEqual(seen["head"], ["Label line", "Text size", "Angle", "Keep readable",
                                         "Shown to start"])
        self.assertEqual(seen["blank"], "automatic")
        self.assertEqual((new.label_rot, new.label_as_set), ({"TAG": 90.0}, {"HP"}))
        got = self.lib.get("footprint", NAME)
        self.assertEqual((got.label_rot, got.label_as_set), ({"TAG": 90.0}, {"HP"}))
        self.assertEqual(len(self.p.undo_stack), steps + 1)
        self.assertEqual(self.angles()["tag"], 90.0)
        self.p.undo()
        self.assertEqual(self.angles()["tag"], 0.0)
        # shown again as set
        seen.clear()

        def look(dlg):
            seen["angle"] = dlg.findChild(QDoubleSpinBox, "label_angle_TAG").value()
            seen["hp"] = dlg.findChild(QCheckBox, "label_readable_HP").isChecked()
            return QDialog.Rejected
        with mock.patch.object(QDialog, "exec", look):
            self.win.block_properties("footprint", NAME)
        self.assertEqual(seen, {"angle": 90.0, "hp": False})

    def test_made_a_symbol_drops_them(self):
        from kanzonascad.library_panel import block_with_details
        new, _m = block_with_details(turned_block({"TAG": 90.0}, ["TAG"]), {"kind": "symbol"})
        self.assertEqual((new.label_rot, new.label_as_set), ({}, frozenset()))


class CopyWindowTest(Model):
    def window(self, fill):
        seen = {}

        def answer(dlg):
            fill(dlg, seen)
            return QDialog.Accepted
        with mock.patch.object(QDialog, "exec", answer):
            self.win.edit_attributes(self.now())
        return seen

    def test_the_window_shows_the_blocks_and_changes_nothing(self):
        self.set_block({"TAG": 90.0}, as_set=["TAG"])
        seen = self.window(lambda dlg, seen: seen.update(
            angle=dlg.findChild(QDoubleSpinBox, "label_angle_TAG").value(),
            tick=dlg.findChild(QCheckBox, "label_readable_TAG").isChecked()))
        self.assertEqual(seen, {"angle": 90.0, "tick": False})
        # (OK with nothing changed: still the block's, nothing of the copy's own)
        self.assertEqual((self.now().attr_rot, self.now().label_as_set), ({}, frozenset()))
        self.assertEqual(self.angles()["tag"], 90.0)

    def test_keep_readable_ticked_on_the_copy(self):
        self.set_block({"TAG": 90.0}, as_set=["TAG"])
        self.place(angle=180.0)
        self.assertEqual(self.angles()["tag"], 270.0)
        self.window(lambda dlg, _s: dlg.findChild(QCheckBox, "label_readable_TAG")
                    .setChecked(True))
        self.assertEqual(self.angles()["tag"], 90.0)
        self.assertEqual(self.now().attr_rot, {"@TAG": 90.0})
        # (the block's later changes leave it as it is now)
        self.set_block({"TAG": 0.0})
        self.assertEqual(self.angles()["tag"], 90.0)

    def test_the_properties_panel(self):
        self.set_block({"TAG": 90.0})
        self.win.properties()
        self.v.set_selection({self.fp.id})
        self.win._props_wait.stop()
        self.win.props_fill()
        w = self.win.props_panel.widgets
        self.assertIn("label_angle_TAG", w)
        f = self.win.props_panel.body.findChild(QDoubleSpinBox, "prop_label_angle_TAG")
        self.assertEqual(f.value(), 90.0)


if __name__ == "__main__":
    unittest.main()
