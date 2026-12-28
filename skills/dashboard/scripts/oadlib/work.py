"""Connect, read, store and rebuild. Shared by every command."""

import json
import re
from datetime import date, datetime, timedelta

from . import Oops, adapters, figures, google, net, page, recipes, secrets, store


def key_name(source, account=None):
    return source + ("." + store.slug(account) if account else "")


def headers(recipe, account=None, secret=None):
    """Sign the request. `secret` is a key being tested before it is saved."""
    auth = recipe.get("auth")
    if not auth:
        return {}
    if auth["type"] == "gh":
        try:
            token = secrets._run(["gh", "auth", "token"]).stdout.decode().strip()
        except (OSError, ValueError):
            token = ""
        if not token:
            raise Oops("This needs the GitHub command line tool, signed in. Ask them to run: gh auth login")
        return {"Authorization": "Bearer " + token}
    if secret is None:
        group = "google" if auth["type"] == "google" else recipe["id"]
        record = secrets.read(key_name(group, account))
        if not record:
            raise Oops(f"{recipe['name']} is not connected yet. Start with: guide {recipe['id']}")
        if auth["type"] != "google" and set(recipe["hosts"]) - set(record["hosts"]):
            raise Oops(f"The file for {recipe['name']} now wants to contact {', '.join(recipe['hosts'])}, but the key was given for "
                       f"{', '.join(record['hosts'])}. Ask the owner before connecting again.")
        secret = record["key"]
    if auth["type"] == "google":
        project = {"x-goog-user-project": secret["quota_project_id"]} if secret.get("quota_project_id") else {}
        return {"Authorization": "Bearer " + google.token(secret, auth["scope"]), **project}
    name, _, value = auth["header"].partition(": ")
    return {name: value.replace("{key}", secret)}


def connect(recipe, text, account=None, clear=False):
    """Check the shape, try it for real, and only then keep it."""
    auth = recipe["auth"]
    if auth["type"] == "google":
        secret, group, hosts = google.understand(text), "google", ["oauth2.googleapis.com", "www.googleapis.com",
                                                                   "analyticsdata.googleapis.com", "analyticsadmin.googleapis.com"]
    else:
        secret, group, hosts = secrets.check(auth, text.strip(), recipe["hosts"]), recipe["id"], recipe["hosts"]
    signed = headers(recipe, secret=secret)
    tested = True
    if recipe.get("choices"):
        recipes.choices(recipe, signed)
    elif recipe.get("test"):
        net.fetch(recipe["test"], headers={**(recipe.get("headers") or {}), **signed}, hosts=recipe["hosts"], private=True)
    else:
        tested = False
    where = secrets.save(key_name(group, account), {"key": secret, "hosts": hosts, "since": date.today().isoformat()})
    if clear:
        secrets.clear_clipboard()
    return where, tested, secret


def fetch(recipe, params, account=None, before=None, today=None):
    today = today or date.today()
    if recipe.get("adapter"):
        result = adapters.ALL[recipe["adapter"]](params, today, (before or {}).get("memory"))
    else:
        span = recipe.get("days", 60)
        if (before or {}).get("days"):  # Later reads only need to correct the recent past.
            newest = max((max(v) for v in before["days"].values() if v), default=None)
            if newest:
                span = min(span, max(14, (today - date.fromisoformat(newest)).days + 10))
        try:
            result = recipes.read(recipe, params, headers(recipe, account), today - timedelta(days=span), today)
        except net.Refused as error:
            if error.code == 404 and any(params.values()):
                raise Oops(f"{recipe['name']} has nothing called {', '.join(v for v in params.values() if v)}. "
                           "Check the spelling with them, it has to be exact.") from None
            raise
    result.setdefault("fields", {})
    if not any(result["days"].values()):
        raise Oops(f"{recipe['name']} answered, but has no numbers for this yet. Nothing was added.")
    return result


def merge(before, fresh, wipe=False):
    days = {} if wipe else {k: dict(v) for k, v in (before or {}).get("days", {}).items()}
    for key, values in fresh["days"].items():
        days.setdefault(key, {}).update(values)
    kept = {k: fresh.get(k) or (before or {}).get(k) for k in ("fields", "unit", "called", "memory")}
    return {**kept, "days": days, "lists": fresh["lists"], "notes": fresh["notes"],
            "ok": True, "error": None, "at": datetime.now().astimezone().isoformat(timespec="seconds")}


def fields(recipe, saved):
    return (saved or {}).get("fields") or recipe["metrics"]


def recipe_of(entry):
    if entry["source"] == "agent":
        return {"id": "agent", "name": entry["name"], "metrics": entry["fields"], "hosts": [], "delay": 1}
    return recipes.get(entry["source"])


def cards(board, saved, today=None):
    today = today or date.today()
    found = []
    for entry in board["sources"]:
        state = saved.get(entry["id"]) or {"days": {}, "unit": {}, "ok": False}
        recipe = recipe_of(entry)
        known = fields(recipe, state)
        names = {}
        for other in board["sources"]:
            for key in other["metrics"]:
                label = other.get("labels", {}).get(key) or fields(recipe_of(other), saved.get(other["id"])).get(key, {}).get("label")
                names[label] = names.get(label, 0) + 1
        for key in entry["metrics"]:
            spec = {**known.get(key, {"label": key, "kind": "sum"}), **entry.get("override", {}).get(key, {})}
            series = state["days"].get(key, {})
            custom = entry.get("labels", {}).get(key)
            weights = state["days"].get(spec["weight"]) if spec.get("weight") else None
            card = figures.compare(series, spec["kind"], today, board.get("window", 7), recipe.get("delay", 1), weights, spec.get("sparse", False))
            card.update(name=custom or (spec["label"] if entry["source"] in ("csv", "agent") else page.word(spec["label"], board["lang"])), source=entry["name"], about=entry.get("about", ""),
                        kind=spec["kind"], good=spec.get("good", "up"), unit=entry.get("override", {}).get(key, {}).get("unit") or (state.get("unit") or {}).get(key) or spec.get("unit", ""),
                        points=sorted(series.items())[-90:], id=f"{entry['id']}.{key}", at=state.get("at"),
                        error=None if state.get("ok") else state.get("error") or "waiting", provider=entry["source"],
                        shared_name=names.get(custom or spec["label"], 1) > 1)
            card["limit"] = entry.get("override", {}).get(key, {}).get("alert", board.get("alert"))
            card["alert"] = figures.tripped(card, card["limit"])
            found.append(card)
    return found


def lists(board, saved):
    found = []
    for entry in board["sources"]:
        for item in (saved.get(entry["id"]) or {}).get("lists") or []:
            title = " · ".join(page.word(part, board["lang"]) for part in item["title"].split(" · "))
            found.append({**item, "title": title, "source": entry["name"]})
    return found


def build(board, saved=None):
    saved = store.data(board) if saved is None else saved
    found = cards(board, saved)
    store.write(store.page(board), page.render(board, found, lists(board, saved), saved))
    return found


def refresh(board):
    saved, problems = store.data(board), []
    for entry in board["sources"]:
        if entry["source"] == "agent":
            continue
        before = saved.get(entry["id"])
        try:
            fresh = fetch(recipes.get(entry["source"]), entry["params"], entry.get("account"), before)
            saved[entry["id"]] = merge(before, fresh, wipe=entry["source"] == "csv")
        except Oops as error:
            saved[entry["id"]] = {**(before or {"days": {}, "unit": {}, "lists": []}), "ok": False, "error": str(error)}
            problems.append(f"{entry['name']}: {error}")
    store.save_data(board, saved)
    return build(board, saved), problems


def rows(entry_fields, given):
    """Numbers another agent, connector or person collected. Checked, never guessed."""
    if not isinstance(given, list) or not given:
        raise Oops('Send rows like [{"day": "2026-12-01", "orders": 5}].')
    days = {key: {} for key in entry_fields}
    for row in given:
        try:
            day = date.fromisoformat(row["day"]).isoformat()
        except (KeyError, TypeError, ValueError):
            raise Oops("Every row needs day as YYYY-MM-DD.") from None
        if day > (date.today() + timedelta(days=1)).isoformat():
            raise Oops(f"{day} is in the future.")
        extra = set(row) - set(entry_fields) - {"day"}
        if extra:
            raise Oops(f"Rows contain {', '.join(sorted(extra))}, which is not listed in metrics.")
        for key in entry_fields:
            value = row.get(key)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise Oops(f"{key} on {day} is not a number. Leave it out if it is unknown.")
            days[key][day] = value
    return days


def check_fields(given):
    result = {}
    for key, spec in given.items():
        spec = {"label": key, "kind": "sum", "good": "up", **(spec if isinstance(spec, dict) else {"label": spec})}
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key) or spec["kind"] not in recipes.KINDS:
            raise Oops(f"Metric {key}: use a-z, 0-9 and _ for the name, and kind sum, level or avg.")
        result[key] = spec
    return result


def as_text(value):
    try:
        return json.loads(value)
    except ValueError:
        raise Oops("That is not valid JSON.") from None
