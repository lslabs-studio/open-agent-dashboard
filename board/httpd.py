"""Loopback transport for MCP, scoped reporters, browser consent and read-only views."""

import hmac
import json
import re
import secrets
import sqlite3
import threading
from html import escape as esc
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit

from . import automation, connectors, consent, i18n, lifecycle
from .core import Problem, dump
from .layouts import VIEWS

STATIC = Path(__file__).resolve().parents[1] / "skills/dashboard/assets/studio"
MIME = {
    "surfaces.js": "text/javascript", "surfaces.css": "text/css",
    "outfit-latin.woff2": "font/woff2", "hedvig-letters-sans-latin.woff2": "font/woff2",
    "hedvig-letters-serif-latin.woff2": "font/woff2",
    "geist-latin.woff2": "font/woff2", "geist-mono-latin.woff2": "font/woff2",
    "editions.js": "text/javascript", "editions.css": "text/css", "inter-latin.woff2": "font/woff2",
    "style.css": "text/css", "studio.css": "text/css", "app.js": "text/javascript",
    "locale.js": "text/javascript",
    "widgets.js": "text/javascript", "studio.js": "text/javascript", "templates.json": "application/json",
    "views.js": "text/javascript", "plots.js": "text/javascript",
    "space-grotesk-latin.woff2": "font/woff2", "ibm-plex-mono-500-latin.woff2": "font/woff2",
    **{f"cover-{view}-{lang}.webp": "image/webp" for view in VIEWS for lang in i18n.LANGUAGES},
}
COOKIE = "; HttpOnly; SameSite=Lax; Path=/"


def _view_signature(key, bid):
    return hmac.digest(key, bid.encode("ascii"), "sha256").hex()


def _view_grants(key, cookies):
    """One session cookie per redeemed board keeps other open tabs working."""
    grants = set()
    for name, item in cookies.items():
        match = re.fullmatch(r"oad_board_([a-f0-9]{24})", name)
        if match and secrets.compare_digest(item.value.encode(), _view_signature(key, match[1]).encode()):
            grants.add(match[1])
    return grants


def _owner_signature(key):
    """Separate from board grants. Only a redeemed start link sets this cookie."""
    return hmac.digest(key, b"home", "sha256").hex()


def work(relay, stop):
    while not stop.is_set():
        relay.wake.clear()
        try:
            if relay.tick() == 32:
                continue
        except (OSError,sqlite3.Error,RuntimeError,ValueError,Problem,connectors.ConnectorError):
            # Transient SQLite failures should not stop future scheduled jobs.
            if stop.wait(3):
                break
        relay.wake.wait(10)


def page(title, body):
    return f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · OpenAgent Dashboard</title>
<style>body{{background:#f6f8fc;color:#15253d;font:16px/1.75 system-ui,sans-serif;margin:12vh auto;padding:20px;max-width:575px}}
main{{border:1px solid #dbe2ef;border-radius:18px;background:white;padding:7%}}b,a{{color:#2454e7}}
p,code,h2{{overflow-wrap:anywhere}}button,select{{font:inherit;max-width:100%;padding:9px 18px;border-radius:8px;border:1px solid #bbc8db}}
button{{border:0;background:#2454e7;color:white;cursor:pointer}}code{{display:block;background:#edf3ff;padding:12px;user-select:all}}small{{color:#506280}}</style>
<main><b>OpenAgent Dashboard　·　LS-Labs</b><h2>{esc(title)}</h2>{body}</main></html>"""


def parse_form(body):
    try:
        fields = parse_qs(body, max_num_fields=20, keep_blank_values=True, errors="strict")
    except ValueError as exc:
        raise Problem("表單格式錯誤。") from exc
    if any(len(values) != 1 for values in fields.values()):
        raise Problem("表單欄位重複。")
    return {k: v[0] for k, v in fields.items()}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(12)
        self.r = self.server.relay

    def log_message(self, *args):
        # URLs can contain OAuth codes and single-use links.
        pass

    @property
    def lang(self):
        try:
            chosen = SimpleCookie(self.headers.get("Cookie", "")).get(i18n.COOKIE)
        except CookieError:
            chosen = None
        return i18n.choose(chosen.value if chosen else "", self.headers.get("Accept-Language", ""))

    def send(self, data="", status=200, mime="text/html", **headers):
        if isinstance(data, dict):
            data, mime = dump(i18n.payload(data, self.lang)), "application/json"
        elif isinstance(data, str) and mime == "text/html" and "<body data-translate" not in data:
            # Pages with the language menu translate themselves.
            data = i18n.page(data, self.lang)
        if isinstance(data, str):
            data = data.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime if mime.startswith(("image/", "font/")) else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'self' https://accounts.google.com https://www.perplexity.ai",
        )
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(data)

    def error(self, exc):
        code = getattr(exc, "status", 400)
        if self.path.startswith("/api/"):
            return self.send({"error": str(exc)}, code)
        retry = ""
        if getattr(self, "retry", None):
            label = getattr(self, "retry_label", "返回設定，重新嘗試")
            retry = f'<p><a href="{esc(self.retry())}">{esc(label)}</a></p>'
        return self.send(page("無法完成操作", "<p>" + esc(str(exc)) + "</p>" + retry), code)

    def redirect(self, url, cookie=None):
        headers = {"Set_Cookie": cookie + COOKIE} if cookie else {}
        return self.send(status=303, Location=url, **headers)

    def do_GET(self):
        try:
            if self.command=="POST":
                # On Windows, closing a socket with an unread body can turn a
                # 401 response into a reset. Buffer only bounded loopback input.
                raw=self.headers.get("Content-Length","")
                if not re.fullmatch("[0-9]{1,6}",raw) or int(raw)>128*1024:
                    raise Problem("內容太大或缺少長度。",413)
                self.body=self.rfile.read(int(raw))
                if len(self.body)!=int(raw):
                    raise Problem("內容長度不符。")
            self.dispatch()
        except (Problem, connectors.ConnectorError) as exc:
            self.error(exc)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return  # The client disconnected before the response could be sent.
        except (OSError,sqlite3.Error,RuntimeError,LookupError,ValueError,TypeError,ArithmeticError) as exc:
            lifecycle.record(exc, self.r.home)
            message = (
                "程式遇到沒有預期的狀況。請重試一次。"
                "如果仍然失敗，請到 GitHub 回報，附上資料目錄裡 service.log 的最後一行。"
            )
            self.error(Problem(message, 500))

    do_POST = do_GET

    def identify(self):
        self.post = self.command == "POST"
        if (
            self.headers.get("Host") != urlsplit(self.r.origin).netloc
            or self.headers.get("Origin", self.r.origin) != self.r.origin
            or (self.post and self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin")
        ):
            raise Problem("只接受本機請求。", 403)
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        self.sid = cookie["oad_auth"].value if "oad_auth" in cookie else ""
        self.setup_token = cookie["oad_setup"].value if "oad_setup" in cookie else ""
        self.viewer = "oad_view" in cookie and secrets.compare_digest(
            cookie["oad_view"].value.encode(), self.r.viewer.encode()
        )
        self.grants = _view_grants(self.server.view_key, cookie)
        self.owner = "oad_home" in cookie and secrets.compare_digest(
            cookie["oad_home"].value.encode(), _owner_signature(self.server.view_key).encode()
        )
        auth = self.headers.get("Authorization", "")
        self.key = auth[7:] if auth.startswith("Bearer ") else ""
        self.admin = secrets.compare_digest(self.key.encode(), self.r.admin.encode())

    def owner_cookie(self):
        return "oad_home=" + _owner_signature(self.server.view_key) + COOKIE

    def enter(self, ticket):
        bid = self.r.tickets.get("enter", ticket)
        if not bid:
            return self.redirect("/", "oad_view=" + self.r.viewer)
        if not re.fullmatch(r"[a-f0-9]{24}", bid):
            raise Problem("看板識別碼不符。", 403)
        grant = "oad_board_" + bid + "=" + _view_signature(self.server.view_key, bid)
        return self.redirect("/b/" + bid, grant)

    def dispatch(self):
        self.identify()
        url = urlsplit(self.path)
        path = url.path
        if path.startswith("/api/"):
            return self.api(path)
        if match := re.fullmatch("/(welcome|setup|layout)/([A-Za-z0-9_-]+)", path):
            return consent.form(self, *match.groups())
        if path.startswith("/connect/"):
            return self.connect(path[9:])
        if not self.post:
            return self._get_page(path, url.query)
        if path.startswith("/choose/"):
            return self.choose(path[8:])
        raise Problem("找不到此頁。", 404)

    def _get_page(self, path, query):
        """Only GET routes reach the file, callback and viewer handlers."""
        if path == "/health":
            self.send({"service": "open-agent-dashboard", "protocol": 1})
        elif path == "/home":
            consent.home(self)
        elif match := re.fullmatch("/manage/([a-f0-9]{24})", path):
            consent.manage(self, match[1])
        elif path == "/oauth/perplexity":
            consent.callback(self, parse_form(query))
        elif path == "/oauth/gmail":
            consent.gmail_return(self, parse_form(query))
        elif path == "/oauth/callback":
            self.oauth(parse_form(query))
        elif path.startswith("/static/") and path[8:] in MIME:
            name = path[8:]
            self.send((STATIC / name).read_bytes(), mime=MIME[name])
        elif path.startswith("/enter/"):
            self.enter(path[7:])
        elif path == "/" or re.fullmatch("/b/[a-f0-9]+", path):
            self._viewer_page(path)
        else:
            raise Problem("找不到此頁。", 404)

    def _viewer_page(self, path):
        if not self.viewer and not self.grants:
            return self.send(
                page(
                    "在本機開啟看板",
                    "<p>Windows 請再雙擊一次 OpenAgentDashboard.cmd。</p>"
                    "<p>其他系統請在專案資料夾執行：</p><code>uv run --frozen open_agent_dashboard.py open</code>"
                    "<p>要給別人看，請在看板上選「匯出」。這個網址只能在這台電腦開啟。</p>",
                ),
                401,
            )
        if not self.viewer and path[3:] not in self.grants:
            raise Problem("這個檢視連結不包含此看板。", 403)
        return self.send((STATIC / "index.html").read_bytes())

    def data(self, form=False):
        allowed = "application/x-www-form-urlencoded" if form else "application/json"
        if self.headers.get_content_type() != allowed:
            raise Problem("Content-Type 不符。", 415)
        try:
            s = self.body.decode("utf-8")
            if form:
                return parse_form(s)
            value = json.loads(s)
        except (ValueError, RecursionError) as exc:
            raise Problem("請檢查內容格式。") from exc
        if not isinstance(value, dict):
            raise Problem("請傳入 JSON 物件。")
        return value

    def api(self, path):
        r = self.r
        reports = re.fullmatch("/api/sources/([a-f0-9]+)/reports", path)
        if self.post and reports:
            sid = reports[1]
            if not (self.admin or (self.key and r.agent_ok(sid, self.key))):
                raise Problem("回報授權無效。", 401)
            return self.send(r.report(sid, self.data(), None if self.admin else self.key))
        if not self.admin and (self.post or not (self.viewer or self.grants)):
            raise Problem("需要授權。", 401)
        if self.post:
            return self.admin_post(path, self.data())
        if not self.admin and not self.viewer:
            return self.scoped_read(path)
        return self._full_read(path)

    def _full_read(self, path):
        """Routes available to a full viewer or an administrator."""
        r = self.r
        if path == "/api/catalog":
            return self.send(r.catalog())
        if path == "/api/boards":
            return self.send(r.boards())
        if match := re.fullmatch("/api/boards/([a-f0-9]+)(/recipe)?", path):
            if match[2]:
                return self.send(r.recipe(match[1]))
            item = r.read(match[1])
            if self.admin:
                item["url"] = r.viewer_url(match[1])
                return self.send(item)
            return self.send(self.manageable(item))
        raise Problem("沒有此 API。", 404)

    def scoped_read(self, path):
        if path == "/api/boards":
            items = self.r.boards()["boards"]
            return self.send({"boards": [item for item in items if item["id"] in self.grants]})
        match = re.fullmatch("/api/boards/([a-f0-9]+)", path)
        if not match or match[1] not in self.grants:
            raise Problem("這個檢視連結只允許讀取指定看板。", 403)
        item = self.r.read(match[1])
        item.get("automation", {}).pop("reusable", None)
        return self.send(self.manageable(item))

    def manageable(self, item):
        """Tell the page where setup continues, only for a browser allowed to open it."""
        if "automation" in item and not item["demo"] and consent.may_manage(self, item["id"]):
            item["setup"] = "/manage/" + item["id"]
        return item

    def admin_post(self, path, body):
        if path == "/api/stop":
            self.send({"stopped": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if match := re.fullmatch("/api/boards/([a-f0-9]+)/(sources|refresh|setup|pause|resume|revise)", path):
            result = self._board_action(*match.groups(), body)
        elif match := re.fullmatch("/api/sources/([a-f0-9]+)/(connect|unbind)", path):
            if match[2] == "connect":
                result = self.r.connect(match[1])
            else:
                self.r.unbind(match[1])
                result = {"disconnected": True}
        else:
            result = self._server_action(path, body)
        self.send(result)

    def _board_action(self, bid, action, body):
        if action == "setup":
            return {"url": automation.setup_url(self.r, bid)}
        if action == "sources":
            return self.r.add_source(bid, body.get("source"))
        if action == "refresh":
            return self.r.refresh(bid)
        return automation.control(self.r, bid, action, body)

    def _server_action(self, path, body):
        if path == "/api/welcome":
            result = {"url": consent.welcome_url(self.r)}
        elif path == "/api/sample":
            result = automation.sample(self.r)
        elif path == "/api/propose":
            result = automation.propose(self.r, body)
        elif path == "/api/automate":
            result = automation.create(self.r, body, check=True)
        elif path == "/api/open":
            result = {"url": self.r.viewer_url()}
        elif path == "/api/demo":
            result = self.r.demo()
        elif path == "/api/boards":
            result = self.r.create(body)
        else:
            raise Problem("沒有此 API。", 404)
        return result

    def connect(self, ticket):
        r = self.r
        sid = r.tickets.get("connect", ticket, once=False)
        row = r.source(sid)
        consent.native_return(self, row["board"])
        spec = json.loads(row["spec"])
        p = spec["provider"]
        fields = "、".join(esc(m["label"]) + " (" + esc(m["key"]) + ")" for m in spec["metrics"])
        if not self.post:
            field = ""
            if p == "github_report":
                expl = (
                    "同步來源為 "
                    + esc(row["target"])
                    + " 的預設分支。請只授予此資料庫 Contents 唯讀權限，權杖會加密留在本機，勿貼入聊天。"
                )
                label = "啟用定時讀取"
                field = '<label>GitHub fine-grained token<br><input type="password" name="token" required autocomplete="off" maxlength="512"></label><p></p>'
            elif p == "inbox":
                expl = "允許本機 OpenAgent Dashboard Agent 回報下列每日數字，另產生僅能寫入此來源的金鑰。再次授權會更換舊金鑰。"
                label = "允許接收回報"
            elif not connectors.google_ready():
                return self.send(
                    page(
                        "尚未設定 Google OAuth",
                        "<p>主機首次使用 Google 來源時，需要設定用戶端。請參閱專案的 docs/GOOGLE.md，完成後請 Agent 重新產生連結。</p>",
                    )
                )
            else:
                expl = "使用 Google 唯讀授權。下一步由你選擇要持續同步的資源，本機 Agent 能讀取同步後的資料。"
                label = "前往 Google 授權"
            return self.send(
                page(
                    "連接資料來源",
                    f'<p>{esc(row["title"])} ／ {esc(spec["label"])} · {p}</p><p>{fields}</p><p>{expl}</p><form method="post">{field}<button name="approve" value="yes">{label}</button></form><p><small>若非本人提出，關閉頁面即可。</small></p>',
                )
            )
        form = self.data(True)
        if form.get("approve") != "yes":
            raise Problem("請先確認。")
        r.tickets.get("connect", ticket)
        if p == "github_report":
            r.bind_report(sid, form.get("token", ""))
            return self.send(
                page(
                    "已排入同步",
                    "<p>請讓資料來源的代理按約定更新日報，實際存取狀態以首次同步結果為準。</p>",
                )
            )
        if p == "inbox":
            key = r.bind_inbox(sid)
            back = f'<p><a href="{esc(self.forward())}">繼續設定</a></p>' if hasattr(self, "forward") else ""
            return self.send(
                page(
                    "已開通回報",
                    f'<p>本機 Agent 已能使用 dashboard_submit_report。其他可信程式可用下方專用 Bearer 金鑰回報，僅顯示一次。無需在對話傳遞。</p><code>{key}</code><p>本機接收網址</p><code>{r.origin}/api/sources/{sid}/reports</code><p>此來源需要回報端主動送件。</p>{back}<a href="{r.viewer_url(row["board"])}">查看看板</a>',
                )
            )
        verifier = secrets.token_urlsafe(48)
        browser = secrets.token_urlsafe(24)
        state = r.tickets.issue("oauth", (sid, browser, verifier, consent.epoch(r, sid)))
        dest = connectors.oauth_url(r.origin + "/oauth/callback", state, verifier, p)
        return self.send(status=303, Location=dest, Set_Cookie="oad_auth=" + browser + COOKIE)

    def oauth(self, params):
        r = self.r
        state = params.get("state", "")
        sid, browser, verifier, epoch = r.tickets.get("oauth", state, once=False)
        if self.sid != browser:
            raise Problem("請回原本的瀏覽器重新連線。", 403)
        r.tickets.get("oauth", state)
        row = r.source(sid)
        consent.native_return(self, row["board"])
        consent.check_epoch(r, sid, epoch)
        if not params.get("code"):
            raise Problem("沒有取得授權。")
        p = json.loads(row["spec"])["provider"]
        creds = connectors.exchange(params["code"], r.origin + "/oauth/callback", verifier, p)
        targets = [
            item
            for item in connectors.list_targets(p, creds)
            if not row["target"] or item["id"] == row["target"]
        ]
        if not targets:
            raise Problem("帳戶沒有符合要求的資源，請確認授權範圍及帳戶。")
        ticket = r.tickets.issue("choose", (sid, browser, creds, [v["id"] for v in targets], epoch))
        options = "".join(f'<option value="{esc(x["id"])}">{esc(x["label"])}</option>' for x in targets)
        return self.send(
            page(
                "選擇要同步的資源",
                f'<p>{esc(row["title"])} ／ {p}</p><form method="post" action="/choose/{ticket}"><select name="target" required>{options}</select><p><button>確認並啟用排程</button></p></form>',
            )
        )

    def choose(self, ticket):
        r = self.r
        sid, browser, creds, allowed, epoch = r.tickets.get("choose", ticket, once=False)
        target = self.data(True).get("target")
        if browser != self.sid or target not in allowed:
            raise Problem("資源未授權。", 403)
        r.tickets.get("choose", ticket)
        consent.native_return(self, r.source(sid)["board"])
        consent.check_epoch(r, sid, epoch)
        r.bind_google(sid, target, creds)
        if hasattr(self, "forward"):
            return self.redirect(self.forward())
        link = r.viewer_url(r.source(sid)["board"])
        return self.send(
            page(
                "已啟用自動更新",
                f'<p>第一次同步已排入佇列。可以關閉此頁。</p><a href="{link}">開啟看板</a>',
            )
        )


class Server(ThreadingHTTPServer):
    def server_bind(self):
        # The standard class looks up this computer's name between bind and listen.
        # On macOS that can take seconds, and connections hang instead of being refused.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def create_server(relay, port):
    srv = Server(("127.0.0.1", port), Handler)
    srv.view_key = secrets.token_bytes(32)
    srv.relay = relay
    return srv
