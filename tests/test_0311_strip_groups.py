"""A terminal strip's tag once over a group of its terminals side by side, a number on each (the
owner, 0.31.1: "What about for terminal blocks? I'd like the group of four to only be labeled
once on the footprint", then "Tag once, numbers each"): stripgroups.py."""
import json
import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QCheckBox, QDialog

from tests.util import APP, window

from kanzonascad import model as M
from kanzonascad import stripgroups as SG

TB = "Terminal block 2.5 mm2 (#12 AWG)"


class Base(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p = self.v.project
        lib = self.win.library
        self.tb = lib.get("footprint", TB)
        self.plate = lib.get("footprint", "Terminal end plate")
        self.stop = lib.get("footprint", "End stop")
        with self.p.edit("panel") as ed:
            self.s = ed.add_sheet(self.p.make_sheet("Panel", "panel"))
            for d in (self.tb, self.plate, self.stop):
                ed.block(d)
        bb = self.tb.entities[0].bbox()
        self.w = bb[2] - bb[0]

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def terminal(self, x, term, tag="TB101", y=5.0, defn=None, **kw):
        d = self.p.blocks[(defn or self.tb).name]
        kw.setdefault("label", "tag")
        with self.p.edit("add") as ed:
            return ed.add(self.s, M.Insert(d.name, (x, y), defn=d,
                                           attrs={"TAG": tag, "TERM": str(term)},
                                           tag_h=0.08, **kw))

    def row(self, n, x=5.0, **kw):
        return [self.terminal(x + i * self.w, i + 1, **kw) for i in range(n)]

    def now(self, e):
        return self.s.entities[e.id]

    def shown(self, ents):
        """[(its tag line, the strip's tag it shows or None)] of each."""
        out = []
        for e in ents:
            e = self.now(e)
            st = e.strip_text()
            out.append((dict(e.label_texts()).get("tag").text if "tag" in e.label else None,
                        st.text if st is not None else None))
        return out


class GroupTest(Base):
    def test_tag_once_numbers_each(self):
        ts = self.row(4)
        self.assertEqual(self.shown(ts), [("1", "TB101"), ("2", None), ("3", None),
                                          ("4", None)])
        # (centered over the row, past its top edge, at the tag line's size)
        st = self.now(ts[0]).strip_text()
        a, b = self.now(ts[0]).pos, self.now(ts[3]).pos
        self.assertAlmostEqual(st.pos[0], (a[0] + b[0]) / 2.0, places=5)
        top = self.tb.entities[0].bbox()[3] + 5.0
        self.assertGreater(st.pos[1] - st.height / 2.0, top)
        self.assertEqual(st.height, dict(self.now(ts[0]).label_texts())["tag"].height)
        # drawn (a repaint draws world_entities): TB101 once
        texts = [t.text for e in ts for t in self.now(e).world_entities()
                 if isinstance(t, M.Text)]
        self.assertEqual(texts.count("TB101"), 1)
        self.assertNotIn("TB101-2", texts)

    def test_any_number_and_one_alone(self):
        self.assertEqual(self.shown(self.row(2)), [("1", "TB101"), ("2", None)])
        alone = self.terminal(20.0, 7)
        self.assertEqual(self.shown([alone]), [("TB101-7", None)])

    def test_what_breaks_a_row(self):
        a = self.row(2)
        # another strip, the next one along: its own
        b = self.terminal(5.0 + 2 * self.w, 1, tag="TB102")
        # past the gap; another row below; turned otherwise
        c = self.terminal(5.0 + 3 * self.w + 0.5, 3)
        d = self.terminal(5.0, 9, y=8.0)
        e = self.terminal(5.0 + self.w, 10, y=8.0, angle=180.0)
        self.assertEqual(self.shown(a), [("1", "TB101"), ("2", None)])
        self.assertEqual(self.shown([b, c, d, e]), [("TB102-1", None), ("TB101-3", None),
                                                    ("TB101-9", None), ("TB101-10", None)])

    def test_an_end_plate_between_keeps_the_row_an_end_stop_ends_it(self):
        bp = self.plate.entities[0].bbox()
        pw = bp[2] - bp[0]
        a = self.terminal(5.0, 1)
        with self.p.edit("plate") as ed:
            ed.add(self.s, M.Insert(self.plate.name, (5.0 + (self.w + pw) / 2.0, 5.0),
                                    defn=self.p.blocks[self.plate.name]))
        b = self.terminal(5.0 + self.w + pw, 2)
        self.assertEqual(self.shown([a, b]), [("1", "TB101"), ("2", None)])
        bs = self.stop.entities[0].bbox()
        sw = bs[2] - bs[0]
        with self.p.edit("stop") as ed:
            ed.add(self.s, M.Insert(self.stop.name, (5.0 + 1.5 * self.w + pw + sw / 2.0, 5.0),
                                    defn=self.p.blocks[self.stop.name]))
        c = self.terminal(5.0 + 2 * self.w + pw + sw, 3)
        self.assertEqual(self.shown([c]), [("TB101-3", None)])

    def test_a_tag_line_off_by_hand_stays_off(self):
        ts = self.row(4)
        with self.p.edit("off") as ed:
            ed.change(self.s, self.now(ts[1]).copy(label=""))
        self.assertEqual(self.shown(ts), [("1", "TB101"), (None, None), ("3", None),
                                          ("4", None)])
        self.assertEqual(self.now(ts[1]).label, "")
        # (the first off: the next one shown carries the strip's tag)
        with self.p.edit("off") as ed:
            ed.change(self.s, self.now(ts[0]).copy(label=""))
        self.assertEqual(self.shown(ts[1:]), [(None, None), ("3", "TB101"), ("4", None)])

    def test_moved_out_and_back_undo(self):
        ts = self.row(3)
        with self.p.edit("move") as ed:
            ed.change(self.s, self.now(ts[2]).moved(0.0, -3.0))
        self.assertEqual(self.shown(ts), [("1", "TB101"), ("2", None), ("TB101-3", None)])
        self.p.undo()
        self.assertEqual(self.shown(ts), [("1", "TB101"), ("2", None), ("3", None)])
        # moved together: nothing to change on them
        with self.p.edit("move all") as ed:
            for e in ts:
                ed.change(self.s, self.now(e).moved(2.0, 1.0))
        self.assertEqual(len(self.p.undo_stack[-1].ops), 3)
        self.assertEqual(self.shown(ts), [("1", "TB101"), ("2", None), ("3", None)])

    def test_turned_and_the_blocks_angle(self):
        ts = [self.terminal(5.0, 1 + i, y=5.0 + i * self.w, angle=90.0) for i in range(3)]
        got = self.shown(ts)
        self.assertEqual([g[0] for g in got], ["1", "2", "3"])
        st = [self.now(e).strip_text() for e in ts if self.now(e).strip_text() is not None]
        self.assertEqual(len(st), 1)
        self.assertEqual(st[0].angle, 90.0)            # (as its tag line: upward)
        # (the row runs up the sheet: the tag left of it, past its top edge turned)
        self.assertLess(st[0].pos[0], 5.0 - self.tb.entities[0].bbox()[3])
        # its block's tag line turned 90: the strip's tag too (read across here)
        with self.p.edit("block angle") as ed:
            ed.block(M.BlockDef.from_dict(dict(self.p.blocks[TB].to_dict(),
                                               label_rot={"TAG": 90.0})))
        st = [self.now(e).strip_text() for e in ts if self.now(e).strip_text() is not None]
        self.assertEqual(st[0].angle, 0.0)


class SettingTest(Base):
    def test_off_and_on(self):
        ts = self.row(3)
        with self.p.edit("off") as ed:
            ed.project_settings({SG.SETTING: False})
        self.assertEqual(self.shown(ts), [("TB101-1", None), ("TB101-2", None),
                                          ("TB101-3", None)])
        self.p.undo()
        self.assertEqual(self.shown(ts), [("1", "TB101"), ("2", None), ("3", None)])

    def test_panel_settings_tick_box(self):
        from kanzonascad import dialogs
        ts = self.row(2)

        def answer(dlg):
            b = dlg.findChild(QCheckBox, "fp_strip_tag_once")
            self.assertTrue(b.isChecked())
            b.setChecked(False)
            return QDialog.Accepted
        with mock.patch.object(dialogs.QDialog, "exec", answer):
            self.win.project_properties()
        self.assertFalse(self.p.settings[SG.SETTING])
        self.assertEqual(self.shown(ts), [("TB101-1", None), ("TB101-2", None)])

    def test_an_old_project_opens_as_it_was(self):
        ts = self.row(2)
        d = self.p.to_dict()
        d["settings"].pop(SG.SETTING)
        q = M.Project.from_dict(json.loads(json.dumps(d)))
        self.assertFalse(q.settings[SG.SETTING])
        # (its terminals as saved until something changes on their sheet)
        with q.edit("touch") as ed:
            s = q.sheet_by_id(self.s.id)
            ed.change(s, s.entities[ts[0].id].moved(0.0, 0.0))
        self.assertEqual([s.entities[e.id].label_value("tag") for e in ts],
                         ["TB101-1", "TB101-2"])
        self.assertTrue(M.Project.new().settings[SG.SETTING])


class FilesTest(Base):
    def test_save_open_and_dxf(self):
        import ezdxf
        from kanzonascad import fileio
        ts = self.row(4)
        before = self.shown(ts)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.kzcad")
            self.p.save(path, backups=0)
            q = M.Project.load(path)
            out = os.path.join(tmp, "p.dxf")
            fileio.export_dxf(self.p, self.s, out)
            doc = ezdxf.readfile(out)
        s = q.sheet_by_id(self.s.id)
        self.assertEqual([(dict(s.entities[e.id].label_texts())["tag"].text,
                           getattr(s.entities[e.id].strip_text(), "text", None)) for e in ts],
                         before)
        msp = doc.modelspace()
        self.assertEqual([t.dxf.text for t in msp.query("TEXT")].count("TB101"), 1)
        # (the tag attribute keeps the real tag; the group mark stays home)
        tags = [a.dxf.tag for i in msp.query("INSERT") for a in i.attribs]
        self.assertNotIn(SG.GROUP, tags)


if __name__ == "__main__":
    unittest.main()
