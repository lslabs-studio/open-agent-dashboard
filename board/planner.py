"""Compile a bounded monitoring goal. No commands or credentials in this contract."""

import math
import re
import unicodedata
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .spec import BUILTIN, NAMES, Problem, check_keys, source_spec, string

SOCIAL = {
    "instagram": "Instagram",
    "facebook": "Facebook",
    "threads": "Threads",
    "x": "X",
}
SOCIAL_FIELDS = {
    "views": ("瀏覽", "次"),
    "likes": ("按讚", "次"),
    "replies": ("留言", "則"),
    "followers": ("粉絲", "人"),
    "reach": ("觸及", "人"),
}
DEFAULTS = {
    "gsc": ["clicks", "impressions"],
    "ga4": ["users", "sessions"],
    "github": ["stars"],
}
KINDS = {**{key: NAMES[key] for key in DEFAULTS}, **SOCIAL}


def source_for(need, plan):
    """Inbox cadence is an expectation. The orchestrator owns its actual dispatch."""
    kind = need["kind"]
    if kind in BUILTIN:
        return {
            "provider": kind,
            "label": need["label"],
            "metrics": need["metrics"],
            "daily_at": plan["daily_at"],
            "target": need["target"],
        }
    fields = []
    for key in need["metrics"]:
        label, unit = SOCIAL_FIELDS[key]
        fields.append({"key": key, "label": f"{SOCIAL[kind]} {label}", "unit": unit})
    return {
        "provider": "inbox",
        "label": need["label"],
        "metrics": fields,
        "interval_minutes": 1440 if plan["weekday"] is None else 10080,
    }


def _need(raw):
    # A proposal may come back from a host. Rebuild only input fields below,
    # never accept a host's recommendation as proof of a connection.
    check_keys(raw, "kind label target preferred metrics recommendation")
    kind = string(raw.get("kind"), 30).lower()
    if kind not in KINDS:
        raise Problem("目前支援搜尋、網站、GitHub、IG、Facebook、Threads 與 X。")
    requested = raw.get("metrics", DEFAULTS.get(kind, ["views"]))
    if not isinstance(requested, list) or not requested or len(requested) > 16:
        raise Problem("請為每個角色指定要追蹤的數字。")
    fields = BUILTIN.get(kind, SOCIAL_FIELDS)
    if any(not isinstance(key, str) or key not in fields for key in requested):
        raise Problem(f"{KINDS[kind]} 不支援指定指標。")
    metrics = set(requested)
    if kind == "gsc" and "ctr" in metrics:
        metrics.update(["clicks", "impressions"])
    if kind == "gsc" and "position" in metrics:
        metrics.add("impressions")
    target = string(raw.get("target", ""), 512, True)
    if kind in SOCIAL and target and not re.fullmatch(r"@?[\w.-]{1,100}", target):
        raise Problem("請使用社群帳號名稱或資源 ID。")
    if (
        kind == "gsc"
        and target
        and not re.fullmatch(r"(?:https?://|sc-domain:)[\w.-]+[/\w.%-]*", target)
    ):
        raise Problem("請指定 Search Console 的網域資源或網址前置字元。")
    return {
        "kind": kind,
        "metrics": [key for key in fields if key in metrics],
        "target": target,
        "label": string(raw.get("label", KINDS[kind]), 80),
        "preferred": string(raw.get("preferred", ""), 80, True),
    }


def _number(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise Problem(f"{name}必須是 {low} 到 {high} 之間的整數。")
    return value


def _policy(body):
    pct = body.get("drop_pct")
    if pct is not None and (
        type(pct) not in (int, float) or not 0 < pct <= 100 or not math.isfinite(pct)
    ):
        raise Problem("請指定大於 0 且不超過 100 的跌幅百分比。")
    notify = body.get("notify", pct is not None)
    if type(notify) is not bool:
        raise Problem("請指定是否通知。")
    notes = body.get("warnings", [])
    if not isinstance(notes, list) or len(notes) > 12:
        raise Problem("請確認未支援的項目。")
    return {
        "notify": notify,
        "drop_pct": pct,
        "warnings": [string(x, 300) for x in notes],
    }


def validate_plan(body):
    """A host can submit semantic fields directly. Validate before creating anything."""
    check_keys(
        body,
        "title goal timezone daily_at weekday window_days drop_pct notify needs warnings",
    )
    needs = body.get("needs")
    if not isinstance(needs, list) or not 1 <= len(needs) <= 16:
        raise Problem("請指定至少一項可追蹤的資料來源。")
    tasks = [_need(item) for item in needs]
    if len({n["kind"] for n in tasks}) != len(tasks):
        raise Problem(
            "每張看板同一平台限一個角色，請合併指標或分開建立不同帳號的看板。"
        )
    timezone = string(body.get("timezone", "Asia/Taipei"), 64)
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise Problem("請確認時區，例如 Asia/Taipei。") from exc
    at = string(body.get("daily_at", "08:00"), 5)
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at, re.ASCII):
        raise Problem("請用 24 小時制指定 HH:MM。")
    weekday = body.get("weekday")
    if weekday is not None:
        _number(weekday, 0, 6, "星期")
    title = "、".join(KINDS[n["kind"]] for n in tasks)
    goal = string(body.get("goal"), 300)
    if re.search(
        r"(?:token|password|api[_-]?key|client_secret)\s*[:=]|bearer\s+\S+|https?://\S+@",
        goal,
        re.IGNORECASE,
    ):
        raise Problem("需求中不要附上密碼或權杖，請使用本機授權連結。")
    result = {
        "title": string(body.get("title", title), 100),
        "goal": goal,
        "timezone": timezone,
        "daily_at": at,
        "weekday": weekday,
        "window_days": _number(body.get("window_days", 7), 1, 90, "比較天數"),
        "needs": tasks,
        **_policy(body),
    }
    for task in tasks:
        source_spec(source_for(task, result))
    return result


def _word(pattern):
    return r"(?<![a-z0-9_])(?:" + pattern + r")(?![a-z0-9_])"


_PROVIDERS = {
    "gsc": _word(r"gsc|(?:google )?search(?: console)?|seo") + r"|搜尋|搜索|自然搜寻",
    "ga4": _word(
        r"ga4|google analytics(?: 4)?|web(?:site)? traffic|site traffic|traffic"
    )
    + r"|(?:網站|网站|站內|站内)?流量|(?:網站|网站|網頁|网页)(?:訪客|访客|瀏覽|浏览)",
    "github": _word("github"),
    "instagram": _word("ig|instagram"),
    "facebook": _word("fb|facebook") + r"|臉書|脸书",
    "threads": _word("threads") + r"|脆文",
    "x": _word("x|twitter") + r"|推特",
}
_METRICS = {
    "clicks": r"點擊|点击|點選|clicks?",
    "impressions": r"曝光|展示次數|展示次数|impressions?",
    "ctr": _word("ctr") + r"|點閱率|点击率|點擊率|click.through rate",
    "position": r"排名|position|ranking",
    "users": r"使用者|訪客|访客|用戶|用户|visitors?|users?",
    "sessions": r"工作階段|工作阶段|会话|sessions?",
    "views": r"瀏覽|浏览|觀看|观看|views?",
    "likes": r"按讚|按赞|點讚|点赞|讚數|赞数|likes?",
    "replies": r"留言|評論|评论|回覆|回复|replies|comments?",
    "followers": r"追蹤者|追踪者|追蹤人數|追踪人数|粉絲|粉丝|followers?",
    "reach": r"觸及|触及|覆蓋人數|覆盖人数|reach",
    "stars": r"星數|星数|星標|星标|stars?",
    "forks": r"分叉|forks?",
    "issues": r"議題|议题|issues?",
}
_PROVIDER_RE = re.compile(
    "|".join(f"(?P<{k}>{v})" for k, v in _PROVIDERS.items()), re.IGNORECASE
)
_AGENTS = {
    "Muse": r"(?:meta )?muse",
    "Grok Bot": r"grok(?: ?bot)?",
    "Dots": r"(?:openai |chatgpt )?dots?",
    "Perplexity Computer": r"perplexity(?: computer)?",
    "Lindy": "lindy",
    "OpenClaw": "openclaw",
    "Hermes Agent": r"hermes(?: agent)?",
    "Manus": "manus",
    "Codex": "codex",
    "Claude Code": "claude code",
    "Gemini": "gemini",
    "Claude Cowork": r"(?:claude )?cowork",
    "Claude Duet": r"(?:claude )?duet",
    "ChatGPT": "chatgpt",
    "Claude": "claude",
    "WorkBuddy": r"work ?buddy",
    "Genspark": "genspark",
    "Kimi Claw": r"kimi ?claw",
    "Cursor": "cursor",
    "Copilot": r"(?:microsoft )?copilot",
}
_AGENT_RE = re.compile(_word("|".join(_AGENTS.values())), re.IGNORECASE)
_JOINED = re.compile(r"(?:[\s,/、與与和及，+&]|and)*", re.IGNORECASE)
_REPO = re.compile(
    r"(?<![\w./-])(?:https?://)?(?:www\.)?(?:github\.com/)?"
    r"([A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100})(?![A-Za-z0-9_/.-])",
    re.IGNORECASE | re.ASCII,
)
_HANDLE = re.compile(r"(?<![a-z0-9_.])@[a-z0-9_.-]+", re.IGNORECASE)
_SITE = re.compile(r"(?:sc-domain:|https?://)[a-z0-9._-]+(?:/[a-z0-9._%-]*)*", re.IGNORECASE)
_GA_ID = re.compile(
    r"(?:ga4|google analytics(?: 4)?)\s*(?:資源|资源|property|id)?\s*[:#]?\s*(\d{3,})",
    re.IGNORECASE,
)


def _brand(value):
    for name, pattern in _AGENTS.items():
        if re.fullmatch(pattern, value.strip(), re.IGNORECASE):
            return name
    return value.strip()


def _single(values, what, default=""):
    choices = set(values)
    if len(choices) > 1:
        raise Problem(f"出現多個{what}，請為這張看板指定一個。")
    return next(iter(choices), default)


def _agents_before_after(before, after, first):
    prefix = re.split(r"[，,、。;；\n]", before)[-1]
    leading = list(_AGENT_RE.finditer(prefix))
    if leading and (
        first
        or not re.search(r"交給|交给|給|给|by ", prefix[: leading[-1].start()], re.IGNORECASE)
    ):
        return _brand(leading[-1].group())
    suffix = re.split(r"[，,、。;；\n]", after)[0]
    following = _AGENT_RE.search(suffix)
    if following and re.search(r"交給|交给|給|给|用|由|by |via |using ", suffix, re.IGNORECASE):
        return _brand(following.group())
    return ""


def _fields(kind, phrase, notes):
    requested = {
        key for key, pattern in _METRICS.items() if re.search(pattern, phrase, re.IGNORECASE)
    }
    valid = requested.intersection(BUILTIN.get(kind, SOCIAL_FIELDS))
    if requested - valid or re.search(
        r"互動率|互动率|engagement rate|轉換率|转化率|conversion rate", phrase, re.IGNORECASE
    ):
        if not valid:
            raise Problem(f"{KINDS[kind]} 尚未支援這項指標，無法自動代換。")
        notes.append(f"{KINDS[kind]} 僅追蹤已支援的指標，請核對分工。")
    return valid


def _role_markers(text):
    matches = list(_PROVIDER_RE.finditer(text))
    roles = [(m.start(), m.end(), m.lastgroup) for m in matches]
    for kind in ("gsc", "ga4"):
        if any(role[2] == kind for role in roles):
            continue
        metrics = (
            ("clicks", "impressions", "ctr", "position")
            if kind == "gsc"
            else ("users", "sessions")
        )
        found = re.search("|".join(_METRICS[key] for key in metrics), text, re.IGNORECASE)
        if found and (not roles or found.start() < roles[0][0] or kind == "ga4"):
            roles.append((found.start(), found.start(), kind))
    return sorted(roles)


def _find_targets(text):
    repos = []

    def replace_repo(match):
        value = match[1].rstrip(".").removesuffix(".git")
        if (
            all(_PROVIDER_RE.fullmatch(part) for part in value.split("/"))
            and "github.com/" not in match[0].lower()
        ):
            return match[0]
        repos.append(value)
        return " GitHub "

    clean = text
    if re.search(r"github|星數|星数|stars?|forks?|issues?", text, re.IGNORECASE):
        clean = _REPO.sub(replace_repo, text)
    targets = {
        "github": _single(repos, "GitHub 專案"),
        "gsc": _single(_SITE.findall(clean), "搜尋資源"),
        "ga4": _single(_GA_ID.findall(clean), "GA4 資源"),
    }
    return _SITE.sub(" ", clean), targets


def _role_phrase(phrases, index):
    """Share the next metric only across a list of adjacent social providers."""
    kind, after = phrases[index]
    if kind in SOCIAL:
        for next_kind, phrase in phrases[index + 1 :]:
            if next_kind not in SOCIAL or not _JOINED.fullmatch(after):
                break
            after = phrase
    return _HANDLE.sub(" ", after)


def _roles(text, notes):
    cleaned, targets = _find_targets(text)
    roles = _role_markers(_HANDLE.sub(lambda m: " " * len(m.group()), cleaned))
    tasks = {}
    phrases = []
    for i, (start, end, kind) in enumerate(roles):
        stop = roles[i + 1][0] if i + 1 < len(roles) else len(cleaned)
        # Some traffic markers already contain a metric, e.g. 網站訪客.
        phrases.append((kind, cleaned[start if kind == "ga4" else end : stop]))
    for i, (start, _, kind) in enumerate(roles):
        before = cleaned[roles[i - 1][1] if i else 0 : start]
        after = phrases[i][1]
        account = (
            _single(_HANDLE.findall(after), "社群帳號")
            if kind in SOCIAL
            else targets[kind]
        )
        task = tasks.setdefault(
            kind, {"kind": kind, "target": "", "metrics": [], "preferred": ""}
        )
        preferred = _agents_before_after(before, after, i == 0)
        if not preferred and i and _JOINED.fullmatch(before):
            preferred = tasks[roles[i - 1][2]]["preferred"]
        for key, value in (("preferred", preferred), ("target", account)):
            task[key] = _single(
                filter(None, (task[key], value)), KINDS[kind] + "角色或資源"
            )
        task["metrics"].extend(_fields(kind, _role_phrase(phrases, i), notes))
    if not tasks:
        raise Problem(
            "請說明要看的來源，例如網站流量、搜尋點擊、IG 或 GitHub 專案星數。"
        )
    for task in tasks.values():
        if not task["metrics"]:
            del task["metrics"]
    return list(tasks.values())


_CHINESE = "零一二三四五六七八九"
_NUM = r"[0-9零一二兩两三四五六七八九十]+"
_CLOCK = re.compile(
    rf"(凌晨|清晨|早上|早晨|上午|中午|下午|晚上|晚間|晚间)?\s*(?<![a-z0-9])({_NUM})"
    rf"(?:\s*[點点時时](半|{_NUM})?分?|:(\d{{1,2}})|(?=\s*[ap]m\b))\s*([ap]m\b)?",
    re.IGNORECASE,
)
_EN_DAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
_WEEK = re.compile(
    r"(?:每(?:個|个)?(?:週|周|星期|禮拜|礼拜))([一二三四五六日天1-7])|"
    + _word("|".join(_EN_DAYS)),
    re.IGNORECASE,
)


def _integer(value):
    n = value.replace("兩", "二").replace("两", "二")
    if n.isascii() and n.isdigit():
        return int(n)
    if re.fullmatch(r"[一二三四五六七八九]?十[一二三四五六七八九]?", n):
        first, _, last = n.partition("十")
        return 10 * _CHINESE.index(first or "一") + _CHINESE.index(last or "零")
    if all(ch in _CHINESE for ch in n):
        return int("".join(str(_CHINESE.index(ch)) for ch in n))
    raise Problem("數字格式不明，請使用阿拉伯數字。")


def _clock(match):
    period, h, chinese_minute, minute, suffix = match.groups()
    hour = _integer(h)
    mins = 30 if chinese_minute == "半" else _integer(chinese_minute or minute or "0")
    if suffix or period:
        _number(hour, 0, 12, "小時")
        evening = (
            period in ("下午", "晚上", "晚間", "晚间") or (suffix or "").lower() == "pm"
        )
        if period == "中午":
            evening = hour < 6 or hour == 12
        hour = hour % 12 + (12 if evening else 0)
    _number(hour, 0, 23, "小時")
    _number(mins, 0, 59, "分鐘")
    return f"{hour:02d}:{mins:02d}"


def _schedule(text):
    if re.search(
        r"每隔|每\s*\d*\s*(?:小時|小时|分鐘|分钟|月)|即時|实时|hourly|monthly|every \d+ (?:hours?|minutes?|days?)",
        text,
        re.IGNORECASE,
    ):
        raise Problem("一句話建板目前支援每天或每週固定時間更新。")
    if re.search(
        r"每(?:週|周|星期)[一二三四五六日天1-7]\s*[,，、和及]\s*(?:週|周|星期)?[一二三四五六日天](?![點点時时])",
        text,
    ):
        raise Problem("每週請指定一個固定執行日。")
    weekdays = []
    for m in _WEEK.finditer(text):
        if not m[1]:
            weekdays.append(_EN_DAYS.index(m.group().lower()))
        elif m[1] in "日天":
            weekdays.append(6)
        else:
            weekdays.append(_integer(m[1]) - 1)
    if not weekdays and re.search(
        r"每(?:週|周|星期)|週報|周报|weekly|every week", text, re.IGNORECASE
    ):
        weekdays.append(0)
    if weekdays and re.search(r"每天|每日|every day|daily", text, re.IGNORECASE):
        raise Problem("同時指定每天與每週，請為這張看板選一個頻率。")
    weekday = _single(weekdays, "執行日", None)
    dates_removed = _WEEK.sub(" ", text)
    clocks = [_clock(m) for m in _CLOCK.finditer(dates_removed)]
    if not clocks:
        clocks = [
            f"{int(t):02}:00" for t in re.findall(r"\bat\s+(\d{1,2})\b", text, re.IGNORECASE)
        ]
    return _single(clocks, "執行時間", "08:00"), weekday


def _rule(text, notes):
    notify = bool(
        re.search(
            r"通知|提醒|警報|警报|告訴我|告诉我|alert|notify|let me know|remind",
            text,
            re.IGNORECASE,
        )
    )
    muted = re.search(
        r"(?:不要|不用|不必|無需|无需|別|别|不|勿)\s*(?:再)?(?:通知|提醒)|(?:do not|don't|no) (?:notify|alert)",
        text,
        re.IGNORECASE,
    )
    percentages = [
        float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", text, re.IGNORECASE)
    ]
    percentages.extend(_integer(x) for x in re.findall(rf"百分之({_NUM})", text))
    for n, tail in re.findall(rf"({_NUM})\s*成([一二三四五六七八九0-9]?)", text):
        percentages.append(_integer(n) * 10 + _integer(tail or "0"))
    drop = bool(
        re.search(
            r"下降|下滑|減少|减少|少|下跌|跌|掉|drop|fall|decreas|declin|down\b",
            text,
            re.IGNORECASE,
        )
    )
    if percentages and not drop:
        raise Problem("目前百分比條件僅支援與前期相比的跌幅，請明確指定下降門檻。")
    pct = _single(percentages, "跌幅門檻", None)
    if drop and pct is None and notify and not muted:
        pct = 20
        notes.append("未指定跌幅，先依下降達 20% 的規則提醒。")
    return notify and not muted, pct


_ZONE = re.compile(
    r"(?:Asia|America|Europe|Africa|Antarctica|Arctic|Atlantic|Australia|Indian|Pacific|Etc)"
    r"/[A-Za-z0-9_+/-]+|(?:UTC|GMT)(?:[+-]\d+(?::\d\d)?)?"
)


def _zone(text, default):
    zones = _ZONE.findall(text)
    if re.search("台北時間|臺北時間|台北时间", text):
        zones.append("Asia/Taipei")
    chosen = _single(zones, "時區", default)
    if chosen in ("UTC+8", "UTC+08:00", "GMT+8", "GMT+08:00"):
        chosen = "Asia/Taipei"
    return _ZONE.sub(" ", text), chosen


def _constraints(text):
    negative = re.search(
        r"(?:不要|不用|勿|別|别|排除|不想|不准|禁止|without |exclude |do not |don't )"
        r"(?!(?:再)?(?:通知|提醒|alert|notify))[^。，,;；]*",
        text,
        re.IGNORECASE,
    )
    if negative and (
        _PROVIDER_RE.search(negative.group()) or _AGENT_RE.search(negative.group())
    ):
        raise Problem("請只列出允許的來源和 Agent，避免誤用已排除的授權。")
    if re.search(
        r"(?:低於|低于|高於|高于|below |above )\s*\d+|(?:上升|成長|成長率|增长|上漲|上涨|增加|漲|涨|increase).{0,8}通知",
        text,
        re.IGNORECASE,
    ):
        raise Problem("本機版僅支援與前期相比的跌幅通知或定時摘要。")


def parse_goal(text, timezone="Asia/Taipei"):
    """The local fallback is intentionally deterministic and requires no model account."""
    goal = string(text, 300)
    text = unicodedata.normalize("NFKC", goal)
    _constraints(text)
    text, timezone = _zone(text, timezone)
    notes = []
    if re.search(
        r"youtube|tiktok|linkedin|抖音|小紅書|小红书|蝦皮|虾皮|銷售|销售|營收|营收|訂單|订单|轉換|转化|revenue|orders|sales",
        text,
        re.IGNORECASE,
    ):
        notes.append("部分平台或商業指標尚未支援，只會建立下列已辨識的來源與指標。")
    if re.search(r"原因|歸因|归因|why|causes?|貼文排行", text, re.IGNORECASE):
        notes.append("可依指標變化建議優先查核項目，僅憑彙總數字無法證明原因。")
    if re.search(r"发文|發文|寄信|send email", text, re.IGNORECASE):
        notes.append("本機版僅提供看板與通知，不會代為發文或寄信。")
    time, weekday = _schedule(text)
    notify, pct = _rule(text, notes)
    windows = [
        _integer(n) for n in re.findall(rf"({_NUM})\s*(?:天|日|days?)", text, re.IGNORECASE)
    ]
    windows.extend(
        7 * _integer(n) for n in re.findall(rf"({_NUM})\s*(?:週|周|weeks?)", text, re.IGNORECASE)
    )
    window = _single(
        windows, "比較天數", 1 if re.search("昨天|昨日|yesterday", text, re.IGNORECASE) else 7
    )
    return validate_plan(
        {
            "goal": goal,
            "timezone": timezone,
            "needs": _roles(text, notes),
            "daily_at": time,
            "weekday": weekday,
            "window_days": window,
            "drop_pct": pct,
            "notify": notify,
            "warnings": notes,
        }
    )


def _eligible(need, option):
    if not option["automatic"] or need["kind"] not in option["kinds"]:
        return False
    if not set(need["metrics"]).issubset(option["metrics"]):
        return False
    preferred = need.get("preferred")
    if preferred and _brand(preferred).casefold() != _brand(option["name"]).casefold():
        return False
    requested, actual = need.get("target"), option.get("target")
    return not (requested and requested != actual and (actual or option["authorized"]))


def _rank(option):
    cost = option.get("cost")
    return (
        not option["authorized"],
        not option["verified"],
        cost is None,
        cost or 0,
        option.get("priority", 100),
        option["id"],
    )


def recommend(need, candidates):
    """Only consider paths that cover the whole role, including explicit constraints."""
    eligible = sorted((o for o in candidates if _eligible(need, o)), key=_rank)
    if not eligible:
        label = need.get("preferred") or need.get("label") or need["kind"]
        return {
            "selected": None,
            "reason": f"{label} 尚無符合指標和資源的自動交件路徑。",
            "alternatives": [],
        }
    picks = [o["id"] for o in eligible]
    targets = {o.get("target") for o in eligible if o["authorized"] and o.get("target")}
    if not need.get("target") and len(targets) > 1:
        return {
            "selected": None,
            "reason": "有多個獲准的資源，請選擇要追蹤的帳號或網站。",
            "alternatives": picks,
        }
    best = eligible[0]
    if not best["authorized"]:
        reason = "需要授權，完成後會先驗證本期交件。"
    elif not best["verified"]:
        reason = "已有授權，仍須試讀並驗證交件。"
    else:
        reason = "沿用已驗證的來源與自動交件路徑。"
    if best.get("cost") is None:
        reason += "實際用量未知。"
    return {
        "selected": picks[0],
        "reason": best["name"] + " " + reason,
        "alternatives": picks[1:],
    }
