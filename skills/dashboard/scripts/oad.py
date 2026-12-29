#!/usr/bin/env python3
"""OpenAgent Dashboard. Commands for an AI agent; the person only ever talks to the agent.

    python oad.py start            what is possible on this computer right now
    python oad.py sources sales    find a source
    python oad.py add "My shop" youtube channel=@mkbhd
"""

import argparse
import json
import os
import platform
import re
import shutil
import sys
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path

MIN_VERSION = (3, 9)
if sys.version_info < MIN_VERSION:
    sys.exit("Python {}.{} or newer is needed. This is ".format(*MIN_VERSION) + platform.python_version())

sys.path.insert(0, str(Path(__file__).resolve().parent))

from oadlib import (
    REPO,
    VERSION,
    Oops,
    demo,
    page,
    recipes,
    say,
    schedule,
    secrets,
    store,
    work,
)

EFFORT = {"none": "no key required", "signed-in": "uses a sign-in already on this computer", "file": "a file or sheet link",
          "key": "one read-only key to copy", "google": "a Google key file, or an existing connector"}
ORDER = list(EFFORT)
# Asked for often, and without an easy key. Say so at once instead of letting anybody hunt for one.
HARD = {
    ("shopify", "etsy", "amazon", "notion", "square"): "Shops and apps like Shopify, Etsy, Square or Notion: look for a connector you already have and use feed, or let them export a file and use csv.",
    ("instagram", "ig", "facebook", "tiktok", "threads", "linkedin", "twitter", "x", "小紅書", "抖音", "臉書"):
        "Instagram, Facebook, TikTok, Threads, X, LinkedIn: API access may require a developer account. Try an authorized connector or export. See references/other-ways.md.",
}


def _input_json(source):
    """Use UTF-8 for files and pipes even when the local console uses a legacy encoding."""
    try:
        if source != "-":
            raw = Path(source).expanduser().read_text(encoding="utf-8-sig")
        elif sys.stdin is None:
            raise Oops("No standard input is available. Give the path to a JSON file.")
        elif hasattr(sys.stdin, "buffer"):
            raw = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            raw = sys.stdin.read().removeprefix("\ufeff")
    except (UnicodeError, OSError):
        raise Oops("Could not read the JSON input. Check the file path and use UTF-8.") from None
    return work.as_text(raw)


def pairs(items):
    result = {}
    for item in items:
        key, mark, value = item.partition("=")
        if not mark:
            raise Oops(f'Write settings as name=value. "{item}" has no =.')
        result[key] = value
    return result


def show(card):
    """One line the agent can repeat in its own words."""
    unit = card["unit"]

    def text(value):
        if value is None:
            return "no number yet"
        shown = f"{value:,}" if isinstance(value, int) else f"{value:.4g}" if abs(value) < 1 else f"{value:,.2f}".rstrip("0").rstrip(".")
        return f"{shown} {unit.replace('currency:', '')}".strip()

    line = f"  {card['source']} / {card['name']} [{card['id']}]: {text(card['value'])}"
    what = {"sum": f"total of {card['days']} days", "perday": "average per recorded day", "avg": f"average of {card['days']} days",
            "level": "latest", "entry": f"newest entry, {card['end']}", "today": "today so far"}[card["basis"]]
    if card["value"] is not None:
        line += f" ({what}, to {card['end']})"
    if card["change"] is not None:
        line += f", {card['change']:+}% against {text(card['previous'])} the period before"
    elif card["why"]:
        line += {"new": ", too little history to compare yet", "gap": ", not compared because days are missing",
                 "zero": ", the period before was zero", "empty": ""}[card["why"]]
    if card["change"] is not None and card["good"] != "none":
        line += f" (red when it {'rises' if card['good'] == 'down' else 'falls'})"
    if card["stale"]:
        line += f". OLD: nothing newer than {card['end']}"
    if card["error"]:
        line += f". PROBLEM: {card['error']}"
    return line + (" ALERT" if card["alert"] else "")


def report(board, cards, problems=()):
    say(f"{board['title']}", *(show(card) for card in cards))
    saved = store.data(board)
    shown = {c["id"].rpartition(".")[0] for c in cards}
    for entry in (e for e in board["sources"] if e["id"] in shown):
        for note in (saved.get(entry["id"]) or {}).get("notes") or []:
            say(f"  Tell them ({entry['name']}): {note}")
    for problem in problems:
        say("  PROBLEM " + problem)
    say(f"Page: {store.page(board)}")


# --- Commands ----------------------------------------------------------------------------

def start():
    say(f"OpenAgent Dashboard {VERSION} on {platform.system()}, Python {platform.python_version()}. Ready for local files and public sources.")
    found = store.boards()
    if found:
        say("Dashboards here: " + ", ".join(f"{b['title']} ({', '.join(e['name'] for e in b['sources'])})" for b in found),
            "Daily refresh: " + ("on" if schedule.is_on() else "off"))
    say(f"This computer is set to {page.system_language()}. That is only a hint: answer in the language they write in.",
        "First look at your own connected tools. Whatever you can already read for them needs no key at all (see: feed).",
        "Then find what they want to keep an eye on: sources <words>")
    ready = []
    if (Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects").is_dir() or (
            Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions").is_dir():
        ready.append("ai-usage (their own Claude Code or Codex activity; ask before reading)")
    if shutil.which("gh"):
        ready.append("github-traffic (gh is installed)")
    if shutil.which("gcloud"):
        ready.append("search-console, analytics (gcloud is installed, see references/google.md)")
    if ready:
        say("Only if it fits who they are, also possible without a new key: " + "; ".join(ready))


def sources(args):
    words = [w.lower() for w in " ".join(args.words).replace(",", " ").split()]
    found = []
    for item in recipes.catalog().values():
        text = " ".join([item["id"], item["name"], item["about"], *item.get("words", [])]).lower()
        score = sum((w in item.get("words", [])) * 2 + (w in text) + any(len(k) > 1 and not k.isascii() and k in w for k in item.get("words", []))
                    for w in words)
        if score or not words:
            found.append((-score, ORDER.index(item.get("effort", "key")) if item.get("effort") in ORDER else 3, item["id"], item))
    for names, hint in HARD.items():
        if set(names) & set(words):
            say(hint)
    if not found:
        say("No built-in source matches. If you searched in another language than English, search again with English words. Otherwise three ways on, best first:",
            "  1. You already have a connector for it: read the numbers yourself and use feed.",
            "  2. It can export a file: use csv.",
            "  3. For a supported API, follow references/new-source.md to write a source file.",
            "If they do not know what they want, ask what they already write down or look up often: weight, spending, an exchange rate, a channel, a project.")
        return
    for _, _, name, item in sorted(found, key=lambda f: f[:3]):
        settings = " ".join(f"{k}=" + ("?" if not s.get("optional") else "(optional)") for k, s in (item.get("params") or {}).items())
        say(f"{name}: {item['about']}. [{EFFORT.get(item.get('effort'), 'one read-only key to copy')}"
            + (f", about {item['minutes']} min" if item.get("minutes") else "") + f"] {settings}".rstrip()
            + (" (added on this computer)" if item["custom"] else ""))


def guide(args):
    item = recipes.get(args.source)
    hosts = list(item["hosts"])
    if item.get("adapter") in ("csv", "website"):
        hosts.append("the public HTTPS host you give")
    if (item.get("auth") or {}).get("type") == "google":
        hosts.append("oauth2.googleapis.com")
    say(f"{item['name']}: {item['about']}.", f"Contacts only: {', '.join(hosts) or 'nothing, it reads this computer'}")
    for key, spec in (item.get("params") or {}).items():
        say(f"Setting {key}{' (optional)' if spec.get('optional') or 'default' in spec else ''}: {spec['ask']} Example: {spec.get('example', '')}")
    say("Numbers: " + (", ".join(f"{k} ({m['label']})" for k, m in item["metrics"].items()) or "every number column in the file"))
    if item.get("note"):
        say("Good to know: " + item["note"])
    auth = item.get("auth")
    if not auth:
        say("No sign-in. Next: add \"<dashboard name>\" " + args.source + " " + " ".join(f"{k}=..." for k in item.get("params") or {}))
        return
    say("Check the actual permissions at the service. With the recommended settings:",
        f"It can: {auth['can']}.", f"Limits: {auth['cannot']}")
    if item["custom"]:
        say(f"This source was added on this computer, not by the project. The key would go to {', '.join(item['hosts'])}. "
            "Check in the service's own documentation that this is its address, and tell them before they copy anything.")
    if auth["type"] == "gh":
        return
    name = work.key_name("google" if auth["type"] == "google" else item["id"], args.account)
    if os.name != "nt" and os.environ.get("OAD_KEYS") == "file":
        say("Warning: OAD_KEYS=file stores keys in an unencrypted file.")
    if auth["type"] == "google":
        say('Google service accounts need the optional cryptography package. See references/google.md.')
    try:
        secrets.check_storage(name)
    except Oops as error:
        say(f"Do not copy a key yet. {error}")
        return
    if secrets.read(name):
        say("Already connected. Next: choices or add.")
        return
    say(*([f"Permission, for somebody who knows the site: {auth['scope']}"] if auth.get("scope") else []),
        f"Once they agree, open for them: {auth['open']}", "The steps, for you to hand over in the size that suits them:",
        *(f"  {i}. {step}" for i, step in enumerate(auth["steps"], 1)),
        f"To undo later: {auth['revoke']}.",
        "They only copy the key. They do not paste it into the chat. When they say it is copied, run: connect "
        + args.source + " --copied" if auth["type"] == "key" else "Then run: connect " + args.source + " --file <the downloaded .json>")
    if args.open:
        webbrowser.open(auth["open"])


def connect(args):
    item = recipes.get(args.source)
    auth = item.get("auth")
    if not auth or auth["type"] == "gh":
        raise Oops(f"{item['name']} needs no key. Go straight to: add")
    if args.file:
        try:
            text = Path(args.file).expanduser().read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise Oops(f"{args.file} could not be read.") from None
    elif args.env:
        text = os.environ.get(args.env, "")
    elif args.copied:
        text = secrets.copied()
    else:
        raise Oops("Say where the key is: --copied (their clipboard), --file PATH or --env NAME. Never put the key itself in a command.")
    try:
        where, tested, found, email = work.connect(item, text, args.account)
    except Oops:
        if args.copied:
            say("The clipboard was left unchanged. If it contains a key, clear it yourself.")
        raise
    say(f"{item['name']}: the key {'worked and ' if tested else ''}is stored {where}.")
    if args.copied:
        say("The clipboard was cleared." if secrets.clear_clipboard(text) else
            "The clipboard changed or could not be cleared. If it contains a key, clear it yourself.")
    if email:
        say(f"Grant the minimum read access to the intended site or property for {email}.")
    if found is not None:
        _show_choices(item, found)
    if not tested:
        say("It will be tried for real when you run add.")


def choices(args):
    item = recipes.get(args.source)
    if not item.get("choices"):
        raise Oops(f"{item['name']} does not list account choices. Check the settings with: guide {item['id']}")
    _show_choices(item, recipes.choices(item, work.headers(item, args.account)))


def _show_choices(item, found):
    if not found:
        say("This login returned no choices. Check access with: guide " + item["id"])
    for value, label in found[:40]:
        say(f"  {item['choices']['param']}={value}" + (f"  ({label})" if label != value else ""))
    if len(found) > 40:
        say("Showing the first 40. For other sites, find the identifier at the provider.")


def _open_board(title, lang):
    found, slug, number = store.boards(), store.slug(title), 1
    for item in found:
        if slug == store.slug(item["title"]):
            return item
    reserved = {b["slug"] for b in found} | {f"example-{kind}" for kind in demo.KINDS}
    while slug in reserved or slug.endswith("-share") or store.page({"slug": slug}).exists() or store.auxiliary(slug + "-share").exists():
        number += 1
        slug = f"{store.slug(title)}-{number}"
    return {"title": title.strip(), "slug": slug, "question": "", "lang": page.language(lang), "look": "today", "window": 7,
            "alert": None, "sources": [], "created": datetime.now().astimezone().isoformat(timespec="seconds")}


def _available_name(base, taken):
    number, candidate = 1, base
    while candidate in taken:
        number += 1
        candidate = f"{base} {number}"
    return candidate


def _entry(board, source, name):
    taken = {e["id"] for e in board["sources"]}
    number = 1
    while f"{source}-{number}" in taken:
        number += 1
    same = {e["name"] for e in board["sources"] if e["source"] == source}
    return f"{source}-{number}", _available_name(name or "Source", same)


def _check(units, goods):
    if any(u.startswith("currency:") and not (len(u) == 12 and u[9:].isalpha() and u[9:].isupper()) for u in units.values()):
        raise Oops("Money needs a three-letter code, for example currency:USD.")
    if set(goods.values()) - {"up", "down", "none"}:
        raise Oops("good is up (more is better), down (less is better) or none (no colour).")


def _check_unit(source, metric):
    if source == "stripe" and metric == "revenue":
        raise Oops("Stripe revenue uses the payment currency. Add a source with currency=USD (or another currency) "
                   "instead of changing the unit. This dashboard does not convert money.")


def _preview(fresh, wanted, known, kinds, units):
    for key in wanted:
        values = sorted(fresh["days"].get(key, {}).items())
        kind = {"sum": "days are added up", "level": "latest counts", "avg": "averaged"}[kinds.get(key, known[key]["kind"])]
        unit = units.get(key) or fresh["unit"].get(key) or known[key].get("unit") or "none"
        say(f"{known[key]['label']} ({key}; {kind}; unit: {unit}): {len(values)} days" + (f", {values[0][0]} to {values[-1][0]}. Latest: "
            + ", ".join(f"{d} {v:,}" for d, v in values[-3:]) if values else ", starts at the next refresh"))
    for note in fresh["notes"]:
        say(f"Tell them: {note}")
    say("Nothing was saved.")


def add(args):
    item = recipes.get(args.source)
    params = recipes.clean_params(item, pairs(args.settings))
    if item["id"] == "csv" and not params["file"].startswith("http"):
        params["file"] = str(Path(params["file"]).expanduser().resolve())
    fresh = work.fetch(item, params, args.account)
    if item["id"] == "stripe" and fresh["unit"].get("revenue"):
        params["currency"] = fresh["unit"]["revenue"].removeprefix("currency:")
    known = work.fields(item, fresh)
    def short(key):
        """Accept the column title as well as the short name."""
        return key if key in known else next((k for k, m in known.items() if m["label"].lower() == key.strip().lower()), key)

    wanted = [short(k) for k in args.metrics.split(",")] if args.metrics else [k for k in known if fresh["days"].get(k) is not None]
    if set(wanted) - set(known):
        raise Oops(f"{item['name']} has: " + ", ".join(f"{k} ({m['label']})" for k, m in known.items()))
    labels, kinds, units, goods = ({short(k): v for k, v in pairs(given).items()} for given in (args.label, args.kind, args.unit, args.good))
    for given in (labels, kinds, units, goods):
        if set(given) - set(known):
            raise Oops("There is no such number here. There is: " + ", ".join(f"{k} ({m['label']})" for k, m in known.items()))
    if set(kinds.values()) - set(recipes.KINDS):
        raise Oops("kind is sum (add days up), level (latest counts) or avg.")
    _check(units, goods)
    for key in units:
        _check_unit(item["id"], key)
    if args.dry_run:
        _preview(fresh, wanted, known, kinds, units)
        return
    board = _open_board(args.board, args.lang)
    subject = next((params[k] for k in params if params[k]), "") if item.get("params") and item["id"] != "csv" else ""
    if item["id"] == "csv" and not params["file"].startswith("http"):
        subject = Path(params["file"]).stem
    subject = re.sub(r"^https?://(www\.)?(youtube\.com/)?", "", subject).rstrip("/")
    if item.get("called"):
        subject = page.word(item["name"], board["lang"])
    given_name = args.name or fresh.get("called")
    ident, name = _entry(board, item["id"], given_name or page.word(item["name"], board["lang"]))
    board["sources"].append({"id": ident, "source": item["id"], "name": name, "about": subject, "params": params, "metrics": wanted,
                             "auto_name": not given_name,
                             "labels": labels, "override": {k: {name: given[k] for name, given in (("kind", kinds), ("unit", units), ("good", goods)) if k in given} for k in {*kinds, *units, *goods}},
                             **({"account": args.account} if args.account else {})})
    _finish(board, ident, work.merge(None, fresh), args)


def _finish(board, ident, state, args):
    first = len(board["sources"]) == 1 and not store.page(board).exists()
    saved = store.data(board)
    saved[ident] = state
    store.save_board(board)
    store.save_data(board, saved)
    cards = work.build(board, saved)
    report(board, [c for c in cards if c["id"].startswith(ident + ".")])
    schedule.renew()
    if first and not args.lang:
        say(f"The page is in {board['lang']}, like this computer. If they speak another language: change \"{board['title']}\" --lang <code>")
    _untranslated(args.lang)
    if first and not args.no_open:
        say("Opened in their browser." if webbrowser.open(store.page(board).as_uri()) else "No browser here. Give them the file.")


def _untranslated(asked):
    """They asked for a language the page has no words for yet."""
    tag = page.tag_of(asked)
    if asked and page.language(asked) == "en" and tag.partition("-")[0] != "en":
        say(f"The page is in English for now. You can write it in their language in under a minute: translate {tag or '<code>'}")


def translate(args):
    tag = page.tag_of(args.lang)
    if not tag or page.language(tag) in page.LANGUAGES and tag.partition("-")[0] in ("en", "zh", "ja"):
        raise Oops("Built in: en, zh-TW, zh-CN, ja. For any other language give its code, for example ko, es, pt-BR or ar.")
    if args.json:
        page.save_words(tag, _input_json(args.json))
        say(f"Saved. Next: change \"<dashboard>\" --lang {tag}")
        return
    known = page.own_words(tag) or {"names": {}}
    names = {}
    for board in store.boards():
        for entry in board["sources"]:
            if entry["source"] != "agent":
                item = recipes.get(entry["source"])
                names.update(dict.fromkeys([item["name"], *(item["metrics"][m]["label"] for m in entry["metrics"] if m in item["metrics"])]))
    pending = {k: v for k, v in page.english().items() if k not in known}
    pending["names"] = {n: "" for n in names if n not in known["names"]}
    if args.studio:
        pending["studio"] = {k: v for k, v in page.studio_english().items() if k not in known.get("studio", {})}
        say("Keep every {} in Studio labels. Leave a Studio value blank to keep its English text.")
    say(f"Translate the values into {tag} the way a person there would say it, short and plain. Keep {{0}} and {{1}} wherever the grammar needs them. "
        "Pick wording that fits any number, so that plurals never look wrong. Names like GitHub, Claude and ChatGPT stay. Save it as a file, then: "
        f"translate {tag} <file>",
        json.dumps(pending, ensure_ascii=False, indent=1))


def feed(args):
    body = _input_json(args.json)
    if not isinstance(body, dict) or not isinstance(body.get("metrics"), dict) or not body["metrics"]:
        raise Oops('Send {"metrics": {"orders": {"label": "Orders", "kind": "sum"}}, "rows": [{"day": "2026-12-01", "orders": 5}]}')
    given = work.check_fields(body["metrics"])
    days = work.rows(given, body.get("rows"))
    board = _open_board(args.board, args.lang)
    entry = next((e for e in board["sources"] if e["source"] == "agent" and e["name"] == args.name), None)
    if entry is None:
        ident, name = _entry(board, "agent", args.name)
        entry = {"id": ident, "source": "agent", "name": name, "about": "", "params": {}, "metrics": list(given), "labels": {}, "fields": given}
        board["sources"].append(entry)
    entry["fields"].update(given)
    entry["metrics"] += [k for k in given if k not in entry["metrics"]]
    before = store.data(board).get(entry["id"])
    _finish(board, entry["id"], work.merge(before, {"days": days, "lists": [], "notes": [], "unit": {}, "fields": entry["fields"]}), args)
    say("The daily refresh cannot fetch this one, because only you can read it. To keep it current, offer to set up your own scheduled task that runs feed again.")


def refresh(args):
    boards = [store.board(args.board)] if args.board else store.boards()
    for board in boards:
        cards, problems = work.refresh(board)
        alerts = [c for c in cards if c["alert"]]
        today, week = date.today().isoformat(), (date.today() - timedelta(days=6)).isoformat()
        if args.quiet:
            if alerts and board.get("told") != today:
                schedule.notify(board["title"], page.alert_text(alerts, board["lang"]))
                board["told"] = today
                store.save_board(board)
            # A forgotten spreadsheet would otherwise look like good news. Once a week is enough.
            silent = [c for c in cards if c["limit"] and (c["stale"] or c["error"] and c["error"] != "waiting" and (c["end"] or "") < week)]
            if silent and board.get("told_quiet", "") < week:
                schedule.notify(board["title"], page.quiet_text(silent, board["lang"]))
                board["told_quiet"] = today
                store.save_board(board)
        else:
            report(board, cards, problems)


def _change_language(board, lang):
    old, board["lang"] = board["lang"], page.language(lang)
    _untranslated(lang)
    taken, pending = {}, []
    for entry in board["sources"]:
        if entry["source"] == "agent":
            continue
        item = recipes.get(entry["source"])
        old_name = page.word(item["name"], old)
        new_name = page.word(item["name"], board["lang"])
        if item.get("called") and entry.get("about") == old_name:
            entry["about"] = new_name
        # Legacy boards have no marker. Recognize the previous built-in name and its suffix.
        if "auto_name" not in entry:
            entry["auto_name"] = bool(re.fullmatch(re.escape(old_name) + r"( \d+)?", entry["name"]))
        used = taken.setdefault(entry["source"], set())
        if entry["auto_name"]:
            pending.append((entry, new_name, used))
        else:
            used.add(entry["name"])
    for entry, base, used in pending:
        entry["name"] = _available_name(base, used)
        used.add(entry["name"])


def _change_metrics(board, args):
    labels, units, goods = pairs(args.label), pairs(args.unit), pairs(args.good)
    _check(units, goods)
    for name, given in (("label", labels), ("unit", units), ("good", goods)):
        for key, value in given.items():
            entry, metric = _metric(board, key)
            if name == "label":
                entry.setdefault("labels", {})[metric] = value
            else:
                if name == "unit":
                    _check_unit(entry["source"], metric)
                entry.setdefault("override", {}).setdefault(metric, {})[name] = value


def _change_display(board, args):
    if args.title:
        clash = [b for b in store.boards() if store.slug(args.title) == store.slug(b["title"]) and b["slug"] != board["slug"]]
        if clash:
            raise Oops(f'There already is a dashboard called "{clash[0]["title"]}".')
        board["title"] = args.title.strip()  # The file keeps its name, so a bookmark still works.
    if args.look:
        board["look"] = page.look(args.look)
    if args.lang:
        _change_language(board, args.lang)
    if args.question is not None:
        board["question"] = args.question.strip()[:200]
    if args.compare_days is not None:
        if not 1 <= args.compare_days <= 45:
            raise Oops("Compare 1 to 45 days.")
        board["window"] = args.compare_days


def _change_alerts(board, alerts):
    for given in alerts:
        where, _, amount = given.rpartition("=")
        try:
            limit = None if amount == "off" else float(amount.rstrip("%"))
        except ValueError:
            limit = 0
        if limit is not None and not 0 < limit <= 100:
            raise Oops("Give a percentage between 0 and 100, or off.")
        if where:
            entry, metric = _metric(board, where)
            entry.setdefault("override", {}).setdefault(metric, {})["alert"] = limit
        else:
            board["alert"] = limit


def change(args):
    board = store.board(args.board)
    _change_display(board, args)
    _change_alerts(board, args.alert)
    drop = None
    if args.remove:
        gone = [e for e in board["sources"] if args.remove in (e["id"], e["name"])]
        if len(gone) != 1:
            raise Oops("Say which one to remove: " + ", ".join(f"{e['name']} ({e['id']})" for e in board["sources"]))
        drop = gone[0]
    _change_metrics(board, args)
    if drop:  # Only now that everything else turned out to be fine.
        board["sources"].remove(drop)
        saved = store.data(board)
        saved.pop(drop["id"], None)
        store.save_data(board, saved)
    store.save_board(board)
    report(board, work.build(board))
    if any(a.rpartition("=")[2] != "off" for a in args.alert) and not schedule.is_on():
        say("  Nothing will warn them yet: the daily refresh is off. Offer: schedule --at 08:00")


def _metric(board, name):
    ident, _, metric = name.rpartition(".")
    for entry in board["sources"]:
        if entry["id"] == ident and metric in entry["metrics"]:
            return entry, metric
    raise Oops("Use one of: " + ", ".join(f"{e['id']}.{m}" for e in board["sources"] for m in e["metrics"]))


def open_page(args):
    board = store.board(args.board)
    work.build(board)
    say(f"Page: {store.page(board)}", "Opened." if webbrowser.open(store.page(board).as_uri()) else "No browser here. Give them the file.")


def read(args):
    board = store.board(args.board)
    if args.json:
        saved = store.data(board)
        say(json.dumps({"title": board["title"], "question": board["question"], "cards": work.cards(board, saved),
                        "lists": work.lists(board, saved)}, ensure_ascii=False))
        return
    report(board, work.cards(board, store.data(board)))


def plan(args):
    if args.off:
        say("The daily refresh is off." if schedule.turn_off() else "There was no daily refresh.")
        return
    if not args.at and not args.hourly:  # Asking is not agreeing to a daily job.
        say("The daily refresh is on. Undo: schedule --off" if schedule.is_on() else "The daily refresh is off. If they agree, turn it on: schedule --at 08:00")
        return
    schedule.turn_on(args.at or "08:00", args.hourly)
    say(f"On. Every dashboard refreshes {'every hour' if args.hourly else 'every day at ' + args.at}, without the browser or this chat open.",
        "The computer has to be on and signed in. A run missed while it was asleep "
        + ("is skipped." if platform.system() == "Linux" else "happens after it wakes up."), "Undo: schedule --off")


def share(args):
    board = store.board(args.board)
    names = list(dict.fromkeys(e["name"] if e["source"] == "agent" else recipes.get(e["source"])["name"] for e in board["sources"]))
    say("Text to pass on. It names the sources, never the numbers, accounts or files:", "",
        page.invitation(names, board["lang"], board["look"]), "",
        *_share_page(board),
        "For a picture: the Share button on the page makes one. It hides the real numbers unless they choose to show them.",
        "Do not post the page file itself: it contains their numbers.")


def _share_page(board):
    """Keep a plain, share-friendly copy for Studio and wall displays."""
    if board["look"] in page.PLAIN[:2]:
        return []
    plain = {**board, "look": "today", "slug": board["slug"] + "-share"}
    saved = store.data(board)
    target = store.auxiliary(plain["slug"])
    store.write(target, page.render(plain, work.cards(board, saved), work.lists(board, saved), saved))
    return [f"Plain view with sharing controls: {target}"]


def learn(args):
    if args.remove:
        path = recipes.custom_folder() / (store.slug(args.remove) + ".json")
        if not path.exists():
            raise Oops(f"No source called {args.remove} was added on this computer.")
        used = [b["title"] for b in store.boards() if any(e["source"] == args.remove for e in b["sources"])]
        if used:
            raise Oops(f"It is still used by: {', '.join(used)}. Remove it there first.")
        removed = secrets.forget(work.key_name(args.remove))
        path.unlink()
        say(f"Removed {args.remove}.", "Removed its default key." if removed else "No default key was found in this store.",
            "Check any other named accounts and revoke unused keys at the provider.")
        return
    if not args.file:
        raise Oops("Give the file, or --remove ID.")
    item = recipes.validate(_input_json(args.file))
    if (store.SKILL / "sources" / (item["id"] + ".json")).exists():
        raise Oops(f"{item['id']} is a built-in source. Choose another id.")
    store.private(store.home())
    store.write(recipes.custom_folder() / (item["id"] + ".json"), json.dumps(item, ensure_ascii=False, indent=1))
    say(f"Added {item['id']}. It may contact only: {', '.join(item['hosts'])}",
        "Try it: " + ("guide, connect, then " if item.get("auth") else "") + f"add \"Test\" {item['id']} ... --dry-run",
        f"If it works, it can help others too: the file can be sent as a pull request to {REPO}")


def forget(args):
    if args.source:
        item = recipes.get(args.source)
        name = work.key_name("google" if (item.get("auth") or {}).get("type") == "google" else item["id"], args.account)
        say("Removed the key from this store." if secrets.forget(name) else "No key was found in this store.",
            *(["To switch it off at the source too: " + item["auth"]["revoke"]] if (item.get("auth") or {}).get("revoke") else []))
    elif args.board:
        board = store.board(args.board)
        store.remove(board)
        say(f"{board['title']} and its saved numbers are deleted. Keys are kept; remove one with: forget --source NAME")
    else:
        raise Oops("Say what to delete: --board NAME or --source NAME.")


def example(args):
    target = store.auxiliary(f"example-{args.kind}")
    store.write(target, demo.build(args.kind, page.language(args.lang), page.look(args.look)))
    say(f"Page: {target}", "The numbers are made up and the page says so.")
    if not args.no_open:
        webbrowser.open(target.as_uri())


def parser():
    top = argparse.ArgumentParser(prog="oad.py", description="Build and keep a personal dashboard. Made to be run by an AI agent.")
    top.add_argument("--home-folder", help=argparse.SUPPRESS)
    top.add_argument("--pages-folder", help=argparse.SUPPRESS)
    commands = top.add_subparsers(dest="command", required=True, metavar="command")

    def command(name, run, text):
        made = commands.add_parser(name, help=text, description=text)
        made.set_defaults(run=run)
        return made

    command("start", start, "What this computer can do right now")
    _source_commands(command)
    _board_commands(command)
    _maintenance_commands(command)
    return top


def _source_commands(command):
    command("sources", sources, "Find a source by everyday words, in any language").add_argument("words", nargs="*")
    c = command("guide", guide, "What to tell the person about one source, and how to sign in to it")
    c.add_argument("source")
    c.add_argument("--open", action="store_true", help="open the right page in their browser")
    c.add_argument("--account", help="a name, when they have more than one login")
    c = command("connect", connect, "Read a key, test it if the source supports that, and store it")
    c.add_argument("source")
    location = c.add_mutually_exclusive_group()
    location.add_argument("--copied", action="store_true", help="read the clipboard, then try to clear it after connecting")
    location.add_argument("--file")
    location.add_argument("--env")
    c.add_argument("--account")
    c = command("choices", choices, "List the sites or accounts a login can see")
    c.add_argument("source")
    c.add_argument("--account")
    c = command("add", add, "Read a source for real and put it on a dashboard")
    add_command = c
    c.add_argument("board", help="dashboard name; created when new")
    c.add_argument("source")
    c.add_argument("settings", nargs="*", help="name=value")
    c.add_argument("--metrics", help="comma-separated; default all")
    c.add_argument("--label", action="append", default=[], help='metric="their word for it"')
    c.add_argument("--kind", action="append", default=[], help="metric=sum|level|avg")
    c.add_argument("--unit", action="append", default=[], help="metric=kg, or metric=currency:USD for money")
    c.add_argument("--good", action="append", default=[], help="metric=down when less is better, none for no red and green")
    c.add_argument("--name", help="what to call this source")
    c.add_argument("--account")
    c.add_argument("--dry-run", action="store_true", help="show the numbers, save nothing")
    c = command("feed", feed, "Add numbers you read through your own connector or tool")
    c.add_argument("board")
    c.add_argument("name")
    c.add_argument("json", help="a file, or - for standard input")
    for item in (add_command, c):
        item.add_argument("--lang", help="their language: en, zh-TW, zh-CN, ja, or another code after translate; used when the dashboard is created")
        item.add_argument("--no-open", action="store_true")


def _board_commands(command):
    c = command("translate", translate, "Write the page in a language that is not built in")
    c.add_argument("--studio", action="store_true", help="also include optional controls for the nine Studio looks")
    c.add_argument("lang", help="ko, es, pt-BR, ar ...")
    c.add_argument("json", nargs="?", help="your translation: a file, or - for standard input. Without it, prints what to translate")
    c = command("refresh", refresh, "Read every source again")
    c.add_argument("board", nargs="?")
    c.add_argument("--quiet", action="store_true", help="for the daily job: notify only when an alert is due")
    c = command("read", read, "Print the numbers, to answer a question in the chat")
    c.add_argument("board", nargs="?")
    c.add_argument("--json", action="store_true")
    c = command("change", change, "Rename, restyle, set an alert or remove a source")
    c.add_argument("board")
    c.add_argument("--title")
    c.add_argument("--look", help=", ".join(page.LOOKS))
    c.add_argument("--lang")
    c.add_argument("--question", help="the question this page answers, shown under the title")
    c.add_argument("--compare-days", type=int)
    c.add_argument("--alert", action="append", default=[], help="percent any number may get worse before a notification, or off; source-id.metric=15 for one number")
    c.add_argument("--remove", help="a source on this dashboard")
    c.add_argument("--label", action="append", default=[], help='source-id.metric="new name"; the ids are in [brackets] in the output')
    c.add_argument("--unit", action="append", default=[], help="source-id.metric=kg")
    c.add_argument("--good", action="append", default=[], help="source-id.metric=up|down|none, decides red and green")
    command("open", open_page, "Open the page").add_argument("board", nargs="?")


def _maintenance_commands(command):
    c = command("schedule", plan, "Refresh every day without a chat open")
    c.add_argument("--at", metavar="HH:MM", help="turns it on. Without any option this only says whether it is on")
    c.add_argument("--hourly", action="store_true")
    c.add_argument("--off", action="store_true")
    command("share", share, "Text a friend can give to their own AI").add_argument("board", nargs="?")
    c = command("learn", learn, "Add a source file you wrote. The same id again replaces it")
    c.add_argument("file", nargs="?")
    c.add_argument("--remove", metavar="ID", help="take one away again")
    c = command("forget", forget, "Delete a dashboard or a key")
    c.add_argument("--board")
    c.add_argument("--source")
    c.add_argument("--account")
    c = command("example", example, "A finished page with made-up numbers")
    c.add_argument("kind", choices=demo.KINDS, nargs="?", default="shop")
    c.add_argument("--lang")
    c.add_argument("--look", default="today")
    c.add_argument("--no-open", action="store_true")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    for name in ("home", "pages"):
        if getattr(args, name + "_folder"):
            os.environ["OAD_" + name.upper()] = getattr(args, name + "_folder")
    try:
        if args.command == "start":
            args.run()
        else:
            args.run(args)
    except Oops as error:
        say(f"Not done: {error}", error=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
