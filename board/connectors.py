"""Read-only data sources. The caller owns OAuth state, credentials and storage."""

import base64
import hashlib
import json
import math
import os
import re
from datetime import UTC, date, datetime, timedelta, timezone
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import (
    HTTPDefaultErrorHandler,
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from . import __version__
from .spec import PUBLIC

_SCOPE = {
    "gsc": "https://www.googleapis.com/auth/webmasters.readonly",
    "ga4": "https://www.googleapis.com/auth/analytics.readonly",
}
_SITES = "https://www.googleapis.com/webmasters/v3/sites"
_ANALYTICS = "https://analyticsadmin.googleapis.com/v1beta/accountSummaries"
_TOKEN = "https://oauth2.googleapis.com/token"


class ConnectorError(Exception):
    """Safe to display. Never include upstream response bodies, tokens or URLs."""

    def __init__(self, message, code=None, moved=None):
        super().__init__(message)
        self.code = code
        self.moved = moved


class _NoRedirect(HTTPRedirectHandler):
    # Return the original response as HTTPError, so the connector can inspect
    # Location without forwarding an authenticated request.
    http_error_301 = http_error_302 = http_error_303 = HTTPDefaultErrorHandler.http_error_default
    http_error_307 = http_error_308 = HTTPDefaultErrorHandler.http_error_default


_HTTP = build_opener(_NoRedirect)
_BAD_DATA = "資料來源的回應格式異常，已保留原有資料。"


def _request(url, *, token=None, payload=None, form=None, accept="application/json"):
    headers = {"User-Agent": f"LS-Labs-OpenAgent-Dashboard/{__version__}", "Accept": accept}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        with _HTTP.open(Request(url, data=data, headers=headers), timeout=15) as stream:
            data = stream.read(4_194_305)
            if len(data) > 4_194_304:
                raise ConnectorError(_BAD_DATA)
            result = json.loads(data)
        if not isinstance(result, dict):
            raise ConnectorError(_BAD_DATA)
        return result
    except HTTPError as err:
        moved = err.headers.get("Location") if err.code in (301, 307, 308) else None
        spent = err.code in (403, 429) and err.headers.get("X-RateLimit-Remaining") == "0"
        err.close()
        if spent and not token:
            raise ConnectorError(
                "GitHub 每小時只提供 60 次免登入讀取，這個網路已經用完，要等下一個小時才會有數字。", 403
            ) from None
        if err.code in (400, 401) and url == _TOKEN:
            raise ConnectorError("Google 授權未完成或已過期，請重新連接。") from None
        hints = {
            401: "請重新授權。",
            403: "請確認讀取權限。",
            404: "請確認資料來源仍存在且可讀取。",
            429: "請稍後再試。",
        }
        raise ConnectorError(
            f"資料來源回傳 HTTP {err.code}。{hints.get(err.code, '請稍後重試。')}",
            err.code,
            moved,
        ) from None
    except (OSError, HTTPException, ValueError, RecursionError):
        raise ConnectorError("無法連線至資料來源或讀取回應，請稍後再試。") from None


def google_ready():
    return all(os.environ.get(k, "").strip() for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"))


def _scope(provider):
    if provider not in _SCOPE:
        raise ConnectorError("不支援的 Google 資料來源。")
    if not google_ready():
        raise ConnectorError("請先在執行環境設定 Google OAuth 用戶端。")
    return _SCOPE[provider]


def oauth_url(redirect_uri, state, verifier, provider):
    scope = _scope(provider)
    if not state or not re.fullmatch(r"[a-zA-Z0-9._~-]{43,128}", verifier):
        raise ConnectorError("授權要求已失效，請重新連接。")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
            "scope": scope,
            "access_type": "offline",
            "prompt": "consent",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )


def _token(provider, field, **form):
    requested = _scope(provider)
    response = _request(
        _TOKEN,
        form={
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            **form,
        },
    )
    if (
        requested not in str(response.get("scope", requested)).split()
        or not isinstance(response.get(field), str)
        or not response[field]
    ):
        raise ConnectorError("尚未取得讀取及離線更新權限，請重新授權。")
    return response[field]


def exchange(code, redirect_uri, verifier, provider):
    refresh = _token(
        provider,
        "refresh_token",
        code=code,
        redirect_uri=redirect_uri,
        code_verifier=verifier,
        grant_type="authorization_code",
    )
    return {"provider": provider, "refresh_token": refresh}


def _access(provider, credentials):
    if (
        not credentials
        or credentials.get("provider", provider) != provider
        or not credentials.get("refresh_token")
    ):
        raise ConnectorError("請先連接對應的 Google 服務。")
    return _token(
        provider, "access_token", grant_type="refresh_token", refresh_token=credentials["refresh_token"]
    )


def list_targets(provider, credentials):
    """Enumerate only properties visible to the authorized account."""
    token = _access(provider, credentials)
    try:
        if provider == "gsc":
            return [
                {"id": site["siteUrl"], "label": site["siteUrl"]}
                for site in _request(_SITES, token=token).get("siteEntry", [])
                if site.get("permissionLevel") != "siteUnverifiedUser"
            ]
        targets = {}
        page = {"pageSize": 200}
        for _ in range(100):
            result = _request(_ANALYTICS + "?" + urlencode(page), token=token)
            for account in result.get("accountSummaries", []):
                for prop in account.get("propertySummaries", []):
                    key = prop["property"].removeprefix("properties/")
                    if re.fullmatch("[0-9]+", key):
                        targets[key] = {"id": key, "label": f"{prop.get('displayName', 'GA4')} ({key})"}
            if not result.get("nextPageToken"):
                return list(targets.values())
            page["pageToken"] = result["nextPageToken"]
        raise ConnectorError("帳戶過多，請改用可存取較少資源的帳戶。")
    except (KeyError, TypeError, AttributeError):
        raise ConnectorError(_BAD_DATA) from None


def _number(n):
    if n is None:
        return None
    if type(n) not in (int, float) or not math.isfinite(n) or n < 0:
        raise ConnectorError(_BAD_DATA)
    return n


def _github(target, now):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", target) or target.split("/")[1] in (
        ".",
        "..",
    ):
        raise ConnectorError("GitHub 來源請使用 owner/repo 格式。")
    token = os.environ.get("GITHUB_TOKEN")
    try:
        repo = _request("https://api.github.com/repos/" + target, token=token)
    except ConnectorError as exc:
        # A renamed or transferred repository answers with its permanent numeric address.
        if not re.fullmatch(r"https://api\.github\.com/repositories/[0-9]+", exc.moved or ""):
            raise
        repo = _request(exc.moved, token=token)
    if repo.get("private") is not False:
        raise ConnectorError("僅支援公開 GitHub 儲存庫。")
    values = {
        key: _number(repo[field])
        for key, field in (
            ("stars", "stargazers_count"),
            ("forks", "forks_count"),
            ("issues", "open_issues_count"),
        )
    }
    return {now.astimezone(UTC).date(): values}


def _github_report(target, credentials, now):
    match = re.fullmatch(
        r"([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]{1,100})/((?:dashboard|open-agent-dashboard|relay)/[A-Za-z0-9_-]{1,64}\.json)", target
    )
    if not match or match[2] in (".", ".."):
        raise ConnectorError("報表來源請使用 owner/repo/dashboard/name.json 格式。")
    token = (credentials or {}).get("token")
    if not isinstance(token, str) or not re.fullmatch(r"[\x21-\x7e]+", token):
        raise ConnectorError("請先綁定此報表的 GitHub 唯讀權杖。")
    # GitHub returns the raw JSON directly at this endpoint. Never use
    # download_url or follow a redirect with the repository credential.
    data = _request(
        f"https://api.github.com/repos/{match[1]}/{match[2]}/contents/{match[3]}",
        token=token,
        accept="application/vnd.github.raw+json",
    )
    if set(data) != {"rows"} or not isinstance(data["rows"], list) or len(data["rows"]) > 90:
        raise ConnectorError(_BAD_DATA)
    latest = now.astimezone(timezone(timedelta(hours=14))).date()
    seen = set()
    for row in data["rows"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"day", "values"}
            or not isinstance(row["values"], dict)
        ):
            raise ConnectorError(_BAD_DATA)
        day = date.fromisoformat(row["day"])
        if day.isoformat() != row["day"] or day > latest or day in seen:
            raise ConnectorError("報表有日期重複、超前或格式不符。")
        seen.add(day)
    return sorted(data["rows"], key=lambda r: r["day"])


def _gsc(target, credentials, now):
    if not target.startswith(("https://", "http://", "sc-domain:")):
        raise ConnectorError("請選擇 Search Console 中的完整資源名稱。")
    # Search Console groups by Pacific date. Asking for finalized dates removes
    # provisional rows; request a wider window to allow for reporting delays.
    end = now.astimezone(UTC).date() - timedelta(days=1)
    payload = {
        "startDate": (end - timedelta(days=29)).isoformat(),
        "endDate": end.isoformat(),
        "dimensions": ["date"],
        "type": "web",
        "dataState": "final",
    }
    result = _request(
        f"{_SITES}/{quote(target, safe='')}/searchAnalytics/query",
        token=_access("gsc", credentials),
        payload=payload,
    )
    daily = {}
    for row in result.get("rows", []):
        item = {key: _number(row.get(key)) for key in ("clicks", "impressions", "ctr", "position")}
        if item["ctr"] is not None:
            item["ctr"] = round(item["ctr"] * 100, 6)
        daily[date.fromisoformat(row["keys"][0])] = item
    return daily


def _ga4(target, credentials):
    if not re.fullmatch("[0-9]+", target):
        raise ConnectorError("請選擇 GA4 的數字資源 ID。")
    # Relative dates use the GA4 property's own time zone. Yesterday is a
    # complete calendar day, but GA4 may still revise its figures.
    payload = {
        "dateRanges": [{"startDate": "14daysAgo", "endDate": "yesterday"}],
        "dimensions": [{"name": "date"}],
        "keepEmptyRows": True,
        "metrics": [{"name": k} for k in ("activeUsers", "sessions", "screenPageViews")],
    }
    result = _request(
        f"https://analyticsdata.googleapis.com/v1beta/properties/{target}:runReport",
        token=_access("ga4", credentials),
        payload=payload,
    )
    daily = {}
    for row in result.get("rows", []):
        day = datetime.strptime(row["dimensionValues"][0]["value"], "%Y%m%d").date()
        daily[day] = {
            k: _number(int(v["value"])) if v.get("value") is not None else None
            for k, v in zip(("users", "sessions", "views"), row["metricValues"], strict=True)
        }
    return daily


def fetch(provider, target, credentials, now):
    """Return chronological, per-source daily values. Never impute missing days."""
    if not isinstance(target, str) or not target:
        raise ConnectorError("請指定資料來源。")
    try:
        if provider == "github_report":
            return _github_report(target, credentials, now)
        if provider in PUBLIC:
            from . import public

            daily = public.FETCH[provider](target, now)
        elif provider == "gsc":
            daily = _gsc(target, credentials, now)
        elif provider == "ga4":
            daily = _ga4(target, credentials)
        else:
            raise ConnectorError("不支援的資料來源。")
        kept = 60 if provider in PUBLIC else 14
        return [{"day": d.isoformat(), "values": daily[d]} for d in sorted(daily)[-kept:]]
    except (KeyError, AttributeError, TypeError, IndexError, OverflowError, ValueError):
        raise ConnectorError(_BAD_DATA) from None
