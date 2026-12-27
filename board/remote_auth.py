"""Loopback OAuth for Perplexity Computer. Keep the session inside owner tickets."""

import re
import time
from urllib.parse import urlencode, urlsplit

from .connectors import ConnectorError, _request
from .spec import Problem

_HOST = "www.perplexity.ai"
_SCOPE = "asi:query"
_PATH = "/rest/computer/mcp"
_ORIGIN = "https://" + _HOST
MCP_URL = _ORIGIN + _PATH
_PROVIDER = "perplexity"
_AUTH_FAILED = "Perplexity 授權未完成或已過期，請重新連結。"


def _require(ok):
    if not ok:
        raise Problem(_AUTH_FAILED)


def _endpoint(value):
    """Discovery can select a path, never a new authority or a redirect query."""
    _require(isinstance(value, str) and value.isascii() and value.isprintable())
    try:
        parts = urlsplit(value)
    except ValueError:
        raise Problem(_AUTH_FAILED) from None
    _require(parts.scheme == "https" and parts.netloc == _HOST)
    _require(not parts.query and not parts.fragment and value == _ORIGIN + parts.path)
    _require(re.fullmatch("/[A-Za-z0-9_./~-]+", parts.path) and ".." not in parts.path)
    return value


def _fetch(url, **kwargs):
    try:
        return _request(_endpoint(url), **kwargs)
    except ConnectorError:
        raise Problem(_AUTH_FAILED) from None


def _metadata():
    protection = _fetch(_ORIGIN + "/.well-known/oauth-protected-resource" + _PATH)
    _require(protection.get("resource") == MCP_URL)
    _require(protection.get("authorization_servers") == [MCP_URL])
    scopes = protection.get("scopes_supported")
    _require(isinstance(scopes, list) and _SCOPE in scopes)
    server = _fetch(_ORIGIN + "/.well-known/oauth-authorization-server" + _PATH)
    _require(server.get("issuer") == MCP_URL)
    methods = server.get("code_challenge_methods_supported")
    _require(isinstance(methods, list) and "S256" in methods)
    return {k: _endpoint(server.get(k + "_endpoint")) for k in ("registration", "authorization", "token")}


def _loopback(callback):
    _require(isinstance(callback, str))
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/[A-Za-z0-9_/-]+", callback)
    _require(match and int(match[1]) <= 65535)
    return callback


def _valid_token(value):
    _require(isinstance(value, str) and re.fullmatch(r"[!-~]{1,16384}", value))
    return value


def start_auth(provider, callback_url, state):
    """The local owner must retain this session and consume a single-use state on return."""
    from mcp.client.auth.oauth2 import PKCEParameters

    _require(provider == _PROVIDER)
    _valid_token(state)
    metadata = {
        "client_name": "OpenAgent Dashboard Local",
        "redirect_uris": [_loopback(callback_url)],
        "grant_types": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_method": "none",
        "response_types": ["code"],
        "scope": _SCOPE,
    }
    endpoints = _metadata()
    registration = _fetch(endpoints["registration"], payload=metadata)
    _require(registration.get("redirect_uris", [callback_url]) == [callback_url])
    _require(registration.get("token_endpoint_auth_method", "none") == "none")
    pkce = PKCEParameters.generate()
    session = {
        "provider": provider,
        "client_id": _valid_token(registration.get("client_id")),
        "token_endpoint": endpoints["token"],
        "redirect_uri": callback_url,
        "code_verifier": pkce.code_verifier,
    }
    query = {
        "response_type": "code",
        "client_id": session["client_id"],
        "scope": _SCOPE,
        "state": state,
        "redirect_uri": callback_url,
        "resource": MCP_URL,
        "code_challenge": pkce.code_challenge,
        "code_challenge_method": "S256",
    }
    return endpoints["authorization"] + "?" + urlencode(query), session


def _exchange(session, form):
    _require(session.get("provider") == _PROVIDER)
    client_id = _valid_token(session.get("client_id"))
    token_url = _endpoint(session.get("token_endpoint"))
    result = _fetch(token_url, form={**form, "client_id": client_id, "resource": MCP_URL})
    _require(str(result.get("token_type")).lower() == "bearer")
    _require(_SCOPE in str(result.get("scope", _SCOPE)).split())
    expires = result.get("expires_in")
    _require(type(expires) is int and 0 < expires < 2**32)
    creds = {
        "provider": _PROVIDER,
        "access_token": _valid_token(result.get("access_token")),
        "expires_at": int(time.time()) + expires,
        "client_id": client_id,
        "token_endpoint": token_url,
    }
    refresh = result.get("refresh_token", session.get("refresh_token"))
    if refresh is not None:
        creds["refresh_token"] = _valid_token(refresh)
    return creds


def finish_auth(session, code):
    """Exchange only after the HTTP handler has atomically redeemed the correct state."""
    return _exchange(session, {
        "grant_type": "authorization_code",
        "code": _valid_token(code),
        "code_verifier": _valid_token(session.get("code_verifier")),
        "redirect_uri": _loopback(session.get("redirect_uri")),
    })


def access(creds):
    """Rotate in place. The owner must persist refreshed credentials even on a tool error."""
    _require(creds.get("provider") == _PROVIDER)
    if creds.get("expires_at", 0) < time.time() + 45:
        creds.update(_exchange(creds, {
            "grant_type": "refresh_token",
            "refresh_token": _valid_token(creds.get("refresh_token")),
        }))
    return _valid_token(creds.get("access_token"))
