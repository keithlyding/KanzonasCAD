"""A footprint placed before its device was drawn becomes the device's footprint once a device
has its tag (the owner, Dec 10 2026: fuse blocks FU908 to FU911 placed before their fuses
stayed footprints of their own, without the fuses' 4A, and unticking Rating left them with
none; asked to link them automatically, opened projects included: "Yes absolutely")."""
import os
import tempfile
import unittest

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import tags


class FootprintLinkedLaterTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()
        lib = self.win.library
        self.fuse = lib.get("symbol", "Fuse")
        self.strip = lib.get("symbol", "Terminal strip")
        self.fpdef = lib.get("footprint", "Breaker 1-pole (DIN)")
        self.panel = self.p.make_sheet("Panel")
        self.panel.kind = "panel"
        with self.p.edit("setup") as ed:
            for d in (self.fuse, self.strip, self.fpdef):
                ed.block(d)
            ed.add_sheet(self.panel)

    def tearDown(self):
        for i in range(self.win.tabs.count()):
            d = self.win.tabs.widget(i)
            d.project.saved_at = len(d.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def footprint(self, tag, at=(5, 5)):
        with self.p.edit("footprint") as ed:
            return ed.add(self.panel, M.Insert(self.fpdef.name, at,
                                               defn=self.p.blocks[self.fpdef.name],
                                               attrs={"TAG": tag}))

    def device(self, defn, tag, at=(3, 3), **attrs):
        with self.p.edit("device") as ed:
            return ed.add(self.s, M.Insert(defn.name, at, defn=self.p.blocks[defn.name],
                                           attrs=dict(attrs, TAG=tag, DEV=tag.lower() + "id",
                                                      TAG_LOCK="1")))

    def now(self, e):
        return self.panel.entities[e.id].attrs

    def test_linked_when_its_device_is_drawn(self):
        fp = self.footprint("FU908")
        self.assertNotIn("PARENT", self.now(fp))
        fuse = self.device(self.fuse, "FU908", RATING="4A")
        got = self.now(fp)
        self.assertEqual(got.get("PARENT"), fuse.attrs["DEV"])
        self.assertEqual(got.get("RATING"), "4A")
        # (one step with the fuse: Undo takes both back)
        self.p.undo()
        self.assertNotIn("PARENT", self.now(fp))
        self.assertNotIn("RATING", self.now(fp))

    def test_linked_when_a_device_takes_its_tag(self):
        fp = self.footprint("FU909")
        fuse = self.device(self.fuse, "FU1", RATING="4A")
        self.assertNotIn("PARENT", self.now(fp))
        with self.p.edit("retag") as ed:
            cur = self.s.entities[fuse.id]
            ed.change(self.s, cur.copy(attrs=dict(cur.attrs, TAG="FU909")))
        self.assertEqual(self.now(fp).get("PARENT"), fuse.attrs["DEV"])

    def test_left_alone_when_it_cant_tell(self):
        # (two footprints of the tag: neither; a device with a footprint already: not a second)
        a = self.footprint("FU910", (5, 5))
        b = self.footprint("FU910", (8, 5))
        self.device(self.fuse, "FU910")
        self.assertNotIn("PARENT", self.now(a))
        self.assertNotIn("PARENT", self.now(b))
        fuse = self.device(self.fuse, "FU911", (3, 6))
        with self.p.edit("linked") as ed:
            first = ed.add(self.panel, M.Insert(
                self.fpdef.name, (11, 5), defn=self.p.blocks[self.fpdef.name],
                attrs=tags.link_footprint({}, fuse)))
        c = self.footprint("FU911", (14, 5))
        self.assertEqual(self.now(first).get("PARENT"), fuse.attrs["DEV"])
        self.assertNotIn("PARENT", self.now(c))

    def test_an_opened_project_linked_once_and_said(self):
        fp = self.footprint("FU908")
        # (as a project saved before 0.36.9 has it: the fuse drawn, its footprint not linked)
        from unittest import mock
        with mock.patch.object(tags, "link_orphans", lambda *a, **k: []):
            self.device(self.fuse, "FU908", RATING="4A")
        self.assertNotIn("PARENT", self.now(fp))
        path = os.path.join(tempfile.mkdtemp(), "linked later.kzcad")
        self.p.save(path)
        other = path.replace("linked later", "opened")
        import shutil
        shutil.copy(path, other)            # (open_path would show this tab again)
        d = self.win.open_path(other)
        got = [e for s in d.project.sheets for e in s.inserts()
               if e.defn is not None and e.defn.kind == "footprint"][0]
        self.assertEqual(got.attrs.get("PARENT"), "fu908id")  # (DEV as device() gives it)
        self.assertEqual(got.attrs.get("RATING"), "4A")
        self.assertIn("Linked 1 footprint to the device with its tag: FU908",
                      self.win.statusBar().currentMessage())
        self.assertEqual(d.project.undo_stack[-1].name, "Link footprints to their devices")


if __name__ == "__main__":
    unittest.main()
