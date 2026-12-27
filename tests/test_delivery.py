import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from board import connectors, delivery
from board.core import Relay
from board.spec import Problem
from tests.test_core import NOW, blueprint


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.relay = Relay(self.home, clock=lambda: NOW)
        with self.relay.db(True) as db:
            delivery.setup(db)
        self.bid = self.relay.create(blueprint())["id"]
        self.check = {
            "source_id": "s",
            "metric_id": "s_views",
            "label": "社群瀏覽量",
            "status": "alert",
            "current": 600,
            "previous": 800,
            "change_pct": -25,
            "start": "2026-12-19",
            "end": "2026-12-25",
            "reason": "下降超過兩成",
            "action": "查看貼文明細。",
        }
        self.board = {
            "id": self.bid,
            "title": "營運速報",
            "automation": {"period": "2026-12-27"},
            "insights": {
                "headline": "流量異常",
                "summary": "搜尋曝光持平。",
                "checks": [self.check],
            },
        }
        self.config = {"token": "123456789:" + "t" * 35, "chat_id": "12345678"}

    def status(self):
        return delivery.status(self.relay, self.bid)

    def process(self):
        return delivery.process(self.relay, self.board)

    def test_off_does_not_create_files_and_revoke_preserves_history(self):
        self.assertFalse(self.status()["enabled"])
        self.assertEqual(self.process(), 0)
        self.assertFalse((self.home / "notifications").exists())
        delivery.bind(self.relay, self.bid, "local")
        self.assertEqual(self.process(), 1)
        delivery.bind(self.relay, self.bid, "off")
        self.check["end"] = "2026-12-26"
        self.assertEqual(self.process(), 0)
        self.assertEqual(self.status()["channel"], "off")
        self.assertEqual(len(self.status()["items"]), 1)

    def test_persistent_events_are_deduplicated_even_after_restart(self):
        delivery.bind(self.relay, self.bid, "local")
        self.board["title"] = "../<img src=s> [foo](file:///fake)"
        with ThreadPoolExecutor(max_workers=3) as pool:
            counts = [f.result() for f in [pool.submit(self.process) for _ in range(3)]]
        self.assertEqual(sum(counts), 1)
        self.relay = Relay(self.home, clock=lambda: NOW)
        self.board["title"] = "不同標題"
        self.board["automation"]["period"] = "2026-12-28"
        self.assertEqual(self.process(), 0)
        first = self.status()["items"][0]
        self.assertEqual(first["state"], "sent")
        self.assertEqual(first["period"], self.check["end"])
        path = self.home / "notifications" / first["filename"]
        self.assertEqual(path.parent, self.home / "notifications")
        md = path.read_text("utf-8")
        for part in ("社群瀏覽量", "2026-12-25", "600", "800", "25%", "查看貼文明細"):
            self.assertIn(part, md)
        self.assertNotIn("<img", md)
        self.assertNotIn("](file:", md)
        self.assertEqual(len(list(path.parent.glob("*.md"))), 1)

    def test_only_confirmed_correction_of_same_period_once(self):
        delivery.bind(self.relay, self.bid, "local")
        self.process()
        for status in ("missing", "stale", "unavailable", "no_baseline"):
            self.check["status"] = status
            self.assertEqual(self.process(), 0)
        self.check.update(status="ok", current=760, change_pct=-5)
        self.assertEqual(self.process(), 1)
        self.assertEqual(self.process(), 0)
        item = self.status()["items"][0]
        self.assertEqual(item["kind"], "correction")
        self.assertIn("更正", item["text"])
        self.assertIn("760", item["text"])
        self.check["end"] = "2026-12-26"
        self.assertEqual(self.process(), 0)
        self.check.update(status="alert", current=600, change_pct=-25)
        self.assertEqual(self.process(), 1)

    def test_digest_once_per_board_and_period_independent_of_alerts(self):
        delivery.bind(self.relay, self.bid, "local")
        self.board["automation"]["digest"] = True
        self.check["status"] = "ok"
        self.assertEqual(self.process(), 1)
        self.assertEqual(self.process(), 0)
        item = self.status()["items"][0]
        self.assertEqual(item["kind"], "digest")
        self.assertIn(self.board["insights"]["summary"], item["text"])
        self.board["automation"]["period"] = "2026-12-28"
        self.assertEqual(self.process(), 1)
        self.check["status"] = "alert"
        self.assertEqual(self.process(), 1)

    def test_invalid_configuration_and_pause(self):
        for ch, args in (
            ("smtp", None),
            ("local", {"path": "../not-allowed"}),
            ("telegram", None),
            ("telegram", dict(self.config, chat_id="-123")),
            ("telegram", dict(self.config, token="/fake")),
        ):
            with self.assertRaises(Problem):
                delivery.bind(self.relay, self.bid, ch, args)
        with self.assertRaises(Problem):
            delivery.bind(self.relay, "invalid", "local")
        delivery.bind(self.relay, self.bid, "local")
        self.board["automation"]["paused"] = True
        self.assertEqual(self.process(), 0)

    def test_restarting_resumes_only_not_yet_dispatched_files(self):
        delivery.bind(self.relay, self.bid, "local")
        with patch.object(delivery, "_dispatch_one", return_value=False):
            self.process()
        self.assertEqual(self.status()["items"][0]["state"], "pending")
        self.relay = Relay(self.home, clock=lambda: NOW)
        self.assertEqual(self.process(), 0)
        self.assertEqual(self.status()["items"][0]["state"], "sent")

    def test_pending_dispatch_canceled_before_telegram_send(self):
        delivery.bind(self.relay, self.bid, "telegram", self.config)
        with patch.object(delivery, "_dispatch_one", return_value=False):
            self.process()
        delivery.bind(self.relay, self.bid, "off")
        with patch.object(connectors, "_request") as request:
            self.assertEqual(self.process(), 0)
            request.assert_not_called()
        self.assertEqual(self.status()["items"][0]["state"], "canceled")

    def test_folder_error_never_marks_delivery_success(self):
        (self.home / "notifications").write_text("existing file")
        delivery.bind(self.relay, self.bid, "local")
        self.assertEqual(self.process(), 1)
        self.assertEqual(self.status()["items"][0]["state"], "failed")
        self.assertEqual((self.home / "notifications").read_text(), "existing file")

    def test_demo_never_sends_telegram(self):
        bid = self.relay.demo()["id"]
        with self.assertRaises(Problem):
            delivery.bind(self.relay, bid, "telegram", self.config)

    @patch.object(connectors, "_request")
    def test_acknowledgment_is_required_and_token_is_private(self, request):
        delivery.bind(self.relay, self.bid, "telegram", self.config)
        request.side_effect = connectors.ConnectorError(self.config["token"])
        self.assertEqual(self.process(), 1)
        self.assertEqual(self.status()["items"][0]["state"], "unknown")
        self.relay = Relay(self.home, clock=lambda: NOW)
        self.assertEqual(self.process(), 0)
        self.check["status"] = "ok"
        self.assertEqual(self.process(), 0)
        request.assert_called_once()
        self.assertNotIn(self.config["token"], json.dumps(self.status()))
        self.assertNotIn(
            self.config["token"].encode(), self.relay.db_path.read_bytes()
        )

    @patch.object(connectors, "_request")
    def test_telegram_only_after_consent_and_positive_receipt(self, request):
        self.assertEqual(self.process(), 0)
        request.assert_not_called()
        delivery.bind(self.relay, self.bid, "telegram", self.config)
        request.return_value = {
            "ok": True,
            "result": {"message_id": 51, "chat": {"id": 12345678}},
        }
        self.assertEqual(self.process(), 1)
        self.assertEqual(self.status()["items"][0]["state"], "sent")
        payload = request.call_args.kwargs["payload"]
        self.assertEqual(str(payload["chat_id"]), self.config["chat_id"])
        self.assertIn("社群瀏覽量", payload["text"])
        self.assertNotIn(self.config["token"], payload["text"])
        self.assertIn("https://api.telegram.org/bot", request.call_args.args[0])
        self.check["end"] = "2026-12-26"
        request.return_value = {"ok": True, "result": {}}
        self.assertEqual(self.process(), 1)
        self.assertEqual(self.status()["items"][0]["state"], "unknown")
        delivery.bind(self.relay, self.bid, "off")
        self.assertEqual(self.process(), 0)
        self.assertEqual(request.call_count, 2)
