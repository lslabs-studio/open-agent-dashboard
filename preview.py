"""Bundle the dashboard and template gallery with local fixture data."""

import base64
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile


def bundle(boards):
    assets = Path(__file__).resolve().parent / "skills/dashboard/assets/studio"

    def text(name):
        return (assets / name).read_text(encoding="utf-8")

    def embed(file, mime):
        encoded = base64.b64encode(file.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"

    payload = {"boards": boards, "templates": json.loads(text("templates.json"))}
    payload["covers"] = {
        file.stem.removeprefix("cover-"): embed(file, "image/webp") for file in sorted(assets.glob("cover-*.webp"))
    }
    data = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    html = text("index.html")
    for name in ("style.css", "studio.css", "editions.css", "surfaces.css"):
        html = html.replace(
            f'<link rel="stylesheet" href="/static/{name}">', f"<style>{text(name)}</style>"
        )
    for font in assets.glob("*.woff2"):
        html = html.replace("/static/" + font.name, embed(font, "font/woff2"))
    for name in ("locale.js", "widgets.js", "plots.js", "editions.js", "surfaces.js", "views.js", "studio.js", "app.js"):
        prelude = f"window.OPEN_AGENT_DASHBOARD_PREVIEW={data};" if name == "widgets.js" else ""
        html = html.replace(
            f'<script src="/static/{name}"></script>', f"<script>{prelude}{text(name)}</script>"
        )
    notice = (Path(__file__).resolve().parent / "docs/FONTS.txt").read_text(encoding="utf-8")
    return html.replace("</head>", f"<!-- {notice.replace('--', '—')} -->\n</head>")


def frontend(target, boards):
    """Create an editable static distribution with local paths and portable layout recipes."""
    from board import layouts

    root = Path(__file__).resolve().parent
    assets = root / "skills/dashboard/assets/studio"
    payload = {
        "templates": layouts.CATALOG,
        "covers": {f.stem.removeprefix("cover-"): f"assets/{f.name}" for f in sorted(assets.glob("cover-*.webp"))},
    }
    html = (assets / "index.html").read_text(encoding="utf-8").replace('"/static/', '"assets/')
    html = html.replace(
        '<script src="assets/widgets.js">',
        '<script src="catalog.js"></script>\n<script src="data.js"></script>\n<script src="assets/widgets.js">',
    )
    with ZipFile(target, "w", ZIP_DEFLATED) as kit:
        kit.writestr("index.html", html.replace("<body>", '<body data-start="templates">'))
        kit.write(root / "docs/FRONTEND.md", "README.md")
        kit.write(root / "LICENSE", "LICENSE")
        kit.write(root / "docs/FONTS.txt", "FONTS.txt")
        prefix = "window.OPEN_AGENT_DASHBOARD_PREVIEW"
        kit.writestr("catalog.js", prefix + " = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n")
        kit.writestr("data.js", prefix + ".boards = " + json.dumps(boards, ensure_ascii=False, indent=2) + ";\n")
        for name in sorted(assets.iterdir()):
            path = "assets/" + name.name
            if name.suffix == ".css":
                kit.writestr(path, name.read_text(encoding="utf-8").replace("'/static/", "'./"))
            elif name.suffix in {".woff2", ".js", ".webp"}:
                kit.write(name, path)
        for key in layouts.VIEWS:
            config = layouts.normalize({"view": key})
            kit.writestr(f"layouts/{key}.json", json.dumps(config, indent=2) + "\n")
            kit.writestr(f"{key}.html", html.replace("<body>", f'<body data-initial="{key}">'))


def preview(file, gallery=None):
    from board import automation
    from board.core import Relay

    # Preview data and its temporary service token must stay out of an
    # operator's explicitly configured, persistent key store.
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, OPEN_AGENT_DASHBOARD_KEY_HOME=""):
        engine = Relay(Path(tmp), clock=lambda: datetime(2026, 12, 27, 0, 5, tzinfo=UTC))
        board = engine.read(automation.sample(engine)["id"])
    html = bundle([board])
    file.write_text(html, encoding="utf-8")
    if gallery:
        from board.layouts import VIEWS

        frontend(file.with_name("OpenAgentDashboard-Frontend.zip"), [board])
        for key, info in VIEWS.items():
            name = info["title"].replace(" ", "")
            target = file.with_name(f"OpenAgentDashboard-{name}.html")
            target.write_text(html.replace("<body>", f'<body data-initial="{key}">'), encoding="utf-8")
        gallery.write_text(html.replace("<body>", '<body data-start="templates">'), encoding="utf-8")


if __name__ == "__main__":
    preview(Path("OpenAgentDashboard-Preview.html"), Path("OpenAgentDashboard-Templates.html"))
