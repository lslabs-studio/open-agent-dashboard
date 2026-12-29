"""The few built-in sources that need more than a data file."""

import json
import os
import re
import ssl
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree

from . import Oops, net, recipes, sheets


def youtube(params, today, before):
    """The public feed lists the newest 15 videos with their view counts. No key needed."""
    who = params["channel"].strip()
    hosts = recipes.get("youtube")["hosts"]
    match = re.search(r"(UC[\w-]{22})", who)
    if match:
        channel = match[1]
    else:
        handle = re.sub(r"^(?:https?://)?(?:www\.|m\.)?youtube\.com/", "", who).split("?")[0].strip("/")
        path = handle if handle.startswith(("@", "c/", "user/")) else "@" + handle
        page = net.fetch("https://www.youtube.com/" + quote(path, safe="@/"), hosts=hosts, follow=True,
                         headers={"Cookie": "SOCS=CAI", "Accept-Language": "en"}).decode("utf-8", "replace")
        found = re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"|/channel/(UC[\w-]{22})', page)
        if not found:
            raise Oops(f"YouTube has no channel at {path}. Ask for the link of their channel page.")
        channel = found[1] or found[2]
    feed = net.fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel}", hosts=hosts)
    if b"<!DOCTYPE" in feed or b"<!ENTITY" in feed:
        raise Oops("YouTube sent an unexpected answer. Try again later.")
    atom, media = "{http://www.w3.org/2005/Atom}", "{http://search.yahoo.com/mrss/}"
    root = ElementTree.fromstring(feed)
    videos = {}
    for entry in root.iter(atom + "entry"):
        count = entry.find(f".//{media}statistics")
        if count is not None:
            videos[entry.findtext(atom + "id")] = (entry.findtext(atom + "title"), int(count.get("views", 0)))
    if not videos:
        raise Oops("This channel has no public videos yet.")
    now = {key: views for key, (_, views) in videos.items()}
    # A full day runs from the first reading of one day to the first reading of the next. Only videos present both
    # times count, so publishing one never looks like a jump, and a skipped day stays missing.
    old = (before or {}).get("videos") or {}
    base, gained = old.get("base"), dict(old.get("gained") or {})
    yesterday = (today - timedelta(days=1)).isoformat()
    if base and base["day"] == yesterday:
        gained[yesterday] = sum(max(0, now[k] - v) for k, v in base["views"].items() if k in now)
    if not base or base["day"] != today.isoformat():
        base = {"day": today.isoformat(), "views": now}
    return {"days": {"new_views": gained, "recent_views": {today.isoformat(): sum(now.values())}},
            "lists": [{"title": "Newest videos by views", "unit": "", "items":
                       sorted(((t, v) for t, v in videos.values()), key=lambda p: -p[1])[:10]}],
            "unit": {}, "notes": [], "called": root.findtext(atom + "title"), "memory": {"videos": {"base": base, "gained": gained}}}


def website(params, today, before):
    url = params["url"] if "://" in params["url"] else "https://" + params["url"]
    host = net.allowed(url)
    began = time.perf_counter()
    page = net.fetch(url, follow=True, pauses=(2,), headers={"Accept": "text/html"})
    took = round((time.perf_counter() - began) * 1000)
    days, notes = {"load_ms": {today.isoformat(): took}}, []
    try:
        with net.public_tls(host, 10, ssl.create_default_context()) as secure:
            ends = datetime.fromtimestamp(ssl.cert_time_to_seconds(secure.getpeercert()["notAfter"]), timezone.utc)
        days["cert_days"] = {today.isoformat(): (ends - datetime.now(timezone.utc)).days}
    except (OSError, KeyError, ValueError):
        notes.append("The certificate expiry date was unavailable at this check.")
    title = re.search(r"<title[^>]*>\s*([^<]{1,120}?)\s*<", page.decode("utf-8", "replace") if isinstance(page, bytes) else str(page), re.IGNORECASE)
    notes.append(f"The site is up: it answered at the last check{f' with a page called {title[1]!r}' if title else ''}.")
    if re.search(r"(?:^|\.)example\.(?:com|net|org)$", host):
        notes.append("This is an address reserved for examples, so it is not their website. Ask for the real one.")
    return {"days": days, "lists": [], "unit": {}, "notes": notes, "called": host}


def _recent_logs(folder, pattern, since):
    for file in folder.rglob(pattern) if folder.is_dir() else []:
        try:
            if file.stat().st_mtime >= since:
                yield file
        except OSError:
            continue  # A session can be archived while the directory is being read.


def _log_rows(file, *marks):
    try:
        with open(file, encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if any(m in line for m in marks):
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue  # The writer may still be appending the final record.
                    if isinstance(row, dict):
                        yield row
    except OSError:
        return


def ai_usage(params, today, before):
    """Count your own Claude Code and Codex activity from the logs already on this computer.

    Only dates, model names and token counts are kept. Conversation text is never stored or shown.
    """
    start = today - timedelta(days=60)
    since = datetime(start.year, start.month, start.day).timestamp()
    prompts, tokens, sessions, models, seen = {}, {}, {}, {}, set()

    def local(text):
        stamp = datetime.fromisoformat(re.sub(r"(\.\d+)?Z$", "+00:00", text)).astimezone().date()
        return stamp.isoformat() if start <= stamp <= today else None

    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    for file in _recent_logs(claude, "*.jsonl", since):
        for row in _log_rows(file, '"user"', '"usage"'):
            day = local(row.get("timestamp") or "2000-01-01T00:00:00Z")
            message = row.get("message")
            if not day or not isinstance(message, dict):
                continue
            if row.get("type") == "user":
                content = message.get("content")
                typed = isinstance(content, str) or any(isinstance(c, dict) and c.get("type") == "text" for c in content or [])
                if typed and not row.get("isSidechain") and not row.get("isMeta") and row.get("uuid") not in seen:
                    seen.add(row.get("uuid"))
                    prompts[day] = prompts.get(day, 0) + 1
                    sessions.setdefault(day, set()).add(row.get("sessionId"))
            elif isinstance(message.get("usage"), dict) and message.get("id") not in seen:
                seen.add(message.get("id"))
                amount = message["usage"].get("output_tokens") or 0
                tokens[day] = tokens.get(day, 0) + amount
                model = str(message.get("model", ""))
                if model and not model.startswith("<"):
                    models[model] = models.get(model, 0) + amount
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    packed = sum(1 for _ in _recent_logs(codex, "rollout-*.jsonl.zst", since))
    for file in [*_recent_logs(codex / "sessions", "rollout-*.jsonl", since), *_recent_logs(codex / "archived_sessions", "rollout-*.jsonl", since)]:
        for row in _log_rows(file, '"token_count"', '"user_message"'):
            payload, day = row.get("payload") or {}, local(row.get("timestamp") or "2000-01-01T00:00:00Z")
            if not day:
                continue
            if payload.get("type") == "user_message":
                prompts[day] = prompts.get(day, 0) + 1
                sessions.setdefault(day, set()).add(file.name)
            elif payload.get("type") == "token_count":
                amount = net.pick(payload, "info.last_token_usage.output_tokens") or 0
                tokens[day] = tokens.get(day, 0) + amount
                models["Codex"] = models.get("Codex", 0) + amount
    if not prompts and not tokens:
        raise Oops("No Claude Code or Codex activity from the last 60 days is stored on this computer.")
    first = min([*prompts, *tokens])
    every = [(today - timedelta(days=i)).isoformat() for i in range(61) if (today - timedelta(days=i)).isoformat() >= first]
    return {"days": {"prompts": {d: prompts.get(d, 0) for d in every}, "tokens": {d: tokens.get(d, 0) for d in every},
                     "sessions": {d: len(sessions.get(d, ())) for d in every}},
            "lists": [{"title": "Output by model", "unit": "", "items": sorted(models.items(), key=lambda p: -p[1])[:8]}],
            "unit": {}, "notes": [f"{packed} compressed Codex sessions could not be counted."] if packed else []}


def spreadsheet(params, today, before):
    return sheets.read(params, today)


ALL = {"youtube": youtube, "website": website, "ai-usage": ai_usage, "csv": spreadsheet}
