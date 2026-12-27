import unittest

from board.planner import parse_goal, recommend, source_for, validate_plan
from board.spec import Problem, plan


def by_kind(parsed):
    return {n["kind"]: n for n in parsed["needs"]}


class GoalTest(unittest.TestCase):
    def test_first_run_without_preselected_agents(self):
        parsed = parse_goal(
            "每天早上八點幫我監控網站流量、IG、X，跟上週相比下降超過 20% 就通知我，順便分析可能原因。"
        )
        self.assertEqual(parsed["daily_at"], "08:00")
        self.assertIsNone(parsed["weekday"])
        self.assertEqual(parsed["window_days"], 7)
        self.assertEqual(parsed["drop_pct"], 20)
        self.assertTrue(parsed["notify"])
        needs = by_kind(parsed)
        self.assertEqual(set(needs), {"ga4", "instagram", "x"})
        self.assertEqual(needs["instagram"]["metrics"], ["views"])
        sources = [source_for(n, parsed) for n in parsed["needs"]]
        self.assertEqual(len(plan({"title": "日報", "sources": sources})["sources"]), 3)
        self.assertEqual([s["provider"] for s in sources], ["ga4", "inbox", "inbox"])
        self.assertEqual(sources[0]["daily_at"], "08:00")
        self.assertNotEqual(sources[1]["label"], sources[2]["label"])

    def test_traditional_and_simplified(self):
        request = parse_goal("每周一下午三点半看搜索、IG 和 X，跌两成才提醒我")
        self.assertEqual(request["weekday"], 0)
        self.assertEqual(request["daily_at"], "15:30")
        self.assertEqual(request["drop_pct"], 20)
        self.assertEqual(set(by_kind(request)), {"gsc", "instagram", "x"})
        request = parse_goal(
            "每週日早上九點十五分，追蹤網站的搜尋點擊、曝光和 GA4 活躍使用者"
        )
        self.assertEqual(request["weekday"], 6)
        self.assertEqual(request["daily_at"], "09:15")
        self.assertIsNone(request["drop_pct"])
        self.assertFalse(request["notify"])
        self.assertEqual(by_kind(request)["ga4"]["metrics"], ["users"])
        self.assertEqual(by_kind(request)["gsc"]["metrics"], ["clicks", "impressions"])

    def test_en_and_scope(self):
        req = parse_goal(
            "Every Friday at 6:30 pm track GSC clicks, Instagram reach and X followers. "
            "Alert me if they drop 12.5% over 14 days.",
            "America/New_York",
        )
        self.assertEqual(req["weekday"], 4)
        self.assertEqual(req["daily_at"], "18:30")
        self.assertEqual(req["timezone"], "America/New_York")
        self.assertEqual(req["drop_pct"], 12.5)
        self.assertEqual(req["window_days"], 14)
        self.assertEqual(by_kind(req)["instagram"]["metrics"], ["reach"])
        self.assertEqual(by_kind(req)["x"]["metrics"], ["followers"])
        self.assertEqual(by_kind(req)["gsc"]["metrics"], ["clicks"])

    def test_explicit_brands_and_accounts(self):
        parsed = parse_goal(
            "每天 07:40 請 Muse 抓 IG @owner 的按讚和留言，Grok Bot 整理 X 瀏覽"
        )
        ig, x = parsed["needs"]
        self.assertEqual(ig["preferred"], "Muse")
        self.assertEqual(ig["target"], "@owner")
        self.assertEqual(set(ig["metrics"]), {"likes", "replies"})
        self.assertEqual(x["preferred"], "Grok Bot")
        self.assertEqual(x["metrics"], ["views"])
        self.assertEqual(parsed["daily_at"], "07:40")
        self.assertEqual(
            by_kind(parse_goal("IG 給 Muse、X 給 Grokbot"))["x"]["preferred"],
            "Grok Bot",
        )

    def test_joint_assignment_and_explicit_direction(self):
        req = parse_goal("每天讓 Dots 追蹤 IG 和 X。只提醒我要先查什麼原因。")
        self.assertEqual([n["preferred"] for n in req["needs"]], ["Dots", "Dots"])
        self.assertNotIn("寄信", "".join(req["warnings"]))
        self.assertEqual(
            parse_goal("用 WorkBuddy 追蹤 IG")["needs"][0]["preferred"], "WorkBuddy"
        )
        self.assertEqual(
            parse_goal("把 GA4 交給 ChatGPT")["needs"][0]["preferred"], "ChatGPT"
        )
        self.assertEqual(
            parse_goal("交給 Muse 追蹤 IG 瀏覽")["needs"][0]["preferred"], "Muse"
        )
        req = parse_goal("用 Grok Bot 追蹤 X，IG 由 Muse 回報")
        self.assertEqual([n["preferred"] for n in req["needs"]], ["Grok Bot", "Muse"])

    def test_shared_metric_without_conflating_social_and_web(self):
        parsed = parse_goal("每天追蹤 Facebook、Instagram 和 Threads 的粉絲數")
        self.assertEqual(len(parsed["needs"]), 3)
        self.assertTrue(all(n["metrics"] == ["followers"] for n in parsed["needs"]))
        parsed = parse_goal("GA4 工作階段、IG 瀏覽量，請不要通知")
        self.assertEqual(by_kind(parsed)["ga4"]["metrics"], ["sessions"])
        self.assertFalse(parsed["notify"])

    def test_source_boundaries_and_unsupported_fields(self):
        parsed = parse_goal("每天看 Facebook/Instagram 粉絲和 X 瀏覽、追蹤人數")
        needs = by_kind(parsed)
        self.assertEqual(needs["facebook"]["metrics"], ["followers"])
        self.assertEqual(needs["x"]["metrics"], ["views", "followers"])
        self.assertEqual(
            by_kind(parse_goal("IG 的曝光、留言、讚數"))["instagram"]["metrics"],
            ["likes", "replies"],
        )
        self.assertTrue(parse_goal("IG 的曝光、留言、讚數")["warnings"])
        for text in ("只要 IG 的曝光", "Threads 的互動率", "GA4 只追蹤平均排名"):
            with self.subTest(text=text), self.assertRaises(Problem):
                parse_goal(text)

    def test_no_star_repo_confusion_or_invented_target(self):
        parsed = parse_goal("每週一 8點看 GitHub foo/bar、IG/X")
        self.assertEqual(by_kind(parsed)["github"]["target"], "foo/bar")
        self.assertEqual(set(by_kind(parsed)), {"github", "instagram", "x"})
        self.assertEqual(parse_goal("GitHub openai/codex 週報")["weekday"], 0)
        with self.assertRaises(Problem):
            parse_goal("看 https://github.com/openai/codex?token=example 的 stars")

    def test_comparisons_and_cadence(self):
        self.assertEqual(parse_goal("IG 比昨天少三成才通知")["drop_pct"], 30)
        self.assertEqual(parse_goal("IG 下滑 2 成提醒")["drop_pct"], 20)
        self.assertEqual(
            parse_goal("GA4 每天上午8點，提醒我和前兩週比較")["window_days"], 14
        )
        self.assertEqual(
            parse_goal("IG views every Monday at 7pm")["daily_at"], "19:00"
        )
        for text in (
            "IG 每隔兩天",
            "每天和每週二監控 IG",
            "IG 每週一、週五",
            "每週三、四看 IG",
        ):
            with self.subTest(text=text), self.assertRaises(Problem):
                parse_goal(text)

    def test_explicit_boundaries_and_time_zone(self):
        for text in (
            "不要用 Muse，追蹤 IG",
            "看 IG、不要追蹤 X",
            "請勿使用 Dots 讀取 GA4",
            "IG 每天晚上 8 點和下午 3 時",
            "IG 每週三中午十二點，低於 200 次才提醒我",
        ):
            with self.subTest(text=text), self.assertRaises(Problem):
                parse_goal(text)
        self.assertEqual(parse_goal("每天 UTC 08:30 IG 瀏覽")["timezone"], "UTC")
        self.assertEqual(
            parse_goal("Every day America/New_York at 8am, X followers")["timezone"],
            "America/New_York",
        )
        self.assertEqual(parse_goal("每天 8:00 追蹤 X，勿通知")["notify"], False)

    def test_implicit_metrics_and_social_data(self):
        request = parse_goal("每天比對網頁瀏覽量和搜尋曝光")
        self.assertEqual(by_kind(request)["ga4"]["metrics"], ["views"])
        self.assertEqual(by_kind(request)["gsc"]["metrics"], ["impressions"])
        self.assertEqual(
            parse_goal("Every day at 6 pm check website traffic")["daily_at"], "18:00"
        )
        self.assertEqual(
            parse_goal("每週一早上十點看 IG 和 X 的讚數，跌五成才通知我")["drop_pct"],
            50,
        )
        with self.assertRaises(Problem):
            parse_goal("每天看 IG 觸及成長 20% 時才通知我")

    def test_repo_url_and_google_targets(self):
        parsed = parse_goal(
            "每天 8am 看 https://github.com/openai/codex 的 stars 和 forks"
        )
        self.assertEqual(len(parsed["needs"]), 1)
        item = parsed["needs"][0]
        self.assertEqual(item["target"], "openai/codex")
        self.assertEqual(item["preferred"], "")
        self.assertEqual(item["metrics"], ["stars", "forks"])
        self.assertEqual(
            by_kind(parse_goal("追蹤 glanceapp/glance 星數"))["github"]["metrics"],
            ["stars"],
        )
        parsed = parse_goal(
            "每天查 GSC sc-domain:example.com 的 CTR 和平均排名、GA4 資源 12345 訪客"
        )
        gsc = by_kind(parsed)["gsc"]
        self.assertEqual(gsc["target"], "sc-domain:example.com")
        self.assertEqual(
            set(gsc["metrics"]), {"clicks", "ctr", "impressions", "position"}
        )
        self.assertEqual(by_kind(parsed)["ga4"]["target"], "12345")

    def test_unavailable_and_ambiguous(self):
        for text in (
            "",
            "請寄信給客戶",
            "觀察 GitHub stars",
            "GA4 每小時更新",
            "IG 25:65",
            "每天八點和九點查 X",
            "IG 掉 101% 通知",
            "每天看 IG @one 及 @two",
            "text example fox",
            "每天追蹤 Google Drive",
        ):
            with self.subTest(text=text), self.assertRaises(Problem):
                parse_goal(text)
        self.assertTrue(parse_goal("查 IG 和 YouTube")["warnings"])
        self.assertTrue(parse_goal("每週檢查 GA4 和銷售額")["warnings"])

    def test_structured_plan_validation(self):
        data = {"goal": "週會追蹤", "needs": [{"kind": "gsc", "metrics": ["ctr"]}]}
        parsed = validate_plan(data)
        self.assertEqual(validate_plan(parsed), parsed)
        self.assertEqual(parsed["goal"], data["goal"])
        self.assertEqual(
            set(parsed["needs"][0]["metrics"]), {"ctr", "clicks", "impressions"}
        )
        self.assertEqual(parsed["daily_at"], "08:00")
        for patch in (
            {"weekday": True},
            {"timezone": "unknown"},
            {"daily_at": "31:01"},
            {"window_days": 0},
            {"drop_pct": float("nan")},
            {"notify": "false"},
            {"needs": []},
            {"needs": [{"kind": "ga4", "metrics": ["unknown"]}]},
            {"needs": [{"kind": "instagram", "target": "https://example.com/"}]},
            {"needs": [{"kind": "ga4", "token": "x"}]},
            {"target": "x"},
        ):
            with self.subTest(patch=patch), self.assertRaises(Problem):
                validate_plan({**data, **patch})

    def test_host_cannot_inject_a_recommendation(self):
        original = parse_goal("IG 和 X 每天八點更新")
        forged = {"name": "Unverified", "verified": True, "target": "another-agency"}
        replay = {
            **original,
            "needs": [dict(n, recommendation=forged) for n in original["needs"]],
        }
        self.assertEqual(validate_plan(replay), original)
        self.assertIn("recommendation", replay["needs"][0])
        with self.assertRaises(Problem):
            validate_plan(
                {**replay, "needs": [{**replay["needs"][0], "secret": "sensitive"}]}
            )


def candidate(key, **changes):
    return {
        "id": key,
        "name": key,
        "kinds": ["instagram"],
        "metrics": ["views", "likes"],
        "verified": True,
        "authorized": True,
        "automatic": True,
        "cost": 0,
        "priority": 1,
        "target": "@sample",
        **changes,
    }


class MatchingTest(unittest.TestCase):
    def setUp(self):
        self.need = parse_goal("IG @sample 的瀏覽與按讚")["needs"][0]

    def test_reject_wrong_scope(self):
        options = [
            candidate("else", target="@other"),
            candidate("partial", metrics=["likes"]),
            candidate("not-ig", kinds=["x"]),
            candidate("manual", automatic=False),
        ]
        self.assertIsNone(recommend(self.need, options)["selected"])

    def test_no_silent_agent_swap_or_account_guessing(self):
        need = {**self.need, "preferred": "Meta Muse"}
        self.assertIsNone(recommend(need, [candidate("Dots")])["selected"])
        options = [candidate("muse", priority=3), candidate("Dots")]
        self.assertEqual(recommend(need, options)["selected"], "muse")
        self.assertIsNone(
            recommend(
                {**self.need, "target": ""},
                [candidate("A"), candidate("B", target="@another")],
            )["selected"]
        )

    def test_prefer_usable_then_verified_then_cost(self):
        options = [
            candidate("A", authorized=False),
            candidate("B", verified=False),
            candidate("C", cost=None),
            candidate("D", priority=10),
        ]
        selected = recommend(self.need, options)
        self.assertEqual(selected["selected"], "D")
        self.assertEqual(set(selected["alternatives"]), {"A", "B", "C"})
        pending = recommend(self.need, options[:1])
        self.assertEqual(pending["selected"], "A")
        self.assertIn("授權", pending["reason"])
