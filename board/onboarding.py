"""Server-rendered local setup. Links and actions are issued by the loopback service."""

import re
from html import escape
from urllib.parse import urlsplit

from .core import REOPEN
from .planner import SOCIAL_FIELDS
from .spec import BUILTIN, dump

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
.agent{margin-top:12px}
.personal>summary{display:flex;align-items:center;gap:12px;list-style:none;font-size:15px}
.personal>summary::-webkit-details-marker{display:none}
.personal>summary span:first-child{flex:none}
.personal>summary .meta{margin-left:auto;text-align:right;font-weight:400}
.personal>summary:after{content:"";flex:none;width:6px;height:6px;border:solid currentColor;
border-width:0 2px 2px 0;transform:rotate(45deg);margin:-4px 4px 0 0}
.personal[open]>summary:after{transform:rotate(225deg);margin-top:3px}
.agent+.agent{border-top:1px solid var(--line);padding-top:10px;margin-top:4px}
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
/* Keep credential pages script-free. A source counts only after it is ready. */
main:has(.setup-state){padding-top:32px}
body:has(.setup-state) .wrap{width:min(900px,92%)}
body:has(.setup-state) .brand{font-size:19px;letter-spacing:-.6px}
body:has(.setup-state) .bar .button{border-radius:10px;background:var(--ink);border-color:var(--ink);color:var(--white);font-size:13px}
body:has(.setup-state) section{border-radius:18px;box-shadow:0 4px 15px #222d4d05}
body:has(.setup-state) .state{font-size:12px;padding:4px 10px;border-radius:7px;background:var(--wash)}
.setup-state{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:20px;padding:18px 22px;
 background:radial-gradient(ellipse 57% 130% at 95% 10%,#5361cc,transparent 99%),linear-gradient(125deg,#14203e,#283b82);
 color:#f7f9ff;border-radius:16px}
.setup-state .info{display:grid;gap:4px;flex:1;min-width:0}
.setup-state small{color:#c6d6f9;font-weight:400;letter-spacing:.3px;font-size:12px}
.setup-state b{font-size:16px}
.setup-state button{font-size:13px;min-height:44px;background:#12152640;color:#fff;border-color:#edf0ff4f;border-radius:9px}
.setup-state button:hover{background:#1215266b}
.setup-dial{width:61px;flex:none;aspect-ratio:1;border-radius:50%;display:grid;place-items:center;
 background:conic-gradient(#78ffe1 var(--rate),#d9e1ff36 var(--rate))}
.setup-dial strong{width:84%;aspect-ratio:1;text-align:center;border-radius:50%;display:grid;place-items:center;
 background:#1b284f;font:600 14px/1 Arial,sans-serif}
.personal>summary{font-size:15px;color:var(--ink);padding-block:12px}
.personal>summary:hover{text-decoration:none;color:var(--blue)}
.personal>summary .monogram{display:grid;place-items:center;width:36px;aspect-ratio:1;flex:none;border-radius:11px;
  font:700 17px Arial,sans-serif;color:#213954;background:#c3efeb}
.personal[data-brand="Muse"] .monogram{color:#402785;background:#e5d9ff}
.personal[data-brand="Grok Bot"] .monogram{color:#fff;background:#222536}
.personal>summary .meta{font-size:13px}
.personal[open]>summary .meta{color:var(--teal)}
.agent+.agent:has(.personal){padding-top:0;margin-top:0}
.personal .inset{margin-top:0}
main:has(.setup-state) summary.button{border-radius:9px}
main:has(.setup-state) footer{font-size:13px}
@media(max-width:650px){
 .setup-state{display:grid;grid-template-columns:auto 1fr;gap:10px 13px;padding:14px}
 .setup-state .info{gap:0}
 .setup-state b{font-size:14px}
 .setup-state form{grid-column:1/-1}
 .setup-state button{width:100%}
 .setup-dial{width:55px}
 body:has(.setup-state) .brand{font-size:16px}
 body:has(.setup-state) .personal>summary{gap:8px;font-size:13px}
 .personal>summary .monogram{width:29px;font-size:15px;border-radius:9px}
 .personal>summary span:nth-child(2){flex-shrink:0}
 .personal>summary .meta{font-size:12px}
}
@media(max-width:365px){
 body:has(.setup-state) .brand{font-size:14px}
 body:has(.setup-state) .wrap{width:94%}
 body:has(.setup-state) .bar .button{font-size:12px}
}
"""
_LOGO = """<a class="brand" href="/home" title="回首頁"><svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
<rect width="32" height="32" rx="9" fill="#2454e7"/><path d="M7 21 14 9h7L14 21Z" fill="#fff"/>
<path d="m16.5 23 5-9 3.5 6-1.8 3Z" fill="#9cfff0"/></svg>OpenAgent Dashboard <span>LS-Labs</span></a>"""


def _page(title, nav, body, studio=False, translate=False):
    """Pages marked translate offer the language menu. Credential pages stay script-free."""
    assets = """<link rel="stylesheet" href="/static/studio.css">
<script src="/static/locale.js" defer></script>""" if studio or translate else ""
    if studio:
        assets += """
<script src="/static/widgets.js" defer></script><script src="/static/studio.js" defer></script>"""
    if translate:
        nav = f'<div class="actions"><span class="local-label">{escape(nav)}</span><span id="language"></span></div>'
    marker = " data-translate" if translate else ""
    return f"""<!doctype html><html lang="zh-Hant-TW"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="same-origin"><title>{escape(title)} · OpenAgent Dashboard</title>
<style>{_CSS}</style>{assets}
</head><body{marker}><header><div class="wrap bar">{_LOGO}{nav}</div></header>
<main class="wrap"><h1>{escape(title)}</h1>{body}</main></body></html>"""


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
        settings = (
            f'<a class="button" href="{_url(board["setup_url"])}" '
            f'id="manage-{index}" aria-labelledby="manage-{index} board-{index}">管理連線</a>'
        )
    return (
        f'<article class="row"><div class="board-label" id="board-{index}">{label}</div>'
        f'<div class="actions"><a class="button" href="{_url(board["url"])}" id="open-{index}" '
        f'aria-labelledby="open-{index} board-{index}">'
        f"查看看板</a>{settings}</div></article>"
    )


def welcome(action: str, boards: list[dict]) -> str:
    """No sign-in is necessary to describe a goal or view a local example."""
    existing = ""
    if boards:
        existing = (
            "<section><h2>我的看板</h2>"
            + "".join(_entry(i, board) for i, board in enumerate(boards))
            + "</section>"
        )
    body = f"""<p class="intro-copy">說明想看的數字和時間。系統會安排 Agent 分工、建立看板，再帶你完成授權。</p>
<div class="goal-examples" aria-label="填入範例">
<button hidden type="button" class="goal-example" data-goal="每天早上八點追蹤搜尋點擊，週比下降 20% 通知我，用數據週報版面">搜尋週報</button>
<button hidden type="button" class="goal-example" data-goal="每天早上八點看 Instagram、Threads 和 X 的瀏覽量，用 Grafana 風格，搭配社群對照和活躍日曆">社群追蹤</button>
<button hidden type="button" class="goal-example" data-goal="每天八點看 GitHub supabase/supabase 的星數">GitHub</button>
</div>
<section class="goal-box"><form id="create" method="post" autocomplete="off" action="{_url(action)}">
<label for="goal">追蹤需求</label>
<textarea id="goal" name="goal" rows="2" maxlength="300" required aria-describedby="hint"
placeholder="每天早上八點追蹤搜尋點擊和 Instagram 瀏覽量，比上週少兩成就提醒我。"></textarea>
<p id="hint">支援 Google 搜尋、GA4、公開 GitHub 專案、Instagram、Facebook、Threads 和 X。請勿填入密碼或金鑰。</p>
<input type="hidden" name="layout" id="chosen-layout" value="">
</form><div class="row space compose"><button form="create" class="primary">建立看板</button>
{_form(action, "先看示範", action="sample")}</div></section>
<div id="template-gallery" hidden></div>{existing}
<footer>關閉此頁後，看板仍會在這台電腦上更新。電腦休眠或服務停止時，更新會暫停。</footer>"""
    return _page("想追蹤什麼？", "本機版", body, studio=True, translate=True)


def locked_home() -> str:
    """Shown to a browser holding only a board or setup link."""
    reopen, elsewhere = REOPEN.split("。", 1)
    body = f"""<section><p>首頁可以建立和管理看板，需要從這台電腦的啟動程式開啟。</p>
<p>{reopen}。</p><p>{elsewhere}</p></section>"""
    return _page("從這台電腦開啟首頁", "本機版", body, translate=True)


def layout_editor(endpoint, board):
    style = escape(dump(board["layout"]))
    body = f"""<p>版面預覽使用示範資料。只變更顯示，不會更改排程或授權。</p>
<form method="post" id="layout-editor" data-style="{style}" action="{_url(endpoint)}" hidden>
<input type="hidden" name="action" value="layout"><input type="hidden" name="layout" id="chosen-layout"></form>
{_form(endpoint, "返回管理連線", action="cancel")}"""
    return _page(board["title"], "共用版面", body, studio=True)


def _input(key, label, hint="", kind="text", pattern=None):
    constraint = f' pattern="{escape(pattern)}"' if pattern else ""
    return (
        f'<label>{escape(label)}<input type="{kind}" name="{key}" required{constraint} '
        f'placeholder="{escape(hint)}" autocomplete="off" spellcheck="false"></label>'
    )


def _fee(name):
    return (
        f'<label class="check"><input type="checkbox" name="allow_cost" value="yes" required>'
        f"我同意 OpenAgent Dashboard 定期把平台、追蹤對象、日期和指標欄位交給 {name}，並使用該帳號的額度。</label>"
    )


def _github(preferred):
    names = (
        (preferred,)
        if preferred
        else ("Muse", "Grok Bot", "Dots", "Claude Cowork", "其他")
    )
    choices = "".join(
        f"<option{' selected' if name == preferred else ''}>{escape(name)}</option>"
        for name in names
    )
    return (
        "<p>原 Agent 須已排程把日報寫進私人儲存庫。請提供只限該庫、Contents 唯讀的權杖。"
        "舊資料會留在 Git 歷史中。</p>"
        f'<label>提供日報的 Agent<select name="name" required><option value="">請選擇</option>{choices}</select></label>'
        + _input("repo", "GitHub 日報位置", "owner/repo/dashboard/social.json")
        + _input("read_token", "GitHub 唯讀權杖", kind="password")
    )


def _address(hermes=False):
    return _input("url", "本機服務網址", "http://127.0.0.1:8801", "url") + _input(
        "token", "Hermes API 金鑰" if hermes else "配對金鑰", kind="password"
    )


def _provider_fields(provider, preferred):
    if provider == "github_report":
        return _github(preferred)
    if provider == "perplexity":
        return (
            "<p>接著前往 Perplexity 授權。Computer 會嘗試從已連線的來源取得彙總資料，"
            "能否讀取所需指標，要等第一次執行才能確認。</p>"
            + _fee("Perplexity Computer")
        )
    if provider == "csv":
        return (
            "<p>只讀取這個來源的檔案。請讓提供資料的程式持續更新同一個檔案，"
            "包含日期和上述指標欄位。</p>"
            + _input("path", "本機 CSV 完整路徑", r"C:\Reports\social.csv")
        )
    if provider == "local":
        return (
            "<p>僅限這台電腦上支援 OpenAgent Dashboard 派工的服務。預設只交付這個來源的工作。</p>"
            + _address()
            + '<label class="check"><input type="checkbox" name="multi" value="yes">'
            "也允許這個 Agent 處理同一張看板上其他符合條件的來源。</label>"
        )
    return _address(hermes=True) + _fee("Hermes Agent")


_MAIL_HELP = {
    "Muse": "https://www.meta.com/help/superintelligence/1149305437517250/",
    "Dots": "https://help.openai.com/en/articles/20001732-set-up-and-use-your-dots-email",
}
_GROK_LINK = re.compile(
    r"grokbot://app/v1/prompt\?text=(?:[A-Za-z0-9._~+/-]|%[0-9a-fA-F]{2})+"
)


def _consent(key, text):
    return (
        f'<label class="check"><input type="checkbox" name="{key}" value="yes" required>'
        f"{escape(text)}</label>"
    )


def _connect_gmail(action, ready):
    backup = (
        '<p>若這台電腦無法使用 Google 登入，可從 <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener noreferrer">Google 帳戶</a>取得應用程式密碼。這會授予較廣的信箱權限。'
        "請開啟兩步驟驗證，為 OpenAgent Dashboard 建立專用密碼。請勿輸入 Google 帳號的一般密碼。</p>"
        + _input("address", "本人的 Gmail 地址", "yourname@gmail.com", kind="email")
        + _input(
            "app_password",
            "應用程式密碼（16 個小寫英文字母）",
            kind="password",
            pattern="[a-z]{16}|[a-z]{4}(?: [a-z]{4}){3}",
        )
        + _consent(
            "confirm",
            "我確認這是本人的非共用信箱，並同意 OpenAgent Dashboard 存取信箱以寄送任務和讀取回覆。",
        )
    )
    google = ""
    if ready:
        google = _form(
            action,
            "連結 Gmail",
            "<p>Google 會要求寄信及讀取整個信箱的權限。OpenAgent Dashboard 只用這些權限寄送任務和查收對應的回信。"
            "連結後再指定收件人，這一步不會寄信。</p>",
            "primary",
            action="gmail",
        )
    else:
        google = "<p>這台電腦尚未設定 Google 登入。請先設定 Gmail OAuth，或使用下方的備用方式。</p>"
    return google + _drawer(
        "進階選項 · 使用 Gmail 應用程式密碼",
        _form(action, "以應用程式密碼連結 Gmail", backup, action="gmail_app"),
    )


def _manage_gmail(action, mailbox):
    address = escape(mailbox["address"])
    mode = "應用程式密碼" if mailbox.get("mode") == "gmail_app" else "Google 登入"
    fields = (
        f"<p>這會解除這台電腦上的 Gmail 連線（{mode}），影響 {int(mailbox.get('boards', 0))} 張看板。如需撤銷權限，請到 Google 帳戶設定操作。</p>"
        + _consent("confirm", "我同意解除本機連線，停止所有看板中使用這個信箱的工作。")
    )
    return f"<p>寄件信箱 · {address}</p>" + _drawer(
        "管理這台電腦的 Gmail 連線",
        _form(
            action, "解除 Gmail 並停止相關工作", fields, "danger", action="forget_gmail"
        ),
    )


def _mail_fields(action, brand, mailbox):
    muse = brand == "Muse"
    requirement = (
        "請先在 Muse 驗證只有你能使用的寄件信箱。"
        if muse
        else "請用與 ChatGPT 帳號相同的寄件地址。"
    )
    help_link = (
        f'<a href="{_MAIL_HELP[brand]}" target="_blank" rel="noopener noreferrer">'
        f"如何取得 {brand} 的專屬地址</a>"
    )
    intro = f"<p>{requirement}請勿使用共用信箱。{help_link}</p>"
    if mailbox and mailbox.get("mode") == "broken":
        return intro + "<p>請先解除失效的信箱連線再重新授權。</p>"
    if not mailbox:
        return intro + "<p>請先在下方連結本人 Gmail，再填寫專屬地址並確認寄送。</p>"
    confirmation = (
        "我已在 Muse 驗證本人的非共用寄件地址。"
        if muse
        else "我的非共用寄件地址與 ChatGPT 帳號相符。僅限帳號及工作區允許以程式處理本人報表回信的情況。"
    )
    hint = "yourname@muse.ai" if muse else "yourname@dotmail.com"
    saved = escape(mailbox.get("saved", {}).get(brand, ""))
    fields = (
        intro
        + f'<label>我的 {brand} 專屬收件地址<input type="email" name="recipient" autocomplete="off" spellcheck="false" required placeholder="{hint}" value="{saved}"></label>'
        + _consent(
            "allow_cost",
            confirmation
            + f"我確認收件地址屬於自己的 {brand}，同意 OpenAgent Dashboard 僅就上列來源定期寄送任務並使用帳號額度。",
        )
        + "<p>信中會列出平台、追蹤對象、日期和指標。原平台可能逐次要求核准，收到首份有效回覆後才能驗證連線。</p>"
    )
    return _form(
        action,
        f"授權寄信給 {brand}",
        fields,
        "primary",
        action="mail_agent",
        brand=brand,
    )


def _grok_fields(action):
    consent = _consent(
        "allow_cost",
        "我同意把上述來源、追蹤對象、日期、指標和交件位置交給 Grok Bot，並使用帳號額度。",
    )
    drive = (
        "<p>請指定已同步到這台電腦的私人 Google Drive 資料夾。Grok Bot 需要能在雲端寫入該資料夾。</p>"
        + _input("folder", "本機鏡像資料夾的完整路徑", r"C:\Drive\OpenAgentDashboard")
        + consent
    )
    repo = (
        "<p>請讓 Grok Bot 能寫入此私人儲存庫。OpenAgent Dashboard 只需限該庫的 Contents 唯讀權杖。歷史報表會保留在 Git 中。</p>"
        + _input("repo", "GitHub 私人儲存庫", "owner/repo")
        + _input("read_token", "GitHub 唯讀權杖", kind="password")
        + consent
    )
    return (
        "<p>請先在 Grok Bot 授權資料來源和交件位置。選擇收件方式後，系統會預填試跑與排程。"
        "請在原 App 檢查後按一次送出，並依平台要求核准。</p>"
        + _drawer(
            "用 Google Drive 收件",
            _form(action, "使用 Drive 建立連結", drive, "primary", action="grok"),
        )
        + _drawer(
            "用 GitHub 收件",
            _form(action, "使用 GitHub 建立連結", repo, "primary", action="grok"),
        )
    )


def _grok_controls(item):
    # The owner opens a prefilled action explicitly. Never print the underlying command.
    links = {}
    for title, link in item.get("buttons", ()):
        if isinstance(link, str) and _GROK_LINK.fullmatch(link):
            links[link] = title
    main = item.get("link")
    if isinstance(main, str) and _GROK_LINK.fullmatch(main):
        links = {main: "在 Grok Bot 試跑並設定排程", **links}
    if not links:
        return '<p class="warn">無法開啟 Grok Bot，請重新取得看板的設定連結。</p>'
    buttons = "".join(
        f'<a class="button{" primary" if link == main else ""}" rel="noreferrer" '
        f'href="{escape(link)}">{escape(title)}</a>'
        for link, title in links.items()
    )
    return (
        f"<h3>Grok Bot · {escape(item['label'])}</h3>"
        "<p>請到 Grok Bot 確認預填內容並送出，依原平台要求核准。暫停本機看板或解除連線不會停止原平台的排程。</p>"
        f'<div class="actions space">{buttons}</div>'
    )


def _personal(action, roles, personal):
    if not personal:
        return ""
    available = personal.get("available", {})
    mailbox = personal.get("mailbox")
    grok = personal.get("grok") or []
    priority = [
        role.get("preferred") or role.get("agent")
        for role in roles
        if not role.get("bound")
    ]
    brands = dict.fromkeys([*priority, "Muse", "Dots", "Grok Bot"])
    rows = []
    needs_gmail = False
    for item in grok:
        rows.append(_grok_controls(item))
    for brand in brands:
        sources = available.get(brand)
        if not sources:
            continue
        if brand in _MAIL_HELP:
            needs_gmail = True
            fields = _mail_fields(action, brand, mailbox)
        elif brand == "Grok Bot":
            sources = sources[:1]
            fields = _grok_fields(action)
        else:
            continue
        labels = escape("、".join(sources))
        rows.append(
            f'<details class="personal" data-brand="{escape(brand)}"><summary>'
            f'<span class="monogram" aria-hidden="true">{escape(brand[0])}</span><span>連結 {escape(brand)}</span>'
            f'<span class="meta">{labels}</span></summary><div class="inset">{fields}</div></details>'
        )
    if mailbox:
        rows.append(_manage_gmail(action, mailbox))
    elif needs_gmail:
        rows.append(_connect_gmail(action, personal.get("gmail_ready")))
    if not rows:
        return ""
    return (
        "<section><h2>連結 Personal Agent</h2>"
        + "".join(f'<div class="agent">{item}</div>' for item in rows)
        + "</section>"
    )


def _shortcuts(action, roles, sources, options):
    shortcuts = []
    count = options.get("reusable", 0)
    if count > 0:
        note = "<p>沿用本機相符帳號及指標，不額外調用原服務。</p>"
        shortcuts.append(
            _form(
                action,
                f"沿用已驗證的連線（{count} 項）",
                note,
                "primary",
                action="reuse",
            )
        )
    waiting = any(
        role["kind"] != "github"
        and not role.get(
            "bound", sources[role["source_id"]]["status"] != "auth_required"
        )
        for role in roles
    )
    if waiting and "local" in options.get("providers", ()):
        note = (
            "<p>只會配對這張看板中它能負責、仍未完成授權的項目。已有連線不受影響。</p>"
            "<p>請使用這台電腦上支援 OpenAgent Dashboard 派工的 Agent。</p>"
        )
        pair = _form(
            action, "配對相符的來源", note + _address(), "primary", action="pair"
        )
        style = "button" if shortcuts or options.get("personal") else "button primary"
        shortcuts.append(
            f'<details><summary class="{style}">連結我的 Agent</summary>'
            f'<div class="inset">{pair}</div></details>'
        )
    return "".join(f'<div class="space">{item}</div>' for item in shortcuts)


_PROVIDER_LABELS = {
    "github_report": ("讀取 Agent 的 GitHub 日報", "連結 GitHub 日報"),
    "local": ("配對本機 Agent", "配對 Agent"),
    "csv": ("讀取本機 CSV 檔案", "連結 CSV 檔案"),
    "hermes": ("連結 Hermes Agent", "連結 Hermes Agent"),
    "perplexity": ("連結 Perplexity Computer", "前往 Perplexity 授權"),
}


def _drawer(label, content):
    return f"<details><summary>{escape(label)}</summary>{content}</details>"


def _methods(action, role, options):
    preferred = role.get("preferred", "")
    forms = []
    for provider, (title, label) in _PROVIDER_LABELS.items():
        if provider not in options.get("providers", ()):
            continue
        if provider == "csv" and preferred and preferred != "本機 CSV":
            continue
        if (
            provider in ("hermes", "perplexity")
            and preferred
            and provider not in preferred.lower()
        ):
            continue
        fields = _provider_fields(provider, preferred)
        form = _form(
            action,
            label,
            fields,
            "primary",
            action="bind",
            source_id=role["source_id"],
            provider=provider,
        )
        forms.append(_drawer(title, form))
    return "".join(forms)


def _controls(action, role, source, options):
    sid, kind = role["source_id"], role["kind"]
    bound = role.get("bound", source["status"] != "auth_required")
    if kind == "github":
        return ""
    native = options.get("native", {}).get(sid)
    direct, choices = "", _methods(action, role, options)
    google = kind in ("ga4", "gsc") and not role.get("preferred")
    if native and google and options.get("google_ready"):
        label = "重新連結 Google" if bound else "連結 Google"
        link = (
            f'<a class="button primary" href="{_url(native)}" '
            f'aria-label="{label}，{escape(role["label"])}">{label}</a>'
        )
        if bound:
            choices = link + choices
        else:
            direct = link
    elif google and not options.get("google_ready") and not bound:
        direct = '<p class="warn">這台電腦還沒設定 Google 登入。請依 docs/GOOGLE.md 設定，或改用其他方式。</p>'
    elif native and source["provider"] == "inbox" and not role.get("preferred"):
        choices += _drawer(
            "讓 Agent 直接回報",
            "<p>請在原 Agent 設定排程，OpenAgent Dashboard 只接收日報。</p>"
            f'<a class="button" href="{_url(native)}">設定本機收件</a>',
        )
    if bound:
        notice = "<p>停止從這個來源更新，保留歷史資料。若要撤銷平台授權，請到原服務操作。</p>"
        choices += _drawer(
            "解除連線",
            _form(
                action,
                "解除這個來源的連線",
                notice,
                "danger",
                action="unbind",
                source_id=sid,
            ),
        )
    if not choices:
        return direct or '<p class="warn">目前沒有可用的連線方式。</p>'
    label = "管理連線" if bound else "其他連線方式" if direct else "選擇連線方式"
    style = "" if bound or direct else "button primary"
    return (
        f'{direct}<details><summary class="{style}" aria-label="{label}，{escape(role["label"])}">'
        f'{label}</summary><div class="inset">{choices}</div></details>'
    )


def _assignment(action, role, source, options):
    metrics = BUILTIN.get(role["kind"], SOCIAL_FIELDS)
    labels = "、".join(metrics.get(k, (k, ""))[0] for k in role["metrics"])
    target = role.get("target") or source.get("target")
    subject = " · ".join(filter(None, (role["label"], target)))
    name = role.get("agent") or role.get("preferred")
    if name == role["label"]:
        name = ""
    if name and not role.get("bound") and role["kind"] not in BUILTIN:
        name = ("指定 " if role.get("preferred") else "建議 ") + name
    reason = " · ".join(filter(None, (name, role.get("reason"))))
    state = "good" if role.get("ready") else "warn"
    details = ""
    if source.get("last_error"):
        details = f'<p class="danger">{escape(source["last_error"])}</p>'
    controls = _controls(action, role, source, options)
    if controls:
        controls = f'<div class="space">{controls}</div>'
    return f"""<article>
<div class="row"><div><h3>{escape(subject)}</h3></div><span class="state {state}">{escape(role["status"])}</span></div>
<p>{escape(labels)}</p><p>{escape(reason)}</p>{details}
{controls}</article>"""


def _notifications(action, board, options):
    automation = board["automation"]
    channel = options.get("channel", "off")
    available = options.get("channels", ()) if automation.get("notify") else ()
    choices = []
    if "local" in available and channel != "local":
        choices.append(_form(action, "只存到本機", action="delivery", channel="local"))
    if "telegram" in available and not board.get("demo"):
        fields = (
            "<p>看板名稱、摘要或異常指標會傳送到這個私人對話。請先在 Telegram 開啟與機器人的對話。</p>"
            + _input("token", "Telegram Bot 權杖", kind="password")
            + _input("chat_id", "私人對話 ID", "正整數")
        )
        choices.append(
            _drawer(
                "設定 Telegram",
                _form(
                    action,
                    "傳送通知到這個對話",
                    fields,
                    "primary",
                    action="delivery",
                    channel="telegram",
                ),
            )
        )
    if channel != "off":
        choices.append(_form(action, "關閉通知", action="delivery", channel="off"))
    if not choices:
        return ""
    note = '<div class="inset">' + "".join(choices) + "</div>"
    if channel != "off":
        note = _drawer("管理通知", note)
    return f"""<section><div class="row"><h2>通知</h2><span class="meta">{escape(automation["delivery"])}</span></div>
<p>本機通知只會存成檔案，不會主動傳訊。</p>{note}</section>"""


def setup(action: str, board: dict, options: dict) -> str:
    """One authorization surface for the board. Display only currently available routes."""
    automation = board["automation"]
    sources = {s["id"]: s for s in board["sources"]}
    personal = (
        ""
        if board.get("demo")
        else _personal(action, automation["roles"], options.get("personal"))
    )
    shortcuts = _shortcuts(action, automation["roles"], sources, options)
    assignments = "".join(
        _assignment(action, role, sources[role["source_id"]], options)
        for role in automation["roles"]
    )
    routes = shortcuts + assignments
    offers = (options.get("personal") or {}).get("available", {})
    if (
        personal
        and not options.get("reusable")
        and sum(map(len, offers.values())) == len(sources)
        and all(role["kind"] not in BUILTIN for role in automation["roles"])
        and all(s["status"] == "auth_required" and not s.get("last_error") for s in sources.values())
    ):
        routes = _drawer("其他連線方式", routes)
    warnings = "".join(
        f'<p class="warn">{escape(t)}</p>' for t in automation.get("warnings", ())
    )
    weekday = automation.get("weekday")
    cadence = "每天" if weekday is None else "每週" + "一二三四五六日"[weekday]
    schedule = f"{cadence} {automation['daily_at']} · {board['timezone']}"
    toggle = (
        _form(action, "繼續排程", action="resume")
        if automation["paused"]
        else _form(action, "暫停排程", action="pause")
    )
    prompt = _input("add_goal", "要把哪個平台加進來？", "例如，也幫我看 X 的瀏覽數")
    extend = _drawer(
        "新增追蹤來源",
        _form(
            action,
            "加入這張看板",
            "<p>沿用目前的更新時間和比較規則，新來源會另行確認授權。</p>" + prompt,
            action="extend",
        ),
    )
    edit = _form(action, "編輯看板模板", action="edit_layout")
    ready, total = int(automation.get("ready", 0)), len(sources)
    rate = round(ready * 100 / total) if total else 0
    body = f"""<p>{escape(board["goal"])}</p>{warnings}
<div class="setup-state"><div class="setup-dial" style="--rate:{rate}%"><strong>{ready} / {total}</strong></div>
<div class="info"><small>就緒來源 · {"排程已暫停" if automation["paused"] else "預定更新時間"}</small><b>{escape(schedule)}</b></div>{edit}</div>
{personal}
<section><div class="row"><h2>資料來源與分工</h2><span class="meta">{escape(automation["state"])}</span></div>
{routes}<div class="space">{extend}</div></section>{_notifications(action, board, options)}
<footer class="row"><div>只要電腦開機且背景服務持續執行，關閉此頁仍會依排程更新。</div>{toggle}</footer>"""
    nav = f'<a class="button" href="{_url(options["url"])}">查看看板</a>'
    return _page(board["title"], nav, body)
