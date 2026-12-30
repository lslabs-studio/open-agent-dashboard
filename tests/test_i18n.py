import ast
import html
import json
import re
import unittest
from pathlib import Path

from board import i18n

LOCALES = Path(i18n.__file__).with_name("locales")
SLOT = re.compile(r"\{\d\}")
ROOT = Path(i18n.__file__).parents[1]
HAN = re.compile("[\u3400-\u9fff]")
# Instructions written for an agent stay in one language.
FOR_AGENTS = {
    ("agent_mail.py", "compose"), ("agent_protocol.py", "_INSTRUCTIONS"), ("grok.py", "_destination"),
    ("grok.py", "_setup"), ("grok.py", "link"), ("remote.py", "_INSTRUCTION"), ("runner.py", "_task"),
    ("runner.py", "_dispatch"), ("core.py", "_NOTES"),
}
SHOWN = {"Problem", "ConnectorError", "NotAnswering", "RuntimeError", "ValueError", "page", "say"}
SHOWN |= {"_input", "_form", "_drawer", "_consent", "link", "main"}


def dashboard_messages():
    """Keys that the pages with a language menu translate in the browser."""
    source = (ROOT / "skills/dashboard/assets/studio/locale.js").read_text("utf-8")
    return set(re.findall(r'^\s*"((?:[^"\\]|\\.)*)": \[', source, re.MULTILINE))


def plain(node):
    """Text of a literal, an f-string or a sum of them. Values become a digit."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else "7"
    if isinstance(node, ast.JoinedStr):
        return "".join(map(plain, node.values))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return plain(node.left) + plain(node.right)
    return "7"


def values(node):
    """The parts of a text that plain() cannot read."""
    if isinstance(node, ast.JoinedStr):
        return [part.value for part in node.values if isinstance(part, ast.FormattedValue)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return values(node.left) + values(node.right)
    return [] if isinstance(node, ast.Constant) else [node]


def visible(file):
    """Every Chinese phrase in a module that a person can read, with its line."""
    for top in ast.parse(file.read_text("utf-8")).body:
        name = getattr(top, "name", None) or ast.unparse(getattr(top, "targets", [top])[0])
        if (file.name, name) in FOR_AGENTS:
            continue
        queue = [(top, False)]
        while queue:
            node, shown = queue.pop()
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                continue  # A docstring.
            if isinstance(node, ast.Call):
                called = getattr(node.func, "attr", getattr(node.func, "id", ""))
                if getattr(getattr(node.func, "value", None), "id", "") == "re":
                    continue
                shown = shown or called in SHOWN
            if isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)):
                text = plain(node)
                if re.match("(SELECT|INSERT|UPDATE|DELETE) ", text):
                    text = "</>".join(re.findall("'([^']*)'", text))
                if HAN.search(text) and (shown or "。" in text or "</" in text):
                    parts = re.split(r"<[^>]*>", text)
                    parts += re.findall(r'(?:placeholder|aria-label|title|alt)="([^"]*)"', text)
                    yield from ((node.lineno, html.unescape(part).strip()) for part in parts if HAN.search(part))
                if values(node) != [node]:
                    queue += [(child, shown) for child in values(node)]
                    continue
            queue += [(child, shown) for child in ast.iter_child_nodes(node)]


class Translation(unittest.TestCase):
    maxDiff = None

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

    def test_no_visible_text_is_left_in_chinese(self):
        in_browser, missing = dashboard_messages(), []
        for file in [*sorted((ROOT / "board").glob("*.py")), ROOT / "launch.py"]:
            for line, text in visible(file):
                # A value beside the text can be its own element, so also try without it.
                options = {text, text.strip("7")}
                if not options & in_browser and all(HAN.search(i18n.translate(t, "en")) for t in options):
                    missing.append(f"{file.name}:{line} {text}")
        self.assertEqual(missing, [], "Add these to every file in board/locales/")

    def test_dashboard_scripts_only_use_listed_messages(self):
        listed, missing = dashboard_messages(), []
        for file in sorted((ROOT / "skills/dashboard/assets/studio").glob("*.js")):
            script = file.read_text("utf-8")
            missing.extend(
                f"{file.name} {literal}"
                for literal in re.findall(r"\btx\('((?:[^'\\]|\\.)+)'", script)
                if HAN.search(literal) and literal not in listed
            )
            missing.extend(
                f"{file.name} {template}"
                for template in re.findall(r"\btx`([^`]+)`", script)
                if re.sub(r"\$\{[^}]*\}", "{}", template) not in listed
            )
        self.assertEqual(missing, [], "Add these to skills/dashboard/assets/studio/locale.js")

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
