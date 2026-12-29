"""Normalize agent declarations into deterministic, safe data-only plans."""

import json
import math
import re
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

NAMES = {
    "gsc": "Google Search Console",
    "ga4": "Google Analytics 4",
    "github": "GitHub",
    "npm": "npm",
    "pypi": "PyPI",
    "wikipedia": "維基百科",
    "github_report": "GitHub 日報",
    "inbox": "Agent 日報",
}
BUILTIN = {
    "gsc": {
        "clicks": ("搜尋點擊", "次"),
        "impressions": ("搜尋曝光", "次"),
        "ctr": ("點閱率", "%"),
        "position": ("平均排名", "名"),
    },
    "ga4": {"users": ("網站訪客", "人"), "sessions": ("工作階段", "次"), "views": ("網頁瀏覽", "次")},
    "github": {"stars": ("Stars", ""), "forks": ("Forks", ""), "issues": ("未結案 Issues 與 PR", "")},
    "npm": {"downloads": ("下載", "次")},
    "pypi": {"downloads": ("下載", "次")},
    "wikipedia": {"views": ("條目瀏覽", "次")},
}
# Read directly from public services. Never needs an account, an agent or setup.
PUBLIC = ("github", "npm", "pypi", "wikipedia")
# Fixed reporting zone and days until a service has finished counting.
SETTLED = {
    "gsc": ("America/Los_Angeles", 3),
    "github": ("UTC", 0),
    "npm": ("UTC", 2),
    "pypi": ("UTC", 2),
    "wikipedia": ("UTC", 2),
}
_TARGETS = {
    "npm": (r"(?:@[a-z0-9~-][a-z0-9._~-]*/)?[a-z0-9._~-]{1,214}", "npm 套件請寫名稱，例如 react。"),
    "pypi": (r"[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?", "PyPI 套件請寫名稱，例如 requests。"),
    "wikipedia": (r"[a-z]{2,3}(?:-[a-z]{2,10}){0,2}:[^\n#<>\[\]|{}]{1,200}", "維基百科請寫語言和條目，例如 zh:台灣。"),
}


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check_keys(body, keys):
    if not isinstance(body, dict) or set(body) - set(keys.split()):
        raise Problem("欄位不符合規格，請查詢 dashboard_catalog。")


def string(value, limit, blank=False):
    if not isinstance(value, str) or len(value) > limit or (not blank and not value.strip()):
        raise Problem(f"文字欄位格式不符，長度限制 {limit} 字。")
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise Problem("請提供單行文字。")
    return value.strip()


def metric(provider, value):
    if provider in BUILTIN:
        if not isinstance(value, str) or value not in BUILTIN[provider]:
            raise Problem("請確認來源支援此指標。")
        label, unit = BUILTIN[provider][value]
        fmt = {"ctr": "percent", "position": "decimal"}.get(value, "number")
        return {"key": value, "label": label, "unit": unit, "format": fmt}
    check_keys(value, "key label unit format")
    key = string(value.get("key"), 40)
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", key) or key in ("constructor", "prototype"):
        raise Problem("指標代碼請用英文字母開頭，可包含數字及底線。")
    fmt = value.get("format", "number")
    if fmt not in ("number", "decimal", "percent"):
        raise Problem("格式需為 number、decimal 或 percent。")
    return {
        "key": key,
        "label": string(value.get("label"), 60),
        "format": fmt,
        "unit": string(value.get("unit", "%" if fmt == "percent" else ""), 12, True),
    }


def _target(provider, value):
    target = string(value, 512, True)
    if provider == "github" and (
        not re.fullmatch("[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}", target)
        or target.split("/")[1] in (".", "..")
    ):
        raise Problem("請寫出公開的 GitHub 專案，例如 facebook/react。")
    if provider in _TARGETS and not re.fullmatch(_TARGETS[provider][0], target):
        raise Problem(_TARGETS[provider][1])
    if provider == "github_report" and (
        not re.fullmatch(
            r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}/(?:dashboard|open-agent-dashboard|relay)/[A-Za-z0-9_-]{1,64}\.json", target
        )
        or target.split("/")[1] in (".", "..")
    ):
        raise Problem("GitHub 報表請用 owner/repo/dashboard/name.json。")
    if provider == "inbox" and target:
        raise Problem("inbox 不需要 target。")
    if provider == "ga4" and target and not re.fullmatch("[0-9]+", target):
        raise Problem("請提供 GA4 數字資源 ID。")
    if provider == "gsc" and target and not target.startswith(("http://", "https://", "sc-domain:")):
        raise Problem("請提供完整的 Search Console 資源名稱。")
    return target


def source_spec(src):
    check_keys(src, "provider label target metrics interval_minutes daily_at")
    p = string(src.get("provider"), 16)
    if p not in NAMES:
        raise Problem("目前支援 gsc、ga4、github、npm、pypi、wikipedia、github_report 與 inbox。")
    raw = src.get("metrics", list(BUILTIN.get(p, {})))
    if not isinstance(raw, list) or not 1 <= len(raw) <= 16:
        raise Problem("每個來源需指定 1–16 項指標。")
    fields = [metric(p, k) for k in raw]
    if len({m["key"] for m in fields}) != len(fields):
        raise Problem("同一來源的指標不可重複。")
    target = _target(p, src.get("target", ""))
    spec = {
        "provider": p,
        "label": string(src.get("label", NAMES[p]), 80),
        "target": target,
        "metrics": fields,
    }
    if "daily_at" in src:
        t = string(src.get("daily_at"), 5)
        if (
            p == "inbox"
            or "interval_minutes" in src
            or not re.fullmatch("(?:[01][0-9]|2[0-3]):[0-5][0-9]", t)
        ):
            raise Problem("定時拉取請指定 HH:MM，不能同時指定更新間隔。")
        spec["daily_at"] = t
    else:
        interval = src.get("interval_minutes", 1440)
        lower = 15 if p in ("github", "github_report", "inbox") else 60
        if type(interval) is not int or not lower <= interval <= 43200:
            raise Problem(f"更新間隔需為 {lower} 到 43200 分鐘。")
        spec["interval_minutes"] = interval
    return spec


def plan(body):
    check_keys(body, "title goal timezone sources")
    tz = string(body.get("timezone", "Asia/Taipei"), 64)
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise Problem("無法載入時區。請使用 IANA 名稱並確認已安裝 tzdata。") from None
    sources = body.get("sources")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 16:
        raise Problem("請提供 1–16 個資料來源。")
    specs = [source_spec(s) for s in sources]
    if len(set(map(dump, specs))) != len(specs):
        raise Problem("資料來源重複，請分別命名。")
    return {
        "title": string(body.get("title"), 100),
        "goal": string(body.get("goal", ""), 300, True),
        "timezone": tz,
        "sources": specs,
    }


def validate_point(payload, fields, external=False):
    check_keys(payload, "day values")
    try:
        day = payload["day"]
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise Problem("日期請用 YYYY-MM-DD。") from None
    keys = {m["key"] for m in fields}
    values = payload.get("values")
    if not isinstance(values, dict) or not keys.issubset(values) or (external and keys != set(values)):
        raise Problem("請完整回報設定的指標，無資料時填 null。")
    for key in keys:
        n = values[key]
        if n is not None and (type(n) not in (int, float) or abs(n) > 1e18 or not math.isfinite(n)):
            raise Problem("指標只能使用有限數字或 null。")
    return day, dump({k: values[k] for k in keys})
