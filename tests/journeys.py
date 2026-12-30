"""Simulated first visits against the real app and real public data.

These are scripted personas, not people. Each one starts the app in an empty data folder,
types a sentence and looks at the result, the way the page allows. Compare two versions:

    python tests/journeys.py --app ../older-checkout --app . --out results.json

Needs Playwright and a network connection. It never signs in anywhere. GitHub allows 60 reads
an hour without signing in, so repeated runs can fail there until the next hour.
"""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HAN = re.compile("[\u3400-\u9fff]")
DESKTOP, PHONE = (1280, 860), (390, 844)

# name, locale, time zone, window, sentence, expected sources, goal of the visit
PERSONAS = [
    ("Writer, US, phone", "en-US", "America/New_York", PHONE,
     "How popular is coffee on Wikipedia?", 1, "number"),
    ("Office worker, Japan", "ja-JP", "Asia/Tokyo", DESKTOP,
     "ウィキペディアの東京タワーの閲覧数を毎日見たい", 1, "number"),
    ("Retired teacher, Taiwan, keyboard only", "zh-TW", "Asia/Taipei", DESKTOP,
     "幫我看 GitHub octocat/Hello-World 有幾個星星", 1, "number"),
    ("Package author, India", "en-IN", "Asia/Kolkata", DESKTOP,
     "compare react and vue npm downloads every day", 2, "number"),
    ("Developer, China", "zh-CN", "Asia/Shanghai", DESKTOP,
     "跟踪 facebook/react 的星星数量", 1, "number"),
    ("Maintainer, France", "fr-FR", "Europe/Paris", DESKTOP,
     "Show stars and forks of astral-sh/uv", 1, "number"),
    ("Data scientist, Brazil, phone", "pt-BR", "America/Sao_Paulo", PHONE,
     "pypi downloads for pandas every Monday at 9am", 1, "number"),
    ("Shop owner, UK", "en-GB", "Europe/London", DESKTOP,
     "how many people visit my website and my Instagram followers", 2, "setup"),
    ("Marketer, Japan, phone", "ja-JP", "Asia/Tokyo", PHONE,
     "週次の検索クリック数とサイト訪問者数を見たい", 2, "setup"),
    ("Video creator, US", "en-US", "America/Los_Angeles", DESKTOP,
     "my YouTube subscribers", 0, "explained"),
    ("Developer with a typo, Taiwan", "zh-TW", "Asia/Taipei", DESKTOP,
     "每天看 GitHub octocat/Hello-Wrold 的星數", 0, "explained"),
]

TEXT = """[...document.querySelectorAll('body *')]
  .filter(e=>e.offsetParent&&!e.closest('[data-user],script,style,code,select,textarea,#name,#goal,.context'))
  .flatMap(e=>[...e.childNodes].filter(n=>n.nodeType===3&&n.data.trim()).map(n=>n.data.trim()))"""


class App:
    def __init__(self, folder, home, port):
        python = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        self.folder = Path(folder).resolve()
        self.python = str(next(p for p in (self.folder / ".venv" / python, Path(sys.executable)) if p.exists()))
        self.env = dict(
            os.environ, OPEN_AGENT_DASHBOARD_HOME=str(home), OPEN_AGENT_DASHBOARD_PORT=str(port), PYTHONUTF8="1"
        )

    def run(self, *args):
        return subprocess.check_output(
            [self.python, "open_agent_dashboard.py", *args],
            cwd=self.folder, env=self.env, encoding="utf-8", creationflags=HIDDEN,
        ).strip()

    def start(self):
        """Run the service without a window. Version 0.6.0 opens a console when it starts its own."""
        self.service = subprocess.Popen(
            [self.python, "open_agent_dashboard.py", "serve"],
            cwd=self.folder, env=self.env, creationflags=HIDDEN,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            with socket.socket() as probe:
                probe.settimeout(0.2)
                if not probe.connect_ex(("127.0.0.1", int(self.env["OPEN_AGENT_DASHBOARD_PORT"]))):
                    return
            time.sleep(0.1)
        raise RuntimeError("The app did not start.")

    def stop(self):
        self.run("stop")
        self.service.wait(15)


def native(texts, locale):
    """Share of visible text a reader of this language can expect to understand."""
    if locale.startswith("zh"):
        return True
    if locale.startswith("ja"):
        return not any(re.search("[這個們與嗎麼沒還請從讓選擇連結資料來源]{2}", t) for t in texts)
    return not any(HAN.search(t) for t in texts)


def submit_goal(page, sentence, keyboard):
    button = page.locator(".compose .primary")
    if keyboard:
        page.locator("#goal").focus()
        page.keyboard.type(sentence)
        button.focus()
    else:
        page.fill("#goal", sentence)
    begin = time.monotonic()
    with page.expect_navigation():
        if keyboard:
            page.keyboard.press("Enter")
        else:
            button.click()
    page.wait_for_load_state()
    page.wait_for_timeout(300)
    return begin


def visit(browser, app, persona, shots):
    name, locale, zone, (width, height), sentence, sources, aim = persona
    context = browser.new_context(
        locale=locale, timezone_id=zone, viewport={"width": width, "height": height}, has_touch=width < 500
    )
    page = context.new_page()
    page.set_default_timeout(20_000)
    row = {"who": name, "sentence": sentence, "aim": aim, "reached": False, "seconds": None}
    try:
        page.goto(app.run("welcome", "--no-browser"))
        page.wait_for_timeout(800)
        row["start_page_readable"] = native(page.evaluate(TEXT), locale)
        begin = submit_goal(page, sentence, keyboard="keyboard" in name)
        bid = re.search("/b/([a-f0-9]+)", page.url)
        if bid:
            script = "fetch('/api/boards/'+location.pathname.split('/').pop()).then(r=>r.json())"
            while time.monotonic() - begin < 25:
                board = page.evaluate(script)
                if all(s["status"] == "ok" for s in board["sources"]):
                    row["seconds"] = round(time.monotonic() - begin, 1)
                    break
                page.wait_for_timeout(150)
            page.wait_for_timeout(1500)
            row["sources"] = len(board["sources"])
            row["days_of_history"] = max(
                (sum(p["value"] is not None for p in m["points"]) for m in board["metrics"]), default=0
            )
            row["time_zone_right"] = board["timezone"] == page.evaluate("Intl.DateTimeFormat().resolvedOptions().timeZone")
            row["reached"] = aim == "number" and row["seconds"] is not None and row["sources"] == sources
        elif "/setup/" in page.url:
            (board,) = json.loads(app.run("list"))["boards"]
            row["sources"] = len(json.loads(app.run("read", board["id"]))["sources"])
            row["reached"] = aim == "setup" and row["sources"] == sources
        else:
            row["kept_the_sentence"] = page.locator("#goal").count() == 1 and page.input_value("#goal") == sentence
            problem = page.locator("#problem" if page.locator("#problem").count() else "main p").first
            row["message"] = " ".join(problem.inner_text().split())[:200]
            row["reached"] = aim == "explained" and row["kept_the_sentence"]
        row["result_readable"] = native(page.evaluate(TEXT), locale)
        if shots:
            page.screenshot(path=shots / (re.sub(r"\W+", "-", name).lower() + ".png"))
    except (Error, KeyError) as error:
        row["error"] = str(error).splitlines()[0][:160]
    context.close()
    return row


def first_visit(browser, folder, port, persona, shots):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        app = App(folder, home, port)
        app.start()
        try:
            row = visit(browser, app, persona, shots)
        finally:
            app.stop()
    json.dump(row, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.stdout.flush()
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--app", action="append", help="checkout to test, repeat to compare")
    parser.add_argument("--out", type=Path, help="write every observation as JSON")
    parser.add_argument("--shots", type=Path, help="save the last screen of each visit")
    parser.add_argument("--port", type=int, default=8797)
    args = parser.parse_args()
    results = {}
    with sync_playwright() as tools:
        browser = tools.chromium.launch(executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"))
        for number, folder in enumerate(args.app or [ROOT]):
            shots = args.shots and args.shots / str(number)
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
            rows = results[f"{number}:{Path(folder).resolve().name}"] = [
                first_visit(browser, folder, args.port, persona, shots) for persona in PERSONAS
            ]
            sys.stdout.write(f"{folder}: {sum(r['reached'] for r in rows)} of {len(rows)} visits reached their aim\n")
        browser.close()
    if args.out:
        args.out.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
