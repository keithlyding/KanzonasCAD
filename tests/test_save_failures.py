"""Saving when things go wrong (a code review, Dec 2026, asked for these): a full disk during
Save, during the backup Save makes first, or during autosave; KanzonasCAD stopped part way
through a save (a crash, a power cut); and recovering from an autosave copy that is damaged.
Each time the project's own file stays as it was and opens, no half-written file is left
beside it or listed as a backup, and the failure is told, never a crash."""
import errno
import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QMessageBox

from tests.util import window

from kanzonascad import backup
from kanzonascad import model as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _project(lines=1):
    p = M.Project.new()
    with p.edit("lines") as ed:
        for i in range(lines):
            ed.add(p.sheets[0], M.Line((i, 0), (i, 1)))
    return p


def _disk_full(*_a, **_k):
    raise OSError(errno.ENOSPC, "No space left on device")


def _count(path):
    return len(M.Project.load(path).sheets[0].entities)


def _leftover_tmp(folder):
    return glob.glob(os.path.join(glob.escape(folder), "**", "*.tmp"), recursive=True)


class DiskFullTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "Job.kzcad")
        self.p = _project(1)
        self.p.save(self.path)
        with self.p.edit("more") as ed:
            ed.add(self.p.sheets[0], M.Line((5, 5), (6, 6)))

    def test_during_the_write(self):
        with mock.patch("os.fsync", _disk_full):
            with self.assertRaises(OSError):
                self.p.save(self.path)
        self.assertEqual(_count(self.path), 1)          # the file as it was
        self.assertEqual(_leftover_tmp(self.folder), [])
        self.assertTrue(self.p.is_modified())           # still to save
        self.p.save(self.path)                          # space again: it saves
        self.assertEqual(_count(self.path), 2)

    def test_during_the_backup(self):
        def half_copy(src, dst, **_k):
            with open(src, "rb") as a, open(dst, "wb") as b:
                b.write(a.read()[:20])
            _disk_full()
        with mock.patch("shutil.copy2", half_copy):
            with self.assertRaises(OSError):
                self.p.save(self.path)
        self.assertEqual(backup.list_backups(self.path), [])   # no cut-off copy listed
        self.assertEqual(_leftover_tmp(self.folder), [])
        self.assertEqual(_count(self.path), 1)
        self.p.save(self.path)
        olds = backup.list_backups(self.path)
        self.assertEqual([_count(f) for f in olds], [1])

    def test_a_good_backup_is_never_pruned_for_a_cut_off_one(self):
        for i in range(3):
            with self.p.edit("t") as ed:
                ed.sheet_meta(self.p.sheets[0], title="v%d" % i)
            self.p.save(self.path, backups=3)
        before = backup.list_backups(self.path)

        def half_copy(src, dst, **_k):
            with open(dst, "wb") as f:
                f.write(b"{")
            _disk_full()
        with mock.patch("shutil.copy2", half_copy), self.assertRaises(OSError):
            self.p.save(self.path, backups=3)
        self.assertEqual(backup.list_backups(self.path), before)
        for f in before:
            M.Project.load(f)                           # every one still opens

    def test_told_in_the_window_and_still_to_save(self):
        w, _v = window()
        try:
            d = w.doc()
            w._save_to(d, self.path)
            with d.project.edit("t") as ed:
                ed.add(d.project.sheets[0], M.Line((7, 7), (8, 8)))
            told = []
            with mock.patch("os.fsync", _disk_full), \
                    mock.patch.object(QMessageBox, "warning",
                                      lambda *a, **k: told.append(a[2])):
                self.assertFalse(w.save())
            self.assertEqual(len(told), 1)
            self.assertIn("Couldn't save", told[0])
            self.assertIn("No space left", told[0])
            self.assertTrue(d.project.is_modified())
            self.assertEqual(_leftover_tmp(self.folder), [])
        finally:
            d.project.saved_at = len(d.project.undo_stack)
            w.close()

    def test_during_autosave(self):
        key = os.path.join(self.folder, "Auto.kzcad")
        first = backup.write_autosave(self.p, key)
        with self.p.edit("more") as ed:
            ed.add(self.p.sheets[0], M.Line((9, 9), (9, 10)))
        with mock.patch("os.fsync", _disk_full), self.assertRaises(OSError):
            backup.write_autosave(self.p, key)
        self.assertEqual(_leftover_tmp(backup.recovery_folder()), [])
        self.assertEqual(_count(first), 2)              # the last good autosave kept
        backup.remove_autosave(key)


# a save stopped part way: the process ends there, with no clean-up of any kind
_STOPPED = r"""
import os, sys, shutil
sys.path.insert(0, sys.argv[1])
from kanzonascad import model as M
p = M.Project.load(sys.argv[2])
with p.edit("more") as ed:
    for i in range(2000):
        ed.add(p.sheets[0], M.Line((i, 5), (i, 6)))
where = sys.argv[3]
if where == "write":
    real = os.fsync
    def stop(fd):
        os._exit(3)
    os.fsync = stop
else:
    def stop(src, dst, **k):
        with open(src, "rb") as a, open(dst, "wb") as b:
            b.write(a.read()[:30])
        os._exit(3)
    shutil.copy2 = stop
p.save(sys.argv[2])
"""


class StoppedPartWayTest(unittest.TestCase):
    def _stop(self, where):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "Job.kzcad")
        _project(3).save(path)
        script = os.path.join(tempfile.mkdtemp(), "stop.py")
        with open(script, "w") as f:
            f.write(_STOPPED)
        r = subprocess.run([sys.executable, script, ROOT, path, where], capture_output=True,
                           text=True, timeout=300)
        self.assertEqual(r.returncode, 3, r.stderr)
        return folder, path

    def test_stopped_while_writing(self):
        folder, path = self._stop("write")
        self.assertEqual(_count(path), 3)               # the file as it was, whole
        p = M.Project.load(path)                        # and the next save works
        p.save(path)
        self.assertEqual(_leftover_tmp(folder), [])

    def test_stopped_while_backing_up(self):
        folder, path = self._stop("backup")
        self.assertEqual(_count(path), 3)
        self.assertEqual(backup.list_backups(path), [])     # the cut-off copy isn't one
        p = M.Project.load(path)
        p.save(path)
        self.assertEqual([_count(f) for f in backup.list_backups(path)], [3])
        self.assertEqual(_leftover_tmp(folder), [])


class DamagedAutosaveTest(unittest.TestCase):
    def setUp(self):
        for f, _o, _t, _r in backup.leftovers():
            os.remove(f)
        self.w, _v = window()

    def tearDown(self):
        for i in range(self.w.tabs.count()):
            pr = self.w.tabs.widget(i).project
            pr.saved_at = len(pr.undo_stack)
        self.w.close()
        for f in glob.glob(os.path.join(glob.escape(backup.recovery_folder()), "*")):
            os.remove(f)

    def _recover(self):
        told = []
        with mock.patch.object(QMessageBox, "question",
                               staticmethod(lambda *a, **k: QMessageBox.Yes)), \
                mock.patch.object(QMessageBox, "warning",
                                  lambda *a, **k: told.append(a[2])):
            n = self.w.offer_recovery()
        return n, told

    def _damaged(self, key, content):
        p = _project(2)
        p.path = key
        path = backup.write_autosave(p, key)
        with open(path, "wb") as f:
            f.write(content)
        return path

    def test_cut_off_zeros_empty_and_not_a_project(self):
        own = os.path.join(tempfile.mkdtemp(), "Own.kzcad")
        _project(4).save(own)
        good = _project(2)
        good.path = own
        backup.write_autosave(good, own)
        with open(backup.autosave_path(own), "rb") as f:
            whole = f.read()
        bad = [self._damaged("half", whole[:len(whole) // 2]),
               self._damaged("zeros", b"\0" * 300),
               self._damaged("empty", b""),
               self._damaged("list", b"[]"),
               self._damaged("odd", b"\xff\xfe junk")]
        n, told = self._recover()
        self.assertEqual(n, 1)                      # the good one recovered
        self.assertEqual(len(told), len(bad))       # each damaged one told
        self.assertTrue(all("is damaged and couldn't be recovered" in t for t in told))
        for p in bad:
            self.assertFalse(os.path.exists(p))
            self.assertTrue(os.path.exists(p + backup.DAMAGED))     # kept, set aside
        self.assertEqual(backup.leftovers(), [])    # not offered at the next start
        self.assertEqual(_count(own), 4)            # the project's own file untouched

    def test_the_message_points_to_the_file_and_its_backups(self):
        own = os.path.join(tempfile.mkdtemp(), "Pump.kzcad")
        _project(1).save(own)
        self.w._remember(own)           # (in the recent files: the damaged copy is its)
        p = _project(2)
        p.path = own
        path = backup.write_autosave(p, own)
        with open(path, "w") as f:
            f.write('{"sheets": [')
        _n, told = self._recover()
        self.assertIn(own, told[0])
        self.assertIn("Open backups folder", told[0])
        self.assertIn(path + backup.DAMAGED, told[0])

    def test_one_whose_project_is_unknown_says_so(self):
        path = self._damaged(os.path.join(tempfile.mkdtemp(), "Gone.kzcad"), b"{")
        _n, told = self._recover()
        self.assertIn("autosave copy of an unsaved project or one not in the recent files",
                      told[0])
        self.assertTrue(os.path.exists(path + backup.DAMAGED))

    def test_a_second_damaged_copy_of_the_same_project_is_kept_too(self):
        first = self._damaged("again", b"{")
        self._recover()
        self._damaged("again", b"[")
        self._recover()
        self.assertTrue(os.path.exists(first + backup.DAMAGED))
        self.assertTrue(os.path.exists("%s (2)%s" % (first, backup.DAMAGED)))

    def test_a_good_autosave_still_reads_as_json(self):
        key = os.path.join(tempfile.mkdtemp(), "J.kzcad")
        p = _project(2)
        p.path = key
        path = backup.write_autosave(p, key)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["autosave_of"], key)


if __name__ == "__main__":
    unittest.main()
