"""Offline UI regression checks. Run with python tests/dashboard_browser.py (Playwright)."""

import csv
import json
import os
import runpy
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ASSETS = Path(__file__).resolve().parents[1] / "board" / "static"


def example():
    sources, roles, metrics, checks = [], [], [], []
    values = [
        100,
        88,
        103,
        91,
        94,
        95,
        117,
        132,
        129,
        120,
        89,
        116,
        105,
        140,
        127,
        106,
        117,
        91,
        96,
        83,
        90,
        80,
        86,
        74,
    ]
    rows = (
        ("ig", "Instagram", "Muse", "待授權", "unavailable", "瀏覽次數"),
        ("gsc", "Google Search Console", "OpenAgent Dashboard", "已驗收", "alert", "搜尋點擊"),
        ("x", "X", "Grok Bot", "本期缺報", "missing", "互動次數"),
    )
    for sid, label, agent, status, verdict, key in rows:
        sources.append(
            {
                "id": sid,
                "label": label,
                "provider": "gsc" if sid == "gsc" else "inbox",
                "status": {"ig": "auth_required", "gsc": "ok", "x": "stale"}[sid],
                "last_success": None,
                "target": "長字串" + "a" * 100,
            }
        )
        roles.append(
            {
                "source_id": sid,
                "kind": sid,
                "label": label,
                "agent": agent,
                "driver": {"gsc": "native", "ig": "waiting", "x": "local"}[sid],
                "reason": "已選用 <img src=x> 的帳號",
                "status": status,
                "cycles": int(sid == "gsc"),
            }
        )
        metrics.append(
            {
                "id": sid + "_metric",
                "label": key,
                "source_id": sid,
                "key": "clicks",
                "unit": "次",
                "format": "number",
                "points": []
                if sid == "ig"
                else [
                    {
                        "day": f"2026-12-{day:02}",
                        "value": None if day == 23 and sid == "x" else v,
                    }
                    for day, v in enumerate(values, 1)
                ],
            }
        )
        checks.append(
            {
                "metric_id": sid + "_metric",
                "source_id": sid,
                "label": key,
                "status": verdict,
                "current": 600 if sid == "gsc" else None,
                "previous": 800 if sid == "gsc" else None,
                "change_pct": -25 if sid == "gsc" else None,
                "aggregation": "合計",
                "start": "2026-12-18",
                "end": "2026-12-24",
                "timezone": "America/Los_Angeles",
                "previous_start": "2026-12-11",
                "previous_end": "2026-12-17",
                "missing_days": ["2026-12-23"] if sid == "x" else [],
                "reason": status,
                "action": "檢查曝光和點閱率。" if sid == "gsc" else "檢查來源。",
            }
        )
    return {
        "demo": True,
        "id": "demo",
        "title": "行銷追蹤",
        "timezone": "Asia/Taipei",
        "goal": "每天早上八點看搜尋、IG 和 X，掉兩成再提醒我。",
        "metrics": metrics,
        "sources": sources,
        "updated_at": "2026-12-25T00:10:00Z",
        "insights": {
            "headline": "搜尋點擊下降 25%",
            "summary": "少了 200 次，其他兩項尚無法判讀。",
            "window_days": 7,
            "drop_pct": 20,
            "checks": checks,
            "alert_count": 1,
        },
        "automation": {
            "ready": 1,
            "total": 3,
            "state": "部分啟用",
            "verified": False,
            "paused": False,
            "delivery": "已備妥，未發送",
            "next_run": "2026-12-26T00:00:00Z",
            "roles": roles,
        },
    }


def preview(boards):
    return runpy.run_path(str(ASSETS.parents[1] / "preview.py"))["bundle"](boards)


class DashboardBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(
            args=["--lang=zh-TW"], executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"),
            headless=True,
        )
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.errors = []
        self.page = self.browser.new_page(
            offline=True, has_touch=True, reduced_motion="reduce"
        )
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(2500)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on(
            "request",
            lambda req: (
                self.errors.append(req.url)
                if not req.url.startswith("http://127.0.0.1/")
                else None
            ),
        )

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_gallery_locales_keep_custom_data_and_layout_ids(self):
        page = self.page
        for lang, title, label in (("en", "Templates", "Growth Pulse"),
                                   ("ja", "テンプレート", "成長サマリー"),
                                   ("zh-CN", "模板库", "增长概览"),
                                   ("zh-TW", "模板庫", "成長總覽")):
            board = example()
            board["title"] = "我的資料 · 2026"
            html = preview([board]).replace("<body>", f'<body data-start="templates" data-lang="{lang}">')
            page.set_content(html)
            page.wait_for_selector(".st-modal[open]")
            self.assertEqual(page.locator("#st-title").inner_text(), title)
            self.assertEqual(page.locator("#st-lang").input_value(), lang)
            tile = page.locator('.st-poster[data-style-key="growth"]')
            self.assertIn(label, tile.inner_text())
            self.assertNotIn("TailAdmin", tile.inner_text())
            tile.click()
            page.locator(".st-trial").click()
            self.assertEqual(page.get_attribute("body", "data-view"), "growth")
            self.assertIn(board["title"], page.title())
            self.assertEqual(page.locator(".nav-link[data-pick-view]").count(), 9)

    def test_offline_copy_has_language_menu_and_no_service_links(self):
        page = self.page
        board = example()
        url = "http://127.0.0.1/local-preview"
        page.route(url + "*", lambda route: route.fulfill(content_type="text/html", body=preview([board])))
        page.goto(url + "?lang=en")
        self.assertEqual(page.locator('a[href^="/"]').count(), 0)
        self.assertEqual(page.locator("#new-board, .board-settings").count(), 0)
        for width in (1280, 390):
            page.set_viewport_size({"width": width, "height": 800})
            page.locator("#page-lang").select_option("ja")
            page.wait_for_function("document.documentElement.lang==='ja'")
            page.wait_for_selector("#content:not([hidden])")
            self.assertEqual(page.locator("dialog[open]").count(), 0)
            self.assertNotIn("lang=", page.url)
            page.locator("#page-lang").select_option("zh-TW")
            page.wait_for_function("document.documentElement.lang==='zh-TW'")
        page.locator("#open-studio").click()
        page.locator("#st-lang").select_option("en")
        page.wait_for_function("document.documentElement.lang==='en'")
        page.wait_for_selector(".st-modal[open]")
        self.assertEqual(page.locator("#st-title").inner_text(), "Templates")

    def test_headline_evidence_and_agent_status(self):
        page = self.page
        page.set_content(preview([example()]))
        self.assertTrue(page.title().endswith(" · OpenAgent Dashboard"))
        self.assertIn("OpenAgent Dashboard", page.inner_text(".brand"))
        self.assertIn("少了 200 次", page.inner_text("main"))
        self.assertIn("模擬", page.inner_text("#demo"))
        self.assertNotIn("下次更新", page.inner_text("#automation"))
        self.assertIn("已備妥，未發送", page.inner_text("main"))
        self.assertIn("搜尋點擊", page.inner_text("#metric-title"))
        self.assertIn("檢查曝光和點閱率", page.inner_text("#evidence"))
        self.assertIn("600", page.inner_text("#evidence"))
        self.assertIn("800", page.inner_text("#evidence"))
        self.assertIn("25%", page.inner_text("#evidence"))
        self.assertIn("Grok Bot", page.inner_text("#sources"))
        self.assertIn("待授權", page.inner_text("#sources"))
        page.locator("summary").first.tap()
        self.assertIn("<img src=x>", page.inner_text("#sources"))
        self.assertEqual(page.locator("img").count(), 0)
        page.locator(".kpi").last.tap()
        self.assertIn("本期缺報", page.inner_text("#evidence"))
        self.assertIn("2026-12-23", page.inner_text("#evidence"))
        self.assertNotIn("25%", page.inner_text("#evidence"))
        page.locator('[data-days="7"]').tap()
        page.locator("#table-toggle").tap()
        self.assertEqual(page.locator("tbody tr").count(), 7)
        self.assertIn("缺少資料", page.inner_text("tbody"))
        page.locator(".kpi").first.tap()
        self.assertIn("授權", page.inner_text(".trend"))

    def test_automation_warnings_and_paused_state(self):
        data = example()
        data["automation"].update(
            paused=True, warnings=["未支援簡訊提醒"], weekday=2, daily_at="10:30"
        )
        self.page.set_content(preview([data]))
        self.assertIn("未支援簡訊提醒", self.page.inner_text("main"))
        self.assertIn("已暫停", self.page.inner_text("#automation"))
        self.assertNotIn("下次更新", self.page.inner_text("#automation"))
        self.page.locator("#sources summary").nth(1).tap()
        self.assertIn("每週三 10:30", self.page.inner_text("#sources"))
        self.assertIn("內建唯讀連線", self.page.inner_text("#sources"))

    def test_live_reload_and_expired_access(self):
        # Browser networking stays disabled. All loopback requests are fulfilled in memory.
        page = self.page
        board = example()
        url = "http://127.0.0.1/"
        status = 200

        def respond(route):
            path = route.request.url.removeprefix(url)
            if path in ("", "static/app.js", "static/style.css", "static/studio.css",
                        "static/surfaces.js", "static/surfaces.css", "static/outfit-latin.woff2",
                        "static/hedvig-letters-sans-latin.woff2", "static/hedvig-letters-serif-latin.woff2",
                        "static/geist-latin.woff2", "static/geist-mono-latin.woff2",
                        "static/editions.js", "static/editions.css", "static/inter-latin.woff2",
                        "static/plots.js", "static/views.js", "static/space-grotesk-latin.woff2",
                        "static/ibm-plex-mono-500-latin.woff2",
                        "static/widgets.js", "static/locale.js", "static/studio.js", "static/templates.json"):
                return route.fulfill(
                    path=ASSETS / (path.removeprefix("static/") or "index.html")
                )
            if path == "api/boards":
                return route.fulfill(
                    json={"boards": [{"id": "demo", "title": board["title"]}]}
                )
            if path == "api/boards/demo":
                return route.fulfill(json=board if status == 200 else {}, status=status)
            return route.abort()

        page.route("**/*", respond)
        page.goto(url)
        page.wait_for_selector("#content")
        status = 503
        page.locator("#reload").click()
        page.wait_for_selector("#notice")
        self.assertIn("上次", page.inner_text("#notice"))
        self.assertTrue(page.is_visible("#content"))
        status = 401
        page.locator("#layout-tools button").click()
        self.assertTrue(page.is_visible("dialog"))
        page.locator("#reload").evaluate("el=>el.click()")
        page.wait_for_selector("#reload:enabled")
        self.assertIn("授權", page.inner_text("#notice"))
        self.assertFalse(page.is_visible("dialog"))
        self.assertEqual(page.locator(".st-preview .wd-card").count(), 0)
        self.assertFalse(page.is_visible("#content"))
        status = 200
        page.locator("#reload").click()
        page.wait_for_selector("#content")
        self.assertFalse(page.is_visible("#notice"))

    def test_keyboard_and_legacy_board(self):
        page = self.page
        legacy = example()
        legacy.update(id="legacy", demo=False)
        del legacy["automation"], legacy["insights"]
        page.set_content(preview([example(), legacy]))
        page.focus(".plot")
        page.keyboard.press("ArrowLeft")
        self.assertIn("2026-12-23", page.text_content(".plot"))
        page.select_option("#boards", "legacy")
        for selector in ["#brief", "#evidence", "#demo", "#automation"]:
            self.assertFalse(page.is_visible(selector))
        self.assertEqual(page.locator(".kpi").count(), 3)

    def test_switch_whole_board_preserves_data(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator('[data-days="14"]').click()
        expected = page.locator("#evidence").inner_text()
        self.assertEqual(page.locator("[data-pick-view]").count(), 9)
        for view in ("analytics", "calendar", "flow", "signal", "journal", "growth"):
            if page.locator("body").get_attribute("data-view") == "analytics":
                page.locator("#toggle-sidebar").click()
            page.locator(f'[data-pick-view="{view}"]').click()
            self.assertEqual(page.locator("body").get_attribute("data-view"), view)
            if view in ("analytics", "flow", "signal"):
                self.assertFalse(page.is_visible("#scene"))
                page.locator("#ed-more").click()
                self.assertTrue(page.is_visible("#scene"))
            self.assertEqual(page.locator("#evidence").inner_text(), expected)
            self.assertEqual(page.locator('[data-days="14"]').get_attribute("aria-pressed"), "true")
            self.assertEqual(page.locator(".kpi").count(), 3)
            self.assertEqual(page.locator("#sources summary").count(), 3)
            if view == "flow":
                self.assertEqual(page.locator(".flow-node").count(), 3)
                self.assertIn("待授權", page.inner_text("#feature"))
            if view == "calendar":
                self.assertEqual(page.locator(".cal-day").count(), 14)
                page.locator(".cal-day").first.click()
                self.assertIn("12/11", page.inner_text(".cal-readout"))
            if view == "signal":
                self.assertEqual(page.locator(".scope-lane").count(), 3)
            if view == "journal":
                self.assertTrue(page.is_visible("#print-view"))
        page.get_by_role("button", name="柱狀圖", exact=True).click()
        self.assertEqual(page.locator("#chart .daily-bar").count(), 14)
        page.locator("#table-toggle").click()
        self.assertEqual(page.locator("#chart tbody tr").count(), 14)

    def test_metric_views_and_drilldown(self):
        page = self.page
        data = example()
        data["insights"]["checks"][2]["change_pct"] = 35.6
        page.set_content(preview([data]))
        page.locator('[data-pick-view="rank"]').click()
        rows = page.locator(".rank-row")
        self.assertEqual(rows.count(), 3)
        self.assertIn("搜尋點擊", rows.first.inner_text())
        page.locator("#sort-delta").click()
        self.assertIn("互動次數", rows.first.inner_text())
        self.assertIn("瀏覽次數", rows.last.inner_text())
        rows.first.click()
        self.assertIn("互動次數", page.inner_text("#metric-title"))
        page.locator('[data-pick-view="changes"]').click()
        self.assertEqual(page.locator(".delta-day").count(), 7)
        self.assertEqual(page.locator(".delta-day:disabled").count(), 1)
        page.locator(".delta-day").first.click()
        self.assertIn("12/18", page.text_content(".tip-text"))
        self.assertIn("12/11", page.text_content(".tip-text"))
        page.locator(".kpi").first.click()
        self.assertIn("兩期", page.inner_text("#feature"))
        page.locator('[data-pick-view="wall"]').click()
        self.assertEqual(page.locator(".monitor-tile").count(), 3)
        self.assertIn("待授權", page.locator(".monitor-tile").first.inner_text())
        page.locator(".monitor-tile").nth(1).click()
        self.assertIn("搜尋點擊", page.inner_text("#metric-title"))
        self.assertTrue(page.is_visible(".day-link"))
        page.locator(".day-link").click()
        self.assertIn("前期", page.text_content(".tip-text"))

    def test_template_date_windows_and_mobile_controls(self):
        page = self.page
        data = example()
        data["metrics"][1]["points"] = data["metrics"][1]["points"][:-3]
        page.set_content(preview([data]))
        page.locator('[data-pick-view="signal"]').click()
        page.locator(".ed-range").select_option("7")
        self.assertEqual(page.locator(".scope-lane").nth(1).locator("td").nth(4).inner_text(), "4")
        page.locator('[data-pick-view="analytics"]').click()
        page.locator(".pl-stat").last.click()
        page.locator(".ed-range").select_option("28")
        box = page.locator(".pl-chart .ed-plot").bounding_box()
        page.mouse.move(box["x"] + 2, box["y"] + 16)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 16, steps=6)
        page.mouse.up()
        self.assertTrue(page.is_visible(".pl-reset"))
        self.assertNotIn("12/24", page.locator(".pl-main").inner_text())
        page.locator(".pl-reset").click()
        self.assertIn("12/24", page.locator(".pl-main").inner_text())
        page.set_viewport_size({"width": 320, "height": 740})
        self.assertTrue(page.is_visible("#open-studio svg"))
        page.locator("#open-rail").click()
        page.locator('[data-pick-view="flow"]').click()
        page.locator(".su-open").click()
        self.assertTrue(page.is_visible(".su-chat"))
        page.keyboard.press("Escape")
        self.assertFalse(page.is_visible(".su-chat"))

    def test_phone_plot_width_and_template_order(self):
        page = self.page
        page.set_content(preview([example()]))
        for width in (320, 390, 760):
            page.set_viewport_size({"width": width, "height": 810})
            for view in ("growth", "journal"):
                page.locator(f'[data-pick-view="{view}"]').evaluate("el=>el.click()")
                chart = page.locator("#chart").bounding_box()
                self.assertGreater(chart["width"], width * 0.75, (width, view))
                if view == "journal":
                    self.assertLess(chart["y"], page.locator(".md-stats").bounding_box()["y"])
                else:
                    self.assertGreater(page.locator(".ta-bars").bounding_box()["width"], width * 0.8)

    def test_growth_and_report_tools(self):
        page = self.page
        page.set_content(preview([example()]))
        self.assertTrue(page.is_visible(".ta-meter"))
        self.assertEqual(page.locator(".ta-bars .ds-bar").count(), 24)
        page.locator(".ta-bars .ds-bar").nth(1).click()
        self.assertIn("2026-12-02", page.text_content(".tip-text"))
        page.keyboard.press("Control+k")
        page.locator(".ds-find input").fill("互動")
        page.locator(".ds-find input").press("Enter")
        self.assertIn("互動次數", page.inner_text("#metric-title"))
        page.locator('[data-pick-view="journal"]').click()
        self.assertEqual(page.locator(".md-dot").count(), 24)
        self.assertTrue(page.locator(".md-dot").nth(22).is_disabled())
        page.locator(".md-dot").nth(3).click()
        self.assertIn("2026-12-04", page.text_content(".tip-text"))
        page.locator(".md-balance button").nth(1).click()
        self.assertIn("搜尋點擊", page.inner_text("#metric-title"))

    def test_calendar_and_crm_filters(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator('[data-pick-view="calendar"]').click()
        self.assertTrue(page.is_visible(".sb-chart"))
        page.locator(".cal-day").nth(4).click()
        self.assertIn("12/05", page.inner_text(".cal-readout"))
        self.assertIn("94", page.inner_text(".sb-active"))
        page.locator(".sb-tabs button").last.click()
        self.assertEqual(page.locator(".cal-day.missing").count(), 1)
        page.locator('[data-pick-view="rank"]').click()
        page.locator(".tw-filter").select_option("down")
        self.assertEqual(page.locator(".rank-row").count(), 1)
        page.locator(".tw-filter").select_option("all")
        page.locator(".tw-board").click()
        self.assertEqual(page.locator(".tw-group").count(), 3)
        page.locator(".tw-search").fill("瀏覽")
        self.assertEqual(page.locator(".rank-row").count(), 1)
        page.locator(".rank-row").click()
        self.assertIn("瀏覽次數", page.inner_text("#metric-title"))

    def test_breakdown_and_wall_filters(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator('[data-pick-view="changes"]').click()
        self.assertTrue(page.is_visible(".ss-plot"))
        page.locator(".ss-side select.ss-direction").select_option("up")
        page.locator(".ss-apply").click()
        self.assertEqual(page.locator(".delta-day").count(), 1)
        page.locator(".ss-reset").click()
        self.assertEqual(page.locator(".delta-day").count(), 7)
        page.locator('[data-pick-view="wall"]').click()
        self.assertEqual(page.locator(".sd-dial").count(), 2)
        page.locator(".sd-kind").last.click()
        self.assertIn("缺報", page.locator(".monitor-tile").last.inner_text())
        self.assertIn("23", page.locator(".monitor-tile").last.inner_text())
        page.locator(".monitor-tile").last.click()
        self.assertIn("互動次數", page.inner_text("#metric-title"))

    def test_independent_dashboard_surfaces(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator('[data-pick-view="analytics"]').click()
        self.assertTrue(page.is_visible(".pl-overview"))
        self.assertFalse(page.is_visible("#rail"))
        page.locator(".pl-stat").last.click()
        self.assertTrue(page.locator(".pl-line").first.evaluate(
            "b=>parseFloat(getComputedStyle(b,'::before').width)>40"))
        self.assertIn("互動次數", page.inner_text("#metric-title"))
        page.locator(".pl-report").first.locator(".pl-expand").click()
        self.assertTrue(page.is_visible(".pl-report.expanded"))
        page.keyboard.press("Escape")
        self.assertFalse(page.is_visible(".pl-report.expanded"))
        page.locator("#toggle-sidebar").click()
        page.locator('[data-pick-view="flow"]').click()
        self.assertTrue(page.is_visible(".su-river"))
        page.locator(".su-chat input").fill("最高是哪天")
        page.locator(".su-chat input").press("Enter")
        self.assertIn("2026-12-14", page.locator(".su-response").last.inner_text())
        page.locator(".flow-node").first.click()
        self.assertTrue(page.is_visible("#sources details[open]"))
        page.locator(".su-fold").first.click()
        self.assertFalse(page.is_visible(".su-river"))
        page.locator('[data-pick-view="signal"]').click()
        self.assertFalse(page.is_visible(".su-chat"))
        self.assertEqual(page.locator(".sz-panel").count(), 4)
        page.locator(".sz-legend button").first.click()
        self.assertEqual(page.locator(".sz-legend button").first.get_attribute("aria-pressed"), "false")
        page.locator(".sz-table th button").last.click()
        self.assertTrue(page.is_visible(".sz-table th[aria-sort]"))

    def test_orientation_and_monitor_scrubbing(self):
        page = self.page
        page.set_content(preview([example()]))
        self.assertEqual(page.locator("#jump .current").get_attribute("data-to"), "top")
        original = page.locator("#rail").bounding_box()["width"]
        page.locator("#toggle-sidebar").click()
        self.assertLess(page.locator("#rail").bounding_box()["width"], original)
        page.locator('[data-pick-view="signal"]').click()
        self.assertEqual(page.locator("html").get_attribute("data-scheme"), "dark")
        track = page.locator(".scope-track").first
        track.hover(position={"x": 1, "y": 20})
        slider = page.locator(".scope-axis input")
        self.assertEqual(slider.input_value(), "0")
        slider.focus()
        page.keyboard.press("ArrowRight")
        self.assertEqual(slider.input_value(), "1")
        page.locator("#theme").click()
        self.assertEqual(page.locator("html").get_attribute("data-scheme"), "light")
        page.locator('[data-pick-view="analytics"]').click()
        page.locator("#ed-more").click()
        page.wait_for_selector("#chart .daily-bar")
        self.assertEqual(page.locator("#chart .daily-bar").count(), 24)
        page.locator("#line-toggle").click()
        self.assertTrue(page.is_visible(".series-now"))
        self.assertEqual(page.locator("#sources .coverage").count(), 2)

    def test_previous_period_overlay_has_separate_dates_and_gaps(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator("#compare-toggle").click()
        self.assertEqual(page.locator("#chart .previous-line").count(), 1)
        page.locator(".plot").focus()
        page.keyboard.press("ArrowLeft")
        self.assertIn("12/23", page.text_content(".tip-text"))
        self.assertIn("12/16", page.text_content(".tip-text"))
        page.locator('[data-days="7"]').click()
        self.assertEqual(page.locator("#chart .previous-line").count(), 0)
        page.locator(".kpi").last.click()
        self.assertEqual(page.locator("#chart .series-now").count(), 2)
        self.assertIn("缺少 1 天", page.inner_text("#caption"))

    def test_portable_template_roundtrip(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator("#open-studio").click()
        page.locator('.st-wall [data-style-key="rank"]').click()
        self.assertIn("Rank Board", page.inner_text(".st-current"))
        self.assertIn("Twenty", page.inner_text(".st-refs"))
        with page.expect_download() as event:
            page.locator(".st-save-spec").click()
        spec = json.loads(event.value.path().read_text("utf-8"))
        self.assertEqual(set(spec), {"view", "templates", "blocks", "wide"})
        self.assertEqual(spec["view"], "rank")
        page.get_by_role("button", name="清空選擇").click()
        file = page.locator(".st-file")
        file.set_input_files({"name": "example.json", "mimeType": "application/json",
                              "buffer": json.dumps(spec).encode()})
        page.wait_for_selector(".st-guide")
        self.assertIn("Rank Board", page.inner_text(".st-current"))
        self.assertIn("Twenty", page.inner_text(".st-refs"))
        spec["blocks"] = ["unavailable"]
        file.set_input_files({"name": "bad.json", "mimeType": "application/json",
                              "buffer": json.dumps(spec).encode()})
        page.wait_for_function("document.querySelector('.st-notice').textContent.includes('無法匯入')")
        page.locator(".st-trial").click()
        self.assertTrue(page.is_visible(".tw-records"))
        page.locator(".st-next-view").click()
        self.assertTrue(page.is_visible(".ss-plot"))
        page.keyboard.press("Escape")
        self.assertTrue(page.is_visible(".st-modal"))
        self.assertEqual(page.locator("body").get_attribute("data-view"), "growth")

    def test_open_gallery_first(self):
        page = self.page
        page.set_content(preview([example()]).replace("<body>", '<body data-start="templates">'))
        self.assertTrue(page.is_visible(".st-modal"))
        self.assertEqual(page.locator("dialog [data-style-key]").count(), 9)
        self.assertEqual(page.locator(".st-card").count(), 24)
        page.keyboard.press("Escape")
        self.assertTrue(page.is_visible("#layout-tools"))

    def test_saved_browser_mix_and_changed_default(self):
        page = self.page
        board = example()
        board["layout"] = {"templates": ["pulse"], "blocks": ["hero"], "wide": []}
        url = "http://127.0.0.1/local-preview"
        page.route(url, lambda route: route.fulfill(content_type="text/html", body=preview([board])))
        page.goto(url + "#templates")
        page.wait_for_selector("dialog")
        page.get_by_role("button", name="清空選擇").click()
        page.locator('[data-template="activity"]').click()
        page.locator(".st-primary").click()
        page.wait_for_function("!location.hash")
        page.reload()
        self.assertIn("活躍日曆", page.inner_text("#layout-tools"))
        self.assertEqual(page.locator("#layout-widgets .wd-card").count(), 3)
        board["layout"] = {"templates": ["repo"], "blocks": ["bars"], "wide": []}
        page.reload()
        self.assertIn("開源專案", page.inner_text("#layout-tools"))
        self.assertEqual(page.locator("#layout-widgets .wd-card").count(), 1)

    def test_gallery_trial_reorder_and_cancel(self):
        page = self.page
        page.set_content(preview([example()]))
        start = page.locator("body").get_attribute("data-view")
        page.locator("#open-studio").click()
        page.locator(".st-search").fill("Twenty")
        page.locator('.st-wall [data-style-key="rank"]').click()
        page.locator(".st-trial").click()
        self.assertEqual(page.locator("body").get_attribute("data-view"), "rank")
        self.assertTrue(page.is_visible("#try-view"))
        page.keyboard.press("Escape")
        self.assertTrue(page.is_visible(".st-modal"))
        self.assertEqual(page.locator("body").get_attribute("data-view"), start)
        page.keyboard.press("Escape")
        page.locator("#open-studio").click()
        self.assertEqual(page.locator(".st-search").input_value(), "")
        page.locator('.st-wall [data-style-key="calendar"]').click()
        page.locator(".st-recommend").click()
        items = page.locator(".st-item")
        self.assertEqual(items.first.get_attribute("data-item"), "heat")
        items.nth(2).drag_to(items.first)
        self.assertEqual(items.first.get_attribute("data-item"), "peaks")
        page.locator(".st-trial").click()
        page.locator("#try-view .st-primary").click()
        self.assertEqual(page.locator("body").get_attribute("data-view"), "calendar")
        self.assertEqual(page.locator("#layout-widgets .wd-card").first.get_attribute("data-block"), "peaks")
        self.assertFalse(page.is_visible("#try-view"))

    def test_gallery_filter_mix_and_no_network(self):
        page = self.page
        page.set_content(preview([example()]))
        page.get_by_role("button", name="模板與版面").click()
        page.wait_for_selector(".st-card")
        self.assertEqual(page.locator(".st-card").count(), 24)
        page.get_by_label("搜尋模板").fill("Grafana")
        self.assertEqual(page.locator(".st-card").count(), 2)
        page.get_by_label("搜尋模板").fill("")
        page.get_by_role("button", name="清空選擇").click()
        page.locator('[data-template="activity"]').click()
        page.locator('[data-template="calendar"]').click()
        self.assertEqual(page.locator(".st-item").count(), 5)
        page.locator(".st-primary").click()
        self.assertEqual(page.locator("#layout-widgets [data-block=heat]").count(), 1)
        page.locator(".sb-tabs button").last.click()
        self.assertTrue(page.locator("#layout-widgets .wd-heat .missing").count())
        page.locator('[data-days="7"]').click()
        self.assertEqual(page.locator("#layout-widgets .wd-heat span").count(), 7)
        page.locator("#layout-tools button").click()
        page.get_by_role("button", name="還原看板預設").click()
        self.assertEqual(page.locator("#layout-widgets [data-block=heat]").count(), 0)

    def test_every_template_on_phone_and_desktop(self):
        page = self.page
        page.set_content(preview([example()]))
        page.locator('#layout-tools button').click()
        for width in (320, 1360):
            page.set_viewport_size({"width":width,"height":780})
            page.emulate_media(color_scheme="dark" if width==320 else "light")
            results = page.evaluate("""() => {
                const modal=document.querySelector('dialog');
                const issues=[];
                for(const tile of modal.querySelectorAll('.st-card')){
                    modal.querySelector('.st-top .st-link').click();
                    tile.click();
                    modal.querySelector('.st-primary').click();
                    const deck=document.getElementById('layout-widgets');
                    const bad=[...deck.querySelectorAll('.wd-content, .wd-card')].some(el=>el.scrollWidth>el.clientWidth+1);
                    if(deck.childElementCount<3||bad||document.documentElement.scrollWidth>innerWidth)
                      issues.push(tile.dataset.template);
                    document.querySelector('#layout-tools button').click();
                }
                return issues;
            }""")
            self.assertFalse(results, (width,results))
            self.assertTrue(page.locator("dialog").evaluate("d=>d.scrollWidth<=d.clientWidth"))
        page.keyboard.press("Escape")

    def test_single_source_and_pending_authorization(self):
        data = example()
        data["metrics"] = data["metrics"][:1]
        data["sources"] = data["sources"][:1]
        data["automation"].update(total=1, ready=0, roles=data["automation"]["roles"][:1])
        data["insights"].update(alert_count=0, headline="等待資料", summary="尚未有資料")
        page = self.page
        page.set_content(preview([data]))
        self.assertLess(page.locator("#metrics").bounding_box()["height"], 240)
        self.assertFalse(page.is_visible("#chart-tools"))
        self.assertFalse(page.is_visible("#export"))
        self.assertNotIn("0 筆", page.inner_text("#caption"))
        page.locator(".open-source").click()
        self.assertTrue(page.is_visible("#sources details[open]"))
        self.assertIn("授權", page.inner_text(".trend"))
        for view in ("flow", "rank", "signal", "wall", "changes", "journal", "calendar", "analytics"):
            if page.locator("body").get_attribute("data-view") == "analytics":
                page.locator("#toggle-sidebar").click()
            page.locator(f'[data-pick-view="{view}"]').click()
            self.assertFalse(page.is_visible("#chart-tools"))
            self.assertFalse(page.is_visible("#feature .series-now"))
            if view in ("analytics", "flow", "signal"):
                self.assertTrue(page.is_visible("#sources"))

    def test_compact_layouts_and_header_actions(self):
        page = self.page
        page.set_content(preview([example(), {**example(), "id": "alternate"}]))
        page.locator("#reload").evaluate("el => el.hidden=false")
        page.locator("#boards").evaluate("el=>el.options[0].text='long title '.repeat(8)")
        for width in (320, 390, 561, 768, 981, 1360):
            page.set_viewport_size({"width": width, "height": 820})
            result = page.evaluate("""() => {
              const bad = [];
              for(const b of document.querySelectorAll('[data-pick-view]')){
                b.click();
                const view=b.dataset.pickView;
                const kpi=document.querySelector('#metrics').getBoundingClientRect();
                if(document.documentElement.scrollWidth>innerWidth||(['rank','wall'].includes(view)&&kpi.width))
                  bad.push(view);
              }
              return bad;
            }""")
            self.assertEqual(result, [], width)

    def test_local_export_and_print(self):
        data = example()
        data["metrics"][1]["label"] = '=1+1,"測試"'
        page = self.page
        page.set_content(preview([data]))
        page.locator('[data-days="7"]').click()
        with page.expect_download() as download:
            page.locator("#export").click()
        result = download.value
        self.assertEqual(result.suggested_filename, "OpenAgent-7d.csv")
        with result.path().open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(len(rows), 15)
        self.assertEqual(rows[1][1], "'" + data["metrics"][1]["label"])
        self.assertEqual(rows[7][2], "74")
        self.assertEqual(rows[-2][2], "")
        self.assertTrue(all(len(row) == 4 for row in rows))
        page.locator('[data-pick-view="journal"]').click()
        page.emulate_media(media="print")
        self.assertFalse(page.is_visible("#rail"))
        self.assertFalse(page.is_visible("#open-studio"))
        self.assertTrue(page.is_visible("#summary"))
        self.assertTrue(page.is_visible(".plot"))
        self.assertEqual(page.locator("body").evaluate("el=>getComputedStyle(el).color"), "rgb(17, 17, 17)")
        self.assertTrue(page.pdf(format="A4").startswith(b"%PDF"))

    def test_extreme_labels_and_mobile(self):
        page = self.page
        data = example()
        data["metrics"][0]["label"] = "Instagram" * 6
        data["automation"]["roles"][0]["agent"] = "LongAgentName" * 5
        data["title"] = "每日追蹤" * 10
        page.set_content(preview([data]))
        page.locator("#sources summary").first.tap()
        for width in (320, 375, 768, 930, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 740})
            page.emulate_media(color_scheme="dark" if width % 2 else "light")
            self.assertTrue(page.is_visible(".brand span"), width)
            self.assertLessEqual(page.locator(".brand").bounding_box()["height"], 44, width)
            self.assertTrue(
                page.evaluate("document.body.scrollWidth<=innerWidth"), width
            )
            self.assertTrue(
                page.evaluate(
                    "Array.from(document.querySelectorAll('button,summary')).every(n=>"
                    "n.hidden||n.getBoundingClientRect().height>=44)"
                ),
                width,
            )


if __name__ == "__main__":
    unittest.main()
