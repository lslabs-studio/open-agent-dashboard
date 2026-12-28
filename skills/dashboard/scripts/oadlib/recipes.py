"""Read a source from a data file in sources/. A new platform is one JSON file, not new code.

See references/new-source.md for the format.
"""

import math
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

from . import Oops, net, store

WHOLE = {"BIF", "CLP", "DJF", "GNF", "JPY", "KMF", "KRW", "MGA", "PYG", "RWF", "VND", "VUV", "XAF", "XOF", "XPF"}
THOUSANDTHS = {"BHD", "JOD", "KWD", "OMR", "TND"}
KINDS = ("sum", "level", "avg")
_TOP = {"id", "name", "about", "words", "effort", "minutes", "hosts", "params", "auth", "metrics", "requests",
        "lookups", "choices", "called", "adapter", "note", "delay", "days", "test", "headers", "docs"}


# --- Catalog ---------------------------------------------------------------------------

def custom_folder():
    return store.home() / "sources"


def catalog():
    found = {}
    for folder in (custom_folder(), store.SKILL / "sources"):  # Built-in names always win.
        for file in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            item = store.load(file)
            if folder == custom_folder():  # Somebody may have put the file there by hand.
                try:
                    validate(item)
                except Oops as error:
                    print(f"Skipped {file}. {error}", file=sys.stderr)
                    continue
            item["custom"] = folder == custom_folder()
            found[item["id"]] = item
    return found


def get(name):
    known = catalog()
    if name not in known:
        raise Oops(f'No source is called "{name}". Search with: sources "{name}". If nothing fits, follow '
                   "references/new-source.md to add it.")
    return known[name]


def validate(item):
    """Check a file somebody (or an agent) wrote before it may contact anything."""
    def need(ok, message):
        if not ok:
            raise Oops("This source file is not valid: " + message)

    need(isinstance(item, dict), "it must be one JSON object.")
    need(not set(item) - _TOP, "unknown fields: " + ", ".join(sorted(set(item) - _TOP)))
    need(re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", str(item.get("id", ""))), "id needs 2-40 of a-z, 0-9 and -.")
    need(not item.get("adapter"), "adapter is only for built-in sources.")
    need(all(item.get(k) for k in ("name", "about", "hosts", "metrics", "requests")),
         "name, about, hosts, metrics and requests are required.")
    for host in item["hosts"]:
        need(re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z][a-z0-9-]+", str(host)), f"hosts: {host} is not the full name of a public host.")
    for key, field in item["metrics"].items():
        need(re.fullmatch(r"[a-z][a-z0-9_]*", key), f"metric name {key}: use a-z, 0-9 and _.")
        need(field.get("label") and field.get("kind") in KINDS, f"metric {key} needs a label and a kind ({', '.join(KINDS)}).")
    for request in item["requests"]:
        body = request.get("body")
        need(body is None or (isinstance(body, dict) and isinstance(body.get("query"), str) and "mutation" not in body["query"]
                              and "graphql" in str(request.get("url"))),
             "a body is only for GraphQL queries, because any other POST could change something. Use feed for this service.")
        need(set(request.get("values", {})) <= set(item["metrics"]), "a request fills a metric that is not listed.")
        need(request.get("day"), "every request needs day: a path, or \"now\" for a running total.")
    asked = [*item["requests"], *item.get("lookups", []), *[spec for spec in (item.get("choices"), {"url": item.get("test")}) if spec and spec.get("url")]]
    for request in asked:
        host = re.match(r"https://([^/?#]*)", str(request.get("url", "")))
        need(host, "every address must start with https://.")
        need(host[1] in item["hosts"], f"{host[1]} is used but not listed in hosts.")
    auth = item.get("auth")
    if auth:
        need(auth.get("type") == "key" and "{key}" in str(auth.get("header", "")), 'auth needs type "key" and a header containing {key}.')
        need(str(auth.get("open", "")).startswith("https://") and all(auth.get(k) for k in ("steps", "can", "cannot", "revoke")),
             "auth needs open, steps, can, cannot and revoke, so the person knows what they agree to and how to undo it.")
        need(auth.get("pattern"), "auth needs a pattern, so that something else on the clipboard, such as a password, is never sent.")
    return item


# --- Filling in a request ----------------------------------------------------------------

def clean_params(recipe, given):
    known = recipe.get("params") or {}
    extra = set(given) - set(known)
    if extra:
        raise Oops(f"{recipe['name']} does not use {', '.join(sorted(extra))}. It takes: {', '.join(known) or 'nothing'}.")
    result = {}
    for key, spec in known.items():
        value = str(given.get(key, spec.get("default", ""))).strip()
        if not value and not spec.get("optional"):
            raise Oops(f"{recipe['name']} needs {key}=... ({spec['ask']} Example: {spec.get('example', '')})")
        for old, new in spec.get("tidy", []):
            value = re.sub(old, new, value)
        if value and spec.get("pattern"):  # "usd" and "Zod" are clear enough.
            value = next((v for v in (value, value.lower(), value.upper()) if re.fullmatch(spec["pattern"], v)), value)
        if value and spec.get("pattern") and not re.fullmatch(spec["pattern"], value):
            raise Oops(f"{key}={value} does not look right. {spec['ask']} Example: {spec.get('example', '')}")
        result[key] = value
    return result


def _fill(value, names, encode=True):
    if isinstance(value, dict):
        return {k: _fill(v, names, encode) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, names, encode) for v in value]
    if not isinstance(value, str):
        return value

    def replace(match):
        if match[1] not in names:
            raise Oops(f"The source file uses {{{match[1]}}}, which is not defined.")
        text = str(names[match[1]])
        return quote(text, safe="/" if match[2] else "") if encode else text

    return re.sub(r"\{([a-z_0-9]+)(\|path)?\}", replace, value)


def _names(params, start, today):
    begin = datetime(start.year, start.month, start.day).astimezone()
    return {**params, "start": start.isoformat(), "today": today.isoformat(),
            "yesterday": (today - timedelta(days=1)).isoformat(),
            "start8": start.strftime("%Y%m%d"), "yesterday8": (today - timedelta(days=1)).strftime("%Y%m%d"),
            "start_ts": int(begin.timestamp()), "days": (today - start).days,
            "start_utc": begin.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


# --- Reading rows ---------------------------------------------------------------------------

def to_day(value, how):
    """Turn a service's date into this computer's calendar day."""
    try:
        if value is None:
            return None
        if how == "unix" or (how is None and isinstance(value, (int, float))):
            seconds = float(value) / (1000 if float(value) > 1e11 else 1)
            return datetime.fromtimestamp(seconds).date()
        text = str(value)
        if how == "utcday":  # Already counted per UTC day. Moving it to local time would shift it.
            return date.fromisoformat(text[:10])
        if re.fullmatch(r"\d{8,10}", text):
            return datetime.strptime(text[:8], "%Y%m%d").date()
        if len(text) > 10:
            stamp = datetime.fromisoformat(re.sub(r"(\.\d+)?Z$", "+00:00", text))
            return (stamp.astimezone() if stamp.tzinfo else stamp).date()
        return date.fromisoformat(text)
    except (ValueError, OverflowError, OSError):
        raise Oops(f"A date in the answer could not be read (day format {how or 'automatic'}).") from None


def number(value):
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise Oops("A value in the answer is not a number. Check the path in the source file.") from None
    if not math.isfinite(value):
        return None
    return int(value) if value == int(value) and abs(value) < 1e15 else value


def _money(value, currency):
    code = str(currency or "").upper()
    return value / (1 if code in WHOLE else 1000 if code in THOUSANDTHS else 100)


def _value(row, spec):
    if isinstance(spec, str):
        spec = {"path": spec}
    if spec.get("op") == "count":
        return 1
    value = number(net.pick(row, spec.get("path")))
    if value is None:
        return None
    if spec.get("minus"):
        value -= number(net.pick(row, spec["minus"])) or 0
    if spec.get("money") and spec.get("minor", True):
        value = _money(value, net.pick(row, spec["money"]))
    return value * spec.get("times", 1)


def _matches(row, where):
    for path, wanted in (where or {}).items():
        actual = net.pick(row, path)
        if actual not in wanted if isinstance(wanted, list) else actual != wanted:
            return False
    return True


def _rows(answer, spec):
    if spec.get("day") == "now" and "rows" not in spec:
        return [net.pick(answer, spec.get("at"))]
    found = net.pick(answer, spec.get("rows", ""))
    if spec.get("columns") and isinstance(found, dict):  # {"time": [...], "rain": [...]} into rows
        keys = [k for k, v in found.items() if isinstance(v, list)]
        return [dict(zip(keys, row)) for row in zip(*(found[k] for k in keys))]
    if found is None and spec.get("empty_ok"):
        return []
    if not isinstance(found, list):
        raise Oops("The answer does not have the expected list. Check rows in the source file.")
    return found


def _pages(spec, names, headers, hosts, private):
    url = _fill(spec["url"], names)
    allowance = spec.get("next") or {}
    seen, page = [], int(allowance.get("first", 1))
    for turn in range(int(allowance.get("max", 60)) if allowance else 1):
        address = url
        if allowance.get("style") == "page":
            address += ("&" if "?" in url else "?") + f"{allowance['param']}={page + turn}"
        body = _fill(spec["body"], names, encode=False) if "body" in spec else None
        answer = net.as_json(net.fetch(address, headers=headers, body=body, hosts=hosts, private=private),
                             urlsplit(address).hostname)
        # GraphQL reports trouble inside a successful answer.
        if isinstance(answer, dict) and answer.get("errors") and not answer.get("data"):
            raise Oops(f"{urlsplit(address).hostname} refused the question. The key may lack a permission, or an id is wrong.")
        rows = _rows(answer, spec)
        seen += rows
        style = allowance.get("style")
        if not style:
            return seen, True
        if style == "page":
            if len(rows) < int(allowance["size"]):
                return seen, True
        else:
            if allowance.get("while") and not net.pick(answer, allowance["while"]):
                return seen, True
            source = rows[-1] if allowance.get("last") and rows else answer
            token = net.pick(source, allowance.get("last") or allowance["path"])
            if not token:
                return seen, True
            url = token if style == "url" else _fill(spec["url"], names) + f"&{allowance['param']}={quote(str(token), safe='')}"
        time.sleep(float(allowance.get("pause", 0)))
    return seen, False


def _ask(recipe, url, headers):
    return net.as_json(net.fetch(url, headers=headers, hosts=recipe["hosts"], private=bool(recipe.get("auth"))), urlsplit(url).hostname)


def _look_up(recipe, names, headers):
    """Answer questions the person should never have to, such as the id behind a site name."""
    for spec in recipe.get("lookups", []):
        answer = _ask(recipe, _fill(spec["url"], names), headers)
        for key, path in spec["save"].items():
            names[key] = net.pick(answer, path)
            if names[key] in (None, ""):
                raise Oops(spec["missing"])


def choices(recipe, headers):
    """What this login can see, so the person picks from a list instead of hunting for an id."""
    spec = recipe.get("choices")
    if not spec:
        return []
    rows = net.pick(_ask(recipe, spec["url"], {**(recipe.get("headers") or {}), **headers}), spec["rows"]) or []
    if spec.get("inner"):
        rows = [inner for row in rows for inner in row.get(spec["inner"]) or []]
    return [(net.pick(row, spec["value"]), net.pick(row, spec["label"])) for row in rows]


def read(recipe, params, headers, start, today):
    """Return {"days": {metric: {day: value}}, "lists": [...], "unit": {...}, "notes": [...]}"""
    names, private = _names(params, start, today), bool(recipe.get("auth"))
    headers = {**(recipe.get("headers") or {}), **headers}
    days, notes, units, lists = {}, [], {}, []
    _look_up(recipe, names, headers)
    for spec in recipe["requests"]:
        rows, complete = _pages(spec, names, headers, recipe["hosts"], private)
        rows = [row for row in rows if _matches(row, spec.get("where"))]
        main = None
        if spec.get("currency"):
            counts = {}
            for row in rows:
                code = str(net.pick(row, spec["currency"]) or "").upper()
                counts[code] = counts.get(code, 0) + 1
            if counts:
                main = max(counts, key=counts.get)
                others = {k: v for k, v in counts.items() if k != main}
                if others:
                    notes.append("Not included, because currencies cannot be added together: "
                                 + ", ".join(f"{v} in {k}" for k, v in sorted(others.items())))
                rows = [row for row in rows if str(net.pick(row, spec["currency"]) or "").upper() == main]
                for key, value in spec["values"].items():
                    if isinstance(value, dict) and value.get("money"):
                        units[key] = "currency:" + main
        first = start
        if not complete and spec["day"] != "now":
            # Newest first is the only order in use. The oldest day may be cut in half, so leave it out.
            oldest = min((to_day(net.pick(row, spec["day"]), spec.get("day_format")) for row in rows), default=today)
            first = oldest + timedelta(days=1)
            notes.append(f"There is a lot of activity, so this starts on {first}.")
        for key, value in spec["values"].items():
            series = days.setdefault(key, {})
            adds = spec.get("events") or (isinstance(value, dict) and value.get("op") in ("sum", "count"))
            for row in rows:
                day = today if spec["day"] == "now" else to_day(net.pick(row, spec["day"]), spec.get("day_format"))
                amount = _value(row, value)
                if day is None or amount is None or day > today or (day < first and spec["day"] != "now"):
                    continue
                name = day.isoformat()
                series[name] = series.get(name, 0) + amount if adds else amount
            if spec.get("skip_last_zero"):  # npm lists days it has not counted yet as zero.
                for back in range(1, 4):
                    if series.get((today - timedelta(days=back)).isoformat()) == 0:
                        del series[(today - timedelta(days=back)).isoformat()]
                    else:
                        break
            if spec.get("events"):  # The full list was read, so a day without entries is a real zero.
                for back in range((today - first).days + 1):
                    series.setdefault((today - timedelta(days=back)).isoformat(), 0)
            for name, amount in series.items():
                if isinstance(amount, float):
                    series[name] = round(amount, 6)
        if spec.get("list"):
            top = {}
            for row in rows:
                label, amount = net.pick(row, spec["list"]["name"]), _value(row, spec["list"]["value"])
                if label and amount is not None:
                    top[str(label)] = top.get(str(label), 0) + amount
            lists.append({"title": spec["list"]["title"], "unit": units.get(spec["list"].get("metric"), ""),
                          "items": sorted(top.items(), key=lambda pair: -pair[1])[:10]})
    result = {"days": days, "lists": lists, "unit": units, "notes": notes}
    if recipe.get("called"):
        result["called"] = _fill(recipe["called"], params, encode=False)
    if any("{" in m["label"] + m.get("unit", "") for m in recipe["metrics"].values()):  # "1 USD" says more than "Rate".
        result["fields"] = {k: {**m, "label": _fill(m["label"], params, encode=False), "unit": _fill(m.get("unit", ""), params, encode=False)}
                            for k, m in recipe["metrics"].items()}
    return result
