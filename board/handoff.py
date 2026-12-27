"""Read a private, single-source report written on the original agent's schedule."""

import hashlib
import re
from datetime import date, datetime, timedelta, timezone

from .agent_protocol import KINDS, check_task, validated_report
from .connectors import ConnectorError, _request
from .spec import Problem, dump, source_spec, string, validate_point


def _grant(creds):
    if creds.get("provider") != "github_report":
        raise ConnectorError("此連接僅支援讀取 GitHub 私人報表。")
    token = creds.get("read_token")
    if not isinstance(token, str) or not re.fullmatch(r"[!-~]{1,2048}", token):
        raise ConnectorError("請提供此儲存庫的 GitHub 唯讀權杖。")
    name = string(creds.get("name"), 70)
    target = string(creds.get("target", ""), 512, True)
    if token in name or token in target:
        raise ConnectorError("請確認 Agent 名稱及來源帳號。")
    kinds, metrics = creds.get("kinds"), creds.get("metrics")
    if not isinstance(kinds, list) or len(kinds) != 1 or kinds[0] not in KINDS:
        raise ConnectorError("每份報表請指定一種資料來源。")
    if not isinstance(metrics, list) or not all(key in KINDS[kinds[0]] for key in metrics):
        raise ConnectorError("請確認此來源支援的指標。")
    # Use the same path and metric constraints as the existing GitHub report connector.
    spec = source_spec(
        {
            "provider": "github_report",
            "target": creds.get("repo"),
            "metrics": [{"key": key, "label": key} for key in metrics],
        }
    )
    return {"name": name, "kinds": kinds, "metrics": metrics}, spec["target"], target


def private_base(full_name, token):
    """Resolve an owner/repo name only on GitHub and recheck its visibility."""
    full_name = source_spec({"provider": "github", "target": full_name})["target"]
    if not isinstance(token, str) or not re.fullmatch(r"[!-~]{1,2048}", token):
        raise ConnectorError("請提供此儲存庫的 GitHub 唯讀權杖。")
    base = "https://api.github.com/repos/" + full_name
    metadata = _request(base, token=token)
    if (
        metadata.get("private") is not True
        or str(metadata.get("full_name", "")).lower() != full_name.lower()
    ):
        raise ConnectorError("請使用已授權的私人 GitHub 儲存庫。")
    return base


def _read_private(path, token):
    owner, repo, filename = path.split("/", 2)
    base = private_base(f"{owner}/{repo}", token)
    return _request(base + "/contents/" + filename, token=token, accept="application/vnd.github.raw+json")


def _rows(report, kind, target, metrics):
    # Older files contain only rows. The local grant pins their identity even
    # when the account is blank. Never infer that identity from the new job.
    if report.keys() - {"rows", "kind", "target"}:
        raise ConnectorError("請確認 GitHub 報表的欄位格式。")
    if report.get("kind", kind) != kind or report.get("target", target) != target:
        raise ConnectorError("GitHub 報表的來源或帳號與授權不符。")
    rows = report.get("rows")
    if not isinstance(rows, list) or len(rows) > 90:
        raise ConnectorError("報表需提供 rows，最多 90 個不同日期。")
    latest = datetime.now(timezone(timedelta(hours=14))).date().isoformat()
    fields = [{"key": key} for key in metrics]
    daily = {}
    for row in rows:
        day, _ = validate_point(row, fields)
        if day in daily or day > latest:
            raise ConnectorError("報表有日期重複或超前。")
        daily[day] = {key: row["values"][key] for key in metrics}
    return daily


def discover(creds):
    """Confirm the repository, identity and granted fields without retaining credentials."""
    try:
        info, path, target = _grant(creds)
        report = _read_private(path, creds["read_token"])
        if not _rows(report, info["kinds"][0], target, info["metrics"]):
            raise ConnectorError("請先讓原 Agent 交付一筆報表，再驗證連接。")
        return info
    except Problem as exc:
        raise ConnectorError(str(exc)) from None
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ConnectorError("請檢查 GitHub 報表的連接設定及欄位。") from None


def _ticket(task, path):
    # Polling only repeats read-only GETs. Keep private paths and account names
    # out of persisted tickets, and reject tickets belonging to another job.
    scope = [task[k] for k in ("id", "kind", "target", "metrics", "start", "end")]
    return {"report": hashlib.sha256(dump([path, scope]).encode()).hexdigest()}


def run(creds, task, previous=None):
    """Poll the requested date without dispatching or rerunning the producer."""
    try:
        info, path, target = _grant(creds)
        check_task(creds, task)
        if task["kind"] not in info["kinds"] or target != task["target"]:
            raise ConnectorError("工作要求的資料來源或帳號不在授權範圍。")
        if not isinstance(task["metrics"], list) or not set(task["metrics"]) <= set(info["metrics"]):
            raise ConnectorError("工作要求的指標不在授權範圍。")
        if any(date.fromisoformat(task[k]).isoformat() != task[k] for k in ("start", "end")):
            raise ConnectorError("工作日期請用 YYYY-MM-DD。")
        ticket = _ticket(task, path)
        if previous and previous != ticket:
            raise ConnectorError("追蹤紀錄與本次報表不符。")
        report = _read_private(path, creds["read_token"])
        daily = _rows(report, task["kind"], target, task["metrics"])
        if task["end"] not in daily:
            return {"status": "pending", "text": "等待原 Agent 交付指定日期的報表。", "ticket": ticket}
        rows = [
            {"day": day, "values": daily[day]}
            for day in sorted(daily)
            if task["start"] <= day <= task["end"]
        ]
        return validated_report(task, {"kind": task["kind"], "target": target, "rows": rows})
    except (ConnectorError, Problem) as exc:
        message = str(exc)
    except (AttributeError, KeyError, TypeError, ValueError):
        message = "請檢查 GitHub 報表的連接設定及欄位。"
    return {"status": "error", "text": message, "ticket": {}}
