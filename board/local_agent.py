"""Local delivery adapters. Only explicitly granted paths and origins are used."""

import csv
import ctypes
import io
import os
import re
import stat
import unicodedata
from datetime import date
from pathlib import Path

from .agent_protocol import (
    KINDS,
    capabilities,
    check_task,
    request_job,
    validated_report,
)
from .spec import Problem

_LIMIT = 4 * 1024 * 1024
_HEADERS = {
    "day": ("date", "day", "日付", "日", "日期", "時間", "时间", "統計日期", "统计日期", "資料日期", "数据日期"),
    "views": (
        "瀏覽",
        "浏览",
        "瀏覽次數",
        "浏览次数",
        "瀏覽數",
        "浏览量",
        "瀏覽量",
        "網頁瀏覽",
        "观看次数",
        "觀看次數",
        "view count",
        "page views",
        "閲覧",
        "閲覧数",
        "表示回数",
        "再生回数",
    ),
    "likes": ("like count", "いいね", "いいね数", "按讚", "按讚數", "讚數", "点赞", "点赞数", "喜歡次數"),
    "replies": ("comments", "comment count", "コメント", "コメント数", "返信数", "reply count", "回覆", "回覆數", "回复数", "留言", "留言數", "評論數", "评论数"),
    "followers": ("follower count", "フォロワー", "フォロワー数", "追蹤人數", "追蹤者", "粉絲", "粉絲數", "粉丝数", "追蹤者人數", "粉絲總數"),
    "reach": ("リーチ", "リーチ数", "觸及", "觸及人數", "覆盖人数", "觸及帳號數", "accounts reached"),
    "clicks": ("search clicks", "total clicks", "クリック", "クリック数", "合計クリック数", "點擊", "點擊次數", "搜尋點擊", "点击次数", "總點擊次數"),
    "impressions": ("total impressions", "表示回数", "合計表示回数", "インプレッション", "曝光", "曝光次數", "搜尋曝光", "展示次数", "總曝光次數"),
    "ctr": ("click through rate", "average ctr", "クリック率", "平均ctr", "點閱率", "點擊率", "点击率", "平均點閱率"),
    "position": ("掲載順位", "平均掲載順位", "平均排名", "avg position", "average position"),
    "users": ("visitors", "total users", "訪客", "访客", "使用者", "網站訪客", "ユーザー", "ユーザー数", "訪問者", "訪問者数", "アクティブユーザー", "活躍使用者", "活跃用户", "active users"),
    "sessions": ("visits", "セッション", "セッション数", "工作階段", "工作階段數", "会话数"),
    "stars": ("星標數", "星标数"),
    "forks": ("分支數",),
    "issues": ("未結案議題與PR", "open issues count"),
}


def _regular_file(location):
    if isinstance(location, str):
        location = location.strip()
        # Windows Explorer's "Copy as path" adds quotation marks.
        if len(location) > 1 and location[0] == location[-1] == '"':
            location = location[1:-1]
    if not isinstance(location, str) or location.startswith(("//", "\\")) or "\x00" in location:
        raise Problem("請選擇本機磁碟上的 CSV 檔。")
    path = Path(location)
    if not path.is_absolute() or path.suffix.lower() != ".csv" or ".." in path.parts:
        raise Problem("請填寫本機 CSV 檔的完整路徑。")
    if os.name == "nt":
        if not re.fullmatch("[A-Za-z]:", path.drive) or ":" in location[2:]:
            raise Problem("請選擇本機磁碟上的 CSV 檔。")
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3):
            raise Problem("請選擇本機磁碟上的 CSV 檔。")
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise Problem("請直接指定 CSV 檔，不能使用連結或重新導向。")
    if not stat.S_ISREG(info.st_mode) or info.st_size > _LIMIT:
        raise Problem("請選擇 4 MiB 以內的本機 CSV 檔。")
    return path


def _normalize(value):
    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    return re.sub(r"[ _-]+", "", normalized)


def _columns(header, kind):
    aliases = {_normalize(name): key for key in ("day", *KINDS[kind]) for name in (key, *_HEADERS[key])}
    columns = {}
    for i, value in enumerate(header):
        key = aliases.get(_normalize(value))
        if key in columns:
            raise Problem("CSV 的欄位名稱重複或有兩欄對應相同指標。")
        if key:
            columns[key] = i
    if "day" not in columns or not columns.keys() - {"day"}:
        names = "、".join(KINDS[kind])
        raise Problem(f"CSV 第一列要有欄位名稱：date，以及至少一個數字欄位，例如 {names}。")
    return columns


def _csv(creds):
    kind = creds.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        raise Problem("請先選擇 CSV 所屬的來源。")
    try:
        path = _regular_file(creds.get("path"))
        with path.open("rb") as handle:
            data = handle.read(_LIMIT + 1)
        if len(data) > _LIMIT:
            raise Problem("請選擇 4 MiB 以內的本機 CSV 檔。")
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        return reader, len(header), _columns(header, kind)
    except (OSError, ValueError, csv.Error):
        raise Problem("請確認 CSV 檔存在，並採用 UTF-8 編碼。") from None


def _day(value):
    raw = unicodedata.normalize("NFKC", value).strip()
    match = re.fullmatch(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?", raw)
    if match:
        return date(*map(int, match.groups())).isoformat()
    if re.fullmatch(r"\d{8}", raw):
        return date.fromisoformat(raw).isoformat()
    raise Problem("日期格式需為 YYYY-MM-DD、YYYY/MM/DD、YYYYMMDD 或西元年月日。")


def _number(key, value):
    raw = unicodedata.normalize("NFKC", value).strip()
    if raw.casefold() in ("", "-", "—", "null", "n/a"):
        return None
    if key == "ctr":
        raw = raw.removesuffix("%")
    if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", raw):
        raise Problem("CSV 需要數值，缺值請留空。")
    num = raw.replace(",", "")
    return float(num) if "." in num else int(num)


def _read_csv(creds, task):
    reader, width, columns = _csv(creds)
    if creds["kind"] != task["kind"] or not set(task["metrics"]) <= columns.keys():
        raise Problem("CSV 不再提供指定來源或指標，請重新驗證。")
    rows = []
    for raw in reader:
        if not raw:
            continue
        if len(raw) != width:
            raise Problem("CSV 每列欄位數量必須一致。")
        day = _day(raw[columns["day"]])
        if task["start"] <= day <= task["end"]:
            values = {key: _number(key, raw[columns[key]]) for key in task["metrics"]}
            rows.append({"day": day, "values": values})
    rows.sort(key=lambda row: row["day"])
    return validated_report(task, {"kind": task["kind"], "target": task["target"], "rows": rows})


def discover(creds):
    """Report available columns, without disclosing the source path or token."""
    if creds.get("provider") != "csv":
        return capabilities(creds)
    _, _, columns = _csv(creds)
    return {
        "name": "本機 CSV",
        "kinds": [creds["kind"]],
        "metrics": [key for key in columns if key != "day"],
    }


def run(creds, task, previous=None):
    """Return an opaque poll ticket, a validated report, or a safe status."""
    try:
        check_task(creds, task)
        if creds.get("provider") == "csv":
            return _read_csv(creds, task)
        return request_job(creds, task, previous)
    except Problem as exc:
        message = str(exc)
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError, csv.Error):
        message = "交件格式異常，請確認資料來源、日期與欄位。"
    return {"status": "error", "ticket": previous or {}, "text": message}
