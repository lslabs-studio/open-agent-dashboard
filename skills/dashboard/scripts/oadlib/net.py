"""One careful way to read the web: https only, named hosts only, keys never follow a redirect."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
from collections.abc import Sequence
from dataclasses import dataclass
from http.client import HTTPException, HTTPSConnection
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)

from . import VERSION, Oops

LIMIT = 16 * 1024 * 1024
AGENT = f"OpenAgentDashboard/{VERSION}"
MAX_REDIRECTS = 5
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HOST = re.compile(rf"(?:{_LABEL}\.)+[a-z][a-z0-9-]{{0,61}}[a-z0-9]")


class Refused(Oops):
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def hostname(value):
    return isinstance(value, str) and len(value) <= 253 and bool(_HOST.fullmatch(value))


def allowed(url, hosts=None):
    """Check the original URL and every subsequent target against the same names."""
    if not isinstance(url, str) or re.search(r"[\x00-\x20\x7f\\]", url):
        raise Oops("Only an HTTPS link with a public host name is allowed.")
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        raise Oops("That is not a valid HTTPS link.") from None
    if parts.scheme != "https" or not hostname(host) or parts.netloc.lower() not in (host, host + ":443"):
        raise Oops("Only HTTPS on port 443 with a public host name and no login is allowed.")
    if hosts is not None and not any(host == h or (h.startswith("*.") and host.endswith(h[1:])) for h in hosts):
        raise Oops(f"This source is only allowed to contact {', '.join(hosts)}. Give the final HTTPS link directly.")
    return host


def _public(address):
    ip = ipaddress.ip_address(address)
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_link_local or ip.is_loopback)


def public_tls(host, timeout, context):
    """Connect to an address we just checked, keeping the DNS name for SNI and certificate validation."""
    records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not records or not all(_public(record[4][0]) for record in records):
        raise Oops("This address does not resolve exclusively to public internet addresses.")
    for family, kind, protocol, _, address in records:
        with socket.socket(family, kind, protocol) as plain:
            plain.settimeout(timeout)
            try:
                plain.connect(address)
            except OSError as error:
                last_error = error
                continue
            return context.wrap_socket(plain, server_hostname=host)
    raise last_error


class _PublicConnection(HTTPSConnection):
    def connect(self):
        self.sock = public_tls(self.host, self.timeout, self._context)


class _HTTPS(HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PublicConnection, req)


class _Stay(HTTPRedirectHandler):
    """Give the original response to our policy before urllib processes any redirect."""

    def http_error_302(self, req, fp, code, msg, headers):
        raise HTTPError(req.full_url, code, msg, headers, fp)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


# A proxy would resolve the host independently of the address checks above.
_STAY = build_opener(ProxyHandler({}), _Stay, _HTTPS)


def _read(url, data, headers, hosts, follow):
    for _ in range(MAX_REDIRECTS + 1):
        host = allowed(url, hosts)
        try:
            with _STAY.open(Request(url, data=data, headers=headers), timeout=25) as stream:
                raw = stream.read(LIMIT + 1)
        except HTTPError as error:
            location = error.headers.get("Location") if error.headers else None
            if not follow or not location or error.code not in (301, 302, 303, 307, 308):
                raise
            error.close()
            url = urljoin(url, location)
            continue
        if len(raw) > LIMIT:
            raise Oops(f"{host} sent more data than expected.")
        return raw
    raise Oops("Too many redirects. Give the final HTTPS link directly.")


@dataclass(frozen=True)
class _Policy:
    hosts: Sequence[str] | None = None
    follow: bool = False
    private: bool = False
    pauses: Sequence[float] = (1, 3)

    def attempt(self, url, data, sent, retry=False):
        """Return bytes, or None only when another attempt is permitted."""
        host = allowed(url, self.hosts)
        hosts = [host] if self.hosts is None else self.hosts
        redirect = self.follow and not self.private and data is None
        try:
            return _read(url, data, sent, hosts, redirect)
        except HTTPError as error:
            code = error.code
            error.close()
            if retry and code in (429, 502, 503):
                return None
            why = {
                400: "It did not understand the request. A name or id is probably wrong.",
                401: "The key was not accepted. It may be mistyped, expired or revoked.",
                403: "Access was refused. The key probably lacks one of the read permissions, or the service blocks this.",
                404: "It could not find that. Check the name or address.",
                429: "Too many requests right now. Try again later.",
            }.get(code, "The service moved this address." if 300 <= code < 400 else "The service had a problem. Try again later.")
            raise Refused(f"{host} answered {code}. {why}", code) from None
        except (URLError, OSError, ValueError, HTTPException) as error:
            if retry and not self.private:
                return None
            hint = ""
            if "CERTIFICATE_VERIFY" in str(error):
                hint = (" Python cannot check certificates. On a Mac, run 'Install Certificates.command' "
                        "in the Python folder, or use /usr/bin/python3.")
            raise Refused(f"Could not reach {host}.{hint or ' Check the internet connection, or whether this environment blocks it.'}", 0) from None


def fetch(url, *, headers=None, body=None, **transport):
    """Return bytes. Transport keywords are hosts, follow, private (carries a key) and pauses."""
    policy = _Policy(**transport)
    sent = {"User-Agent": AGENT, "Accept": "*/*", **(headers or {})}
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        sent.setdefault("Content-Type", "application/json")
    for pause in policy.pauses:
        result = policy.attempt(url, data, sent, retry=bool(pause))
        if result is not None:
            return result
        time.sleep(pause)
    return policy.attempt(url, data, sent)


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
