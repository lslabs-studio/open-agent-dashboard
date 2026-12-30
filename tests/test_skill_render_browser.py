"""Offline browser checks for generated skill files. Run with OAD_BROWSER_TESTS=1."""

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/dashboard/scripts"))

from oadlib import demo, page, work

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get("OAD_BROWSER_TESTS") == "1", "requires the browser test environment")
class SkillBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        tools = sync_playwright().start()
        cls.addClassCleanup(tools.stop)
        cls.browser = tools.chromium.launch(
            executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"), headless=True
        )
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        env = patch.dict(os.environ, {"OAD_HOME": tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.tab = self.browser.new_page(offline=True, locale="en", has_touch=True, reduced_motion="reduce")
        self.addCleanup(self.tab.close)
        self.tab.set_default_timeout(5000)
        self.errors = []
        self.tab.on("pageerror", lambda error: self.errors.append(str(error)))
        self.tab.on("request", lambda req: self.errors.append(req.url) if req.url.startswith("http") else None)

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def open(self, look, lang="en", width=1280):
        self.tab.set_viewport_size({"width": width, "height": 850})
        self.open_html(demo.build("shop", lang, look))

    def open_html(self, html):
        file = self.folder / "dashboard.html"
        file.write_text(html, encoding="utf-8")
        self.tab.goto(file.as_uri())
        self.tab.wait_for_selector("#rows article, #content:not([hidden])")

    def saved_board(self, look, kind="sum", **changes):
        source = {"id": "monthly", "name": "Shop", "source": "agent", "metrics": ["sales"],
                  "fields": {"sales": {"label": "Sales", "kind": kind, "unit": "currency:EUR"}}}
        board = {"slug": "sales", "look": look, "lang": "en", "title": "Sales", "sources": [source]}
        series = {"2026-10-01": 100, "2026-11-01": 120, "2026-12-01": 150}
        saved = {"monthly": {"ok": True, "days": {"sales": series}, **changes}}
        cards = work.cards(board, saved, today=date(2026, 12, 2))
        self.open_html(page.render(board, cards, [], saved))

    def test_saved_monthly_numbers_keep_their_unit_and_comparison_period(self):
        self.saved_board("analytics")
        tab = self.tab
        self.assertNotIn("7 day", tab.inner_text(".pl-stat"))
        self.assertIn("150 EUR", tab.inner_text(".pl-stat"))
        self.assertNotIn("7-day", tab.text_content("#rule"))
        self.assertIn("+25%", tab.text_content("#evidence"))

    def test_level_uses_the_actual_previous_date_after_a_missing_day(self):
        series = {"2026-11-23": 100, "2026-11-30": 110, "2026-12-01": 150}
        self.saved_board("today", kind="level", days={"sales": series})
        self.assertIn("Nov 23", self.tab.inner_text(".row"))
        self.assertNotIn("7 days earlier", self.tab.inner_text(".row"))
        self.saved_board("analytics", kind="level", days={"sales": series})
        self.assertIn("11/23", self.tab.text_content("#evidence"))

    def test_stale_and_failed_sources_are_not_offered_as_current(self):
        for look in ("today", "analytics"):
            with self.subTest(look=look):
                self.saved_board(look, ok=False, error="file path will not be shown")
                self.assertNotIn("file path will not be shown", self.tab.content())
                self.assertIn("last update", self.tab.text_content("#headline"))
                if look == "analytics":
                    self.assertIn("last update", self.tab.inner_text("#warnings"))
                    self.assertTrue(self.tab.locator("#warnings").is_visible())
                self.assertTrue(self.tab.locator("#share").is_disabled())
                self.saved_board(look, days={"sales": {"2025-01-01": 1}})
                self.assertIn("Nothing newer", self.tab.text_content("#headline"))
                self.assertTrue(self.tab.locator("#share").is_disabled())
                self.saved_board(look, ok=False, days={"sales": {}})
                self.assertIn("No numbers", self.tab.text_content("#headline"))

    def test_all_studio_layouts_keep_the_list_and_a_private_share_control(self):
        for look in page.LOOKS:
            if look in page.PLAIN:
                continue
            with self.subTest(look=look):
                self.open(look, width=390)
                self.assertEqual(self.tab.get_attribute("body", "data-view"), look)
                self.assertIn("Oat soap", self.tab.inner_text("#lists"))
                self.assertTrue(self.tab.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                self.tab.locator("#share").tap()
                self.assertFalse(self.tab.locator("#s-picks input").first.is_checked())
                self.assertEqual(self.tab.locator("#s-picks input:checked").count(), 3)
                self.assertTrue(self.tab.locator("#card").is_visible())
                self.tab.keyboard.press("Escape")
                self.assertFalse(self.tab.locator("#sheet").is_visible())

    def test_display_mode_stays_read_only_and_stacks_numbers_on_small_screens(self):
        self.open("screen", width=390)
        tab = self.tab
        self.assertFalse(tab.locator("#share").is_visible())
        self.assertFalse(tab.locator("#lists").is_visible())
        self.assertGreater(tab.locator(".row").first.bounding_box()["width"], 300)

    def test_gallery_and_dashboard_language_switches(self):
        self.open("signal")
        self.tab.select_option("#page-lang", "ja")
        self.tab.wait_for_selector("html[lang='ja'] #content")
        self.assertEqual(self.tab.get_attribute("#share", "aria-label"), "シェア")
        self.tab.click("#share")
        self.assertIn("セットアップ", self.tab.inner_text("#s-text"))
        self.tab.click("#s-close")
        self.tab.click("#open-studio")
        self.assertEqual(self.tab.locator(".st-poster .st-frame").count(), 9)
        self.tab.select_option("#st-lang", "zh-TW")
        self.tab.wait_for_selector("html[lang='zh-TW'] .st-modal[open]")
        self.assertEqual(self.tab.inner_text("#st-title"), "模板庫")
        self.tab.click('.st-poster[data-style-key="growth"]')
        self.tab.click(".st-trial")
        self.assertEqual(self.tab.get_attribute("body", "data-view"), "growth")

    def test_custom_language_uses_the_same_number_format_in_panels_and_charts(self):
        page.save_words("de", {**page.english(), "share": "Teilen", "studio": {"Templates": "Vorlagen"}})
        self.open("analytics", "de")
        tab = self.tab
        self.assertEqual(tab.get_attribute("html", "lang"), "de")
        self.assertEqual(tab.get_attribute("#share", "aria-label"), "Teilen")
        self.assertEqual(tab.evaluate("DashboardEditions.fmt(12345.67)"), "12.345,67")
        self.assertIn("1.240", tab.inner_text("#lists"))
        tab.click("#open-studio")
        self.assertEqual(tab.inner_text("#st-title"), "Vorlagen")

    def test_share_image_requires_opt_in_each_time_and_saves_a_png(self):
        for look in ("today", "growth"):
            self.open(look)
            self.tab.evaluate("""() => {
                const old = CanvasRenderingContext2D.prototype.fillText;
                window.labels = [];
                CanvasRenderingContext2D.prototype.fillText = function(text, ...args) {
                    labels.push(text);
                    old.call(this, text, ...args);
                };
            }""")
            self.tab.click("#share")
            self.assertNotIn("$", self.tab.evaluate("labels.join(' ')"))
            self.tab.locator("#s-picks input").first.check()
            self.assertIn("$", self.tab.evaluate("labels.join(' ')"))
            self.tab.click("#s-close")
            self.tab.evaluate("labels.length=0")
            self.tab.click("#share")
            self.assertNotIn("$", self.tab.evaluate("labels.join(' ')"))
            with self.tab.expect_download() as capture:
                self.tab.click("#s-save")
            self.assertTrue(capture.value.path().read_bytes().startswith(b"\x89PNG"))

    def test_try_page_download_and_both_copy_buttons_use_a_localized_readme(self):
        tab = self.tab
        tab.add_init_script("""Object.defineProperty(navigator,'clipboard',{
            value:{writeText:text=>window.copied=text}
        })""")
        for lang in page.LANGUAGES:
            with self.subTest(language=lang):
                filename = "README.md" if lang == "en" else f"README.{lang}.md"
                readme = f"https://github.com/lslabs-studio/open-agent-dashboard/blob/main/{filename}"
                self.assertTrue((ROOT / filename).exists())
                tab.goto((ROOT / "docs" / "try" / "index.html").as_uri() + "#" + lang)
                self.assertEqual(tab.get_attribute("html", "lang"), lang)
                tab.click("#sample")
                tab.click("#copy")
                self.assertIn(readme, tab.evaluate("window.copied"))
                with tab.expect_download() as capture:
                    tab.click("#save")
                self.open_html(capture.value.path().read_text(encoding="utf-8"))
                self.assertEqual(tab.get_attribute("html", "lang"), lang)
                tab.click("#share")
                tab.click("#s-copy")
                invitation = tab.evaluate("window.copied")
                self.assertIn(readme, invitation)
                self.assertIn("docs/try/index.html", invitation)
                self.assertEqual(invitation, tab.inner_text("#s-text"))
                tab.click("#s-close")


if __name__ == "__main__":
    unittest.main()
