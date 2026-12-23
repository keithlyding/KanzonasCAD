"""Every window's library watcher shares one QFileSystemWatcher (nightly #311: on Linux each
QFileSystemWatcher holds one of the user's inotify instances, 128 to start, and past them Qt
watches nothing and says nothing; a test process that had opened many windows, beside three
others, saw no change to its library)."""
import gc
import os
import shutil
import sys
import tempfile
import time
import unittest

from PySide6.QtCore import QFileSystemWatcher

from tests.util import APP, window

from kanzonascad import library as L
from kanzonascad import library_watch as LW
from kanzonascad import model as M


def seen_within(watch, path, secs=5.0):
    got = []
    watch.changed.connect(got.append)
    with open(path, "w", encoding="utf-8") as f:
        f.write("{}")
    os.utime(path, ns=(2, 2))
    deadline = time.monotonic() + secs
    while not got and time.monotonic() < deadline:
        APP.processEvents()
        time.sleep(0.02)
    return got


class SharedWatcherTest(unittest.TestCase):
    def setUp(self):
        self.wins = []

    def tearDown(self):
        for w in self.wins:
            w.close()

    def open_window(self):
        win, _v = window()
        self.wins.append(win)
        return win

    def test_one_watcher_for_every_window(self):
        a, b = self.open_window(), self.open_window()
        self.assertIs(a.library_watch.watcher, b.library_watch.watcher)

    def test_a_window_closed_leaves_the_others_watching(self):
        a, b = self.open_window(), self.open_window()
        a.library.save_block(M.BlockDef("Shared one", entities=[M.Line((0, 0), (1, 0))]))
        a.library_watch.check()
        b.library_watch.check()
        folder = os.path.dirname(a.library._path("symbol", "Shared one"))
        a.close()
        a.library_watch.deleteLater()
        self.wins.remove(a)
        APP.processEvents()
        self.assertIn(folder, LW.shared().directories())
        self.assertTrue(seen_within(b.library_watch, a.library._path("symbol", "Shared one")))
        b.library.delete_block("symbol", "Shared one")

    @unittest.skipUnless(sys.platform.startswith("linux"), "inotify instances are Linux's")
    def test_watching_after_the_systems_watchers_run_out(self):
        # (the watchers alone, with no window: a window coming to the front looks again,
        # which would hide a folder not watched)
        roots = [tempfile.mkdtemp() for _i in range(2)]
        libs = [L.Library(r) for r in roots]
        for lib in libs:
            lib.ensure()
        first = LW.LibraryWatcher(libs[0])   # (the program's first watcher)
        dirs, used = [], []
        try:
            for _i in range(200):           # (more than the 128 a user has to start)
                d = tempfile.mkdtemp()
                dirs.append(d)
                used.append(QFileSystemWatcher([d]))
            # (a block there already, rewritten elsewhere: the folder's own time stays, so
            # only a real watch sees it, not Qt's fallback polling)
            path = libs[1]._path("symbol", "Late one")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{ }")
            late = LW.LibraryWatcher(libs[1])
            self.assertTrue(seen_within(late, path))
        finally:
            for w in used:
                w.deleteLater()
            del used[:]
            APP.processEvents()
            gc.collect()
            for d in dirs + roots:
                shutil.rmtree(d, ignore_errors=True)
            self.assertIsNotNone(first)


if __name__ == "__main__":
    unittest.main()
