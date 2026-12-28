"""A first-time reader copies from the README. Every example and local link must work."""

import re
import unittest
from pathlib import Path

from board.planner import parse_goal
from board.spec import PUBLIC

ROOT = Path(__file__).resolve().parents[1]
READMES = sorted(ROOT.glob("README*.md"))


class Docs(unittest.TestCase):
    def test_local_links_exist(self):
        for file in (*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "skills").rglob("*.md")):
            for link in re.findall(r"\]\(([^)#\s]+)", file.read_text(encoding="utf-8")):
                if not link.startswith(("http", "#")) and not link.startswith("OpenAgentDashboard-"):
                    self.assertTrue((file.parent / link).exists(), f"{file.name}: {link}")

    def test_readme_examples_need_no_sign_in(self):
        self.assertEqual(len(READMES), 4)
        for file in READMES:
            text = file.read_text(encoding="utf-8")
            table = re.findall(r"^\| [^|`]+ \| `([^`]+)` \|$", text, re.MULTILINE)
            kinds = [{n["kind"] for n in parse_goal(goal)["needs"]} for goal in table]
            self.assertEqual(kinds, [{"wikipedia"}, {"npm"}, {"pypi"}, {"github"}], file.name)
            self.assertLessEqual(set().union(*kinds), set(PUBLIC))
            self.assertEqual(parse_goal(table[1])["weekday"], 0)
            (request,) = re.findall(r"^> (.+)$", text, re.MULTILINE)
            self.assertEqual({n["kind"] for n in parse_goal(request)["needs"]}, {"instagram", "x", "threads"})
