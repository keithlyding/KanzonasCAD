"""Nightly #279 (seed 202612143, step 1786): the battery's check of a leader's width grip
measured a bold note as plain text, so it expected the wrong width. Its measure
(battery_checks.leader_note_edge) must give where the leader's own width grip measures from,
in every style."""
import unittest

from kanzonascad import model as M
from tests import battery_checks as BC


class LeaderNoteEdge(unittest.TestCase):
    def test_edge_matches_width_grip_in_every_style(self):
        for style in ("", "b", "i"):
            for pts in ([(0, 0), (2, 1)], [(5, 0), (2, 1)]):
                ld = M.Leader(pts, text="MOTOR DISCONNECT\nIN FIELD", height=0.25,
                              style=style)
                near = BC.leader_note_edge(ld)
                i = len(ld.grips()) - 1
                got = ld.with_grip(i, (near + ld.side() * 1.7, pts[-1][1]))
                self.assertAlmostEqual(got.width, 1.7, places=9, msg=(style, pts))


if __name__ == "__main__":
    unittest.main()
