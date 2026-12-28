"""Deterministic comparisons shared by chat, the viewer, and alert delivery."""

from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from zoneinfo import ZoneInfo

from .spec import SETTLED, Problem

_METHODS = {
    "users": "日均",
    "reach": "日均",
    "followers": "期末快照",
    "stars": "期末快照",
    "forks": "期末快照",
    "issues": "期末快照",
    "ctr": "總點擊 ÷ 總曝光",
    "position": "曝光加權平均",
}
_REQUIRES = {"ctr": ("clicks", "impressions"), "position": ("position", "impressions")}
_SOURCE_GAPS = {
    "auth_required": ("尚未授權", "請連結正確的帳號與資源。"),
    "error": ("最近一次更新失敗", "請檢查來源的同步紀錄。"),
    "pending": ("等待本期資料", "收到資料後會重新判讀。"),
    "paused": ("已暫停", "恢復後才會繼續追蹤。"),
    "stale": ("資料過期", "請核對本期的交付進度。"),
}
_ACTIONS = {
    "clicks": "先查曝光和點閱率的變化，再比對各頁面的差異。",
    "impressions": "先查哪些搜尋字詞或頁面的曝光減少最多。",
    "ctr": "先比較不同搜尋字詞及頁面的點閱率。",
    "position": "先檢查排名變動最大的搜尋字詞與頁面。",
    "users": "先比較各流量來源的日均活躍使用者。",
    "issues": "核對最近關閉或重新開啟的 Issues 和 PR。",
}


def _settings(rule):
    window = rule.get("window_days", 7)
    threshold = rule.get("drop_pct")
    if type(window) is not int or not 1 <= window <= 182:
        raise Problem("請設定 1 至 182 天的比較期間。")
    if threshold is not None and (
        type(threshold) not in (int, float) or not 0 <= threshold <= 100
    ):
        raise Problem("請設定 0 至 100 的跌幅百分比。")
    return window, threshold


def _period(source, data, board_zone, now, size):
    kind = source.get("kind") or source["provider"]
    fixed_zone, lag = SETTLED.get(kind, (None, 1))
    zone = fixed_zone or source.get("timezone") or board_zone
    today = now.astimezone(ZoneInfo(zone)).date()
    cutoff = today if kind == "github" else today - timedelta(days=1)
    # A late correction does not advance the coverage of this source.
    latest = max((day for day in data if day <= cutoff.isoformat()), default=None)
    expected = source.get("expected_day")
    due = min(date.fromisoformat(expected), cutoff) if expected else cutoff
    if not expected and lag > 1:
        due -= timedelta(days=lag - 1)
    end = max(due, date.fromisoformat(latest)) if latest else due
    days = [(end - timedelta(days=i)).isoformat() for i in reversed(range(2 * size))]
    return {
        "timezone": zone,
        "latest_day": latest,
        "expected_day": due.isoformat(),
        "start": days[size],
        "end": days[-1],
        "previous_start": days[0],
        "previous_end": days[size - 1],
    }, days


def _total(data, days):
    return sum(Fraction(str(data[day])) for day in days)


def _value(key, columns, days):
    if key in _REQUIRES:
        weights = columns["impressions"]
        total = _total(weights, days)
        if not total:
            return None
        if key == "ctr":
            return 100 * _total(columns["clicks"], days) / total
        return (
            sum(
                Fraction(str(columns[key][d])) * Fraction(str(weights[d])) for d in days
            )
            / total
        )
    values = columns[key]
    method = _METHODS.get(key)
    if method == "期末快照":
        return Fraction(str(values[days[-1]]))
    if method == "日均":
        return _total(values, days) / len(days)
    return _total(values, days)


def _number(value):
    if value is None:
        return None
    return int(value) if value.denominator == 1 else round(float(value), 6)


def _skip(item, status, reason, action):
    return dict(item, status=status, reason=reason, action=action)


def _percent(value, signed=False):
    text = f"{value:,.2f}".rstrip("0").rstrip(".")
    if text in ("0", "-0"):
        return "0%"
    sign = "+" if signed and value > 0 else ""
    return sign + text + "%"


def _click_investigation(columns, days, size):
    impressions = columns.get("impressions", {})
    if any(impressions.get(day) is None for day in days):
        return _ACTIONS["clicks"]
    before, after = days[:size], days[size:]
    prior = _total(impressions, before)
    recent = _total(impressions, after)
    if not prior or not recent:
        return "其中一期曝光為零，請先核對搜尋曝光。"
    delta = _number(100 * (recent - prior) / prior)
    exposure = f"曝光 {_percent(delta, signed=True)}" if delta else "曝光持平"
    rates = [_percent(_number(_value("ctr", columns, w))) for w in (before, after)]
    return f"{exposure}，點閱率 {rates[0]} → {rates[1]}。先查各頁面的點擊變化。"


def _compare(item, key, pair, threshold):
    previous, current = pair
    if current is None or previous is None:
        return _skip(
            item, "unavailable", "期間曝光為零，無法計算。", "請檢查曝光資料。"
        )
    if previous == 0:
        delta = (
            _percent(item["current"], signed=True)
            if item["unit"] == "%"
            else f"{item['current']:+,}"
        )
        return _skip(
            item,
            "no_baseline",
            f"前期為零，增減 {delta}，無法換算百分比。",
            "待前期有非零數值後再比較變化率。",
        )
    change = 100 * (current - previous) / abs(previous)
    # Rank is ordinal: moving from 10th to 5th is an improvement.
    adverse = change if key == "position" else -change
    triggered = (
        threshold is not None and adverse > 0 and adverse >= Fraction(str(threshold))
    )
    item["change_pct"] = _number(change)
    item["status"] = "alert" if triggered else "ok"
    if item["unit"] == "%":
        values = f"{_percent(item['previous'])} → {_percent(item['current'])}"
    else:
        unit = " " + item["unit"] if item["unit"] else ""
        values = f"{item['previous']:,} → {item['current']:,}{unit}"
    item["reason"] = (
        f"{item['aggregation']} {values}（{_percent(item['change_pct'], signed=True)}）"
    )
    item["action"] = (
        _ACTIONS.get(key, "請比對兩期的每日明細，確認變化集中在哪幾天。")
        if triggered
        else ""
    )
    return item


def _check(field, source, columns, settings, context):
    size, threshold = settings
    board_zone, now = context
    key = field["key"]
    method = _METHODS.get(key, "合計")
    period, days = _period(source, columns[key], board_zone, now, size)
    label = "日均" + field["label"] if method == "日均" else field["label"]
    item = {
        **period,
        "source_id": source["id"],
        "metric_id": field["id"],
        "label": label,
        "source_label": source.get("label", ""),
        "unit": field.get("unit", ""),
        "aggregation": method,
        "current": None,
        "previous": None,
        "change_pct": None,
        "missing_days": [],
    }
    status = source["status"]
    if status != "ok":
        gap = _SOURCE_GAPS.get(status, ("來源尚未就緒", "請檢查來源狀態。"))
        return _skip(item, "stale" if status == "stale" else "unavailable", *gap)
    if item["latest_day"] and item["latest_day"] < item["expected_day"]:
        return _skip(
            item,
            "stale",
            f"資料只到 {item['latest_day']}，本期尚未到齊。",
            "請核對交件進度及來源的結算日。",
        )
    required = _REQUIRES.get(key, (key,))
    if not columns.keys() >= set(required) or (
        field.get("format") == "percent" and key != "ctr"
    ):
        return _skip(
            item, "unavailable", "缺少加權計算需要的欄位。", "請確認指標的分子與分母。"
        )
    pair = []
    for window in (days[:size], days[size:]):
        gaps = [
            day for day in window if any(columns[k].get(day) is None for k in required)
        ]
        item["missing_days"].extend(gaps)
        pair.append(None if gaps else _value(key, columns, window))
    item["previous"], item["current"] = map(_number, pair)
    if item["missing_days"] and method == "期末快照" and columns[key]:
        first = min(columns[key])
        if first > days[0]:
            return _skip(
                item,
                "no_baseline",
                f"從 {first} 開始記錄，累積滿 {2 * size} 天後會自動比較。",
                "這項數字只提供當天總數，沒有過去的資料。",
            )
    if item["missing_days"]:
        return _skip(
            item,
            "missing",
            f"兩期共缺 {len(item['missing_days'])} 天，暫不比較。",
            "補齊缺少的日期後再判讀。",
        )
    result = _compare(item, key, pair, threshold)
    if (
        result["status"] == "alert"
        and key == "clicks"
        and (source.get("kind") or source.get("provider")) == "gsc"
    ):
        result["action"] = _click_investigation(columns, days, size)
    return result


def _title(item):
    label, source = item["label"], item["source_label"]
    return label if source in label else f"{source} {label}"


def _describe(checks):
    valid = [item for item in checks if item["status"] in ("ok", "alert")]
    alerts = [item for item in valid if item["status"] == "alert"]
    gaps = len(checks) - len(valid)
    if not valid:
        message = (
            f"{_title(checks[0])} · {checks[0]['reason']} {checks[0]['action']}"
            if checks
            else "等待第一筆資料。"
        )
        if checks and all(item["reason"] == _SOURCE_GAPS["pending"][0] for item in checks):
            return "正在取得第一筆資料", message, 0
        return "目前沒有可比較的完整資料", message, 0
    top = max(alerts or valid, key=lambda item: abs(item["change_pct"]))
    headline = (
        f"{len(alerts)} 項達到提醒門檻" if alerts else f"{len(valid)} 項已完成比較"
    )
    if gaps:
        headline += f"，另有 {gaps} 項暫不判讀"
    summary = f"{_title(top)}（截至 {top['end']}）{top['reason']}。{top['action']}"
    return headline, summary.strip(), len(alerts)


def evaluate(board, rule, now):
    """Produce one data-only result per metric, without mutating the source board."""
    settings = _settings(rule)
    context = board["timezone"], now
    sources = {source["id"]: source for source in board["sources"]}
    columns = defaultdict(dict)
    for field in board["metrics"]:
        columns[field["source_id"]][field["key"]] = {
            p["day"]: p["value"] for p in field["points"]
        }
    checks = [
        _check(
            field,
            sources[field["source_id"]],
            columns[field["source_id"]],
            settings,
            context,
        )
        for field in board["metrics"]
    ]
    headline, summary, count = _describe(checks)
    return {
        "headline": headline,
        "summary": summary,
        "checks": checks,
        "window_days": settings[0],
        "drop_pct": settings[1],
        "alert_count": count,
    }
