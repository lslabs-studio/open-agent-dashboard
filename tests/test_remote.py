"""Provider protocol tests. No provider accounts or outgoing connections."""

import base64
import hashlib
import json
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx

from board import remote
from board.spec import Problem

ROOT = "https://www.perplexity.ai"
MCP = ROOT + "/rest/computer/mcp"
CALLBACK = "http://127.0.0.1:8765/oauth/remote"
THREAD = "123e4567-e89b-12d3-a456-426614174000"
TICKET = {"thread_id": THREAD, "request_id": "opaque.request_1"}
PERMISSION = "asi:query"


def oauth_responses():
    return [
        {"resource": MCP, "authorization_servers": [MCP], "scopes_supported": [PERMISSION]},
        {
            "issuer": MCP,
            "code_challenge_methods_supported": ["S256"],
            "registration_endpoint": MCP + "/register",
            "authorization_endpoint": MCP + "/authorize",
            "token_endpoint": MCP + "/token",
        },
        {"client_id": "public-app", "token_endpoint_auth_method": "none"},
        {"access_token": "access", "refresh_token": "renew", "token_type": "Bearer", "expires_in": 600},
    ]


class RemoteOAuth(unittest.TestCase):
    def test_register_exchange_and_rotate(self):
        responses = oauth_responses()
        responses.append({**responses[-1], "refresh_token": "new-refresh", "access_token": "new-access"})
        with patch("board.remote_auth._request", side_effect=responses) as wire:
            url, session = remote.start_auth("perplexity", CALLBACK, "single-use-state")
            self.assertEqual(wire.call_args_list[0].args[0], ROOT + "/.well-known/oauth-protected-resource/rest/computer/mcp")
            self.assertEqual(wire.call_args_list[1].args[0], ROOT + "/.well-known/oauth-authorization-server/rest/computer/mcp")
            self.assertEqual(wire.call_args_list[2].kwargs["payload"]["redirect_uris"], [CALLBACK])
            q = parse_qs(urlsplit(url).query)
            self.assertEqual(q["scope"], [PERMISSION])
            self.assertEqual(q["resource"], [MCP])
            self.assertEqual(q["state"], ["single-use-state"])
            self.assertEqual(q["code_challenge_method"], ["S256"])
            creds = remote.finish_auth(json.loads(json.dumps(session)), "local-code")
            form = wire.call_args.kwargs["form"]
            self.assertEqual(form["redirect_uri"], CALLBACK)
            self.assertEqual(form["code"], "local-code")
            digest = hashlib.sha256(form["code_verifier"].encode()).digest()
            self.assertEqual(base64.urlsafe_b64encode(digest).decode().rstrip("="), q["code_challenge"][0])
            self.assertNotIn(form["code_verifier"], url)
            self.assertNotIn("code_verifier", creds)
            self.assertEqual(creds["provider"], "perplexity")
            self.assertGreater(creds["expires_at"], time.time())
            creds["expires_at"] = 0
            creds["allow_cost"] = True
            with patch("board.remote._call", return_value=completed()) as call:
                answer = remote.run(creds, "搜尋")
            self.assertEqual(answer["status"], "complete")
            self.assertEqual(call.call_args.args[0], "new-access")
            self.assertEqual(creds["refresh_token"], "new-refresh")
            self.assertEqual(wire.call_args.kwargs["form"]["grant_type"], "refresh_token")
            self.assertNotIn("renew", json.dumps(answer))

    def test_accept_only_pinned_authority_pkce_callback_and_scope(self):
        with patch("board.remote_auth._request") as wire:
            for provider, callback in [
                ("unknown", CALLBACK),
                ("perplexity", "https://other.invalid/oauth"),
                ("perplexity", "http://127.0.0.1@other.invalid/cb"),
            ]:
                with self.assertRaises(Problem):
                    remote.start_auth(provider, callback, "any")
            wire.assert_not_called()
        for part, key, unsafe in [
            (0, "authorization_servers", ["https://other.invalid"]),
            (1, "registration_endpoint", "https://other.invalid/register"),
            (1, "token_endpoint", "https://www.perplexity.ai.other.invalid/token"),
            (1, "authorization_endpoint", "http://www.perplexity.ai/authorize"),
            (1, "code_challenge_methods_supported", ["plain"]),
            (1, "code_challenge_methods_supported", 23),
            (0, "scopes_supported", "readonly:asi:query"),
            (2, "redirect_uris", ["https://other.invalid"]),
            (3, "scope", "different"),
        ]:
            responses = oauth_responses()
            responses[part][key] = unsafe
            with self.subTest(key=key), patch("board.remote_auth._request", side_effect=responses) as wire:
                with self.assertRaises(Problem):
                    _, session = remote.start_auth("perplexity", CALLBACK, "unique")
                    remote.finish_auth(session, "test")
                self.assertTrue(all(c.args[0].startswith(ROOT + "/") for c in wire.call_args_list))


def completed():
    return {**TICKET, "event": "complete", "task_status": "completed", "text": '{"ok":true}'}


class ComputerTests(unittest.TestCase):
    def setUp(self):
        self.creds = {
            "provider": "perplexity",
            "access_token": "offline-token",
            "expires_at": time.time() + 3600,
            "allow_cost": True,
        }

    def test_oauth_alone_does_not_allow_charging_the_account(self):
        self.creds.pop("allow_cost")
        with patch("board.remote._call") as call:
            reply = remote.run(self.creds, "查詢")
            self.assertEqual(reply["status"], "approval")
            self.assertIn("額度", reply["reason"])
            self.creds["allow_cost"] = 1
            self.assertEqual(remote.run(self.creds, "查詢")["status"], "approval")
            call.assert_not_called()

    def test_real_sdk_handshake_and_read_without_resubmission(self):
        calls = []

        def respond(request):
            self.assertEqual(str(request.url), MCP)
            self.assertEqual(request.headers["authorization"], "Bearer offline-token")
            if request.method == "GET":
                return httpx.Response(405)
            body = json.loads(request.content)
            method = body["method"]
            if method == "initialize":
                result = {
                    "protocolVersion": body["params"]["protocolVersion"],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "offline-mock", "version": "1"},
                }
            elif method == "notifications/initialized":
                return httpx.Response(202)
            elif method == "tools/list":
                result = {"tools": [{"name": t, "inputSchema": {"type": "object"}}
                                    for t in ("call_perplexity_computer", "read_thread")]}
            else:
                self.assertEqual(method, "tools/call")
                params = body["params"]
                calls.append((params["name"], params["arguments"]))
                if len(calls) == 1:
                    payload = {**TICKET, "task_status": "working", "event": "timeout", "text": "not ready"}
                    result = {"structuredContent": payload, "content": []}
                else:
                    result = {"content": [{"type": "text", "text": json.dumps(completed())}]}
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": result})

        actual = httpx.AsyncClient

        def mocked(**kwargs):
            return actual(transport=httpx.MockTransport(respond), **kwargs)

        with patch("board.remote.httpx.AsyncClient", side_effect=mocked):
            sent = remote.run(self.creds, "只取每日數字")
            self.assertEqual(sent["status"], "pending", sent)
            self.assertEqual(sent["ticket"], TICKET)
            self.assertFalse(sent["text"])
            reply = remote.run(self.creds, "不得再次提交", sent["ticket"])
            self.assertEqual(reply["status"], "complete", reply)
            self.assertEqual(reply["text"], '{"ok":true}')
        self.assertEqual(len(calls), 2)
        self.assertIn("只取每日數字", calls[0][1]["message"])
        self.assertEqual(calls[0][0], "call_perplexity_computer")
        self.assertEqual(calls[1], ("read_thread", TICKET))

    def test_only_correlated_terminal_reply_can_be_used(self):
        for override, expected in [
            ({"event": "complete", "task_status": "working"}, "pending"),
            ({"event": "timeout", "task_status": "working"}, "pending"),
            ({"event": "auth_required", "task_status": "input_required"}, "approval"),
            ({"event": "confirm_action", "task_status": "input_required"}, "approval"),
            ({"event": "error", "task_status": "failed"}, "error"),
            ({"event": "cancelled", "task_status": "cancelled"}, "error"),
            ({"event": "complete", "task_status": None}, "error"),
            ({"thread_id": "eaf4d103-d557-47cf-b02a-3da2ceec71ff"}, "error"),
            ({"thread_id": "invalid"}, "error"),
            ({"request_id": "other-request"}, "error"),
            ({"request_id": ""}, "error"),
            ({"text": " "}, "error"),
        ]:
            result = {**completed(), "text": "sensitive upstream data", **override}
            with self.subTest(**override), patch("board.remote._call", return_value=result):
                reply = remote.run(self.creds, "查詢", TICKET)
                self.assertEqual(reply["status"], expected)
                self.assertNotIn("sensitive", json.dumps(reply))
                self.assertEqual(reply["ticket"], TICKET)

    def test_lost_http_reply_never_reissues_a_paid_request(self):
        with patch("board.remote._call", side_effect=TimeoutError("offline-token")) as call:
            lost = remote.run(self.creds, "每日資料")
            self.assertEqual(lost["status"], "error")
            self.assertTrue(lost["ticket"])
            self.assertNotIn("offline-token", json.dumps(lost))
            self.assertEqual(remote.run(self.creds, "每日資料", lost["ticket"])["status"], "error")
            call.assert_called_once()
            repeat = remote.run(self.creds, "每日資料", TICKET)
            self.assertEqual(repeat["ticket"], TICKET)
            self.assertEqual(call.call_args.args[1], "read_thread")
            self.assertEqual(call.call_count, 2)

    def test_no_dispatch_with_wrong_identity_or_malformed_receipt(self):
        with patch("board.remote._call") as call:
            invalid = {"provider": "other", "access_token": "sensitive"}
            self.assertEqual(remote.run(invalid, "任務")["status"], "error")
            self.assertEqual(remote.run(self.creds, "任務", {"thread_id": THREAD})["status"], "error")
            self.assertEqual(remote.run(self.creds, "任務", {})["status"], "error")
            call.assert_not_called()
