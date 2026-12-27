"""Opt-in notifications. Only the worker calls process(); reading a board has no side effects."""

import hashlib
import html
import json
import os
import re
import secrets
import stat
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from cryptography.fernet import InvalidToken

from . import connectors
from .spec import Problem, dump

_CHANNELS = {
    "off": "未開啟通知",
    "local": "本機通知資料夾",
    "telegram": "Telegram 私人通知",
}
_STATES = {
    "pending": "等待交付",
    "unknown": "送達未知，請先核對收件紀錄",
    "failed": "通知失敗，請檢查授權或資料夾",
    "canceled": "已停止交付",
}


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS delivery_config(
        board TEXT PRIMARY KEY REFERENCES boards(id), channel TEXT NOT NULL,
        recipient TEXT NOT NULL, secret TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS delivery_items(
        id INTEGER PRIMARY KEY, board TEXT NOT NULL REFERENCES boards(id),
        channel TEXT NOT NULL, recipient TEXT NOT NULL, metric_id TEXT NOT NULL,
        period TEXT NOT NULL, kind TEXT NOT NULL, at TEXT NOT NULL, text TEXT NOT NULL,
        state TEXT NOT NULL, filename TEXT, receipt INTEGER)""")
    db.execute("""CREATE INDEX IF NOT EXISTS delivery_event
        ON delivery_items(board,metric_id,period,id)""")


def _config(relay, channel, credentials):
    if channel not in _CHANNELS:
        raise Problem("請選擇本機通知、Telegram 或關閉通知。")
    if channel != "telegram":
        if credentials:
            raise Problem("本機通知使用固定的 notifications 資料夾。")
        return channel, None
    if not isinstance(credentials, dict):
        raise Problem("請提供 Telegram Bot 權杖與私人對話 ID。")
    token = credentials.get("token")
    chat = str(credentials.get("chat_id", ""))
    if not isinstance(token, str) or not re.fullmatch(
        r"[0-9]{4,20}:[A-Za-z0-9_-]{20,100}", token
    ):
        raise Problem("Telegram Bot 權杖格式不符。")
    if not re.fullmatch(r"[1-9][0-9]{0,15}", chat):
        raise Problem("請填入私人對話的數字 ID。")
    payload = dump({"token": token, "chat_id": chat}).encode()
    return hashlib.sha256(payload).hexdigest(), relay.vault().encrypt(payload).decode()


def bind(relay, bid, channel, credentials=None):
    """Called only after the owner confirms this board and destination."""
    with relay.db(True) as db:
        board = relay._board(db, bid)
        if board["demo"] and channel == "telegram":
            raise Problem("示範看板只支援本機通知。")
        recipient, secret = _config(relay, channel, credentials)
        db.execute(
            """INSERT INTO delivery_config VALUES(?,?,?,?) ON CONFLICT(board) DO UPDATE SET
               channel=excluded.channel, recipient=excluded.recipient, secret=excluded.secret""",
            (bid, channel, recipient, secret),
        )
        db.execute(
            """UPDATE delivery_items SET state='canceled'
               WHERE board=? AND recipient!=? AND state='pending'""",
            (bid, recipient),
        )
    relay.wake.set()
    return status(relay, bid)


def status(relay, bid, snapshot=None):
    # A second reader can block behind a writer waiting for the first reader to close.
    with nullcontext(snapshot) if snapshot is not None else relay.db() as db:
        result = db.execute(
            "SELECT channel,recipient FROM delivery_config WHERE board=?", (bid,)
        ).fetchone()
        channel = result[0] if result else "off"
        receipt = (
            db.execute(
                """SELECT state FROM delivery_items WHERE board=? AND channel=? AND recipient=?
               ORDER BY id DESC LIMIT 1""",
                (bid, channel, result[1]),
            ).fetchone()
            if result and channel != "off"
            else None
        )
        items = [
            dict(row)
            for row in db.execute(
                """SELECT state,kind,text,at,filename,period,channel,metric_id FROM delivery_items
                   WHERE board=? ORDER BY id DESC LIMIT 20""",
                (bid,),
            )
        ]
    label = _CHANNELS[channel]
    if receipt:
        state = receipt[0]
        sent = "已存入本機" if channel == "local" else "Telegram 已接收"
        label += " · " + (sent if state == "sent" else _STATES[state])
    elif channel != "off":
        label += " · 尚未傳送"
    return {
        "channel": channel,
        "label": label,
        "enabled": channel != "off",
        "confirmed": bool(receipt and receipt[0] == "sent"),
        "items": items,
    }


def _events(board, now):
    automation = board.get("automation", {})
    insight = board.get("insights", {})
    today = now.astimezone(ZoneInfo(board.get("timezone", "Asia/Taipei"))).date()
    period = automation.get("period") or today.isoformat()
    title = board["title"]
    if automation.get("digest") is True:
        text = f"【定期摘要】{title}\n{period}\n{insight.get('headline', '')}\n{insight.get('summary', '')}"
        yield "", period, "digest", text
    for check in insight.get("checks", []):
        if check["status"] not in ("ok", "alert"):
            continue
        end = check.get("end") or period
        kind = "alert" if check["status"] == "alert" else "correction"
        heading = "指標提醒" if kind == "alert" else "更正 · 已低於警示門檻"
        label = " · ".join(filter(None, (check.get("source_label"), check["label"])))
        before, current, pct = (
            check.get("previous"),
            check.get("current"),
            check.get("change_pct"),
        )
        if before is None or current is None or pct is None:
            continue
        zone = check.get("timezone", "")
        lines = [
            f"【{heading}】{title}",
            f"{label}　{check.get('start') or end} 至 {end} {zone}",
            f"{check.get('aggregation', '')} {before:,} → {current:,} {check.get('unit', '')}（{pct:+,}%）",
            check.get("action", ""),
        ]
        yield check["metric_id"], end, kind, "\n".join(lines).strip()


def _needed(last, kind, recipient):
    if not last:
        return kind != "correction"
    if kind == "digest" or last["state"] != "sent":
        return False
    if kind == "correction" and last["recipient"] != recipient:
        return False
    return last["kind"] != kind


def _queue(relay, board):
    now = relay.clock()
    bid = board["id"]
    count = 0
    with relay.db(True) as db:
        config = db.execute(
            "SELECT * FROM delivery_config WHERE board=?", (bid,)
        ).fetchone()
        if not config or config["channel"] == "off":
            return 0
        channel, recipient = config["channel"], config["recipient"]
        for metric, period, kind, text in _events(board, now):
            last = db.execute(
                """SELECT state,kind,recipient FROM delivery_items
                   WHERE board=? AND metric_id=? AND period=? ORDER BY id DESC LIMIT 1""",
                (bid, metric, period),
            ).fetchone()
            if not _needed(last, kind, recipient):
                continue
            filename = None
            if channel == "local":
                day = date.fromisoformat(period).isoformat()
                filename = f"{day}-{kind}-{secrets.token_hex(8)}.md"
            db.execute(
                """INSERT INTO delivery_items
                   (board,channel,recipient,metric_id,period,kind,at,text,state,filename)
                   VALUES(?,?,?,?,?,?,?,?,'pending',?)""",
                (
                    bid,
                    channel,
                    recipient,
                    metric,
                    period,
                    kind,
                    now.isoformat(),
                    text[:2000],
                    filename,
                ),
            )
            count += 1
    return count


def _write_file(home, row):
    folder = home / "notifications"
    folder.mkdir(exist_ok=True, mode=0o700)
    info = folder.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise OSError("通知資料夾不可使用連結。")
    # Render all non-heading content as literal text, including user or agent labels.
    title, _, body = row["text"].partition("\n")
    safe_title = re.sub(r"([\\\[\]()*_~\x60])", r"\\\1", html.escape(title))
    md = f"# {safe_title}\n\n" + "\n".join("    " + line for line in body.splitlines())
    md += f"\n\nOpenAgent Dashboard · {row['at']}\n"
    staged = None
    try:
        with NamedTemporaryFile(
            dir=folder, encoding="utf-8", mode="w", delete=False
        ) as tmp:
            staged = Path(tmp.name)
            tmp.write(md)
        os.replace(staged, folder / row["filename"])
    finally:
        if staged:
            staged.unlink(missing_ok=True)


def _telegram(relay, row, secret):
    try:
        credentials = json.loads(relay.vault().decrypt(secret.encode()))
    except (InvalidToken, ValueError, OSError, RuntimeError):
        return "failed", None
    payload = {
        "chat_id": credentials["chat_id"],
        "text": row["text"],
        "link_preview_options": {"is_disabled": True},
    }
    try:
        reply = connectors._request(
            "https://api.telegram.org/bot" + credentials["token"] + "/sendMessage",
            payload=payload,
        )
    except connectors.ConnectorError:
        # The server may have accepted a request even when no valid response reached us.
        return "unknown", None
    if reply.get("ok") is False:
        return "failed", None
    result = reply.get("result")
    if reply.get("ok") is True and isinstance(result, dict):
        chat, mid = result.get("chat"), result.get("message_id")
        if (
            isinstance(chat, dict)
            and str(chat.get("id")) == credentials["chat_id"]
            and type(mid) is int
            and mid > 0
        ):
            return "sent", mid
    return "unknown", None


def _dispatch_one(relay, bid):
    with relay.db(True) as db:
        row = db.execute(
            """SELECT i.*, c.secret FROM delivery_items i JOIN delivery_config c
               ON i.board=c.board AND i.recipient=c.recipient AND i.channel=c.channel
               WHERE i.board=? AND i.state='pending' ORDER BY i.id LIMIT 1""",
            (bid,),
        ).fetchone()
        if not row:
            return False
        if row["channel"] == "local":
            # Atomic replace into the same filename permits replay after an interrupted commit.
            try:
                _write_file(relay.home, row)
                state = "sent"
            except OSError:
                state = "failed"
            db.execute(
                "UPDATE delivery_items SET state=? WHERE id=?", (state, row["id"])
            )
            return True
        # Commit before network I/O. A crash from here requires reconciliation, never a blind retry.
        db.execute("UPDATE delivery_items SET state='unknown' WHERE id=?", (row["id"],))
    state, mid = _telegram(relay, row, row["secret"])
    with relay.db(True) as db:
        db.execute(
            "UPDATE delivery_items SET state=?,receipt=? WHERE id=?",
            (state, mid, row["id"]),
        )
    return True


def process(relay, board):
    if board.get("automation", {}).get("paused"):
        return 0
    count = _queue(relay, board)
    while _dispatch_one(relay, board["id"]):
        continue
    return count
