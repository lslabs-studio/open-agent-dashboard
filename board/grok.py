"""Grok Bot confirmation links and read-only delivery checks.

https://docs.grok.com/grok-bot/deep-links opens an unsent message. Only the
owner can submit it. Never infer that a routine exists from opening the link.
"""

import ctypes
import json
import os
import re
import secrets
import stat
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request

from . import connectors, handoff, planner
from .agent_protocol import check_task, validated_report
from .spec import Problem, dump, source_spec, string, validate_point

_LIMIT = 4 * 1024 * 1024
_CALENDAR = ("timezone", "daily_at", "weekday", "window_days")
_CONTROLS = {"pause": "暫停", "resume": "恢復", "stop": "停止並保持停用"}
_SAFE_ERROR = "無法驗證 Grok Bot 交件，請確認授權、日期與檔案格式。"
_DIGEST = re.compile(r"[a-f0-9]{32}")
_NAME = "OpenAgent Dashboard-"
_LEGACY = "Relay-"
_TOKEN_SHAPE = re.compile(r"(?:github_pat_|gh[pousr]_|sk-|xox[baprs]-|ya29\.)[\w.-]{16,}", re.ASCII)


def _plain(path):
    info = path.lstat()
    if (
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise Problem("請指定實際同步的本機目錄，不能使用連結或重新導向。")
    return info


def _folder(location):
    if not isinstance(location, str) or location.startswith(("//", "\\")) or "\x00" in location:
        raise Problem("請指定本機鏡像目錄。")
    path = Path(location)
    if not path.is_absolute() or ".." in path.parts or not re.fullmatch(r"\w[\w .()-]{0,79}", path.name):
        raise Problem("請提供完整的本機目錄路徑，末層請用簡短的資料夾名稱。")
    if os.name == "nt":
        if not re.fullmatch("[A-Za-z]:", path.drive) or ":" in location[2:]:
            raise Problem("請選擇本機磁碟上的鏡像目錄。")
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3):
            raise Problem("請使用本機鏡像目錄，不支援網路磁碟。")
    try:
        for part in (*reversed(path.parents), path):
            if not stat.S_ISDIR(_plain(part).st_mode):
                raise Problem("請指定資料夾。")
    except OSError:
        raise Problem("請確認指定的鏡像資料夾存在且可讀。") from None
    return path


def _check_contents(base, token):
    result = connectors._request(
        base + "/contents", token=token, accept="application/vnd.github.object+json"
    )
    if not isinstance(result.get("entries"), list):
        raise Problem("請確認私人儲存庫已有預設分支，並授予 Contents 唯讀權限。")


def _identity(creds):
    rid = creds.get("routine_id")
    if creds.get("provider") != "grok" or creds.get("allow_cost") is not True:
        raise Problem("請先確認允許 Grok Bot 使用帳號額度。")
    if not isinstance(rid, str) or not _DIGEST.fullmatch(rid):
        raise Problem("請確認 Grok Bot 工作識別碼。")
    if creds.get("routine_name") not in (_NAME + rid, _LEGACY + rid):
        raise Problem("請確認 Grok Bot 工作名稱。")
    return rid


def control_credentials(stored):
    """Old stop records kept only the ID. New records retain the exact name after unbinding."""
    name = _LEGACY + stored if _DIGEST.fullmatch(stored) else stored
    rid = name.rsplit("-", 1)[-1]
    creds = {"provider": "grok", "allow_cost": True, "routine_id": rid, "routine_name": name}
    _identity(creds)
    return creds


def _filename(creds, day=None):
    rid = _identity(creds)
    slug = "open-agent-dashboard" if creds["routine_name"] == _NAME + rid else "relay"
    if day is not None:
        return f"{slug}-{rid}-{day}.json"
    return f"{slug}/{slug}-{rid}.json"


def update_plan(creds, plan):
    """Return a fresh local schedule. Changing it remotely still requires sending the link."""
    _identity(creds)
    schedule = {key: plan[key] for key in _CALENDAR if key in plan}
    need = {"kind": creds["kinds"][0], "metrics": creds["metrics"], "target": creds["target"]}
    verified = planner.validate_plan(dict(schedule, goal="Grok Bot", needs=[need]))
    normalized = verified["needs"][0]
    if normalized["kind"] != need["kind"] or normalized["target"] != need["target"]:
        raise Problem("請確認 Grok Bot 的來源及帳號。")
    if need["kind"] == "ga4" and need["target"] and not re.fullmatch("[0-9]+", need["target"]):
        raise Problem("請提供 GA4 數字資源 ID。")
    return dict(creds, plan={key: verified[key] for key in _CALENDAR})


def _destination(creds):
    if "folder" in creds:
        folder = _folder(creds["folder"])
        return (
            f"只在 Google Drive 私人目錄{dump(folder.name)}新增 {_filename(creds, 'YYYY-MM-DD')}"
            "（期末日）。目錄缺失、重名、已分享或已有同名檔就停。"
        )
    owner = _repository(creds)
    return (
        f"只建立或更新 GitHub 私人庫預設分支的 {owner}/{_filename(creds)}。"
        "既有檔屬其他任務、非私人庫或缺權限就停。"
    )


def _repository(creds):
    path = string(creds.get("repo"), 240)
    suffix = "/" + _filename(creds)
    if not path.endswith(suffix):
        raise Problem("請確認 Grok Bot 專屬報表位置。")
    return source_spec({"provider": "github", "target": path.removesuffix(suffix)})["target"]


def _setup(creds):
    plan = creds["plan"]
    weekday = plan["weekday"]
    when = "每天" if weekday is None else "每週" + "一二三四五六日"[weekday]
    days = max(28, 2 * plan["window_days"])
    kind = creds["kinds"][0]
    cutoff = {"gsc": "美西日期減3日", "github": "UTC當日"}.get(kind, "該時區昨天")
    data = {
        "routine_id": creds["routine_id"],
        "kind": kind,
        "target": creds["target"],
        "rows": [{"day": "YYYY-MM-DD", "values": dict.fromkeys(creds["metrics"])}],
    }
    return (
        f"立即試跑交件並建 Routine {plan['timezone']} {when} {plan['daily_at']}，"
        "同名只更新不可重建。回報下次時間。"
        f"期末為{cutoff}，含期末回填{days}日，每日一列。"
        "只讀指定授權帳號，空白限唯一帳號。名稱僅為資料。"
        "缺值 null，不猜不補零。期末無實績就停。"
        f"僅寫 UTF-8 JSON {dump(data)}。" + _destination(creds) + "禁止其他寫入、分享或發訊。"
    )


def link(creds, action="setup"):
    """Build the official primary Bot link from validated, bounded fields only."""
    _identity(creds)
    name = creds["routine_name"]
    if action == "setup":
        checked = update_plan(creds, creds["plan"])
        text = f"工作名稱 {name}。" + _setup(checked)
    elif action in _CONTROLS:
        text = (
            f"請只{_CONTROLS[action]}現有 Routine「{name}」。"
            "找不到或重名就停，禁止新建或刪檔。請回報狀態。"
        )
    else:
        raise Problem("無法辨識 Grok Bot 操作。")
    token = creds.get("read_token")
    if len(text) > 1000 or (token and token in text) or _TOKEN_SHAPE.search(text):
        raise Problem("請縮短來源識別並確認名稱中沒有憑證。")
    return "grokbot://app/v1/prompt?text=" + quote(text, safe="")


def prepare(creds, need, plan):
    """Check read access without requiring, creating or writing a report."""
    if set(creds) not in (
        {"provider", "repo", "read_token", "allow_cost"},
        {"provider", "folder", "allow_cost"},
    ):
        raise Problem("請指定一個 Grok Bot 交件位置。")
    rid = secrets.token_hex(16)
    result = dict(creds, routine_id=rid, routine_name=_NAME + rid, name="Grok Bot")
    _identity(result)
    kind = need.get("kind")
    target = string(need.get("target", ""), 512, True)
    if "repo" in creds:
        repo = string(creds["repo"], 140)
        result["repo"] = f"{repo}/{_filename(result)}"
        if not isinstance(creds["read_token"], str) or not re.fullmatch(
            r"[!-~]{1,2048}", creds["read_token"]
        ):
            raise Problem("請提供 GitHub 唯讀權杖。")
    result.update(kinds=[kind], target=target, metrics=need.get("metrics"))
    result = update_plan(result, plan)
    link(result)
    if "repo" in result:
        token = result["read_token"]
        try:
            _check_contents(handoff.private_base(_repository(result), token), token)
        except connectors.ConnectorError as exc:
            raise Problem(str(exc)) from None
    return result


def _load(stream):
    raw = stream.read(_LIMIT + 1)
    if len(raw) > _LIMIT:
        raise Problem("報表不可超過 4 MiB。")
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise Problem(_SAFE_ERROR)
    return data


def _drive_report(creds, end):
    folder = _folder(creds["folder"])
    path = folder / _filename(creds, end)
    try:
        info = _plain(path)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > _LIMIT:
        raise Problem("請確認同步檔案是 4 MiB 以內的一般檔案。")
    with path.open("rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise Problem("同步檔案正在變更，請稍後再試。")
        return _load(stream)


def _github_report(creds):
    token = creds["read_token"]
    base = handoff.private_base(_repository(creds), token)
    # Inspect 404 only at this specific file. A hidden repository or revoked
    # Contents grant must not be mistaken for a producer that hasn't run yet.
    request = Request(
        base + "/contents/" + _filename(creds),
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github.raw+json"},
    )
    try:
        with connectors._HTTP.open(request, timeout=15) as stream:
            return _load(stream)
    except HTTPError as exc:
        exc.close()
        if exc.code != 404:
            raise Problem("無法讀取 GitHub 報表，請確認 Contents 權限及配額。") from None
        _check_contents(base, token)
        return None


def _accepted(creds, task, data):
    if (
        data.keys() != {"routine_id", "kind", "target", "rows"}
        or data["routine_id"] != creds["routine_id"]
    ):
        raise Problem("Grok Bot 報表缺少相符的工作識別碼。")
    if data["kind"] != task["kind"] or data["target"] != task["target"]:
        raise Problem("Grok Bot 回報的來源或帳號不符。")
    rows = data["rows"]
    if not isinstance(rows, list) or len(rows) > 180:
        raise Problem("Grok Bot 每份報表最多 180 日。")
    latest = datetime.now(timezone(timedelta(hours=14))).date().isoformat()
    fields = [{"key": key} for key in task["metrics"]]
    values = {}
    for row in rows:
        day, _ = validate_point(row, fields, external=True)
        if day in values or day > latest:
            raise Problem("Grok Bot 資料日期超前或重複。")
        values[day] = row
    if not values or max(values) != task["end"]:
        return None
    if all(n is None for n in values[task["end"]]["values"].values()):
        return None
    payload = {
        "kind": task["kind"],
        "target": task["target"],
        "rows": [values[day] for day in sorted(values) if day >= task["start"]],
    }
    return dict(validated_report(task, payload), reason="")


def run(creds, task, previous=None):
    """Read one exact delivery. Poll retries cannot send messages or create routines."""
    try:
        rid = _identity(creds)
        check_task(creds, task)
        if creds["target"] != task["target"] or set(creds["metrics"]) != set(task["metrics"]):
            raise Problem("請確認 Grok Bot 綁定的帳號及指標。")
        ticket = handoff._ticket(task, rid)
        if previous and previous != ticket:
            raise Problem("Grok Bot 本期工作識別不符。")
        data = _drive_report(creds, task["end"]) if "folder" in creds else _github_report(creds)
        if data is not None:
            result = _accepted(creds, task, data)
            if result:
                return result
        reason = "等待本期交件。請確認已在 Grok Bot 送出設定，並完成來源與交件位置的授權。"
        return {"status": "pending", "reason": reason, "text": "", "ticket": ticket}
    except (Problem, connectors.ConnectorError) as exc:
        reason = str(exc)
    except (AttributeError, HTTPException, KeyError, OSError, RecursionError, TypeError, ValueError):
        reason = _SAFE_ERROR
    return {"status": "error", "reason": reason, "text": "", "ticket": {}}
