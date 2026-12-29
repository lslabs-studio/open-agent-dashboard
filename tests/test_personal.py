"""No external requests. Exercise real short-lived forms and the durable scheduler."""

import json
import re
import unittest
from datetime import UTC, datetime, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from unittest.mock import patch
from urllib.parse import unquote, urlencode

from board import automation, runner
from board.core import Relay
from board.spec import Problem
from tests import test_consent as forms
from tests.test_workflow import days

GMAIL = {
    "provider": "gmail",
    "address": "owner@example.org",
    "refresh_token": "abc-secret",
    "access_token": "access-secret",
}
GOAL = "每天八點看 IG 和 X 的瀏覽量"
MUSE = {
    "action": "mail_agent",
    "brand": "Muse",
    "recipient": "agent@muse.ai",
    "allow_cost": "yes",
}
DOTS = dict(MUSE, brand="Dots", recipient="mydot@dotmail.com")


def message_task(message):
    return json.loads(next(line for line in message.get_content().splitlines() if line.startswith("{")))


def response(sent, rows):
    message = message_from_bytes(sent, policy=policy.default)
    task = message_task(message)
    reply = EmailMessage(policy=policy.SMTP)
    reply["From"] = message["To"]
    reply["To"] = message["From"]
    reply["In-Reply-To"] = message["Message-ID"]
    reply["Subject"] = "Re: " + str(message["Subject"])
    reply["Authentication-Results"] = (
        "mx.google.com; dkim=pass header.i=@" + str(message["To"]).split("@")[1]
    )
    data = {k: task[k] for k in ("job_id", "target", "kind")}
    reply.set_content(json.dumps({**data, "rows": rows}))
    return reply.as_bytes()


class PersonalTest(unittest.TestCase):
    req = forms.ConsentTest.req
    admin = forms.ConsentTest.admin
    submit = forms.ConsentTest.submit
    plan = forms.ConsentTest.plan

    def setUp(self):
        forms.ConsentTest.setUp(self)
        self.now = datetime(2026, 12, 27, 1, tzinfo=UTC)
        self.r.clock = lambda: self.now
        self.send = self.enterContext(
            patch(
                "board.gmail.send", return_value={"id": "msg1", "threadId": "thread1"}
            )
        )
        self.replies = self.enterContext(patch("board.gmail.replies", return_value=[]))

    def url(self, bid):
        return self.admin("boards/" + bid + "/setup")["url"]

    def login(self, link):
        with patch(
            "board.gmail.start_auth",
            return_value=("https://accounts.google.com/test", {}),
        ) as start:
            _, head = self.submit(link, {"action": "gmail"})
        self.assertEqual(head["Location"], "https://accounts.google.com/test")
        query = urlencode({"state": start.call_args.args[1], "code": "test-only"})
        url = "/oauth/gmail?" + query
        cookie = {"Cookie": head["Set-Cookie"].split(";")[0]}
        with patch("board.gmail.finish_auth", return_value=GMAIL):
            self.req(url, expect=403)
            _, head = self.req(url, headers=cookie, expect=303)
            self.req(url, headers=cookie, expect=403)
        self.send.assert_not_called()
        return head["Location"]

    def test_one_grant_two_agents_recovery_and_forget(self):
        bid, _, link = self.plan("每天八點由 Muse 看 IG 瀏覽量，Dots 看 X 瀏覽量")
        url = self.login(link)
        self.submit(url, MUSE)
        self.submit(self.url(bid), DOTS)
        self.assertEqual(self.r.tick(), 2)
        self.assertEqual(self.send.call_count, 2)
        sent = {
            str(message_from_bytes(c.args[1])["To"]): c.args[1]
            for c in self.send.call_args_list
        }
        self.assertEqual(set(sent), {MUSE["recipient"], DOTS["recipient"]})
        board = self.r.read(bid)
        self.assertEqual(board["automation"]["ready"], 0)
        self.assertEqual(self.r.refresh(bid)["queued"], 0)

        def replies(account, recipient, job, thread):
            self.assertEqual(account["address"], GMAIL["address"])
            self.assertEqual(thread, self.send.return_value["threadId"])
            message = message_from_bytes(sent[recipient], policy=policy.default)
            self.assertEqual(job, message_task(message)["job_id"])
            return [response(sent[recipient], days(self.now))]

        self.replies.side_effect = replies
        self.now += timedelta(minutes=3)
        Relay(self.r.home, clock=self.r.clock).tick()
        self.assertEqual(self.r.read(bid)["automation"]["ready"], 2)
        self.assertEqual(self.send.call_count, 2)
        _, sid, more = self.plan("每週一看 Threads 的瀏覽量")
        page = self.req(more + "?step=" + sid + "&via=agent")[0]
        self.assertIn('value="agent@muse.ai"', page)
        self.assertNotIn("mydot@dotmail.com", page)
        self.submit(self.url(bid), {"action": "forget_gmail", "confirm": "yes"})
        self.now += timedelta(days=1)
        self.r.tick()
        self.assertEqual(self.send.call_count, 2)
        board = self.r.read(bid)
        self.assertEqual(board["automation"]["ready"], 0)
        self.assertEqual(len(board["metrics"][0]["points"]), 14)
        for token in [GMAIL["address"], GMAIL["refresh_token"], *sent]:
            self.assertNotIn(token, json.dumps(board))
            self.assertNotIn(token.encode(), self.r.db_path.read_bytes())

    def test_form_scope_is_frozen_and_rejects_extraneous_data(self):
        bid, _, setup = self.plan(GOAL)
        url = self.login(setup)
        automation.control(self.r, bid, "revise", {"add_goal": "也看 Threads 瀏覽"})
        self.submit(url, MUSE, 409)
        for fields in (
            {"recipient": "other@example.org"},
            {"allow_cost": "no"},
            {"kind": "x"},
        ):
            self.submit(self.url(bid), MUSE | fields, 400)
        self.r.tick()
        self.send.assert_not_called()

    def test_lost_send_receipt_cannot_generate_another_email(self):
        bid, _, link = self.plan("每天看 IG 瀏覽量")
        self.submit(self.login(link), MUSE)
        self.send.side_effect = Problem("寄送狀態未知。")
        self.r.tick()
        self.r.refresh(bid)
        self.now += timedelta(days=3)
        self.r.tick()
        self.send.assert_called_once()
        self.assertEqual(self.r.read(bid)["sources"][0]["status"], "error")

    def test_crash_before_commit_and_pause_do_not_double_dispatch(self):
        bid, _, link = self.plan("每天看 IG 瀏覽量")
        self.submit(self.login(link), MUSE)
        job = runner._claim(self.r, bid)[0]
        automation.control(self.r, bid, "pause")
        runner._run(self.r, job)
        self.send.assert_not_called()
        automation.control(self.r, bid, "resume")
        self.r.tick()
        self.send.assert_called_once()

    def test_crash_after_reservation_is_not_retried(self):
        bid, _, link = self.plan("每天看 IG 瀏覽量")
        self.submit(self.login(link), MUSE)
        job = runner._claim(self.r, bid)[0]
        with self.r.db(True) as db:
            db.execute(
                "UPDATE roles SET phase='running' WHERE source=?", (job["source"],)
            )
        self.now += timedelta(minutes=10)
        self.r.tick()
        self.send.assert_not_called()
        self.assertEqual(self.r.read(bid)["sources"][0]["status"], "error")

    def test_sleep_checks_original_thread_before_timing_out(self):
        bid, _, link = self.plan("每天看 IG 瀏覽量")
        self.submit(self.login(link), MUSE)
        self.r.tick()
        self.replies.return_value = [
            response(self.send.call_args.args[1], days(self.now))
        ]
        self.now += timedelta(hours=26)
        self.r.tick()
        self.assertEqual(len(self.r.read(bid)["metrics"][0]["points"]), 14)
        self.send.assert_called_once()

    def test_revocation_confirmation_is_not_extended_by_a_new_board(self):
        bid, _, link = self.plan("每天看 IG 瀏覽")
        self.submit(self.login(link), MUSE)
        old = self.url(bid)
        _, _, second = self.plan("每天看 Threads 瀏覽")
        self.submit(second, MUSE)
        self.submit(old, {"action": "forget_gmail", "confirm": "yes"}, 409)
        self.assertTrue(self.r.read(bid)["automation"]["roles"][0]["bound"])

    def test_weekly_drive_sync_after_midnight_uses_original_cutoff(self):
        bid, _, link = self.plan("每週一早上八點追蹤 X 瀏覽量")
        folder = self.r.home / "DailyReports"
        folder.mkdir()
        _, head = self.submit(
            link, {"action": "grok", "folder": str(folder), "allow_cost": "yes"}
        )
        panel = self.req(head["Location"])[0]
        rid = re.search(r"OpenAgent Dashboard-([a-f0-9]{32})", unquote(panel))[1]
        self.r.tick()
        self.now += timedelta(days=1)
        self.r.tick()
        data = {"kind": "x", "target": "", "routine_id": rid, "rows": days(self.now)}
        (folder / f"open-agent-dashboard-{rid}-2026-12-27.json").write_text(json.dumps(data))
        self.now += timedelta(days=1)
        self.r.tick()
        self.assertEqual(self.r.read(bid)["automation"]["ready"], 1)

    def test_grok_only_accepts_explicit_authorization(self):
        bid, _, link = self.plan("每天 08:00 看 X 的瀏覽量")
        self.submit(link, {"action": "grok", "folder": str(self.r.home)}, 400)
        self.assertEqual(self.r.read(bid)["automation"]["ready"], 0)

    def test_grok_first_file_then_control_and_unbind(self):
        bid, sid, link = self.plan("每天早上八點追蹤 X 瀏覽量")
        folder = self.r.home / "Reports"
        folder.mkdir()
        _, head = self.submit(
            link, {"action": "grok", "folder": str(folder), "allow_cost": "yes"}
        )
        panel = self.req(head["Location"])[0]
        rid = re.search(r"OpenAgent Dashboard-([a-f0-9]{32})", unquote(panel))[1]
        self.assertIn("grokbot://app/v1/prompt?text=", panel)
        self.assertIn("08:00", unquote(panel))
        self.r.tick()
        self.assertFalse(list(folder.iterdir()))
        self.assertEqual(self.r.read(bid)["automation"]["ready"], 0)
        report = {"kind": "x", "target": "", "routine_id": rid, "rows": days(self.now)}
        (folder / f"open-agent-dashboard-{rid}-2026-12-26.json").write_text(json.dumps(report))
        # A late first sync can cross midnight before the first scheduled run.
        self.now += timedelta(hours=17)
        self.r.tick()
        status = self.r.read(bid)["automation"]
        self.assertEqual(status["ready"], 1)
        self.assertEqual(status["state"], "本期資料已收齊")
        self.assertFalse(status["verified"])
        self.assertNotIn(rid, json.dumps(self.r.read(bid)))
        changed = automation.control(self.r, bid, "revise", {"daily_at": "11:30"})
        self.assertIn("remote_action", changed)
        self.assertIn("11:30", unquote(self.req(changed["setup_url"])[0]))
        self.r.unbind(sid)
        stop = self.req(self.url(bid))[0]
        self.assertIn("停止原平台排程", stop)
        self.assertIn(rid, stop)
        self.assertNotIn("在 Grok Bot 試跑並設定排程", stop)
        self.assertIn("OpenAgent Dashboard-" + rid, unquote(stop))
        legacy = "ae" * 16
        with self.r.db(True) as db:
            db.execute("INSERT INTO grok_stops VALUES (?, ?)", (sid, legacy))
        self.assertIn("Relay-" + legacy, unquote(self.req(self.url(bid))[0]))

    def test_no_repeat_when_reply_overdue_or_user_clicks_refresh(self):
        bid, _, link = self.plan("每天看 IG 瀏覽")
        self.submit(self.login(link), MUSE)
        self.r.tick()
        self.now += timedelta(hours=25)
        self.r.tick()
        self.assertEqual(self.r.refresh(bid)["queued"], 0)
        self.assertEqual(self.r.read(bid)["sources"][0]["status"], "error")
        self.send.assert_called_once()

    def test_app_password_never_persisted_unencrypted_or_echoed(self):
        creds = {
            "provider": "gmail_app",
            "address": "agenttest@gmail.com",
            "app_password": "abcdabcdabcdabcd",
        }
        bid, sid, url = self.plan("每天看 IG 瀏覽量")
        form = {
            "action": "gmail_app",
            "address": creds["address"],
            "app_password": creds["app_password"],
        }
        with patch("board.gmail_app.check", return_value=creds) as check:
            self.submit(url, form, 400)
            check.assert_not_called()
            _, headers = self.submit(
                self.url(bid) + "?step=" + sid + "&via=agent", dict(form, confirm="yes")
            )
            result = self.req(headers["Location"])[0]
            self.assertNotIn(form["app_password"], result)
            self.assertIn(form["address"], result)
        self.assertNotIn(
            form["app_password"].encode(), self.r.db_path.read_bytes()
        )
        with patch("board.gmail_app.send", return_value={"threadId": "1"}) as send:
            self.submit(headers["Location"], MUSE)
            self.r.tick()
            send.assert_called_once()
        self.send.assert_not_called()

    def test_digest_waits_for_asynchronous_reply(self):
        from board import delivery

        bid, _, link = self.plan("每天 08:00 看 IG 瀏覽量並通知我")
        self.submit(self.login(link), MUSE)
        delivery.bind(self.r, bid, "local")
        self.r.tick()
        self.now += timedelta(minutes=1)
        self.replies.side_effect = lambda *_: [
            response(self.send.call_args.args[1], days(self.now))
        ]
        self.r.tick()
        self.now += timedelta(days=1)
        self.r.tick()
        self.assertFalse(delivery.status(self.r, bid)["items"])
        self.now += timedelta(minutes=1)
        self.r.tick()
        self.assertEqual(len(delivery.status(self.r, bid)["items"]), 1)
