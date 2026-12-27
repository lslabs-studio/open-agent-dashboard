"""Versioned board plans. Periods use the board's local calendar, observations their native day."""

import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from . import delivery, insights, planner
from .spec import dump


def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS plans(
        board TEXT PRIMARY KEY REFERENCES boards(id), body TEXT NOT NULL, paused INTEGER DEFAULT 0,
        first_due TEXT, version INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS owner_mail(
        slot INTEGER PRIMARY KEY CHECK(slot=1), grant_id TEXT NOT NULL, secret TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS roles(
        source TEXT PRIMARY KEY REFERENCES sources(id), need TEXT NOT NULL, agent TEXT, driver TEXT,
        reason TEXT, secret TEXT, epoch INTEGER DEFAULT 0, born TEXT, cycles INTEGER DEFAULT 0,
        last_cycle TEXT, verified_day TEXT, verified_at TEXT, ticket TEXT, task TEXT, phase TEXT);
    CREATE TABLE IF NOT EXISTS revisions(
        source TEXT, day TEXT, prior TEXT, replacement TEXT, recorded TEXT, epoch INTEGER);
    CREATE TABLE IF NOT EXISTS shared_inputs(
        source TEXT PRIMARY KEY REFERENCES roles(source), parent TEXT REFERENCES roles(source), epoch INTEGER);
    CREATE TABLE IF NOT EXISTS grok_stops(
        source TEXT REFERENCES roles(source), routine TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS receipts(
        source TEXT, epoch INTEGER, period TEXT, recorded TEXT, agent TEXT, through_day TEXT,
        PRIMARY KEY(source,epoch,period));
    """)
    if "begun" not in {r[1] for r in db.execute("PRAGMA table_info(roles)")}:
        db.execute("ALTER TABLE roles ADD COLUMN begun TEXT")
    delivery.setup(db)


def calendar(plan, now):
    zone = ZoneInfo(plan["timezone"])
    local = now.astimezone(zone)
    h, m = map(int, plan["daily_at"].split(":"))
    due = local.replace(hour=h, minute=m, second=0, microsecond=0, fold=0)
    weekday = plan["weekday"]
    step = timedelta(days=1 if weekday is None else 7)
    if weekday is not None:
        due -= timedelta(days=(local.weekday() - weekday) % 7)
    if due.astimezone(UTC) > now:
        due -= step
    return due.astimezone(UTC), (due + step).astimezone(UTC)


def cutoff(kind, plan, when):
    zone = {"github": "UTC", "gsc": "America/Los_Angeles"}.get(kind, plan["timezone"])
    today = when.astimezone(ZoneInfo(zone)).date()
    return today - timedelta(days={"github": 0, "gsc": 3}.get(kind, 1))


def add(db, bid, plan, now, demo=False):
    due = calendar(plan, now)[1].isoformat()
    db.execute(
        "INSERT INTO plans(board,body,first_due) VALUES(?,?,?)", (bid, dump(plan), due)
    )
    ids = db.execute("SELECT id FROM sources WHERE board=? ORDER BY rowid", (bid,))
    for row, need in zip(ids, plan["needs"], strict=True):
        add_role(db, row[0], need, due, demo)


def add_role(db, sid, need, due, demo=False):
    choice = need["recommendation"]
    driver = (
        "native"
        if need["kind"] in ("ga4", "gsc", "github") and not need["preferred"]
        else "waiting"
    )
    if demo:
        driver = "sample"
        choice = {
            "name": choice["name"] + "（模擬）",
            "reason": "示範交件，未連線至真實帳號。",
        }
    db.execute(
        """INSERT INTO roles(source,need,agent,driver,reason,born) VALUES(?,?,?,?,?,?)""",
        (sid, dump(need), choice["name"], driver, choice["reason"], due),
    )
    if driver == "waiting":
        db.execute(
            "UPDATE sources SET next=NULL,state='auth_required' WHERE id=?", (sid,)
        )


def role(db, sid):
    return db.execute(
        """SELECT r.*,p.body,p.paused,s.board,s.target,s.state,s.next,s.spec,s.generation
                      FROM roles r JOIN sources s ON s.id=r.source JOIN plans p ON p.board=s.board
                      WHERE r.source=?""",
        (sid,),
    ).fetchone()


def begin_dispatch(relay, row):
    with relay.db(True) as db:
        active = role(db, row["source"])
        if (
            active["generation"] != row["generation"]
            or active["epoch"] != row["epoch"]
            or active["paused"]
        ):
            return False
        return bool(
            db.execute(
                "UPDATE roles SET phase='running' WHERE source=? AND phase='claimed'",
                (row["source"],),
            ).rowcount
        )


def reset(db, row, assignment, when, secret=None):
    # Changing an identity invalidates its downstream authorization, even in flight.
    for link in db.execute(
        "SELECT source FROM shared_inputs WHERE parent=?", (row["source"],)
    ).fetchall():
        db.execute(
            """UPDATE sources SET state='auth_required',next=NULL,lease=NULL,
                      generation=generation+1 WHERE id=?""",
            (link[0],),
        )
        db.execute(
            """UPDATE roles SET epoch=epoch+1,secret=NULL,driver='waiting',agent='待連結',
                      reason='原連線已變更，請重新授權。',verified_day=NULL,verified_at=NULL,
                      cycles=0,task=NULL,ticket=NULL,phase=NULL WHERE source=?""",
            (link[0],),
        )
    db.execute(
        "DELETE FROM shared_inputs WHERE source=? OR parent=?",
        (row["source"], row["source"]),
    )
    name, driver, reason = assignment
    born = calendar(json.loads(row["body"]), when)[1].isoformat()
    db.execute(
        """UPDATE roles SET agent=?,driver=?,reason=?,secret=?,epoch=epoch+1,
                  born=?,cycles=0,last_cycle=NULL,verified_day=NULL,verified_at=NULL,
                  ticket=NULL,task=NULL,phase=NULL WHERE source=?""",
        (name, driver, reason, secret, born, row["source"]),
    )


def record(db, row, points, now):
    """Keep old versions and count natural, successful deadlines only once."""
    plan, need = json.loads(row["body"]), json.loads(row["need"])
    due, following = calendar(plan, now)
    sid = row["source"]
    for day, value in points:
        prior = db.execute(
            "SELECT contents FROM daily WHERE source=? AND day=?", (sid, day)
        ).fetchone()
        if prior and prior[0] != value:
            db.execute(
                "INSERT INTO revisions VALUES(?,?,?,?,?,?)",
                (sid, day, prior[0], value, now.isoformat(), row["epoch"]),
            )
    complete = [
        d for d, v in points if all(n is not None for n in json.loads(v).values())
    ]
    expected = cutoff(need["kind"], plan, due).isoformat()
    period = due.isoformat()
    if complete and max(complete) >= expected:
        latest = max(complete)
        db.execute(
            """UPDATE roles SET verified_day=max(COALESCE(verified_day,''),?),verified_at=?
                      WHERE source=?""",
            (latest, now.isoformat(), sid),
        )
        if period >= row["born"] and row["driver"] != "inbox":
            duplicate = db.execute(
                """SELECT 1 FROM receipts WHERE source=? AND epoch=?
                AND period<? AND through_day>=? LIMIT 1""",
                (sid, row["epoch"], period, latest),
            ).fetchone()
            if duplicate:
                return following
            inserted = db.execute(
                "INSERT OR IGNORE INTO receipts VALUES(?,?,?,?,?,?)",
                (sid, row["epoch"], period, now.isoformat(), row["agent"], latest),
            )
            if inserted.rowcount:
                last = (
                    datetime.fromisoformat(row["last_cycle"])
                    if row["last_cycle"]
                    else None
                )
                consecutive = last and calendar(plan, last)[1] == due
                cycles = row["cycles"] + 1 if consecutive else 1
                db.execute(
                    "UPDATE roles SET cycles=?,last_cycle=? WHERE source=?",
                    (cycles, period, sid),
                )
    elif row["driver"] in ("shared", "csv"):
        # The owner may be scheduled later than this consumer. A local re-read
        # is free and must not generate an extra job for the original provider.
        return min(following, now + timedelta(minutes=15))
    return following


def candidates(db, now, bid=""):
    choices = {}
    for row in db.execute(
        """SELECT r.*,s.target,p.body FROM roles r JOIN sources s ON r.source=s.id
                             JOIN plans p ON p.board=s.board WHERE p.paused=0 AND s.board<>?
                             AND r.verified_day IS NOT NULL AND s.state='ok' AND s.next>?
                             AND r.driver NOT IN ('sample','inbox','shared','waiting')""",
        (bid, now.isoformat()),
    ):
        need = json.loads(row["need"])
        plan = json.loads(row["body"])
        if (
            row["verified_day"]
            < cutoff(need["kind"], plan, calendar(plan, now)[0]).isoformat()
        ):
            continue
        choices[row["source"]] = {
            "id": row["source"],
            "name": row["agent"],
            "kinds": [need["kind"]],
            "metrics": need["metrics"],
            "target": row["target"] or need["target"],
            "epoch": row["epoch"],
            "verified": True,
            "authorized": True,
            "automatic": True,
            "cost": 0,
            "weekday": plan["weekday"],
        }
    return choices


def pick(need, choices, weekday):
    options = [c for c in choices.values() if c["weekday"] in (None, weekday)]
    match = planner.recommend(need, options)
    winner = choices.get(match["selected"])
    if not winner or not match["alternatives"]:
        return winner
    if not winner["target"] or any(
        not choices[k]["target"] for k in match["alternatives"]
    ):
        return None
    return winner


def matches(db, bid, now):
    pending = db.execute(
        """SELECT r.source,r.need,s.target,p.body FROM roles r JOIN sources s ON s.id=r.source
                          JOIN plans p ON p.board=s.board WHERE s.board=? AND s.state='auth_required'""",
        (bid,),
    ).fetchall()
    if not pending:
        return {}
    choices = candidates(db, now, bid)
    matches_by_id = {}
    for row in pending:
        need = json.loads(row["need"])
        need["target"] = row["target"] or need["target"]
        winner = pick(need, choices, json.loads(row["body"])["weekday"])
        if winner:
            matches_by_id[row["source"]] = winner
    return matches_by_id


def _annotate(source, row, context, columns):
    plan, now, due, paused = context
    need = json.loads(row["need"])
    kind = need["kind"]
    expected = cutoff(kind, plan, due).isoformat()
    source.update(kind=kind, expected_day=expected)
    status = source["status"]
    phase = row["phase"]
    if paused:
        status = "paused"
    elif phase in ("pending", "approval", "claimed", "running"):
        status = "pending"
    elif status in ("ok", "stale"):
        latest = row["verified_day"]
        grouped = columns.get(source["id"], [])
        valid = (
            latest
            and latest >= expected
            and grouped
            and all(c.get(latest) is not None for c in grouped)
        )
        status = (
            "ok"
            if valid
            and (
                not source["next_run"]
                or datetime.fromisoformat(source["next_run"]) > now
            )
            else "stale"
        )
    source["status"] = status
    bound = (
        status != "auth_required"
        and row["driver"] != "waiting"
        and row["state"] != "auth_required"
    )
    labels = {
        "ok": "已交付",
        "paused": "已暫停",
        "auth_required": "待授權",
        "error": "需要處理",
        "stale": "本期缺報",
        "pending": "等待交件",
    }
    label = (
        "待原平台核准"
        if phase == "approval" and not paused
        else labels.get(status, status)
    )
    if row["driver"] == "grok" and status == "pending":
        label = "待 Grok Bot 交件"
    elif row["driver"] == "agent_mail" and phase == "pending" and not paused:
        label = "等候回信"
    automatic = row["driver"] not in ("waiting", "inbox")
    if status == "ok" and not automatic:
        label = "已收件 · 排程未驗證"
    reason = row["reason"]
    if status == "ok" and automatic and row["driver"] not in ("sample", "shared"):
        reason = "已驗證交件，按設定時間自動更新。"
        if row["driver"] in ("grok", "github_report", "csv"):
            reason = "已讀到本期報表。OpenAgent Dashboard 會定時檢查收件，無法確認原平台排程。"
        elif row["driver"] == "agent_mail":
            reason = "已核對本期回信，OpenAgent Dashboard 會依排程交辦下一期。"
    return {
        **need,
        "source_id": source["id"],
        "agent": row["agent"],
        "driver": row["driver"],
        "status": label,
        "bound": bound,
        "cycles": row["cycles"],
        "automatic": automatic,
        "ready": bool(
            status == "ok" and automatic and row["verified_at"] and source["next_run"]
        ),
        "reason": reason,
        "latest_day": row["verified_day"],
        "next_run": source["next_run"],
    }


def enrich(relay, db, item):
    entry = db.execute("SELECT * FROM plans WHERE board=?", (item["id"],)).fetchone()
    if not entry:
        if item["demo"]:
            item["insights"] = insights.evaluate(
                item, {"window_days": 7, "drop_pct": 20}, relay.clock()
            )
        return item
    plan = json.loads(entry["body"])
    now = relay.clock()
    due, _ = calendar(plan, now)
    paused = bool(entry["paused"])
    columns = {}
    for field in item["metrics"]:
        columns.setdefault(field["source_id"], []).append(
            {p["day"]: p["value"] for p in field["points"]}
        )
    roles = [
        _annotate(s, role(db, s["id"]), (plan, now, due, paused), columns)
        for s in item["sources"]
    ]
    info = delivery.status(relay, item["id"], db)
    total = len(roles)
    ready = sum(r["ready"] for r in roles)
    needed = plan["notify"]
    linked = not needed or info["enabled"]
    sustained = ready == total and all(r["cycles"] >= 2 for r in roles)
    verified = sustained and (not needed or info["confirmed"])
    state = f"已就緒 {ready}/{total}"
    if ready == total:
        state = "已連續兩期自動更新" if sustained else "協作已建立"
        if any(role["driver"] == "grok" for role in roles):
            state = "已連續兩期收件" if sustained else "本期資料已收齊"
    if item["demo"]:
        state = "離線示範"
        verified = False
    if needed and not linked:
        state += " · 待綁定通知"
    next_run = min(
        (r["next_run"] for r in roles if r["automatic"] and r["next_run"]), default=None
    )
    item["automation"] = {
        "reusable": len(matches(db, item["id"], now)),
        "version": entry["version"],
        "state": "已暫停" if paused else state,
        "ready": ready,
        "total": total,
        "verified": verified,
        "paused": paused,
        "daily_at": plan["daily_at"],
        "weekday": plan["weekday"],
        "warnings": plan["warnings"],
        "roles": roles,
        "delivery": info["label"],
        "channel": info["channel"],
        "notify": needed,
        "digest": needed and plan["drop_pct"] is None,
        "period": due.astimezone(ZoneInfo(plan["timezone"])).date().isoformat(),
        "next_run": None if paused else next_run,
    }
    item["insights"] = insights.evaluate(item, plan, now)
    return item
