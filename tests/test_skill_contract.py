"""End-to-end stream and data contracts for the portable skill."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "dashboard" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import oad
from oadlib import figures, net


class PortableContract(unittest.TestCase):
    def test_utf8_json_pipe_is_independent_of_the_terminal_code_page(self):
        day = (date.today() - timedelta(days=1)).isoformat()
        data = {"metrics": {"sales": {"label": "昨日營收"}}, "rows": [{"day": day, "sales": 25}]}
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PYTHONIOENCODING": "cp1252", "OAD_HOME": tmp, "OAD_PAGES": tmp}
            command = [sys.executable, "-B", "-S", str(SCRIPTS / "oad.py")]
            sent = subprocess.run([*command, "feed", "東京", "店鋪", "-", "--no-open"], env=env, timeout=30, check=False,
                                  input=json.dumps(data, ensure_ascii=False).encode("utf-8-sig"), capture_output=True)
            self.assertEqual(sent.returncode, 0, sent.stderr)
            self.assertIn("昨日營收", sent.stdout.decode("utf-8"))
            read = subprocess.run([*command, "read", "東京", "--json"], env=env, timeout=30, check=True, capture_output=True)
            found = json.loads(read.stdout.decode("utf-8"))
            self.assertEqual(found["title"], "東京")
            self.assertEqual(found["cards"][0]["name"], "昨日營收")
            self.assertEqual(found["cards"][0]["source"], "店鋪")

    def test_json_errors_use_stderr_and_accept_in_memory_streams(self):
        with mock.patch.object(sys, "stdin", io.StringIO("{")), mock.patch.object(sys, "stdout", io.StringIO()) as out, \
                mock.patch.object(sys, "stderr", io.StringIO()) as err:
            self.assertEqual(oad.main(["feed", "Test", "Orders", "-", "--no-open"]), 1)
        self.assertIn("valid JSON", err.getvalue())
        self.assertEqual(out.getvalue(), "")

    def test_window_settings_accept_existing_positional_and_keyword_calls(self):
        today = date(2026, 12, 29)
        series = {f"2026-12-{d}": n for d, n in enumerate((4, 6, 9, 12), 25)}
        weights = {"2026-12-25": 1, "2026-12-26": 1, "2026-12-27": 2, "2026-12-28": 1}
        positional = figures.compare(series, "avg", today, 2, 1, weights, False)
        self.assertEqual(positional, figures.compare(series, "avg", today, size=2, delay=1, weights=weights, sparse=False))
        self.assertEqual((positional["value"], positional["previous"], positional["change"]), (10, 5, 100))

    def test_retries_keep_the_request_body_headers_and_policy(self):
        url = "https://data.example/metrics"
        error_page = io.BytesIO(b"service unavailable")
        offline = HTTPError(url, 503, "unavailable", {}, error_page)
        with mock.patch.object(net._STAY, "open", side_effect=[offline, io.BytesIO(b"ok")]) as send, \
                mock.patch.object(net.time, "sleep") as sleep:
            self.assertEqual(net.fetch(url, headers={"Accept": "application/json"}, body={"report": "orders"},
                                       hosts=["data.example"], private=True, pauses=(2,)), b"ok")
        sleep.assert_called_once_with(2)
        self.assertTrue(error_page.closed)
        self.assertEqual(send.call_count, 2)
        for call in send.call_args_list:
            request = call.args[0]
            self.assertEqual(request.get_header("Accept"), "application/json")
            self.assertEqual(json.loads(request.data), {"report": "orders"})
