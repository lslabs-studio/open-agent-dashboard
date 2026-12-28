"""Take the README pictures again from the example pages: uv run --with playwright python tests/shots.py"""

import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main(channel=None):
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as play:
        browser = play.chromium.launch(channel=channel)
        for lang in ("en", "zh-TW", "zh-CN", "ja"):
            subprocess.run([sys.executable, ROOT / "skills/dashboard/scripts/oad.py", "--home-folder", folder, "--pages-folder", folder,
                            "example", "shop", "--lang", lang, "--no-open"], check=True, stdout=subprocess.DEVNULL)
            page = browser.new_page(viewport={"width": 1120, "height": 900}, device_scale_factor=2, color_scheme="light", locale=lang)
            page.goto((Path(folder) / "example-shop.html").as_uri())
            page.wait_for_timeout(400)
            page.screenshot(path=ROOT / f"screenshots/today-{lang}.png")
            page.click("#share")
            page.wait_for_timeout(400)
            with page.expect_download() as saved:
                page.click("#s-save")
            saved.value.save_as(ROOT / f"screenshots/share-{lang}.png")
            page.close()
        browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
