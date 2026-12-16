"""Import layers: the layers of another project or a template brought into this one (the
owner, Dec 15 2026: "I've added a number of new wire layers... I want to make sure they're on
every future project", and as AutoCAD Electrical's wire type Import)."""
import os
import tempfile
import unittest

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QTableWidget

from tests.util import APP, window

from kanzonascad import dialogs, layer_import
from kanzonascad import model as M


def source_project(path):
    """A project with wire layers of the owner's kind, one plain layer and a changed WIRES."""
    q = M.Project()
    with q.edit("layers") as ed:
        ed.layer("120V ORG", None, M.Layer("120V ORG", "#ff8c00", awg="14",
                                           wire_color="ORG").to_dict())
        ed.layer("24VDC VIO", None, M.Layer("24VDC VIO", "#9040ff", awg="18", wire_color="VIO",
                                            linetype="dashed").to_dict())
        ed.layer("AIRGAPS", None, M.Layer("AIRGAPS", "#00ffff", plot=False).to_dict())
        ed.layer("SAME", None, M.Layer("SAME", "#123456").to_dict())
    q.save(path)
    return q


class ImportLayersTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "Template.kzcad")
        source_project(self.path)
        with self.p.edit("mine") as ed:
            # (the same name with other settings, switched off and locked here)
            ed.layer("120V ORG", None, M.Layer("120V ORG", "#ffffff", visible=False,
                                               locked=True, awg="12").to_dict())
            ed.layer("SAME", None, M.Layer("SAME", "#123456").to_dict())

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_read_leaves_out_layer_0(self):
        got = layer_import.read(self.path)
        self.assertNotIn("0", got)
        self.assertIn("24VDC VIO", got)
        self.assertEqual(got["24VDC VIO"]["linetype"], "dashed")

    def test_status_of_each(self):
        got = layer_import.read(self.path)
        st = {n: layer_import.status(self.p, n, d) for n, d in got.items()}
        self.assertEqual(st["24VDC VIO"], "new")
        self.assertEqual(st["120V ORG"], "different")
        self.assertEqual(st["SAME"], "same")

    def test_new_added_existing_takes_settings_keeps_on_and_locked(self):
        dlg = dialogs.LayersDialog(self.win, self.p, "0")
        seen = []

        def ask(_parent, source, rows):
            seen.append((source, rows))
            return ["24VDC VIO", "120V ORG", "AIRGAPS", "SAME"]
        undo_before = len(self.p.undo_stack)
        added, changed = dlg.import_from(self.path, ask)
        self.assertEqual(seen[0][0], "Template.kzcad")
        self.assertEqual(sorted(added), ["24VDC VIO", "AIRGAPS"])
        self.assertEqual(changed, ["120V ORG"])            # (SAME: nothing to change)
        lay = self.p.layers["120V ORG"]
        self.assertEqual((lay.color, lay.awg, lay.wire_color), ("#ff8c00", "14", "ORG"))
        self.assertFalse(lay.visible)                      # (its On and Locked stay)
        self.assertTrue(lay.locked)
        self.assertEqual(self.p.layers["24VDC VIO"].linetype, "dashed")
        self.assertFalse(self.p.layers["AIRGAPS"].plot)
        # the dialog's table shows them
        names = [dlg.table.item(r, 0).text().lstrip("> ") for r in range(dlg.table.rowCount())]
        self.assertIn("24VDC VIO", names)
        # one undo takes the whole import back
        self.assertEqual(len(self.p.undo_stack), undo_before + 1)
        self.p.undo()
        self.assertNotIn("24VDC VIO", self.p.layers)
        self.assertNotIn("AIRGAPS", self.p.layers)
        self.assertEqual(self.p.layers["120V ORG"].awg, "12")
        self.p.redo()
        self.assertEqual(self.p.layers["120V ORG"].awg, "14")
        # and they are saved with the project
        out = os.path.join(self.dir, "out.kzcad")
        self.p.save(out)
        q = M.Project.load(out)
        self.assertEqual(q.layers["24VDC VIO"].wire_color, "VIO")
        dlg.close()

    def test_wire_layers_tab_lists_only_wire_layers(self):
        dlg = dialogs.LayersDialog(self.win, self.p, "0", wires_only=True)
        seen = []

        def ask(_parent, _source, rows):
            seen.extend(n for n, _d, _s in rows)
            return None                                    # (cancelled: nothing changes)
        before = self.p.to_dict()["layers"]
        self.assertIsNone(dlg.import_from(self.path, ask))
        self.assertEqual(sorted(seen), ["120V ORG", "24VDC VIO", "WIRES"])   # (not AIRGAPS, SAME)
        self.assertEqual(self.p.to_dict()["layers"], before)
        dlg.close()

    def test_unreadable_file_is_said_not_raised(self):
        bad = os.path.join(self.dir, "bad.kzcad")
        with open(bad, "w", encoding="utf-8") as f:
            f.write("not json")
        said = []
        dlg = dialogs.LayersDialog(self.win, self.p, "0")
        orig = dialogs.QMessageBox.warning
        dialogs.QMessageBox.warning = lambda *a: said.append(a[2])
        try:
            self.assertIsNone(dlg.import_from(bad, lambda *a: ["x"]))
        finally:
            dialogs.QMessageBox.warning = orig
        self.assertTrue(said and "Couldn't read" in said[0])
        dlg.close()

    def test_the_window_ticks_new_ones_only(self):
        rows = [(n, d, layer_import.status(self.p, n, d))
                for n, d in layer_import.read(self.path).items()]
        state = {}

        def answer():
            dlg = QApplication.activeModalWidget()
            t = dlg.findChild(QTableWidget, "import_layers_table")
            for r in range(t.rowCount()):
                it = t.item(r, 0)
                state[it.text()] = (it.checkState() == Qt.Checked,
                                    bool(it.flags() & Qt.ItemIsEnabled))
            dlg.accept()
        QTimer.singleShot(0, answer)
        got = dialogs.import_layers_question(self.win, "Template.kzcad", rows)
        self.assertEqual(state["24VDC VIO"], (True, True))
        self.assertEqual(state["120V ORG"], (False, True))    # (tick to take the file's)
        self.assertEqual(state["SAME"], (False, False))       # (nothing to take)
        self.assertEqual(sorted(got), ["24VDC VIO", "AIRGAPS"])


if __name__ == "__main__":
    unittest.main()
