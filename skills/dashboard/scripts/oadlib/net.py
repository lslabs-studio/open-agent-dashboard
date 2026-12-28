"""One careful way to read the web: https only, named hosts only, keys never follow a redirect."""

import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import VERSION, Oops

LIMIT = 16 * 1024 * 1024
AGENT = f"OpenAgentDashboard/{VERSION}"


class Refused(Oops):
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


class _Stay(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_STAY, _FOLLOW = build_opener(_Stay), build_opener()


def allowed(url, hosts):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    match = re.fullmatch(r"[a-z0-9.-]+", host) and any(host == h or (h.startswith("*.") and host.endswith(h[1:])) for h in hosts)
    if parts.scheme != "https" or not match or parts.username or parts.port not in (None, 443):
        raise Oops(f"This source is only allowed to contact {', '.join(hosts)}, not {host or 'that address'}.")


def fetch(url, *, headers=None, body=None, hosts=None, follow=False, private=False, pauses=(1, 3)):
    """Return raw bytes. `private` marks requests that carry a key."""
    if hosts is not None:
        allowed(url, hosts)
    sent = {"User-Agent": AGENT, "Accept": "*/*", **(headers or {})}
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        sent.setdefault("Content-Type", "application/json")
    opener = _FOLLOW if follow and not private else _STAY
    host = urlsplit(url).hostname
    for pause in (*pauses, None):
        try:
            with opener.open(Request(url, data=data, headers=sent), timeout=25) as stream:
                raw = stream.read(LIMIT + 1)
            if len(raw) > LIMIT:
                raise Oops(f"{host} sent more data than expected.")
            return raw
        except HTTPError as error:
            code = error.code
            error.close()
            if code in (429, 502, 503) and pause:
                time.sleep(pause)
                continue
            why = {
                400: "It did not understand the request. A name or id is probably wrong.",
                401: "The key was not accepted. It may be mistyped, expired or revoked.",
                403: "Access was refused. The key probably lacks one of the read permissions, or the service blocks this.",
                404: "It could not find that. Check the name or address.",
                429: "Too many requests right now. Try again later.",
            }.get(code, "The service moved this address." if 300 <= code < 400 else "The service had a problem. Try again later.")
            raise Refused(f"{host} answered {code}. {why}", code) from None
        except (URLError, OSError, ValueError) as error:
            if pause and not private:
                time.sleep(pause)
                continue
            hint = ""
            if "CERTIFICATE_VERIFY" in str(error):
                hint = (" Python cannot check certificates. On a Mac, run 'Install Certificates.command' "
                        "in the Python folder, or use /usr/bin/python3.")
            raise Refused(f"Could not reach {host}.{hint or ' Check the internet connection, or whether this environment blocks it.'}", 0) from None
    raise Refused(f"Could not reach {host}.", 0)


def as_json(raw, host="The service"):
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise Oops(f"{host} did not answer with data (it may have sent a web page instead).") from None


def pick(value, path):
    """Walk 'a.b.0.c'. Returns None when a step is missing."""
    if path in ("", None):
        return value
    for step in str(path).split("."):
        if isinstance(value, dict):
            value = value.get(step)
        elif isinstance(value, list) and re.fullmatch(r"-?\d+", step):
            value = value[int(step)] if -len(value) <= int(step) < len(value) else None
        else:
            return None
    return value
