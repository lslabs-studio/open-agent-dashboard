"""Offline acceptance checks for a scheduled agent's private GitHub delivery."""

import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from board import connectors, handoff


def row(day, views):
    return {"day": day, "values": {"views": views, "likes": 5, "notes": "not requested"}}


class AgentHandoffTest(unittest.TestCase):
    def setUp(self):
        self.creds = {
            "provider": "github_report",
            "repo": "team/reports/relay/ig.json",
            "read_token": "read-only-test",
            "name": "Muse",
            "kinds": ["instagram"],
            "target": "@brand",
            "metrics": ["views", "likes"],
        }
        self.task = {
            "id": "ig-1",
            "kind": "instagram",
            "metrics": ["views"],
            "target": "@brand",
            "start": "2026-01-01",
            "end": "2026-01-03",
            "instruction": "keep this local",
        }
        self.repo = {"private": True, "full_name": "team/reports"}
        self.file = {"rows": [row("2026-01-03", 0), row("2025-12-31", 37), row("2026-01-01", None)]}
        self.wire = self.enterContext(patch.object(connectors._HTTP, "open", side_effect=self.respond))

    def respond(self, request, timeout):
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + self.creds["read_token"])
        self.assertIsNone(request.data)
        base = "https://api.github.com/repos/team/reports"
        if request.full_url == base:
            data = self.repo
        else:
            self.assertEqual(request.full_url, base + "/contents/relay/ig.json")
            self.assertEqual(request.get_header("Accept"), "application/vnd.github.raw+json")
            data = self.file
        return io.BytesIO(json.dumps(data).encode())

    def test_discover_only_bound_capabilities_and_keep_rows_compatible(self):
        expected = {k: self.creds[k] for k in ("name", "kinds", "metrics")}
        self.assertEqual(handoff.discover(self.creds), expected)
        result = handoff.run(self.creds, self.task)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(
            json.loads(result["text"]),
            {
                "kind": "instagram",
                "target": "@brand",
                "rows": [
                    {"day": "2026-01-01", "values": {"views": None}},
                    {"day": "2026-01-03", "values": {"views": 0}},
                ],
            },
        )
        self.assertEqual(self.wire.call_count, 4)
        self.assertNotIn("team/reports", str(result))
        self.assertNotIn(self.creds["read_token"], str(result))

    def test_wait_for_requested_day_and_resume_without_sending_jobs(self):
        self.file.update(kind="instagram", target="@brand")
        latest = self.file["rows"].pop(0)
        pending = handoff.run(self.creds, self.task)
        self.assertEqual(pending["status"], "pending")
        self.assertNotIn(self.creds["read_token"], str(pending))
        self.file["rows"].append(latest)
        ticket = json.loads(json.dumps(pending["ticket"]))
        self.assertEqual(handoff.run(self.creds, self.task, ticket)["status"], "complete")
        self.assertEqual(self.wire.call_count, 4)

    def test_poll_ticket_cannot_follow_a_different_job_or_repository(self):
        self.file["rows"] = []
        pending = handoff.run(self.creds, self.task)
        self.assertEqual(pending["status"], "pending")
        ticket = pending["ticket"]
        different_job = self.task | {"id": "ig-2"}
        different_report = self.creds | {"repo": "team/reports/relay/other.json"}
        self.assertEqual(handoff.run(self.creds, different_job, ticket)["status"], "error")
        self.assertEqual(handoff.run(different_report, self.task, ticket)["status"], "error")
        self.assertEqual(self.wire.call_count, 2)

    def test_anonymous_grant_is_not_a_wildcard(self):
        creds = self.creds | {"target": ""}
        self.assertEqual(handoff.run(creds, self.task)["status"], "error")
        self.wire.assert_not_called()
        task = self.task | {"target": ""}
        self.assertEqual(handoff.run(creds, task)["status"], "complete")

    def test_no_verified_connection_without_usable_data(self):
        for report in [{"rows": []}, {"rows": [row("2026-01-03", "bad")]}, self.file | {"kind": "x"}]:
            with self.subTest(report=report):
                self.file = report
                with self.assertRaises(connectors.ConnectorError):
                    handoff.discover(self.creds)

    def test_refuse_scope_expansion_before_contacting_github(self):
        for change in [
            {"target": "@other"},
            {"kind": "x"},
            {"metrics": ["replies"]},
            {"metrics": []},
            {"start": "2026-01-04"},
            {"end": "20260103"},
        ]:
            with self.subTest(change=change):
                result = handoff.run(self.creds, self.task | change)
                self.assertEqual(result["status"], "error")
        self.wire.assert_not_called()

    def test_reject_unknown_endpoint_or_invalid_grant_offline(self):
        for change in [
            {"provider": "grok", "url": "https://example.invalid/webhook"},
            {"repo": "https://example.invalid/relay/ig.json"},
            {"repo": "team/reports/relay/../private.json"},
            {"repo": "team/../relay/ig.json"},
            {"kinds": ["instagram", "x"]},
            {"read_token": ""},
            {"read_token": "a\r\nOther: header"},
        ]:
            with self.subTest(change=change), self.assertRaises(connectors.ConnectorError):
                handoff.discover(self.creds | change)
        self.wire.assert_not_called()

    def test_recheck_private_repository_every_run(self):
        handoff.discover(self.creds)
        self.repo["private"] = False
        result = handoff.run(self.creds, self.task)
        self.assertEqual(result["status"], "error")
        self.assertEqual(self.wire.call_count, 3)

    def test_wrong_identity_and_corrupt_reports_are_never_used(self):
        original = self.file
        for change in [
            {"kind": "facebook"},
            {"target": "@other"},
            {"rows": [row("2026-01-03", 1), row("2026-01-03", 2)]},
            {"rows": [row("2999-12-31", 100)]},
            {"rows": [row("2026-01-03", True)]},
            {"rows": [row("2026-01-03", float("nan"))]},
            {"rows": [{"day": "2026-01-03", "values": {}}]},
            {"rows": [row("2026-01-03", 3)] * 91},
        ]:
            with self.subTest(change=change):
                self.file = original | change
                self.assertEqual(handoff.run(self.creds, self.task)["status"], "error")

    def test_token_and_private_paths_stay_out_of_errors(self):
        secret = self.creds["read_token"]
        self.wire.side_effect = HTTPError(
            "https://example.invalid", 403, secret, {}, io.BytesIO(secret.encode())
        )
        result = handoff.run(self.creds, self.task)
        self.assertEqual(result["status"], "error")
        self.assertNotIn(secret, str(result))
        self.assertNotIn(self.creds["repo"], str(result))
