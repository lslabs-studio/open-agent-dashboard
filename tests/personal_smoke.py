"""Run from the project root with python -m tests.personal_smoke -v.

Wait for a real daily deadline, then advance only the test dashboard's clock one
day to exercise a second, distinct reporting date. No real Gmail or Grok.
"""

import json
import re
import threading
import time
import unittest
from datetime import datetime, timedelta
from email import message_from_bytes, policy
from unittest.mock import patch
from urllib.parse import unquote

from board import delivery, grok, httpd
from tests import test_personal as fixtures
from tests.scheduled_smoke import log, now
from tests.test_workflow import days

DAY = timedelta(days=1)
ROLES = {"instagram": "Muse", "x": "Grok Bot", "threads": "Dots"}
RECIPIENTS = {"instagram": fixtures.MUSE["recipient"], "threads": fixtures.DOTS["recipient"]}


def rows(end, value):
    stamp = datetime.fromisoformat(end) + DAY
    return days(stamp - 14 * DAY) + days(stamp, value)


class PersonalSmoke(unittest.TestCase):
    req = fixtures.PersonalTest.req
    admin = fixtures.PersonalTest.admin
    submit = fixtures.PersonalTest.submit
    login = fixtures.PersonalTest.login

    def setUp(self):
        fixtures.forms.ConsentTest.setUp(self)
        self.folder = self.r.home / "Reports"
        self.folder.mkdir()
        self.outbox = {}
        self.inbox = {}
        self.send = self.enterContext(patch("board.gmail.send", side_effect=self.capture))
        self.replies = self.enterContext(patch("board.gmail.replies", side_effect=self.receive))
        self.external = self.enterContext(
            patch("board.connectors._HTTP.open", side_effect=AssertionError("offline test"))
        )
        # Spy only. Every check goes through the real Grok folder reader.
        self.reader = self.enterContext(patch("board.grok.run", wraps=grok.run))
        self.stop = threading.Event()
        self.worker = threading.Thread(target=httpd.work, args=(self.r, self.stop), daemon=True)
        self.worker.start()
        self.addCleanup(self.shutdown)

    def shutdown(self):
        self.stop.set()
        self.r.wake.set()
        self.worker.join(timeout=12)
        self.assertFalse(self.worker.is_alive())
        self.external.assert_not_called()
        log("stopped")

    def capture(self, account, raw):
        msg = message_from_bytes(raw, policy=policy.default)
        self.assertEqual(account["address"], fixtures.GMAIL["address"])
        self.assertEqual(str(msg["From"]), account["address"])
        task = fixtures.message_task(msg)
        job = task["job_id"]
        self.outbox[job] = (str(msg["To"]), task, raw)
        return {"id": job, "threadId": "thread-" + job}

    def receive(self, account, recipient, job, thread):
        self.assertEqual(account["address"], fixtures.GMAIL["address"])
        if thread == "thread-" + job and self.outbox[job][0] == recipient:
            return [self.inbox[job]] if job in self.inbox else []
        return []

    def wait(self, condition, seconds, reason):
        deadline = time.monotonic() + seconds
        while not condition():
            if time.monotonic() >= deadline or not self.worker.is_alive():
                roles = self.r.read(self.bid)["automation"]["roles"]
                self.fail(f"{reason}: {[(r['kind'], r['status']) for r in roles]}")
            time.sleep(0.25)

    def authorize(self):
        self.assertFalse(self.r.boards()["boards"])
        self.due = (now() + timedelta(seconds=105)).replace(second=0, microsecond=0)
        goal = (
            f"每天 {self.due:%H:%M} 由 Muse 看 IG 瀏覽量，Grok Bot 看 X 瀏覽量，"
            "Dots 看 Threads 瀏覽量，週比下降 20% 才通知"
        )
        _, headers = self.submit(self.admin("welcome")["url"], {"goal": goal})
        self.bid = self.r.boards()["boards"][0]["id"]
        info = self.r.read(self.bid)["automation"]
        self.assertEqual((info["total"], info["ready"], info["notify"]), (3, 0, True))
        self.assertEqual({r["kind"]: r["preferred"] for r in info["roles"]}, ROLES)
        self.assertEqual(info["daily_at"], self.due.strftime("%H:%M"))
        self.assertFalse(list(self.folder.iterdir()))
        log("planned", due=self.due.isoformat(), ready=0)
        url = self.login(headers["Location"])
        for approval in (
            fixtures.MUSE,
            fixtures.DOTS,
            {"action": "delivery", "channel": "local"},
            {"action": "grok", "folder": str(self.folder), "allow_cost": "yes"},
        ):
            _, headers = self.submit(url, approval)
            url = headers["Location"]
        # Decode the prefilled setup instruction without ever opening the app.
        page = self.req(url)[0]
        page = page[page.index('class="dock"'):]
        prompt = unquote(re.search(r'grokbot://app/v1/prompt\?text=([^"]+)', page)[1])
        self.rid = re.search(r"OpenAgent Dashboard-([a-f0-9]{32})", prompt)[1]
        self.assertIn(f"Asia/Taipei 每天 {self.due:%H:%M}", prompt)
        self.assertIn('"kind":"x"', prompt)
        self.assertIn("open-agent-dashboard-" + self.rid + "-YYYY-MM-DD.json", prompt)

    def respond(self, cycle, values):
        def dispatched():
            ids = {c.args[1]["id"] for c in self.reader.call_args_list}
            return len(self.outbox) == 2 * (cycle + 1) and len(ids) == cycle + 1

        self.wait(dispatched, 130 if cycle == 1 else 25, "waiting for three distinct jobs")
        if cycle == 1:
            self.assertGreaterEqual(now(), self.due)
        seen = set()
        end = self.reader.call_args.args[1]["end"]
        for job in self.outbox.keys() - self.inbox.keys():
            recipient, task, raw = self.outbox[job]
            kind = task["kind"]
            self.assertEqual(recipient, RECIPIENTS[kind])
            self.assertEqual((task["end"], task["metrics"]), (end, ["views"]))
            self.inbox[job] = fixtures.response(raw, rows(end, values[kind]))
            seen.add(kind)
        self.assertEqual(seen, RECIPIENTS.keys())
        path = self.folder / f"open-agent-dashboard-{self.rid}-{end}.json"
        # The Bot must never overwrite an existing report for the same day.
        fresh = not path.exists()
        if fresh:
            report = {
                "kind": "x",
                "target": "",
                "routine_id": self.rid,
                "rows": rows(end, values["x"]),
            }
            staged = path.with_suffix(".tmp")
            staged.write_text(json.dumps(report), encoding="utf-8")
            staged.rename(path)
        if cycle != 1:
            self.assertTrue(fresh)
        log(
            "provider_responses",
            cycle=cycle,
            simulated_day=cycle == 2,
            end=end,
            new_grok_file=fresh,
        )
        return end

    def verify(self, cycle, values, end):
        def complete():
            state = self.r.read(self.bid)["automation"]
            notices = delivery.status(self.r, self.bid)["items"]
            return state["ready"] == 3 and sum(n["state"] == "sent" for n in notices) == cycle

        self.wait(complete, 40, "waiting for validated reports and notifications")
        board = self.r.read(self.bid)
        info = board["automation"]
        self.assertEqual(info["verified"], cycle == 2)
        self.assertEqual(self.send.call_count, 2 * (cycle + 1))
        self.assertEqual(self.replies.call_count, self.send.call_count)
        self.assertEqual({r["kind"]: r["agent"] for r in info["roles"]}, ROLES)
        by_id = {r["source_id"]: r["kind"] for r in info["roles"]}
        for role in info["roles"]:
            self.assertEqual((role["cycles"], role["latest_day"]), (cycle, end))
        checks = {by_id[c["source_id"]]: c for c in board["insights"]["checks"]}
        changes = {k: c["change_pct"] for k, c in checks.items()}
        self.assertEqual(changes, {k: v - 100 for k, v in values.items()})
        notices = delivery.status(self.r, self.bid)["items"]
        self.assertEqual(len(notices), cycle)
        if cycle:
            kind = "instagram" if cycle == 1 else "x"
            alert = notices[0]
            self.assertEqual((alert["kind"], alert["period"]), ("alert", end))
            self.assertEqual(alert["metric_id"], checks[kind]["metric_id"])
            text = (self.r.home / "notifications" / alert["filename"]).read_text(encoding="utf-8")
            self.assertIn(f"{changes[kind]}%", text)
        log(
            "complete",
            cycle=cycle,
            simulated_day=cycle == 2,
            ready=info["ready"],
            verified=info["verified"],
            changes=changes,
            notices=len(notices),
            sent=self.send.call_count,
        )

    def test_daily_team(self):
        self.authorize()
        wall = self.r.clock
        for cycle, values in enumerate(
            (
                {"instagram": 100, "x": 110, "threads": 100},
                {"instagram": 75, "x": 110, "threads": 81},
                {"instagram": 95, "x": 70, "threads": 105},
            )
        ):
            if cycle == 1:
                self.assertLess(now(), self.due)
            if cycle == 2:
                # Only this extra cycle skips a day. The worker keeps its
                # ordinary polling interval. No tick, refresh or wake request.
                self.r.clock = lambda: wall() + DAY
            end = self.respond(cycle, values)
            self.verify(cycle, values, end)


if __name__ == "__main__":
    unittest.main()
