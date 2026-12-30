"""Short-lived owner forms. Browser inputs never select a board or a role's scope."""

import re
import secrets
from functools import partial
from urllib.parse import parse_qsl, urlencode, urlsplit

from . import (
    automation,
    connectors,
    delivery,
    gmail,
    i18n,
    layouts,
    lifecycle,
    onboarding,
    personal,
    wizard,
    workflow,
    zones,
)
from .spec import PUBLIC, Problem, check_keys

_FIELDS = {
    "local": ("url", "token"),
    "csv": ("path",),
    "github_report": ("name", "repo", "read_token"),
    "hermes": ("url", "token"),
    "perplexity": (),
}
_METERED = {"perplexity", "hermes"}


def welcome_url(relay):
    return relay.origin + "/welcome/" + relay.tickets.issue("welcome", True)


def home(request):
    """Issue another one-time start link to a browser that already redeemed one.

    Board and setup links do not carry this right, so their holders see how to
    open the start page from the computer instead.
    """
    if request.owner:
        return request.redirect(welcome_url(request.r))
    return request.send(onboarding.locked_home(), 401)


def setup_url(relay, bid, step=None, via=None):
    """A fresh setup ticket opened at one step. The step only selects what to show."""
    query = {key: value for key, value in (("step", step), ("via", via)) if value}
    return automation.setup_url(relay, bid) + ("?" + urlencode(query) if query else "")


def _next(relay, bid, step=None):
    """Where the owner continues after finishing a step."""
    return setup_url(relay, bid, wizard.upcoming(relay.read(bid)["automation"], step))


def _view(request):
    """Which step the address asks for. Anything unexpected shows the default step."""
    query = dict(parse_qsl(urlsplit(request.path).query))
    step, via = query.get("step", ""), query.get("via", "")
    return (
        step if re.fullmatch("[a-f0-9]{1,64}|notify|done", step) else None,
        via if re.fullmatch("[a-z_]{1,20}", via) else None,
    )


def _returning(request):
    """The board and step this browser had open in setup, while that visit is recent."""
    try:
        return request.r.tickets.get("return", request.setup_token, once=False)
    except Problem:
        return None, None


def may_manage(request, bid):
    """Owners, or a browser already inside this board's setup. Never a plain viewer."""
    return request.owner or _returning(request)[0] == bid


def manage(request, bid):
    """Send an authorized browser back to setup with a new one-time ticket."""
    if not may_manage(request, bid):
        return request.send(onboarding.locked_home(), 401)
    board = request.r.read(bid)
    if board["demo"] or not board.get("automation"):
        raise Problem("示範看板不需要設定。")
    return request.redirect(setup_url(request.r, bid, *_view(request)))


def _boards(relay):
    boards = relay.boards()["boards"]
    with relay.db() as db:
        plans = {row[0] for row in db.execute("SELECT board FROM plans")}
    for item in boards:
        bid = item["id"]
        item["url"] = relay.viewer_url(bid)
        if not item["demo"] and bid in plans:
            item["setup_url"] = automation.setup_url(relay, bid)
            item["progress"] = wizard.progress(relay.read(bid)["automation"])
    return boards


def _welcome(request, endpoint):
    relay = request.r
    if not request.post:
        return request.send(
            onboarding.welcome(endpoint, _boards(relay)), Set_Cookie=request.owner_cookie()
        )
    request.retry = partial(welcome_url, relay)
    form = request.data(True)
    if form.get("action") == "sample":
        check_keys(form, "action")
        return request.redirect(automation.sample(relay)["url"])
    check_keys(form, "goal layout timezone")
    goal = " ".join(form.get("goal", "").splitlines()).strip()
    body = {"goal": goal}
    if zones.valid(form.get("timezone")):
        body["timezone"] = form["timezone"]
    if form.get("layout"):
        body["layout"] = layouts.parse_form(form["layout"])
    try:
        result = automation.create(relay, body, check=True)
    except Problem as exc:
        # Stay on the start page with the sentence intact, beside something that works.
        again = urlsplit(welcome_url(relay)).path
        page = onboarding.welcome(again, _boards(relay), goal, i18n.translate(str(exc), request.lang))
        return request.send(page, exc.status)
    info = result["automation"]
    if not info["notify"] and all(role["kind"] in PUBLIC for role in info["roles"]):
        return request.redirect(result["url"])
    return request.redirect(result["setup_url"])


def _page(request, endpoint, board, view):
    relay = request.r
    info = board["automation"]
    bid = board["id"]
    native = {
        role["source_id"]: relay.connect(role["source_id"])["url"]
        for role in info["roles"]
        if role["kind"] not in PUBLIC and not role["preferred"]
    }
    with relay.db() as db:
        reusable = set(workflow.matches(db, bid, relay.clock()))
    options = {
        "origin": relay.origin,
        "owner": request.owner,
        "personal": personal.options(relay, bid),
        "url": relay.viewer_url(bid),
        "google_ready": connectors.google_ready(),
        "native": native,
        "channels": ["local", "telegram"] if info["notify"] else [],
        "providers": list(_FIELDS),
        "channel": info["channel"],
        "reusable": reusable,
    }
    token = relay.tickets.issue("return", (bid, view[0]))
    return request.send(
        wizard.render(endpoint, board, options, *view),
        Set_Cookie="oad_setup="
        + token
        + "; HttpOnly; SameSite=Lax; Path=/; Max-Age=900",
    )


def native_return(request, bid):
    """Only a browser which visited this board's setup may return to its owner controls."""
    permitted, step = _returning(request)
    if permitted == bid:
        request.retry = partial(setup_url, request.r, bid, step)
        request.forward = partial(_next, request.r, bid, step)


def epoch(relay, sid):
    with relay.db() as db:
        record = db.execute("SELECT epoch FROM roles WHERE source=?", (sid,)).fetchone()
        return record[0] if record else None


def check_epoch(relay, sid, expected):
    if epoch(relay, sid) != expected:
        raise Problem("此來源的授權已變更。請重新連線。", 409)


def _authorize(request, bid, sid):
    from . import remote

    relay = request.r
    entry = {
        "board": bid,
        "source": sid,
        "browser": secrets.token_urlsafe(24),
        "epoch": epoch(relay, sid),
    }
    state = relay.tickets.issue("perplexity", entry)
    callback_url = relay.origin + "/oauth/perplexity"
    dest, entry["session"] = remote.start_auth("perplexity", callback_url, state)
    return request.redirect(dest, "oad_auth=" + entry["browser"])


def _gmail(request, bid, form, view):
    check_keys(form, "action")
    relay = request.r
    if request.grant[0]:
        raise Problem("請先解除原有 Gmail。", 409)
    entry = {
        "board": bid,
        "grant": request.grant,
        "browser": secrets.token_urlsafe(24),
        "view": view,
    }
    state = relay.tickets.issue("gmail", entry)
    dest, entry["session"] = gmail.start_auth(relay.origin + "/oauth/gmail", state)
    return request.redirect(dest, "oad_auth=" + entry["browser"])


def gmail_return(request, params):
    relay = request.r
    state = params.get("state", "")
    entry = relay.tickets.get("gmail", state, once=False)
    if request.sid != entry["browser"] or "session" not in entry:
        raise Problem("請回原本開啟授權的瀏覽器。", 403)
    relay.tickets.get("gmail", state)
    request.retry = partial(setup_url, relay, entry["board"], *entry["view"])
    if params.get("error") or not params.get("code"):
        raise Problem("未完成 Gmail 授權。")
    creds = gmail.finish_auth(entry["session"], params["code"])
    personal.save_mailbox(relay, entry["board"], entry["grant"], creds)
    return request.redirect(request.retry())


def callback(request, params):
    from . import remote

    relay = request.r
    state = params.get("state", "")
    entry = relay.tickets.get("perplexity", state, once=False)
    if request.sid != entry["browser"] or "session" not in entry:
        raise Problem("請回原本的瀏覽器重新連線。", 403)
    relay.tickets.get("perplexity", state)
    request.retry = partial(setup_url, relay, entry["board"], entry["source"])
    if params.get("error") or not params.get("code"):
        raise Problem("未完成 Perplexity 授權。")
    sid = entry["source"]
    check_epoch(relay, sid, entry["epoch"])
    credentials = remote.finish_auth(entry["session"], params["code"])
    check_epoch(relay, sid, entry["epoch"])
    automation.bind(relay, sid, dict(credentials, allow_cost=True))
    return request.redirect(_next(relay, entry["board"], sid))


def _google_client(relay, form):
    check_keys(form, "action client_id client_secret")
    if connectors.google_ready():
        raise Problem("這台電腦已有 Google 登入設定。", 409)
    client_id, secret = (form.get(key, "").strip() for key in ("client_id", "client_secret"))
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,200}\.apps\.googleusercontent\.com", client_id):
        raise Problem("Client ID 應以 .apps.googleusercontent.com 結尾，請重新複製。")
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}", secret):
        raise Problem("Client secret 格式不符，請重新複製。")
    lifecycle.save_google(relay.home, client_id, secret)


def _notify(relay, board, form):
    channel = form.get("channel")
    if channel != "off" and not board["automation"]["notify"]:
        raise Problem("請先為這張看板指定通知條件。")
    if channel == "telegram":
        check_keys(form, "action channel token chat_id")
        credentials = {k: form.get(k, "") for k in ("token", "chat_id")}
        delivery.bind(relay, board["id"], channel, credentials)
    else:
        check_keys(form, "action channel")
        delivery.bind(relay, board["id"], channel)


def _credentials(form):
    provider = form.get("provider")
    if provider not in _FIELDS:
        raise Problem("請選擇支援的連線方式。")
    fields = _FIELDS[provider]
    keys = ["action", "source_id", "provider", *fields]
    if provider == "local":
        keys.append("multi")
    if provider in _METERED:
        keys.append("allow_cost")
        if form.get("allow_cost") != "yes":
            raise Problem("請先同意使用該帳號的額度。")
    check_keys(form, " ".join(keys))
    if not all(form.get(k, "").strip() for k in fields):
        raise Problem("請填寫此連線需要的欄位。")
    credentials = {k: form[k] for k in fields}
    credentials["provider"] = provider
    if provider in _METERED:
        credentials["allow_cost"] = True
    return credentials


def _role(relay, board, sid):
    if relay.source(sid)["board"] != board["id"]:
        raise Problem("此來源不在授權範圍內。", 403)
    for role in board["automation"]["roles"]:
        if role["source_id"] == sid and role["kind"] not in PUBLIC:
            return role
    raise Problem("此來源不需連線。", 403)


def _adjust(relay, bid, form):
    action = form["action"]
    if action == "rename":
        check_keys(form, "action title")
        return relay.rename(bid, form.get("title"))
    if action != "schedule":
        check_keys(form, "action")
        return automation.control(relay, bid, action, {})
    check_keys(form, "action daily_at weekday")
    day = form.get("weekday", "")
    if not re.fullmatch("daily|[0-6]", day):
        raise Problem("請選擇每天或每週的一天。")
    changes = {"daily_at": form.get("daily_at"), "weekday": None if day == "daily" else int(day)}
    return automation.control(relay, bid, "revise", changes)


def _delete(request, bid, form):
    check_keys(form, "action confirm")
    if not request.owner:
        raise Problem("請從這台電腦的首頁開啟設定，再刪除看板。", 403)
    if form.get("confirm") != "yes":
        raise Problem("請先確認要永久刪除。")
    request.r.delete(bid)
    return request.redirect("/home")


def _source_form(request, board, form, view):
    """Check the selected board and provider before binding any credentials."""
    relay = request.r
    bid = board["id"]
    action = form["action"]
    if action == "pair":
        check_keys(form, "action url token")
        automation.pair(relay, bid, _credentials(dict(form, provider="local")))
    elif action == "reuse":
        check_keys(form, "action")
        automation.reuse(relay, bid)
    elif action == "unbind":
        check_keys(form, "action source_id")
        relay.unbind(_role(relay, board, form.get("source_id"))["source_id"])
    elif action == "bind":
        role = _role(relay, board, form.get("source_id"))
        credentials = _credentials(form)
        sid, provider = role["source_id"], credentials["provider"]
        preferred = role["preferred"].lower()
        if provider in _METERED and preferred and provider not in preferred:
            raise Problem("請使用指定的 Agent。")
        if provider == "perplexity":
            return _authorize(request, bid, sid)
        automation.bind(relay, sid, credentials, multi=form.get("multi") == "yes")
        view = (sid, None)
    else:
        raise Problem("請選擇設定頁提供的操作。")
    return request.redirect(_after(relay, bid, action, view))


def _submit(request, board, form, view):
    relay = request.r
    bid = board["id"]
    action = form.get("action")
    if action == "gmail":
        return _gmail(request, bid, form, view)
    if action == "sample":
        check_keys(form, "action")
        return request.redirect(automation.sample(relay)["url"])
    if action in ("gmail_app", "mail_agent", "grok", "forget_gmail"):
        view = (personal.process_form(relay, bid, request.grant, form) or view[0], view[1])
    elif action == "google_client":
        _google_client(relay, form)
    elif action in ("pause", "resume", "schedule", "rename"):
        _adjust(relay, bid, form)
    elif action == "delete":
        return _delete(request, bid, form)
    elif action == "edit_layout":
        check_keys(form, "action")
        return request.redirect("/layout/" + relay.tickets.issue("layout", bid))
    elif action == "delivery":
        _notify(relay, board, form)
    elif action == "extend":
        check_keys(form, "action add_goal")
        automation.control(relay, bid, "revise", {"add_goal": form.get("add_goal")})
    elif action in ("pair", "reuse", "unbind", "bind"):
        return _source_form(request, board, form, view)
    else:
        raise Problem("請選擇設定頁提供的操作。")
    return request.redirect(_after(relay, bid, action, view))


def _after(relay, bid, action, view):
    step, via = view
    if action in ("gmail_app", "forget_gmail", "google_client"):
        return setup_url(relay, bid, step, via)  # More to do on the same route.
    if action in ("grok", "unbind"):
        return setup_url(relay, bid, step)
    if action in ("pause", "resume", "schedule", "rename"):
        return setup_url(relay, bid, "done")
    if action == "extend":
        return _next(relay, bid)
    return _next(relay, bid, step)


def _layout(request, endpoint, bid):
    if not request.post:
        return request.send(onboarding.layout_editor(endpoint, request.r.read(bid)))
    request.retry = partial(setup_url, request.r, bid, "done")
    data = request.data(True)
    if data != {"action": "cancel"}:
        check_keys(data, "action layout")
        if data.get("action") != "layout":
            raise Problem("此頁僅能編輯看板版面。")
        style = layouts.parse_form(data.get("layout"))
        automation.control(request.r, bid, "revise", {"layout": style})
    return request.redirect(request.retry())


def form(request, kind, ticket):
    """Redeem before parsing POST so concurrent submissions cannot share a grant."""
    try:
        value = request.r.tickets.get(kind, ticket, once=request.post)
    except Problem:
        if kind == "welcome" and request.owner:
            if not request.post:
                return home(request)  # The browser's Back button returns to a spent link.
            request.retry, request.retry_label = lambda: "/home", "回首頁，重新填寫"
        bid, _ = _returning(request)
        if kind == "setup" and bid:
            step, via = _view(request)
            if step in {source["id"] for source in request.r.read(bid)["sources"]} | {"notify", "done", None}:
                if not request.post:
                    return request.redirect(setup_url(request.r, bid, step, via))
                request.retry = partial(setup_url, request.r, bid, step, via)
        raise
    endpoint = "/" + kind + "/" + ticket
    if kind == "welcome":
        return _welcome(request, endpoint)
    if kind == "layout":
        return _layout(request, endpoint, value)
    value, request.grant = value
    board = request.r.read(value)
    if board["demo"] or not board.get("automation"):
        raise Problem("請選擇正式自動看板。")
    view = _view(request)
    if not request.post:
        return _page(request, endpoint, board, view)
    request.retry = partial(setup_url, request.r, value, *view)
    return _submit(request, board, request.data(True), view)
