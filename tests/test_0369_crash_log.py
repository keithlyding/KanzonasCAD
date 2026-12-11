"""A crash leaves a log (the owner, Dec 10 2026: the program closed on him twice with no message
and nothing to say where): each run's own log in the data folder, removed when it ends
normally; one a run left behind when it crashed is pointed to at the next start. Each run here
is a Python process of its own (a real crash, kanzonascad.crashlog as the program uses it)."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(folder, body):
    code = "import sys, faulthandler\nfrom kanzonascad import crashlog\n" \
           "crashlog.install(sys.argv[1], 'test')\n" + body
    env = dict(os.environ, PYTHONPATH=ROOT)
    return subprocess.run([sys.executable, "-c", code, folder], env=env, cwd=ROOT,
                          capture_output=True, text=True, timeout=120)


def last(folder, others=False):
    code = "import sys\nfrom kanzonascad import crashlog\n" \
           "print(crashlog.last_crash(sys.argv[1], %s))" % others
    env = dict(os.environ, PYTHONPATH=ROOT)
    out = subprocess.run([sys.executable, "-c", code, folder], env=env, cwd=ROOT,
                         capture_output=True, text=True, timeout=120)
    return out.stdout.strip()


class CrashLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def logs(self):
        return sorted(f for f in os.listdir(self.dir) if f.startswith("crash"))

    def test_a_hard_crash_is_pointed_to_next_time(self):
        got = run(self.dir, "def deep():\n    faulthandler._sigsegv()\ndeep()\n")
        self.assertNotEqual(got.returncode, 0)
        self.assertEqual(len(self.logs()), 1)
        path = last(self.dir)
        self.assertEqual(os.path.basename(path), "crash-last.log")
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        self.assertIn("KanzonasCAD test, started", text)
        self.assertIn("most recent call first", text)       # (where it was, as Python saw it)
        self.assertIn("deep", text)
        # (said once: the next start finds nothing new)
        self.assertEqual(last(self.dir), "None")

    def test_a_normal_end_leaves_nothing(self):
        got = run(self.dir, "crashlog.finish()\n")
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertEqual(self.logs(), [])
        self.assertEqual(last(self.dir), "None")

    def test_an_error_is_written_and_the_run_goes_on(self):
        body = ("import time\ncrashlog._state['said'] = time.monotonic()\n"
                "try:\n    1 / 0\nexcept ZeroDivisionError:\n"
                "    crashlog._python_error(*sys.exc_info())\n"
                "crashlog.finish()\n")
        got = run(self.dir, body)
        self.assertEqual(got.returncode, 0, got.stderr)
        (name,) = self.logs()
        with open(os.path.join(self.dir, name), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("ZeroDivisionError", text)
        self.assertIn(crashlog_ended(), text)
        # (it ended normally: not taken for a crash, and cleared)
        self.assertEqual(last(self.dir), "None")
        self.assertEqual(self.logs(), [])

    def test_not_looked_at_while_another_copy_runs(self):
        run(self.dir, "faulthandler._sigsegv()\n")
        self.assertEqual(last(self.dir, others=True), "None")
        self.assertEqual(len(self.logs()), 1)


def crashlog_ended():
    from kanzonascad import crashlog
    return crashlog.ENDED


if __name__ == "__main__":
    unittest.main()
