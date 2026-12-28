"""Connector contract tests. Only in-memory HTTP responses are used."""

import base64
import hashlib
import io
import json
import os
from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from board import connectors as c

NOW = datetime(2026, 12, 23, 5, 0, tzinfo=UTC)
CALLBACK = "http://127.0.0.1:8100/oauth/callback"
VERIFIER = "x" * 48
CREDS = {"refresh_token": "saved"}


def reply(**value):
    return io.BytesIO(json.dumps(value).encode())


class Connectors(TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ, GOOGLE_CLIENT_ID="cid", GOOGLE_CLIENT_SECRET="secret", GITHUB_TOKEN=""
        )
        env.start()
        self.addCleanup(env.stop)
        http = patch.object(c._HTTP, "open")
        self.open = http.start()
        self.addCleanup(http.stop)

    def test_consent_and_exchange(self):
        self.assertTrue(c.google_ready())
        link = c.oauth_url(CALLBACK, "random", VERIFIER, "gsc")
        q = parse_qs(urlsplit(link).query)
        self.assertEqual(q["scope"], ["https://www.googleapis.com/auth/webmasters.readonly"])
        self.assertEqual(q["access_type"], ["offline"])
        self.assertEqual(q["state"], ["random"])
        self.assertEqual(q["code_challenge_method"], ["S256"])
        challenge = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=")
        self.assertEqual(q["code_challenge"], [challenge.decode()])
        self.assertNotIn("secret", link)
        self.open.return_value = reply(access_token="tmp", refresh_token="saved")
        creds = c.exchange("code", CALLBACK, VERIFIER, "gsc")
        self.assertEqual(creds["refresh_token"], "saved")
        self.assertNotIn("access_token", creds)
        request = self.open.call_args.args[0]
        self.assertEqual(parse_qs(request.data.decode())["code_verifier"], [VERIFIER])
        self.assertEqual(request.full_url, "https://oauth2.googleapis.com/token")

    def test_missing_config_and_revoked_grant(self):
        with patch.dict(os.environ, GOOGLE_CLIENT_SECRET=""):
            self.assertFalse(c.google_ready())
            with self.assertRaises(c.ConnectorError):
                c.oauth_url(CALLBACK, "state", VERIFIER, "ga4")
        self.open.side_effect = [reply(access_token="only"), reply(refresh_token="saved", scope="other")]
        for _ in range(2):
            with self.assertRaises(c.ConnectorError):
                c.exchange("code", CALLBACK, VERIFIER, "ga4")

    def test_gsc_targets(self):
        self.open.side_effect = [
            reply(access_token="tmp"),
            reply(
                siteEntry=[
                    {"siteUrl": "sc-domain:a.com", "permissionLevel": "siteOwner"},
                    {"siteUrl": "https://b.com/", "permissionLevel": "siteUnverifiedUser"},
                ]
            ),
        ]
        self.assertEqual(
            c.list_targets("gsc", CREDS), [{"id": "sc-domain:a.com", "label": "sc-domain:a.com"}]
        )

    def test_gsc_chronology_and_percent(self):
        self.open.side_effect = [
            reply(access_token="tmp"),
            reply(
                rows=[
                    {
                        "keys": [f"2026-12-{i:02d}"],
                        "clicks": 1,
                        "impressions": 50,
                        "ctr": 0.02,
                        "position": 3.25,
                    }
                    for i in range(19, 0, -1)
                ]
            ),
        ]
        rows = c.fetch("gsc", "https://abc.com/", CREDS, NOW)
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows[0]["day"], "2026-12-06")
        self.assertEqual(rows[-1]["values"]["ctr"], 2.0)
        req = self.open.call_args.args[0]
        self.assertIn("https%3A%2F%2Fabc.com%2F", req.full_url)
        self.assertEqual(json.loads(req.data)["dataState"], "final")
        self.assertEqual(req.get_header("Authorization"), "Bearer tmp")

    def test_analytics_selection_pages(self):
        self.open.side_effect = [
            reply(access_token="tmp"),
            reply(
                accountSummaries=[
                    {"propertySummaries": [{"property": "properties/123", "displayName": "Demo"}]}
                ],
                nextPageToken="next/+",
            ),
            reply(
                accountSummaries=[
                    {"propertySummaries": [{"property": "properties/456", "displayName": "New"}]}
                ]
            ),
        ]
        properties = c.list_targets("ga4", CREDS)
        self.assertEqual([p["id"] for p in properties], ["123", "456"])
        self.assertIn("pageToken=next%2F%2B", self.open.call_args.args[0].full_url)

    def test_analytics_days(self):
        self.open.side_effect = [
            reply(access_token="tmp"),
            reply(
                rows=[
                    {
                        "dimensionValues": [{"value": "20261221"}],
                        "metricValues": [{"value": "0"}, {"value": "42"}, {"value": "100"}],
                    }
                ]
            ),
        ]
        rows = c.fetch("ga4", "123", CREDS, NOW)
        self.assertEqual(
            rows, [{"day": "2026-12-21", "values": {"users": 0, "sessions": 42, "views": 100}}]
        )
        req = self.open.call_args.args[0]
        self.assertTrue(req.full_url.endswith("/properties/123:runReport"))
        self.assertEqual(json.loads(req.data)["dateRanges"][0]["endDate"], "yesterday")

    def test_github_unauthenticated(self):
        self.open.return_value = reply(
            stargazers_count=12, forks_count=4, open_issues_count=0, private=False
        )
        rows = c.fetch("github", "org/repo", None, NOW)
        self.assertEqual(rows[0]["values"], {"stars": 12, "forks": 4, "issues": 0})
        req = self.open.call_args.args[0]
        self.assertIsNone(req.get_header("Authorization"))
        self.assertEqual(req.full_url, "https://api.github.com/repos/org/repo")

    def test_spent_public_limit_is_named(self):
        spent = {"X-RateLimit-Remaining": "0"}
        self.open.side_effect = HTTPError("https://api.github.com/repos/a/b", 403, "limit", spent, None)
        with (
            patch.dict(os.environ, {"GITHUB_TOKEN": ""}),
            self.assertRaisesRegex(c.ConnectorError, "每小時只提供 60 次") as caught,
        ):
            c.fetch("github", "a/b", None, NOW)
        self.assertEqual(caught.exception.code, 403)

    def test_no_sensitive_errors(self):
        self.open.side_effect = HTTPError("https://example.com/secret", 403, "secret", {}, None)
        with self.assertRaises(c.ConnectorError) as result:
            c.fetch("github", "org/repo", {}, NOW)
        self.assertNotIn("secret", str(result.exception))

    def test_invalid_targets_before_network(self):
        for provider, target in (
            ("github", "a/.."),
            ("github", "repo/path?arg"),
            ("ga4", "123?x"),
            ("gsc", "../a"),
            ("unknown", ""),
        ):
            with self.assertRaises(c.ConnectorError):
                c.fetch(provider, target, CREDS, NOW)
        self.open.assert_not_called()

    def test_no_bad_data(self):
        self.open.side_effect = [
            reply(private=True),
            reply(stargazers_count="nan"),
            reply(access_token="temp"),
            reply(rows=[{"keys": ["bad-date"], "clicks": 4}]),
        ]
        for provider, target in (("github", "a/b"), ("github", "a/b"), ("gsc", "sc-domain:example.com")):
            with self.assertRaises(c.ConnectorError):
                c.fetch(provider, target, CREDS, NOW)

    def test_incomplete_response_is_a_safe_connector_error(self):
        from http.client import IncompleteRead

        self.open.side_effect = IncompleteRead(b"sensitive-response")
        with self.assertRaises(c.ConnectorError):
            c.fetch("github", "a/b", {}, NOW)

    def test_wrong_google_scope_not_reused(self):
        with self.assertRaises(c.ConnectorError):
            c.fetch("ga4", "123", {"provider": "gsc", "refresh_token": "old"}, NOW)
        self.open.assert_not_called()

    def test_empty_results_do_not_invent_a_zero(self):
        self.open.side_effect = [
            reply(access_token="tmp"),
            reply(),
            reply(access_token="tmp"),
            reply(rows=[]),
        ]
        self.assertEqual(c.fetch("gsc", "sc-domain:example.test", CREDS, NOW), [])
        self.assertEqual(c.fetch("ga4", "123", CREDS, NOW), [])

    def test_report_read_default_branch_only(self):
        rows = [{"day": f"2026-12-{i:02d}", "values": {"likes": i}} for i in range(23, 0, -1)]
        self.open.return_value = reply(rows=rows)
        with patch.dict(os.environ, GITHUB_TOKEN="other"):
            result = c.fetch("github_report", "org/repo/relay/social_1.json", {"token": "bound"}, NOW)
        self.assertEqual(result, list(reversed(rows)))
        req = self.open.call_args.args[0]
        self.assertEqual(
            req.full_url, "https://api.github.com/repos/org/repo/contents/relay/social_1.json"
        )
        self.assertEqual(req.get_header("Authorization"), "Bearer bound")
        self.assertEqual(req.get_header("Accept"), "application/vnd.github.raw+json")

    def test_report_rejects_credentials_and_paths(self):
        with patch.dict(os.environ, GITHUB_TOKEN="cannot-use"):
            for creds in (None, {}, {"token": ""}, {"token": "bad\nheader"}):
                with self.assertRaises(c.ConnectorError):
                    c.fetch("github_report", "org/repo/relay/a.json", creds, NOW)
        for path in (
            "org/../relay/a.json",
            "org/repo/relay/../a.json",
            "org/repo/log/a.json",
            "org/repo/relay/a.json?ref=other",
            "org/repo/relay/" + "a" * 65 + ".json",
        ):
            with self.assertRaises(c.ConnectorError):
                c.fetch("github_report", path, {"token": "bound"}, NOW)
        self.open.assert_not_called()

    def test_report_invalid_structure_dates_and_count(self):
        row = {"day": "2026-12-23", "values": {"likes": 1}}
        for obj in (
            {"rows": [row], "extra": 1},
            {"rows": [row, row]},
            {"rows": [row] * 91},
            {"rows": [dict(row, day="20261223")]},
            {"rows": [dict(row, day="2026-12-24")]},
            {"rows": [dict(row, day="2026-11-31")]},
            {"rows": [dict(row, extra=1)]},
            {"rows": [dict(row, values="sensitive")]},
            {"rows": "sensitive"},
        ):
            self.open.return_value = reply(**obj)
            with self.assertRaises(c.ConnectorError) as result:
                c.fetch("github_report", "org/repo/relay/a.json", {"token": "bound"}, NOW)
            self.assertNotIn("sensitive", str(result.exception))
