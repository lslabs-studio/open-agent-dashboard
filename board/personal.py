"""Owner-only authorizations. Schedulers and viewers never receive the mailbox credential."""

import json
import secrets

from cryptography.fernet import InvalidToken

from . import agent_mail, automation, gmail, gmail_app, grok, planner, workflow
from .spec import BUILTIN, PUBLIC, Problem, check_keys, dump


def stamp(db, bid):
    """Bind approval to the presented plan, source identities and the Gmail account."""
    account = db.execute("SELECT grant_id FROM owner_mail").fetchone()
    rows = db.execute(
        """SELECT p.version,r.source,r.epoch FROM plans p JOIN sources s ON s.board=p.board
                       JOIN roles r ON r.source=s.id WHERE p.board=? ORDER BY r.source""",
        (bid,),
    )
    active = db.execute(
        "SELECT source,epoch FROM roles WHERE driver='agent_mail' ORDER BY source"
    )
    return (
        account[0] if account else None,
        tuple(tuple(row) for row in rows),
        tuple(tuple(r) for r in active),
    )


def _verify(db, bid, grant):
    if stamp(db, bid)[:2] != grant[:2]:
        raise Problem("來源、分工或信箱已變更，請重新核對後再允許。", 409)


def _decrypt(relay, value):
    try:
        return json.loads(relay.vault().decrypt(value.encode()))
    except (InvalidToken, ValueError):
        raise Problem("無法開啟本機授權，請解除後重新連線。") from None


def _encrypted(relay, credentials):
    return relay.vault().encrypt(dump(credentials).encode()).decode()


def save_mailbox(relay, bid, grant, creds):
    with relay.db(True) as db:
        _verify(db, bid, grant)
        if grant[0]:
            raise Problem("已有 Gmail 連線，若需更換請先解除。", 409)
        db.execute(
            "INSERT INTO owner_mail VALUES(1,?,?)",
            (secrets.token_hex(16), _encrypted(relay, creds)),
        )


def forget(relay, bid, grant):
    with relay.db(True) as db:
        _verify(db, bid, grant)
        if stamp(db, bid)[2] != grant[2]:
            raise Problem("使用此信箱的看板或工作已經變更，請重新核對後解除。", 409)
        db.execute("DELETE FROM owner_mail")
        bound = db.execute(
            "SELECT source FROM roles WHERE driver='agent_mail'"
        ).fetchall()
        for row in bound:
            workflow.reset(
                db,
                workflow.role(db, row[0]),
                ("待連結", "waiting", "已解除 Gmail，先前資料保留。"),
                relay.clock(),
            )
            db.execute(
                """UPDATE sources SET generation=generation+1,lease=NULL,next=NULL,credential=NULL,
                          state='auth_required',error=NULL WHERE id=?""",
                (row[0],),
            )


def _available(db, bid):
    rows = db.execute(
        "SELECT id FROM sources WHERE board=? AND state='auth_required' ORDER BY rowid",
        (bid,),
    ).fetchall()
    by_brand = {}
    for row in rows:
        role = workflow.role(db, row[0])
        need = json.loads(role["need"])
        if need["kind"] in PUBLIC:
            continue
        favorite = need["preferred"]
        if favorite:
            brands = [favorite]
        elif need["kind"] in ("instagram", "threads", "facebook"):
            brands = ["Muse"]
        elif need["kind"] == "x":
            brands = ["Grok Bot"]
        else:
            brands = ["Dots"]
        for brand in brands:
            if brand in ("Muse", "Dots", "Grok Bot"):
                by_brand.setdefault(brand, []).append(role)
    return by_brand


def _controls(relay, db, bid):
    offers = []
    query = """SELECT g.source,g.routine,r.driver,r.secret,r.need,p.body,p.paused FROM grok_stops g
             JOIN roles r ON r.source=g.source JOIN sources s ON s.id=r.source
             JOIN plans p ON s.board=p.board WHERE s.board=? ORDER BY g.rowid DESC"""
    for row in db.execute(query, (bid,)):
        creds = grok.control_credentials(row["routine"])
        rid = creds["routine_id"]
        controls = [("停止原平台排程", grok.link(creds, "stop"))]
        item = {
            "id": row["source"],
            "label": json.loads(row["need"])["label"] + " · " + rid[:8],
            "buttons": controls,
        }
        active = _decrypt(relay, row["secret"]) if row["driver"] == "grok" else None
        if active and active["routine_name"] == creds["routine_name"]:
            controls.insert(0, ("暫停原平台排程", grok.link(creds, "pause")))
            if not row["paused"]:
                controls.insert(1, ("恢復原平台排程", grok.link(creds, "resume")))
                try:
                    item["link"] = grok.link(
                        grok.update_plan(active, json.loads(row["body"]))
                    )
                except Problem:
                    item["label"] += " · 請檢查交件位置或重新連線"
        else:
            item["label"] += " · 本機已解除"
        offers.append(item)
    return offers


def _label(role):
    need = json.loads(role["need"])
    fields = BUILTIN.get(need["kind"], planner.SOCIAL_FIELDS)
    metrics = "、".join(fields[k][0] for k in need["metrics"])
    target = role["target"] or need["target"]
    return " ".join(x for x in (planner.KINDS[need["kind"]], target, metrics) if x)


def _sender(relay, db, stored, brands):
    if not stored:
        return None
    count = db.execute("""SELECT COUNT(DISTINCT board) FROM sources s JOIN roles r ON s.id=r.source
                         WHERE r.driver='agent_mail'""").fetchone()[0]
    try:
        account = _decrypt(relay, stored["secret"])
    except Problem:
        return {
            "address": "無法讀取，請先解除舊連線",
            "mode": "broken",
            "boards": count,
        }
    saved = {}
    for brand in brands:
        if brand not in ("Muse", "Dots"):
            continue
        rows = db.execute(
            """SELECT secret FROM roles WHERE driver='agent_mail' AND agent=?
                          AND verified_day IS NOT NULL""",
            (brand,),
        )
        recipients = set()
        for row in rows:
            scope = _decrypt(relay, row[0])
            if scope["grant"] == stored["grant_id"]:
                recipients.add(scope["recipient"])
        if len(recipients) == 1:
            saved[brand] = recipients.pop()
    return {
        "address": account["address"],
        "mode": "gmail_app" if account["provider"] == "gmail_app" else "oauth",
        "boards": count,
        "saved": saved,
    }


def options(relay, bid):
    with relay.db() as db:
        groups = _available(db, bid)
        available = {
            brand: [_label(r) for r in roles] for brand, roles in groups.items()
        }
        brands = {role["source"]: brand for brand, roles in groups.items() for role in roles}
        stored = db.execute("SELECT * FROM owner_mail").fetchone()
        mailbox = _sender(relay, db, stored, available)
        return {
            "gmail_ready": gmail.ready(),
            "mailbox": mailbox,
            "available": available,
            "brands": brands,
            "grok": _controls(relay, db, bid),
        }


def _agree(form):
    if form.get("allow_cost") != "yes":
        raise Problem("請先核對交辦來源及帳號用量。")


def attach_mail(relay, bid, grant, form):
    check_keys(form, "action brand recipient allow_cost")
    _agree(form)
    brand = form.get("brand")
    recipient = agent_mail.check_recipient(brand, form.get("recipient"))
    with relay.db(True) as db:
        _verify(db, bid, grant)
        roles = _available(db, bid).get(brand)
        if not grant[0] or not roles:
            raise Problem("請先連結本人的 Gmail，並確認仍有相符的工作。")
        for role in roles:
            need = json.loads(role["need"])
            creds = {
                "brand": brand,
                "recipient": recipient,
                "grant": grant[0],
                "target": role["target"] or need["target"],
                "kind": need["kind"],
                "metrics": need["metrics"],
                "allow_cost": True,
            }
            automation._install(
                relay,
                db,
                role,
                (
                    brand,
                    "agent_mail",
                    "OpenAgent Dashboard 每期交辦一次，等候本人助理回信並核對數值。",
                ),
                creds,
            )
    relay.wake.set()


def attach_grok(relay, bid, grant, form):
    check_keys(form, "action folder repo read_token allow_cost")
    _agree(form)
    with relay.db() as db:
        _verify(db, bid, grant)
        pending = _available(db, bid).get("Grok Bot")
        if not pending:
            raise Problem("這張看板沒有待連線的 Grok Bot 工作。")
        role = pending[0]
    need = json.loads(role["need"])
    need["target"] = role["target"] or need["target"]
    args = {k: v for k, v in form.items() if k in ("folder", "repo", "read_token")}
    creds = grok.prepare(
        dict(args, provider="grok", allow_cost=True), need, json.loads(role["body"])
    )
    with relay.db(True) as db:
        _verify(db, bid, grant)
        automation._install(
            relay,
            db,
            role,
            (
                "Grok Bot",
                "grok",
                "請在 Grok Bot 確認送出並核准。收到本期資料前不算成功。",
            ),
            creds,
        )
        db.execute(
            "INSERT INTO grok_stops VALUES(?,?)", (role["source"], creds["routine_name"])
        )
    relay.wake.set()
    return role["source"]


def process_form(relay, bid, grant, form):
    """Apply one approval. Returns the source when the owner still has to act on it."""
    action = form["action"]
    if action == "mail_agent":
        return attach_mail(relay, bid, grant, form)
    if action == "grok":
        return attach_grok(relay, bid, grant, form)
    if form.get("confirm") != "yes":
        raise Problem("請先確認這次的信箱授權。")
    if action == "forget_gmail":
        check_keys(form, "action confirm")
        return forget(relay, bid, grant)
    check_keys(form, "action address app_password confirm")
    with relay.db() as db:
        _verify(db, bid, grant)
        if grant[0]:
            raise Problem("請先解除原有信箱。", 409)
    creds = gmail_app.check(form.get("address"), form.get("app_password"))
    save_mailbox(relay, bid, grant, creds)
    return None


def mail_credentials(relay, grant):
    with relay.db() as db:
        row = db.execute(
            "SELECT secret FROM owner_mail WHERE grant_id=?", (grant,)
        ).fetchone()
        if not row:
            raise Problem("Gmail 已解除，已停止寄件。")
        return _decrypt(relay, row[0])


def rotate(relay, grant, creds):
    with relay.db(True) as db:
        db.execute(
            "UPDATE owner_mail SET secret=? WHERE grant_id=?",
            (_encrypted(relay, creds), grant),
        )
