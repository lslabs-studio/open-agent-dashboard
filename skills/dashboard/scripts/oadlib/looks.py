"""Make the interactive Studio shell portable without bundling a gallery of binaries."""

import re


def template(assets):
    studio = assets / "studio"

    def text(name):
        return (studio / name).read_text(encoding="utf-8")

    def inline_css(match):
        # The CSS already specifies system fallbacks after each optional typeface.
        css = re.sub(r"@font-face\s*\{[^}]+\}", "", text(match[1]))
        return f"<style>{css}</style>"

    def inline_js(match):
        return f"<script>{text(match[1])}</script>"

    html = re.sub(r'<link rel="stylesheet" href="/static/([\w-]+\.css)">', inline_css, text("index.html"))
    html = re.sub(r'<script src="/static/([\w-]+\.js)"></script>', inline_js, html)
    policy = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; base-uri 'none'; form-action 'none'"
    html = html.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n  <meta http-equiv="Content-Security-Policy" content="{policy}">', 1)
    data = 'window.OPEN_AGENT_DASHBOARD_PREVIEW={skill:/*DATA*/null,templates:' + text("templates.json") + '};'
    adapter = (assets / "skill.js").read_text(encoding="utf-8")
    return (html.replace("<!--SKILL-DATA-->", f"<script>{data}</script>")
            .replace("<!--SKILL-SHARE-->", '<button type="button" id="share" class="square"></button>')
            .replace("<!--SKILL-LISTS-->", '<section id="lists"></section>')
            .replace("<!--SKILL-ADAPTER-->", f"<!--SHARE-->\n<script>{adapter}</script>"))
