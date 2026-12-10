"""KanzonasCAD's help window is Kanzonas-Site's, its single source of truth (the owner, Dec 10
2026). The window (help/help_window.py there) is brought in unchanged with
tools/update_help.py, which records the site commit and the file's SHA-256 in
kanzonascad/HELP_SOURCE.txt. A window edited here by hand fails this test. No download: it
checks the copy."""
import importlib.util
import io
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _tool():
    spec = importlib.util.spec_from_file_location(
        "update_help", os.path.join(ROOT, "tools", "update_help.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HelpSourceTest(unittest.TestCase):
    def test_the_window_is_the_sites(self):
        tool = _tool()
        self.assertEqual(tool.check(), [])
        rec = tool.read_record()
        self.assertEqual(rec["repo"], "https://github.com/keithlyding/Kanzonas-Site")
        self.assertRegex(rec["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(rec["path"], "help/help_window.py")

    def test_a_window_edited_here_is_caught(self):
        tool = _tool()
        with open(tool.WINDOW, "rb") as f:
            data = f.read().replace(b"150%", b"140%")
        real_open = open

        def fake_open(path, mode="r", *a, **k):
            if path == tool.WINDOW and "b" in mode:
                return io.BytesIO(data)
            return real_open(path, mode, *a, **k)
        tool.open = fake_open           # (the module's own open: nothing on disk changes)
        found = tool.check()
        self.assertTrue(any("Kanzonas-Site" in p for p in found), found)

    def test_a_file_that_isnt_the_window_is_refused(self):
        tool = _tool()
        with open(tool.WINDOW, "rb") as f:
            self.assertEqual(tool.usable(f.read()), [])
        self.assertTrue(tool.usable(b"def f(:\n"))
        self.assertTrue(tool.usable(b"class ManualDialog:\n    pass\n"))   # (no version)

    def test_kept_as_is_on_windows(self):
        with open(os.path.join(ROOT, ".gitattributes"), encoding="utf-8") as f:
            self.assertIn("kanzonascad/help_window.py -text", f.read().split("\n"))


if __name__ == "__main__":
    unittest.main()
