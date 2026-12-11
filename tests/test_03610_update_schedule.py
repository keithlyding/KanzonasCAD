"""Updates standard 2.0 (the owner, Dec 10 2026; Kanzonas-Site's updates/SPEC.md): KanzonasCAD
asks GitHub for updates only the first time it is opened each day and at 8 AM if it is open
then, never retrying by itself; a check that can't reach GitHub always says so, in a notice
that doesn't block work, with Try again. When to check is Kanzonas-Site's update_schedule.py,
copied in unchanged (kanzonascad/UPDATES_SOURCE.txt records it). Fixed-offset time zones
here: Windows has no time zone database without the tzdata package."""
import hashlib
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from PySide6.QtNetwork import QNetworkReply

from tests.util import APP, window

from kanzonascad import update_schedule as us
from kanzonascad import updates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EST = timezone(timedelta(hours=-5))


def at(text, tz=EST):
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=tz).timestamp()


class CopyTest(unittest.TestCase):
    def test_the_copy_is_the_sites(self):
        rec = {}
        with open(os.path.join(ROOT, "kanzonascad", "UPDATES_SOURCE.txt"), encoding="utf-8") as f:
            for line in f:
                if ":" in line and not line.startswith("#"):
                    k, v = line.split(":", 1)
                    rec[k.strip()] = v.strip()
        self.assertEqual(rec["repo"], "https://github.com/keithlyding/Kanzonas-Site")
        self.assertRegex(rec["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(rec["path"], "updates/update_schedule.py")
        with open(os.path.join(ROOT, "kanzonascad", "update_schedule.py"), "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), rec["sha256"],
                             "update_schedule.py isn't the copy UPDATES_SOURCE.txt records")
        self.assertEqual(us.SCHEDULE_VERSION, "2.0")

    def test_kept_as_is_on_windows(self):
        with open(os.path.join(ROOT, ".gitattributes"), encoding="utf-8") as f:
            self.assertIn("kanzonascad/update_schedule.py -text", f.read().split("\n"))


class ScheduleTest(unittest.TestCase):
    def test_first_start_of_the_day_only(self):
        now = at("2026-12-10 09:00")
        self.assertTrue(us.start_check_due(now, None, EST))
        self.assertTrue(us.start_check_due(now, "2026-12-09", EST))
        self.assertFalse(us.start_check_due(now, us.today_key(now, EST), EST))

    def test_eight_am(self):
        self.assertEqual(us.next_eight(at("2026-12-10 07:30"), EST), at("2026-12-10 08:00"))
        self.assertEqual(us.next_eight(at("2026-12-10 09:00"), EST), at("2026-12-11 08:00"))
        target = at("2026-12-11 08:00")
        self.assertFalse(us.eight_due(at("2026-12-11 07:59"), target))
        self.assertTrue(us.eight_due(at("2026-12-11 11:00"), target))      # (asleep at 8)
        self.assertEqual(us.wait_ms(at("2026-12-10 09:00"), target), 3600 * 1000)


class AppTest(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        self.c = self.win._checker()
        self.win.settings.setValue("update_check", "true")
        self.win.settings.remove("update_day")

    def tearDown(self):
        self.win._close_update_notice()
        self.v.project.saved_at = len(self.v.project.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def test_asks_at_the_first_start_of_the_day_only(self):
        with mock.patch.object(self.c, "check") as check:
            self.assertTrue(self.c.check_at_start(at("2026-12-10 09:00")))
            self.assertFalse(self.c.check_at_start(at("2026-12-10 15:00")))
            self.assertTrue(self.c.check_at_start(at("2026-12-11 06:00")))
        self.assertEqual([c.kwargs for c in check.call_args_list],
                         [{"manual": False}, {"manual": False}])

    def test_turned_off_asks_nothing(self):
        self.win.settings.setValue("update_check", "false")
        with mock.patch.object(self.c, "check") as check:
            self.assertFalse(self.c.check_at_start(at("2026-12-10 09:00")))
            self.assertFalse(self.c.eight_oclock(at("2026-12-11 08:00"), at("2026-12-11 08:00")))
        check.assert_not_called()

    def test_the_timer_at_eight_and_never_else(self):
        with mock.patch.object(self.c, "check") as check:
            self.win.start_update_check()
            t = self.win._update_timer
            self.assertTrue(t.isSingleShot())
            self.assertLessEqual(t.interval(), 3600 * 1000)
            target = self.win._update_target
            self.win._update_timer_fired(target - 600)          # (an hour's look: not 8 yet)
            self.win._update_timer_fired(self.win._update_target + 1)
        calls = [c.kwargs for c in check.call_args_list]
        self.assertEqual(calls.count({"manual": False}), 2)    # (the start of the day, 8 AM)
        self.assertGreater(self.win._update_target, target)

    def test_a_check_that_cant_reach_github_says_so(self):
        self.c.handle({"message": "rate"}, manual=False)        # (not a list of releases)
        bar = self.win._update_bar
        self.assertIsNotNone(bar)
        self.assertEqual(bar.objectName(), "update_failed")
        texts = [w.text() for w in bar.children() if hasattr(w, "text")]
        self.assertIn("Couldn't check for updates: GitHub sent something unexpected.", texts)
        self.assertIn("Try again", texts)
        self.c.handle([], manual=False)                          # (it got through)
        self.assertIsNone(self.win._update_bar)

    def test_failures_in_plain_words(self):
        self.assertEqual(updates.failure_text(QNetworkReply.HostNotFoundError),
                         "Couldn't check for updates: no connection to GitHub.")
        self.assertEqual(updates.failure_text(QNetworkReply.TimeoutError),
                         "Couldn't check for updates: GitHub didn't answer.")
        self.assertIn("limit", updates.failure_text(QNetworkReply.ContentAccessDenied, True))

    def test_try_again_asks_at_once(self):
        self.c._failed("Couldn't check for updates: no connection to GitHub.", False)
        again = [w for w in self.win._update_bar.children()
                 if getattr(w, "text", lambda: "")() == "Try again"][0]
        with mock.patch.object(self.c, "check") as check:
            again.click()
        check.assert_called_once_with(True)
        self.assertIsNone(self.win._update_bar)


if __name__ == "__main__":
    unittest.main()
