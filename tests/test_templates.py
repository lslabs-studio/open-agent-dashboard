"""Real loopback owner flows, without calling any upstream."""
import json
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from zipfile import ZipFile

import preview
from board import automation, layouts
from board.core import Relay
from tests import test_consent as forms


class FrontendKitTest(unittest.TestCase):
    def test_each_template_has_an_independent_name_and_aliases(self):
        views = layouts.VIEWS
        self.assertEqual(len({v["title"] for v in views.values()}), 9)
        for key, meta in views.items():
            self.assertNotIn(meta["title"], meta["inspired"] + [meta["reference"]])
            for syntax in ("use {} style".format(meta["title"]), "用{}版面".format(meta["cn"]),
                           "{}スタイル".format(meta["ja"])):
                goal, style = layouts.presentation("每天看 IG，" + syntax)
                self.assertEqual((goal, style), ("每天看 IG", layouts.normalize({"view": key})))

    def test_reference_names_select_each_view(self):
        self.assertEqual(len({v["reference"] for v in layouts.VIEWS.values()}), 9)
        for key, meta in layouts.VIEWS.items():
            for syntax in ["用{}版面", "use {} style"]:
                goal, layout = layouts.presentation("每天看 IG，" + syntax.format(meta["reference"]))
                self.assertEqual(goal, "每天看 IG")
                self.assertEqual(layout, layouts.normalize({"view": key}))

    def test_frontend_pack_is_self_contained(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "kit.zip"
            preview.frontend(target, [{"title": "測試資料"}])
            with ZipFile(target) as kit:
                self.assertIsNone(kit.testzip())
                self.assertIn("assets/locale.js", kit.namelist())
                self.assertIn("LICENSE", kit.namelist())
                self.assertIn("FONTS.txt", kit.namelist())
                self.assertNotIn(b"/static/", kit.read("index.html"))
                self.assertIn("測試資料", kit.read("data.js").decode())
                for key in layouts.VIEWS:
                    config = json.loads(kit.read(f"layouts/{key}.json"))
                    self.assertEqual(config, layouts.normalize({"view": key}))
                    self.assertNotIn("測試資料", json.dumps(config, ensure_ascii=False))
                    self.assertIn(f'data-initial="{key}"', kit.read(f"{key}.html").decode())
                self.assertFalse(any(f.endswith((".py", ".db", ".env")) for f in kit.namelist()))


class TemplateTest(unittest.TestCase):
    setUp = forms.ConsentTest.setUp
    req = forms.ConsentTest.req
    admin = forms.ConsentTest.admin
    submit = forms.ConsentTest.submit
    goal = "每天早上八點看 IG 瀏覽量"

    def test_fixture_preserves_weekly_scenario_but_has_independent_daily_moves(self):
        sample = self.r.read(automation.sample(self.r)["id"])
        weeks, moves = [], set()
        for metric in sample["metrics"]:
            values = [point["value"] for point in metric["points"]]
            self.assertEqual(len(values), 28)
            weeks.append(tuple(sum(values[i:i + 7]) for i in range(0, 28, 7)))
            moves.add(tuple(b > a for a, b in pairwise(values)))
        self.assertCountEqual(weeks, [
            (9228, 9248, 9263, 6674),
            (64662, 64805, 64920, 72745),
            (27614, 27675, 27722, 26349),
        ])
        self.assertEqual(len(moves), 3)

    def test_catalog_and_automatic_choices(self):
        catalog = self.r.catalog()["templates"]
        self.assertGreaterEqual(len(catalog["presets"]), 24)
        for key, preset in catalog["presets"].items():
            self.assertTrue(preset["inspired"])
            choice = self.admin("propose", {"goal": self.goal, "layout": {"templates": [key]}})
            self.assertEqual(choice["layout"]["blocks"], preset["blocks"])
        for goal, template in [(self.goal, "social"), ("每天八點看搜尋點擊", "search"),
                               ("每天看 GitHub octocat/Hello-World 的星數", "repo")]:
            proposed = self.admin("propose", {"goal": goal})
            self.assertEqual(proposed["layout"]["templates"], [template])
        self.assertFalse(self.r.boards()["boards"])

    def test_board_views_and_legacy_layouts(self):
        catalog = self.r.catalog()["templates"]
        views = catalog["views"]
        self.assertEqual(set(views), {
            "growth", "analytics", "signal", "flow", "journal", "calendar", "rank", "changes", "wall",
        })
        for name, meta in views.items():
            preset = catalog["presets"][meta["starter"]]
            self.assertEqual(preset["view"], name)
            body = {"goal": self.goal, "layout": {"view": name, "templates": ["activity", "social"]}}
            chosen = self.admin("propose", body)["layout"]
            self.assertEqual(chosen["view"], name)
            self.assertEqual(len(chosen["blocks"]), 5)
        for preset in catalog["presets"].values():
            self.assertIn(preset["view"], views)
        base = self.admin("automate", {"goal": self.goal})
        key = base["id"]
        custom = {"templates": ["activity"], "blocks": ["days"], "wide": ["days"], "view": "journal"}
        self.admin(f"boards/{key}/revise", {"layout": custom})
        self.assertEqual(Relay(self.r.home).read(key)["layout"], custom)
        for invalid in ("mono", "", None, [], "<img>"):
            self.req(f"/api/boards/{key}/revise",
                     {"layout": {**custom, "view": invalid}}, True, expect=400)
        self.assertEqual(self.r.recipe(key)["layout"], custom)

    def test_describe_visual_style_cannot_add_data_sources_or_reschedule(self):
        original = self.admin("propose", {"goal": self.goal})
        for label, style in (("流量分析", "analytics"), ("數據週報", "journal"),
                             ("Grafana", "signal"), ("全景指標牆", "wall"), ("Plausible", "analytics")):
            goal = f"{self.goal}，用{label}風格"
            plan = self.admin("propose", {"goal": goal})
            self.assertEqual(plan["layout"]["view"], style)
            self.assertEqual(plan["needs"], original["needs"])
            self.assertEqual(plan["daily_at"], original["daily_at"])
            self.assertEqual(plan["weekday"], original["weekday"])
        borrowed = self.admin("propose", {"goal": self.goal + "，用 Midday 版面，搭配 Plausible 和 Grafana"})
        self.assertEqual(borrowed["layout"]["view"], "journal")
        self.assertEqual(borrowed["layout"]["templates"], ["social", "watch"])
        task = self.admin("automate", {"goal": self.goal})
        mixed = self.admin("automate", {
            "goal": f"{self.goal}，用 Grafana 版面，搭配「社群對照」和「活躍日曆」。"
        })
        self.assertEqual(mixed["id"], task["id"])
        self.assertEqual(task["automation"]["version"], mixed["automation"]["version"])
        self.assertEqual(mixed["layout"]["view"], "signal")
        self.assertEqual(mixed["layout"]["templates"], ["social", "activity"])
        self.assertEqual(len(mixed["layout"]["blocks"]), 5)
        self.assertEqual(self.r.read(task["id"])["layout"], mixed["layout"])
        self.assertEqual(self.r.recipe(task["id"])["layout"], mixed["layout"])

    def test_style_hints_require_an_explicit_cue_and_defer_to_custom_layout(self):
        cli = self.admin("propose", {"goal": self.goal + "，用監控中心版面", "layout": {"view": "flow"}})
        self.assertEqual(cli["layout"]["view"], "flow")
        repo = self.admin("propose", {"goal": "每天看 GitHub grafana/grafana 的星數"})
        self.assertEqual(repo["layout"]["templates"], ["repo"])
        self.assertNotEqual(repo["layout"]["view"], "signal")
        for goal in ["每天用流量分析版面看 IG 瀏覽量", "用數據週報風格幫我每天看 IG 瀏覽量"]:
            plan = self.admin("propose", {"goal": goal})
            self.assertEqual([n["kind"] for n in plan["needs"]], ["instagram"])
            self.assertIsNone(plan["weekday"])
        alert = self.admin("propose", {"goal": self.goal + "，週比跌兩成才提醒"})
        self.assertEqual(alert["layout"]["view"], "changes")

    def test_excluded_styles_and_multiple_hints_do_not_become_sources(self):
        original = self.admin("propose", {"goal": self.goal})
        cases = (
            ("，不用 Grafana 版面", original["layout"]["view"]),
            ("，不要用流量分析風格，改用 Midday 版面", "journal"),
            ("，不用數據週報版面，改用 Grafana 版面", "signal"),
            ("，用 Midday 版面，不要搭配 Grafana", "journal"),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                plan = self.admin("propose", {"goal": self.goal + text})
                self.assertEqual(plan["needs"], original["needs"])
                self.assertEqual(plan["weekday"], original["weekday"])
                self.assertEqual(plan["layout"]["view"], expected)
                if expected == "journal":
                    self.assertEqual(plan["layout"]["templates"], ["report"])

    def test_composition_persists_without_new_job_or_changed_schedule(self):
        base = self.admin("automate", {"goal": self.goal})
        mix = {"templates": ["pulse", "activity"], "wide": ["heat"], "blocks": ["heat", "hero"]}
        url = self.admin("welcome")["url"]
        self.submit(url, {"goal": self.goal, "layout": json.dumps(mix)})
        self.assertEqual(len(self.r.boards()["boards"]), 1)
        bid = base["id"]
        saved = Relay(self.r.home).read(bid)
        self.assertEqual(saved["layout"], mix)
        self.assertEqual(saved["automation"]["version"], base["automation"]["version"])
        self.assertEqual(self.r.recipe(bid)["layout"], mix)
        self.assertEqual(self.admin("automate", {"goal": self.goal})["layout"], mix)
        updated = self.admin("boards/" + bid + "/revise", {"layout": {"templates": ["pulse", "activity"]}})
        blocks = updated["layout"]["blocks"]
        self.assertEqual(len(set(blocks)), len(blocks))
        self.assertTrue({"hero", "heat"} <= set(blocks))
        self.assertEqual(updated["automation"]["version"], base["automation"]["version"])
        _, headers = self.submit(base["setup_url"], {"action": "edit_layout"})
        self.submit(headers["Location"], {"action": "layout", "layout": "auto"})
        self.assertEqual(self.r.read(bid)["layout"]["templates"], ["social"])

    def test_bad_compositions_do_not_create_any_board(self):
        for layout in [[], {}, "raw html", {"templates": ["<js>"]}, {"templates": ["pulse", "pulse"]},
                       {"templates": ["pulse"], "blocks": ["<script>"]}, {"templates": [None]},
                       {"templates": ["pulse"], "blocks": ["hero"], "wide": ["heat"]},
                       {"templates": ["pulse"], "css": "url(https://example.org)"}]:
            self.req("/api/automate", {"goal": self.goal, "layout": layout}, True, expect=400)
        self.submit(self.admin("welcome")["url"], {"goal": self.goal, "layout": "{"}, 400)
        self.assertFalse(self.r.boards()["boards"])

    def test_setup_is_needed_for_shared_edits(self):
        b = self.admin("automate", {"goal": self.goal})
        _, h = self.req(b["url"], expect=303)
        cookie = {"Cookie": h["Set-Cookie"].split(";")[0]}
        path = "/api/boards/" + b["id"]
        self.assertIn("layout", self.req(path, headers=cookie)[0])
        self.req(path + "/revise", {"layout": "auto"}, headers=cookie, expect=401)
        self.assertNotIn("<script", self.req(b["setup_url"])[0])
        _, header = self.submit(b["setup_url"], {"action": "edit_layout"})
        self.assertIn("studio.js", self.req(header["Location"])[0])
        self.submit(header["Location"], {"action": "pause"}, 400)
        self.submit(header["Location"], {"action": "layout", "layout": "auto"}, 403)
        self.assertIn("studio.js", self.req(self.admin("welcome")["url"])[0])
