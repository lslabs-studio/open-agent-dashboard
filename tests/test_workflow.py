"""No accounts, browser, manual reports or pre-existing schedules."""

import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from board.core import Relay
from board.spec import Problem
from tests.test_core import blueprint
from tests.test_local_agent import fixture_agent


def days(now, value=100):
    return [
        {
            "day": (now.date() - timedelta(days=i)).isoformat(),
            "values": {"views": value if i < 8 else 100},
        }
        for i in range(14, 0, -1)
    ]


class Collaboration(unittest.TestCase):
    def test_team_auto_matches_by_capabilities_and_reuses_verified_input(self):
        from board import automation

        goal = {"goal": "每天九點比較 IG 和 X 的瀏覽量"}
        a = automation.create(self.r, goal)
        with (
            fixture_agent("x", days(self.now), name="Agent X") as x,
            fixture_agent("instagram", days(self.now), name="Agent I") as ig,
        ):
            automation.pair(self.r, a["id"], x.creds)
            automation.pair(self.r, a["id"], ig.creds)
            self.r.tick()
            self.assertEqual(x.jobs[0]["kind"], "x")
            self.assertEqual(ig.jobs[0]["kind"], "instagram")
            offered = automation.propose(
                self.r, {"goal": "每週一 10:00 看 IG 和 X 瀏覽量"}
            )
            self.assertEqual(
                {n["recommendation"]["name"] for n in offered["needs"]},
                {"Agent X", "Agent I"},
            )
            self.assertEqual(automation.create(self.r, goal)["id"], a["id"])
            b = automation.create(self.r, {"goal": "每週一 10:00 看 IG 和 X 瀏覽量"})
            self.assertEqual(b["automation"]["reusable"], 2)
            automation.reuse(self.r, b["id"])
            self.r.tick()
            team = self.r.read(b["id"])["automation"]
            self.assertEqual(team["ready"], 2)
            self.assertEqual((len(x.jobs), len(ig.jobs)), (1, 1))
            self.r.unbind(a["automation"]["roles"][0]["source_id"])
            self.assertEqual(self.r.read(b["id"])["automation"]["ready"], 1)

    def test_pair_never_swaps_account(self):
        from board import automation

        result = automation.create(self.r, {"goal": "每天看 IG @alpha 瀏覽"})
        with fixture_agent("instagram", days(self.now), target="@other") as a:
            a.capabilities["target"] = "@other"
            with self.assertRaises(Problem):
                automation.pair(self.r, result["id"], a.creds)
            self.assertFalse(a.jobs)

    def test_extend_board_preserves_sources_and_requires_new_grant(self):
        from board import automation

        board = automation.create(self.r, {"goal": "每週二 09:00 看 IG 瀏覽"})
        bid = board["id"]
        with fixture_agent("instagram", days(self.now)) as ig:
            automation.pair(self.r, bid, ig.creds)
            self.r.tick()
            changes = {"add_goal": "這張也幫我追蹤 X 的瀏覽量"}
            updated = automation.control(self.r, bid, "revise", changes)
            self.assertIn("setup_url", updated)
            team = automation.control(self.r, bid, "revise", changes)["automation"]
            self.assertEqual((team["total"], team["ready"], team["version"]), (2, 1, 2))
            self.assertEqual((team["weekday"], team["daily_at"]), (1, "09:00"))
            self.assertEqual(team["roles"][1]["kind"], "x")
            self.assertFalse(team["roles"][1]["bound"])
            self.assertEqual(len(self.r.read(bid)["metrics"][0]["points"]), 14)
            with self.assertRaises(Problem):
                automation.control(
                    self.r, bid, "revise", {"add_goal": "增加 X 的按讚數"}
                )
            self.r.tick()
            self.assertEqual(len(ig.jobs), 1)

    def test_host_discovers_roles_and_can_recreate_current_schedule_without_secrets(
        self,
    ):
        from board import automation

        kinds = self.r.catalog()["automation"]["kinds"]
        self.assertIn("views", kinds["instagram"])
        item = automation.create(self.r, {"goal": "每天看 IG 瀏覽"})
        automation.control(
            self.r, item["id"], "revise", {"weekday": 3, "add_goal": "加 X 的瀏覽"}
        )
        recipe = self.r.recipe(item["id"])
        self.assertEqual(recipe["weekday"], 3)
        self.assertNotIn("recommendation", str(recipe))
        self.assertEqual(len(automation.propose(self.r, recipe)["needs"]), 2)
        self.assertIn("X", self.r.read(item["id"])["title"])

    def test_shared_board_recovers_when_original_schedule_runs_later(self):
        from board import automation

        old = automation.create(self.r, {"goal": "每天早上九點看 IG 瀏覽"})
        with fixture_agent("instagram", days(self.now)) as ig:
            automation.pair(self.r, old["id"], ig.creds)
            self.r.tick()
            second = automation.create(self.r, {"goal": "每天早上八點看 IG 瀏覽"})
            automation.reuse(self.r, second["id"])
            self.r.tick()
            self.now += timedelta(hours=23)
            self.r.tick()
            self.assertEqual(self.r.read(second["id"])["automation"]["ready"], 0)
            self.now += timedelta(hours=1)
            ig.rows = days(self.now)
            self.r.tick()
            self.assertEqual(self.r.read(second["id"])["automation"]["ready"], 1)
            self.assertEqual(len(ig.jobs), 2)

    def test_pause_after_claim_prevents_network_call(self):
        from board import automation, runner

        b = automation.create(self.r, {"goal": "每天看 IG 瀏覽"})
        with fixture_agent("instagram", days(self.now)) as ig:
            automation.pair(self.r, b["id"], ig.creds)
            job = runner._claim(self.r, None)[0]
            automation.control(self.r, b["id"], "pause")
            runner._run(self.r, job)
            self.assertEqual(len(ig.jobs), 0)
            automation.control(self.r, b["id"], "resume")
            self.r.tick()
            self.assertEqual(len(ig.jobs), 1)

    def test_late_file_has_fresh_read_window_and_catches_up(self):
        from board import automation

        b = automation.create(self.r, {"goal": "每天看 IG 瀏覽"})
        sid = b["automation"]["roles"][0]["source_id"]
        path = self.home / "report.csv"
        path.write_text("day,views\n2026-12-26,12\n")
        automation.bind(self.r, sid, {"provider": "csv", "path": str(path)})
        path.unlink()
        self.r.tick()
        self.assertEqual(self.r.read(b["id"])["automation"]["ready"], 0)
        self.now += timedelta(days=1)
        path.write_text("day,views\n2026-12-27,12\n")
        self.r.tick()
        self.assertEqual(self.r.read(b["id"])["automation"]["ready"], 1)

    def test_weekly_revision_reschedules_and_preserves_history(self):
        from board import automation

        d = automation.create(self.r, {"goal": "IG 瀏覽"})
        with fixture_agent("instagram", days(self.now)) as ig:
            automation.pair(self.r, d["id"], ig.creds)
            self.r.tick()
            modified = automation.control(
                self.r, d["id"], "revise", {"weekday": 1, "daily_at": "12:15"}
            )
            self.assertEqual(
                modified["automation"]["next_run"], "2026-12-29T04:15:00+00:00"
            )
            self.assertEqual(len(self.r.read(d["id"])["metrics"][0]["points"]), 14)
            self.now += timedelta(days=1)
            self.r.tick()
            self.assertEqual(len(ig.jobs), 1)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.now = datetime(2026, 12, 27, 1, 0, tzinfo=UTC)
        self.r = self.restart()

    def restart(self):
        return Relay(self.home, clock=lambda: self.now)

    def test_late_history_cannot_hide_missing_period(self):
        result = self.r.create(blueprint())
        sid = result["connections"][0]["source_id"]
        key = self.r.bind_inbox(sid)
        self.now += timedelta(days=2)
        self.r.report(
            sid, {"day": "2026-12-22", "values": {"views": 1, "likes": 2}}, key
        )
        self.assertEqual(self.r.read(result["id"])["sources"][0]["status"], "stale")

    def test_dashboard_and_notification_read_from_a_single_snapshot(self):
        from board import automation

        board = automation.create(self.r, {"goal": "看 IG 瀏覽量"})
        with patch.object(self.r, "db", wraps=self.r.db) as opened:
            self.r.read(board["id"])
            self.assertEqual(opened.call_count, 1)

    def test_no_schedule_to_verified_then_correction_and_revoke(self):
        from board import automation, delivery

        goal = {"goal": "每天早上八點追蹤 IG 和 X 的瀏覽量，週比下降 20% 就通知我"}
        self.assertEqual(len(automation.propose(self.r, goal)["needs"]), 2)
        self.assertEqual(self.r.boards()["boards"], [])
        result = automation.create(self.r, goal)
        bid = result["id"]
        self.assertEqual(automation.create(self.r, goal)["id"], bid)
        self.assertIn("/setup/", result["setup_url"])
        self.assertFalse(self.r.read(bid)["automation"]["verified"])
        roles = {s["kind"]: s["source_id"] for s in result["automation"]["roles"]}
        delivery.bind(self.r, bid, "local")
        with (
            fixture_agent("instagram", days(self.now, 75), name="Muse") as ig,
            fixture_agent("x", days(self.now, 110), name="Grok Bot") as x,
        ):
            with self.assertRaises(Problem):
                automation.bind(self.r, roles["instagram"], x.creds)
            for agent in (ig, x):
                automation.bind(self.r, roles[agent.kind], agent.creds)
            self.r.tick()
            info = self.r.read(bid)
            self.assertEqual(info["automation"]["ready"], 2, info)
            self.assertFalse(info["automation"]["verified"])
            self.assertEqual(
                {c["status"] for c in info["insights"]["checks"]}, {"alert", "ok"}
            )
            self.assertEqual(ig.jobs[0]["metrics"], ["views"])
            self.assertNotIn(x.creds["token"], json.dumps(info))
            for i in (1, 2):
                self.now += timedelta(days=1)
                ig.rows = days(self.now, 80)
                x.rows = days(self.now)
                self.r = self.restart()
                self.r.tick()
                self.r.tick()
                self.assertEqual(len(ig.jobs), i + 1)
                self.assertEqual(self.r.read(bid)["automation"]["verified"], i == 2)
            self.assertTrue(delivery.status(self.r, bid)["items"])
            delivery.bind(
                self.r,
                bid,
                "telegram",
                {"token": "12345:" + "x" * 24, "chat_id": "123"},
            )
            self.assertFalse(self.r.read(bid)["automation"]["verified"])
            delivery.bind(self.r, bid, "off")
            automation.control(self.r, bid, "pause")
            self.now += timedelta(days=1)
            self.r.tick()
            self.assertEqual(len(x.jobs), 3)
            automation.control(self.r, bid, "resume")
            self.r.unbind(roles["x"])
            self.r.tick()
            self.assertEqual(len(x.jobs), 3)
            self.assertFalse(self.r.read(bid)["automation"]["verified"])

    def test_pending_is_polled_not_dispatched_twice(self):
        from board import automation

        state = automation.create(self.r, {"goal": "每日九點追蹤 IG 瀏覽"})
        sid = state["automation"]["roles"][0]["source_id"]
        with fixture_agent("instagram", days(self.now), pending=True) as a:
            automation.bind(self.r, sid, a.creds)
            self.r.tick()
            self.assertEqual(self.r.read(state["id"])["automation"]["ready"], 0)
            self.now += timedelta(minutes=3)
            a.pending = False
            self.restart().tick()
            self.assertEqual(len(a.jobs), 1)
            self.assertEqual(self.r.read(state["id"])["automation"]["ready"], 1)

    def test_native_github_and_partial_plan(self):
        from board import automation

        state = automation.create(
            self.r,
            {"goal": "每天八點看 octocat/hello-world 的 GitHub Stars 和 IG 瀏覽"},
        )
        day = self.now.date().isoformat()
        with patch(
            "board.connectors.fetch",
            return_value=[{"day": day, "values": {"stars": 5}}],
        ):
            self.r.tick()
        team = self.r.read(state["id"])["automation"]
        self.assertEqual((team["ready"], team["total"]), (1, 2))
        self.assertFalse(team["verified"])
