"""Offline checks at the server command and data-source boundaries."""

import io
import os
import subprocess
import sys
import unittest
from datetime import UTC, datetime
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

import open_agent_dashboard as cli
from board import connectors, demo, onboarding, spec

ROOT = Path(__file__).resolve().parents[1]


class ServerCLI(unittest.TestCase):
    def test_error_uses_the_requested_language_through_a_legacy_pipe(self):
        for language, expected in (("en_US", "is not valid"), ("zh_TW", "無效")):
            with self.subTest(language=language):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "open_agent_dashboard.py"), "status"],
                    env=dict(os.environ, OPEN_AGENT_DASHBOARD_PORT="0", LC_ALL=language,
                             PYTHONIOENCODING="cp950"),
                    text=True, capture_output=True, encoding="utf-8", timeout=15, check=False,
                )
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("OPEN_AGENT_DASHBOARD_PORT", result.stderr)
                self.assertIn(expected, result.stderr)

    def test_local_commands_work_with_redirected_streams_without_starting_service(self):
        for command, running, output in (("status", True, "Running"), ("stop", False, "Stopped")):
            with (
                self.subTest(command=command),
                patch.object(sys, "argv", ["open-agent-dashboard", command]),
                patch.object(sys, "stdout", io.StringIO()) as stream,
                patch.object(cli, "ensure_running") as start,
                patch.object(cli, "healthy", return_value=running),
            ):
                cli.cli()
                self.assertEqual(stream.getvalue(), output + "\n")
                start.assert_not_called()

    def test_demo_rows_match_the_metrics_of_each_declared_source(self):
        for source in demo.DEMO["sources"]:
            rows = demo.demo_rows(source["provider"], datetime(2026, 12, 29, tzinfo=UTC))
            self.assertEqual(len(rows), 28)
            self.assertTrue(all(set(row["values"]) == set(source["metrics"]) for row in rows))

    def test_upstream_redirects_remain_http_errors(self):
        request = Request("https://public.example/source")
        headers = Message()
        headers["Location"] = "https://public.example/other"
        follow = self.enterContext(patch.object(connectors._HTTP, "open"))
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status), io.BytesIO() as response:
                with self.assertRaises(HTTPError) as caught:
                    connectors._HTTP.error("http", request, response, status, "Moved", headers)
                self.assertEqual(caught.exception.code, status)
                self.assertEqual(caught.exception.headers["Location"], headers["Location"])
        follow.assert_not_called()

    def test_public_examples_set_expectations_about_the_history_window(self):
        welcome = onboarding.welcome("/welcome/demo", [])
        self.assertIn("最多 60 天", welcome)
        self.assertNotIn("馬上", welcome)

    def test_schedule_intervals_must_be_json_integers(self):
        for interval in (True, 60.0, "60"):
            with self.subTest(interval=interval), self.assertRaises(spec.Problem):
                spec.source_spec({"provider": "ga4", "interval_minutes": interval})
        self.assertEqual(spec.source_spec({"provider": "ga4", "interval_minutes": 60})["interval_minutes"], 60)
