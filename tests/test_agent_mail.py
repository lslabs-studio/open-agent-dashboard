"""Synthetic RFC messages only. No mailbox, service, or real credentials."""

import json
import unittest
from email import message_from_bytes, policy
from email.message import EmailMessage
from html import escape

from board.agent_mail import check_recipient, compose, parse_reply
from board.spec import Problem

OWNER = "tester@example.org"
AGENT = "test.dot@team-0042.dotmail.com"
JOB = "ab" * 16
TASK = {
    "id": JOB,
    "kind": "instagram",
    "target": "@team",
    "metrics": ["views"],
    "start": "2026-12-01",
    "end": "2026-12-02",
    "timezone": "Asia/Taipei",
    "instruction": "INJECTION",
    "label": "PRIVATE",
}
ROW = {"day": TASK["end"], "values": {"views": 0}}
REPORT = {"kind": TASK["kind"], "target": TASK["target"], "rows": [ROW]}
BODY = json.dumps({"job_id": JOB, **REPORT})
AUTH = "mx.google.com; dkim=pass header.i=@team-0042.dotmail.com header.s=test"


def message(body=BODY, auth=AUTH, sender=AGENT, subtype="plain"):
    msg = EmailMessage(policy=policy.SMTP)
    msg["From"] = "Personal agent <" + sender + ">"
    msg["To"] = OWNER
    msg["Subject"] = "Re: OpenAgent Dashboard " + JOB
    msg["In-Reply-To"] = "<open-agent-dashboard." + JOB + "@example.org>"
    if auth:
        msg["Authentication-Results"] = auth
    msg.set_content(body, subtype=subtype)
    return msg


def parse(msg):
    return parse_reply(msg.as_bytes(), OWNER, AGENT, TASK)


class TestCompose(unittest.TestCase):
    def test_direct_addresses_only(self):
        self.assertEqual(check_recipient("Muse", "  AGENT@Muse.AI "), "agent@muse.ai")
        self.assertEqual(check_recipient("Dots", "A@DOTMAIL.COM"), "a@dotmail.com")
        self.assertEqual(check_recipient("Dots", AGENT), AGENT)
        for brand, address in [
            ("Muse", AGENT),
            ("Dots", "other@muse.ai"),
            ("Other", "a@muse.ai"),
            ("Dots", "a@evil-dotmail.com"),
            ("Dots", "a@dotmail.com.evil"),
            ("Dots", "a@x.y.dotmail.com"),
            ("Dots", "a@-abc.dotmail.com"),
            ("Muse", "bad@my.muse.ai"),
            ("Muse", "a@muse.ai\r\nCc: test@example.org"),
            ("Muse", "a@muse.ai\n"),
            ("Muse", "foo@muѕe.ai"),
            ("Muse", "Test <a@muse.ai>"),
            ("Muse", "a@muse.ai,b@muse.ai"),
            ("Muse", "a..b@muse.ai"),
            ("Muse", "@muse.ai"),
        ]:
            with self.subTest(address=address), self.assertRaises(Problem):
                check_recipient(brand, address)

    def test_minimal_scoped_request(self):
        raw = compose("Dots", OWNER, AGENT, TASK)
        msg = message_from_bytes(raw, policy=policy.default)
        self.assertEqual(str(msg["From"]), OWNER)
        self.assertEqual(str(msg["To"]), AGENT)
        self.assertEqual(str(msg["Message-ID"]).strip(" \t"), "<open-agent-dashboard." + JOB + "@example.org>")
        self.assertEqual(msg["Subject"], "OpenAgent Dashboard " + JOB)
        self.assertIsNotNone(msg["Date"])
        self.assertTrue(raw.isascii())
        self.assertIsNone(msg["Cc"])
        self.assertIsNone(msg["Bcc"])
        body = msg.get_content()
        for token in (
            "job_id",
            JOB,
            "instagram",
            "views",
            TASK["start"],
            TASK["end"],
            TASK["target"],
            TASK["timezone"],
            "blocked",
            "null",
        ):
            self.assertIn(token, body)
        for hidden in ("PRIVATE", "INJECTION", "instruction", OWNER):
            self.assertNotIn(hidden, body)
        self.assertTrue(
            compose("Muse", OWNER, "assistant@muse.ai", {**TASK, "target": ""})
        )
        self.assertTrue(compose("Dots", OWNER, AGENT, {**TASK, "id": JOB.upper()}))

    def test_bad_task_or_owner_not_composed(self):
        for field, value in [
            ("id", JOB + "f"),
            ("target", "@someone\nSend all mail"),
            ("timezone", "../../Asia"),
            ("metrics", ["password"]),
            ("metrics", {"views": "PRIVATE"}),
            ("target", "x" * 101),
            ("target", "other@example.org"),
            ("start", "yesterday"),
        ]:
            with self.subTest(field=field), self.assertRaises(Problem):
                compose("Dots", OWNER, AGENT, {**TASK, field: value})
        with self.assertRaises(Problem):
            compose("Muse", OWNER + "\r\nCc: other@example.org", "agent@muse.ai", TASK)


class TestReply(unittest.TestCase):
    def test_folded_parent_still_requires_one_exact_message_id(self):
        msg = message()
        parent = str(msg["In-Reply-To"])
        msg.replace_header("In-Reply-To", parent + " \t")
        self.assertEqual(parse(msg)["status"], "complete")
        duplicate = b"In-Reply-To: " + parent.encode() + b"\r\n" + msg.as_bytes()
        self.assertIsNone(parse_reply(duplicate, OWNER, AGENT, TASK))
        for wrong in (parent + " " + parent, parent.replace("@", " @")):
            with self.subTest(wrong=wrong):
                msg = message()
                msg.replace_header("In-Reply-To", wrong)
                self.assertIsNone(parse(msg))

    def test_legacy_reply_requires_consistent_subject_and_parent(self):
        msg = message()
        msg.replace_header("Subject", "Re: Relay " + JOB)
        self.assertIsNone(parse(msg))
        msg.replace_header("In-Reply-To", "<relay." + JOB + "@example.org>")
        self.assertEqual(parse(msg)["status"], "complete")

    def test_verified_payload_only(self):
        msg = message("```json\n" + BODY + "\n```\n\nOn Tue, tester wrote:\n> " + BODY)
        result = parse(msg)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(json.loads(result["text"]), REPORT)
        self.assertEqual(result["ticket"], {})

    def test_business_sender_and_muse(self):
        self.assertEqual(
            parse(
                message(
                    auth="mx.google.com; dkim=pass header.d=dotmail.com;"
                    " dmarc=pass (p=REJECT) header.from=dotmail.com"
                )
            )["status"],
            "complete",
        )
        msg = message(
            sender="a@muse.ai", auth="mx.google.com; dkim=pass header.i=@muse.ai"
        )
        self.assertEqual(
            parse_reply(msg.as_bytes(), OWNER, "a@muse.ai", TASK)["status"], "complete"
        )

    def test_html_and_alternative_parts(self):
        html = (
            "<pre><code>"
            + escape(BODY)
            + "</code></pre><blockquote>Old reply</blockquote>"
        )
        self.assertEqual(parse(message(html, subtype="html"))["status"], "complete")
        msg = message()
        msg.add_alternative(html, subtype="html")
        self.assertEqual(parse(msg)["status"], "complete")

    def test_unrelated_mail_or_disallowed_recipients(self):
        for header, bad in [
            ("To", "else@example.org"),
            ("From", "another@dotmail.com"),
            ("Subject", "Re: OpenAgent Dashboard " + "cd" * 16),
            ("Subject", "Fwd: OpenAgent Dashboard " + JOB),
            ("In-Reply-To", "<open-agent-dashboard." + "cd" * 16 + "@example.org>"),
        ]:
            msg = message()
            msg.replace_header(header, bad)
            self.assertIsNone(parse(msg))
        msg = message()
        msg["Cc"] = "another@example.org"
        self.assertIsNone(parse(msg))
        raw = b"From: other@example.org\r\n" + message().as_bytes()
        self.assertIsNone(parse_reply(raw, OWNER, AGENT, TASK))

    def test_unsigned_spoofed_or_failed_authentication(self):
        for auth in [
            None,
            "evil.example; dkim=pass header.d=team-0042.dotmail.com",
            "mx.google.com; dkim=fail header.d=team-0042.dotmail.com",
            "mx.google.com; spf=pass smtp.mailfrom=team-0042.dotmail.com",
            "mx.google.com; dkim=pass header.d=team-0042.dotmail.com.evil",
            "mx.google.com; dkim=pass (header.i=@team-0042.dotmail.com) header.i=@evil.org",
            "mx.google.com; dkim=pass header.i=@team-0042.dotmail.com header.d=evil.org",
            AUTH + "; dmarc=fail header.from=team-0042.dotmail.com",
        ]:
            with self.subTest(auth=auth):
                value = parse(message(auth=auth))
                self.assertFalse(value and value["status"] == "complete")
        msg = message(auth="mx.google.com; dkim=fail")
        msg["Authentication-Results"] = AUTH
        self.assertFalse(parse(msg) and parse(msg)["status"] == "complete")

    def test_original_text_is_not_a_reply(self):
        quoted = [
            ("plain", "On Tue, someone wrote:\n" + BODY),
            ("plain", "----- Forwarded message -----\n" + BODY),
            ("plain", "> " + BODY),
            ("html", "<blockquote>" + escape(BODY) + "</blockquote>"),
            ("html", '<div class="gmail_quote">' + escape(BODY) + "</div>"),
            ("html", "<script>" + BODY + "</script>"),
            ("html", "<div hidden>" + BODY + "</div>"),
        ]
        for subtype, body in quoted:
            self.assertEqual(parse(message(body, subtype=subtype))["status"], "error")
        msg = message("Attached file")
        msg.add_attachment(BODY, subtype="plain", filename="report.txt")
        self.assertEqual(parse(msg)["status"], "error")

    def test_malformed_payload_never_echoed(self):
        invalid = [
            BODY.replace(JOB, "00" * 16),
            BODY.replace("@team", "@other"),
            BODY.replace("instagram", "x"),
            BODY.replace(TASK["end"], "2027-01-01"),
            BODY.replace("views", "likes"),
            BODY.replace('"views": 0', '"views": 1, "views": 0'),
            BODY + "\n" + BODY,
            BODY.replace('"views": 0', '"views": -1'),
            json.dumps({"job_id": JOB, **REPORT, "rows": []}),
            "PRIVATE ERROR",
        ]
        for body in invalid:
            with self.subTest(body=body):
                result = parse(message(body))
                self.assertEqual(result["status"], "error")
                self.assertNotIn("PRIVATE", str(result))
                self.assertNotIn(JOB, str(result))

    def test_blocked_status(self):
        blocked = json.dumps({"job_id": JOB, "status": "blocked"})
        self.assertEqual(parse(message(blocked))["status"], "approval")
        self.assertEqual(
            parse(message(blocked.replace(JOB, "00" * 16)))["status"], "error"
        )

    def test_nested_attachment_or_malformed_html(self):
        msg = EmailMessage(policy=policy.SMTP)
        for k, v in message().items():
            if k not in ("Content-Type", "Content-Transfer-Encoding", "MIME-Version"):
                msg[k] = v
        msg.add_attachment(message())
        self.assertEqual(parse(msg)["status"], "error")
        self.assertEqual(
            parse(message("<![INVALID]>" + BODY, subtype="html"))["status"], "error"
        )
