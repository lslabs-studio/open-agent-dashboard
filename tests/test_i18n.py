import json
import re
import unittest
from pathlib import Path

from board import i18n

LOCALES = Path(i18n.__file__).with_name("locales")
SLOT = re.compile(r"\{\d\}")


class Translation(unittest.TestCase):
    def test_every_language_has_the_same_messages_and_values(self):
        files = {lang: json.loads((LOCALES / f"{lang}.json").read_text("utf-8")) for lang in i18n.LANGUAGES[1:]}
        keys = set(files["en"])
        for lang, messages in files.items():
            self.assertEqual(set(messages), keys, lang)
            for source, target in messages.items():
                self.assertTrue(target, source)
                self.assertCountEqual(SLOT.findall(source), SLOT.findall(target), source)
        for source, target in files["en"].items():
            self.assertNotRegex(target, "[\u3400-\u9fff]", source)

    def test_menu_wins_then_browser_then_source(self):
        self.assertEqual(i18n.choose("ja", "en-US"), "ja")
        self.assertEqual(i18n.choose("", "fr-FR,en;q=0.8"), "en")
        self.assertEqual(i18n.choose("", "zh-HK,zh;q=0.9"), "zh-TW")
        self.assertEqual(i18n.choose("", "zh-CN"), "zh-CN")
        self.assertEqual(i18n.choose("", "de"), "en")
        self.assertEqual(i18n.choose("nope", ""), "zh-TW")

    def test_values_and_joined_sentences(self):
        self.assertEqual(i18n.translate("每週一 09:00", "en"), "Every Monday at 09:00")
        self.assertEqual(
            i18n.translate("找不到看板。請先確認。", "en"), "Dashboard not found. Confirm first."
        )
        self.assertEqual(i18n.translate("我的咖啡廳", "en"), "我的咖啡廳")
        self.assertEqual(
            i18n.translate("a/b Stars · 最近一次更新失敗 請檢查來源的同步紀錄。", "en"),
            "a/b Stars · The last update failed Check the source's sync history.",
        )
        self.assertEqual(i18n.translate("網站訪客、工作階段", "ja"), "サイト訪問者、セッション")

    def test_every_message_survives_every_kind_of_value(self):
        for lang in i18n.LANGUAGES[1:]:
            messages = json.loads((LOCALES / f"{lang}.json").read_text("utf-8"))
            for value in ("網站訪客、工作階段", "網站訪客、我的店", "GitHub 星數", "{1}", "今天 · 我的店"):
                for source in messages:
                    self.assertTrue(i18n.translate(SLOT.sub(value, source), lang), source)

    def test_owner_text_code_and_markup_survive(self):
        page = (
            '<html lang="zh-Hant"><p>看板設定</p><b data-user>看板設定</b><code>看板設定</code>'
            '<input placeholder="看板名稱"></html>'
        )
        done = i18n.page(page, "en")
        self.assertIn("<p>Dashboard settings</p>", done)
        self.assertIn("<b data-user>看板設定</b><code>看板設定</code>", done)
        self.assertIn('placeholder="Dashboard name"', done)
        self.assertIn('lang="en"', done)

    def test_translated_text_cannot_add_markup(self):
        done = i18n.page("<p>維基百科沒有「&lt;script&gt;」這個條目。</p>", "en")
        self.assertNotIn("<script>", done)

    def test_api_keeps_titles_and_goals(self):
        data = {"title": "名稱", "goal": "時間", "status": "已暫停", "metrics": [{"label": "搜尋點擊"}]}
        self.assertEqual(
            i18n.payload(data, "en"),
            {"title": "名稱", "goal": "時間", "status": "Paused", "metrics": [{"label": "Search clicks"}]},
        )
