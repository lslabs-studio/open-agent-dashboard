"""Per-profile local server keys. A data-only backup must not rotate a missing key."""

import base64
import os
import re
import secrets
import threading
from pathlib import Path

_LOCK = threading.Lock()


def _directory(home):
    configured = os.environ.get("OPEN_AGENT_DASHBOARD_KEY_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    if home in {Path.home() / ".open-agent-dashboard", Path.home() / ".lslabs-relay"}:
        return Path.home() / ".open-agent-dashboard-keys"
    # An explicit custom profile (including portable and test profiles) stays
    # self-contained unless its owner also chooses a separate key directory.
    return home / "private"


def _encode(text):
    raw = text.encode("utf-8")
    if os.name != "nt":
        return raw
    from pywintypes import error
    from win32crypt import CryptProtectData

    try:
        protected = CryptProtectData(raw, "OpenAgent Dashboard", None, None, None, 1)
    except error as exc:
        raise RuntimeError("Windows could not protect this key.") from exc
    return b"dpapi:" + base64.b64encode(protected)


def _decode(raw):
    if raw.startswith(b"dpapi:"):
        if os.name != "nt":
            raise RuntimeError("This key requires the original Windows account.")
        from pywintypes import error
        from win32crypt import CryptUnprotectData

        try:
            raw = CryptUnprotectData(base64.b64decode(raw[6:], validate=True), None, None, None, 1)[1]
        except error as exc:
            raise RuntimeError("Windows could not recover this key with the current account.") from exc
    elif os.name == "nt":
        raise RuntimeError("Expected a key protected by Windows.")
    if not raw.strip():
        raise RuntimeError("Empty key file.")
    return raw.decode("utf-8")


def _check_private(path):
    if path.is_symlink():
        raise RuntimeError("Choose a local key store without symbolic links.")
    if os.name != "nt" and path.stat().st_mode & 0o077:
        raise RuntimeError("Use mode 0700 for the key directory and 0600 for keys.")


def _create(directory, ref, value):
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    _check_private(directory)
    packed = _encode(value)
    identifier = secrets.token_hex(16)
    target = directory / identifier
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(packed)
    try:
        # Publish a reference only once the complete key has been saved.
        with ref.open("x", encoding="ascii") as out:
            out.write(identifier)
    except FileExistsError:
        target.unlink()  # Another first launch already created the key.
    except OSError:
        target.unlink()
        raise


def private_file(home, name, make=None):
    """Read an existing value or provision it once. Never send it to logs."""
    ref = home / f"{name}.ref"
    with _LOCK:
        if not ref.exists():
            old = home / name
            if name in ("vault.key", "admin.token") and old.is_file():
                # Older installations have no reference. An upgrade must not
                # overwrite their keys or make their previous version unusable.
                value = old.read_text(encoding="utf-8").strip()
                if not value:
                    raise RuntimeError("Empty legacy key file.")
                return value
            if make is None:
                return ""
            _create(_directory(home), ref, make())
        identifier = ref.read_text(encoding="ascii")
        if not re.fullmatch("[0-9a-f]{32}", identifier):
            raise RuntimeError("Invalid local key reference.")
        try:
            source = _directory(home) / identifier
            _check_private(source.parent)
            _check_private(source)
            return _decode(source.read_bytes())
        except (OSError, ValueError) as exc:
            raise RuntimeError("Restore the original key directory for this dashboard.") from exc
