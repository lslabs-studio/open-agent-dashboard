"""Server-rendered local setup. Links and actions are issued by the loopback service."""

from dataclasses import dataclass
from html import escape
from urllib.parse import urlsplit

from .core import REOPEN
from .spec import dump

_CSS = """
*{box-sizing:border-box}
:root{--ink:#14223c;--muted:#596b82;--line:#dfe6ef;--blue:#2353d8;--teal:#057363;
--wash:#f5f7fb;--white:#fff;--tint:#eff4ff;--warning:#924800;--problem:#ae353a;
color-scheme:light dark;color:var(--ink);background:var(--wash);font-variant-numeric:tabular-nums;
font:15px/1.6 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif}
@media(prefers-color-scheme:dark){
 :root{--ink:#eff4ff;--muted:#adbdd6;--line:#34465f;--blue:#96bbff;--teal:#66ddc2;
 --wash:#101927;--white:#182438;--tint:#203455;--problem:#ff9899;--warning:#ffc07c}
}
body,h1,h2,h3,p{margin:0}
body{overflow-wrap:anywhere}
header{background:var(--white);border-bottom:1px solid var(--line)}
.wrap{width:min(760px,92%);margin:auto}
.bar,.row,.actions,.brand{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.bar,.row{justify-content:space-between}
.bar{min-height:68px;padding:8px 0;color:var(--muted);font-size:14px}
.brand{font:750 24px/1.1 Arial,sans-serif;letter-spacing:-.95px;color:var(--ink);gap:10px}
.brand:hover{text-decoration:none}
.brand span{border-left:1px solid var(--line);padding-left:14px;margin-left:4px;font:550 14px/1 Arial,sans-serif;letter-spacing:-.25px;color:var(--muted)}
main.wrap{padding:44px 0 max(40px,env(safe-area-inset-bottom))}
h1{font-size:clamp(24px,4vw,30px);letter-spacing:-.8px;line-height:1.4;text-wrap:balance}
h2{font-size:18px}
h3{font-size:16px}
p,.meta,footer{font-size:14px;color:var(--muted);text-wrap:pretty}
p{margin-top:5px}
section{background:var(--white);border:1px solid var(--line);border-radius:16px;
padding:20px 24px;margin:20px 0;box-shadow:0 2px 4px #152c5004}
article{border-top:1px solid var(--line);margin-top:16px;padding-top:16px}
.row>div:first-child{flex:1 1 210px;min-width:0}
a,button,summary{cursor:pointer;font:inherit;color:var(--blue);font-weight:600;text-underline-offset:4px}
a{text-decoration:none}
a:hover,summary:hover{text-decoration:underline}
button,.button{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:8px 15px;
background:var(--white);border:1px solid var(--line);border-radius:8px;font-size:14px;text-align:center}
button:hover,.button:hover{border-color:var(--blue);text-decoration:none;background:var(--tint)}
.primary,.primary:hover{background:var(--blue);color:var(--white);border-color:var(--blue)}
.primary:hover{filter:brightness(.92)}
.danger{color:var(--problem)}
:focus-visible{outline:3px solid var(--blue);outline-offset:3px}
label{display:block;font-weight:600}
input,select,textarea{color:var(--ink);background:var(--white);font:inherit;font-size:16px;line-height:1.5;
width:100%;min-width:0;padding:10px 12px;border:1px solid var(--muted);border-radius:8px;margin-top:6px}
::placeholder{color:var(--muted);opacity:1}
textarea{resize:vertical;display:block;min-height:88px;font-weight:400}
.check{display:flex;gap:10px;align-items:flex-start;font-weight:400}
input[type=checkbox]{width:18px;height:18px;flex:none;margin:3px 0 0;accent-color:var(--blue)}
.fields{display:grid;gap:14px;justify-items:start}
.fields>*{max-width:100%;min-width:0}
.fields label{width:100%;font-size:14px}
.fields p{margin:0}
summary{padding:10px 0;min-height:44px;font-size:14px}
summary.button{list-style:none}
summary.button::-webkit-details-marker{display:none}
summary.button:after{content:"";width:6px;height:6px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg);margin:-4px 2px 0 12px}
details[open]>summary.button:after{transform:rotate(225deg);margin-top:3px}
.inset{padding:12px 16px;background:var(--wash);border-radius:10px;margin:8px 0}
.inset details+details{border-top:1px solid var(--line)}
.inset .fields{padding:4px 0 12px}
.state{font-weight:600;font-size:13px}
.warn{color:var(--warning)}
.good{color:var(--teal)}
.space{margin-top:14px}
.compose{flex-direction:row-reverse}
.board-label{font-weight:600}
footer{margin-top:20px}
@media(max-width:560px){
 .bar{min-height:58px;gap:8px}.bar .button{padding-inline:8px}
 .brand{display:grid;grid-template-columns:auto 1fr;gap:2px 8px;font-size:clamp(16px,5vw,17px);letter-spacing:-.55px}
 .brand span{margin:0;padding:0;border:0;font-size:11px}.brand svg{grid-row:span 2;width:29px;height:29px}
 main.wrap{padding-top:26px}section{padding:16px;margin:16px 0}.inset{padding:8px 12px}
 .row{gap:8px}.actions{gap:8px}.bar,.meta,footer{font-size:13px}
 .row>div:first-child{flex-basis:165px}.compose{flex-direction:column;align-items:stretch}
 .compose button{width:100%}
}
"""
_LOGO = """<a class="brand" href="/home" title="回首頁"><svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
<rect width="32" height="32" rx="9" fill="#2454e7"/><path d="M7 21 14 9h7L14 21Z" fill="#fff"/>
<path d="m16.5 23 5-9 3.5 6-1.8 3Z" fill="#9cfff0"/></svg>OpenAgent Dashboard <span>LS-Labs</span></a>"""


@dataclass(frozen=True)
class PageFrame:
    """The wizard adds progress and navigation around the same page content."""

    lead: str = ""
    style: str = ""
    shell: str = ""
    after: str = ""

    def render(self, title, nav, body, *, studio=False, translate=False):
        """Credential pages stay script-free unless a page opts into interactive controls."""
        assets = """<link rel="stylesheet" href="/static/studio.css">
<script src="/static/locale.js" defer></script>""" if studio or translate else ""
        if studio:
            assets += """
<script src="/static/widgets.js" defer></script><script src="/static/studio.js" defer></script>"""
        if translate:
            nav = f'<div class="actions"><span class="local-label">{escape(nav)}</span><span id="language"></span></div>'
        marker = (" data-translate" if translate else "") + (f' class="{self.shell}"' if self.shell else "")
        return f"""<!doctype html><html lang="zh-Hant-TW"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="same-origin"><title>{escape(title)} · OpenAgent Dashboard</title>
<style>{_CSS}{self.style}</style>{assets}
</head><body{marker}><header><div class="wrap bar">{_LOGO}{nav}</div></header>
<main class="wrap">{self.lead}<h1>{escape(title)}</h1>{body}</main>{self.after}</body></html>"""


def _url(value):
    parts = urlsplit(value)
    if not (
        (
            parts.scheme == "http"
            and parts.hostname == "127.0.0.1"
            and not parts.username
        )
        or (not parts.netloc and value.startswith("/") and not value.startswith("//"))
    ):
        raise ValueError("OpenAgent Dashboard 只接受本機連結。")
    if "\\" in value or any(c.isspace() or ord(c) < 32 for c in value):
        raise ValueError("連結格式錯誤。")
    return escape(value)


def _form(endpoint, label, fields="", style="", **hidden):
    inputs = "".join(
        f'<input type="hidden" name="{k}" value="{escape(v)}">'
        for k, v in hidden.items()
    )
    return (
        f'<form method="post" action="{_url(endpoint)}" autocomplete="off">'
        f'<div class="fields">{inputs}{fields}<button class="{style}">{escape(label)}</button>'
        "</div></form>"
    )


def _entry(index, board):
    demo = board.get("demo")
    title = escape(board["title"])
    # The built-in sample has a translated title. Never translate the owner's own.
    label = (
        f"<span>{title}</span><span>（示範）</span>" if demo else f"<span data-user>{title}</span>"
    )
    settings = ""
    if not demo and board.get("setup_url"):
        linked, total = board.get("progress", (0, 0))
        unfinished = linked < total
        if unfinished:
            label += f'<span class="meta"> · <span>已連結</span> {linked}/{total}</span>'
        settings = (
            f'<a class="button{" primary" if unfinished else ""}" href="{_url(board["setup_url"])}" '
            f'id="manage-{index}" aria-labelledby="manage-{index} board-{index}">'
            f'{"繼續設定" if unfinished else "看板設定"}</a>'
        )
    return (
        f'<article class="row"><div class="board-label" id="board-{index}">{label}</div>'
        f'<div class="actions"><a class="button" href="{_url(board["url"])}" id="open-{index}" '
        f'aria-labelledby="open-{index} board-{index}">'
        f"查看看板</a>{settings}</div></article>"
    )


def welcome(action: str, boards: list[dict], goal: str = "", problem: str = "") -> str:
    """No sign-in is necessary to describe a goal or view a local example."""
    existing = ""
    if boards:
        existing = (
            '<section id="mine"><h2>我的看板</h2>'
            + "".join(_entry(i, board) for i, board in enumerate(boards))
            + "</section>"
        )
    alert = f'<p id="problem" class="problem" role="alert" data-user>{escape(problem)}</p>' if problem else ""
    described = "problem hint" if problem else "hint"
    body = f"""<p class="intro-copy">寫下想看的數字和更新時間，建立看板後再逐一連結資料。</p>
<div class="goal-examples" aria-label="填入範例">
<button hidden type="button" class="goal-example" data-goal="每天早上八點看維基百科「人工智慧」和「機器學習」的瀏覽量"><span>話題熱度</span><small>免登入，最多 60 天走勢</small></button>
<button hidden type="button" class="goal-example" data-goal="每天早上八點看 npm react 和 vue 的下載量，還有 GitHub facebook/react 的星數"><span>開源專案</span><small>免登入，讀取公開數據</small></button>
<button hidden type="button" class="goal-example" data-goal="每天早上八點追蹤搜尋點擊，週比下降 20% 通知我，用數據週報版面"><span>搜尋週報</span><small>需要 Google 帳號或報表檔</small></button>
<button hidden type="button" class="goal-example" data-goal="每天早上八點看 Instagram、Threads 和 X 的瀏覽量，用 Grafana 風格，搭配社群對照和活躍日曆"><span>社群追蹤</span><small>需要 AI 助理帳號或報表檔</small></button>
</div>
<section class="goal-box"><form id="create" method="post" autocomplete="off" action="{_url(action)}">
<label for="goal">追蹤需求</label>
<textarea id="goal" name="goal" rows="2" maxlength="300" required aria-describedby="{described}"
placeholder="每天早上八點追蹤搜尋點擊和 Instagram 瀏覽量，比上週少兩成就提醒我。">{escape(goal)}</textarea>
{alert}<p id="hint">免登入：維基百科、npm、PyPI、公開 GitHub。需要連結：Google 搜尋、GA4、Instagram、Facebook、Threads、X。請勿填入密碼或金鑰。</p>
<input type="hidden" name="layout" id="chosen-layout" value=""><input type="hidden" name="timezone" id="timezone" value="">
</form><div class="row space compose"><button form="create" class="primary">建立看板</button>
{_form(action, "先看示範", action="sample")}</div></section>
{existing}<div id="template-gallery" hidden></div>
<footer>關閉此頁後，看板仍會在這台電腦上更新。電腦休眠或服務停止時，更新會暫停。</footer>"""
    return PageFrame().render("想追蹤什麼？", "本機版", body, studio=True, translate=True)


def locked_home() -> str:
    """Shown to a browser holding only a board or setup link."""
    reopen, elsewhere = REOPEN.split("。", 1)
    body = f"""<section><p>首頁可以建立和管理看板，需要從這台電腦的啟動程式開啟。</p>
<p>{reopen}。</p><p>{elsewhere}</p></section>"""
    return PageFrame().render("從這台電腦開啟首頁", "本機版", body, translate=True)


def layout_editor(endpoint, board):
    style = escape(dump(board["layout"]))
    body = f"""<p>版面預覽使用示範資料。只變更顯示，不會更改排程或授權。</p>
<form method="post" id="layout-editor" data-style="{style}" action="{_url(endpoint)}" hidden>
<input type="hidden" name="action" value="layout"><input type="hidden" name="layout" id="chosen-layout"></form>
{_form(endpoint, "返回管理連線", action="cancel")}"""
    return PageFrame().render(board["title"], "共用版面", body, studio=True)


def _input(key, label, hint="", kind="text", pattern=None):
    constraint = f' pattern="{escape(pattern)}"' if pattern else ""
    return (
        f'<label>{escape(label)}<input type="{kind}" name="{key}" required{constraint} '
        f'placeholder="{escape(hint)}" autocomplete="off" spellcheck="false"></label>'
    )


def _consent(key, text):
    return (
        f'<label class="check"><input type="checkbox" name="{key}" value="yes" required>'
        f"{escape(text)}</label>"
    )


def _drawer(label, content):
    return f"<details><summary>{escape(label)}</summary>{content}</details>"
