"""A project knows the KanzonasCAD version that saved it, and an older KanzonasCAD says so
(the owner, Dec 7 2026: a drawing made at work, opened at home on an older version, said only
that it couldn't read a callout; "I would rather drawings would know what version they were
created on and let the user know that it was done on (for example) version 2, but you are
running version 1")."""
import json
import os
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import __version__
from kanzonascad import model as M


class SavedByTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.told = []
        self.win.tell_newer_file = lambda path, by, opened: self.told.append(
            (os.path.basename(path), by, opened))
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        for _w, d in list(self.win.documents()):
            d.project.saved_at = len(d.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def write(self, name, change):
        d = M.Project.new().to_dict()
        change(d)
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)
        return path

    def test_saved_with_its_version(self):
        path = os.path.join(self.dir, "mine.kzcad")
        M.Project.new().save(path, backups=0)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["saved_by"], __version__)
        self.assertEqual(M.Project.load(path).saved_by, __version__)

    def later_kind(self, d):
        d["saved_by"] = "99.1"
        d["sheets"][0]["entities"].append({"kind": "hologram", "id": 999, "layer": "0"})

    def test_a_later_versions_file_it_cant_read(self):
        path = self.write("later.kzcad", self.later_kind)
        with self.assertRaises(M.NewerFileError) as got:
            M.Project.load(path)
        self.assertIn("99.1", str(got.exception))
        self.assertIn(__version__, str(got.exception))
        self.assertIsNone(self.win.open_path(path))
        self.assertEqual(self.told, [("later.kzcad", "99.1", False)])
        self.assertFalse([d for _w, d in self.win.documents() if d.project.path == path])

    def test_a_later_versions_file_it_can_read(self):
        path = self.write("later_ok.kzcad", lambda d: d.update(saved_by="99.1"))
        doc = self.win.open_path(path)
        self.assertIsNotNone(doc)
        self.assertEqual(self.told, [("later_ok.kzcad", "99.1", True)])

    def test_its_own_or_an_older_versions_file_says_nothing(self):
        for by in (__version__, "0.1", ""):
            path = self.write("v%s.kzcad" % (by or "none"), lambda d: d.update(saved_by=by))
            self.assertIsNotNone(self.win.open_path(path))
        self.assertEqual(self.told, [])

    def test_the_message_names_both_versions(self):
        from PySide6.QtWidgets import QMessageBox
        shown, checked = [], []
        real = QMessageBox.exec
        QMessageBox.exec = lambda box: shown.append(box.text()) or 0
        self.win.check_updates = lambda manual=True: checked.append(manual)
        try:
            type(self.win).tell_newer_file(self.win, "/x/later.kzcad", "99.1", False)
        finally:
            QMessageBox.exec = real
        self.assertEqual(len(shown), 1)
        self.assertIn("later.kzcad was saved with KanzonasCAD 99.1, and this is KanzonasCAD %s"
                      % __version__, shown[0])
        self.assertIn("can't be opened here", shown[0])
        self.assertEqual(checked, [])               # (closed: no check for updates)

    def test_a_file_that_doesnt_say_fails_as_before(self):
        def change(d):
            self.later_kind(d)
            del d["saved_by"]
        path = self.write("unsaid.kzcad", change)
        with self.assertRaises(ValueError) as got:
            M.Project.load(path)
        self.assertNotIsInstance(got.exception, M.NewerFileError)


if __name__ == "__main__":
    unittest.main()
