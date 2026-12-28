"""Find this computer's IANA time zone without another dependency."""

import os
import sys
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Windows uses its own names. These cover most users. Others keep the right offset.
_WINDOWS = {
    "Taipei Standard Time": "Asia/Taipei",
    "China Standard Time": "Asia/Shanghai",
    "Singapore Standard Time": "Asia/Singapore",
    "W. Australia Standard Time": "Australia/Perth",
    "Tokyo Standard Time": "Asia/Tokyo",
    "Korea Standard Time": "Asia/Seoul",
    "SE Asia Standard Time": "Asia/Bangkok",
    "India Standard Time": "Asia/Kolkata",
    "Pakistan Standard Time": "Asia/Karachi",
    "Bangladesh Standard Time": "Asia/Dhaka",
    "Arabian Standard Time": "Asia/Dubai",
    "Arab Standard Time": "Asia/Riyadh",
    "Israel Standard Time": "Asia/Jerusalem",
    "Turkey Standard Time": "Europe/Istanbul",
    "Russian Standard Time": "Europe/Moscow",
    "GMT Standard Time": "Europe/London",
    "Greenwich Standard Time": "Atlantic/Reykjavik",
    "W. Europe Standard Time": "Europe/Berlin",
    "Romance Standard Time": "Europe/Paris",
    "Central Europe Standard Time": "Europe/Budapest",
    "Central European Standard Time": "Europe/Warsaw",
    "GTB Standard Time": "Europe/Bucharest",
    "FLE Standard Time": "Europe/Kyiv",
    "South Africa Standard Time": "Africa/Johannesburg",
    "Egypt Standard Time": "Africa/Cairo",
    "W. Central Africa Standard Time": "Africa/Lagos",
    "E. Africa Standard Time": "Africa/Nairobi",
    "E. South America Standard Time": "America/Sao_Paulo",
    "Argentina Standard Time": "America/Argentina/Buenos_Aires",
    "SA Pacific Standard Time": "America/Bogota",
    "Pacific SA Standard Time": "America/Santiago",
    "Central Standard Time (Mexico)": "America/Mexico_City",
    "Atlantic Standard Time": "America/Halifax",
    "Eastern Standard Time": "America/New_York",
    "Central Standard Time": "America/Chicago",
    "Mountain Standard Time": "America/Denver",
    "US Mountain Standard Time": "America/Phoenix",
    "Pacific Standard Time": "America/Los_Angeles",
    "Alaskan Standard Time": "America/Anchorage",
    "Hawaiian Standard Time": "Pacific/Honolulu",
    "AUS Eastern Standard Time": "Australia/Sydney",
    "E. Australia Standard Time": "Australia/Brisbane",
    "Cen. Australia Standard Time": "Australia/Adelaide",
    "New Zealand Standard Time": "Pacific/Auckland",
    "UTC": "UTC",
}


def valid(name):
    try:
        return bool(name) and len(name) <= 64 and bool(ZoneInfo(name))
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return False


def _windows():
    import winreg

    path = r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
        return _WINDOWS.get(winreg.QueryValueEx(key, "TimeZoneKeyName")[0].split("\0")[0])


def _linked():
    for file in ("/etc/localtime", "/var/db/timezone/localtime"):
        place = os.path.realpath(file)
        if "zoneinfo/" in place:
            return place.split("zoneinfo/")[-1].removeprefix("posix/")
    note = Path("/etc/timezone")
    return note.read_text(encoding="utf-8").strip() if note.is_file() else None


def _offset():
    hours = -(time.timezone if not time.localtime().tm_isdst else time.altzone) / 3600
    return f"Etc/GMT{-int(hours):+d}" if hours == int(hours) and hours else "UTC"


@lru_cache(maxsize=1)
def local():
    """The zone "every day at 08:00" should mean when the owner did not name one."""
    named = os.environ.get("TZ", "").lstrip(":")
    if valid(named):
        return named
    try:
        found = _windows() if sys.platform == "win32" else _linked()
    except (OSError, ValueError):
        found = None
    return found if valid(found) else _offset()


def describe(zone):
    """Offset for people who do not read IANA names, for example UTC+08:00."""
    text = datetime.now(ZoneInfo(zone)).strftime("%z")
    return f"UTC{text[:3]}:{text[3:5]}"
