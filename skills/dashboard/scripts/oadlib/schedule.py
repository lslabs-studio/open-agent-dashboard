"""Ask the operating system to refresh once a day (or hourly). No service stays running."""

import os
import plistlib
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from . import Oops, store

NAME = "OpenAgent Dashboard refresh"
LABEL = "tw.lslabs.open-agent-dashboard"
_MARK = "# open-agent-dashboard refresh"


def _name():
    # A separate OAD_HOME (a test, a second profile) gets its own job.
    return NAME if not os.environ.get("OAD_HOME") else NAME + " " + re.sub(r"\W+", "-", os.environ["OAD_HOME"])[-40:].strip("-")


def _run(command, data=None):
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        return subprocess.run(command, input=data, capture_output=True, timeout=30, check=False, **flags)
    except (OSError, subprocess.SubprocessError) as error:
        raise Oops(f"{command[0]} is not available here, so this computer cannot schedule the refresh.") from error


def _program():
    """A private copy, so moving or updating the skill never breaks the daily refresh."""
    target = store.home() / "app"
    if target.resolve() != store.SKILL.resolve():
        fresh = store.home() / "app-new"
        shutil.rmtree(fresh, ignore_errors=True)
        shutil.copytree(store.SKILL, fresh, ignore=shutil.ignore_patterns("__pycache__", "evals"))
        shutil.rmtree(target, ignore_errors=True)
        fresh.rename(target)
    # Stay in the same environment as the interactive run, including any Google signer.
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")
    return str(quiet if quiet.exists() else python), str(target / "scripts" / "oad.py")


def renew():
    """Sources and fixes added since then should reach the daily refresh too."""
    if (store.home() / "app").is_dir():
        _program()


def _environment():
    return {k: os.environ[k] for k in ("OAD_HOME", "OAD_PAGES", "OAD_KEYS") if os.environ.get(k)}


def _windows(at, hourly):
    python, script = _program()
    extra = "".join(f' --{k[4:].lower()}-folder "{v}"' for k, v in _environment().items() if k != "OAD_KEYS")
    repeat = "<Repetition><Interval>PT1H</Interval><Duration>P1D</Duration></Repetition>" if hourly else ""
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
<RegistrationInfo><Description>Updates your dashboards. Remove it with: oad.py schedule --off</Description></RegistrationInfo>
<Triggers><CalendarTrigger>{repeat}<StartBoundary>{datetime.now():%Y-%m-%d}T{at}:00</StartBoundary><Enabled>true</Enabled><ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger></Triggers>
<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable><ExecutionTimeLimit>PT15M</ExecutionTimeLimit></Settings>
<Actions><Exec><Command>{escape(python)}</Command><Arguments>{escape(f'"{script}"{extra} refresh --quiet')}</Arguments></Exec></Actions>
</Task>"""
    file = store.home() / "task.xml"
    file.write_text(xml, encoding="utf-16")
    try:
        if _run(["schtasks", "/create", "/f", "/tn", _name(), "/xml", str(file)]).returncode:
            raise Oops("Windows Task Scheduler refused the job. Company computers often block this. "
                       "Refresh by asking the agent, or use the agent's own scheduled tasks.")
    finally:
        file.unlink()


def _mac_file():
    suffix = "" if _name() == NAME else "." + re.sub(r"\W+", "-", _name()[len(NAME):]).strip("-").lower()
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}{suffix}.plist"


def _mac(at, hourly):
    python, script = _program()
    hour, minute = map(int, at.split(":"))
    file = _mac_file()
    file.parent.mkdir(parents=True, exist_ok=True)
    when = {"Minute": minute} if hourly else {"Hour": hour, "Minute": minute}
    file.write_bytes(plistlib.dumps({"Label": file.stem, "ProgramArguments": [python, script, "refresh", "--quiet"],
                                     "StartCalendarInterval": when, "EnvironmentVariables": _environment()}))
    _run(["launchctl", "unload", str(file)])
    if _run(["launchctl", "load", "-w", str(file)]).returncode:
        file.unlink()
        raise Oops("macOS refused the daily job. Refresh by asking the agent instead.")


def _cron_lines():
    found = _run(["crontab", "-l"])
    lines = found.stdout.decode().splitlines() if found.returncode == 0 else []
    return [line for line in lines if not line.endswith(f"{_MARK} {_name()}")]


def _linux(at, hourly):
    from shlex import quote
    python, script = _program()
    hour, minute = map(int, at.split(":"))
    setting = "".join(f"{k}={quote(v)} " for k, v in _environment().items())
    command = f"{setting}{quote(python)} {quote(script)} refresh --quiet".replace("%", r"\%")
    line = f"{minute} {'*' if hourly else hour} * * * {command} {_MARK} {_name()}"
    if _run(["crontab", "-"], ("\n".join([*_cron_lines(), line]) + "\n").encode()).returncode:
        raise Oops("cron refused the daily job. Refresh by asking the agent instead.")


def _system():
    return "windows" if os.name == "nt" else "mac" if sys.platform == "darwin" else "linux"


def turn_on(at, hourly=False):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at):
        raise Oops("Give the time as HH:MM, for example 08:00.")
    store.private(store.home())
    {"windows": _windows, "mac": _mac, "linux": _linux}[_system()](at, hourly)


def turn_off():
    system = _system()
    if system == "windows":
        return _run(["schtasks", "/delete", "/f", "/tn", _name()]).returncode == 0
    if system == "mac":
        file = _mac_file()
        known = file.exists()
        if known:
            _run(["launchctl", "unload", "-w", str(file)])
            file.unlink()
        return known
    kept, before = _cron_lines(), _run(["crontab", "-l"]).stdout.decode().splitlines()
    if len(kept) == len(before):
        return False
    _run(["crontab", "-"], ("\n".join(kept) + "\n").encode())
    return True


def is_on():
    try:
        system = _system()
        if system == "windows":
            return _run(["schtasks", "/query", "/tn", _name()]).returncode == 0
        if system == "mac":
            return _mac_file().exists()
        return len(_cron_lines()) != len(_run(["crontab", "-l"]).stdout.decode().splitlines())
    except Oops:
        return False


def notify(title, text):
    """A normal system notification. Best effort: the page shows the same thing."""
    title, text = (re.sub(r"[\x00-\x1f]", " ", s)[:200] for s in (title, text))
    try:
        if _system() == "windows":
            script = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;$n=New-Object Windows.Forms.NotifyIcon;"
                      "$n.Icon=[Drawing.SystemIcons]::Information;$n.Visible=$true;"
                      "$n.ShowBalloonTip(15000,$env:OAD_TITLE,$env:OAD_TEXT,'Info');Start-Sleep 12;$n.Dispose()")
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=40,
                           capture_output=True, check=False, creationflags=0x08000000, env={**os.environ, "OAD_TITLE": title, "OAD_TEXT": text})
        elif _system() == "mac":
            _run(["osascript", "-e", "on run a", "-e", "display notification (item 2 of a) with title (item 1 of a)",
                  "-e", "end run", title, text])
        elif shutil.which("notify-send"):
            _run(["notify-send", title, text])
    except (OSError, subprocess.SubprocessError, Oops):
        pass
