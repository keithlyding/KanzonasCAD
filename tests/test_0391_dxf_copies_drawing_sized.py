"""Symbol copies brought in with a DXF are drawing-sized, like the texts beside them (#87, the
placement paths checked after 0.38.1): their tags keep the size the program that drew them
gave, and opening a project doesn't count them among the copies whose tag isn't sized on
paper (M.unsized_tags), which it offers to size."""
import unittest

from tests.util import APP  # noqa: F401
from tests.test_import_attributes import ace_dxf

from kanzonascad import fileio
from kanzonascad import model as M


class DxfCopiesDrawingSizedTest(unittest.TestCase):
    def setUp(self):
        self.p = M.Project.new()
        self.s = self.p.sheets[0]
        fileio.import_dxf(self.p, self.s, ace_dxf())
        self.ins = next(e for e in self.s.entities.values() if isinstance(e, M.Insert))

    def test_marked_drawing_sized(self):
        self.assertTrue(self.ins.fixed)
        self.assertIs(M.own_rule(self.ins), False)

    def test_not_offered_to_size_on_opening(self):
        self.assertEqual(self.ins.defn.kind, "symbol")
        self.assertEqual(M.unsized_tags(self.p), [])
        again = M.Project.from_dict(self.p.to_dict())
        self.assertEqual(M.unsized_tags(again), [])

    def test_kept_its_size_when_the_scale_changes(self):
        before = [t.height for t in self.ins.world_entities() if isinstance(t, M.Text)]
        with self.p.edit("scale") as ed:
            ed.sheet_scale(self.s, 0.5)
        now = self.s.entities[self.ins.id]
        self.assertEqual([t.height for t in now.world_entities() if isinstance(t, M.Text)],
                         before)


if __name__ == "__main__":
    unittest.main()
