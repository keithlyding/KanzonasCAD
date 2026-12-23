"""A library shared through OneDrive or SharePoint (the owner, Dec 21 2026): a block or part
changed elsewhere while KanzonasCAD is open shows in the Library panel without a restart, and
the projects open that use it say so; opening a project names its blocks the library has
differently. KanzonasCAD's own saves to the library aren't reported back to it."""
import json
import os
import shutil
import tempfile
import time
import unittest

from tests.util import APP, window

from kanzonascad import library as L
from kanzonascad import library_watch as LW
from kanzonascad import model as M

NAME = "Mine 2-pin"


def a_block(desc="first"):
    return M.BlockDef(NAME, description=desc, entities=[M.Line((0, 0), (1, 0))])


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.lib = L.Library(self.dir)
        self.lib.ensure()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def look(self):
        return LW.snapshot(LW.library_dirs(self.lib))

    def test_own_save_is_not_news(self):
        before = self.look()
        self.lib.save_block(a_block())
        self.assertEqual(LW.changed_files(before, self.look()), set())

    def test_own_delete_is_not_news(self):
        self.lib.save_block(a_block())
        before = self.look()
        self.lib.delete_block("symbol", NAME)
        self.assertEqual(LW.changed_files(before, self.look()), set())

    def test_written_elsewhere_is_news(self):
        self.lib.save_block(a_block())
        before = self.look()
        path = self.lib._path("symbol", NAME)
        # (a sync app putting in someone else's copy: written without this program)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(a_block("changed elsewhere").to_dict(), f, indent=1)
        os.utime(path, ns=(1, 1))
        self.assertEqual(LW.changed_files(before, self.look()), {LW.file_key(path)})

    def test_part_added_elsewhere_is_news(self):
        before = self.look()
        os.makedirs(self.lib._parts_dir(), exist_ok=True)
        path = self.lib._part_file("p1")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(L.Part(id="p1", manufacturer="ACME", catalog="X1").to_dict(), f)
        self.assertEqual(LW.changed_files(before, self.look()), {LW.file_key(path)})

    def test_half_written_files_ignored(self):
        before = self.look()
        with open(self.lib._path("symbol", NAME) + ".tmp", "w") as f:
            f.write("{")
        self.assertEqual(LW.changed_files(before, self.look()), set())


class WindowTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.lib = self.win.library
        self.lib.save_block(a_block())
        self.win.library_watch.check()          # (the test's own save: the starting point)
        self.p = self.v.project
        s = self.v.sheet()
        with self.p.edit("place") as ed:
            ed.block(self.lib.get("symbol", NAME))
            ed.add(s, M.Insert(NAME, (2.0, 8.0), defn=self.p.blocks[NAME],
                               attrs={"TAG": "X1"}))
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        if self.lib.has_own("symbol", NAME):
            self.lib.delete_block("symbol", NAME)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def change_elsewhere(self, desc):
        path = self.lib._path("symbol", NAME)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(a_block(desc).to_dict(), f, indent=1)
        os.utime(path, ns=(2, 2))
        return path

    def test_change_elsewhere_named_for_the_open_project(self):
        self.change_elsewhere("changed elsewhere")
        got = self.win.library_watch.check()
        self.assertEqual(len(got), 1)
        said = self.win.library_changed(got)
        self.assertEqual(said, {self.win.doc().name(): [NAME]})
        msg = self.win.statusBar().currentMessage()
        self.assertIn("The library changed: " + NAME, msg)
        self.assertIn("Update blocks from library...", msg)
        # (the project keeps its own copy until asked)
        self.assertEqual(self.p.blocks[NAME].description, "first")

    def test_change_reaches_the_panel(self):
        self.change_elsewhere("changed elsewhere")
        self.win.library_changed(self.win.library_watch.check())
        self.assertEqual(self.lib.get("symbol", NAME).description, "changed elsewhere")

    def test_signal_carries_the_change(self):
        seen = []
        self.win.library_watch.changed.connect(seen.append)
        path = self.change_elsewhere("changed elsewhere")
        self.win.library_watch.check()
        self.assertEqual(seen, [{LW.file_key(path)}])

    def test_folder_watched_without_being_asked(self):
        # (the watcher itself sees the folder change: nobody calls check)
        seen, told = [], []
        watch = self.win.library_watch
        watch.changed.connect(seen.append)
        watch.watcher.directoryChanged.connect(told.append)
        path = self.change_elsewhere("changed elsewhere")
        deadline = time.monotonic() + 5
        while not seen and time.monotonic() < deadline:
            APP.processEvents()
            time.sleep(0.02)
        if not seen:
            # (nightly #311, seen twice on GitHub's Linux machines and never here: what the
            # watcher had, so the next failure says why)
            folder = os.path.dirname(path)
            fds = os.listdir("/proc/self/fd") if os.path.isdir("/proc/self/fd") else []
            handles = sum("inotify" in (os.path.realpath("/proc/self/fd/" + f) or "")
                          for f in fds)
            self.fail("no change seen: folder %r watched %r, mine %r, told %r, timer %s, "
                      "inotify handles %d, a look now %r" % (
                          folder, folder in watch.watcher.directories(), watch._mine, told,
                          watch.timer.isActive(), handles, watch.check()))
        self.assertEqual(seen, [{LW.file_key(path)}])

    def test_own_edit_not_announced(self):
        self.lib.save_block(a_block("changed here"))
        self.assertEqual(self.win.library_watch.check(), set())

    def test_change_to_a_block_not_used_is_not_named(self):
        other = a_block()
        other.name = "Not placed"
        path = self.lib._path("symbol", "Not placed")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(other.to_dict(), f, indent=1)
        try:
            got = self.win.library_watch.check()
            self.assertEqual(got, {LW.file_key(path)})
            self.assertEqual(self.win.library_changed(got), {})
        finally:
            self.lib.delete_block("symbol", "Not placed")

    def test_open_names_blocks_that_differ(self):
        path = os.path.join(self.tmp, "Plant.kzcad")
        self.p.save(path)
        self.win.doc().project.saved_at = len(self.p.undo_stack)
        self.lib.save_block(a_block("newer"))
        self.win.close()
        self.win, self.v = window()
        d = self.win.open_path(path)
        self.assertIsNotNone(d)
        msg = self.win.statusBar().currentMessage()
        self.assertIn("1 block in Plant differs from the library's: " + NAME, msg)
        self.assertEqual(self.win.say_library_differs(d), 1)
        self.p = d.project

    def test_open_says_nothing_when_the_same(self):
        path = os.path.join(self.tmp, "Plant.kzcad")
        self.p.save(path)
        self.win.doc().project.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.win, self.v = window()
        d = self.win.open_path(path)
        self.assertEqual(self.win.say_library_differs(d), 0)
        self.p = d.project


if __name__ == "__main__":
    unittest.main()
