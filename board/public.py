"""Public daily statistics that need no account.

npm, PyPI and Wikimedia publish finished history, so a new dashboard opens with a real
trend. GitHub only reports today's totals and builds its history from the first snapshot.
"""

import re
import time
from datetime import UTC, date, datetime, timedelta
from difflib import SequenceMatcher
from functools import lru_cache
from urllib.parse import quote, unquote, urlencode

from .connectors import ConnectorError, _github, _number
from .connectors import _request as _once
from .spec import NAMES, PUBLIC, Problem

DAYS = 60
_WIKI = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"


def _request(url, pauses=(1, 3)):
    """Public services limit short bursts. Wait briefly instead of failing the first view."""
    for pause in pauses:
        try:
            return _once(url)
        except ConnectorError as exc:
            if exc.code not in (429, 503):
                raise
            time.sleep(pause)
    return _once(url)


def _window(now):
    end = now.astimezone(UTC).date() - timedelta(days=1)
    return end - timedelta(days=DAYS - 1), end


def _npm(target, now):
    start, end = _window(now)
    url = f"https://api.npmjs.org/downloads/range/{start}:{end}/{quote(target, safe='@/')}"
    rows = sorted((date.fromisoformat(r["day"]), _number(r["downloads"])) for r in _request(url)["downloads"])
    # npm lists days it has not counted yet as zero at the end of the range.
    while rows and rows[-1][1] == 0 and end - rows[-1][0] < timedelta(days=3):
        rows.pop()
    return {day: {"downloads": count} for day, count in rows}


def _pypi(target, now):
    data = _request(f"https://pypistats.org/api/packages/{quote(target)}/overall?mirrors=false")
    start, end = _window(now)
    days = ((date.fromisoformat(row["date"]), row["downloads"]) for row in data["data"])
    return {day: {"downloads": _number(count)} for day, count in days if start <= day <= end}


@lru_cache(maxsize=512)
def _article(target):
    """Follow a redirect to the page that owns the statistics. Failures are not cached."""
    language, _, title = target.partition(":")
    query = {"action": "query", "format": "json", "formatversion": 2, "redirects": 1, "titles": title}
    page = _request(f"https://{language}.wikipedia.org/w/api.php?{urlencode(query)}")["query"]["pages"][0]
    if page.get("missing") or page.get("invalid"):
        raise ConnectorError(f"維基百科沒有「{title}」這個條目。", 404)
    return language, page["title"]


def _wikipedia(target, now):
    language, title = _article(target)
    start, end = _window(now)
    name = quote(title.replace(" ", "_"), safe="")
    data = _request(f"{_WIKI}{language}.wikipedia/all-access/user/{name}/daily/{start:%Y%m%d}/{end:%Y%m%d}")
    return {
        datetime.strptime(row["timestamp"][:8], "%Y%m%d").date(): {"views": _number(row["views"])}
        for row in data["items"]
    }


FETCH = {"github": _github, "npm": _npm, "pypi": _pypi, "wikipedia": _wikipedia}


def _similar(target):
    language, _, title = target.partition(":")
    query = {"action": "query", "format": "json", "list": "search", "srsearch": title, "srlimit": 3}
    try:
        found = _request(f"https://{language}.wikipedia.org/w/api.php?{urlencode(query)}")
        close = [
            row["title"]
            for row in found["query"]["search"]
            if SequenceMatcher(None, row["title"].lower(), title.lower()).ratio() > 0.5
        ]
        return "、".join(close)
    except (ConnectorError, KeyError, TypeError):
        return ""


def _exists(need, now):
    kind, target = need["kind"], need["target"]
    if kind == "github":
        _github(target, now)
    elif kind == "npm":
        _request("https://api.npmjs.org/downloads/point/last-week/" + quote(target, safe="@/"))
    elif kind == "pypi":
        _request(f"https://pypistats.org/api/packages/{quote(target)}/recent")
    else:
        _article(target)


def verify(needs, now):
    """Catch a mistyped name before creating a dashboard that can never fill."""
    for need in needs:
        if need["kind"] not in PUBLIC:
            continue
        try:
            _exists(need, now)
        except ConnectorError as exc:
            if exc.code != 404:
                continue  # Offline or busy. The scheduler retries on its own.
            name = need["target"].partition(":")[2] if need["kind"] == "wikipedia" else need["target"]
            message = f"{NAMES[need['kind']]} 找不到「{name}」，請核對名稱。"
            if need["kind"] == "wikipedia" and (similar := _similar(need["target"])):
                message += f"是不是要看：{similar}？"
            raise Problem(message, 404) from None


# --- Reading names out of a sentence -------------------------------------------------

_NAMED = {
    "wikipedia": r"wikipedia|wiki(?![a-z])|維基百科|维基百科|維基|维基|ウィキペディア",
    "npm": r"(?<![a-z0-9_@/.-])npm(?:js)?(?![a-z0-9_/-])",
    "pypi": r"(?<![a-z0-9_/.-])(?:pypi|pip)(?![a-z0-9_/-])",
}
_URLS = {
    "wikipedia": r"https?://([a-z-]{2,14})(?:\.m)?\.wikipedia\.org/(?:wiki|zh-[a-z]+)/([^\s?#，。、]+)",
    "npm": r"https?://(?:www\.)?npmjs\.com/package/((?:@[a-z0-9._~-]+/)?[a-z0-9._~-]+)",
    "pypi": r"https?://pypi\.org/project/([a-z0-9._-]+)/?",
}
_QUOTED = re.compile(r"[「『“\"《]([^」』”\"》]{1,120})[」』”\"》]")
_TAIL = re.compile(
    r"[。;；\n]|[，,]?\s*(?:如果|若|跌|少|減少|减少|下降|下滑|比上|跟前|跟上|週比|周比|並|并|就|再?通知|提醒|用[^，,]{0,20}(?:風格|风格|版面|樣式|样式)"
    r"|(?:and |then )?(?:please )?(?:alert|notify|tell|let|remind|email|warn)\b|\bif\b|\bwhen\b|\buse\b|で(?:通知|知らせ))",
    re.IGNORECASE,
)
_NOISE = re.compile(
    r"(?:每天|每日|每週[一二三四五六日天]?|每周[一二三四五六日天]?|每星期[一二三四五六日天]?|毎日|毎朝|毎週(?:[月火水木金土日]曜日?)?)"
    r"|(?:凌晨|清晨|早上|上午|中午|下午|晚上|午前|午後|朝|夜)|[0-9零一二兩两三四五六七八九十]+\s*[點点時时](?:半|[0-9一二三四五十]+分)?(?:に)?"
    r"|\b(?:every\s?day|daily|weekly|every (?:week|morning|evening|night|\w+day)|each day|on \w+days?)\b"
    r"|\b(?:at )?\d{1,2}(?::\d\d)?\s*(?:[ap]m)?\b(?=\s|$|[,，])"
    r"|幫我|帮我|請|请|我想|想要|想|追蹤|追踪|跟蹤|跟踪|看看|看|查看|知道|顯示|显示|觀察|观察"
    r"|上的|條目|条目|頁面|页面|詞條|词条|套件|包的|的?(?:每日)?(?:瀏覽量|浏览量|瀏覽數|浏览数|瀏覽|浏览|觀看|观看|訪問量|访问量|流量|熱度|热度|人氣|人气|下載量|下载量|下載數|下载数|下載|下载)(?:變化|变化|趨勢|趋势)?"
    r"|の?(?:記事|ページ)?の?(?:閲覧数|アクセス数|ダウンロード数|ページビュー|閲覧|ダウンロード)(?:を|が)?|(?:を)?(?:見たい|見る|追跡(?:する|したい)?|確認(?:する|したい)?|知りたい)"
    r"|\b(?:please|track|show|watch|see|monitor|compare|follow|check|get|give me|want to|i|me|my|how popular (?:is|are)|how many (?:people|times)|popularity"
    r"|page\s?views?|views?|visits?|traffic|downloads?|installs?|articles?|pages?|packages?|entry|entries|stats|statistics|numbers?|trends?|of|for|on|from|the|about|to|is|are|read|reads|visit|look(?:ing)? (?:at|up)|in)\b",
    re.IGNORECASE,
)
_SPLIT = re.compile(r"[、，,&＆/]|\s+(?:and|vs\.?|versus|or)\s+|\s+[和與与跟及と]\s+|(?<=..)[和與与跟及と](?=..)", re.IGNORECASE)
# Generic words that would otherwise read as Google Analytics.
_TRAFFIC = re.compile(r"traffic|流量|訪問量|访问量|アクセス数", re.IGNORECASE)
_EDGE = " 　的之をがはにの:：-–—.?？!！"
_PACKAGE = {
    "npm": re.compile(r"(?<![\w@/.-])(@[a-z0-9~-][a-z0-9._~-]*/[a-z0-9._~-]+|[a-z0-9][a-z0-9._-]*[a-z0-9]|[a-z])(?![\w/])", re.IGNORECASE | re.ASCII),
    "pypi": re.compile(r"(?<![\w@/.-])([a-z0-9][a-z0-9._-]*[a-z0-9])(?![\w/])", re.IGNORECASE | re.ASCII),
}


def _language(title, sentence):
    if re.search("[\u3040-\u30ff]", title) or re.search("[\u3040-\u30ff]", sentence):
        return "ja"
    return "zh" if re.search("[\u4e00-\u9fff]", title) else "en"


def _clean(part):
    return re.sub(r"\s+", " ", part).strip(_EDGE)


def _names(kind, part):
    part = _NOISE.sub(" ", _TAIL.split(part, maxsplit=1)[0])
    if kind == "wikipedia":
        return [name for name in map(_clean, _SPLIT.split(part)) if name]
    words = {"and", "or", "vs", "versus", "the", "a", "with"}
    return [m[1] for m in _PACKAGE[kind].finditer(part) if m[1].lower() not in words]


def _target(kind, name, sentence):
    if kind == "npm":
        return name.lower()
    if kind == "pypi":
        return re.sub(r"[-_.]+", "-", name).lower()
    return _language(name, sentence) + ":" + name


def _sides(text, marker, others):
    """The words after and before a platform name that can belong to it."""
    edges = [m for m in others.finditer(text) if not _TRAFFIC.fullmatch(m[0])]
    stops = [m.end() for m in edges if m.end() <= marker.start()]
    stops += [m.end() for m in re.finditer(r"[。;；\n]", text[: marker.start()])]
    starts = [m.start() for m in edges if m.start() >= marker.end()]
    named = (re.compile(name, re.IGNORECASE).search(text, marker.end()) for name in _NAMED.values())
    starts += [m.start() for m in named if m]
    return (marker.end(), min(starts, default=len(text))), (max(stops, default=0), marker.start())


def _claimed(kind, text, spans):
    for start, stop in spans:
        part = text[start:stop]
        if names := _QUOTED.findall(part) or _names(kind, part):
            return names[:6], start, stop
    hint = {"wikipedia": "維基百科 台積電", "npm": "npm react", "pypi": "PyPI requests"}[kind]
    raise Problem(f"請寫出要看哪一個，例如「{hint}」。")


def extract(text, others):
    """Take npm, PyPI and Wikipedia requests out of a sentence.

    Returns the needs and the sentence with those names blanked, so that an article
    called "Threads" or a package called "x" is never read as a social account.
    """
    sentence, found = text, []

    def add(kind, target):
        if (kind, target) not in found:
            found.append((kind, target))

    def url(kind):
        def replace(match):
            if kind == "wikipedia":
                add(kind, match[1] + ":" + unquote(match[2]).replace("_", " "))
            else:
                add(kind, _target(kind, match[1], sentence))
            return " "

        return replace

    for kind, pattern in _URLS.items():
        text = re.sub(pattern, url(kind), text, flags=re.IGNORECASE)
    for kind, pattern in _NAMED.items():
        while marker := re.search(pattern, text, re.IGNORECASE):
            names, start, stop = _claimed(kind, text, _sides(text, marker, others))
            part = text[start:stop]
            for name in names:
                add(kind, _target(kind, name, sentence))
                part = part.replace(name, " " * len(name))
            text = text[:start] + _TRAFFIC.sub(lambda m: " " * len(m[0]), part) + text[stop:]
            text = text[: marker.start()] + " " * len(marker[0]) + text[marker.end() :]
    return [{"kind": kind, "target": target} for kind, target in found], text
