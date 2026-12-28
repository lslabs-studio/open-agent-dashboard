"""Google sign-in for Search Console and Analytics, without a browser app of our own.

Accepts a service account key, or the credential file that `gcloud auth application-default login` writes.
"""

import base64
import hashlib
import json
import time
from urllib.parse import urlencode

from . import Oops, net

_TOKEN = "https://oauth2.googleapis.com/token"
_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")  # SHA-256, from RFC 8017


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def _der(data, at=0):
    """Read one DER element: (tag, content, position after it)."""
    tag, size, at = data[at], data[at + 1], at + 2
    if size & 0x80:
        count = size & 0x7F
        size, at = int.from_bytes(data[at:at + count], "big"), at + count
    return tag, data[at:at + size], at + size


def _numbers(data):
    found, at = [], 0
    while at < len(data):
        tag, content, at = _der(data, at)
        found.append((tag, content))
    return found


def sign(pem, message):
    """RS256. Python's standard library has no RSA, and this needs only one modular power."""
    raw = base64.b64decode("".join(line for line in pem.strip().splitlines() if "-----" not in line))
    inner = _numbers(_der(raw)[1])
    body = next(content for tag, content in inner if tag == 4) if inner[1][0] == 0x30 else raw
    parts = [int.from_bytes(content, "big") for tag, content in _numbers(_der(body)[1]) if tag == 2]
    modulus, secret = parts[1], parts[3]
    size = (modulus.bit_length() + 7) // 8
    digest = _PREFIX + hashlib.sha256(message).digest()
    block = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
    return pow(int.from_bytes(block, "big"), secret, modulus).to_bytes(size, "big")


def understand(text):
    """Keep only the fields needed, and say who the person must invite."""
    try:
        data = json.loads(text)
        kind = data.get("type")
        if kind == "service_account":
            keep = {k: data[k] for k in ("type", "client_email", "private_key", "private_key_id")}
            sign(keep["private_key"], b"check")
            return keep
        if kind == "authorized_user":
            keep = {k: data[k] for k in ("type", "client_id", "client_secret", "refresh_token")}
            return {**keep, **({"quota_project_id": data["quota_project_id"]} if data.get("quota_project_id") else {})}
    except (ValueError, KeyError, IndexError, AttributeError, StopIteration, OverflowError):
        pass
    raise Oops("That is not a Google key file. It should be the .json file Google downloaded when the key was created.")


def token(record, scope):
    if record["type"] == "service_account":
        now = int(time.time())
        head = _b64(json.dumps({"alg": "RS256", "typ": "JWT", "kid": record["private_key_id"]}).encode())
        claim = _b64(json.dumps({"iss": record["client_email"], "scope": scope, "aud": _TOKEN,
                                 "iat": now - 30, "exp": now + 1800}).encode())
        signed = head + b"." + claim
        form = {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": (signed + b"." + _b64(sign(record["private_key"], signed))).decode()}
    else:
        form = {"grant_type": "refresh_token", **{k: record[k] for k in ("client_id", "client_secret", "refresh_token")}}
    try:
        answer = net.as_json(net.fetch(_TOKEN, body=urlencode(form).encode(), hosts=["oauth2.googleapis.com"], private=True,
                                       headers={"Content-Type": "application/x-www-form-urlencoded"}))
    except net.Refused as error:
        if error.code in (400, 401):
            raise Oops("Google no longer accepts this key. It may be deleted or expired, or this computer's clock is wrong.") from None
        raise
    return answer["access_token"]
