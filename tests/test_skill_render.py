"""Contracts for a skill dashboard, independent of the optional local server."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "skills" / "dashboard"
sys.path.insert(0, str(SKILL / "scripts"))

import oad
from oadlib import Oops, demo, page


class OfflineLooks(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(os.environ, {"OAD_HOME": home.name})
        env.start()
        self.addCleanup(env.stop)

    def test_studio_uses_no_font_or_cover_files_and_keeps_the_same_content(self):
        for look in page.LOOKS:
            if look in page.PLAIN:
                continue
            with self.subTest(look=look):
                html = demo.build("shop", "en", look)
                self.assertLess(len(html.encode()), 500_000)
                for extra in ("data:image/webp", "data:font/woff2", "@font-face", 'src="/static/'):
                    self.assertFalse(extra in html, f"{extra} embedded in {look}")
                self.assertIn('id="share"', html)
                self.assertIn("Best sellers", html)
                self.assertIn("Oat soap", html)
                self.assertIn("default-src 'none'", html)

    def test_studio_words_are_optional_and_partial(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            oad.main(["translate", "de", "--studio"])
        raw = output.getvalue()
        words = json.loads(raw[raw.index("{\n"):])
        dictionary = words.pop("studio")
        self.assertIn("Templates", dictionary)
        self.assertIn("Growth Pulse", dictionary)
        self.assertIn("Two {}-day periods", dictionary)
        page.save_words("de", {**words, "share": "Teilen"})
        page.save_words("de", {"studio": {"Templates": "Vorlagen"}})
        page.save_words("de", {"names": {"Revenue": "Umsatz"}})
        self.assertEqual(page.own_words("de")["studio"], {"Templates": "Vorlagen"})
        pending = io.StringIO()
        with contextlib.redirect_stdout(pending):
            oad.main(["translate", "de", "--studio"])
        remaining = pending.getvalue()
        labels = json.loads(remaining[remaining.index("{\n"):])["studio"]
        self.assertNotIn("Templates", labels)
        self.assertIn("Growth Pulse", labels)
        for key in ("Umsatz", "Teilen", "Vorlagen"):
            self.assertIn(key, demo.build("shop", "de", "growth"))
        self.assertNotIn("Vorlagen", demo.build("shop", "de", "today"))

    def test_studio_rejects_lost_placeholders_or_invalid_translation(self):
        for bad in (["oops"], {"Templates": 25}, {"Two {}-day periods": "Zwei Perioden"}):
            with self.subTest(bad=bad), self.assertRaisesRegex(Oops, "studio"):
                page.save_words("de", {**page.english(), "studio": bad})

    def test_text_never_becomes_markup_in_any_layout(self):
        tricky = "</script><template>\u2028 & \u2029"
        for look in ("signal", "today"):
            board = {"title": tricky, "slug": "owner", "sources": [], "lang": "en", "look": look}
            text = page.render(board, [], [], example=True)
            self.assertNotIn(tricky, text)
            self.assertIn(r"\u003c/script>\u003ctemplate>", text)


if __name__ == "__main__":
    unittest.main()
