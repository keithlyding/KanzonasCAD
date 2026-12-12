"""tools/run_tests.py hands out groups of about the same size: up to 0.37.1 each group was a run
of neighbours by file size, so the first held the 28 biggest test files and took as long as all
the others together (4,732 of the Windows build's 4,739 s), three processes waiting."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "tools"))
import run_tests  # noqa: E402


class GroupsTest(unittest.TestCase):
    def test_every_file_once_in_groups_of_about_one_size(self):
        mods = run_tests.test_modules()
        size = dict(mods)
        got = run_tests.groups(mods, 4)
        names = [n for g in got for n in g]
        self.assertEqual(sorted(names), sorted(size))
        totals = [sum(size[n] for n in g) for g in got]
        mean = sum(totals) / len(totals)
        self.assertLess(max(totals), 1.25 * mean + max(size.values()),
                        "a group holds %d bytes of tests, the mean %d" % (max(totals), mean))
        # (the biggest come first, so the longest group doesn't start last)
        self.assertEqual(totals, sorted(totals, reverse=True))

    def test_a_few_files(self):
        got = run_tests.groups([("a", 9), ("b", 5), ("c", 4), ("d", 1)], 1)
        self.assertEqual(sorted(n for g in got for n in g), ["a", "b", "c", "d"])
        self.assertEqual(got[0], ["a"])


if __name__ == "__main__":
    unittest.main()
