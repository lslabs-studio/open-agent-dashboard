"""Gmail desktop OAuth and transport contracts, with no external network calls."""

import base64
import hashlib
import json
import os
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from board import gmail
from board.connectors import ConnectorError
from board.spec import Problem

CALLBACK = "http://127.0.0.1:8765/oauth/gmail"
READ = "https://www.googleapis.com/auth/gmail.readonly"
SEND = "https://www.googleapis.com/auth/gmail.send"
API = "https://gmail.googleapis.com/gmail/v1/users/me/"
ME = "owner@example.com"
AGENT = "my-helper@muse.ai"
JOB = "ca" * 16
THREAD = "thread-1"
PROFILE = {"emailAddress": ME}
SENT = {"id": "sent-1", "threadId": THREAD}
TOKEN = {
    "access_token": "access",
    "refresh_token": "refresh",
    "token_type": "Bearer",
    "expires_in": 3600,
    "scope": READ + " " + SEND + " https://www.googleapis.com/auth/analytics.readonly",
}


def message(uid, sender=AGENT, subject="Re: OpenAgent Dashboard " + JOB, **attrs):
    headers = [{"name": "From", "value": sender}, {"name": "Subject", "value": subject}]
    return {"id": uid, "threadId": THREAD, "payload": {"headers": headers}, **attrs}


def content(uid, body=b"raw message"):
    return {"id": uid, "threadId": THREAD, "raw": base64.urlsafe_b64encode(body).decode().rstrip("=")}


class Gmail(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, GOOGLE_CLIENT_ID="public-id", GOOGLE_CLIENT_SECRET="secret"))
        self.wire = self.enterContext(patch.object(gmail, "_request"))
        self.url, self.session = gmail.start_auth(CALLBACK, "one-time-state")

    def login(self):
        self.wire.side_effect = [TOKEN, PROFILE]
        return gmail.finish_auth(self.session, "one-time-code")

    def test_offline_grant_only_requests_mail_and_binds_profile(self):
        self.assertTrue(gmail.ready())
        q = parse_qs(urlsplit(self.url).query)
        self.assertEqual(set(q["scope"][0].split()), {READ, SEND})
        self.assertEqual(q["access_type"], ["offline"])
        self.assertEqual(q["state"], ["one-time-state"])
        self.assertEqual(q["code_challenge_method"], ["S256"])
        self.assertNotIn("secret", self.url + json.dumps(self.session))
        creds = self.login()
        exchange, profile = self.wire.call_args_list
        self.assertEqual(exchange.args[0], "https://oauth2.googleapis.com/token")
        form = exchange.kwargs["form"]
        self.assertEqual((form["redirect_uri"], form["code"]), (CALLBACK, "one-time-code"))
        digest = hashlib.sha256(form["code_verifier"].encode()).digest()
        self.assertEqual(q["code_challenge"], [base64.urlsafe_b64encode(digest).decode().rstrip("=")])
        self.assertNotIn(form["code_verifier"], self.url + json.dumps(creds))
        self.assertEqual(profile.args[0], API + "profile")
        self.assertEqual(profile.kwargs["token"], "access")
        self.assertEqual(creds["address"], ME)
        self.assertEqual(creds["refresh_token"], "refresh")
        self.assertGreater(creds["expires_at"], time.time())

    def test_config_and_loopback_required(self):
        for bad in ["http://localhost/oauth/gmail", CALLBACK + "?x", CALLBACK + "/../other",
                    "http://127.0.0.1:70000/oauth/gmail", "https://other.test/oauth/gmail"]:
            with self.assertRaises(Problem):
                gmail.start_auth(bad, "state")
        with patch.dict(os.environ, GOOGLE_CLIENT_SECRET=""):
            self.assertFalse(gmail.ready())
            with self.assertRaises(Problem):
                gmail.start_auth(CALLBACK, "state")
        self.wire.assert_not_called()

    def test_partial_authorization_and_invalid_email_rejected(self):
        for override in [{"scope": READ}, {"scope": SEND}, {"scope": None}, {"refresh_token": ""},
                         {"access_token": "unsafe\nvalue"}, {"expires_in": -1}]:
            self.wire.side_effect = [{**TOKEN, **override}]
            with self.assertRaises(Problem):
                gmail.finish_auth(self.session, "code")
        self.wire.side_effect = [TOKEN, {"emailAddress": "Name <private@example.com>"}]
        with self.assertRaises(Problem) as caught:
            gmail.finish_auth(self.session, "code")
        self.assertNotIn("private", str(caught.exception))

    def test_refresh_in_place_and_send_exact_bytes_once(self):
        creds = self.login()
        creds["expires_at"] = 0
        renewed = {**TOKEN, "access_token": "fresh", "refresh_token": "rotated"}
        self.wire.side_effect = [renewed, PROFILE, {**SENT, "snippet": "private"}]
        raw = b"binary\xfb\xff"
        self.assertEqual(gmail.send(creds, raw), SENT)
        refresh, profile, sent = self.wire.call_args_list[-3:]
        self.assertEqual(refresh.kwargs["form"]["refresh_token"], "refresh")
        self.assertEqual(profile.kwargs["token"], "fresh")
        self.assertEqual(creds["refresh_token"], "rotated")
        self.assertEqual(creds["access_token"], "fresh")
        self.assertEqual(sent.args[0], API + "messages/send")
        self.assertEqual(sent.kwargs, {"token": "fresh", "payload": {"raw": base64.urlsafe_b64encode(raw).decode()}})

    def test_wrong_mailbox_or_lost_grant_stops_before_delivery(self):
        creds = self.login()
        creds["expires_at"] = 0
        for answers in [[TOKEN, {"emailAddress": "other@example.org"}], [{**TOKEN, "scope": READ}]]:
            self.wire.side_effect = answers
            with self.assertRaises(Problem):
                gmail.send(creds, b"secret")
            self.assertEqual(creds["expires_at"], 0)
        self.assertFalse(any("payload" in call.kwargs for call in self.wire.call_args_list))

    def test_unconfirmed_send_is_not_retried_or_disclosed(self):
        creds = self.login()
        for reply in [ConnectorError("private-token"), TimeoutError("private"), {"id": "private"}]:
            self.wire.reset_mock()
            self.wire.side_effect = [PROFILE, reply]
            with self.assertRaises(Problem) as caught:
                gmail.send(creds, b"private")
            self.assertNotIn("private", str(caught.exception))
            self.assertEqual(sum("payload" in call.kwargs for call in self.wire.call_args_list), 1)

    def test_only_matching_sender_job_and_thread_fetched(self):
        creds = self.login()
        messages = [
            message("outgoing", ME), message("wrong", "other@example.org"),
            message("wrongthread", threadId="different"),
            message("prefix", subject="Re: Relay " + JOB + "0"),
            message("other", subject="Fwd: Relay " + JOB),
            message("unrelated", subject=JOB), message("spam", labelIds=["SPAM"]),
            message("ambiguous", AGENT + ", other@example.org"), message("../wrong"),
            message("m1", "Muse <" + AGENT + ">"), message("m2", subject="Re: Relay " + JOB),
        ]
        self.wire.side_effect = [PROFILE, {"id": THREAD, "messages": messages},
                                 content("m1", b"first"), content("m2", b"second")]
        self.assertEqual(gmail.replies(creds, AGENT, JOB, THREAD), [b"first", b"second"])
        urls = [x.args[0] for x in self.wire.call_args_list[3:]]
        self.assertEqual([u.split("?")[0] for u in urls], [
            API + "threads/" + THREAD, API + "messages/m1", API + "messages/m2"])
        q = parse_qs(urlsplit(urls[0]).query)
        self.assertEqual(q["format"], ["metadata"])
        self.assertEqual(set(q["metadataHeaders"]), {"From", "Subject"})
        for url in urls[1:]:
            self.assertEqual(parse_qs(urlsplit(url).query)["format"], ["raw"])

    def test_pending_no_mailbox_fallback_and_refresh_retains_prior_token(self):
        creds = self.login()
        creds["expires_at"] = 0
        renewed = {k: v for k, v in TOKEN.items() if k != "refresh_token"}
        self.wire.side_effect = [renewed, PROFILE, {"id": THREAD, "messages": [message("out", ME)]}]
        self.assertEqual(gmail.replies(creds, AGENT, JOB, THREAD), [])
        self.assertEqual(creds["refresh_token"], "refresh")
        self.assertEqual(self.wire.call_count, 5)

    def test_invalid_lookup_cannot_broaden_query(self):
        for recipient, job, thread in [(AGENT, JOB, ""), (AGENT, JOB, "../"), (AGENT, "x", THREAD),
                                       ("p@a.test,b@example.com", JOB, THREAD)]:
            with self.assertRaises(Problem):
                gmail.replies({}, recipient, job, thread)
        self.wire.assert_not_called()

    def test_bad_or_mismatched_raw_is_not_consumed(self):
        creds = self.login()
        for bad in [{"raw": "!@#"}, {"threadId": "different"}, {"id": "other"}]:
            self.wire.side_effect = [
                PROFILE, {"id": THREAD, "messages": [message("m1")]}, {**content("m1"), **bad},
            ]
            with self.assertRaises(Problem):
                gmail.replies(creds, AGENT, JOB, THREAD)
