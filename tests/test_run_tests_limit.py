"""tools/run_tests.py stops a group of test files that runs past its time limit and names the
test it was in (the owner, Dec 14 2026: a build's quick battery waited two hours on a window
no step answered)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "tools"))
import run_tests  # noqa: E402

SLEEPY = '''import time
import unittest


class T(unittest.TestCase):
    def test_quick(self):
        pass

    def test_waits(self):
        time.sleep(120)
'''


class LimitTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        with open(os.path.join(self.dir, "test_sleepy.py"), "w") as f:
            f.write(SLEEPY)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_a_group_past_its_limit_stopped_and_named(self):
        code, ran, secs, text, hung = run_tests.run_group(["test_sleepy"], 8, cwd=self.dir)
        self.assertNotEqual(code, 0)
        self.assertLess(secs, 60)
        self.assertEqual(hung, "test_waits (test_sleepy.T.test_waits)")
        self.assertIn("STOPPED after 8 s, in test_waits", text)
        self.assertIn("test_quick (test_sleepy.T.test_quick) ... ok", text)

    def test_a_group_in_time_as_before(self):
        with open(os.path.join(self.dir, "test_sleepy.py"), "w") as f:
            f.write(SLEEPY.replace("time.sleep(120)", "pass"))
        code, ran, _secs, _text, hung = run_tests.run_group(["test_sleepy"], 60, cwd=self.dir)
        self.assertEqual((code, ran, hung), (0, 2, None))


if __name__ == "__main__":
    unittest.main()
