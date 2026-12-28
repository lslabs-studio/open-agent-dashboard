"""Put the try-it page together from the skill's own page and words: python docs/try/build.py

With Node.js it also renews assets/sentences.json, the list an AI translates for other languages."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[1] / "skills" / "dashboard"
sys.path.insert(0, str(SKILL / "scripts"))

from oadlib import REPO, sheets


def words():
    return {"date": sheets._DATE_HEAD.pattern, "not_added": sheets._NOT_ADDED.pattern, "level": sheets._LEVEL.pattern, "crowd": sheets._CROWD.pattern, "names": sheets._NAMES.pattern,
            "sign": sheets._SIGN, "tail": sheets._TAIL, **{k: getattr(sheets, "_" + k.upper()).pattern for k in ("fresh", "price", "item", "total", "status", "failed", "items")},
            "signs": sheets._SIGNS, "mainland": sheets._MAINLAND.pattern, "months": sheets._MONTHS, "zeros": sheets._ZEROS, "weekdays": sheets._WEEKDAYS,
            "less": sheets._LESS.pattern, "more": sheets._MORE.pattern, "codes": sheets._CODES}


def sentences():
    """The English sentences of page.html, with {0} and {1} where the numbers and names go."""
    page = (SKILL / "assets" / "page.html").read_text(encoding="utf-8")
    table = page[page.index("const T={"):page.index("// Any other language:")]
    script = table + ";console.log(JSON.stringify(Object.fromEntries(Object.entries(T.en).map(([k,v])=>[k,typeof v==='function'?v('{0}','{1}','{2}'):v]))))"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    return {**json.loads(done.stdout), "invite": "Read {0} and set it up for me. I want one page that shows: {1}. Walk me through it one step at a time.",
            "quiet": "No new numbers from {0} for days, so warnings cannot work"}


def build():
    parts = {"WORDS": words(), "PAGE": (SKILL / "assets" / "page.html").read_text(encoding="utf-8"), "REPO": REPO}
    text = (HERE / "template.html").read_text(encoding="utf-8")
    text = text.replace("/*SHEET*/", (HERE / "sheet.js").read_text(encoding="utf-8").strip())
    return re.sub(r"/\*(WORDS|PAGE|REPO)\*/null", lambda m: json.dumps(parts[m[1]], ensure_ascii=False).replace("<", "\\u003c"), text)


if __name__ == "__main__":
    if shutil.which("node"):
        (SKILL / "assets" / "sentences.json").write_text(json.dumps(sentences(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (HERE / "index.html").write_text(build(), encoding="utf-8", newline="\n")
