"""End-to-end loopback acceptance. Run after uv sync with a Playwright-capable Python."""

import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlsplit

from playwright.sync_api import expect, sync_playwright

from board import connectors, httpd, public
from board.core import Relay
from tests import open_browser

ROOT = Path(__file__).resolve().parents[1]


def wikipedia(url):
    if urlsplit(url).path == "/w/api.php":
        title = parse_qs(urlsplit(url).query)["titles"][0]
        return {"query": {"pages": [{"title": title}]}}
    if url.startswith("https://wikimedia.org/api/rest_v1/metrics/pageviews/"):
        return {"items": [{"timestamp": url.rsplit("/", 1)[1] + "00", "views": 123}]}
    raise AssertionError("Unexpected public source in offline browser test")


class SetupFlow(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.check_output(
            [sys.executable, "open_agent_dashboard.py", *args],
            cwd=ROOT,
            env=self.env,
            timeout=30,
            encoding="utf-8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).strip()

    def stop(self, http, server):
        self.invoke("stop")
        http.join(timeout=5)
        self.assertFalse(http.is_alive(), "Temporary background service did not stop")
        server.server_close()
        self.assertEqual(self.invoke("status"), "Stopped")

    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=tmp, OPEN_AGENT_DASHBOARD_TOKEN=""))
        for key in ("OPEN_AGENT_DASHBOARD_KEY_HOME", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GITHUB_TOKEN"):
            os.environ.pop(key, None)
        # The detached process escaped tests.__init__'s offline mocks. Keep a
        # real loopback server, scheduler and CLI with local provider responses.
        self.enterContext(patch.object(public, "_once", side_effect=wikipedia))
        self.enterContext(patch.object(connectors, "_request", return_value={
            "private": False, "stargazers_count": 311, "forks_count": 17, "open_issues_count": 5,
        }))
        relay = Relay(Path(tmp), 0)
        server = self.enterContext(httpd.create_server(relay, 0))
        relay.origin = f"http://127.0.0.1:{server.server_port}"
        self.env = dict(os.environ, OPEN_AGENT_DASHBOARD_PORT=str(server.server_port))
        done = threading.Event()
        jobs = threading.Thread(target=httpd.work, args=(relay, done), daemon=True)
        jobs.start()
        self.addCleanup(jobs.join, 5)
        self.addCleanup(relay.wake.set)
        self.addCleanup(done.set)
        http = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
        http.start()
        self.addCleanup(http.join, 5)
        self.addCleanup(server.shutdown)
        self.link = self.invoke("welcome", "--no-browser")
        self.addCleanup(self.stop, http, server)
        self.report = Path(tmp) / "daily.csv"
        today = (datetime.now(UTC) + timedelta(hours=8)).date()
        self.report.write_text(
            "日期,瀏覽數\n"
            + "".join(
                f"{today - timedelta(days=i)},{100 if i > 7 else 70}\n"
                for i in range(28, 0, -1)
            ),
            encoding="utf-8",
        )
        tools = self.enterContext(sync_playwright())
        self.browser = open_browser(tools)
        self.addCleanup(self.browser.close)

    def check_layout(self, page, stage):
        self.assertIn("OpenAgent Dashboard", page.title())
        self.assertIn("OpenAgent Dashboard", page.inner_text(".brand"))
        for width in (320, 360, 1200):
            page.set_viewport_size({"width": width, "height": 860})
            self.assertTrue(page.is_visible(".brand span"), width)
            self.assertLessEqual(page.locator(".brand").bounding_box()["height"], 44, width)
            if stage != "dashboard":
                self.assertLessEqual(page.locator("header").bounding_box()["height"], 70, width)
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            )
            if os.getenv("OPEN_AGENT_DASHBOARD_UI_CAPTURE"):
                page.screenshot(
                    path=ROOT / "__pycache__" / f"{stage}-{width}.png", full_page=True
                )

    def test_phone_preview_fits_before_explicit_zoom(self):
        page = self.browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
        page.set_default_timeout(6000)
        page.goto(self.link)
        page.locator('#template-gallery [data-template="pulse"]').tap()
        page.locator("#st-switch").tap()
        page.locator(".st-zoom-in").tap()
        box = page.locator(".st-zoom")
        expect(box).to_be_visible()
        self.assertTrue(box.evaluate("el=>el.scrollWidth<=el.clientWidth"))
        screen = box.locator(".st-screen")
        fit = screen.bounding_box()["width"]
        self.assertLessEqual(fit, 320)
        action = box.get_by_role("button", name="放大示範圖")
        action.tap()
        self.assertGreater(screen.bounding_box()["width"], fit * 2)
        self.assertTrue(box.evaluate("el=>el.scrollWidth<=el.clientWidth"))
        box.get_by_role("button", name="下一張").tap()
        expect(box.locator("strong")).to_have_text("流量分析")
        self.assertLessEqual(screen.bounding_box()["width"], 320)
        box.get_by_role("button", name="選用此版面").tap()
        expect(box).to_have_count(0)
        expect(page.locator(".st-current b")).to_have_text("流量分析")
        self.assertEqual(page.get_by_label("追蹤需求").input_value(), "")

    def test_owner_combines_templates_and_changes_shared_layout(self):
        page = self.browser.new_page(viewport={"width": 1220, "height": 880})
        page.set_default_timeout(8000)
        page.goto(self.link)
        expect(page.locator("#template-gallery .st-poster")).to_have_count(9)
        page.locator(".goal-example").first.click()
        self.assertIn("每天", page.get_by_label("追蹤需求").input_value())
        page.locator('#template-gallery [data-template="pulse"]').click()
        page.locator(".st-zoom-in").click()
        expect(page.locator(".st-zoom")).to_be_visible()
        page.keyboard.press("Escape")
        page.locator('dialog [data-style-key="wall"]').click()
        page.locator('dialog [data-template="activity"]').click()
        expect(page.locator(".st-composer .st-item")).to_have_count(6)
        page.get_by_role("button", name="設為全寬 · 每日熱度").click()
        page.get_by_role("button", name="上移 · 每日熱度").click()
        page.get_by_role("button", name="隱藏 · 漲跌排行").click()
        page.get_by_role("button", name="選用組合").click()
        page.get_by_label("追蹤需求").fill("每天八點追蹤 IG 的瀏覽量")
        page.get_by_role("button", name="建立看板").click()
        page.wait_for_url("**/setup/*")
        self.assertEqual(page.locator("script").count(), 0)
        viewer = page.get_by_role("link", name="查看看板").get_attribute("href")
        view = self.browser.new_page()
        view.goto(viewer)
        cards = view.locator("#layout-widgets .wd-card")
        expect(cards).to_have_count(5)
        expect(view.locator("body")).to_have_attribute("data-view", "wall")
        self.assertEqual(cards.nth(1).get_attribute("data-block"), "heat")
        self.assertIn("wd-wide", cards.nth(1).get_attribute("class"))
        self.assertNotIn("搜尋點擊",view.locator("#layout-widgets").inner_text())
        page.locator(".steps").get_by_role("link", name="完成", exact=True).click()
        page.get_by_role("button", name="編輯看板模板").click()
        page.get_by_role("button", name="清空選擇").click()
        page.locator('dialog [data-template="search"]').click()
        page.get_by_role("button", name="儲存共用版面").click()
        page.wait_for_url("**/setup/*")
        view.reload()
        expect(view.locator("#layout-tools")).to_contain_text("搜尋洞察")
        expect(cards).to_have_count(3)

    def test_home_and_board_round_trip_on_desktop_and_phone(self):
        page = self.browser.new_page()
        page.set_default_timeout(8000)
        failures = []
        page.on("response", lambda res: failures.append(res.url) if res.status >= 400 else None)
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.goto(self.link)
        for width in (1280, 390, 320):
            page.set_viewport_size({"width": width, "height": 800})
            page.get_by_role("button", name="先看示範").click()
            page.wait_for_url("**/b/*")
            expect(page.locator("#name")).to_have_text("搜尋與社群週報")
            page.locator(".brand").click()
            page.wait_for_url("**/welcome/*")
            page.get_by_role("link", name="查看看板").click()
            page.wait_for_url("**/b/*")
            if width < 980:
                page.locator("#open-rail").click()
            page.get_by_role("link", name="新增看板").click()
            page.wait_for_url("**/welcome/*")
            expect(page.get_by_label("追蹤需求")).to_be_visible()
        page.get_by_role("button", name="先看示範").click()
        page.wait_for_url("**/b/*")
        page.go_back()
        expect(page.get_by_label("追蹤需求")).to_be_visible()
        page.get_by_role("button", name="先看示範").click()
        page.wait_for_url("**/b/*")
        self.assertEqual(failures, [])

    def test_a_dropped_first_read_recovers_without_a_long_blank_page(self):
        page = self.browser.new_page(viewport={"width": 390, "height": 800})
        page.goto(self.link)
        page.route("**/api/boards", lambda route: route.abort(), times=1)
        page.get_by_role("button", name="先看示範").click()
        page.wait_for_url("**/b/*")
        expect(page.locator("#notice")).to_contain_text("無法讀取看板")
        page.locator("#open-rail").click(timeout=6000)
        expect(page.locator("#name")).to_have_text("搜尋與社群週報")

    def test_language_follows_the_owner_and_keeps_the_request(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 820})
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(self.link)
        expected = {
            "en": ("What do you want to track?", "Create dashboard", "New dashboard", "Search and social"),
            "ja": ("何を追跡しますか？", "ボードを作成", "新しいボード", "検索と SNS の週報"),
            "zh-CN": ("想追踪什么？", "创建看板", "新建看板", "搜索与社交媒体周报"),
            "zh-TW": ("想追蹤什麼？", "建立看板", "新增看板", "搜尋與社群週報"),
        }
        for lang, (heading, create, new, title) in expected.items():
            page.locator("#goal").fill("每天看 X 的瀏覽量")
            page.locator("#page-lang").select_option(lang)
            expect(page.locator("h1")).to_have_text(heading)
            self.assertTrue(page.title().startswith(heading))
            expect(page.locator("#goal")).to_have_value("每天看 X 的瀏覽量")
            expect(page.get_by_role("button", name=create)).to_be_visible()
            page.locator("#goal").fill("")
            page.locator(".goal-example").first.click()
            self.assertTrue(page.locator("#goal").input_value())
            page.locator("#goal").fill("GitHub supabase/supabase")
            page.locator(".compose form button").click()
            page.wait_for_url("**/b/*")
            expect(page.locator("#name")).to_have_text(title)
            expect(page.locator("#new-board")).to_have_text(new)
            self.assertEqual(page.locator("#page-lang").input_value(), lang)
            page.locator(".brand").click()
            page.wait_for_url("**/welcome/*")
            expect(page.locator("h1")).to_have_text(heading)
        # Example text follows the language. A board switch keeps the reader on the board.
        page.locator(".goal-example").first.click()
        page.locator("#page-lang").select_option("en")
        expect(page.locator("#goal")).to_have_value(
            'Every day at 08:00, show Wikipedia views for "Artificial intelligence" and "Machine learning"'
        )
        page.locator(".compose form button").click()
        page.wait_for_url("**/b/*")
        page.locator("#page-lang").select_option("ja")
        expect(page.locator("#new-board")).to_have_text("新しいボード")
        page.wait_for_timeout(400)
        expect(page.locator("dialog[open]")).to_have_count(0)
        self.assertFalse(errors)

    def test_owner_titles_are_never_translated(self):
        page = self.browser.new_page()
        page.set_default_timeout(8000)
        page.goto(self.link)
        page.get_by_label("追蹤需求").fill("每天八點追蹤 IG 的瀏覽量")
        page.get_by_role("button", name="建立看板").click()
        page.wait_for_url("**/setup/*")
        self.assertEqual(page.locator("script").count(), 0)
        page.get_by_role("link", name="查看看板").click()
        page.wait_for_url("**/b/*")
        page.locator("footer .board-settings").click()
        page.wait_for_url("**/setup/*")
        page.go_back()
        page.locator(".brand").click()
        page.wait_for_url("**/welcome/*")
        expect(page.locator(".board-label")).to_contain_text("已連結 0/1")
        # Match a dictionary entry on purpose.
        title = page.locator(".board-label [data-user]")
        original = title.inner_text()
        page.route("**/welcome/*", lambda route: route.fulfill(
            response=(res := route.fetch()), body=res.text().replace(f"<span data-user>{original}", "<span data-user>搜尋點擊")
        ))
        page.locator("#page-lang").select_option("en")
        expect(page.locator("h1")).to_have_text("What do you want to track?")
        expect(title).to_have_text("搜尋點擊")
        expect(page.get_by_role("link", name="Continue setup 搜尋點擊")).to_be_visible()
        page.unroute("**/welcome/*")
        page.get_by_role("button", name="View sample").click()
        page.wait_for_url("**/b/*")
        expect(page.locator("#boards option")).to_have_count(2)
        self.assertCountEqual(page.locator("#boards option").all_inner_texts(), ["Search and social", original])

    def create(self, page, goal):
        page.goto(self.link)
        page.get_by_label("追蹤需求").fill(goal)
        page.get_by_role("button", name="建立看板").click()

    def check_step(self, page, position, heading):
        """Every setup page says where you are and shows one main action without scrolling."""
        expect(page.locator(".kicker")).to_have_text(position)
        expect(page.locator("h1")).to_have_text(heading)
        self.assertEqual(page.locator("script").count(), 0)
        expect(page.locator('[aria-current="step"]')).to_have_count(1)
        for width in (320, 390, 1200):
            page.set_viewport_size({"width": width, "height": 640})
            self.assertLessEqual(page.locator("header").bounding_box()["height"], 70, width)
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width)
            action = page.locator(".dock .primary")
            expect(action).to_have_count(1)
            for end in (0, 99999):
                page.evaluate("y=>scrollTo(0,y)", end)
                box = action.bounding_box()
                self.assertGreaterEqual(box["height"], 44)
                self.assertGreaterEqual(box["y"], 0)
                self.assertLessEqual(box["y"] + box["height"], 640, (width, end))
        page.evaluate("scrollTo(0,0)")

    def connect_csv(self, page):
        page.get_by_label("使用報表檔（CSV）").check()
        page.get_by_role("button", name="下一步").click()
        page.get_by_label("CSV 檔的完整路徑").fill(f'"{self.report}"')
        page.get_by_role("button", name="連結這個檔案").click()

    def check_empty_dashboard_resume(self, page):
        """Every Studio view should lead back to the same unfinished setup step."""
        page.get_by_role("link", name="查看看板").click()
        resume = page.locator("#resume")
        expect(resume).to_contain_text("已連結 0 / 3")
        for width in (320, 1200):
            page.set_viewport_size({"width": width, "height": 800})
            for view in ("growth", "analytics", "signal", "flow", "journal", "calendar", "rank", "changes", "wall"):
                page.evaluate("v=>window.DashboardStudio.pick(v)", view)
                expect(resume.get_by_role("link", name="繼續設定")).to_be_visible()
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (width, view))
        resume.get_by_role("link", name="繼續設定").click()
        expect(page.locator("h1")).to_have_text("連結 Instagram")

    def test_social_journey_none_partial_all_and_returning(self):
        page = self.browser.new_page()
        page.set_default_timeout(9000)
        failures = []
        page.on("response", lambda res: failures.append(res.url) if res.status >= 400 else None)
        page.on("pageerror", lambda error: failures.append(str(error)))
        self.create(page, "每天早上八點看 Instagram、Threads 和 X 的瀏覽量")
        self.check_step(page, "第 2 步，共 5 步", "連結 Instagram")
        expect(page.get_by_role("status")).to_contain_text("看板已經建立")
        self.check_empty_dashboard_resume(page)

        # Skip one, link the next with the keyboard, then see a partial dashboard.
        page.get_by_role("link", name="稍後再做").click()
        self.check_step(page, "第 3 步，共 5 步", "連結 Threads")
        page.get_by_label("使用報表檔（CSV）").focus()
        page.keyboard.press("Space")
        page.keyboard.press("Enter")
        self.check_step(page, "第 3 步，共 5 步", "連結 Threads")
        page.get_by_label("CSV 檔的完整路徑").fill(str(self.report))
        page.keyboard.press("Enter")
        self.check_step(page, "第 4 步，共 5 步", "連結 X")
        expect(page.get_by_role("status")).to_contain_text("已連結 1／3")
        page.go_back()
        expect(page.locator("h1")).to_contain_text("Threads")
        page.go_forward()
        page.get_by_role("link", name="稍後再做").click()
        self.check_step(page, "第 5 步，共 5 步", "看板可以用了，還有 2 個來源沒連結")
        page.get_by_role("link", name="查看看板").click()
        resume = page.locator("#resume")
        expect(resume).to_contain_text("已連結 1 / 3")
        expect(resume).to_contain_text("Instagram、X")
        self.assertEqual(failures, [])

        # Close the browser, return through the start page and finish the rest.
        context = page.context
        page.close()
        context.close()
        page = self.browser.new_page()
        page.set_default_timeout(9000)
        page.goto(self.invoke("welcome", "--no-browser"))
        expect(page.locator(".board-label")).to_contain_text("已連結 1/3")
        page.get_by_role("link", name="繼續設定").click()
        expect(page.locator("h1")).to_have_text("連結 Instagram")
        self.connect_csv(page)
        expect(page.locator("h1")).to_have_text("連結 X")
        self.connect_csv(page)
        self.check_step(page, "第 5 步，共 5 步", "設定完成")
        page.get_by_role("link", name="查看看板").click()
        expect(page.locator("#counts")).to_have_text("已就緒 3 / 3", timeout=14000)
        expect(resume := page.locator("#resume")).to_be_hidden()
        self.assertEqual(resume.locator("a").count(), 0)

    def test_search_journey_without_google_setup(self):
        page = self.browser.new_page()
        page.set_default_timeout(9000)
        self.create(page, "每天早上八點追蹤搜尋點擊，週比下降 20% 通知我")
        self.check_step(page, "第 2 步，共 4 步", "連結 Google Search Console")
        page.get_by_role("button", name="下一步").click()
        expect(page.locator("code")).to_have_text(re.compile("/oauth/callback$"))
        page.get_by_label("Client ID").fill("wrong")
        page.get_by_label("Client secret").fill("GOCSPX-only-a-test")
        page.get_by_role("button", name="儲存並繼續").click()
        page.get_by_role("link", name="返回設定，重新嘗試").click()
        page.get_by_label("Client ID").fill("123-test.apps.googleusercontent.com")
        page.get_by_label("Client secret").fill("GOCSPX-only-a-test")
        page.get_by_role("button", name="儲存並繼續").click()
        expect(page.get_by_role("link", name="連結 Google")).to_be_visible()
        page.get_by_role("link", name="上一步").click()
        self.report.write_text(
            self.report.read_text(encoding="utf-8").replace("瀏覽數", "點擊"), encoding="utf-8"
        )
        self.connect_csv(page)
        self.check_step(page, "第 3 步，共 4 步", "選擇提醒方式")
        page.get_by_role("button", name="只存到本機").click()
        self.check_step(page, "第 4 步，共 4 步", "設定完成")

    def test_public_wikipedia_opens_directly(self):
        page = self.browser.new_page()
        page.set_default_timeout(9000)
        page.goto(self.link)
        example = page.locator(".goal-example").first
        expect(example).to_contain_text("免登入")
        example.click()
        page.get_by_role("button", name="建立看板").click()
        page.wait_for_url("**/b/*")
        expect(page.locator("#content")).to_be_visible()
        expect(page.locator("#counts")).to_have_text("已就緒 2 / 2")
        expect(page.locator("#resume")).to_be_hidden()

    def test_viewer_sees_progress_without_a_setup_link(self):
        page = self.browser.new_page()
        page.set_default_timeout(9000)
        self.create(page, "每天八點追蹤 IG 的瀏覽量")
        address = page.get_by_role("link", name="查看看板").get_attribute("href")
        viewer = self.browser.new_page()
        viewer.goto(address)
        expect(viewer.locator("#resume")).to_contain_text("已連結 0 / 1")
        self.assertEqual(viewer.locator('a[href*="/manage/"]').count(), 0)
        expect(viewer.locator("#resume .hint")).to_contain_text("開啟首頁")

    def test_describe_personal_work_without_an_existing_schedule(self):
        page = self.browser.new_page()
        page.set_default_timeout(7000)
        self.create(page, "每天早上八點由 Muse 看 IG 瀏覽量，Grok Bot 看 X 瀏覽量，Dots 看 Threads 瀏覽量")
        for name, brand in (("Instagram", "Muse"), ("X", "Grok Bot"), ("Threads", "Dots")):
            page.locator(".steps").get_by_role("link", name=name, exact=True).click()
            expect(page.get_by_label(f"請 {brand} 每天回報")).to_be_checked()
            expect(page.get_by_label("這台電腦上的 Agent")).to_be_hidden()
        page.locator(".steps").get_by_role("link", name="X", exact=True).click()
        page.get_by_role("button", name="下一步").click()
        folder = self.report.parent / "PrivateAgentReport"
        folder.mkdir()
        page.locator("input[name=folder]").fill(str(folder))
        page.locator("form:has(input[name=folder]) input[type=checkbox]").check()
        page.get_by_role("button", name="使用 Drive 建立連結").click()
        # Submitting inside Grok Bot is still required, so this step stays open.
        expect(page.locator("h1")).to_have_text("X 已連結")
        link = page.locator(".dock").get_by_role("link", name="在 Grok Bot 試跑並設定排程").get_attribute("href")
        self.assertTrue(link.startswith("grokbot://app/v1/prompt?text="))
        command = unquote(link)
        self.assertIn("08:00", command)
        self.assertIn(folder.name, command)
        self.assertNotIn(str(folder.parent), command)
        self.assertRegex(command, re.compile(r"open-agent-dashboard-[a-f0-9]{32}-YYYY-MM-DD\.json"))
        self.assertFalse(list(folder.iterdir()))
        self.check_layout(page, "grok")
        page.get_by_role("link", name="繼續下一步").click()
        expect(page.locator("h1")).to_have_text("連結 Threads")
        page.get_by_role("link", name="查看看板").click()
        expect(page.get_by_text("待 Grok Bot 交件", exact=True)).to_be_visible()
        self.assertNotIn("grokbot://", page.content())

    def test_describe_authorize_view_reopen(self):
        page = self.browser.new_page()
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(self.link)
        page.get_by_label("追蹤需求").fill(
            "每天八點追蹤 IG 的瀏覽量，週比下降 20% 通知我"
        )
        self.check_layout(page, "welcome")
        page.get_by_role("button", name="建立看板").click()
        page.wait_for_url("**/setup/*")
        self.check_layout(page, "setup")
        self.connect_csv(page)
        page.get_by_role("button", name="只存到本機").click()
        expect(page.locator("h1")).to_have_text("設定完成")
        page.get_by_role("link", name="查看看板").click()
        expect(page.get_by_text("1 項達到提醒門檻", exact=True)).to_be_visible(
            timeout=14000
        )
        self.check_layout(page, "dashboard")
        self.assertNotIn(str(self.report), page.content())
        page.close()
        again = self.browser.new_page()
        again.set_default_timeout(5000)
        again.goto(self.invoke("welcome", "--no-browser"))
        again.get_by_role("link", name="看板設定", exact=False).click()
        again.get_by_text("再加一個要追蹤的數字", exact=True).click()
        again.locator('[name="add_goal"]').fill("再看 X 瀏覽數")
        again.get_by_role("button", name="加入這張看板").click()
        expect(again.locator("h1")).to_have_text("連結 X")
        expect(again.get_by_role("status")).to_contain_text("已連結 1／2")
        self.assertFalse(errors)


if __name__ == "__main__":
    unittest.main()
