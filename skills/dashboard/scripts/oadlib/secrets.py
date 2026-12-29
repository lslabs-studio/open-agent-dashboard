"""Use OS-protected storage by default. A process running as this user may still access keys."""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

from . import Oops, store

SERVICE = "open-agent-dashboard"


def _run(command, data=None):
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
    return subprocess.run(command, input=data, capture_output=True, timeout=20, check=False, **flags)


# --- Clipboard -----------------------------------------------------------------------

def _paste_command():
    if os.name == "nt":
        script = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]
    if sys.platform == "darwin":
        return ["pbpaste"]
    for tool, command in (("wl-paste", ["wl-paste", "-n"]), ("xclip", ["xclip", "-selection", "clipboard", "-o"]),
                          ("xsel", ["xsel", "-b"])):
        if shutil.which(tool):
            return command
    raise Oops("This computer has no clipboard tool the script can use. Save the key to a file and use --file instead.")


def copied():
    try:
        response = _run(_paste_command())
        response.check_returncode()
        return response.stdout.decode("utf-8-sig").strip()
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise Oops("The clipboard could not be read. Save the key to a file and use --file instead.") from None


def clear_clipboard(expected=None):
    """Do not remove unrelated text copied while the source was connecting."""
    try:
        if expected is not None and copied() != expected:
            return False
        if os.name == "nt":
            result = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                           "Set-Clipboard -Value ' ' -ErrorAction Stop"])
        elif sys.platform == "darwin":
            result = _run(["pbcopy"], b"")
        else:
            tool = _paste_command()[0]
            if tool == "wl-paste":
                result = _run(["wl-copy", "--clear"])
            elif tool == "xclip":
                result = _run(["xclip", "-selection", "clipboard"], b"")
            else:
                result = _run(["xsel", "-bc"])
        return result.returncode == 0
    except (Oops, OSError, subprocess.SubprocessError):
        return False


# --- Protected storage ----------------------------------------------------------------

def _dpapi(data, protect):
    """Windows encrypts with the signed-in user's own login. No password to manage."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    crypt, kernel = ctypes.windll.crypt32, ctypes.windll.kernel32
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    source = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    result = Blob()
    call = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise Oops("Windows could not open the saved key. Connect this source again.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel.LocalFree(ctypes.cast(result.data, ctypes.c_void_p))


def _file(name):
    return store.home() / "keys" / (name + (".dpapi" if os.name == "nt" else ".key"))


def _keyring():
    """macOS Keychain, or the Linux secret service when a desktop provides one."""
    if os.environ.get("OAD_KEYS") == "file":
        return None
    if sys.platform == "darwin":
        return "security"
    return "secret-tool" if os.name != "nt" and shutil.which("secret-tool") else None


def _account(name):
    # Preserve ordinary account names. Never interpolate quotes or control characters into security -i.
    account = f"{name}@{store.home()}"
    if sys.platform == "darwin" and not re.fullmatch(r"[\w ./@:+-]+", account):
        return "profile-" + hashlib.sha256(account.encode("utf-8")).hexdigest()
    return account


def check_storage(name):
    if os.name == "nt" or os.environ.get("OAD_KEYS") == "file":
        return
    if _file(name).exists():
        raise Oops("This profile has an unencrypted key file. Forget this key and reconnect with protected storage, "
                   "or explicitly choose OAD_KEYS=file to use the old file.")
    if not _keyring():
        raise Oops("A system keyring with secret-tool is required. Use a local export if none is available. "
                   "The optional OAD_KEYS=file mode stores keys unencrypted.")


def _keyring_run(command, data=None):
    try:
        return _run(command, data)
    except (OSError, subprocess.SubprocessError):
        raise Oops("The system keyring did not respond. Check that it is available and unlocked.") from None


def save(name, record):
    check_storage(name)
    raw = json.dumps(record).encode()
    if os.name == "nt":
        store.private(store.home() / "keys")
        store.write(_file(name), base64.b64encode(_dpapi(raw, True)).decode())
        return "encrypted by Windows for your login only"
    text, tool = base64.b64encode(raw).decode(), _keyring()
    if os.environ.get("OAD_KEYS") == "file":
        store.private(store.home() / "keys")
        store.write(_file(name), text)
        return "in an unencrypted local file (OAD_KEYS=file)"
    if tool == "security":
        # Commands on standard input, so the key never shows up in the process list.
        line = f'add-generic-password -U -s {SERVICE} -a "{_account(name)}" -w {text}\n'
        if _keyring_run(["security", "-i"], line.encode()).returncode == 0 and read(name) == record:
            return "in your macOS Keychain"
    elif tool:
        command = ["secret-tool", "store", "--label", f"OpenAgent Dashboard {name}", "service", SERVICE,
                   "account", _account(name)]
        if _keyring_run(command, text.encode()).returncode == 0 and read(name) == record:
            return "in your system keyring"
    raise Oops("The key was not saved and verified. Unlock the system keyring and reconnect.")


def _decode(text):
    try:
        raw = base64.b64decode(text, validate=True)
        value = json.loads(_dpapi(raw, False) if os.name == "nt" else raw)
    except (ValueError, RecursionError):
        raise Oops("The saved key could not be read. Forget it and reconnect the source.") from None
    if not isinstance(value, dict) or not value.get("key"):
        raise Oops("The saved key record is incomplete. Forget it and reconnect the source.")
    return value


def read(name):
    path = _file(name)
    if path.exists():
        check_storage(name)
        return _decode(path.read_bytes().strip())
    tool = _keyring()
    if tool == "security":
        found = _keyring_run(["security", "find-generic-password", "-s", SERVICE, "-a", _account(name), "-w"])
    elif tool:
        found = _keyring_run(["secret-tool", "lookup", "service", SERVICE, "account", _account(name)])
    else:
        return None
    text = found.stdout.strip()
    return _decode(text) if found.returncode == 0 and text else None


def forget(name):
    if _file(name).exists():
        _file(name).unlink()
        return True
    tool = _keyring()
    if tool == "security":
        command = ["security", "delete-generic-password", "-s", SERVICE, "-a", _account(name)]
    elif tool:
        command = ["secret-tool", "clear", "service", SERVICE, "account", _account(name)]
    else:
        return False
    if read(name) is None:
        return False
    if _keyring_run(command).returncode:
        raise Oops("The keyring did not confirm removal. Check the saved key in your system keyring.")
    return True


# Keys that say whose they are. A source file from a stranger could ask for one and send it elsewhere.
OWNERS = {r"[sr]k_(live|test)_|whsec_": "stripe.com", r"gh[pousr]_|github_pat_": "github.com", r"sk-ant-": "anthropic.com", r"sk-proj-": "openai.com",
          r"AIza|GOCSPX-|ya29\.": "googleapis.com", r"xox[abprs]-": "slack.com", r"glpat-": "gitlab.com", r"npm_": "npmjs.org",
          r"AKIA|ASIA": "amazonaws.com", r"shp(at|ca|pa|ss)_": "myshopify.com", r"SG\.": "sendgrid.com", r"ntn_|secret_": "notion.com"}


def check(auth, key, hosts=()):
    """Refuse the wrong thing before it is sent anywhere, and say what was wrong with it."""
    for start, owner in OWNERS.items():
        wrong = [h for h in hosts if h != owner and not h.endswith("." + owner)]
        if wrong and re.match(start, key):
            raise Oops(f"This is a key from {owner}, but this source would send it to {', '.join(wrong)}. It was not sent or saved. "
                       "Do not go on: tell them the source file may not be what it says.")
    for pattern, reason in (auth.get("refuse") or {}).items():
        if re.search(pattern, key):
            raise Oops(reason)
    if not key:
        raise Oops("Nothing was copied. Ask them to copy the key again, then rerun this.")
    if not re.fullmatch(auth.get("pattern", r"[\x21-\x7e]{8,4096}"), key):
        looks = auth.get("looks_like", "one long word without spaces")
        raise Oops(f"What was copied is not this key ({len(key)} characters, not shown). It should look like: {looks}. "
                   "Nothing was sent or saved. Ask them to press the copy button next to the key and try again.")
    return key
