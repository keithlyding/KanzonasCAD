"""The owner's Dec 2 2026 notes: a footprint named TB_Medium got no terminal number (a
footprint was a terminal only when its name or category said Terminal); its Terminal number
wasn't in the Properties panel; and a number stepped by the arrows there should take effect at
once, not on Tab or Enter."""
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from kanzonascad import model as M
from kanzonascad import panelwiring
from tests.test_025_properties_panel import Base


def renamed(defn, name, **changes):
    d = defn.to_dict()
    d["name"] = name
    d.update(changes)
    return M.BlockDef.from_dict(d)


class TerminalFootprintTest(Base):
    def test_a_tb_footprint_of_any_name_is_a_terminal(self):
        plain = renamed(self.fpdef, "TB_Medium", prefix="")
        self.assertFalse(panelwiring.terminal_block(plain))
        by_prefix = renamed(self.fpdef, "TB_Medium", prefix="TB")
        self.assertTrue(panelwiring.terminal_block(by_prefix))
        by_term = renamed(self.fpdef, "Medium", prefix="")
        by_term.attr_texts.append({"attr": "TERM", "pos": (0.0, 0.0), "height": 0.08})
        self.assertTrue(panelwiring.terminal_block(by_term))

    def test_its_number_in_the_properties_panel(self):
        d = renamed(self.fpdef, "TB_Medium", prefix="TB")
        with self.p.edit("block") as ed:
            ed.block(d)
        fp = self.add(d, (3, 3))
        self.win.properties()
        self.select(fp)
        self.type("attr_TERM", "7")
        self.assertEqual(self.s.entities[fp.id].attrs.get("TERM"), "7")


class ArrowsTest(Base):
    def test_an_arrow_takes_effect_at_once(self):
        t, = self.put(M.Text((2, 3), "Hi", 0.125))
        self.win.properties()
        self.select(t)
        box = self.w("height")
        box.setFocus()
        n = len(self.p.undo_stack)
        QTest.keyClick(box, Qt.Key_Up)                 # no Enter, no Tab
        self.settle()
        h = self.s.entities[t.id].height
        self.assertAlmostEqual(h, 0.125 + box.singleStep())
        self.assertEqual(len(self.p.undo_stack), n + 1)
        box.stepBy(1)                                   # the box's own arrow button
        self.settle()
        self.assertAlmostEqual(self.s.entities[t.id].height, h + box.singleStep())
        # typing still waits for Enter (or leaving the box)
        box.lineEdit().selectAll()
        QTest.keyClicks(box.lineEdit(), "0.5")
        self.settle()
        self.assertNotEqual(self.s.entities[t.id].height, 0.5)
        QTest.keyClick(box, Qt.Key_Return)
        self.settle()
        self.assertEqual(self.s.entities[t.id].height, 0.5)


if __name__ == "__main__":
    unittest.main()
