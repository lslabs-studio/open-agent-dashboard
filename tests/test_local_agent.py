"""Real loopback workers; no browser, third-party account, or public network."""

import json
import logging
import secrets
import tempfile
import threading
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from board import local_agent
from board.spec import Problem


def _handler(agent):
    class Endpoint(BaseHTTPRequestHandler):
        log_message = logging.getLogger(__name__).debug

        def reply(self, obj, status=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if status == HTTPStatus.FOUND:
                self.send_header("Location", agent.creds["url"] + "/secret")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            agent.requests.append(self.path)
            if not self.authorized():
                return
            if self.path in agent.overrides:
                self.reply(*agent.overrides[self.path])
            elif self.path == "/capabilities":
                self.reply(agent.capabilities)
            elif self.path.startswith("/jobs/") and self.path[6:] in agent.accepted:
                self.result(agent.accepted[self.path[6:]])
            else:
                self.reply({}, 404)

        def authorized(self):
            if self.headers.get("Authorization") == "Bearer " + agent.creds["token"]:
                return True
            self.reply({"error": agent.creds["token"]}, 401)
            return False

        def do_POST(self):
            agent.requests.append(self.path)
            if not self.authorized():
                return
            job = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path in agent.overrides:
                agent.jobs.append(job)
                self.reply(*agent.overrides[self.path])
                return
            if self.path != "/jobs" or self.headers.get("Idempotency-Key") != job.get("id"):
                self.reply({}, 400)
                return
            jid = job["id"]
            if jid not in agent.accepted:
                agent.accepted[jid] = job
                agent.jobs.append(job)
            if agent.pending:
                self.reply({"status": "pending", "id": jid}, 202)
            else:
                self.result(job)

        def result(self, job):
            rows = []
            for row in agent.rows:
                if job["start"] <= row["day"] <= job["end"]:
                    values = {k: row["values"].get(k) for k in job["metrics"]}
                    rows.append({"day": row["day"], "values": values})
            result = {"kind": agent.kind, "target": agent.target, "rows": rows}
            self.reply({"status": "complete", "result": result})

    return Endpoint


@contextmanager
def fixture_agent(kind, rows, *, name=None, target="", pending=False):
    """Yield an independent HTTP agent with mutable .rows, .creds and .jobs."""
    metrics = sorted({key for point in rows for key in point["values"]})
    agent = SimpleNamespace(
        kind=kind,
        rows=rows,
        target=target,
        pending=pending,
        requests=[],
        jobs=[],
        accepted={},
        overrides={},
        capabilities={"name": name or kind.title(), "kinds": [kind], "metrics": metrics},
    )
    with ThreadingHTTPServer(("127.0.0.1", 0), _handler(agent)) as server:
        agent.creds = {
            "provider": "local",
            "url": f"http://127.0.0.1:{server.server_port}",
            "token": secrets.token_urlsafe(24),
        }
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield agent
        finally:
            server.shutdown()
            thread.join(timeout=3)


DAY = "2026-12-23"
ROWS = [{"day": DAY, "values": {"views": 21}}]
TASK = {
    "kind": "instagram",
    "target": "",
    "metrics": ["views"],
    "id": "r1",
    "start": DAY,
    "end": DAY,
    "instruction": "請讀每日瀏覽量。",
}


class Workers(TestCase):
    def setUp(self):
        self.client = local_agent
        self.ig = self.enterContext(fixture_agent("instagram", ROWS, name="社群分析", pending=True))

    def test_independent_workers_and_durable_ticket(self):
        with fixture_agent("x", ROWS) as x:
            self.assertEqual(self.client.discover(self.ig.creds), self.ig.capabilities)
            self.assertEqual(self.client.discover(x.creds), x.capabilities)
            queued = self.client.run(self.ig.creds, TASK)
            self.assertEqual(queued["status"], "pending")
            other = self.client.run(x.creds, dict(TASK, kind="x"))
            self.assertEqual(json.loads(other["text"])["kind"], "x")
            ticket = json.loads(json.dumps(queued["ticket"]))
            finished = self.client.run(self.ig.creds, TASK, ticket)
            self.assertEqual(finished["status"], "complete")
            self.assertEqual(json.loads(finished["text"])["rows"], ROWS)
            self.assertEqual(self.ig.requests, ["/capabilities", "/jobs", "/jobs/r1"])
            self.assertEqual(self.ig.jobs, [TASK])
            self.assertEqual(len(x.jobs), 1)

    def test_secret_and_address_never_displayed(self):
        bad = dict(self.ig.creds, token="wrong")
        with self.assertRaises(Problem) as raised:
            self.client.discover(bad)
        answer = self.client.run(bad, TASK)
        self.assertEqual(answer["status"], "error")
        for secret in (self.ig.creds["token"], self.ig.creds["url"], "wrong"):
            self.assertNotIn(secret, str(raised.exception) + str(answer))

    def test_hermes_requires_consent_and_polls_the_same_run(self):
        creds = dict(self.ig.creds, provider="hermes", kind="instagram")
        self.assertEqual(self.client.run(creds, TASK)["status"], "error")
        self.assertEqual(self.ig.requests, [])
        creds["allow_cost"] = True
        self.ig.overrides["/v1/models"] = ({"data": [{"id": "hermes-agent"}]},)
        self.assertEqual(self.client.discover(creds)["name"], "Hermes Agent")
        self.ig.overrides["/v1/runs"] = ({"run_id": "run_1", "status": "started"}, 202)
        answer = self.client.run(creds, TASK)
        self.assertEqual(answer["status"], "pending")
        self.assertNotIn(creds["token"], str(self.ig.jobs))
        status = {"run_id": "run_1", "status": "running", "pending_controls": [{"type": "approval"}]}
        self.ig.overrides["/v1/runs/run_1"] = (status,)
        waiting = self.client.run(creds, TASK, answer["ticket"])
        self.assertEqual(waiting["status"], "approval")
        report = {"kind": "instagram", "target": "", "rows": ROWS}
        status.update(status="completed", pending_controls=[], output=json.dumps(report))
        done = self.client.run(creds, TASK, waiting["ticket"])
        self.assertEqual(json.loads(done["text"]), report)
        self.assertEqual(len(self.ig.jobs), 1)
        self.assertEqual(self.client.run(creds, dict(TASK, kind="x"))["status"], "error")

    def test_bad_ticket_or_weird_response(self):
        for ticket in ({"id": "../admin"}, {"id": "ok", "task": "r2"}):
            self.assertEqual(self.client.run(self.ig.creds, TASK, ticket)["status"], "error")
        self.assertEqual(self.ig.requests, [])
        self.ig.overrides["/jobs"] = (
            {"status": "complete", "result": {"kind": "x", "target": "", "rows": ROWS}},
        )
        self.assertEqual(self.client.run(self.ig.creds, TASK)["status"], "error")
        self.ig.overrides["/capabilities"] = ({"name": "bad", "kinds": ["x"], "metrics": []},)
        with self.assertRaises(Problem):
            self.client.discover(self.ig.creds)

    def test_no_ungranted_dispatch_and_no_invalid_dates(self):
        grant = dict(self.ig.creds, kind="instagram", metrics=["views"])
        for change in (
            {"kind": "x"},
            {"metrics": ["likes"]},
            {"metrics": ["views", "views"]},
            {"start": "20261223"},
            {"end": "2026-12-01"},
            {"id": "../task"},
        ):
            with self.subTest(change=change):
                result = self.client.run(grant, TASK | change)
                self.assertEqual(result["status"], "error")
        self.assertEqual(self.ig.requests, [])

    def test_repeated_submissions_and_interrupted_lookup(self):
        queued = self.client.run(self.ig.creds, TASK)
        self.assertEqual(self.client.run(self.ig.creds, TASK), queued)
        self.assertEqual(len(self.ig.jobs), 1)
        self.ig.overrides["/jobs/r1"] = ({"error": self.ig.creds["token"]}, 503)
        answer = self.client.run(self.ig.creds, TASK, queued["ticket"])
        self.assertEqual(answer["status"], "error")
        self.assertEqual(answer["ticket"], queued["ticket"])
        self.assertNotIn(self.ig.creds["token"], str(answer))

    def test_loopback_only_and_no_redirects(self):
        self.ig.overrides["/capabilities"] = ({}, 302)
        with self.assertRaises(Problem):
            self.client.discover(self.ig.creds)
        self.assertEqual(self.ig.requests, ["/capabilities"])
        with patch("http.client.HTTPConnection.connect") as connect:
            for url in (
                "http://127.0.0.1@host:1234",
                "https://remote.example:443",
                "http://127.0.0.1:1234/jobs",
                "http://localhost:8000",
                "file:///tmp",
            ):
                with self.assertRaises(Problem):
                    self.client.discover(dict(self.ig.creds, url=url))
            connect.assert_not_called()


class CsvReader(TestCase):
    def setUp(self):
        self.client = local_agent
        location = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(location) / "貼文.csv"
        self.creds = {"provider": "csv", "path": str(self.path), "kind": "instagram"}

    def test_chinese_headers_date_filter_and_changes(self):
        self.path.write_text(
            '日期,瀏覽次數,按讚數\n2026年12月22日,7,9\n2026/12/23,"1,234",0\n', encoding="utf-8-sig"
        )
        caps = self.client.discover(self.creds)
        self.assertEqual(caps["kinds"], ["instagram"])
        self.assertCountEqual(caps["metrics"], ["views", "likes"])
        first = self.client.run(self.creds, TASK)
        self.assertEqual(json.loads(first["text"])["rows"], [{"day": DAY, "values": {"views": 1234}}])
        self.path.write_text("Date,views\n20261223,\n", encoding="utf-8-sig")
        second = self.client.run(self.creds, TASK)
        self.assertIsNone(json.loads(second["text"])["rows"][0]["values"]["views"])

    def test_only_local_files(self):
        with patch("pathlib.Path.open") as opened:
            for path in (
                r"\\machine\share\file.csv",
                "//host.name/a.csv",
                "../a.csv",
                "http://example.org/report.csv",
                "C:/not-a-report.txt",
            ):
                with self.assertRaises(Problem):
                    self.client.discover(dict(self.creds, path=path))
            opened.assert_not_called()

    def test_drift_duplicates_and_invalid_values(self):
        for rows in (
            "day,reach\n2026-12-23,5",
            "day,views,瀏覽\n2026-12-23,5,6",
            "day,views\n2026-12-23,5\n2026-12-23,6",
            "day,views\n2026-12-23,=5",
        ):
            self.path.write_text(rows, encoding="utf-8")
            self.assertEqual(self.client.run(self.creds, TASK)["status"], "error")
