"""A block's joined line drawn at a spot of its own, the attributes it is made of not drawn
again, and the slips that hid it (the owner's PLC, Dec 15 2026: its two IP addresses each
drawn as a network part right of a point and a host part left of it, so the two lines weren't
centered with each other; "IP={IPNET}.{IPHOST}" added as an attribute's name; networks typed
with their dot)."""
import unittest
from unittest import mock

from PySide6.QtWidgets import QDialog, QLineEdit

from tests.util import APP, window

from kanzonascad import block_editor as BE
from kanzonascad import library_panel, props_panel
from kanzonascad import model as M

NAME = "Test PLC with two ports"


def plc(spots=True):
    """A symbol with two ports' IP parts, as the owner's PLC had them, and (spots) each port's
    joined line at a centered spot of its own where its parts were."""
    attrs = [{"attr": "IPNET1", "pos": (-0.8, 0.6), "height": 0.13, "align": "right",
              "valign": "middle"},
             {"attr": "IPHOST1", "pos": (-0.8, 0.6), "height": 0.13, "align": "left",
              "valign": "middle"},
             {"attr": "IPNET2", "pos": (-0.8, 0.3), "height": 0.13, "align": "right",
              "valign": "middle"},
             {"attr": "IPHOST2", "pos": (-0.8, 0.3), "height": 0.13, "align": "left",
              "valign": "middle"}]
    if spots:
        attrs += [{"attr": "IP1", "pos": (-0.8, 0.6), "height": 0.13, "align": "center",
                   "valign": "middle"},
                  {"attr": "IP2", "pos": (-0.8, 0.3), "height": 0.13, "align": "center",
                   "valign": "middle"}]
    return M.BlockDef(NAME, "symbol", [M.Polyline([(-1, 0), (1, 0), (1, 1), (-1, 1)], True)],
                      pins=[{"name": "1", "pos": (-1.0, 0.5)}], tag_pos=(0.0, 1.2),
                      prefix="PLC", role="device", attr_texts=attrs,
                      label_joins={"IP1": "{IPNET1}.{IPHOST1}", "IP2": "{IPNET2}.{IPHOST2}"})


VALUES = {"TAG": "PLC1401", "IPNET1": "172.20.4.", "IPHOST1": "108", "IPNET2": "192.168.1.",
          "IPHOST2": "10"}


class JoinedLineSpots(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.p, self.s = self.v.project, self.v.sheet()

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def place(self, defn, attrs=VALUES, **kw):
        with self.p.edit("block") as ed:
            ed.block(defn)
            got = ed.add(self.s, M.Insert(defn.name, (5.0, 5.0), defn=self.p.blocks[defn.name],
                                          attrs=dict(attrs), tag_h=0.1, **kw))
        return self.s.entities[got.id]

    def test_a_joined_line_at_its_spot_centered_its_parts_not_drawn(self):
        e = self.place(plc())
        got = {n: (q, a.get("align", "center")) for n, q, _ang, a in e.attr_spots()}
        self.assertEqual(sorted(got), ["IP1", "IP2"])
        self.assertEqual(got["IP1"][1], "center")
        self.assertAlmostEqual(got["IP1"][0][0], got["IP2"][0][0])  # (centered on each other)
        texts = {t.text for t in e.world_entities() if isinstance(t, M.Text)}
        self.assertTrue({"172.20.4.108", "192.168.1.10"} <= texts, texts)
        self.assertFalse({"172.20.4.", "108", "192.168.1.", "10"} & texts, texts)
        # (hidden on this copy: its parts are drawn at their own spots again)
        with self.p.edit("hide") as ed:
            ed.change(self.s, e.copy(hidden=["IP1"]))
        e = self.s.entities[e.id]
        self.assertEqual(sorted(n for n, *_x in e.attr_spots()), ["IP2", "IPHOST1", "IPNET1"])

    def test_no_values_no_line_and_its_parts_not_hidden_by_it(self):
        e = self.place(plc(), {"TAG": "PLC1", "IPNET1": "", "IPHOST1": ""})
        self.assertEqual([n for n, *_x in e.attr_spots()], [])

    def test_a_symbols_joined_line_under_its_tag_hides_its_parts(self):
        e = self.place(plc(spots=False), label="IP1")
        names = [n for n, *_x in e.attr_spots()]
        self.assertIn("IP1", names)
        self.assertNotIn("IPNET1", names)
        self.assertNotIn("IPHOST1", names)
        self.assertIn("IPNET2", names)                  # (IP2 isn't shown: its parts are)

    def test_its_windows_show_its_value_and_offer_no_box_to_type_it(self):
        e = self.place(plc())
        seen = {}

        def look(dlg):
            seen["boxes"] = {b.objectName() for b in dlg.findChildren(QLineEdit)}
            seen["show"] = {c.objectName(): c.text() for c in dlg.findChildren(
                library_panel.QCheckBox) if c.objectName().startswith("show_")}
            return QDialog.Rejected
        with mock.patch.object(QDialog, "exec", look):
            library_panel.attributes_dialog(self.win, self.win.library, e, self.p, self.s, {})
        self.assertIn("attr_IPNET1", seen["boxes"])
        self.assertNotIn("attr_IP1", seen["boxes"])
        self.assertIn("172.20.4.108", seen["show"]["show_IP1"])
        self.v.set_selection({e.id})
        keys = [f.key for _t, fs in props_panel.fields_for(self.win, self.p, self.s, [e])
                for f, _v, _x in fs]
        self.assertIn("attr_IPNET1", keys)
        self.assertNotIn("attr_IP1", keys)

    def test_a_value_ending_in_the_separator_isnt_doubled(self):
        self.assertEqual(M.join_value("{IPNET}.{IPHOST}", {"IPNET": "192.168.1.",
                                                           "IPHOST": "21"}), "192.168.1.21")
        self.assertEqual(M.join_value("{IPNET}.{IPHOST}", {"IPNET": "192.168.1",
                                                           "IPHOST": "21"}), "192.168.1.21")
        self.assertEqual(M.join_value("{IPNET}{IPHOST}", {"IPNET": "192.168.1.",
                                                          "IPHOST": "21"}), "192.168.1.21")
        self.assertEqual(M.join_value("{IPNET}.{IPHOST}", {"IPNET": "192.168.1."}),
                         "192.168.1.?")
        self.assertEqual(M.join_value("{A}-{B}", {"A": "X-", "B": "1"}), "X-1")

    def test_add_attribute_refuses_a_joined_line_as_a_name(self):
        sess = mock.Mock()
        with mock.patch.object(BE, "attr_names", return_value=[]):
            why = BE.attr_problem(self.p, sess, "IP={IPNET}.{IPHOST}")
            self.assertIn("Joined lines", why)
            self.assertIn("Properties...", why)
            self.assertIn("letters, digits", BE.attr_problem(self.p, sess, "IP.ADDR"))
            self.assertIsNone(BE.attr_problem(self.p, sess, "IPNET"))
            self.assertIsNone(BE.attr_problem(self.p, sess, "IP1"))


if __name__ == "__main__":
    unittest.main()
