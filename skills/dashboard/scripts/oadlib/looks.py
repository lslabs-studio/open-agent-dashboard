"""The nine full-page layouts. Same numbers, a different way of looking at them."""

import base64
import json
from datetime import datetime

from . import store

_SAY = {
    "en": ("{} compared", "Example with made-up numbers", "{} moved the most: {:+g}%.", "Collecting the first numbers.", "{} → {} ({:+g}%)", "Not enough days to compare yet.", "Total", "Daily average", "Latest", "Read on this computer", "Received", "File on your computer"),
    "zh-TW": ("已比較 {} 項", "範例，數字是虛構的", "{} 變動最大，{:+g}%。", "正在累積第一批數字。", "{} → {}（{:+g}%）", "天數還不夠比較。", "合計", "日均", "最新", "由這台電腦讀取", "已收到", "你電腦裡的檔案"),
    "zh-CN": ("已比较 {} 项", "示例，数字是虚构的", "{} 变动最大，{:+g}%。", "正在积累第一批数字。", "{} → {}（{:+g}%）", "天数还不够比较。", "合计", "日均", "最新", "由这台电脑读取", "已收到", "你电脑里的文件"),
    "ja": ("{} 項目を比較", "見本です。数字は架空のものです", "{} の動きが最大：{:+g}%", "最初の数字を集めています。", "{} → {}（{:+g}%）", "比較できる日数がまだありません。", "合計", "1日平均", "最新", "このPCで取得", "受信済み", "このPCのファイル"),
}


def _payload(board, cards, example):
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    say = _SAY.get(board["lang"], _SAY["en"])
    metrics, checks, sources, roles = [], [], {}, []
    for card in cards:
        source, _, key = card["id"].rpartition(".")
        unit = card["unit"].replace("currency:", "")
        name = f"{card['source']} {card['name']}" if card["shared_name"] else card["name"]
        metrics.append({"id": card["id"], "source_id": source, "key": key, "label": name, "unit": unit,
                        "format": "decimal" if any(isinstance(v, float) for _, v in card["points"]) else "number",
                        "points": [{"day": d, "value": v} for d, v in card["points"]]})
        sources.setdefault(source, {"id": source, "provider": card["provider"], "kind": card["provider"], "label": card["source"], "target": card["about"],
                                    "status": "error" if card["error"] and card["error"] != "waiting" else "ok", "last_success": card["at"] or now,
                                    "last_error": None, "next_run": None, "interval_minutes": 1440, "daily_at": None, "expected_day": card["end"]})
        compared = card["change"] is not None
        size = board.get("window", 7)
        end = card["end"] or now[:10]
        checks.append({"timezone": "", "latest_day": card["end"], "expected_day": card["end"], "start": _back(end, size - 1), "end": end,
                       "previous_start": _back(end, 2 * size - 1), "previous_end": _back(end, size), "source_id": source, "metric_id": card["id"],
                       "label": name, "source_label": card["source"], "unit": unit,
                       "aggregation": {"sum": say[6], "level": say[8], "entry": say[8]}.get(card["basis"], say[7]), "current": card["value"], "previous": card["previous"],
                       "change_pct": card["change"], "good": card["good"], "missing_days": [], "status": ("alert" if card["alert"] else "ok") if compared else "no_baseline",
                       "reason": say[4].format(f"{card['previous']:,}", f"{card['value']:,}", card["change"]) if compared else say[5], "action": ""})
    for item in sources.values():
        roles.append({"kind": item["kind"], "label": item["label"], "metrics": [], "preferred": "", "target": item["target"], "source_id": item["id"],
                      "agent": say[9], "driver": "native", "status": say[10], "bound": True, "cycles": 0, "automatic": True, "ready": True, "reason": "",
                      "latest_day": item["expected_day"], "next_run": None, "recommendation": {"alternatives": [], "name": item["label"], "reason": ""}})
    moved = [c for c in checks if c["change_pct"] is not None]
    top = max(moved, key=lambda c: abs(c["change_pct"]), default=None)
    title = board["title"] + (f" · {say[1]}" if example else "")
    return {"id": "0" * 24, "title": title, "goal": board.get("question", ""), "timezone": "", "demo": False, "updated_at": now,
            "metrics": metrics, "sources": list(sources.values()),
            "automation": {"reusable": 0, "version": 1, "state": "", "ready": len(roles), "total": len(roles), "verified": False, "paused": False,
                           "daily_at": None, "weekday": None, "warnings": [], "roles": roles, "delivery": "", "channel": "off", "notify": False,
                           "digest": False, "period": now[:10], "next_run": None},
            "insights": {"headline": say[0].format(len(moved)) if moved else say[3], "summary": say[2].format(top["label"], top["change_pct"]) if top else "",
                         "checks": checks, "window_days": board.get("window", 7), "drop_pct": board.get("alert"),
                         "alert_count": sum(c["status"] == "alert" for c in checks)},
            "layout": {"templates": ["movement", "activity"], "blocks": ["ranks", "days", "peaks"], "wide": [], "view": board["look"], "auto": False}}


def _back(day, count):
    from datetime import date, timedelta
    return (date.fromisoformat(day) - timedelta(days=count)).isoformat()


def render(board, cards, example=False):
    assets = store.SKILL / "assets" / "studio"

    def text(name):
        return (assets / name).read_text(encoding="utf-8")

    def embed(file, mime):
        return f"data:{mime};base64," + base64.b64encode(file.read_bytes()).decode("ascii")

    lang = board["lang"] if board["lang"] in _SAY else "en"  # The studio looks come in four languages.
    payload = {"boards": [_payload(board, cards, example)], "templates": json.loads(text("templates.json")),
               "mode": _SAY[lang][1 if example else 11],
               "covers": {f.stem[len("cover-"):]: embed(f, "image/webp") for f in sorted(assets.glob(f"cover-*-{lang}.webp"))}}
    data = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    html = text("index.html")
    for name in ("style.css", "studio.css", "editions.css", "surfaces.css"):
        html = html.replace(f'<link rel="stylesheet" href="/static/{name}">', f"<style>{text(name)}</style>")
    for font in assets.glob("*.woff2"):
        html = html.replace("/static/" + font.name, embed(font, "font/woff2"))
    for name in ("locale.js", "widgets.js", "plots.js", "editions.js", "surfaces.js", "views.js", "studio.js", "app.js"):
        prelude = f"window.OPEN_AGENT_DASHBOARD_PREVIEW={data};" if name == "widgets.js" else ""
        html = html.replace(f'<script src="/static/{name}"></script>', f"<script>{prelude}{text(name)}</script>")
    policy = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; font-src data:"
    html = html.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n  <meta http-equiv="Content-Security-Policy" content="{policy}">', 1)
    if not example:  # The daily refresh writes a new file. An open page picks it up by itself.
        html = html.replace("</body>", "<script>setInterval(()=>location.reload(),9e5)</script>\n</body>")
    html = html.replace("</head>", f"<!-- {text('FONTS.txt').replace('--', '—')} -->\n</head>")
    return html.replace("<body>", f'<body data-initial="{board["look"]}" data-lang="{lang}">')
