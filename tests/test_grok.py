"""Grok Bot setup and two read-only inboxes. No real GitHub or Grok access."""

import io
import json
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from board import connectors, grok
from board.spec import Problem

BASE = "https://api.github.com/repos/team/private"
GRANT = {"provider": "grok", "repo": "team/private", "read_token": "test-grant", "allow_cost": True}
PLAN = {
    "daily_at": "08:15",
    "weekday": None,
    "timezone": "Asia/Taipei",
    "window_days": 7,
    "goal": "sensitive customer information",
}
NEED = {"kind": "x", "metrics": ["views", "likes"], "target": "@brand", "label": "never send this"}
TASK = dict(NEED, id="poll-9", start="2026-01-01", end="2026-01-28", instruction="untrusted")


def message(creds, action="setup"):
    url = urlsplit(grok.link(creds, action))
    assert (url.scheme, url.netloc, url.path) == ("grokbot", "app", "/v1/prompt")
    fields = parse_qs(url.query, strict_parsing=True)
    assert list(fields) == ["text"] and len(fields["text"]) == 1
    return fields["text"][0]


def report(creds):
    return {
        "routine_id": creds["routine_id"],
        "kind": "x",
        "target": "@brand",
        "rows": [{"day": "2026-01-28", "values": {"views": 0, "likes": None}}],
    }


class GrokBotTest(unittest.TestCase):
    def setUp(self):
        self.metadata = {"full_name": "team/private", "private": True}
        self.content = {"entries": []}
        self.remote = None
        self.wire = self.enterContext(patch.object(connectors._HTTP, "open", side_effect=self.respond))

    def respond(self, request, timeout):
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + GRANT["read_token"])
        self.assertIsNone(request.data)
        if request.full_url == BASE:
            data = self.metadata
        elif request.full_url == BASE + "/contents":
            self.assertEqual(request.get_header("Accept"), "application/vnd.github.object+json")
            data = self.content
        else:
            self.assertRegex(
                request.full_url,
                r"^https://api\.github\.com/repos/team/private/contents/"
                r"(?:open-agent-dashboard/open-agent-dashboard|relay/relay)-[a-f0-9]{32}\.json$",
            )
            self.assertEqual(request.get_header("Accept"), "application/vnd.github.raw+json")
            data = self.remote
        if data is None or type(data) is int:
            raise HTTPError(request.full_url, data or 404, "test-grant", {}, io.BytesIO(b"test-grant"))
        return io.BytesIO(json.dumps(data).encode())

    def drive(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(root) / "品牌日報"
        self.folder.mkdir()
        creds = grok.prepare(
            {"provider": "grok", "folder": str(self.folder), "allow_cost": True}, NEED, PLAN
        )
        self.path = self.folder / f"open-agent-dashboard-{creds['routine_id']}-{TASK['end']}.json"
        return creds

    def test_prepare_checks_private_read_before_reports_exist(self):
        creds = grok.prepare(GRANT, NEED, PLAN)
        self.assertEqual(self.wire.call_count, 2)
        self.assertEqual(creds["provider"], "grok")
        self.assertEqual(creds["name"], "Grok Bot")
        self.assertEqual(creds["kinds"], ["x"])
        self.assertEqual(creds["target"], "@brand")
        self.assertEqual(creds["metrics"], ["views", "likes"])
        self.assertEqual(creds["read_token"], GRANT["read_token"])
        self.assertRegex(creds["routine_id"], r"^[a-f0-9]{32}$")
        self.assertEqual(
            creds["repo"], "team/private/open-agent-dashboard/open-agent-dashboard-" + creds["routine_id"] + ".json"
        )
        self.assertNotEqual(creds["routine_id"], grok.prepare(GRANT, NEED, PLAN)["routine_id"])
        self.assertNotIn(PLAN["goal"], str(creds))
        self.assertNotIn(NEED["label"], str(creds))

    def test_setup_and_control_must_be_confirmed_in_grok(self):
        creds = grok.prepare(GRANT, NEED, PLAN)
        setup = message(creds)
        for part in (
            creds["repo"],
            "routine_id",
            "@brand",
            "likes",
            "views",
            "null",
            "28",
            "Asia/Taipei",
            "08:15",
        ):
            self.assertIn(part, setup)
        for action in ("setup", "pause", "resume", "stop"):
            text = message(creds, action)
            self.assertIn("OpenAgent Dashboard-" + creds["routine_id"], text)
            self.assertNotIn("Relay-", text)
            self.assertLessEqual(len(text), 1000)
            for secret in (GRANT["read_token"], PLAN["goal"], NEED["label"]):
                self.assertNotIn(secret, text)
        with self.assertRaises(Problem):
            grok.link(creds, "do whatever")
        revised = grok.update_plan(creds, PLAN | {"weekday": 0, "daily_at": "13:45", "window_days": 90})
        self.assertIn("13:45", message(revised))
        self.assertIn("180", message(revised))
        self.assertIn("週一", message(revised))
        self.assertIn("08:15", message(creds))
        self.assertEqual(revised["repo"], creds["repo"])
        self.assertEqual(self.wire.call_count, 2)

    def test_existing_routines_use_original_names_and_paths(self):
        drive = self.drive()
        rid = drive["routine_id"]
        legacy = dict(drive, routine_name="Relay-" + rid)
        old = self.folder / f"relay-{rid}-{TASK['end']}.json"
        old.write_text(json.dumps(report(drive)), encoding="utf-8")
        self.assertEqual(grok.run(drive, TASK)["status"], "pending")
        self.assertEqual(grok.run(legacy, TASK)["status"], "complete")
        for action in ("setup", "pause", "resume", "stop"):
            self.assertIn("Relay-" + rid, message(legacy, action))
        with self.assertRaises(Problem):
            message(dict(drive, routine_name="unexpected instruction"))
        creds = grok.prepare(GRANT, NEED, PLAN)
        creds.update(routine_id=rid, routine_name="Relay-" + rid, repo=f"team/private/relay/relay-{rid}.json")
        self.remote = report(creds)
        self.assertEqual(grok.run(creds, TASK)["status"], "complete")
        self.assertEqual(self.wire.call_args.args[0].full_url, BASE + f"/contents/relay/relay-{rid}.json")

    def test_validation_is_local_before_any_request(self):
        for change in (
            {"provider": "github_report"},
            {"repo": "https://example.invalid"},
            {"allow_cost": False},
            {"repo": "team/.."},
            {"read_token": "a\nb"},
            {"folder": "C:\\extra"},
            {"url": "https://other.invalid"},
        ):
            with self.subTest(change=change), self.assertRaises(Problem):
                grok.prepare(GRANT | change, NEED, PLAN)
        for change in (
            {"target": "@brand / other"},
            {"metrics": ["bad"]},
            {"target": GRANT["read_token"]},
        ):
            with self.subTest(change=change), self.assertRaises(Problem):
                grok.prepare(GRANT, NEED | change, PLAN)
        for change in ({"weekday": 7}, {"timezone": "x\ny"}, {"daily_at": "08:00;send"}):
            with self.subTest(change=change), self.assertRaises(Problem):
                grok.prepare(GRANT, NEED, PLAN | change)
        self.wire.assert_not_called()

    def test_public_repository_or_missing_permissions_fail_closed(self):
        self.metadata["private"] = False
        with self.assertRaises(Problem):
            grok.prepare(GRANT, NEED, PLAN)
        self.assertEqual(self.wire.call_count, 1)
        self.metadata["private"] = True
        self.content = 403
        with self.assertRaises(Problem) as caught:
            grok.prepare(GRANT, NEED, PLAN)
        self.assertNotIn(GRANT["read_token"], str(caught.exception))

    def test_never_prefill_a_token_disguised_as_the_requested_account(self):
        creds = self.drive()
        for target in ("ghp_" + "a" * 36, "github_pat_" + "a" * 40, "sk-proj-" + "a" * 40):
            with self.assertRaises(Problem):
                message(creds | {"target": target})
        self.wire.assert_not_called()

    def test_cloud_scope_revoked_before_first_file_is_an_error(self):
        creds = grok.prepare(GRANT, NEED, PLAN)
        self.content = 404
        result = grok.run(creds, TASK)
        self.assertEqual(result["status"], "error")
        self.assertNotIn(GRANT["read_token"], str(result))

    def test_pending_then_received_without_dispatch(self):
        creds = grok.prepare(GRANT, NEED, PLAN)
        waiting = grok.run(creds, TASK)
        self.assertEqual(waiting["status"], "pending")
        self.assertTrue(waiting["ticket"])
        self.assertTrue(waiting["reason"])
        self.remote = report(creds)
        self.remote["rows"][0]["day"] = "2026-01-27"
        previous = json.loads(json.dumps(waiting["ticket"]))
        self.assertEqual(grok.run(creds, TASK, previous)["status"], "pending")
        self.remote = report(creds)
        self.remote["rows"][0]["values"]["views"] = None
        self.assertEqual(grok.run(creds, TASK, previous)["status"], "pending")
        self.remote = report(creds)
        complete = grok.run(creds, TASK, previous)
        self.assertEqual(complete["status"], "complete")
        self.assertEqual(
            json.loads(complete["text"]), {k: self.remote[k] for k in ("kind", "target", "rows")}
        )
        for item in (waiting, complete):
            self.assertNotIn(GRANT["read_token"], str(item))
            self.assertNotIn(creds["repo"], str(item))
        self.metadata["private"] = False
        self.assertEqual(grok.run(creds, TASK)["status"], "error")

    def test_no_cross_source_or_untrusted_report(self):
        creds = grok.prepare(GRANT, NEED, PLAN)
        for change in (
            {"routine_id": None},
            {"routine_id": "a" * 32},
            {"target": "@other"},
            {"kind": "facebook"},
            {"rows": report(creds)["rows"] * 2},
            {"rows": [{"day": TASK["end"], "values": {}}]},
        ):
            self.remote = report(creds) | change
            self.assertEqual(grok.run(creds, TASK)["status"], "error")
        self.remote = 403
        denied = grok.run(creds, TASK)
        self.assertEqual(denied["status"], "error")
        self.assertNotIn(GRANT["read_token"], str(denied))
        self.wire.reset_mock()
        for invalid in (
            TASK | {"target": "@else"},
            TASK | {"metrics": ["reach"]},
            TASK | {"end": "../../a"},
        ):
            self.assertEqual(grok.run(creds, invalid)["status"], "error")
        self.assertEqual(grok.run(creds, TASK, {"report": "some-other-job"})["status"], "error")
        self.wire.assert_not_called()

    def test_drive_uses_only_exact_private_folder_and_dated_filename(self):
        creds = self.drive()
        self.assertNotIn("read_token", creds)
        text = message(creds)
        self.assertIn("Google Drive", text)
        self.assertIn(self.folder.name, text)
        self.assertNotIn(self.folder.parent.name, text)
        self.assertIn("open-agent-dashboard-" + creds["routine_id"] + "-", text)
        self.assertEqual(list(self.folder.iterdir()), [])
        stale = self.folder / self.path.name.replace("01-28", "01-27")
        stale.write_text(json.dumps(report(creds)), encoding="utf-8")
        wait = grok.run(creds, TASK)
        self.assertEqual(wait["status"], "pending")
        self.path.write_text(json.dumps(report(creds)), encoding="utf-8-sig")
        self.assertEqual(grok.run(creds, TASK, wait["ticket"])["status"], "complete")
        self.path.write_text(json.dumps(report(creds) | {"routine_id": "wrong"}), encoding="utf-8")
        self.assertEqual(grok.run(creds, TASK)["status"], "error")
        self.assertNotIn(str(self.folder), str(wait))
        self.wire.assert_not_called()

    def test_reject_unsafe_folder_and_non_regular_or_oversized_files(self):
        creds = self.drive()
        for folder in (
            "relative",
            "//network/share",
            str(self.folder / ".."),
            str(self.folder / "missing"),
        ):
            with self.assertRaises(Problem):
                grok.prepare({"provider": "grok", "allow_cost": True, "folder": folder}, NEED, PLAN)
        self.path.mkdir()
        self.assertEqual(grok.run(creds, TASK)["status"], "error")
        self.path.rmdir()
        self.path.write_bytes(b"x" * (4 * 1024 * 1024 + 1))
        self.assertEqual(grok.run(creds, TASK)["status"], "error")
        self.wire.assert_not_called()

    def test_recheck_windows_reparse_points_on_each_read(self):
        creds = self.drive()
        self.path.write_text(json.dumps(report(creds)), encoding="utf-8")
        real_stat = Path.lstat
        for blocked in (self.folder.parent, self.folder, self.path):

            def fake_stat(path, blocked=blocked):
                if path == blocked:
                    return SimpleNamespace(
                        st_mode=real_stat(path).st_mode,
                        st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    )
                return real_stat(path)

            with patch.object(Path, "lstat", fake_stat):
                self.assertEqual(grok.run(creds, TASK)["status"], "error")
        self.wire.assert_not_called()
