import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from board import connectors
from board.core import Problem, Relay

NOW = datetime(2026, 12, 27, 0, 30, tzinfo=UTC)


def blueprint(provider="inbox"):
    src = {
        "provider": provider,
        "label": "社群",
        "metrics": [{"key": "likes", "label": "按讚數"}, {"key": "views", "label": "瀏覽量"}],
    }
    if provider == "github":
        src.update(target="octocat/hello-world", metrics=["stars"], daily_at="09:00")
    if provider == "gsc":
        src.update(target="sc-domain:lslabs.tw", metrics=["clicks"])
    return {"title": "LS-Labs", "goal": "站務", "sources": [src]}


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = NOW
        self.r = Relay(Path(self.tmp.name), clock=lambda: self.t)

    def test_offline_demo(self):
        d = self.r.demo()
        self.assertEqual(d["id"], self.r.demo()["id"])
        data = self.r.read(d["id"])
        self.assertTrue(data["demo"])
        self.assertEqual(len(data["metrics"]), 4)
        self.assertEqual(len(data["metrics"][0]["points"]), 28)
        self.assertNotIn("demo", json.dumps(self.r.recipe(d["id"])))

    def test_binding_idempotency_correction_and_null(self):
        d = self.r.create(blueprint())
        self.assertEqual(d["id"], self.r.create(blueprint())["id"])
        sid = d["connections"][0]["source_id"]
        payload = {"values": {"likes": 12, "views": None}, "day": "2026-12-26"}
        with self.assertRaises(Problem):
            self.r.report(sid, payload)
        token = self.r.bind_inbox(sid)
        self.assertTrue(self.r.agent_ok(sid, token))
        self.assertFalse(self.r.agent_ok("othersource", token))
        self.r.report(sid, payload)
        self.r.report(sid, payload)
        self.assertEqual(
            self.r.read(d["id"])["metrics"][1]["points"], [{"day": "2026-12-26", "value": None}]
        )
        self.r.report(sid, {"values": {"views": 0, "likes": 15}, "day": "2026-12-26"})
        self.assertEqual(
            self.r.read(d["id"])["metrics"][0]["points"], [{"day": "2026-12-26", "value": 15}]
        )
        self.assertEqual(self.r.read(d["id"])["metrics"][1]["points"][0]["value"], 0)
        for wrong in [{"views": 2}, {"likes": False, "views": 1}, {"likes": float("nan"), "views": 2}]:
            with self.assertRaises(Problem):
                self.r.report(sid, {"day": "2026-12-26", "values": wrong})
        self.t += timedelta(days=2)
        self.assertEqual(self.r.read(d["id"])["sources"][0]["status"], "stale")
        self.r.unbind(sid)
        self.assertFalse(self.r.agent_ok(sid, token))
        self.assertEqual(self.r.read(d["id"])["sources"][0]["status"], "auth_required")

    def test_tick_survives_reboot_preserves_last_success(self):
        d = self.r.create(blueprint("github"))
        self.assertFalse(self.r.create(blueprint("github"))["created"])
        with patch.object(
            connectors, "fetch", return_value=[{"day": "2026-12-27", "values": {"stars": 77}}]
        ) as fetch:
            self.assertEqual(self.r.tick(), 1)
            self.assertEqual(self.r.tick(), 0)
            self.assertEqual(fetch.call_count, 1)
        data = self.r.read(d["id"])
        self.assertEqual(
            datetime.fromisoformat(data["sources"][0]["next_run"]), NOW + timedelta(minutes=30)
        )
        self.assertNotIn("octocat", json.dumps(self.r.recipe(d["id"])))
        self.t += timedelta(minutes=31)
        r = Relay(Path(self.tmp.name), clock=lambda: self.t)
        with patch.object(connectors, "fetch", side_effect=RuntimeError("secret123")):
            self.assertEqual(r.tick(), 1)
        result = r.read(d["id"])
        self.assertNotIn("secret123", json.dumps(result))
        self.assertEqual(result["metrics"][0]["points"][0]["value"], 77)
        self.assertEqual(result["sources"][0]["status"], "error")
        self.assertEqual(result["sources"][0]["last_success"], data["sources"][0]["last_success"])

    def test_credentials_encrypted_and_google_binding(self):
        d = self.r.create(blueprint("gsc"))
        sid = d["connections"][0]["source_id"]
        self.assertEqual(self.r.tick(), 0)
        self.r.bind_google(sid, "sc-domain:lslabs.tw", {"refresh_token": "secret-for-test"})
        with patch.object(
            connectors, "fetch", return_value=[{"day": "2026-12-23", "values": {"clicks": 1}}]
        ) as fetch:
            self.r.tick()
            self.assertEqual(fetch.call_args.args[2]["refresh_token"], "secret-for-test")
        self.assertNotIn("secret-for-test", json.dumps(self.r.read(d["id"])))
        for path in Path(self.tmp.name).glob("*.db*"):
            self.assertNotIn(b"secret-for-test", path.read_bytes())
        with self.assertRaises(Problem):
            self.r.bind_google(sid, "sc-domain:other.tw", {"refresh_token": "wrong"})

    def test_invalid_specs(self):
        for bad in [
            {"provider": "github", "target": "../a"},
            {"provider": "shell"},
            {"provider": "ga4", "interval_minutes": 0},
            {"provider": "gsc", "daily_at": "25:00"},
            {"provider": "inbox", "metrics": ["foo"]},
            {"provider": "github", "target": "ok/ok", "metrics": ["stars", "stars"]},
        ]:
            with self.assertRaises(Problem):
                self.r.create({"title": "XX", "sources": [bad]})
        self.assertFalse(self.r.boards()["boards"])

    def test_extend(self):
        d = self.r.create(blueprint())
        extra = blueprint("github")["sources"][0]
        self.assertTrue(self.r.add_source(d["id"], extra)["created"])
        self.assertFalse(self.r.add_source(d["id"], extra)["created"])
        self.assertEqual(len(self.r.read(d["id"])["sources"]), 2)
