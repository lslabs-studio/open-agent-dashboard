import json
import unittest
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta

from board.insights import evaluate
from board.spec import Problem, metric

NOW = datetime(2026, 12, 27, 0, 30, tzinfo=UTC)
END = date(2026, 12, 26)
RULE = {"window_days": 7, "drop_pct": 20, "notify": True}


def series(kind, values, end=END, sid="one"):
    provider = kind if kind in ("gsc", "ga4", "github") else "inbox"
    source = {
        "id": sid,
        "label": kind.upper(),
        "kind": kind,
        "provider": provider,
        "expected_day": end.isoformat(),
        "status": "ok",
    }
    fields = []
    for key, samples in values.items():
        field = metric(
            provider, key if provider != "inbox" else {"key": key, "label": key}
        )
        start = end - timedelta(days=len(samples) - 1)
        points = [
            {"day": (start + timedelta(days=i)).isoformat(), "value": n}
            for i, n in enumerate(samples)
        ]
        fields.append(dict(field, source_id=sid, id=f"{sid}_{key}", points=points))
    return {"timezone": "Asia/Taipei", "sources": [source], "metrics": fields}


def first(board, rule=RULE):
    return evaluate(board, rule, NOW)["checks"][0]


class InsightTest(unittest.TestCase):
    def test_exact_boundary_and_provenance(self):
        for total, status in [(640, "alert"), (641, "ok"), (0, "alert")]:
            with self.subTest(total=total):
                board = series(
                    "instagram", {"views": [800] + [0] * 6 + [total] + [0] * 6}
                )
                before = deepcopy(board)
                result = evaluate(board, RULE, NOW)
                self.assertEqual(result, evaluate(board, RULE, NOW))
                self.assertEqual(board, before)
                self.assertEqual(result["alert_count"], int(status == "alert"))
                item = result["checks"][0]
                self.assertEqual(item["status"], status)
                self.assertEqual(item["current"], total)
                self.assertEqual(item["previous"], 800)
                self.assertEqual(item["change_pct"], (total - 800) / 8)
                self.assertEqual(item["start"], "2026-12-20")
                self.assertEqual(item["previous_start"], "2026-12-13")
                self.assertEqual(item["metric_id"], "one_views")
                self.assertTrue(item["reason"])
                self.assertTrue(result["headline"] and result["summary"])
                json.dumps(result, allow_nan=False)

    def test_null_and_absent_day_do_not_collapse_the_windows(self):
        board = series("x", {"views": [50] * 14 + [0, 0, 0, None, 0, 0, 0]})
        board["metrics"][0]["points"].pop(-12)
        item = first(board)
        self.assertEqual(item["status"], "missing")
        self.assertEqual(item["missing_days"], ["2026-12-15", "2026-12-23"])
        self.assertIsNone(item["change_pct"])
        self.assertIsNone(item["current"])

    def test_only_old_reports_cannot_restore_the_current_period(self):
        board = series("x", {"views": [50] * 7 + [0] * 7}, END - timedelta(days=1))
        board["sources"][0].update(
            expected_day=END.isoformat(), last_success=NOW.isoformat()
        )
        item = first(board)
        self.assertEqual(item["status"], "stale")
        self.assertIsNone(item["change_pct"])
        self.assertEqual(item["latest_day"], "2026-12-25")

    def test_unbound_and_late_sources_never_hide_an_independent_alert(self):
        board = series("instagram", {"views": [20] * 7 + [5] * 7})
        for status in ("auth_required", "error", "stale", "pending"):
            other = series("x", {"views": [80] * 7 + [7] * 7}, sid=status)
            other["sources"][0]["status"] = status
            board["sources"].extend(other["sources"])
            board["metrics"].extend(other["metrics"])
        result = evaluate(board, RULE, NOW)
        self.assertEqual(result["alert_count"], 1)
        self.assertEqual(
            [c["status"] for c in result["checks"]],
            ["alert", "unavailable", "unavailable", "stale", "unavailable"],
        )
        self.assertIn("75%", result["summary"])

    def test_zero_baseline_has_no_ratio_and_disabled_rule_does_not_alert(self):
        item = first(series("x", {"likes": [0] * 7 + [1] * 7}))
        self.assertEqual(item["status"], "no_baseline")
        self.assertEqual(item["current"], 7)
        self.assertIsNone(item["change_pct"])
        item = first(
            series("x", {"views": [40, 0]}), {"window_days": 1, "drop_pct": None}
        )
        self.assertEqual(item["status"], "ok")
        self.assertEqual(item["change_pct"], -100)

    def test_ratio_uses_weighted_counts_in_the_same_source(self):
        rows = {
            "ctr": [10, 10, 100, 0],
            "clicks": [50, 50, 10, 0],
            "impressions": [500, 500, 10, 990],
            "position": [7, 7, 1, 9],
        }
        board = series("gsc", rows, END - timedelta(days=1))
        rule = dict(RULE, window_days=2)
        result = evaluate(board, rule, NOW)
        ctr, pos = result["checks"][0], result["checks"][3]
        self.assertEqual(ctr["current"], 1)
        self.assertEqual(ctr["previous"], 10)
        self.assertEqual(ctr["change_pct"], -90)
        self.assertEqual(ctr["status"], "alert")
        self.assertEqual(pos["current"], 8.92)
        self.assertEqual(ctr["timezone"], "America/Los_Angeles")
        del board["metrics"][2]
        self.assertEqual(first(board, rule)["status"], "unavailable")

    def test_zero_impressions_never_become_zero_ctr(self):
        board = series(
            "gsc",
            {"ctr": [4, 0], "clicks": [4, 0], "impressions": [100, 0]},
            END - timedelta(days=1),
        )
        item = first(board, dict(RULE, window_days=1))
        self.assertEqual(item["status"], "unavailable")
        self.assertIsNone(item["change_pct"])

    def test_users_and_reach_are_daily_averages_and_followers_are_snapshots(self):
        active = first(series("ga4", {"users": [10] * 7 + [5] * 7}))
        self.assertEqual(active["current"], 5)
        self.assertIn("日均", active["label"])
        reach = first(series("instagram", {"reach": [20] * 14}))
        self.assertEqual(reach["current"], 20)
        for kind, key in (
            ("instagram", "followers"),
            ("github", "stars"),
            ("github", "issues"),
        ):
            board = series(kind, {key: [10] * 7 + [8] * 6 + [4]})
            item = first(board)
            self.assertEqual((item["current"], item["previous"]), (4, 10))
            self.assertEqual(item["aggregation"], "期末快照")

    def test_incomplete_calendar_day_excluded_by_source_timezone(self):
        board = series("ga4", {"sessions": [10] * 14 + [0]})
        board["sources"][0].update(
            timezone="America/Los_Angeles", expected_day="2026-12-25"
        )
        item = first(board)
        self.assertEqual(item["end"], "2026-12-25")
        self.assertEqual(item["change_pct"], 0)
        snapshot = first(series("github", {"stars": [7] * 14}, date(2026, 12, 27)))
        self.assertEqual(snapshot["timezone"], "UTC")
        self.assertEqual(snapshot["end"], "2026-12-27")

    def test_clicks_drop_is_an_investigation_and_not_an_attribution(self):
        rows = {"clicks": [80] * 7 + [60] * 7, "impressions": [2000] * 14}
        item = first(series("gsc", rows, END - timedelta(days=1)))
        self.assertIn("點閱率", item["action"])
        self.assertIn("4% → 3%", item["action"])
        self.assertIn("曝光持平", item["action"])
        self.assertNotIn("造成", item["action"])

    def test_incomplete_denominators_and_different_sites_stay_separate(self):
        board = series(
            "gsc",
            {"clicks": [80] * 7 + [60] * 7, "impressions": [2000] * 13},
            END - timedelta(days=1),
        )
        other = series(
            "gsc", {"impressions": [50] * 14}, END - timedelta(days=1), sid="two"
        )
        board["sources"].extend(other["sources"])
        board["metrics"].extend(other["metrics"])
        result = first(board)
        self.assertEqual(result["status"], "alert")
        self.assertNotIn("% →", result["action"])

    def test_settings_bounded_before_computation(self):
        board = series("x", {"likes": []})
        for rule in ({"window_days": 0}, {"window_days": 1000000}, {"drop_pct": -3}):
            with self.assertRaises(Problem):
                evaluate(board, rule, NOW)

    def test_chat_summary_distinguishes_scope_period_and_change(self):
        board = series("instagram", {"views": [10] * 7 + [8] * 7})
        board["sources"][0]["label"] = "Instagram"
        board["metrics"][0].update(label="Instagram 瀏覽", unit="次")
        summary = evaluate(board, RULE, NOW)["summary"]
        self.assertEqual(summary.count("Instagram"), 1)
        self.assertIn("2026-12-26", summary)
        self.assertIn("56 次", summary)
        self.assertIn("-20%", summary)

    def test_display_rounding_does_not_change_the_threshold_or_raw_values(self):
        rule = dict(RULE, window_days=1, drop_pct=33.331)
        rows = {"clicks": [3, 2], "impressions": [70, 90], "ctr": [4.286, 2.222]}
        board = series("gsc", rows, END - timedelta(days=1))
        clicks, _, ctr = evaluate(board, rule, NOW)["checks"]
        self.assertEqual(clicks["change_pct"], -33.333333)
        self.assertEqual(clicks["status"], "alert")
        self.assertIn("-33.33%", clicks["reason"])
        self.assertIn("曝光 +28.57%，點閱率 4.29% → 2.22%", clicks["action"])
        self.assertEqual(ctr["previous"], 4.285714)
        self.assertEqual(ctr["current"], 2.222222)
        self.assertIn("4.29% → 2.22%", ctr["reason"])

    def test_percentage_text_trims_trailing_zeroes_and_avoids_signed_zero(self):
        rule = dict(RULE, window_days=1)
        for values, text in (([8, 9], "+12.5%"), ([6, 6], "（0%）")):
            self.assertIn(text, first(series("x", {"views": values}), rule)["reason"])
