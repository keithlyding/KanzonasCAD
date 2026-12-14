"""Check for updates when GitHub refuses (its limit for a network reached: 403 with
X-RateLimit-Remaining 0, or 429) says so in plain words. With PySide6 6.12.1 the header was
asked for as bytes, which it no longer takes: the check raised instead of telling (the build's
"every menu command", Dec 13 2026, an automatic check answered by GitHub's limit)."""
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from tests.util import APP, window

from kanzonascad import updates


class Refused(BaseHTTPRequestHandler):
    status = 403

    def do_GET(self):
        self.send_response(self.status)
        self.send_header("X-RateLimit-Remaining", "0")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *_a):
        return          # (nothing printed on the test's output)


class UpdateLimitedTest(unittest.TestCase):
    def ask(self, status):
        Refused.status = status
        srv = HTTPServer(("127.0.0.1", 0), Refused)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        w, v = window()
        try:
            c = w._checker()
            got = []
            c.result.disconnect()
            c.result.connect(got.append)
            url = "http://127.0.0.1:%d/releases" % srv.server_address[1]
            with mock.patch.object(updates, "API", url):
                c.check(manual=True)
                end = time.time() + 10
                while not got and time.time() < end:
                    APP.processEvents()
                    time.sleep(0.01)
            return got
        finally:
            srv.shutdown()
            srv.server_close()
            v.project.saved_at = len(v.project.undo_stack)
            w.close()

    def test_github_s_limit_is_told(self):
        for status in (403, 429):
            got = self.ask(status)
            self.assertEqual(got, [updates.failure_text(None, True)], status)


if __name__ == "__main__":
    unittest.main()
