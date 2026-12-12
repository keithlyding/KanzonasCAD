"""Layers are listed alphabetically everywhere (the owner, Dec 12 2026), while the project
keeps the order they were made in."""
import unittest

from kanzonascad import model as M
from kanzonascad import wirelayers
from tests.util import APP, window  # noqa: F401  (APP: the Qt application)


def _layers(project, names):
    with project.edit("layers") as ed:
        for n in names:
            ed.layer(n, None, M.Layer(n).to_dict())


class LayerOrderTest(unittest.TestCase):
    def test_names_sorted_alphabetically_by_number_value(self):
        win, v = window()
        p = v.project
        made = ["zeta", "WIRE 10", "Alpha", "WIRE 2", "beta"]
        _layers(p, made)
        got = wirelayers.names(p)
        mine = [n for n in got if n in made]
        self.assertEqual(mine, ["Alpha", "beta", "WIRE 2", "WIRE 10", "zeta"])
        # (the project's own order stays as made)
        kept = [n for n in p.layers if n in made]
        self.assertEqual(kept, made)

    def test_the_layer_box_lists_them_sorted(self):
        win, v = window()
        p = v.project
        _layers(p, ["zeta", "Alpha", "WIRE 10", "WIRE 2"])
        win._fill_layers()
        box = win.layer_boxes[0]
        shown = [box.itemText(i) for i in range(box.count())]
        self.assertEqual(shown, wirelayers.names(p))
        self.assertLess(shown.index("WIRE 2"), shown.index("WIRE 10"))
        self.assertLess(shown.index("Alpha"), shown.index("zeta"))


if __name__ == "__main__":
    unittest.main()
