"""A footprint placed as a device's (or a strip's terminal) takes what its block says first: the
project's copy of the block when there is one, as an unlinked footprint does (the battery, 0.34,
seed 9401 step 507: Block properties set on the project's copy only, a footprint placed as a
strip's terminal took the strip's catalog number and maker, because linking it read the
library's copy, which had none)."""
import unittest

from tests.test_footprint_catalog import FootprintCatalogTest, FP, PART

from kanzonascad import model as M


class LinkedProjectCopyTest(FootprintCatalogTest):
    def test_linked_reads_the_projects_copy(self):
        dev = self.device("2,2", {"CAT": PART["catalog"], "MFR": "Other maker"})
        ps = self.panel()
        lib_block = self.lib.get("footprint", FP)
        self.assertEqual(lib_block.manufacturer, "")
        self.put(ps, lib_block, "2,2")
        pc = M.project_block(self.p, FP, "footprint")
        with self.p.edit("Block properties") as ed:
            ed.block(M.BlockDef.from_dict(dict(pc.to_dict(), **PART)))
        # (the same catalog number as the device's: the maker the footprint block's own, as
        # its project copy says, not the device's)
        self.assertEqual(self.put(ps, lib_block, "4,2", dev.attrs["TAG"]),
                         {"CAT": PART["catalog"], "MFR": "Allen-Bradley", "DESC": "Breaker 10 A"})


def load_tests(loader, _tests, _pattern):
    return loader.loadTestsFromName("test_linked_reads_the_projects_copy", LinkedProjectCopyTest)


if __name__ == "__main__":
    unittest.main()
