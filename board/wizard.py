"""Step-by-step local setup. One question and one main action per page, without scripts.

The browser only names which step to show. Every form is still validated against the
board and the one-time setup ticket, so a step in the address grants nothing.
"""

import re
from html import escape
from urllib.parse import urlencode

from . import settings
from .onboarding import _consent, _drawer, _form, _input, _page, _url
from .planner import SOCIAL_FIELDS
from .spec import BUILTIN, PUBLIC

_CSS = """
body.guide{min-height:100dvh;display:flex;flex-direction:column}
.guide .wrap{width:min(720px,92%)}
.guide main.wrap{padding:26px 0 40px;flex:1 0 auto}
.guide .brand{font-size:19px;letter-spacing:-.6px}
.guide h1{margin-top:4px}
.guide .context{font-size:13px}
.steps{list-style:none;display:flex;gap:6px;margin:18px 0 26px;padding:0}
.steps li{flex:1;min-width:0;border-top:4px solid var(--line);padding-top:8px;font-size:13px;color:var(--muted)}
.steps li.past{border-color:var(--teal)}
.steps li.now{border-color:var(--blue);color:var(--ink);font-weight:700}
.steps a{color:inherit;font-weight:inherit;display:block;min-height:24px}
.steps .tick{color:var(--teal);font-weight:700}
.kicker{font-weight:600;color:var(--blue)}
.told{border-left:3px solid var(--teal);padding:2px 0 2px 12px;margin:12px 0 16px;color:var(--ink)}
.choices{border:0;padding:0;margin:18px 0 0;display:grid;gap:10px}
.choices legend{font-weight:700;padding:0;margin-bottom:10px}
.choice{display:grid;grid-template-columns:20px 1fr;gap:2px 12px;padding:14px 16px;background:var(--white);
 border:1px solid var(--line);border-radius:12px;cursor:pointer;font-weight:400}
.choice:hover{border-color:var(--blue)}
.choice:has(:checked){border-color:var(--blue);box-shadow:inset 0 0 0 1px var(--blue);background:var(--tint)}
.choice:has(:focus-visible){outline:3px solid var(--blue);outline-offset:3px}
.choice input{width:18px;height:18px;margin:3px 0 0;padding:0;accent-color:var(--blue);grid-row:1/5}
.choice input:focus-visible{outline:0}
.choice b,.choice small,.choice .need{grid-column:2}
.choice small{font-size:14px;color:var(--muted)}
.choice .need{font-size:13px;color:var(--ink)}
.tag{display:inline-block;margin-left:8px;padding:1px 8px;border-radius:99px;background:var(--tint);color:var(--blue);
 font-size:12px;font-weight:600;vertical-align:1px}
.choices details .choice{margin-top:10px}
.guide ol.todo{margin:14px 0 0;padding-left:22px;display:grid;gap:10px;font-size:14px;color:var(--ink)}
.guide code{display:block;margin-top:6px;padding:8px 10px;background:var(--wash);border:1px solid var(--line);
 border-radius:8px;user-select:all;font-size:13px}
.aside{margin-top:22px;padding-top:16px;border-top:1px solid var(--line)}
.aside .actions{margin-top:10px}
.dock{position:sticky;bottom:0;z-index:2;background:var(--white);border-top:1px solid var(--line);
 padding:10px 0 max(10px,env(safe-area-inset-bottom))}
.dock .wrap{display:flex;align-items:center;gap:10px}
.dock .back{margin-right:auto}
.dock .primary{min-width:132px}
.linked article:first-of-type{border-top:0;padding-top:0}
.linked .state{padding:3px 10px;border-radius:7px;background:var(--wash)}
@media(max-width:560px){
 .guide .brand{font-size:16px}
 .steps{gap:4px;margin:14px 0 20px}
 .steps li{font-size:0;padding-top:0;min-height:24px}
 .steps li.now{font-size:13px;padding-top:8px;flex:3}
 .steps li a{min-height:24px}
 .dock .wrap{flex-wrap:wrap;gap:8px}
 .dock .primary{order:-1;width:100%}
 .dock .button:not(.primary){flex:1;margin:0}
}
@media(max-width:365px){
 .guide .brand{font-size:14px}
 .guide .bar .button{font-size:12px}
}
"""

_AGENTS = {
    "Muse": "Muse 是 Meta 的個人 AI 助理。每天由它讀取你帳號的數字，再回信交給看板。",
    "Dots": "Dots 是 OpenAI 的個人 AI 助理。每天由它讀取你帳號的數字，再回信交給看板。",
    "Grok Bot": "Grok Bot 是 Grok 的個人 AI 助理。由它按排程讀取數字，把檔案放進你指定的位置。",
}
_AGENT_NEEDS = {
    "Muse": "需要：能讀到這個數字的 Muse 帳號，以及本人的 Gmail。",
    "Dots": "需要：能讀到這個數字的 Dots 帳號，以及與 ChatGPT 帳號相同的 Gmail。",
    "Grok Bot": "需要：能讀到這個數字的 Grok Bot 帳號，以及 Google Drive 電腦版或私人 GitHub 儲存庫。",
}
_MAIL_HELP = {
    "Muse": "https://www.meta.com/help/superintelligence/1149305437517250/",
    "Dots": "https://help.openai.com/en/articles/20001732-set-up-and-use-your-dots-email",
}
_GROK_LINK = re.compile(
    r"grokbot://app/v1/prompt\?text=(?:[A-Za-z0-9._~+/-]|%[0-9a-fA-F]{2})+"
)
_MORE = {
    "local": (
        "這台電腦上的 Agent",
        "由支援 OpenAgent Dashboard 派工的本機服務按時交件。",
        "需要：服務網址和配對金鑰。",
    ),
    "github_report": (
        "Agent 寫進 GitHub 的日報",
        "原本的 Agent 已按排程把日報寫進私人儲存庫，看板定時讀取。",
        "需要：儲存庫位置和唯讀權杖。",
    ),
    "hermes": (
        "Hermes Agent",
        "由你自己架設的 Hermes 按時讀取。",
        "需要：Hermes 的本機網址和 API 金鑰。可能耗用額度。",
    ),
    "perplexity": (
        "Perplexity Computer",
        "由 Perplexity 從已連線的來源取得彙總數字。",
        "需要：Perplexity 帳號。會耗用額度，能否讀到數字要試過才知道。",
    ),
    "inbox": (
        "自己寫的程式或排程",
        "由你的程式主動把每日數字送進看板。",
        "需要：能發送 HTTP 請求的程式。",
    ),
}


def linkable(automation):
    """Public GitHub sources read themselves, so they never become a step."""
    return [role for role in automation["roles"] if role["kind"] not in PUBLIC]


def sequence(automation):
    """Ordered (id, label, finished) steps after the board itself."""
    steps = [(r["source_id"], _subject(r), bool(r.get("bound"))) for r in linkable(automation)]
    if automation.get("notify"):
        steps.append(("notify", "提醒方式", automation.get("channel", "off") != "off"))
    return [*steps, ("done", "完成", False)]


def upcoming(automation, after=None):
    """The next unfinished step. Skipped steps stay behind until the owner returns."""
    steps = sequence(automation)
    ids = [step[0] for step in steps]
    start = ids.index(after) + 1 if after in ids else 0
    return next((sid for sid, _, finished in steps[start:] if not finished), "done")


def progress(automation):
    roles = linkable(automation)
    return sum(bool(role.get("bound")) for role in roles), len(roles)


def _subject(role):
    return " · ".join(filter(None, (role["label"], role.get("target"))))


def _numbers(role):
    fields = BUILTIN.get(role["kind"], SOCIAL_FIELDS)
    return "、".join(fields.get(key, (key, ""))[0] for key in role["metrics"])


class _Guide:
    def __init__(self, base, board, options, step=None, via=None):
        self.base, self.board, self.options = base, board, options
        self.auto = board["automation"]
        self.steps = sequence(self.auto)
        ids = [item[0] for item in self.steps]
        self.step = step if step in ids else upcoming(self.auto)
        self.via = via or ""
        self.personal = options.get("personal") or {}
        self.position = ids.index(self.step)
        self.action = self.to(self.step, self.via)
        self.dock = ""

    def to(self, step, via=""):
        query = {"step": step, "via": via} if via else {"step": step}
        return self.base + "?" + urlencode(query)

    def link(self, label, url, style=""):
        return f'<a class="button {style}" href="{_url(url)}">{escape(label)}</a>'

    def main(self, label, fields, **hidden):
        """The page's one main form. Its button sits in the fixed bar at the bottom."""
        self.dock = f'<button form="main" class="primary">{escape(label)}</button>'
        inputs = "".join(
            f'<input type="hidden" name="{key}" value="{escape(value)}">'
            for key, value in hidden.items()
        )
        return (
            f'<form id="main" method="post" action="{_url(self.action)}" autocomplete="off">'
            f'<div class="fields">{inputs}{fields}</div></form>'
        )

    def forward(self, label="下一步"):
        self.dock = self.link(label, self.to(upcoming(self.auto, self.step)), "primary")

    # Page frame

    def trail(self):
        items = ['<li class="past"><span class="tick" aria-hidden="true">✓ </span>看板已建立</li>']
        for index, (sid, label, finished) in enumerate(self.steps):
            now = index == self.position
            state = "now" if now else "past" if finished else ""
            tick = '<span class="tick" aria-hidden="true">✓ </span>' if finished else ""
            current = ' aria-current="step"' if now else ""
            done = '<span class="hush">，已完成</span>' if finished else ""
            items.append(
                f'<li class="{state}"><a href="{_url(self.to(sid))}"{current}>'
                f"{tick}{escape(label)}{done}</a></li>"
            )
        return '<nav aria-label="設定步驟"><ol class="steps">' + "".join(items) + "</ol></nav>"

    def bar(self):
        if self.via and self.step not in ("notify", "done"):
            back = self.link("上一步", self.to(self.step), "back")
        elif self.position:
            back = self.link("上一步", self.to(self.steps[self.position - 1][0]), "back")
        elif self.options.get("owner"):
            back = self.link("回首頁", "/home", "back")
        else:
            back = '<span class="back"></span>'
        later = ""
        if self.step != "done" and not self.steps[self.position][2]:
            later = self.link("稍後再做", self.to(upcoming(self.auto, self.step)))
        elif self.step == "done":
            later = self.unfinished_link
        return f'<div class="dock"><div class="wrap">{back}{later}{self.dock}</div></div>'

    def render(self):
        self.unfinished_link = ""
        if self.step == "done":
            title, body = self.finish()
        elif self.step == "notify":
            title, body = self.notify()
        else:
            title, body = self.source(self.steps[self.position][0])
        weekday = self.auto.get("weekday")
        cadence = "每天" if weekday is None else "每週" + "一二三四五六日"[weekday]
        warnings = "".join(
            f'<p class="warn">{escape(text)}</p>' for text in self.auto.get("warnings", ())
        )
        lead = (
            f'<p class="context"><span data-user>{escape(self.board["title"])}</span> · '
            f'{cadence} {self.auto["daily_at"]} · {escape(self.board["timezone"])}</p>'
        )
        position = f"第 {self.position + 2} 步，共 {len(self.steps) + 1} 步"
        nav = "" if self.step == "done" else self.link("查看看板", self.options["url"])
        return _page(
            title,
            nav,
            f"{body}{warnings}",
            lead=f'{lead}{self.trail()}<p class="kicker">{position}</p>',
            style=_CSS + ".hush{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}",
            shell="guide",
            after=self.bar(),
        )

    # Sources

    def source(self, sid):
        role = next(r for r in linkable(self.auto) if r["source_id"] == sid)
        source = next(s for s in self.board["sources"] if s["id"] == sid)
        if role.get("bound") and not self.via:
            return self.linked(role, source)
        routes = self.routes(role)
        if self.via in routes:
            return self.method(role, self.via)
        return self.choose(role, source, routes)

    def routes(self, role):
        """Ways to supply this number, best first: id -> (title, summary, needs, tag)."""
        sid, preferred = role["source_id"], role.get("preferred", "")
        providers = self.options.get("providers", ())
        native = self.options.get("native", {}).get(sid)
        named = preferred.lower()
        ways = {}
        if sid in self.options.get("reusable", ()):
            ways["reuse"] = (
                "沿用已驗證的連線",
                "這台電腦已有相符的資料，可以直接套用，不會再次派工。",
                "不需要重新登入。",
                "建議",
            )
        tag = "你指定的" if preferred else "建議"
        if role["kind"] in ("ga4", "gsc") and not preferred and native:
            needs = "需要：能查看這份資料的 Google 帳號。"
            if not self.options.get("google_ready"):
                needs += "這台電腦第一次使用，還要先建立 Google 登入設定。"
            ways["google"] = ("用 Google 帳號登入", "只讀取，不修改。每天自動更新。", needs, tag)
        brand = self.personal.get("brands", {}).get(sid)
        if brand in _AGENTS:
            ways["agent"] = (f"請 {brand} 每天回報", _AGENTS[brand], _AGENT_NEEDS[brand], tag)
        if "csv" in providers and preferred in ("", "本機 CSV"):
            ways["csv"] = (
                "使用報表檔（CSV）",
                "從平台下載的報表，或其他程式產生的檔案。之後更新檔案，看板就會跟著更新。",
                f"需要：有「日期」和「{_numbers(role)}」欄位的 CSV 檔。不需要登入。",
                "",
            )
        for key in ("local", "github_report", "hermes", "perplexity"):
            if key not in providers:
                continue
            if key in ("hermes", "perplexity") and preferred and key not in named:
                continue
            ways[key] = (*_MORE[key], "")
        if native and not preferred and role["kind"] not in ("ga4", "gsc"):
            ways["inbox"] = (*_MORE["inbox"], "")
        # Recommend one way. The others stay visible without competing for attention.
        return {
            key: way if index == 0 or preferred else (*way[:3], "")
            for index, (key, way) in enumerate(ways.items())
        }

    def choose(self, role, source, routes):
        subject = _subject(role)
        first = next(iter(routes), "")
        cards = {
            key: (
                f'<label class="choice"><input type="radio" name="via" value="{key}" required'
                f'{" checked" if key == first else ""}><b>{escape(title)}'
                + (f'<span class="tag">{tag}</span>' if tag else "")
                + f'</b><small>{escape(summary)}</small><span class="need">{escape(needs)}</span></label>'
            )
            for key, (title, summary, needs, tag) in routes.items()
        }
        usual = [card for key, card in cards.items() if key not in _MORE or key == first]
        more = [card for key, card in cards.items() if key in _MORE and key != first]
        extra = _drawer("其他 Agent 或程式", "".join(more)) if more else ""
        count, total = progress(self.auto)
        told = (
            "看板已經建立。接下來連結資料，數字就會出現。"
            if not count
            else f"已連結 {count}／{total} 個來源。"
        )
        error = source.get("last_error")
        problem = f'<p class="danger">{escape(error)}</p>' if error else ""
        if not routes:
            self.forward()
            return f"連結 {subject}", '<p class="warn">目前沒有可用的連線方式。</p>'
        self.dock = '<button form="main" class="primary">下一步</button>'
        note = ""
        if role.get("preferred"):
            note = (
                "<p>你在需求中指定了資料提供者，所以只列出相符的方式。"
                "想換成別的方式，請回首頁建立新看板，不要指定名稱。</p>"
            )
        if role["kind"] in ("ga4", "gsc"):
            origin = "數字可以由 Google 直接提供，也可以由你的助理或報表檔提供。"
        else:
            origin = "OpenAgent Dashboard 不會登入你的社群帳號。數字要由你已有的帳號、助理或檔案提供。"
        return f"連結 {subject}", (
            f'<p class="told" role="status">{told}</p>{problem}'
            f"<p>看板要顯示：{escape(_numbers(role))}。</p>"
            f"<p>{origin}</p>"
            f'<form id="main" method="get" action="{_url(self.base)}">'
            f'<input type="hidden" name="step" value="{role["source_id"]}">'
            f'<fieldset class="choices"><legend>你手上有哪一種？</legend>{"".join(usual)}{extra}</fieldset></form>'
            f"{note}{self.leftover(role['source_id'])}{self.without()}"
        )

    def leftover(self, sid):
        """Disconnecting here cannot stop a routine that already runs in Grok Bot."""
        items = [i for i in self.personal.get("grok") or () if i.get("id") == sid]
        if not items:
            return ""
        return '<section class="linked"><h2>原平台的排程還在</h2>' + "".join(
            f"<article>{self.grok_controls(item)}</article>" for item in items
        ) + "</section>"

    def without(self):
        github = ""
        if self.options.get("owner"):
            github = self.link("改看免登入的公開資料", "/home")
        return (
            '<div class="aside"><h2>都沒有？</h2>'
            "<p>按「稍後再做」就能先用看板，這個數字會留空，之後隨時可以回來連結。"
            "也可以先看模擬資料做成的示範，或改看免登入的公開資料，例如維基百科、npm 和 GitHub。</p>"
            f'<div class="actions">{_form(self.action, "看示範", action="sample")}{github}</div></div>'
        )

    def method(self, role, via):
        title = f"連結 {_subject(role)}"
        if via == "reuse":
            return title, self.main(
                "沿用這個連線",
                "<p>會套用到這張看板上所有相符的來源，不額外調用原服務。</p>",
                action="reuse",
            )
        if via == "google":
            return title, self.google(role)
        if via == "agent":
            brand = self.personal["brands"][role["source_id"]]
            return title, self.grok() if brand == "Grok Bot" else self.mail(brand)
        if via == "inbox":
            self.dock = self.link(
                "開通回報", self.options["native"][role["source_id"]], "primary"
            )
            return title, (
                "<p>下一頁會產生只能寫入這個來源的金鑰和接收網址。"
                "看板只負責收件，請在你的程式設定排程。</p>"
            )
        fields, label = self.fields(via, role)
        return title, "<section>" + self.main(
            label, fields, action="bind", source_id=role["source_id"], provider=via
        ) + "</section>"

    def fields(self, via, role):
        if via == "csv":
            return (
                "<p>在檔案總管對檔案按右鍵，選「複製路徑」，再貼到這裡。"
                f"檔案第一列要有「日期」和「{escape(_numbers(role))}」欄位，存成 UTF-8。只會讀取這個檔案。</p>"
                f"<p>內容像這樣：</p><code>{settings.example(role)}</code>"
                + _input("path", "CSV 檔的完整路徑", r"C:\Reports\social.csv"),
                "連結這個檔案",
            )
        if via == "github_report":
            preferred = role.get("preferred", "")
            names = (preferred,) if preferred else ("Muse", "Grok Bot", "Dots", "Claude Cowork", "其他")
            choices = "".join(
                f"<option{' selected' if name == preferred else ''}>{escape(name)}</option>"
                for name in names
            )
            return (
                "<p>原 Agent 須已排程把日報寫進私人儲存庫。請提供只限該庫、Contents 唯讀的權杖。"
                "舊資料會留在 Git 歷史中。</p>"
                '<label>提供日報的 Agent<select name="name" required>'
                f'<option value="">請選擇</option>{choices}</select></label>'
                + _input("repo", "GitHub 日報位置", "owner/repo/dashboard/social.json")
                + _input("read_token", "GitHub 唯讀權杖", kind="password"),
                "連結 GitHub 日報",
            )
        if via == "perplexity":
            return (
                "<p>接著前往 Perplexity 授權。Computer 會嘗試從已連線的來源取得彙總資料，"
                "能否讀取所需指標，要等第一次執行才能確認。</p>" + _fee("Perplexity Computer"),
                "前往 Perplexity 授權",
            )
        address = _input("url", "本機服務網址", "http://127.0.0.1:8801", "url")
        if via == "hermes":
            return (
                address + _input("token", "Hermes API 金鑰", kind="password") + _fee("Hermes Agent"),
                "連結 Hermes Agent",
            )
        return (
            "<p>僅限這台電腦上支援 OpenAgent Dashboard 派工的服務。</p>"
            + address
            + _input("token", "配對金鑰", kind="password")
            + '<label class="check"><input type="checkbox" name="multi" value="yes">'
            "也讓這個 Agent 處理這張看板上其他符合條件的來源。</label>",
            "配對 Agent",
        )

    def client(self, path, api, label):
        """Create the owner's own Google client here instead of editing a settings file."""
        callback = self.options.get("origin", "") + path
        return (
            "<p>Google 要求每個自架程式使用自己的登入設定。只需設定一次。</p>"
            '<ol class="todo"><li>到 <a href="https://console.cloud.google.com/apis/library" target="_blank" rel="noopener noreferrer">Google Cloud 的 API 程式庫</a>，'
            f"建立專案並啟用 {api}。</li>"
            '<li>到 <a href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noopener noreferrer">Google Auth Platform</a> 填寫名稱與信箱。若選 External，把自己的帳號加入 Test users。</li>'
            '<li>到 <a href="https://console.cloud.google.com/auth/clients" target="_blank" rel="noopener noreferrer">Clients</a> 建立 Web application，並加入這個 Redirect URI：'
            f"<code>{escape(callback)}</code></li>"
            "<li>把 Google 顯示的兩個值貼到下面。只存在這台電腦。</li></ol>"
            '<div class="space">'
            + label(
                _input("client_id", "Client ID", "….apps.googleusercontent.com")
                + _input("client_secret", "Client secret", kind="password")
            )
            + "</div><p>應用程式維持 Testing 狀態時，Google 通常每 7 天會要求重新登入。</p>"
        )

    def google(self, role):
        if not self.options.get("google_ready"):
            api = "Google Search Console API" if role["kind"] == "gsc" else (
                "Google Analytics Admin API 和 Google Analytics Data API"
            )
            return "<section><h2>先建立 Google 登入設定</h2>" + self.client(
                "/oauth/callback",
                api,
                lambda fields: self.main("儲存並繼續", fields, action="google_client"),
            ) + "</section>"
        self.dock = self.link("連結 Google", self.options["native"][role["source_id"]], "primary")
        return "<p>下一頁會前往 Google。同意唯讀權限後，再選擇要同步的網站或資源。</p>"

    # Personal agents

    def mail(self, brand):
        mailbox = self.personal.get("mailbox")
        labels = "、".join(self.personal["available"].get(brand, ()))
        scope = f"<p>這次會連結：{escape(labels)}。</p>"
        if mailbox and mailbox.get("mode") == "broken":
            self.forward()
            return scope + "<section>" + self.mailbox(mailbox, open_=True) + "</section>"
        if not mailbox:
            return (
                f"{scope}<p>看板用你的 Gmail 寄任務給 {brand}，再讀取它的回信。"
                f"先連結 Gmail，接著填 {brand} 的收件地址。</p>"
                f"<section><h2>先連結你的 Gmail（1／2）</h2>{self.gmail()}</section>"
                f'<p>還沒有 {brand} 的收件地址？<a href="{_MAIL_HELP[brand]}" target="_blank" rel="noopener noreferrer">'
                f"如何取得 {brand} 的專屬地址</a></p>"
            )
        muse = brand == "Muse"
        requirement = (
            "請先在 Muse 驗證下面這個寄件信箱，並確認只有你能使用。"
            if muse
            else "寄件信箱須與 ChatGPT 帳號相同，並且只有你能使用。"
        )
        confirmation = (
            "我已在 Muse 驗證本人的非共用寄件地址。"
            if muse
            else "我的非共用寄件地址與 ChatGPT 帳號相符。僅限帳號及工作區允許以程式處理本人報表回信的情況。"
        )
        saved = escape(mailbox.get("saved", {}).get(brand, ""))
        hint = "yourname@muse.ai" if muse else "yourname@dotmail.com"
        fields = (
            f"<p>{requirement}寄件信箱：{escape(mailbox['address'])}。"
            f'<a href="{_MAIL_HELP[brand]}" target="_blank" rel="noopener noreferrer">'
            f"如何取得 {brand} 的專屬地址</a></p>"
            f'<label>我的 {brand} 專屬收件地址<input type="email" name="recipient" autocomplete="off" '
            f'spellcheck="false" required placeholder="{hint}" value="{saved}"></label>'
            + _consent(
                "allow_cost",
                confirmation + f"我確認收件地址屬於自己的 {brand}，同意 OpenAgent Dashboard "
                "僅就上列來源定期寄送任務並使用帳號額度。",
            )
            + "<p>信中會列出平台、追蹤對象、日期和指標。原平台可能逐次要求核准，收到首份有效回覆後才能驗證連線。</p>"
        )
        return (
            f"{scope}<section><h2>授權寄信給 {brand}（2／2）</h2>"
            + self.main(f"授權寄信給 {brand}", fields, action="mail_agent", brand=brand)
            + "</section>"
        )

    def gmail(self):
        password = (
            "<p>應用程式密碼的權限較廣，可以收發整個信箱的郵件。OpenAgent Dashboard 只用來寄送任務和讀取回覆。</p>"
            '<ol class="todo"><li>在 Google 帳戶開啟<a href="https://myaccount.google.com/signinoptions/two-step-verification" target="_blank" rel="noopener noreferrer">兩步驟驗證</a>。</li>'
            '<li>到<a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener noreferrer">應用程式密碼</a>，為 OpenAgent Dashboard 建立一組專用密碼。</li>'
            "<li>貼到下面。請勿輸入 Google 帳號的一般密碼。</li></ol>"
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
        if self.personal.get("gmail_ready"):
            signin = self.main(
                "連結 Gmail",
                "<p>Google 會要求寄信及讀取整個信箱的權限。OpenAgent Dashboard 只用這些權限寄送任務和查收對應的回信。"
                "這一步不會寄信。</p>",
                action="gmail",
            )
            return signin + _drawer(
                "改用應用程式密碼",
                _form(self.action, "以應用程式密碼連結 Gmail", password, action="gmail_app"),
            )
        return self.main("連結 Gmail", password, action="gmail_app") + _drawer(
            "改用 Google 登入（權限較窄，需要先建立設定）",
            self.client(
                "/oauth/gmail",
                "Gmail API",
                lambda fields: _form(
                    self.action, "儲存 Google 登入設定", fields, action="google_client"
                ),
            ),
        )

    def mailbox(self, mailbox, open_=False):
        mode = "應用程式密碼" if mailbox.get("mode") == "gmail_app" else "Google 登入"
        fields = (
            f"<p>這會解除這台電腦上的 Gmail 連線（{mode}），影響 {int(mailbox.get('boards', 0))} 張看板。"
            "如需撤銷權限，請到 Google 帳戶設定操作。</p>"
            + _consent("confirm", "我同意解除本機連線，停止所有看板中使用這個信箱的工作。")
        )
        form = _form(
            self.action, "解除 Gmail 並停止相關工作", fields, "danger", action="forget_gmail"
        )
        head = f"<p>寄件信箱 · {escape(mailbox['address'])}</p>"
        if open_:
            return "<h2>先解除失效的 Gmail 連線</h2>" + head + form
        return head + _drawer("管理這台電腦的 Gmail 連線", form)

    def grok(self):
        consent = _consent(
            "allow_cost",
            "我同意把上述來源、追蹤對象、日期、指標和交件位置交給 Grok Bot，並使用帳號額度。",
        )
        drive = (
            "<p>電腦有安裝 Google Drive 電腦版時選這個。請指定已同步到這台電腦的私人資料夾，"
            "Grok Bot 需要能在雲端寫入。</p>"
            + _input("folder", "Drive 資料夾的完整路徑", r"C:\Drive\OpenAgentDashboard")
            + consent
        )
        repo = (
            "<p>請讓 Grok Bot 能寫入這個私人儲存庫。看板只需要限該庫的 Contents 唯讀權杖。"
            "歷史報表會保留在 Git 中。</p>"
            + _input("repo", "GitHub 私人儲存庫", "owner/repo")
            + _input("read_token", "GitHub 唯讀權杖", kind="password")
            + consent
        )
        labels = escape(self.personal["available"]["Grok Bot"][0])
        return (
            f"<p>這次會連結：{labels}。</p>"
            "<p>請先在 Grok Bot 授權資料來源。這一步選擇它要把檔案放在哪裡，下一步再到 Grok Bot 按一次送出。</p>"
            "<section><h2>用 Google Drive 收件</h2>"
            + self.main("使用 Drive 建立連結", drive, action="grok")
            + _drawer(
                "沒有 Drive 電腦版，改用 GitHub 收件",
                _form(self.action, "使用 GitHub 建立連結", repo, action="grok"),
            )
            + "</section>"
        )

    def grok_controls(self, item, main=False):
        """The owner opens a prefilled action explicitly. Never print the underlying command."""
        links = {}
        for title, link in item.get("buttons", ()):
            if isinstance(link, str) and _GROK_LINK.fullmatch(link):
                links[link] = title
        start = item.get("link")
        if not (isinstance(start, str) and _GROK_LINK.fullmatch(start)):
            start = None
        head = f"<h3>Grok Bot · {escape(item['label'])}</h3>"
        if not links and not start:
            return head + '<p class="warn">無法開啟 Grok Bot，請重新取得看板的設定連結。</p>'

        def button(link, title, style=""):
            return (
                f'<a class="button {style}" rel="noreferrer" href="{escape(link)}">{escape(title)}</a>'
            )

        label = "在 Grok Bot 試跑並設定排程"
        if start and main:
            self.dock = button(start, label, "primary")
            buttons = ""
        else:
            buttons = button(start, label) if start else ""
        buttons += "".join(button(link, title) for link, title in links.items() if link != start)
        return (
            f"{head}<p>請到 Grok Bot 確認預填內容並送出，依原平台要求核准。"
            "暫停本機看板或解除連線不會停止原平台的排程。</p>"
            f'<div class="actions space">{buttons}</div>'
        )

    # After connecting

    def linked(self, role, source):
        sid = role["source_id"]
        self.forward()
        state = "good" if role.get("ready") else "warn"
        agent = role.get("agent") or ""
        error = source.get("last_error")
        problem = f'<p class="danger">{escape(error)}</p>' if error else ""
        waiting = "" if role.get("ready") or error else (
            "<p>已連結。第一筆數字核對成功後，看板就會顯示。可以先繼續下一步。</p>"
        )
        if role["kind"] in settings.DELAY and not error:
            waiting += f'<p>{settings.DELAY[role["kind"]]}</p>'
        if source["status"] == "error":
            problem += (
                "<p>修正後會自動再試，不必重新建立看板。已經收到的歷史數字會保留。"
                "若要換檔案或改用別的方式，請展開下面的「解除連線或更換方式」。</p>"
            )
        body = (
            f'<section><div class="row"><div><h2>{escape(_numbers(role))}</h2>'
            f'<p>{escape(agent)}</p></div><span class="state {state}">{escape(_state(role))}</span></div>'
            f'<p>{escape(role.get("reason") or "")}</p>{waiting}{problem}'
        )
        started = False
        for item in self.personal.get("grok") or ():
            if item.get("id") == sid:
                fresh = not role.get("ready") and not started and item.get("link")
                body += f"<article>{self.grok_controls(item, main=bool(fresh))}</article>"
                if fresh and "grokbot:" in self.dock:
                    started = True
        if started:
            body += (
                "<p>送出後回到這裡，"
                f'<a href="{_url(self.to(upcoming(self.auto, sid)))}">繼續下一步</a>。</p>'
            )
        change = ""
        if role["kind"] in ("ga4", "gsc") and self.options.get("google_ready") and not role.get("preferred"):
            native = self.options.get("native", {}).get(sid)
            if native:
                change = self.link("重新連結 Google", native)
        notice = "<p>停止從這個來源更新，保留歷史資料。若要撤銷平台授權，請到原服務操作。</p>"
        body += f'<div class="space">{change}</div>' + _drawer(
            "解除連線或更換方式",
            _form(self.action, "解除這個來源的連線", notice, "danger", action="unbind", source_id=sid),
        )
        failed = source["status"] == "error"
        return _subject(role) + (" 沒有更新成功" if failed else " 已連結"), body + "</section>"

    def notify(self):
        channel = self.options.get("channel", "off")
        if channel != "off":
            self.forward()
            return "提醒已設定", (
                f'<section><p>{escape(self.auto["delivery"])}</p>'
                + _form(self.action, "關閉提醒", action="delivery", channel="off")
                + "</section>"
            )
        body = "<p>數字達到你設定的條件時，要怎麼通知你？</p>"
        available = self.options.get("channels", ())
        if "local" in available:
            body += (
                "<section><h2>存在這台電腦</h2>"
                + self.main(
                    "只存到本機",
                    "<p>不需要任何帳號。提醒會寫成檔案並顯示在看板上，不會主動傳訊到手機。</p>",
                    action="delivery",
                    channel="local",
                )
                + "</section>"
            )
        else:
            self.forward()
        if "telegram" in available:
            body += "<section>" + _drawer(
                "傳到 Telegram",
                _form(
                    self.action,
                    "傳送通知到這個對話",
                    "<p>看板名稱、摘要或異常指標會傳送到這個私人對話。需要先向 "
                    '<a href="https://t.me/BotFather" target="_blank" rel="noopener noreferrer">BotFather</a> '
                    "建立機器人，並在 Telegram 開啟與它的對話。</p>"
                    + _input("token", "Telegram Bot 權杖", kind="password")
                    + _input("chat_id", "私人對話 ID", "正整數"),
                    action="delivery",
                    channel="telegram",
                ),
            ) + "</section>"
        return "選擇提醒方式", body

    def finish(self):
        bound, _ = progress(self.auto)
        missing = [r for r in linkable(self.auto) if not r.get("bound")]
        board = self.link("查看看板", self.options["url"], "" if missing and not bound else "primary")
        if missing:
            resume = self.link(
                "繼續連結資料", self.to(missing[0]["source_id"]), "" if bound else "primary"
            )
            names = escape("、".join(_subject(role) for role in missing))
            if bound:
                title = f"看板可以用了，還有 {len(missing)} 個來源沒連結"
                self.unfinished_link, self.dock = resume, board
            else:
                title = "還沒有連結任何資料"
                self.unfinished_link, self.dock = board, resume
            told = f"<p>{names} 的數字會先留空。之後從看板的「繼續設定」或首頁都能回來連結。</p>"
        elif failed := [r for r in linkable(self.auto) if self.failed(r)]:
            title = f"有 {len(failed)} 個來源沒有更新成功"
            self.dock = board
            self.unfinished_link = self.link("檢查連線", self.to(failed[0]["source_id"]))
            told = "<p>其他數字不受影響。從下面標示的來源查看原因。</p>"
        elif waiting := self.unsent():
            title, self.dock = "還差在 Grok Bot 送出", board
            self.unfinished_link = self.link("回到送出步驟", self.to(waiting["source_id"]))
            told = "<p>看板已經準備好收件。請在 Grok Bot 核對預填內容並送出，數字才會出現。已經送出的話，等第一次交件即可。</p>"
        else:
            title, self.dock = "設定完成", board
            told = "<p>數字會依排程更新。可以關閉這個網頁，只要電腦開機且背景服務在執行就會繼續。</p>"
        rows = "".join(self.row(role) for role in self.auto["roles"])
        extend = _drawer(
            "再加一個要追蹤的數字",
            _form(
                self.action,
                "加入這張看板",
                "<p>沿用目前的更新時間和比較規則，新來源會另行確認授權。</p>"
                + _input("add_goal", "要把哪個平台加進來？", "例如，也幫我看 X 的瀏覽數"),
                action="extend",
            ),
        )
        paused = self.auto["paused"]
        toggle = (
            _form(self.action, "繼續排程", action="resume")
            if paused
            else _form(self.action, "暫停排程", action="pause")
        )
        note = "更新已暫停。" if paused else "關閉此頁後仍會依排程更新。電腦休眠或服務停止時會暫停。"
        more = ""
        if self.auto.get("notify"):
            more += (
                '<article><div class="row"><div><h3>提醒</h3>'
                f'<p>{escape(self.auto["delivery"])}</p></div>{self.link("變更提醒", self.to("notify"))}</div></article>'
            )
        for item in self.personal.get("grok") or ():
            more += f"<article>{self.grok_controls(item)}</article>"
        if mailbox := self.personal.get("mailbox"):
            more += f"<article>{self.mailbox(mailbox)}</article>"
        more += settings.rename(self.action, self.board["title"])
        if self.options.get("owner"):
            more += settings.delete(self.action)
        return title, (
            f'{told}<section class="linked"><h2>資料來源</h2>{rows}<div class="space">{extend}</div></section>'
            '<section class="linked"><h2>看板設定</h2>'
            f'<article><div class="row"><div><h3>更新</h3><p>{note}</p></div>{toggle}</div>{settings.schedule(self.action, self.auto)}</article>'
            '<article><div class="row"><div><h3>版面</h3><p>更換圖表和排列，不影響資料。</p></div>'
            f'{_form(self.action, "編輯看板模板", action="edit_layout")}</div></article>{more}</section>'
        )

    def failed(self, role):
        return any(
            s["id"] == role["source_id"] and s["status"] == "error" for s in self.board["sources"]
        )

    def unsent(self):
        """A Grok role without its first file still depends on the owner's own approval there."""
        ids = {item.get("id") for item in self.personal.get("grok") or () if item.get("link")}
        return next(
            (
                r
                for r in linkable(self.auto)
                if r["source_id"] in ids and r.get("bound") and not r.get("latest_day")
            ),
            None,
        )

    def row(self, role):
        source = next(s for s in self.board["sources"] if s["id"] == role["source_id"])
        good = "good" if role.get("ready") else "warn"
        error = source.get("last_error")
        problem = f'<p class="danger">{escape(error)}</p>' if error else ""
        control = ""
        if role["kind"] not in PUBLIC:
            label = "管理" if role.get("bound") else "連結"
            subject = escape(_subject(role))
            control = (
                f'<a class="button" href="{_url(self.to(role["source_id"]))}" '
                f'aria-label="{label}，{subject}">{label}</a>'
            )
        return (
            f'<article><div class="row"><div><h3>{escape(_subject(role))}</h3><p>{escape(_numbers(role))}</p>{problem}</div>'
            f'<span class="state {good}">{escape(_state(role))}</span>{control}</div></article>'
        )


def _state(role):
    if role.get("ready"):
        return "運作中"
    if role["kind"] not in PUBLIC and not role.get("bound"):
        return "尚未連結"
    return role["status"]


def _fee(name):
    return _consent(
        "allow_cost",
        f"我同意 OpenAgent Dashboard 定期把平台、追蹤對象、日期和指標欄位交給 {name}，並使用該帳號的額度。",
    )


def render(base, board, options, step=None, via=None):
    """Render one setup step. Unknown steps fall back to the first unfinished one."""
    return _Guide(base, board, options, step, via).render()
