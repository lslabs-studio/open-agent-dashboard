"""Google sign-in for Search Console and Analytics, without a browser app of our own.

Accepts a service account key, or the credential file that `gcloud auth application-default login` writes.
"""

import base64
import json
import time
from urllib.parse import urlencode

from . import Oops, net

_TOKEN = "https://oauth2.googleapis.com/token"


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def sign(pem, message):
    """Use the optional signing library only for Google service accounts."""
    try:
        from cryptography.exceptions import UnsupportedAlgorithm
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
    except ImportError:
        raise Oops('Google service accounts need the optional cryptography package. In this Python environment run '
                   'python -m pip install "cryptography>=44" or use a CSV export instead.') from None
    try:
        key = serialization.load_pem_private_key(pem.encode("ascii"), password=None)
        if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 2048:
            raise ValueError("unsupported signing key")
        return key.sign(message, padding.PKCS1v15(), hashes.SHA256())
    except (ValueError, TypeError, AttributeError, UnsupportedAlgorithm):
        raise Oops("Google service accounts require a valid RSA private key from the downloaded JSON file.") from None


def understand(text):
    """Keep only the fields needed, and say who the person must invite."""
    fields = {"service_account": ("type", "client_email", "private_key", "private_key_id"),
              "authorized_user": ("type", "client_id", "client_secret", "refresh_token")}
    try:
        data = json.loads(text)
        keep = {k: data[k] for k in fields[data["type"]]}
        if keep["type"] == "authorized_user" and data.get("quota_project_id"):
            keep["quota_project_id"] = data["quota_project_id"]
    except (ValueError, KeyError, TypeError, RecursionError):
        raise Oops("That is not a Google key file. Use the downloaded JSON or application-default credentials file.") from None
    if not all(isinstance(v, str) and v.strip() for v in keep.values()):
        raise Oops("Required fields are missing from the Google key file.")
    if keep["type"] == "service_account":
        sign(keep["private_key"], b"check")
    return keep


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
    if not isinstance(answer, dict) or not isinstance(answer.get("access_token"), str) or not answer["access_token"]:
        raise Oops("Google returned no access token. Check the sign-in and try again.")
    return answer["access_token"]
