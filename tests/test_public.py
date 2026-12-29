import unittest
from datetime import UTC, date, datetime
from unittest.mock import patch
from urllib.parse import unquote

from board import public, zones
from board.connectors import ConnectorError
from board.planner import parse_goal, title, validate_plan
from board.spec import Problem

NOW = datetime(2026, 12, 28, 4, tzinfo=UTC)


def found(goal):
    return [(n["kind"], n["target"]) for n in parse_goal(goal)["needs"]]


class Names(unittest.TestCase):
    def test_names_are_read_in_four_languages(self):
        for goal, expected in {
            "每天看維基百科「台灣」和「日本」": [("wikipedia", "zh:台灣"), ("wikipedia", "zh:日本")],
            "台積電的維基百科瀏覽量": [("wikipedia", "zh:台積電")],
            "ウィキペディアの東京タワーの閲覧数を毎日見たい": [("wikipedia", "ja:東京タワー")],
            "How popular is Taylor Swift on Wikipedia?": [("wikipedia", "en:Taylor Swift")],
            "https://zh.wikipedia.org/wiki/%E5%8F%B0%E7%81%A3": [("wikipedia", "zh:台灣")],
            "Show me Wikipedia traffic for Taiwan weekly": [("wikipedia", "en:Taiwan")],
            "compare react, vue and svelte npm downloads": [("npm", "react"), ("npm", "vue"), ("npm", "svelte")],
            "https://www.npmjs.com/package/@tanstack/react-query": [("npm", "@tanstack/react-query")],
            "PyPI requests downloads every Monday": [("pypi", "requests")],
            "track facebook/react": [("github", "facebook/react")],
            "每天看 npm react 下載量和 GitHub facebook/react 的星數": [("github", "facebook/react"), ("npm", "react")],
        }.items():
            with self.subTest(goal=goal):
                self.assertEqual(found(goal), expected)

    def test_a_platform_name_with_a_slash_is_not_a_repository(self):
        self.assertEqual(found("看 iOS/Android 網站流量"), [("ga4", "")])

    def test_missing_name_and_unsupported_platform_explain_what_works(self):
        with self.assertRaisesRegex(Problem, "npm react"):
            parse_goal("npm")
        with self.assertRaisesRegex(Problem, "YouTube.*維基百科"):
            parse_goal("my YouTube subscribers")

    def test_same_platform_can_hold_several_public_pages(self):
        plan = parse_goal("compare react and vue npm downloads")
        self.assertEqual(title(plan["needs"]), "react · vue")
        plan["needs"].append(plan["needs"][0])
        with self.assertRaises(Problem):
            validate_plan(plan)

    def test_metrics_before_the_project_and_everyday_wording(self):
        plan = parse_goal("Show stars and forks of astral-sh/uv, and tell me if stars drop 20%")
        self.assertEqual(plan["needs"][0]["metrics"], ["stars", "forks"])
        self.assertTrue(plan["notify"])
        self.assertEqual(plan["drop_pct"], 20)
        kinds = [k for k, _ in found("Are my Instagram and website visits going up?")]
        self.assertEqual(kinds, ["instagram", "ga4"])
        report = parse_goal("週次の検索クリック数とサイト訪問者数を見たい")
        self.assertEqual(report["weekday"], 0)
        self.assertEqual([n["kind"] for n in report["needs"]], ["gsc", "ga4"])


class Readings(unittest.TestCase):
    def read(self, kind, target, answers):
        def answer(url):
            decoded = unquote(url)
            for part, value in answers.items():
                if part in decoded:
                    if isinstance(value, Exception):
                        raise value
                    return value
            raise self.failureException(f"Unexpected public source URL: {url}")

        public._article.cache_clear()
        with patch.object(public, "_once", side_effect=answer):
            return public.FETCH[kind](target, NOW)

    def test_npm_leaves_out_days_that_are_not_counted_yet(self):
        days = [{"day": "2026-12-25", "downloads": 9}, {"day": "2026-12-26", "downloads": 0}]
        rows = self.read("npm", "react", {"react": {"downloads": days}})
        self.assertEqual(rows, {date(2026, 12, 25): {"downloads": 9}})

    def test_wikipedia_follows_a_redirect(self):
        page = {"query": {"pages": [{"title": "臺灣"}]}}
        views = {"items": [{"timestamp": "2026122600", "views": 5}]}
        rows = self.read("wikipedia", "zh:台灣", {"w/api.php": page, "/臺灣/": views})
        self.assertEqual(rows[date(2026, 12, 26)], {"views": 5})

    def test_only_a_missing_name_stops_creation(self):
        need = [{"kind": "npm", "target": "reactt"}]
        gone = ConnectorError("gone", 404)
        with patch.object(public, "_once", side_effect=gone), self.assertRaisesRegex(Problem, "reactt"):
            public.verify(need, NOW)
        with patch.object(public, "_once", side_effect=ConnectorError("offline")):
            public.verify(need, NOW)

    def test_a_short_limit_is_retried(self):
        answers = [ConnectorError("busy", 429), {"ok": 1}]
        with patch.object(public, "_once", side_effect=answers), patch.object(public.time, "sleep"):
            self.assertEqual(public._request("https://example.test"), {"ok": 1})


class Zones(unittest.TestCase):
    def test_local_zone_is_usable(self):
        zones.local.cache_clear()
        self.addCleanup(zones.local.cache_clear)
        with patch.dict("os.environ", TZ="America/New_York"):
            self.assertEqual(zones.local(), "America/New_York")
        zones.local.cache_clear()
        with patch.dict("os.environ", TZ=""):
            self.assertTrue(zones.valid(zones.local()))
        self.assertFalse(zones.valid("Mars/Base"))
