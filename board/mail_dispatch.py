"""One paid job per source. A read may be retried, a send with an unknown outcome may not."""

import json
from datetime import datetime, timedelta
from threading import Lock

from . import agent_mail, gmail, gmail_app, personal, workflow
from .spec import Problem

# Google token refresh and delivery share the same account. Do not let a
# concurrent source overwrite a newly rotated token with an older one.
_MAILBOX = Lock()


def _pending(ticket, message):
    return {"status": "pending", "ticket": ticket, "reason": message}


def _read(transport, creds, recipient, task, ticket):
    try:
        replies = transport.replies(creds, recipient, task["id"], ticket["thread"])
    except (Problem, OSError):
        return _pending(ticket, "暫時讀不到回信，會再查原討論串，不重寄。")
    for raw in reversed(replies):
        report = agent_mail.parse_reply(raw, creds["address"], recipient, task)
        if report:
            if report["status"] == "approval":
                return dict(report, ticket=ticket)
            return report
    return _pending(ticket, "已交給信箱服務，等候對應任務的有效回信。")


def _exchange(account, grant, task, ticket, now):
    transport = gmail_app if account["provider"] == "gmail_app" else gmail
    if (
        grant.get("allow_cost") is not True
        or grant["kind"] != task["kind"]
        or grant["metrics"] != task["metrics"]
        or grant["target"] != task["target"]
    ):
        raise Problem("工作超出原本允許的範圍。")
    recipient = agent_mail.check_recipient(grant["brand"], grant["recipient"])
    if ticket is not None:
        if ticket["job"] != task["id"]:
            raise Problem("寄件紀錄與這份工作不符。")
        report = _read(transport, account, recipient, task, ticket)
        if report["status"] != "complete" and now >= datetime.fromisoformat(
            ticket["until"]
        ):
            raise Problem(
                "一天內未取得有效回信，派工已停止。請先核對原平台的工作與信箱，再重新連線。"
            )
        return report
    raw = agent_mail.compose(grant["brand"], account["address"], recipient, task)
    receipt = transport.send(account, raw)
    ticket = {
        "thread": receipt["threadId"],
        "job": task["id"],
        "until": (now + timedelta(days=1)).isoformat(),
    }
    return _pending(ticket, "信箱服務已接受交辦，尚待 Agent 回覆。")


def run(relay, row, grant, task):
    plan = json.loads(row["body"])
    zone = "America/Los_Angeles" if task["kind"] == "gsc" else plan["timezone"]
    ticket = json.loads(row["ticket"]) if row["ticket"] else None
    with _MAILBOX:
        with relay.db() as db:
            active = workflow.role(db, row["source"])
            if active["generation"] != row["generation"] or active["paused"]:
                raise Problem("已停止派工。")
        account = personal.mail_credentials(relay, grant["grant"])
        if not workflow.begin_dispatch(relay, row):
            raise Problem("已停止派工。")
        saved = dict(account)
        try:
            return _exchange(
                account, grant, dict(task, timezone=zone), ticket, relay.clock()
            )
        finally:
            if account != saved:
                personal.rotate(relay, grant["grant"], account)
