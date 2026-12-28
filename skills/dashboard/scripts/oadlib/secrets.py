"""Keys go from the clipboard (or a file) into the system's own protected storage.

Nothing here prints a key. The agent only learns whether it worked and the last four characters.
A stored key remembers which web addresses it may be sent to, so a changed or shared source
file can never carry it anywhere else.
"""

import base64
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
        return _run(_paste_command()).stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.SubprocessError):
        raise Oops("The clipboard could not be read. Save the key to a file and use --file instead.") from None


def clear_clipboard():
    try:
        if os.name == "nt":
            _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Set-Clipboard -Value ' '"])
        elif sys.platform == "darwin":
            _run(["pbcopy"], b"")
        elif shutil.which("wl-copy"):
            _run(["wl-copy", "--clear"])
        elif shutil.which("xclip"):
            _run(["xclip", "-selection", "clipboard"], b"")
    except (OSError, subprocess.SubprocessError):
        pass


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
    # Separate OAD_HOME folders (tests, a second profile) must not share a keychain entry.
    return f"{name}@{store.home()}"


def save(name, record):
    raw = json.dumps(record).encode()
    if os.name == "nt":
        store.private(store.home() / "keys")
        store.write(_file(name), base64.b64encode(_dpapi(raw, True)).decode())
        return "encrypted by Windows for your login only"
    text, tool = base64.b64encode(raw).decode(), _keyring()
    if tool == "security":
        # Commands on standard input, so the key never shows up in the process list.
        line = f'add-generic-password -U -s {SERVICE} -a "{_account(name)}" -w {text}\n'
        if _run(["security", "-i"], line.encode()).returncode == 0 and read(name) == record:
            return "in your macOS Keychain"
    elif tool:
        command = ["secret-tool", "store", "--label", f"OpenAgent Dashboard {name}", "service", SERVICE,
                   "account", _account(name)]
        if _run(command, text.encode()).returncode == 0:
            return "in your system keyring"
    store.private(store.home() / "keys")
    path = _file(name)
    descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write(text)
    path.chmod(0o600)
    return "in a file only your user account can read"


def read(name):
    path = _file(name)
    if path.exists():
        raw = base64.b64decode(path.read_text())
        return json.loads(_dpapi(raw, False) if os.name == "nt" else raw)
    tool = _keyring()
    if tool == "security":
        found = _run(["security", "find-generic-password", "-s", SERVICE, "-a", _account(name), "-w"])
    elif tool:
        found = _run(["secret-tool", "lookup", "service", SERVICE, "account", _account(name)])
    else:
        return None
    text = found.stdout.decode().strip()
    return json.loads(base64.b64decode(text)) if found.returncode == 0 and text else None


def forget(name):
    known = read(name) is not None
    if _file(name).exists():
        _file(name).unlink()
    tool = _keyring()
    if tool == "security":
        _run(["security", "delete-generic-password", "-s", SERVICE, "-a", _account(name)])
    elif tool:
        _run(["secret-tool", "clear", "service", SERVICE, "account", _account(name)])
    return known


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
