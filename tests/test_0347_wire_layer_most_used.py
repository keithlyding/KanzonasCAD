"""A sheet starts on the wire layer most of its wires are on, in new projects and in those
saved before on the sheet's default (the owner, Dec 7 2026: "my default wire layer still is not
showing as the most commonly used wire layer on the sheet"; asked: most used, always)."""
import unittest

from kanzonascad import model as M
from kanzonascad import wirelayers


def saved_before(start):
    """A project as 0.34.6 and before saved it: no wire_layer_most_since, wire_layer_start as
    given (None: not saved at all, before 0.32)."""
    d = M.Project().to_dict()
    d["settings"].pop("wire_layer_most_since")
    if start is None:
        d["settings"].pop("wire_layer_start")
    else:
        d["settings"]["wire_layer_start"] = start
    return d


class WireLayerMostUsedTest(unittest.TestCase):
    def test_new_project(self):
        p = M.Project()
        self.assertEqual(p.settings["wire_layer_start"], "most")
        self.assertEqual(wirelayers.start_mode(p), "most")
        self.assertEqual(next(iter(wirelayers.START)), "most")

    def test_saved_before_on_the_default_switches(self):
        for start in ("default", None):
            p = M.Project.from_dict(saved_before(start))
            self.assertEqual(wirelayers.start_mode(p), "most", start)
            self.assertTrue(p.settings["wire_layer_most_since"])

    def test_saved_before_on_another_keeps_it(self):
        for start in ("stay", "most"):
            p = M.Project.from_dict(saved_before(start))
            self.assertEqual(wirelayers.start_mode(p), start)

    def test_default_picked_after_stays(self):
        p = M.Project.from_dict(saved_before("default"))
        with p.edit("start") as ed:
            ed.project_settings({"wire_layer_start": "default"})
        q = M.Project.from_dict(p.to_dict())
        self.assertEqual(wirelayers.start_mode(q), "default")


if __name__ == "__main__":
    unittest.main()
