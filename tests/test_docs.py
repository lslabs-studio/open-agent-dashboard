"""A first-time reader copies from the README. Every example and local link must work."""

import re
import unittest
from pathlib import Path

from board.planner import parse_goal
from board.spec import PUBLIC

ROOT = Path(__file__).resolve().parents[1]
SERVER = [ROOT / "docs" / f"SERVER{lang}.md" for lang in ("", ".zh-TW", ".zh-CN", ".ja")]
READMES = [ROOT / f"README{lang}.md" for lang in ("", ".zh-TW", ".zh-CN", ".ja")]


class Docs(unittest.TestCase):
    def test_first_click_works_without_a_hosted_site(self):
        for file, lang in zip(READMES, ("en", "zh-TW", "zh-CN", "ja"), strict=True):
            text = file.read_text(encoding="utf-8")
            self.assertIn(f"(docs/try/index.html#{lang})", text)
            self.assertNotIn("lslabs-studio.github.io", text)
            self.assertIn("cryptography", text)
            self.assertIn("OAD_KEYS=file", text)
            self.assertIn("docs/SERVER", text)
            self.assertIn("(SECURITY.md)", text)
        self.assertTrue((ROOT / "docs/try/index.html").is_file())
        for file in (*SERVER, ROOT / "docs/SHARING.md"):
            self.assertNotIn("lslabs-studio.github.io", file.read_text(encoding="utf-8"))

    def test_local_links_exist(self):
        for file in (*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "skills").rglob("*.md")):
            for link in re.findall(r"\]\(([^)#\s]+)", file.read_text(encoding="utf-8")):
                if not link.startswith(("http", "#")) and not link.startswith("OpenAgentDashboard-"):
                    self.assertTrue((file.parent / link).exists(), f"{file.name}: {link}")

    def test_readme_examples_need_no_sign_in(self):
        for file in SERVER:
            text = file.read_text(encoding="utf-8")
            table = re.findall(r"^\| [^|`]+ \| `([^`]+)` \|$", text, re.MULTILINE)
            kinds = [{n["kind"] for n in parse_goal(goal)["needs"]} for goal in table]
            self.assertEqual(kinds, [{"wikipedia"}, {"npm"}, {"pypi"}, {"github"}], file.name)
            self.assertLessEqual(set().union(*kinds), set(PUBLIC))
            self.assertEqual(parse_goal(table[1])["weekday"], 0)
            (request,) = re.findall(r"^> (.+)$", text, re.MULTILINE)
            self.assertEqual({n["kind"] for n in parse_goal(request)["needs"]}, {"instagram", "x", "threads"})

    def test_every_readme_starts_with_the_same_one_line(self):
        for file in READMES:
            text = file.read_text(encoding="utf-8")
            first = re.search(r"```text\n(.+?)\n```", text, re.DOTALL)[1]
            self.assertIn("https://github.com/lslabs-studio/open-agent-dashboard", first, file.name)
            self.assertLess(text.index("```text"), 1500, f"{file.name}: the way to start should be on the first screen")
            for image in re.findall(r"!\[[^\]]+\]\((?!https:)([^)]+)\)", text):
                self.assertTrue((ROOT / image).exists(), f"{file.name}: {image}")
