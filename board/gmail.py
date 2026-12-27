"""Desktop OAuth and one-shot Gmail transport. The owner stores credentials and checks MIME."""

import base64
import hashlib
import os
import re
import secrets
import time
from email.errors import MessageError
from email.headerregistry import HeaderRegistry
from urllib.parse import urlencode

from .agent_mail import reply_brand
from .connectors import _TOKEN, ConnectorError, _request, google_ready
from .spec import Problem

_API = "https://gmail.googleapis.com/gmail/v1/users/me/"
_SCOPES = ("https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly")
_AUTH = "Gmail 授權、信箱或權限無法確認，請重新連結。"
_READ = "無法讀取指定的 Gmail 回覆，請稍後再查。"
_UNKNOWN = "無法確認 Gmail 寄送結果，請先檢查寄件備份，避免重複寄出。"
_ID = re.compile(r"[a-zA-Z0-9_-]{1,128}")
_ADDRESS = re.compile(r"[a-zA-Z0-9._%+-]{1,64}@[a-zA-Z0-9.-]{1,253}")
_HEADER = HeaderRegistry()


def ready() -> bool:
    return google_ready()


def _require(ok, error=_AUTH):
    if not ok:
        raise Problem(error)


def _fetch(url, error, **kwargs):
    try:
        result = _request(url, **kwargs)
    except (ConnectorError, OSError, ValueError):
        raise Problem(error) from None
    _require(isinstance(result, dict), error)
    return result


def _token(value):
    _require(isinstance(value, str) and re.fullmatch(r"[!-~]{1,16384}", value))
    return value


def _callback(url):
    _require(isinstance(url, str))
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/oauth/gmail", url)
    _require(match and int(match[1]) <= 65535)
    return url


def start_auth(callback_url, state):
    """The HTTP owner issues and atomically redeems a single-use state."""
    _require(ready())
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    session = {"provider": "gmail", "redirect_uri": _callback(callback_url), "code_verifier": verifier}
    query = {
        "client_id": os.environ["GOOGLE_CLIENT_ID"],
        "redirect_uri": callback_url,
        "response_type": "code",
        "scope": " ".join(_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": _token(state),
        "code_challenge": base64.urlsafe_b64encode(digest).decode().rstrip("="),
        "code_challenge_method": "S256",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(query), session


def _exchange(**form):
    _require(ready())
    result = _fetch(_TOKEN, _AUTH, form={
        **form,
        "client_id": os.environ["GOOGLE_CLIENT_ID"],
        "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
    })
    scope = result.get("scope")
    _require(isinstance(scope, str) and set(_SCOPES).issubset(scope.split()))
    _require(str(result.get("token_type")).lower() == "bearer")
    lifetime = result.get("expires_in")
    _require(type(lifetime) is int and 0 < lifetime < 2**32)
    return {
        "provider": "gmail",
        "refresh_token": _token(result.get("refresh_token", form.get("refresh_token"))),
        "access_token": _token(result.get("access_token")),
        "expires_at": int(time.time()) + lifetime,
    }


def _profile(access):
    email = _fetch(_API + "profile", _AUTH, token=access).get("emailAddress")
    _require(isinstance(email, str) and _ADDRESS.fullmatch(email))
    return email.lower()


def finish_auth(session, code) -> dict:
    _require(isinstance(session, dict) and session.get("provider") == "gmail")
    verifier = _token(session.get("code_verifier"))
    _require(re.fullmatch(r"[a-zA-Z0-9._~-]{43,128}", verifier))
    creds = _exchange(
        grant_type="authorization_code",
        code=_token(code),
        code_verifier=verifier,
        redirect_uri=_callback(session.get("redirect_uri")),
    )
    creds["address"] = _profile(creds["access_token"])
    return creds


def _access(creds):
    """Persist the mutated grant even when the subsequent Gmail operation fails."""
    _require(isinstance(creds, dict) and creds.get("provider") == "gmail")
    expires = creds.get("expires_at", 0)
    _require(type(expires) is int)
    current = creds
    if expires < time.time() + 45:
        current = _exchange(grant_type="refresh_token", refresh_token=_token(creds.get("refresh_token")))
    access = _token(current.get("access_token"))
    _require(_profile(access) == creds.get("address"))
    if current is not creds:
        creds.update(current)
    return access


def _valid_id(value):
    return isinstance(value, str) and _ID.fullmatch(value)


def send(creds, raw: bytes) -> dict:
    """Submit exactly once. A missing receipt does not establish failure."""
    _require(isinstance(raw, bytes) and raw, "寄件內容無效。")
    data = {"raw": base64.urlsafe_b64encode(raw).decode()}
    result = _fetch(_API + "messages/send", _UNKNOWN, token=_access(creds), payload=data)
    _require(_valid_id(result.get("id")) and _valid_id(result.get("threadId")), _UNKNOWN)
    return {"id": result["id"], "threadId": result["threadId"]}


def _matches(message, recipient, job_id):
    """Limit retrieval by Gmail metadata. Authentication and body checks belong to the caller."""
    try:
        headers = {}
        for header in message["payload"]["headers"]:
            key = header["name"].lower()
            if key in headers or not isinstance(header["value"], str):
                return False
            headers[key] = header["value"]
        sender = _HEADER("From", headers["from"])
        subject = str(_HEADER("Subject", headers["subject"]))
        return (
            not sender.defects
            and len(sender.addresses) == 1
            and sender.addresses[0].addr_spec.lower() == recipient.lower()
            and reply_brand(subject, job_id) is not None
        )
    except (KeyError, TypeError, AttributeError, ValueError, IndexError, MessageError, RecursionError):
        # Malformed or ambiguous headers never qualify for raw message retrieval.
        return False


def _raw(access, uid, thread_id):
    result = _fetch(_API + f"messages/{uid}?format=raw&fields=id,threadId,raw", _READ, token=access)
    _require(result.get("id") == uid and result.get("threadId") == thread_id, _READ)
    encoded = result.get("raw")
    _require(isinstance(encoded, str) and encoded, _READ)
    try:
        return base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
    except ValueError:
        raise Problem(_READ) from None


def replies(creds, recipient: str, job_id: str, thread_id: str) -> list[bytes]:
    """Inspect only the returned Gmail thread, never search the mailbox."""
    _require(_valid_id(thread_id), _READ)
    _require(isinstance(job_id, str) and re.fullmatch(r"[a-fA-F0-9]{32}", job_id), _READ)
    _require(isinstance(recipient, str) and _ADDRESS.fullmatch(recipient), _READ)
    access = _access(creds)
    query = urlencode({
        "format": "metadata",
        "metadataHeaders": ["From", "Subject"],
        "fields": "id,messages(id,threadId,labelIds,payload/headers)",
    }, doseq=True)
    thread = _fetch(_API + f"threads/{thread_id}?" + query, _READ, token=access)
    messages = thread.get("messages")
    _require(thread.get("id") == thread_id and isinstance(messages, list), _READ)
    found = []
    for msg in messages:
        if not isinstance(msg, dict) or msg.get("threadId") != thread_id or not _valid_id(msg.get("id")):
            continue
        labels = msg.get("labelIds", [])
        if not isinstance(labels, list) or any(k in labels for k in ("SENT", "DRAFT", "TRASH", "SPAM")):
            continue
        if _matches(msg, recipient, job_id):
            found.append(msg["id"])
    return [_raw(access, uid, thread_id) for uid in found[-8:]]
