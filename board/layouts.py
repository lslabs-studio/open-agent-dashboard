"""A board's presentation is independent of its identity, data grants and scheduler."""
import json
import re
from pathlib import Path

from .spec import Problem, check_keys, dump

CATALOG = json.loads((Path(__file__).resolve().parents[1] / "skills/dashboard/assets/studio/templates.json").read_text(encoding="utf-8"))
PRESETS = CATALOG["presets"]
VIEWS = CATALOG["views"]


def _ids(items, allowed, minimum, maximum):
    if (
        not isinstance(items, list)
        or not minimum <= len(items) <= maximum
        or not all(isinstance(i, str) and i in allowed for i in items)
        or len(set(items)) != len(items)
    ):
        raise Problem("請選用模板庫內的項目，且不要重複。")
    return items


def normalize(value):
    if value == "auto":
        return None
    check_keys(value, "templates blocks wide view")
    style = {}
    names = value.get("templates")
    if "view" in value:
        view = value["view"]
        if not isinstance(view, str) or view not in VIEWS:
            raise Problem("請選擇模板庫中提供的整頁版面。")
        style["view"] = view
        if "templates" not in value:
            names = [VIEWS[view]["starter"]]
    names = _ids(names, PRESETS, 1, CATALOG["max"])
    available = dict.fromkeys(block for key in names for block in PRESETS[key]["blocks"])
    blocks = _ids(value.get("blocks", list(available)), available, 1, len(available))
    wide = _ids(value.get("wide", []), blocks, 0, len(blocks))
    return {"templates": names, "blocks": blocks, "wide": wide, **style}


# Recognise only explicit presentation requests. Keep "traffic", "weekly", and
# repository names inside them out of the provider and schedule parsers.
_VIEW_NAMES = {
    name.casefold(): key
    for key, item in VIEWS.items()
    for name in (item["name"], item["en"], item["title"], item["cn"], item["ja"], item["reference"], *item["inspired"])
}
_SET_NAMES = {p["name"]: key for key, p in PRESETS.items()}
_STYLE_NAMES = "|".join(map(re.escape, _VIEW_NAMES))
_OMIT = r"(?P<omit>不要|不必|不用|不想|無需|別|勿|不|don't\b|do not\b|without\b)"
_VERB = r"(?:使用|採用|參考|套用|改用|用|做成|換成|use\s+)"
_STYLE = re.compile(
    rf"(?:{_OMIT}\s*{_VERB}?|(?:^|[\s，,、。；;])(?:use\s+)?|{_VERB})\s*"
    rf"[「『“\"]?(?P<name>{_STYLE_NAMES})[」』”\"]?\s*(?:的)?(?:風格|风格|版面|樣式|样式|スタイル|レイアウト|style\b|layout\b)",
    re.IGNORECASE,
)
_SETS = re.compile(rf"(?:{_OMIT}\s*)?(?:搭配|混搭)\s*(?P<names>[^，,。；;.]+)[。. ]*$")


def _preset_name(text):
    name = text.strip(" 「」『』“”\"")
    view = _VIEW_NAMES.get(name.casefold())
    return VIEWS[view]["starter"] if view else _SET_NAMES.get(name)


def presentation(goal):
    """Separate optional visual choices before fingerprinting a monitoring task."""
    if not isinstance(goal, str) or len(goal) > 300:
        return goal, None
    parts = {}
    if mix := _SETS.search(goal):
        names = [_preset_name(s) for s in re.split("[、與和+＋]", mix["names"])]
        if all(names):
            if not mix["omit"]:
                parts["templates"] = list(dict.fromkeys(names))
            goal = goal[:mix.start()].rstrip(" ，,。；;")
    for match in reversed(list(_STYLE.finditer(goal))):
        if not match["omit"]:
            parts.setdefault("view", _VIEW_NAMES[match["name"].casefold()])
        goal = (goal[:match.start()].rstrip(" ，,；;") + " " + goal[match.end():]).strip(" ，,；;。.")
    return goal, normalize(parts) if parts else None


def parse_form(text):
    if text == "auto":
        return text
    try:
        return json.loads(text)
    except (TypeError, ValueError, RecursionError):
        raise Problem("無法讀取版面，請重新選擇模板。") from None


def automatic(roles, threshold=None, weekday=None):
    kinds = {item.get("kind") or item.get("provider") for item in roles}
    single = {"github": "repo", "gsc": "search", "ga4": "traffic"}
    if threshold is not None:
        choice = {"view": "changes", "templates": ["activity"]}
        if len(roles) > 1:
            choice = {
                "view": "growth", "templates": ["movement", "activity"],
                "blocks": ["ranks", "days", "peaks"],
            }
        return {**normalize(choice), "auto": True}
    if weekday is not None:
        name = "report"
    elif kinds and kinds <= {"instagram", "facebook", "threads", "x"}:
        name = "social"
    elif len(kinds) == 1:
        name = single.get(next(iter(kinds)), "pulse")
    else:
        name = "desk" if len(kinds) > 3 else "pulse"
    view = PRESETS[name]["view"]
    return {**normalize({"templates": [name], "view": view}), "auto": True}


def save(db, bid, value):
    selected = normalize(value)
    if selected:
        db.execute("INSERT OR REPLACE INTO board_layouts VALUES (?,?)", (bid, dump(selected)))
    else:
        db.execute("DELETE FROM board_layouts WHERE board=?", (bid,))


def stored(db, bid):
    row = db.execute("SELECT layout FROM board_layouts WHERE board=?", (bid,)).fetchone()
    return json.loads(row[0]) if row else None


def resolve(db, item):
    info = item.get("automation") or {}
    return stored(db, item["id"]) or automatic(
        info.get("roles", item["sources"]), (item.get("insights") or {}).get("drop_pct"),
        info.get("weekday")
    )
