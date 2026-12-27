"""Durable dispatch. Network calls never run with a SQLite write transaction open."""

import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from cryptography.fernet import InvalidToken

from . import agent_protocol, delivery, workflow
from .spec import Problem, dump, validate_point


def _task(row, now):
    plan = json.loads(row["body"])
    need = json.loads(row["need"])
    when = now
    if row["driver"] == "grok":
        due = workflow.calendar(plan, now)[0]
        if due.isoformat() >= row["born"]:
            when = due
        elif row["task"]:
            # The trial file keeps its original date until the first routine is due.
            return json.loads(row["task"])
    end = workflow.cutoff(need["kind"], plan, when)
    start = end - timedelta(days=max(28, 2 * plan["window_days"]) - 1)
    return {
        "id": secrets.token_hex(16),
        "kind": need["kind"],
        "metrics": need["metrics"],
        "target": row["target"] or need["target"],
        "start": start.isoformat(),
        "end": end.isoformat(),
        "instruction": "僅讀取指定來源的每日結算值，按來源日界交件。不得代填缺值或執行任何寫入。",
    }


def _claim(relay, only):
    now = relay.clock()
    with relay.db(True) as db:
        ids = db.execute(
            """
            SELECT s.id FROM sources s JOIN roles r ON r.source=s.id JOIN plans p ON p.board=s.board
            WHERE p.paused=0 AND s.next<=? AND (s.lease IS NULL OR s.lease<=?)
              AND r.driver NOT IN ('native','inbox','waiting') AND (? IS NULL OR s.board=?)
            ORDER BY s.next LIMIT 16
        """,
            (now.isoformat(), now.isoformat(), only, only),
        ).fetchall()
        tasks = []
        for entry in ids:
            sid = entry[0]
            row = workflow.role(db, sid)
            if (
                row["phase"] == "running"
                and not row["ticket"]
                and row["driver"] in ("hermes", "perplexity", "agent_mail")
            ):
                _block(db, sid, "上次派工收據不明，請在原平台確認後再重新綁定。")
                continue
            task = json.loads(row["task"]) if row["task"] else _task(row, now)
            if (
                row["driver"] in ("csv", "shared", "github_report", "grok")
                and row["task"]
            ):
                # Read-only polling has no remote work to duplicate. After sleep
                # request the new date range, including any intervening days.
                current = _task(row, now)
                if task["end"] != current["end"]:
                    task = current
                    db.execute("UPDATE roles SET ticket=NULL WHERE source=?", (sid,))
            db.execute(
                """UPDATE sources SET lease=?,generation=generation+1 WHERE id=?""",
                ((now + timedelta(minutes=8)).isoformat(), sid),
            )
            db.execute(
                "UPDATE roles SET phase='claimed',begun=CASE WHEN task=? THEN begun ELSE ? END,task=? WHERE source=?",
                (dump(task), now.isoformat(), dump(task), sid),
            )
            tasks.append(workflow.role(db, sid))
    return tasks


def _block(db, sid, message):
    db.execute(
        "UPDATE sources SET lease=NULL,state='error',error=?,next=NULL WHERE id=?",
        (message, sid),
    )
    db.execute("UPDATE roles SET phase='error' WHERE source=?", (sid,))


# Four independent weeks of synthetic observations. Keep each week's totals stable
# so that example alerts and reports tell the same story across releases.
_SAMPLE_DAYS = {
    "gsc": (
        863, 1142, 1102, 1382, 1683, 1567, 1489,
        1340, 1020, 895, 1127, 1588, 1564, 1714,
        1260, 1423, 2002, 1380, 1035, 1031, 1132,
        1136, 767, 592, 886, 1287, 1027, 979,
    ),
    "instagram": (
        10835, 9151, 8132, 11103, 9538, 8221, 7682,
        7408, 8876, 11921, 14735, 9077, 6801, 5987,
        6877, 8366, 6630, 12711, 11748, 9232, 9356,
        7796, 9181, 13771, 15106, 7655, 8565, 10671,
    ),
    "x": (
        3673, 4943, 2247, 4241, 3071, 3355, 6084,
        3596, 5220, 3741, 5291, 3506, 3147, 3174,
        3367, 4944, 2788, 3112, 6332, 4125, 3054,
        4719, 2482, 3011, 5845, 3268, 3159, 3865,
    ),
}


def _sample(task):
    rows = []
    end = date.fromisoformat(task["end"])
    kind = task["kind"]
    series = _SAMPLE_DAYS[kind]
    for offset, value in enumerate(series, 1):
        day = end - timedelta(days=len(series) - offset)
        values = {
            k: value * 24 if k == "impressions" else value
            for k in task["metrics"]
        }
        rows.append({"day": day.isoformat(), "values": values})
    return agent_protocol.validated_report(
        task, {"kind": kind, "target": task["target"], "rows": rows}
    )


def _shared(relay, creds, task):
    with relay.db() as db:
        owner = workflow.role(db, creds["id"])
        if (
            not owner
            or owner["epoch"] != creds["epoch"]
            or owner["paused"]
            or owner["state"] != "ok"
        ):
            raise Problem("原連線暫時無法提供資料。")
        days = db.execute(
            "SELECT day,contents FROM daily WHERE source=? AND day BETWEEN ? AND ? ORDER BY day",
            (creds["id"], task["start"], task["end"]),
        )
        rows = []
        for day, raw in days:
            values = json.loads(raw)
            rows.append(
                {"day": day, "values": {key: values[key] for key in task["metrics"]}}
            )
    return agent_protocol.validated_report(
        task, {"kind": task["kind"], "target": task["target"], "rows": rows}
    )


def _dispatch(relay, row, creds, task):
    driver = row["driver"]
    if driver == "agent_mail":
        from . import mail_dispatch

        return mail_dispatch.run(relay, row, creds, task)
    if driver == "shared":
        return _shared(relay, creds, task)
    if driver == "sample":
        return _sample(task)
    previous = json.loads(row["ticket"]) if row["ticket"] else None
    if driver == "grok":
        from . import grok

        return grok.run(creds, task, previous)
    if driver == "perplexity":
        from . import remote

        prompt = (
            "依照下方資料需求取回已授權的精確日數字。只傳 JSON 物件，kind 和 target 原樣，"
            "rows 為含 day (YYYY-MM-DD) 及 values (指定欄位數字或 null) 的陣列。"
            "不可補零或猜測。無法存取就回空 rows。需求資料：" + dump(task)
        )
        return remote.run(creds, prompt, previous)
    if driver == "github_report":
        from . import handoff

        return handoff.run(creds, task, previous)
    from . import local_agent

    return local_agent.run(creds, task, previous)


def _parse(text, task):
    raw = text.strip()
    if raw.startswith("```json") and raw.endswith("```"):
        raw = raw[7:-3].strip()
    doc = json.loads(raw)
    agent_protocol.validated_report(task, doc)
    fields = [{"key": k} for k in task["metrics"]]
    points = [validate_point(r, fields, True) for r in doc["rows"]]
    if not points:
        raise Problem("尚未收到可核對的資料。")
    return sorted(points)


def _unfinished(db, row, result, now):
    sid = row["source"]
    state = result["status"]
    if state in ("approval", "pending") and result.get("ticket"):
        seconds = (
            300
            if state == "approval" or row["driver"] in ("github_report", "grok")
            else 45
        )
        if row["driver"] == "agent_mail":
            seconds = 300 if row["ticket"] else 15
        if row["driver"] == "grok" and not row["ticket"]:
            seconds = 15
        next_run = now + timedelta(seconds=seconds)
        db.execute(
            "UPDATE roles SET phase=?,ticket=? WHERE source=?",
            (state, dump(result["ticket"]), sid),
        )
        db.execute(
            """UPDATE sources SET state='pending',error=?,lease=NULL,next=? WHERE id=?""",
            (result.get("reason") or "等待原任務交付。", next_run.isoformat(), sid),
        )
        return
    message = result.get("reason") or "本期無有效交件，請檢查來源授權及欄位。"
    if row["driver"] in ("perplexity", "hermes", "agent_mail"):
        _block(db, sid, message)
        return
    db.execute("UPDATE roles SET phase='error' WHERE source=?", (sid,))
    db.execute(
        """UPDATE sources SET state='error',error=?,lease=NULL,next=?,failures=failures+1
                  WHERE id=?""",
        (message, (now + timedelta(minutes=15)).isoformat(), sid),
    )


def _run(relay, row):
    sid = row["source"]
    if row["driver"] != "agent_mail" and not workflow.begin_dispatch(relay, row):
        return
    task = json.loads(row["task"])
    creds = {}
    points = None
    try:
        if row["secret"]:
            creds = json.loads(relay.vault().decrypt(row["secret"].encode()))
        result = _dispatch(relay, row, creds, task)
        if result["status"] == "complete":
            points = _parse(result["text"], task)
    except Problem as exc:
        result = {"status": "error", "reason": str(exc)}
    except (
        OSError,
        InvalidToken,
        RuntimeError,
        LookupError,
        ValueError,
        TypeError,
        ArithmeticError,
        ImportError,
    ):
        # Never copy a third-party response, token or file path into a diagnostic.
        result = {
            "status": "error",
            "reason": "無法驗證回傳資料，請檢查提供者的工作與連線。",
        }
    with relay.db(True) as db:
        active = workflow.role(db, sid)
        if (
            active["generation"] != row["generation"]
            or active["epoch"] != row["epoch"]
            or active["paused"]
        ):
            return
        if creds and row["driver"] == "perplexity":
            encrypted = relay.vault().encrypt(dump(creds).encode()).decode()
            db.execute("UPDATE roles SET secret=? WHERE source=?", (encrypted, sid))
        if points:
            relay._save(db, relay._source(db, sid), points, relay.clock())
            db.execute(
                "UPDATE roles SET task=NULL,ticket=NULL,phase=NULL WHERE source=?",
                (sid,),
            )
        else:
            _unfinished(db, row, result, relay.clock())


def _deliver(relay, only):
    with relay.db() as db:
        entries = db.execute(
            """SELECT p.* FROM plans p JOIN delivery_config d ON p.board=d.board
                                WHERE d.channel!='off' AND p.paused=0 AND (? IS NULL OR p.board=?)""",
            (only, only),
        ).fetchall()
    now = relay.clock()
    for entry in entries:
        if (
            entry["first_due"] > now.isoformat()
            or not json.loads(entry["body"])["notify"]
        ):
            continue
        item = relay.read(entry["board"])
        if item["automation"]["digest"] and _awaiting_digest(relay, item):
            continue
        if item["automation"]["notify"] and not item["demo"]:
            delivery.process(relay, item)


def _awaiting_digest(relay, item):
    if not any(s["status"] == "pending" for s in item["sources"]):
        return False
    # Give asynchronous reports a chance to arrive before consuming the
    # one digest per period. A missing contributor cannot block it forever.
    with relay.db() as db:
        return bool(
            db.execute(
                """SELECT 1 FROM roles r JOIN sources s ON s.id=r.source
            WHERE s.board=? AND r.driver IN ('agent_mail','grok','local','perplexity','hermes','github_report')
            AND r.phase IN ('claimed','running','pending','approval') AND r.begun>? LIMIT 1""",
                (item["id"], (relay.clock() - timedelta(minutes=30)).isoformat()),
            ).fetchone()
        )


def tick(relay, only):
    tasks = _claim(relay, only)
    if tasks:
        with ThreadPoolExecutor(max_workers=8, thread_name_prefix="relay") as pool:
            futures = [
                pool.submit(_run, relay, row)
                for row in tasks
                if row["driver"] != "shared"
            ]
            native = relay._native_tick(only)
            for future in futures:
                future.result()
            for row in tasks:
                if row["driver"] == "shared":
                    _run(relay, row)
    else:
        native = relay._native_tick(only)
    _deliver(relay, only)
    return native + len(tasks)
