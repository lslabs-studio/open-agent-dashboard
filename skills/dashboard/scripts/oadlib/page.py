"""Write the finished page: one file, no server, nothing loaded from the internet."""

import json
import locale
import os
import re
from datetime import datetime
from functools import lru_cache

from . import REPO, Oops, store

LANGUAGES = ("en", "zh-TW", "zh-CN", "ja")
PLAIN = ("today", "dark", "screen")
LOOKS = (*PLAIN, "growth", "analytics", "signal", "flow", "journal", "calendar", "rank", "changes", "wall")


def system_language():
    given = os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    if not given:
        try:
            given = locale.getlocale()[0] or ""
        except ValueError:
            given = ""
    return given or "English"


def language(value=None):
    """One of the four that come with the program, or any other the person's AI has written the words for."""
    low = (value or system_language()).lower().replace("_", "-")
    if low.startswith(("zh-tw", "zh-hk", "zh-hant", "zh-mo", "chinese (traditional")):
        return "zh-TW"
    if low.startswith(("zh", "chinese")):
        return "zh-CN"
    if low.startswith(("ja", "japanese")):
        return "ja"
    tag = tag_of(low.partition(".")[0])
    return next((t for t in (tag, tag.partition("-")[0]) if t and t != "en" and own_words(t)), "en")


def tag_of(value):
    """'KO_kr' -> 'ko-KR'. Empty when it is not a language code."""
    parts = (value or "").replace("_", "-").split("-")
    if not re.fullmatch(r"[A-Za-z]{2,3}", parts[0]) or any(not re.fullmatch(r"[A-Za-z0-9]{2,8}", p) for p in parts[1:]):
        return ""
    return "-".join([parts[0].lower(), *(p.upper() if len(p) == 2 else p.capitalize() for p in parts[1:])])


def _own_file(tag):
    return store.home() / "words" / f"{tag}.json"


def own_words(tag):
    return store.load(_own_file(tag), None) if tag else None


def english():
    """Every sentence of the page, with {0} and {1} where names and numbers go."""
    return store.load(store.SKILL / "assets" / "sentences.json", {})


def save_words(tag, given):
    """Keep a translation. A lost {0} would hide a number, so that is refused."""
    if not isinstance(given, dict):
        raise Oops("Send the same JSON back with the values translated.")
    before = own_words(tag) or {"names": {}}
    names = given.pop("names", {})
    wanted = english()
    words = {**{k: v for k, v in before.items() if k in wanted}, **{k: v for k, v in given.items() if k in wanted}}
    if missing := [k for k in wanted if not isinstance(words.get(k), str) or not words[k].strip()]:
        raise Oops("Still to translate: " + ", ".join(missing))
    for key, text in words.items():
        if set(re.findall(r"\{\d\}", text)) != set(re.findall(r"\{\d\}", wanted[key])):
            raise Oops(f'"{key}" must keep exactly these places for numbers and names: ' + (" ".join(sorted(set(re.findall(r"{.}", wanted[key])))) or "none") + f". English: {wanted[key]}")
    if not isinstance(names, dict) or any(not isinstance(v, str) for v in names.values()):
        raise Oops('"names" must map each English name to its translation.')
    store.write(_own_file(tag), json.dumps({**words, "names": {**before["names"], **{k: v.strip() for k, v in names.items() if v.strip()}}}, ensure_ascii=False, indent=1))


def look(value):
    if value not in LOOKS:
        raise Oops("Looks: " + ", ".join(LOOKS))
    return value


@lru_cache(maxsize=1)
def _words():
    return store.load(store.SKILL / "assets" / "words.json", {})


def word(text, lang):
    if lang not in LANGUAGES:
        return (own_words(lang) or {"names": {}})["names"].get(text, text)
    found = _words().get(text)
    return found[LANGUAGES.index(lang) - 1] if found and lang != "en" else text


def invitation(names, lang, style="today"):
    """What a friend pastes into their own AI. Source names only."""
    listed = ("、" if lang in LANGUAGES[1:] else ", ").join(word(n, lang) for n in names)
    text = own_words(lang)["invite"].replace("{0}", REPO).replace("{1}", listed) if lang not in LANGUAGES else {
        "en": f"Read {REPO} and set it up for me. I want one page that shows: {listed}. Walk me through it one step at a time.",
        "zh-TW": f"讀 {REPO} 並幫我設定好。我想要一個頁面，能看到：{listed}。一次帶我做一步。",
        "zh-CN": f"读 {REPO} 并帮我设置好。我想要一个页面，能看到：{listed}。一次带我做一步。",
        "ja": f"{REPO} を読んで、セットアップしてください。{listed} を1ページで見たいです。1ステップずつ案内してください。",
    }[lang]
    return text if style in ("today", "dark") else text + f" (look: {style})"


def alert_text(cards, lang):
    form = {"en": "{} down {}%", "zh-TW": "{}變差 {}%", "zh-CN": "{}变差 {}%", "ja": "{} が {}% 悪化"}
    if lang not in LANGUAGES:
        return ", ".join(f"{c['name']} {c['change']:+}%" for c in cards)
    if lang == "en":
        return ", ".join(f"{c['name']} {'down' if c['change'] < 0 else 'up'} {abs(c['change'])}%" for c in cards)
    return "、".join(form[lang].format(c["name"], abs(c["change"])) for c in cards)


def quiet_text(cards, lang):
    names = dict.fromkeys(f"{c['source']}" for c in cards)
    form = {"en": "No new numbers from {} for days, so warnings cannot work", "zh-TW": "{}好幾天沒有新數字了，提醒暫時無法運作",
            "zh-CN": "{}好几天没有新数字了，提醒暂时无法工作", "ja": "{}の新しい数字が数日ありません。お知らせが働きません"}
    form = form[lang] if lang in form else own_words(lang)["quiet"].replace("{0}", "{}")
    return form.replace("{}", ("、" if lang in LANGUAGES[1:] else ", ").join(names))


def render(board, cards, lists, saved=None, example=False):
    from . import recipes
    names = list(dict.fromkeys(e["name"] if e["source"] in ("agent", "example") else recipes.get(e["source"])["name"]
                               for e in board["sources"]))
    if board.get("look", "today") not in PLAIN:
        from . import looks
        return looks.render(board, cards, example)
    times = [s["at"] for s in (saved or {}).values() if s.get("at")]
    payload = {"title": board["title"], "slug": board["slug"], "question": board.get("question", ""), "lang": board["lang"], "look": board.get("look", "today"),
               "window": board.get("window", 7), "alert": board.get("alert"), "cards": cards, "lists": lists, "example": example,
               "updated": max(times, default=datetime.now().astimezone().isoformat(timespec="seconds")),
               "invitation": invitation(names, board["lang"]), "repo": REPO,
               **({} if board["lang"] in LANGUAGES else {"words": {k: v for k, v in own_words(board["lang"]).items() if k != "names"}})}
    text = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    template = (store.SKILL / "assets" / "page.html").read_text(encoding="utf-8")
    return re.sub(r"/\*DATA\*/null", lambda _: text, template, count=1)
