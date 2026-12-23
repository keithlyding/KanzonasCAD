"""Every window's library watcher shares one QFileSystemWatcher (nightly #311: on Linux each
QFileSystemWatcher holds one of the user's inotify instances, 128 to start, and past them Qt
watches nothing and says nothing), and a closed window's watcher looks no more (every one
still looking took its turn at each change, and the open window's came too late)."""
import os
import tempfile
import time
import unittest

from PySide6.QtCore import Qt

from tests.util import APP, window

from kanzonascad import library_watch as LW
from kanzonascad import model as M


def seen_within(watch, path, secs=5.0):
    """Whether watch sees path rewritten elsewhere within secs; if not, what it had (so a
    failure on a build machine says why)."""
    got, told = [], []
    watch.changed.connect(got.append)
    watch.watcher.directoryChanged.connect(told.append)
    with open(path, "w", encoding="utf-8") as f:
        f.write("{}")
    os.utime(path, ns=(2, 2))
    deadline = time.monotonic() + secs
    while not got and time.monotonic() < deadline:
        APP.processEvents()
        time.sleep(0.02)
    if got:
        return ""
    folder = os.path.dirname(path)
    return ("not seen: folder %r watched %r, mine %r, wanted %r, told %r, timer %s, "
            "a look now %r" % (folder, folder in watch.watcher.directories(), watch._mine,
                               LW._wanted.get(folder), told, watch.timer.isActive(),
                               watch.check()))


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
        self.assertEqual(seen_within(b.library_watch, a.library._path("symbol", "Shared one")), "")
        b.library.delete_block("symbol", "Shared one")

    def test_a_closed_window_looks_no_more(self):
        a, b = self.open_window(), self.open_window()
        path = a.library._path("symbol", "Closed one")
        a.library.save_block(M.BlockDef("Closed one", entities=[M.Line((0, 0), (1, 0))]))
        a.library_watch.check()
        b.library_watch.check()
        folder = os.path.dirname(path)
        wanted = LW._wanted[folder]
        a.close()
        self.wins.remove(a)
        self.assertEqual(LW._wanted[folder], wanted - 1)
        late = []
        a.library_watch.changed.connect(late.append)
        self.assertEqual(seen_within(b.library_watch, path), "")
        self.assertFalse(a.library_watch.timer.isActive())
        a.library_watch.app_state(Qt.ApplicationActive)
        self.assertFalse(a.library_watch.timer.isActive())
        self.assertEqual(late, [])
        b.library.delete_block("symbol", "Closed one")

    @unittest.skipUnless(os.path.isdir("/proc/self/fd"), "counts the process's inotify handles")
    def test_windows_add_no_system_watchers(self):
        # (counted, not used up: using up the user's 128 would starve the other test processes
        # running beside this one)
        def inotify():
            n = 0
            for fd in os.listdir("/proc/self/fd"):
                try:
                    n += "inotify" in os.readlink("/proc/self/fd/" + fd)
                except OSError:
                    continue            # (closed while listed)
            return n
        self.open_window()
        before = inotify()
        for _i in range(5):
            self.open_window()
        self.assertEqual(inotify(), before)


if __name__ == "__main__":
    unittest.main()
