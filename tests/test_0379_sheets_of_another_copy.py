"""The same project opened again, or recovered after a crash, never gets the last copy's sheets
from a cache (the owner's crash log, Dec 13 2026: after Recover, "Footprint ...: no device"
named a sheet of the copy before, its page number failed, "<Sheet> is not in list", then Check
project failed the same way at every refresh). The caches of duplicates, lost footprints, holes
and numbers were keyed by each sheet's id and version, which a copy of the same file has too."""
import os
import tempfile
import unittest

from tests.util import APP

from kanzonascad import checks
from kanzonascad import dupes
from kanzonascad import missing_fp as MF
from kanzonascad import model as M
from kanzonascad.library import Library


class SheetsOfAnotherCopy(unittest.TestCase):
    def test_a_project_opened_again_reads_its_own_sheets(self):
        self.assertTrue(APP)
        lib = Library()
        fpdef = lib.get("footprint", "Breaker 1-pole (DIN)")
        p = M.Project()
        with p.edit("blocks") as ed:
            ed.block(fpdef)
            panel = ed.add_sheet(p.make_sheet("Panel", "panel"))
            ed.add(panel, M.Insert(fpdef.name, (5, 5), defn=p.blocks[fpdef.name],
                                   attrs={"TAG": "CR9"}))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "p.kzcad")
            p.save(path, backups=0)
            first = M.Project.load(path)
            again = M.Project.load(path)
        for proj in (first, again):
            lost = dupes.lost_footprints(proj)
            self.assertEqual([t for _s, _e, t, _w in lost], ["CR9"])
            self.assertTrue(all(s in proj.sheets for s, _e, _t, _w in lost))
            self.assertIn("Footprint CR9: no device CR9", dupes.describe_lost(proj, lost))
            for x in checks.run(proj):
                checks.where(proj, x.sheet, x.box)
            self.assertEqual(len(MF.marks(proj, next(s for s in proj.sheets
                                                     if s.kind == "panel"))), 1)


if __name__ == "__main__":
    unittest.main()
