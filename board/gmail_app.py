"""Optional self-hosted Gmail delivery using an owner-issued app password.

The owner stores credentials and persists the dispatch reservation before
calling send. An SMTP exception is an unknown outcome, never a reason to retry.
Only agent_mail.parse_reply can promote returned MIME to an accepted report.
"""

import imaplib
import re
import smtplib
import ssl
from contextlib import contextmanager
from email import policy
from email.errors import MessageError
from email.parser import BytesHeaderParser

from .agent_mail import (
    BRAND,
    LEGACY,
    check_recipient,
    exact_id,
    message_id,
    reply_brand,
)
from .spec import Problem

_TIMEOUT = 10
_MAX_BYTES = 1024 * 1024
_MAX_REPLIES = 8
_MAX_ADDRESS = 64
_SMTP_AUTHENTICATED = 235
_AUTH = "Gmail 驗證失敗，請確認兩步驟驗證和應用程式密碼。"
_READ = "無法讀取指定的 Gmail 回信，請稍後再查。"
_UNKNOWN = "無法確認 Gmail 寄送結果。請檢查寄件備份，避免重複寄出。"
_INVALID = f"只可從本人 Gmail 單獨寄出本次 {BRAND} 工作給 Muse 或 Dots。"
_HEADER_ERRORS = (MessageError, LookupError, ValueError, TypeError, AttributeError, RecursionError)
_TRANSPORT_ERRORS = (imaplib.IMAP4.error, OSError, ValueError, EOFError)
_PASSWORD = re.compile(r"[a-z]{16}|[a-z]{4}(?: [a-z]{4}){3}")
_PERSONAL = re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)*@gmail\.com")
_JOB = re.compile(r"[a-f0-9]{32}")
_SEND_HEADERS = {
    "from",
    "to",
    "subject",
    "message-id",
    "mime-version",
    "date",
    "content-type",
    "content-transfer-encoding",
}


def _credentials(address, password):
    if not isinstance(address, str) or not address.isascii():
        raise Problem("請使用個人 Gmail 地址。")
    address = address.strip(" ").lower()
    if not _PERSONAL.fullmatch(address) or len(address.split("@")[0]) > _MAX_ADDRESS:
        raise Problem("請使用個人 Gmail 地址。")
    # This validates only the format. Google verifies the actual credential.
    if not isinstance(password, str) or not _PASSWORD.fullmatch(password):
        raise Problem("請填 Google 產生的 16 個小寫字母應用程式密碼，勿填帳號密碼。")
    return {"provider": "gmail_app", "address": address, "app_password": password.replace(" ", "")}


def _grant(creds):
    if not isinstance(creds, dict) or creds.get("provider") != "gmail_app":
        raise Problem(_AUTH)
    return _credentials(creds.get("address"), creds.get("app_password"))


def _recipient(value):
    if not isinstance(value, str):
        raise Problem(_INVALID)
    brand = "Muse" if value.lower().endswith("@muse.ai") else "Dots"
    return check_recipient(brand, value)


@contextmanager
def _inbox(creds):
    with imaplib.IMAP4_SSL(
        "imap.gmail.com", 993, ssl_context=ssl.create_default_context(), timeout=_TIMEOUT
    ) as mailbox:
        mailbox.debug = 0
        status, _ = mailbox.login(creds["address"], creds["app_password"])
        if status != "OK" or mailbox.select("INBOX", readonly=True)[0] != "OK":
            raise Problem(_AUTH)
        yield mailbox


@contextmanager
def _smtp(creds):
    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=_TIMEOUT
    ) as sender:
        sender.set_debuglevel(0)
        status, _ = sender.login(creds["address"], creds["app_password"])
        if status != _SMTP_AUTHENTICATED:
            raise Problem(_AUTH)
        yield sender


def check(address, app_password):
    """Verify both logins without listing messages, writing, or sending mail."""
    creds = _credentials(address, app_password)
    try:
        with _inbox(creds), _smtp(creds):
            return creds
    except _TRANSPORT_ERRORS:
        raise Problem(_AUTH) from None


def _envelope(owner, raw):
    if not isinstance(raw, bytes) or len(raw) > _MAX_BYTES:
        raise Problem(_INVALID)
    try:
        msg = BytesHeaderParser(policy=policy.default).parsebytes(raw)
        fields = [key.lower() for key in msg]
        if msg.defects or len(fields) != len(set(fields)) or set(fields) - _SEND_HEADERS:
            raise Problem(_INVALID)
        if any(header.defects for header in msg.values()):
            raise Problem(_INVALID)
        recipient = _recipient(str(msg["To"]))
        match = re.fullmatch(re.escape(BRAND) + r" ([0-9a-f]{32})", str(msg["Subject"]))
        if str(msg["From"]).lower() != owner or not match:
            raise Problem(_INVALID)
        if not exact_id(msg.get_all("Message-ID", []), message_id(owner, match[1])):
            raise Problem(_INVALID)
        return recipient, message_id(owner, match[1])
    except _HEADER_ERRORS:
        raise Problem(_INVALID) from None


def send(creds, raw: bytes):
    """Submit exactly once. SMTP accepts no other envelope recipients."""
    grant = _grant(creds)
    owner = grant["address"]
    recipient, mid = _envelope(owner, raw)
    try:
        with _smtp(grant) as sender:
            if sender.sendmail(owner, [recipient], raw):
                raise Problem(_UNKNOWN)
    except _TRANSPORT_ERRORS:
        raise Problem(_UNKNOWN) from None
    return {"id": mid, "threadId": mid}


def _search(mailbox, owner, recipient, job_id, name):
    status, result = mailbox.uid(
        "SEARCH",
        None,
        "FROM",
        f'"{recipient}"',
        "TO",
        f'"{owner}"',
        "SUBJECT",
        f'"{name} {job_id}"',
        "HEADER",
        "In-Reply-To",
        f'"{message_id(owner, job_id, name)}"',
        "SMALLER",
        str(_MAX_BYTES + 1),
    )
    if status != "OK" or not result or not isinstance(result[0], bytes):
        raise Problem(_READ)
    ids = result[0].split()
    if any(not re.fullmatch(rb"[1-9][0-9]{0,9}", uid) for uid in ids):
        raise Problem(_READ)
    return sorted(set(ids), key=int)[-_MAX_REPLIES:]


def _fetch(mailbox, uid):
    # Cap the literal on the server, then reject oversized or mismatched data.
    status, rows = mailbox.uid("FETCH", uid, f"(UID BODY.PEEK[]<0.{_MAX_BYTES + 1}>)")
    records = [item for item in (rows or []) if isinstance(item, tuple)]
    if status != "OK" or len(records) != 1:
        raise Problem(_READ)
    header, raw = records[0]
    if not isinstance(header, bytes):
        raise Problem(_READ)
    # Servers may place UID before or after the FETCH literal. Never match
    # the UID against the returned message content itself.
    metadata = b" ".join([header, *(item for item in rows if isinstance(item, bytes))])
    if re.findall(rb"\bUID ([0-9]+)\b", metadata) != [uid]:
        raise Problem(_READ)
    if not isinstance(raw, bytes) or not raw or len(raw) > _MAX_BYTES:
        raise Problem(_READ)
    return raw


def _only(msg, header, expected):
    items = msg.get_all(header, [])
    if len(items) != 1 or items[0].defects:
        return False
    addresses = items[0].addresses
    return len(addresses) == 1 and addresses[0].addr_spec.lower() == expected


def _direct_reply(raw, owner, sender, job_id, name):
    try:
        msg = BytesHeaderParser(policy=policy.default).parsebytes(raw)
        if msg.defects or not _only(msg, "From", sender) or not _only(msg, "To", owner):
            return False
        if any(h.lower() in ("cc", "bcc", "list-id") or h.lower().startswith("resent-") for h in msg):
            return False
        subjects = msg.get_all("Subject", [])
        return (
            len(subjects) == 1
            and reply_brand(subjects[0], job_id) == name
            and exact_id(msg.get_all("In-Reply-To", []), message_id(owner, job_id, name))
        )
    except _HEADER_ERRORS:
        return False


def replies(creds, recipient, job_id, thread_id) -> list[bytes]:
    """Return exact direct replies, without changing Gmail read flags."""
    grant = _grant(creds)
    owner = grant["address"]
    recipient = _recipient(recipient)
    if not isinstance(job_id, str) or not _JOB.fullmatch(job_id):
        raise Problem(_READ)
    name = LEGACY if thread_id == message_id(owner, job_id, LEGACY) else BRAND
    if thread_id != message_id(owner, job_id, name):
        raise Problem(_READ)
    found = []
    try:
        with _inbox(grant) as mailbox:
            for uid in _search(mailbox, owner, recipient, job_id, name):
                raw = _fetch(mailbox, uid)
                if _direct_reply(raw, owner, recipient, job_id, name):
                    found.append(raw)
    except _TRANSPORT_ERRORS:
        raise Problem(_READ) from None
    return found
