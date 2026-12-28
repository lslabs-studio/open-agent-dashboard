"""Goal → plan → consent-scoped roles. All mutations are local until the scheduler runs."""

import json

from . import layouts, planner, public, workflow, zones
from .spec import BUILTIN, NAMES, PUBLIC, Problem, check_keys, dump, source_spec

_PICKS = {
    "instagram": ["Muse", "Grok Bot", "Dots"],
    "facebook": ["Muse", "Dots"],
    "threads": ["Muse", "Dots"],
    "x": ["Grok Bot", "Dots"],
    **{kind: [NAMES[kind]] for kind in PUBLIC},
    "ga4": ["Google Analytics 4", "Dots"],
    "gsc": ["Google Search Console", "Dots"],
}


def setup_url(relay, bid):
    from .personal import stamp

    with relay.db() as db:
        relay._board(db, bid)
        grant = stamp(db, bid)
    return relay.origin + "/setup/" + relay.tickets.issue("setup", (bid, grant))


def _proposal(need, choices, weekday):
    kind = need["kind"]
    names = [need["preferred"]] if need["preferred"] else _PICKS[kind]
    primary = names[0]
    linked = workflow.pick(need, choices, weekday)
    if linked and kind not in PUBLIC:
        return {
            "name": linked["name"],
            "reason": "有符合欄位與排程的已驗證資料，允許沿用後即可更新，無需再次派工。",
            "alternatives": [name for name in names if name != linked["name"]],
        }
    if kind in PUBLIC:
        if primary != NAMES[kind]:
            raise Problem(
                f"{NAMES[kind]} 的公開數字由看板直接讀取，不需要指定 Agent。"
            )
        reason = "公開資料直接讀取，無需登入或額外 Agent。"
    elif kind in ("gsc", "ga4") and not need["preferred"]:
        reason = "優先使用 Google 唯讀連線，或連結已能交付這些數字的 Agent。"
    elif primary in ("Muse", "Dots"):
        reason = (
            "授權本人 Gmail 後，由 OpenAgent Dashboard 定時向助理交辦並核對回信，首筆資料待驗證。"
        )
    elif primary == "Grok Bot":
        reason = "OpenAgent Dashboard 會準備試跑及建立排程的指令，請在 Grok Bot 確認送出。"
    else:
        reason = (
            "優先驗證指定的 Agent。"
            if need["preferred"]
            else "建議先連結已有此平台資料的 Agent。"
        )
        reason += "完成授權後再核對欄位與交件。"
    return {"name": primary, "reason": reason, "alternatives": names[1:]}


def propose(relay, body, demo=False):
    if not isinstance(body, dict):
        raise Problem("請提供看板需求。")
    body = body.copy()
    selected = layouts.normalize(body.pop("layout", "auto"))
    if "needs" in body:
        plan = planner.validate_plan(body)
    else:
        check_keys(body, "goal timezone")
        goal, requested = layouts.presentation(body.get("goal"))
        plan = planner.parse_goal(goal, body.get("timezone") or zones.local())
        selected = selected or requested
    with relay.db() as db:
        choices = {} if demo else workflow.candidates(db, relay.clock())
    for need in plan["needs"]:
        need["recommendation"] = _proposal(need, choices, plan["weekday"])
    plan["layout"] = selected or layouts.automatic(plan["needs"], plan["drop_pct"], plan["weekday"])
    return plan


def _create(relay, plan, demo=False, layout=None):
    plan = {key: value for key, value in plan.items() if key != "layout"}
    spec = {k: plan[k] for k in ("title", "goal", "timezone")}
    spec["sources"] = [planner.source_for(need, plan) for need in plan["needs"]]
    result = relay.create(spec, demo=demo, mission=plan, layout=layout)
    bid = result["id"]
    if demo:
        relay.tick(only=bid)
    else:
        result["setup_url"] = setup_url(relay, bid)
    result.pop("connections", None)
    return {**result, **_summary(relay, bid)}


def create(relay, body, check=False):
    plan = propose(relay, body)
    if check:
        public.verify(plan["needs"], relay.clock())
    layout = body.get("layout") if plan["layout"].get("auto") else plan["layout"]
    return _create(relay, plan, layout=layout)


def sample(relay):
    plan = propose(
        relay,
        {"goal": "每天八點比較搜尋點擊、Instagram 與 X 的瀏覽，週比跌兩成才提醒。"},
        demo=True,
    )
    plan["title"] = "搜尋與社群週報"
    plan["notify"] = False
    plan["warnings"] = ["全部資料與 Agent 均為離線模擬。"]
    return _create(relay, plan, True)


def _summary(relay, bid):
    item = relay.read(bid)
    return {key: item[key] for key in ("automation", "insights", "layout")}


def _discover(creds, need):
    from . import handoff, local_agent

    provider = creds.get("provider")
    if provider in ("hermes", "perplexity") and creds.get("allow_cost") is not True:
        raise Problem("尚未同意使用該服務的額度。")
    if provider == "perplexity":
        return {
            "name": "Perplexity Computer",
            "kinds": [need["kind"]],
            "metrics": need["metrics"],
        }
    if provider == "github_report":
        creds.update(
            kinds=[need["kind"]], metrics=need["metrics"], target=need["target"]
        )
        return handoff.discover(creds)
    if provider in ("hermes", "csv"):
        creds["kind"] = need["kind"]
    if provider not in ("local", "hermes", "csv"):
        raise Problem("無法辨識此類連線。")
    return local_agent.discover(creds)


def _select(db, record, candidate, multi):
    plan = json.loads(record["body"])
    requested = record["source"]
    rows = db.execute(
        "SELECT id FROM sources WHERE board=? ORDER BY rowid", (record["board"],)
    )
    choices = []
    for row in rows:
        role = workflow.role(db, row[0])
        if requested != row[0] and not (multi and role["state"] == "auth_required"):
            continue
        need = json.loads(role["need"])
        need["target"] = role["target"] or need["target"]
        decision = planner.recommend(need, [{"target": need["target"], **candidate}])
        if decision["selected"]:
            choices.append((role, need, decision["reason"]))
        elif requested == row[0]:
            raise Problem("此連線不符合指定 Agent、帳號或指標。請改用可交付的來源。")
    if not choices or len(choices) > len(plan["needs"]):
        raise Problem("找不到匹配的角色。")
    return choices


def bind(relay, sid, creds, multi=False):
    with relay.db() as db:
        before = workflow.role(db, sid)
        if not before or relay._board(db, before["board"])["demo"]:
            raise Problem("僅正式自動看板可對接 Agent。")
        need = json.loads(before["need"])
        need["target"] = before["target"] or need["target"]
        if need["kind"] in PUBLIC:
            raise Problem("公開資料不需綁定。")
    creds = dict(creds)
    profile = _discover(creds, need)
    driver = creds["provider"]
    if driver == "csv" and (missing := set(need["metrics"]) - set(profile["metrics"])):
        fields = BUILTIN.get(need["kind"], planner.SOCIAL_FIELDS)
        names = "、".join(fields[key][0] for key in need["metrics"] if key in missing)
        raise Problem(f"CSV 缺少這些欄位：{names}。請在第一列加上欄位名稱。")
    candidate = {
        **profile,
        "id": driver,
        "cost": 0 if driver == "csv" else None,
        "verified": False,
        "authorized": True,
        "automatic": True,
    }
    with relay.db(True) as db:
        current = workflow.role(db, sid)
        if current["epoch"] != before["epoch"]:
            raise Problem("連線已變更，請重新檢查。", 409)
        for row, task, reason in _select(
            db, current, candidate, multi and driver == "local"
        ):
            _install(
                relay,
                db,
                row,
                (profile["name"], driver, reason),
                dict(
                    creds,
                    kind=task["kind"],
                    metrics=task["metrics"],
                    target=profile.get("target") or task["target"],
                ),
            )
    relay.wake.set()


def _install(relay, db, row, assignment, scope):
    secret = relay.vault().encrypt(dump(scope).encode()).decode()
    workflow.reset(db, row, assignment, relay.clock(), secret)
    db.execute(
        """UPDATE sources SET state='pending',credential=NULL,error=NULL,failures=0,
                  target=?,next=?,lease=NULL,generation=generation+1 WHERE id=?""",
        (scope["target"], relay.clock().isoformat(), row["source"]),
    )


def pair(relay, bid, creds):
    """Pair one advertised endpoint without asking the owner to design the team."""
    from .local_agent import discover

    if creds.get("provider") != "local":
        raise Problem("只能配對本機 Agent。")
    profile = discover(creds)
    candidate = {
        **profile,
        "id": "local",
        "authorized": True,
        "verified": False,
        "automatic": True,
        "cost": None,
    }
    count = 0
    with relay.db(True) as db:
        if relay._board(db, bid)["demo"]:
            raise Problem("示範看板只能預覽。")
        rows = db.execute(
            "SELECT id FROM sources WHERE board=? AND state='auth_required'", (bid,)
        ).fetchall()
        for entry in rows:
            row = workflow.role(db, entry[0])
            if not row:
                continue
            need = json.loads(row["need"])
            need["target"] = row["target"] or need["target"]
            choice = planner.recommend(need, [{"target": need["target"], **candidate}])
            if not choice["selected"]:
                continue
            scope = dict(
                creds,
                kind=need["kind"],
                metrics=need["metrics"],
                target=profile.get("target") or need["target"],
            )
            _install(
                relay, db, row, (profile["name"], "local", choice["reason"]), scope
            )
            count += 1
        if not count:
            raise Problem("沒有符合這位 Agent 的待授權項目。已連結的分工保持不變。")
    relay.wake.set()


def reuse(relay, bid):
    with relay.db(True) as db:
        matches = workflow.matches(db, bid, relay.clock())
        if not matches:
            raise Problem("沒有可沿用的相符連線，請確認原先的帳號與授權。")
        for sid, match in matches.items():
            row = workflow.role(db, sid)
            _install(
                relay,
                db,
                row,
                (match["name"], "shared", "沿用本機已驗證的資料，不重複派工。"),
                match,
            )
            db.execute(
                "INSERT INTO shared_inputs VALUES(?,?,?)",
                (sid, match["id"], match["epoch"]),
            )
    relay.wake.set()


def _extend(relay, db, bid, plan, goal):
    extra = planner.parse_goal(goal, plan["timezone"])
    existing = {planner.identity(n): n for n in plan["needs"]}
    generated_title = plan["title"] == planner.title(plan["needs"])
    now = relay.clock()
    choices = workflow.candidates(db, now, bid)
    due = workflow.calendar(plan, now)[1].isoformat()
    for need in extra["needs"]:
        old = existing.get(planner.identity(need))
        if old:
            if not set(need["metrics"]) <= set(old["metrics"]) or any(
                need[key] and need[key] != old[key] for key in ("target", "preferred")
            ):
                raise Problem("同一平台已有不同的指標或帳號，請另建看板。")
            continue
        need["recommendation"] = _proposal(need, choices, plan["weekday"])
        sid = relay._insert(db, bid, source_spec(planner.source_for(need, plan)), False)
        workflow.add_role(db, sid, need, due)
        plan["needs"].append(need)
        plan["warnings"] = list(dict.fromkeys(plan["warnings"] + extra["warnings"]))[
            :12
        ]
        if generated_title:
            plan["title"] = planner.title(plan["needs"])
        db.execute(
            "UPDATE boards SET title=?,updated=? WHERE id=?",
            (plan["title"], now.isoformat(), bid),
        )


def _revise(relay, db, row, changes):
    if isinstance(changes, dict) and "layout" in changes:
        changes = changes.copy()
        layouts.save(db, row["board"], changes.pop("layout"))
        if not changes:
            return
    check_keys(changes, "daily_at weekday timezone drop_pct window_days notify add_goal")
    if not changes:
        raise Problem("請指定要修改的時間、比較方式或提醒條件。")
    old = json.loads(row["body"])
    now = relay.clock()
    new = planner.validate_plan(
        {**old, **{k: v for k, v in changes.items() if k != "add_goal"}}
    )
    new["needs"] = old["needs"].copy()
    if "add_goal" in changes:
        _extend(relay, db, row["board"], new, changes["add_goal"])
    if old == new:
        return
    changed = any(old[k] != new[k] for k in ("daily_at", "weekday", "timezone"))
    if old["timezone"] != new["timezone"]:
        db.execute("UPDATE boards SET timezone=? WHERE id=?", (new["timezone"], row["board"]))
    due = workflow.calendar(new, now)[1].isoformat()
    db.execute(
        "UPDATE plans SET version=version+1,body=?,first_due=? WHERE board=?",
        (dump(new), due if changed else row["first_due"], row["board"]),
    )
    if changed:
        db.execute(
            """UPDATE roles SET born=?,cycles=0,last_cycle=NULL WHERE source IN
                      (SELECT id FROM sources WHERE board=?)""",
            (due, row["board"]),
        )
        db.execute(
            """UPDATE sources SET next=? WHERE board=? AND next IS NOT NULL AND lease IS NULL
                      AND id NOT IN (SELECT source FROM roles WHERE task IS NOT NULL)""",
            (due, row["board"]),
        )


def control(relay, bid, action, body=None):
    with relay.db(True) as db:
        entry = db.execute("SELECT * FROM plans WHERE board=?", (bid,)).fetchone()
        if not entry or relay._board(db, bid)["demo"]:
            raise Problem("請選擇正式自動看板。")
        if action == "revise":
            _revise(relay, db, entry, body)
        elif action in ("pause", "resume"):
            paused = action == "pause"
            db.execute("UPDATE plans SET paused=? WHERE board=?", (paused, bid))
            if paused:
                db.execute(
                    """UPDATE sources SET generation=generation+1,lease=NULL
                              WHERE board=? AND lease IS NOT NULL""",
                    (bid,),
                )
        else:
            raise Problem("未知的操作。")
    if action == "revise" and set(body) == {"layout"}:
        return _summary(relay, bid)
    relay.wake.set()
    result = _summary(relay, bid)
    if any(r["driver"] == "grok" for r in result["automation"]["roles"]):
        result["remote_action"] = (
            "Grok Bot 的原廠排程獨立運作。請從看板設定按對應動作並在 Grok Bot 送出確認。"
        )
        result["setup_url"] = setup_url(relay, bid)
    elif action == "revise" and "add_goal" in body:
        result["setup_url"] = setup_url(relay, bid)
    return result
