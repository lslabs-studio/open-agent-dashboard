"""Durable single-owner board store. Only tick() ever polls upstream sources."""

import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet, InvalidToken

from . import connectors, layouts, workflow
from .demo import DEMO, demo_rows
from .lifecycle import env
from .spec import (
    BUILTIN,
    NAMES,
    PUBLIC,
    Problem,
    dump,
    plan,
    source_spec,
    string,
    validate_point,
)

# Read by agents through the catalog, so it stays in one language.
_NOTES = "GA4 users 為活躍使用者。CTR 為百分點。GitHub issues 包含 PR。inbox 只接收外部每日回報，不會自行取得資料。"


def uid():
    return secrets.token_hex(12)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def private_file(home, name, make):
    path = home / name
    if not path.exists():
        try:
            with os.fdopen(
                os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as f:
                f.write(make())
        except FileExistsError:
            pass
    result = path.read_text().strip()
    if not result:
        raise RuntimeError("Empty local key file.")
    return result


def utcnow():
    return datetime.now(UTC).replace(microsecond=0)


def schedule(spec, tz, now):
    if "daily_at" not in spec:
        return now + timedelta(minutes=spec["interval_minutes"])
    local = now.astimezone(ZoneInfo(tz))
    h, m = map(int, spec["daily_at"].split(":"))
    due = local.replace(hour=h, minute=m, second=0, microsecond=0, fold=0)
    if due.astimezone(UTC) <= now:
        due += timedelta(days=1)
    return due.astimezone(UTC)


REOPEN = (
    "Windows 請再雙擊一次 OpenAgentDashboard.cmd。其他系統請在專案資料夾執行 "
    "uv run --frozen open_agent_dashboard.py welcome，或請 Agent 重新取得連結。"
)


class Tickets:
    """Short-lived browser capabilities. Restarting invalidates unredeemed links."""

    def __init__(self):
        self.lock = threading.Lock()
        self.store = {}

    def issue(self, kind, value):
        t = secrets.token_urlsafe(32)
        with self.lock:
            now = time.monotonic()
            self.store = {k: v for k, v in self.store.items() if v[0] > now}
            self.store[(kind, t)] = (now + 900, value)
        return t

    def get(self, kind, t, once=True):
        with self.lock:
            item = (self.store.pop if once else self.store.get)((kind, t), None)
        if not item or item[0] < time.monotonic():
            raise Problem("此連結已使用或過期。" + REOPEN, 403)
        return item[1]


class Relay:
    def __init__(self, home, port=8765, clock=utcnow):
        home.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.home = home
        self.origin = f"http://127.0.0.1:{port}"
        self.clock = clock
        previous = home / "relay.db"
        current = home / "dashboard.db"
        self.db_path = previous if previous.is_file() and not current.exists() else current
        self.admin = env("TOKEN", "").strip() or private_file(
            home, "admin.token", lambda: secrets.token_urlsafe(32)
        )
        self.viewer = secrets.token_urlsafe(32)
        self.tickets = Tickets()
        self.wake = threading.Event()
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS boards(
              id TEXT PRIMARY KEY, title TEXT, goal TEXT, timezone TEXT,
              demo INTEGER, fingerprint TEXT UNIQUE, updated TEXT);
            CREATE TABLE IF NOT EXISTS sources(
              id TEXT PRIMARY KEY, board TEXT REFERENCES boards(id), spec TEXT, target TEXT,
              state TEXT, next TEXT, success TEXT, error TEXT, credential TEXT,
              lease TEXT, generation INTEGER DEFAULT 0, failures INTEGER DEFAULT 0,
              UNIQUE(board,spec));
            CREATE TABLE IF NOT EXISTS daily(
              source TEXT REFERENCES sources(id), day TEXT, contents TEXT,
              PRIMARY KEY(source,day));
            CREATE INDEX IF NOT EXISTS due ON sources(next);
            """)
            db.execute("""CREATE TABLE IF NOT EXISTS board_layouts(
                board TEXT PRIMARY KEY REFERENCES boards(id) ON DELETE CASCADE, layout TEXT NOT NULL)""")
            workflow.setup(db)
        if os.name != "nt":
            os.chmod(self.db_path, 0o600)

    @contextmanager
    def db(self, write=False):
        conn = sqlite3.connect(self.db_path, timeout=8)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            with conn:
                yield conn
        finally:
            conn.close()

    def vault(self):
        return Fernet(
            private_file(
                self.home, "vault.key", lambda: Fernet.generate_key().decode()
            ).encode()
        )

    def catalog(self):
        from .agent_protocol import KINDS

        return {
            "version": "0.6.0",
            "templates": layouts.CATALOG,
            "automation": {
                "kinds": {key: list(metrics) for key, metrics in KINDS.items()},
                "cadence": ["daily", "weekly"],
                "delivery": ["local", "telegram"],
                "connectors": {
                    "Muse":"本人已驗證的專用 Gmail 逐次交辦，需另核准回信與權限",
                    "Dots":"ChatGPT 持有人 Gmail 交辦，僅限允許程式處理報表的帳號",
                    "Grok Bot":"官方深層連結預填排程，需本人確認送出，讀取私人 GitHub 或鏡像 Drive 交件",
                    "local": "依配對端點回覆的能力分工",
                    "github_report": "由既有 Agent 排程交付私人日報",
                    "csv": "唯讀本機檔案，原提供者需持續更新",
                    "hermes": "須明確允許帳號用量",
                    "perplexity": "須經 OAuth 且明確允許帳號用量",
                },
            },
            "google_ready": connectors.google_ready(),
            "providers": {
                p: {
                    "label": NAMES[p],
                    "metrics": list(BUILTIN.get(p, {})),
                    "min_interval_minutes": 15 if p in ("github", "github_report", "inbox") else 60,
                    "sign_in": p not in PUBLIC,
                    "delivery": "push" if p == "inbox" else "pull",
                }
                for p in NAMES
            },
            "inbox": {
                "metrics": [
                    {
                        "key": "likes",
                        "label": "按讚數",
                        "unit": "次",
                        "format": "number",
                    }
                ]
            },
            "github_report": {
                "target": "owner/repo/dashboard/name.json",
                "metrics": "same as inbox",
                "file": {"rows": [{"day": "YYYY-MM-DD", "values": {"likes": 2}}]},
            },
            "notes": _NOTES,
        }

    def viewer_url(self, bid=""):
        return self.origin + "/enter/" + self.tickets.issue("enter", bid)

    def connect(self, sid):
        row = self.source(sid)
        if row["demo"] or json.loads(row["spec"])["provider"] in PUBLIC:
            raise Problem("此來源不需要綁定。")
        return {"url": self.origin + "/connect/" + self.tickets.issue("connect", sid)}

    def _result(self, bid, created, only=None):
        sources = self.read(bid)["sources"]
        return {
            "id": bid,
            "url": self.viewer_url(bid),
            "created": created,
            "connections": [
                dict(source_id=s["id"], provider=s["provider"], **self.connect(s["id"]))
                for s in sources
                if s["status"] == "auth_required" and (not only or s["id"] == only)
            ],
        }

    def _insert(self, db, bid, spec, demo):
        sid = uid()
        auto = demo or spec["provider"] in PUBLIC
        db.execute(
            "INSERT INTO sources(id,board,spec,target,state,next) VALUES (?,?,?,?,?,?)",
            (
                sid,
                bid,
                dump(spec),
                spec["target"],
                "pending" if auto else "auth_required",
                self.clock().isoformat() if auto else None,
            ),
        )
        return sid

    def create(self, body, demo=False, mission=None, layout=None):
        config = plan(body)
        if mission:
            # A newly available Agent changes the recommendation, never the user's goal.
            needs = [
                {k: v for k, v in n.items() if k != "recommendation"}
                for n in mission["needs"]
            ]
            key = digest(dump([demo, "v2", dict(mission, needs=needs)]))
        else:
            key = digest(dump([demo, config]))
        with self.db(True) as db:
            existing = db.execute(
                "SELECT id FROM boards WHERE fingerprint=?", (key,)
            ).fetchone()
            if existing:
                bid = existing[0]
            else:
                bid = uid()
                db.execute(
                    "INSERT INTO boards VALUES(?,?,?,?,?,?,?)",
                    (
                        bid,
                        config["title"],
                        config["goal"],
                        config["timezone"],
                        int(demo),
                        key,
                        self.clock().isoformat(),
                    ),
                )
                for src in config["sources"]:
                    self._insert(db, bid, src, demo)
                if mission:
                    workflow.add(db, bid, mission, self.clock(), demo)
            if layout is not None:
                layouts.save(db, bid, layout)
        if not demo:
            self.wake.set()
        return self._result(bid, not existing)

    def demo(self):
        item = self.create(DEMO, demo=True)
        self.tick(only=item["id"])
        return item

    def add_source(self, bid, body):
        src = source_spec(body)
        with self.db(True) as db:
            if db.execute("SELECT 1 FROM plans WHERE board=?", (bid,)).fetchone():
                raise Problem("自動看板請從原需求擴充追蹤項目。")
            if self._board(db, bid)["demo"]:
                raise Problem("請把示範範本複製為正式看板。")
            found = db.execute(
                "SELECT id FROM sources WHERE board=? AND spec=?", (bid, dump(src))
            ).fetchone()
            if found:
                sid = found[0]
            else:
                if (
                    db.execute(
                        "SELECT count(*) FROM sources WHERE board=?", (bid,)
                    ).fetchone()[0]
                    >= 16
                ):
                    raise Problem("每個看板最多可有 16 個來源。")
                sid = self._insert(db, bid, src, False)
                db.execute(
                    "UPDATE boards SET updated=? WHERE id=?",
                    (self.clock().isoformat(), bid),
                )
        self.wake.set()
        return self._result(bid, not found, sid)

    def _board(self, db, bid):
        row = db.execute("SELECT * FROM boards WHERE id=?", (bid,)).fetchone()
        if not row:
            raise Problem("找不到看板。", 404)
        return row

    def boards(self):
        with self.db() as db:
            return {
                "boards": [
                    {"id": r["id"], "title": r["title"], "demo": bool(r["demo"])}
                    for r in db.execute(
                        "SELECT * FROM boards ORDER BY demo ASC,rowid DESC"
                    )
                ]
            }

    def rename(self, bid, title):
        title = string(title, 100).strip()
        if not title:
            raise Problem("請填寫看板名稱。")
        with self.db(True) as db:
            self._board(db, bid)
            db.execute("UPDATE boards SET title=? WHERE id=?", (title, bid))

    def delete(self, bid):
        """Remove one board with its history and stored access. This cannot be undone."""
        with self.db(True) as db:
            self._board(db, bid)
            ids = [row[0] for row in db.execute("SELECT id FROM sources WHERE board=?", (bid,))]
            for sid in ids:
                if role := workflow.role(db, sid):  # Also releases boards that reuse this data.
                    workflow.reset(db, role, ("待連結", "waiting", ""), self.clock())
            for sid in ids:
                for table in ("grok_stops", "receipts", "revisions", "roles", "daily"):
                    db.execute(f"DELETE FROM {table} WHERE source=?", (sid,))
            for table in ("delivery_items", "delivery_config", "plans", "board_layouts", "sources"):
                db.execute(f"DELETE FROM {table} WHERE board=?", (bid,))
            db.execute("DELETE FROM boards WHERE id=?", (bid,))

    def recipe(self, bid):
        with self.db() as db:
            b = self._board(db, bid)
            stored = db.execute(
                "SELECT body FROM plans WHERE board=?", (bid,)
            ).fetchone()
            if stored:
                template = json.loads(stored[0])
                if selected := layouts.stored(db, bid):
                    template["layout"] = selected
                for need in template["needs"]:
                    need.pop("recommendation", None)
                    need.pop("target", None)
                return template
            configs = []
            for row in db.execute(
                "SELECT spec FROM sources WHERE board=? ORDER BY rowid", (bid,)
            ):
                spec = json.loads(row[0])
                del spec["target"]
                if spec["provider"] in BUILTIN:
                    spec["metrics"] = [m["key"] for m in spec["metrics"]]
                configs.append(spec)
            return {
                **{k: b[k] for k in ("title", "goal", "timezone")},
                "sources": configs,
            }

    def read(self, bid):
        with self.db() as db:
            b = self._board(db, bid)
            sources, metrics = [], []
            for s in db.execute(
                "SELECT * FROM sources WHERE board=? ORDER BY rowid", (bid,)
            ):
                spec = json.loads(s["spec"])
                data = [
                    (r[0], json.loads(r[1]))
                    for r in db.execute(
                        "SELECT day,contents FROM daily WHERE source=? ORDER BY day DESC LIMIT 365",
                        (s["id"],),
                    )
                ][::-1]
                status = s["state"]
                if (
                    status in ("ok", "pending")
                    and s["next"]
                    and self.clock()
                    > datetime.fromisoformat(s["next"]) + timedelta(minutes=5)
                ):
                    status = "stale"
                if status == "ok" and spec["provider"] == "github_report" and data:
                    latest = datetime.fromisoformat(data[-1][0]).date()
                    today = self.clock().astimezone(ZoneInfo(b["timezone"])).date()
                    if (today - latest).days > 2:
                        status = "stale"
                if status == "ok" and spec["provider"] == "inbox" and data:
                    today = self.clock().astimezone(ZoneInfo(b["timezone"])).date()
                    grace = max(1, (spec["interval_minutes"] + 1439) // 1440)
                    if data[-1][0] < (today - timedelta(days=grace)).isoformat():
                        status = "stale"
                sources.append(
                    {
                        "id": s["id"],
                        "provider": spec["provider"],
                        "label": spec["label"],
                        "target": s["target"],
                        "status": status,
                        "last_success": s["success"],
                        "last_error": s["error"],
                        "next_run": s["next"],
                        "interval_minutes": spec.get("interval_minutes", 1440),
                        "daily_at": spec.get("daily_at"),
                    }
                )
                for m in spec["metrics"]:
                    metrics.append(
                        dict(
                            **m,
                            id=s["id"] + "_" + m["key"],
                            source_id=s["id"],
                            points=[{"day": d, "value": v[m["key"]]} for d, v in data],
                        )
                    )
            item = {
                **{k: b[k] for k in ("id", "title", "goal", "timezone")},
                "demo": bool(b["demo"]),
                "updated_at": b["updated"],
                "metrics": metrics,
                "sources": sources,
            }
            result = workflow.enrich(self, db, item)
            result["layout"] = layouts.resolve(db, result)
            return result

    def _source(self, db, sid):
        row = db.execute(
            """SELECT s.*,b.timezone,b.demo,b.title FROM sources s
                          JOIN boards b ON b.id=s.board WHERE s.id=?""",
            (sid,),
        ).fetchone()
        if not row:
            raise Problem("找不到資料來源。", 404)
        return row

    def source(self, sid):
        with self.db() as db:
            return self._source(db, sid)

    def bind_inbox(self, sid):
        key = "RLY_" + secrets.token_urlsafe(32)
        with self.db(True) as db:
            row = self._source(db, sid)
            spec = json.loads(row["spec"])
            if spec["provider"] != "inbox":
                raise Problem("來源不符。")
            if row["demo"]:
                raise Problem("示範看板無法綁定。")
            if role := workflow.role(db, sid):
                workflow.reset(
                    db,
                    role,
                    ("本機收件", "inbox", "僅收件，須由來源主動提供資料。"),
                    self.clock(),
                )
            due = schedule(spec, row["timezone"], self.clock())
            db.execute(
                """UPDATE sources SET credential=?,state='pending',error=NULL,next=?,generation=generation+1
                        WHERE id=?""",
                (digest(key), due.isoformat(), sid),
            )
        return key

    def bind_google(self, sid, target, creds):
        self._bind(sid, target, creds, ("ga4", "gsc"))

    def bind_report(self, sid, token):
        if (
            not token
            or not token.isascii()
            or not token.isprintable()
            or len(token) > 512
            or any(c.isspace() for c in token)
        ):
            raise Problem("請提供有效的 GitHub 唯讀權杖。")
        self._bind(
            sid, self.source(sid)["target"], {"token": token}, ("github_report",)
        )

    def _bind(self, sid, target, creds, providers):
        with self.db(True) as db:
            row = self._source(db, sid)
            spec = json.loads(row["spec"])
            if row["demo"] or spec["provider"] not in providers or not target:
                raise Problem("來源不符。")
            if row["target"] and row["target"] != target:
                raise Problem("請勿混用不同資源的歷史。請另加來源。")
            if role := workflow.role(db, sid):
                if json.loads(role["need"])["preferred"]:
                    raise Problem("已指定 Agent，請透過指定的 Agent 連線。")
                workflow.reset(
                    db,
                    role,
                    (NAMES[spec["provider"]], "native", "原生唯讀連線，自動排程。"),
                    self.clock(),
                )
            encrypted = self.vault().encrypt(dump(creds).encode()).decode()
            db.execute(
                """UPDATE sources SET credential=?,target=?,state='pending',error=NULL,next=?,lease=NULL,
                          generation=generation+1,failures=0 WHERE id=?""",
                (encrypted, target, self.clock().isoformat(), sid),
            )
        self.wake.set()

    def unbind(self, sid):
        with self.db(True) as db:
            row = self._source(db, sid)
            if row["demo"] or json.loads(row["spec"])["provider"] in PUBLIC:
                raise Problem("無需解除授權。")
            if role := workflow.role(db, sid):
                workflow.reset(
                    db,
                    role,
                    ("待連結", "waiting", "已解除授權，保留歷史紀錄。"),
                    self.clock(),
                )
            db.execute(
                """UPDATE sources SET credential=NULL,state='auth_required',error=NULL,next=NULL,
                          generation=generation+1,lease=NULL WHERE id=?""",
                (sid,),
            )

    def agent_ok(self, sid, key):
        with self.db() as db:
            row = db.execute(
                "SELECT credential FROM sources WHERE id=?", (sid,)
            ).fetchone()
            return bool(row and row[0] and secrets.compare_digest(row[0], digest(key)))

    def _save(self, db, row, points, now):
        due = schedule(json.loads(row["spec"]), row["timezone"], now)
        if role := workflow.role(db, row["id"]):
            due = workflow.record(db, role, points, now)
        db.executemany(
            """INSERT INTO daily VALUES(?,?,?) ON CONFLICT(source,day)
                          DO UPDATE SET contents=excluded.contents""",
            [(row["id"], d, v) for d, v in points],
        )
        db.execute(
            """UPDATE sources SET state='ok',success=?,error=NULL,next=?,lease=NULL,failures=0
                      WHERE id=?""",
            (now.isoformat(), due.isoformat(), row["id"]),
        )
        db.execute(
            "UPDATE boards SET updated=? WHERE id=?", (now.isoformat(), row["board"])
        )

    def report(self, sid, payload, key=None):
        with self.db(True) as db:
            row = self._source(db, sid)
            spec = json.loads(row["spec"])
            if spec["provider"] != "inbox" or not row["credential"]:
                raise Problem("請先授權此回報來源。", 403)
            if (role := workflow.role(db, sid)) and (
                role["paused"] or role["driver"] != "inbox"
            ):
                raise Problem("此來源已暫停或改派。", 403)
            if key is not None and not secrets.compare_digest(
                row["credential"], digest(key)
            ):
                raise Problem("授權失效。", 403)
            point = validate_point(payload, spec["metrics"], True)
            now = self.clock()
            if point[0] > now.astimezone(ZoneInfo(row["timezone"])).date().isoformat():
                raise Problem("無法回報尚未到來的日期。")
            previous = db.execute(
                "SELECT contents FROM daily WHERE source=? AND day=?", (sid, point[0])
            ).fetchone()
            if previous and previous[0] == point[1]:
                return {"accepted": True, "day": point[0], "duplicate": True}
            self._save(db, row, [point], now)
            return {
                "accepted": True,
                "day": point[0],
                "duplicate": False,
                "corrected": bool(previous),
            }

    def refresh(self, bid):
        with self.db(True) as db:
            self._board(db, bid)
            if db.execute(
                "SELECT 1 FROM plans WHERE board=? AND paused=1", (bid,)
            ).fetchone():
                raise Problem("看板已暫停。")
            n = db.execute(
                """UPDATE sources SET next=? WHERE board=? AND state!='auth_required'
                            AND id NOT IN (SELECT source FROM roles WHERE driver IN ('hermes','perplexity','agent_mail'))
                          AND (json_extract(spec,'$.provider')!='inbox'
                                 OR id IN (SELECT source FROM roles WHERE driver IN ('local','csv','github_report','grok')))""",
                (self.clock().isoformat(), bid),
            ).rowcount
        self.wake.set()
        return {"queued": n}

    def _claim(self, only):
        now = self.clock()
        with self.db(True) as db:
            found = db.execute(
                """SELECT id FROM sources WHERE next<=? AND (lease IS NULL OR lease<=?)
                        AND json_extract(spec,'$.provider')!='inbox' AND (? IS NULL OR board=?)
                        AND board NOT IN (SELECT board FROM plans WHERE paused=1)
                        AND id NOT IN (SELECT source FROM roles WHERE driver!='native')
                        ORDER BY next LIMIT 1""",
                (now.isoformat(), now.isoformat(), only, only),
            ).fetchone()
            if not found:
                return None
            db.execute(
                "UPDATE sources SET lease=?,generation=generation+1 WHERE id=?",
                ((now + timedelta(minutes=5)).isoformat(), found[0]),
            )
            return self._source(db, found[0])

    def _native_tick(self, only):
        """One finite batch. Network calls do not hold SQLite locks."""
        count = 0
        for _ in range(32):
            row = self._claim(only)
            if row is None:
                break
            count += 1
            spec = json.loads(row["spec"])
            error = None
            try:
                if row["demo"]:
                    data = demo_rows(
                        spec["provider"],
                        self.clock().astimezone(ZoneInfo(row["timezone"])),
                    )
                else:
                    creds = (
                        json.loads(self.vault().decrypt(row["credential"].encode()))
                        if row["credential"]
                        else {}
                    )
                    data = connectors.fetch(
                        spec["provider"], row["target"], creds, self.clock()
                    )
                if not data:
                    raise Problem("本次未取得資料，保留上次結果。")
                points = [
                    validate_point(
                        v, spec["metrics"], spec["provider"] == "github_report"
                    )
                    for v in data
                ]
            except (connectors.ConnectorError, Problem) as exc:
                error = str(exc)
            except (
                OSError,
                InvalidToken,
                RuntimeError,
                LookupError,
                ValueError,
                TypeError,
                ArithmeticError,
            ):
                error = "同步失敗，請確認來源設定與本機授權。"
            with self.db(True) as db:
                if self._source(db, row["id"])["generation"] != row["generation"]:
                    continue
                now = self.clock()
                if error:
                    retry = now + timedelta(
                        minutes=min(60, 5 * 2 ** min(4, row["failures"]))
                    )
                    waiting = row["failures"] < 5 and not db.execute(
                        "SELECT 1 FROM daily WHERE source=? LIMIT 1", (row["id"],)
                    ).fetchone()
                    if waiting:  # Someone is probably looking at an empty new dashboard.
                        retry = now + timedelta(seconds=15 * 2 ** row["failures"])
                    db.execute(
                        """UPDATE sources SET state='error',error=?,lease=NULL,next=?,failures=failures+1
                                  WHERE id=?""",
                        (error, retry.isoformat(), row["id"]),
                    )
                else:
                    self._save(db, row, points, now)
        return count

    def tick(self, only=None):
        from .runner import tick

        return tick(self, only)
