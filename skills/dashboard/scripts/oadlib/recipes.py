"""Read a source from a data file in sources/. A new platform is one JSON file, not new code.

See references/new-source.md for the format.
"""

import math
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

from . import Oops, net, say, store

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
    for folder, custom in ((custom_folder(), True), (store.SKILL / "sources", False)):  # Built-in names always win.
        for file in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            try:
                item = validate(store.load(file), builtin=None if custom else file.stem)
            except Oops as error:
                if not custom:
                    raise
                say(f"Skipped {file}. {error}", error=True)
                continue
            item["custom"] = custom
            found[item["id"]] = item
    return found


def get(name, known=None):
    if known is None:
        known = catalog()
    if name not in known:
        raise Oops(f'No source is called "{name}". Search with: sources "{name}". If nothing fits, follow '
                   "references/new-source.md to add it.")
    return known[name]


def _need(ok, message):
    if not ok:
        raise Oops("This source file is not valid: " + message)


def _check_metadata(item):
    _need(all(isinstance(item.get(k), str) and item[k].strip() for k in ("name", "about")), "name and about must be text.")
    words = item.get("words", [])
    _need(isinstance(words, list) and all(isinstance(w, str) for w in words), "words must be a list of search terms.")
    params = item.get("params", {})
    _need(isinstance(params, dict), "params must be an object.")
    for name, spec in params.items():
        _need(isinstance(spec, dict) and isinstance(spec.get("ask"), str), f"parameter {name} needs a question in ask.")
        if "pattern" in spec:
            _need(isinstance(spec["pattern"], str), f"parameter {name} needs a text pattern.")
            try:
                re.compile(spec["pattern"])
            except re.error:
                raise Oops(f"Parameter {name} has an invalid regular expression.") from None


def _check_auth(auth, builtin, hosts):
    _need(isinstance(auth, dict) and auth.get("can") and auth.get("cannot"), "describe the permissions.")
    if builtin == "github-traffic":
        _need(auth.get("type") == "gh" and hosts == ["api.github.com"], "invalid GitHub host or authentication.")
        return
    _need(all(auth.get(k) for k in ("steps", "revoke")), "explain sign-in and how to revoke access.")
    net.allowed(auth.get("open"))
    if builtin in ("analytics", "search-console"):
        _need(auth.get("type") == "google" and all(h.endswith(".googleapis.com") for h in hosts)
              and auth.get("scope") in ("https://www.googleapis.com/auth/webmasters.readonly",
                                         "https://www.googleapis.com/auth/analytics.readonly"), "invalid Google sign-in or scope.")
        return
    _need(auth.get("type") == "key" and re.fullmatch(r"[\w-]+: [^\r\n]*\{key\}", str(auth.get("header", ""))),
          'auth needs type "key" and a header ending with {key}.')
    _need(isinstance(auth.get("pattern"), str) and auth["pattern"], "auth needs a key pattern.")
    try:
        re.compile(auth["pattern"])
    except re.error:
        raise Oops("The key pattern is not a valid regular expression.") from None


def _check_request(request, metrics, builtin):
    body = request.get("body")
    if body is not None:
        _need(isinstance(body, dict), "a request body must be an object.")
        # Only the bundled, reviewed reporting calls use a non-GraphQL POST.
        endpoints = {"analytics": "https://analyticsdata.googleapis.com/v1beta/properties/{property}:runReport",
                     "search-console": "https://www.googleapis.com/webmasters/v3/sites/{site}/searchAnalytics/query",
                     "plausible": "https://plausible.io/api/v2/query"}
        query = body.get("query")
        _need(request["url"] == endpoints.get(builtin) or
              (isinstance(query, str) and "mutation" not in query.lower() and "graphql" in urlsplit(request["url"]).path),
              "a custom request body is only allowed for GraphQL queries.")
    values = request.get("values")
    _need(isinstance(values, dict) and values and set(values) <= set(metrics), "each request must fill listed metrics.")
    _need(request.get("day"), 'every request needs day: a path, or "now" for a running total.')


def validate(item, *, builtin=None):
    """Validate every source. Only named, bundled files may use special adapters or sign-ins."""
    _need(isinstance(item, dict), "it must be one JSON object.")
    _need(not set(item) - _TOP, "unknown fields: " + ", ".join(sorted(set(item) - _TOP)))
    name = item.get("id")
    _need(isinstance(name, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", name), "id needs 2-40 of a-z, 0-9 and -.")
    _need(name not in ("google", "agent") and (not builtin or name == builtin), "reserved or mismatched id.")
    _check_metadata(item)
    adapter = item.get("adapter")
    if adapter:
        _need(adapter == builtin and adapter in ("ai-usage", "website", "youtube", "csv"), "adapter is only for built-in sources.")
        _need(not item.get("auth") and not item.get("requests"), "an adapter cannot sign in or make custom requests.")
    hosts, metrics = item.get("hosts"), item.get("metrics")
    _need(isinstance(hosts, list) and (hosts or adapter in ("ai-usage", "website")), "hosts must list public DNS names.")
    for host in hosts:
        _need(net.hostname(host) or (adapter == "csv" and host == "*.googleusercontent.com"), "invalid host name.")
    _need(isinstance(metrics, dict) and (metrics or adapter == "csv"), "metrics must be an object.")
    for key, field in metrics.items():
        _need(re.fullmatch(r"[a-z][a-z0-9_]*", key), f"metric name {key}: use a-z, 0-9 and _.")
        _need(isinstance(field, dict) and field.get("label") and field.get("kind") in KINDS, f"metric {key} needs a label and a valid kind.")
    requests, lookups = item.get("requests", []), item.get("lookups", [])
    _need(isinstance(requests, list) and (requests or adapter) and isinstance(lookups, list), "requests and lookups must be lists.")
    for request in [*requests, *lookups, *([item["choices"]] if "choices" in item else [])]:
        _need(isinstance(request, dict), "each request must be an object.")
        net.allowed(request.get("url"), hosts)
    if "test" in item:
        net.allowed(item["test"], hosts)
    for request in requests:
        _check_request(request, metrics, builtin)
    if item.get("auth"):
        _check_auth(item["auth"], builtin, hosts)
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


def _answer(raw, address):
    host = urlsplit(address).hostname
    answer = net.as_json(raw, host)
    # Some providers signal an error in a successful HTTP response.
    if isinstance(answer, dict) and (answer.get("errors") or answer.get("error") or answer.get("success") is False):
        raise Oops(f"{host} refused the request. Check the read permissions and account or site identifier.")
    return answer


def _pages(spec, names, headers, hosts, private):
    url = _fill(spec["url"], names)
    template = spec.get("body") or {}
    # GraphQL fields like dimensions{date} are syntax, never template placeholders.
    body = {k: v if k == "query" else _fill(v, names, encode=False) for k, v in template.items()} or None
    allowance = spec.get("next") or {}
    seen, cursors, page = [], set(), int(allowance.get("first", 1))
    for turn in range(int(allowance.get("max", 60)) if allowance else 1):
        address = url
        if allowance.get("style") == "page":
            address += ("&" if "?" in url else "?") + f"{allowance['param']}={page + turn}"
        answer = _answer(net.fetch(address, headers=headers, body=body, hosts=hosts, private=private), address)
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
                if allowance.get("while"):
                    raise Oops("The service has more results but supplied no cursor. No totals were saved.")
                return seen, True
            if not isinstance(token, (str, int)) or token in cursors:
                raise Oops("The service returned an invalid or repeated cursor. No totals were saved.")
            cursors.add(token)
            base = _fill(spec["url"], names)
            url = token if style == "url" else base + ("&" if "?" in base else "?") + f"{allowance['param']}={quote(str(token), safe='')}"
        time.sleep(float(allowance.get("pause", 0)))
    return seen, False


def _ask(recipe, url, headers):
    return _answer(net.fetch(url, headers=headers, hosts=recipe["hosts"], private=bool(recipe.get("auth"))), url)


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
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise Oops(f"{recipe['name']} did not return the expected list. Check the account and source settings.")
    if spec.get("inner"):
        rows = [inner for row in rows for inner in row.get(spec["inner"]) or []]
    return [(net.pick(row, spec["value"]), net.pick(row, spec["label"])) for row in rows]


def probe(recipe, headers):
    """Return the first list with the sign-in result so the CLI never repeats a test."""
    if recipe.get("choices"):
        return True, choices(recipe, headers)
    if recipe.get("test"):
        _ask(recipe, recipe["test"], {**(recipe.get("headers") or {}), **headers})
        return True, None
    return False, None


def _one_currency(rows, spec, requested, units, notes):
    """A source tracks one chosen currency. Never select one by frequency."""
    codes = [str(net.pick(row, spec["currency"]) or "").upper() for row in rows]
    counts = Counter(codes)
    if any(not re.fullmatch("[A-Z]{3}", code) for code in counts):
        raise Oops("A payment had no usable currency. Check the source before adding amounts.")
    if not requested and len(counts) > 1:
        options = ", ".join("currency=" + code for code in sorted(counts))
        raise Oops(f"Multiple currencies found. Add this source separately for each currency: {options}.")
    chosen = requested.upper() if requested else next(iter(counts), None)
    if chosen is None:
        return rows
    for key, value in spec["values"].items():
        if isinstance(value, dict) and value.get("money"):
            units[key] = "currency:" + chosen
    others = [f"{count} in {code}" for code, count in sorted(counts.items()) if code != chosen]
    if others:
        notes.append(f"Only {chosen} is shown. Add a separate source for the other payments: " + ", ".join(others))
    return [row for code, row in zip(codes, rows) if code == chosen]


def _finish_series(series, spec, first, today):
    if spec.get("skip_last_zero"):  # npm lists days it has not counted yet as zero.
        for back in range(1, 4):
            name = (today - timedelta(days=back)).isoformat()
            if series.get(name) != 0:
                break
            del series[name]
    if spec.get("events"):  # A complete event list establishes real zeroes.
        for back in range((today - first).days + 1):
            series.setdefault((today - timedelta(days=back)).isoformat(), 0)
    for name, amount in series.items():
        if isinstance(amount, float):
            series[name] = round(amount, 6)


def _daily(days, rows, spec, first, today):
    """Resolve each row's calendar day once for all metrics from this request."""
    current = spec["day"] == "now"
    dated = []
    for row in rows:
        day = today if current else to_day(net.pick(row, spec["day"]), spec.get("day_format"))
        included = day is not None and day <= today and (current or day >= first)
        dated.append((day.isoformat() if included else None, row))
    for key, value in spec["values"].items():
        series = days.setdefault(key, {})
        adds = spec.get("events") or (isinstance(value, dict) and value.get("op") in ("sum", "count"))
        for name, row in dated:
            amount = _value(row, value)
            if name is not None and amount is not None:
                series[name] = series.get(name, 0) + amount if adds else amount
        _finish_series(series, spec, first, today)


def read(recipe, params, headers, start, today):
    """Return {"days": {metric: {day: value}}, "lists": [...], "unit": {...}, "notes": [...]}"""
    names, private = _names(params, start, today), bool(recipe.get("auth"))
    headers = {**(recipe.get("headers") or {}), **headers}
    days, notes, units, lists = {}, [], {}, []
    _look_up(recipe, names, headers)
    for spec in recipe["requests"]:
        rows, complete = _pages(spec, names, headers, recipe["hosts"], private)
        first = start
        if not complete and spec["day"] != "now":
            # Newest first is the only order in use. The oldest day may be cut in half, so leave it out.
            oldest = min((to_day(net.pick(row, spec["day"]), spec.get("day_format")) for row in rows), default=today)
            first = oldest + timedelta(days=1)
            notes.append(f"There is a lot of activity, so this starts on {first}.")
        rows = [row for row in rows if _matches(row, spec.get("where"))]
        if spec.get("currency"):
            rows = _one_currency(rows, spec, params.get("currency"), units, notes)
        _daily(days, rows, spec, first, today)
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
