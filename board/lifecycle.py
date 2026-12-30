"""Run a per-user local service independently of browser and MCP sessions."""

import http.client
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__, i18n, keys

ROOT = Path(__file__).resolve().parents[1]


def env(name, default=None):
    return os.environ.get("OPEN_AGENT_DASHBOARD_" + name, os.environ.get("RELAY_" + name, default))


def home():
    configured = env("HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    current = Path.home() / ".open-agent-dashboard"
    previous = Path.home() / ".lslabs-relay"
    if not current.exists() and previous.is_dir():
        return previous.resolve()
    return current.resolve()


def port():
    number = int(env("PORT", "8765"))
    if not 1 <= number <= 65535:
        raise ValueError("OPEN_AGENT_DASHBOARD_PORT 無效。")
    return number


def settings():
    folder = home()
    manual = folder / "settings.env"
    rows = manual.read_text(encoding="utf-8-sig").splitlines() if manual.is_file() else []
    rows.extend(keys.private_file(folder, "google.env").splitlines())
    for row in rows:
        key, sep, val = row.strip().partition("=")
        if sep and key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GITHUB_TOKEN"):
            os.environ.setdefault(key, val.strip())


def save_google(folder, client_id, client_secret):
    """Keep UI settings out of the owner's manually maintained settings.env."""
    values = {"GOOGLE_CLIENT_ID": client_id, "GOOGLE_CLIENT_SECRET": client_secret}
    content = "\n".join(key + "=" + value for key, value in values.items())
    if keys.private_file(folder, "google.env", lambda: content) != content:
        raise RuntimeError("A Google client is already configured.")
    os.environ.update(values)


def admin_token():
    return env("TOKEN", "").strip() or keys.private_file(home(), "admin.token")


def api(path, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", port(), timeout=1 if path == "/health" else 15)
    try:
        if path == "/health" and os.name == "nt":
            _windows_connect(conn)
        headers = {"Content-Type": "application/json", "Accept-Language": i18n.system()}
        if path != "/health":
            token = admin_token()
            headers["Authorization"] = "Bearer " + token
        conn.request(
            "GET" if payload is None else "POST",
            path,
            None if payload is None else json.dumps(payload, allow_nan=False),
            headers,
        )
        resp = conn.getresponse()
        data = json.loads(resp.read())
        if resp.status != 200:
            raise RuntimeError(data.get("error", "OpenAgent Dashboard API unavailable"))
        return data
    finally:
        conn.close()


def _windows_connect(conn):
    # On Windows a closed loopback port can take two seconds to refuse.
    # An open connection with a slow HTTP response is a different case.
    conn.timeout = 0.25
    try:
        conn.connect()
    except TimeoutError as exc:
        raise ConnectionRefusedError("本機服務尚未接受連線。") from exc
    conn.sock.settimeout(1)


class NotAnswering(RuntimeError):
    """The port accepts nothing yet, or its service is stuck."""


def healthy():
    try:
        result = api("/health")
    except (ConnectionRefusedError, ConnectionResetError, ConnectionAbortedError):
        return False
    except TimeoutError as exc:
        raise NotAnswering("本機服務回應逾時，請檢查連接埠或服務狀態。") from exc
    if result == {"service": "lslabs-relay", "protocol": 1}:
        raise RuntimeError("舊版仍在執行，請先從原版本停止服務。")
    if result != {"service": "open-agent-dashboard", "protocol": 1}:
        raise RuntimeError("連接埠已被占用，請設定 OPEN_AGENT_DASHBOARD_PORT。")
    return True


def _check_version():
    if api("/api/catalog").get("version") != __version__:
        raise RuntimeError("本機有其他版本的 OpenAgent Dashboard 正在執行。請先由原版本停止服務。")


def ensure_running():
    if healthy():
        return _check_version()
    # Resolve both paths before leaving the caller's working directory. On
    # Windows a detached interpreter would otherwise keep that directory open.
    profile = home()
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    service_env = dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=str(profile),
                       OPEN_AGENT_DASHBOARD_KEY_HOME=str(keys.directory(profile)))
    flags = (
        {"start_new_session": True}
        if os.name != "nt"
        # A detached venv python has no console to share, so Windows opens a new window for its child.
        else {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    )
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "open_agent_dashboard.py"), "serve"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        cwd=ROOT,
        env=service_env,
        **flags,
    )
    threading.Thread(target=proc.wait, daemon=True).start()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        time.sleep(0.05)
        try:
            if healthy():
                return _check_version()
        except NotAnswering:
            pass  # Still starting. The deadline decides when to give up.
        if proc.poll() is not None:
            break
    raise RuntimeError("啟動失敗，請檢查 OpenAgent Dashboard 資料目錄的 service.log。")


def serve():
    if os.name != "nt":
        os.umask(0o077)
    home().mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        _run_service()
    except Exception as exc:
        record(exc)
        raise


def record(exc, folder=None):
    """Note where an unexpected error happened, for a bug report."""
    # Never inherit a permanent log handle in the Windows venv launcher.
    # Exception messages can include credentials; record only code locations.
    frames = traceback.extract_tb(exc.__traceback__)[-12:]
    trace = " > ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames)
    with ((folder or home()) / "service.log").open("a", encoding="utf-8") as log:
        log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {type(exc).__name__} {trace}\n")


def _run_service():
    from .core import Relay
    from .httpd import create_server, work

    settings()
    engine = Relay(home(), port())
    server = create_server(engine, port())
    stop = threading.Event()
    runner = threading.Thread(target=work, args=(engine, stop), daemon=True)
    runner.start()
    try:
        server.serve_forever(poll_interval=0.12)
    except KeyboardInterrupt:
        return
    finally:
        stop.set()
        engine.wake.set()
        server.server_close()
        runner.join(timeout=3)
