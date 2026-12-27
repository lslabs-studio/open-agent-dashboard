"""Offline Gmail TLS and delivery tests. Both network constructors are always replaced."""

import imaplib
import smtplib
import ssl
from email import policy
from email.message import EmailMessage
from unittest import TestCase
from unittest.mock import patch

from board import agent_mail, gmail_app
from board.spec import Problem

ME = "example.owner@gmail.com"
KEY = "abcdefghijklmnop"
CREDS = {"provider": "gmail_app", "address": ME, "app_password": KEY}
DOT = "agent@team-4.dotmail.com"
JOB = "ef" * 16
MID = "<open-agent-dashboard." + JOB + "@gmail.com>"


def letter(reply=False, *, owner=ME, recipient=DOT, title=None, mid=MID):
    message = EmailMessage(policy=policy.SMTP)
    message["From"] = f"Assistant <{recipient}>" if reply else owner
    message["To"] = owner if reply else recipient
    message["Subject"] = title or ("Re: " if reply else "") + "OpenAgent Dashboard " + JOB
    message["In-Reply-To" if reply else "Message-ID"] = mid
    message.set_content("Private data")
    return message.as_bytes()


def wire(uid, raw):
    prefix = f"1 (UID {uid} BODY[]<0> {{{len(raw)}}}".encode()
    return ("OK", [(prefix, raw), b")"])


class GmailApp(TestCase):
    def setUp(self):
        self.imap = self.enterContext(patch.object(gmail_app.imaplib, "IMAP4_SSL"))
        self.smtp = self.enterContext(patch.object(gmail_app.smtplib, "SMTP_SSL"))
        self.mailbox = self.imap.return_value.__enter__.return_value
        self.mailbox.login.return_value = ("OK", [])
        self.mailbox.select.return_value = ("OK", [b"13"])
        self.sender = self.smtp.return_value.__enter__.return_value
        self.sender.login.return_value = (235, b"ok")
        self.sender.sendmail.return_value = {}

    def test_check_only_verifies_and_never_sends(self):
        self.assertEqual(gmail_app.check(ME.upper(), "abcd efgh ijkl mnop"), CREDS)
        for ctor, endpoint, tls_kw in (
            (self.imap, ("imap.gmail.com", 993), "ssl_context"),
            (self.smtp, ("smtp.gmail.com", 465), "context"),
        ):
            self.assertEqual(ctor.call_args.args, endpoint)
            self.assertGreater(ctor.call_args.kwargs["timeout"], 0)
            tls = ctor.call_args.kwargs[tls_kw]
            self.assertTrue(tls.check_hostname)
            self.assertEqual(tls.verify_mode, ssl.CERT_REQUIRED)
        self.mailbox.login.assert_called_once_with(ME, KEY)
        self.mailbox.select.assert_called_once_with("INBOX", readonly=True)
        self.mailbox.uid.assert_not_called()
        self.sender.login.assert_called_once_with(ME, KEY)
        self.sender.sendmail.assert_not_called()

    def test_bad_credentials_never_go_to_a_server(self):
        for address in [
            None,
            "a@gmail.com.test",
            "a@x.gmail.com",
            "a@other.test",
            "a..b@gmail.com",
            ME + "\n",
            ME + "," + ME,
            "A <" + ME + ">",
            "owner+tag@gmail.com",
        ]:
            with self.subTest(address=address), self.assertRaises(Problem):
                gmail_app.check(address, KEY)
        for secret in [
            None,
            "my-password",
            "1234567890123456",
            KEY.upper(),
            KEY + "\r",
            KEY[:4] + "\t" + KEY[4:],
            "ab cd efgh ijkl mnop",
            "密碼" * 8,
            KEY[:-1],
        ]:
            with self.subTest(secret=secret), self.assertRaises(Problem):
                gmail_app.check(ME, secret)
        self.imap.assert_not_called()
        self.smtp.assert_not_called()

    def test_auth_failure_stops_safely(self):
        self.mailbox.login.side_effect = imaplib.IMAP4.error(KEY)
        with self.assertRaises(Problem) as caught:
            gmail_app.check(ME, KEY)
        self.assertNotIn(KEY, str(caught.exception))
        self.smtp.assert_not_called()
        self.mailbox.login.side_effect = None
        self.sender.login.side_effect = smtplib.SMTPAuthenticationError(535, KEY.encode())
        with self.assertRaises(Problem) as caught:
            gmail_app.check(ME, KEY)
        self.assertNotIn(KEY, str(caught.exception))
        self.sender.sendmail.assert_not_called()

    def test_envelope_contains_a_single_approved_recipient(self):
        for agent in ("agent@muse.ai", "agent@dotmail.com", DOT):
            raw = letter(recipient=agent)
            outcome = gmail_app.send(CREDS, raw)
            self.assertEqual(outcome, {"id": MID, "threadId": MID})
            self.sender.sendmail.assert_called_once_with(ME, [agent], raw)
            self.sender.sendmail.reset_mock()
        self.imap.assert_not_called()

    def test_disallow_other_mailboxes_or_copies(self):
        raw = letter()
        for msg in (
            b"not-a-message",
            letter(owner="stranger@gmail.com"),
            letter(title="not a dashboard job"),
            letter(recipient=DOT + ", agent@muse.ai"),
            letter(recipient="agent@dotmail.com.evil"),
            letter(recipient="agent@deep.team.dotmail.com"),
            letter(mid="<bad@example.org>"),
            *[
                field + b": victim@example.org\r\n" + raw
                for field in [b"From", b"To", b"Cc", b"Bcc", b"Reply-To", b"Resent-To", b"Sender"]
            ],
        ):
            with self.assertRaises(Problem):
                gmail_app.send(CREDS, msg)
        self.smtp.assert_not_called()

    def test_unknown_send_outcome_is_not_retried(self):
        self.sender.sendmail.side_effect = TimeoutError(KEY)
        with self.assertRaises(Problem) as caught:
            gmail_app.send(CREDS, letter())
        self.sender.sendmail.assert_called_once()
        self.assertNotIn(KEY, str(caught.exception))
        self.assertNotIn(ME, str(caught.exception))

    def test_scoped_immutable_query_and_direct_reply_only(self):
        direct = letter(True)
        raw = [
            letter(True, owner="other@gmail.com"),
            letter(True, recipient="else@dotmail.com"),
            letter(True, title="Fwd: OpenAgent Dashboard " + JOB),
            letter(True, mid="<other@gmail.com>"),
            b"Cc: other@example.org\r\n" + direct,
            direct,
        ]
        self.mailbox.uid.side_effect = [("OK", [b"1 2 3 4 5 6"])] + [
            wire(i, data) for i, data in enumerate(raw, start=1)
        ]
        self.assertEqual(gmail_app.replies(CREDS, DOT, JOB, MID), [direct])
        self.mailbox.select.assert_called_once_with("INBOX", readonly=True)
        search, *fetches = [args.args for args in self.mailbox.uid.call_args_list]
        self.assertEqual(search[:2], ("SEARCH", None))
        query = " ".join(search[2:])
        for required in (
            'FROM "' + DOT + '"',
            'TO "' + ME + '"',
            'SUBJECT "OpenAgent Dashboard ' + JOB + '"',
            'HEADER In-Reply-To "' + MID + '"',
            "SMALLER ",
        ):
            self.assertIn(required, query)
        for command, _, payload in fetches:
            self.assertEqual(command, "FETCH")
            self.assertIn("BODY.PEEK[]<0.", payload)
        self.mailbox.store.assert_not_called()
        self.smtp.assert_not_called()

    def test_legacy_receipt_only_queries_legacy_thread(self):
        mid = "<relay." + JOB + "@gmail.com>"
        old = letter(True, title="Re: Relay " + JOB, mid=mid)
        self.mailbox.uid.side_effect = [("OK", [b"1 2"]), wire(1, old), wire(2, letter(True))]
        self.assertEqual(gmail_app.replies(CREDS, DOT, JOB, mid), [old])
        query = " ".join(self.mailbox.uid.call_args_list[0].args[2:])
        self.assertIn('SUBJECT "Relay ' + JOB + '"', query)
        self.assertIn('HEADER In-Reply-To "' + mid + '"', query)
        self.smtp.assert_not_called()

    def test_no_query_broadening_or_unbounded_fetch(self):
        for agent, job, thread in [
            ("mail@other.org", JOB, MID),
            (DOT + '" ALL', JOB, MID),
            (DOT, JOB[:-1], MID),
            (DOT, JOB, "<relay." + "03" * 16 + "@gmail.com>"),
        ]:
            with self.assertRaises(Problem):
                gmail_app.replies(CREDS, agent, job, thread)
        self.imap.assert_not_called()
        self.mailbox.uid.side_effect = [("OK", [b"1 2 3 4 5 6 7 8 9"])] + [
            wire(i, letter(True)) for i in range(2, 10)
        ]
        self.assertEqual(len(gmail_app.replies(CREDS, DOT, JOB, MID)), 8)

    def test_empty_mailbox_and_bad_fetch(self):
        self.mailbox.uid.return_value = ("OK", [b""])
        self.assertEqual(gmail_app.replies(CREDS, DOT, JOB, MID), [])
        for fetch in [
            ("NO", [KEY.encode()]),
            wire(2, letter(True)),
            wire(1, letter(True) + b"x" * (1024 * 1024)),
        ]:
            self.mailbox.uid.side_effect = [("OK", [b"1"]), fetch]
            with self.assertRaises(Problem) as caught:
                gmail_app.replies(CREDS, DOT, JOB, MID)
            self.assertNotIn(KEY, str(caught.exception))

    def test_composed_hermetic_roundtrip_and_uid_after_literal(self):
        task = {
            "id": JOB,
            "kind": "x",
            "target": "",
            "metrics": ["views"],
            "start": "2026-12-01",
            "end": "2026-12-04",
            "timezone": "Asia/Taipei",
        }
        raw = agent_mail.compose("Dots", ME, DOT, task)
        thread = gmail_app.send(CREDS, raw)["threadId"]
        self.sender.sendmail.assert_called_once_with(ME, [DOT], raw)
        reply = letter(True)
        record = ("OK", [(f"3 (BODY[]<0> {{{len(reply)}}}".encode(), reply), b" UID 321)"])
        self.mailbox.uid.side_effect = [("OK", [b"321"]), record]
        self.assertEqual(gmail_app.replies(CREDS, DOT, JOB, thread), [reply])

    def test_mailbox_session_mismatch_and_bad_login(self):
        self.sender.login.return_value = (503, b"already authenticated")
        with self.assertRaises(Problem):
            gmail_app.send(CREDS, letter())
        self.sender.sendmail.assert_not_called()
        self.mailbox.select.return_value = ("NO", [KEY.encode()])
        with self.assertRaises(Problem) as failed:
            gmail_app.replies(CREDS, DOT, JOB, MID)
        self.assertNotIn(KEY, str(failed.exception))
        self.mailbox.uid.assert_not_called()
