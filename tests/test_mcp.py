"""Offline integration tests for the optional OpenAgent Dashboard stdio server."""

import asyncio
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SECRET = "unit-test-admin-key"
HAS_MCP = importlib.util.find_spec("mcp") is not None


class FakeBoard(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        data = (
            json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.command == "POST"
            else None
        )
        self.server.seen.append((self.command, self.path, self.headers.get("Authorization"), data))
        if self.path.endswith("/redirect"):
            self.send_response(302)
            self.send_header("Location", "/api/no_redirects")
            self.end_headers()
            return
        if self.path.endswith("/denied"):
            self.send_response(403)
            payload = {"error": SECRET}
        else:
            self.send_response(200)
            payload = {"ok": True, "message": "檢查通過"}
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    do_POST = do_GET


class TestDashboardSkill(unittest.TestCase):
    def test_examples_match_service(self):
        sys.path.insert(0, str(ROOT))
        try:
            from board.spec import plan, source_spec, validate_point
        finally:
            sys.path.pop(0)
        skill = (ROOT / "docs" / "SERVER-AGENT.md").read_text(encoding="utf-8")
        google, github, inbox, example = map(
            json.loads, re.findall(r"```json\n(.*?)\n```", skill, re.DOTALL)
        )
        self.assertEqual(len(plan(google)["sources"]), 2)
        self.assertEqual(source_spec(github)["interval_minutes"], 60)
        example.pop("source_id")
        day, values = validate_point(example, source_spec(inbox)["metrics"], external=True)
        self.assertEqual(day, example["day"])
        self.assertEqual(json.loads(values), example["values"])


class TestCommands(unittest.TestCase):
    board = "a" * 24

    def run_command(self, *args):
        import open_agent_dashboard as dashboard

        link = "http://127.0.0.1:8765/example"
        with (
            patch.object(sys, "argv", ["open_agent_dashboard.py", *args]),
            patch.object(dashboard, "ensure_running"),
            patch.object(dashboard, "api", return_value={"url": link}) as api,
            patch.object(dashboard.webbrowser, "open") as browser,
            patch.object(sys, "stdout", io.StringIO()) as out,
            patch.object(sys, "stderr", io.StringIO()),
        ):
            dashboard.main()
            browser.assert_not_called()
            self.assertIn(link, out.getvalue())
            self.assertEqual(api.call_count, 1)
            return api.call_args.args

    def test_simple_goal_and_management(self):
        goal = "每天看搜尋點擊和 IG"
        for command in ("propose", "automate"):
            self.assertEqual(self.run_command(command, goal), (f"/api/{command}", {"goal": goal}))
        self.assertEqual(self.run_command("automate", goal, "--timezone", "UTC"),
                         ("/api/automate", {"goal": goal, "timezone": "UTC"}))
        for command in ("welcome", "sample"):
            self.assertEqual(self.run_command(command, "--no-browser"), (f"/api/{command}", {}))
        for command in ("setup", "pause", "resume"):
            self.assertEqual(self.run_command(command, self.board),
                             (f"/api/boards/{self.board}/{command}", {}))
        path = f"/api/boards/{self.board}/revise"
        self.assertEqual(self.run_command("revise", self.board, "--add-goal", "再加入 IG 瀏覽量"),
                         (path, {"add_goal":"再加入 IG 瀏覽量"}))
        self.assertEqual(self.run_command("revise", self.board, "--weekday", "0", "--no-notify"),
                         (path, {"weekday": 0, "notify": False}))
        self.assertEqual(self.run_command("revise", self.board, "--weekday", "daily",
                                          "--drop-pct", "none", "--daily-at", "15:30"),
                         (path, {"weekday": None, "drop_pct": None, "daily_at": "15:30"}))
        self.assertEqual(self.run_command("revise", self.board, "--drop-pct", "13.5",
                                          "--notify", "--window-days", "14"),
                         (path, {"drop_pct": 13.5, "notify": True, "window_days": 14}))

    def test_template_options(self):
        self.assertEqual(
            self.run_command("propose", "看 IG", "--view", "journal", "--templates", "social"),
            ("/api/propose", {"goal": "看 IG", "layout": {"view": "journal", "templates": ["social"]}}),
        )
        for verb in ("automate", "propose"):
            self.assertEqual(
                self.run_command(verb, "看 IG", "--templates", "social, activity"),
                (f"/api/{verb}", {"goal": "看 IG", "layout": {"templates": ["social", "activity"]}}),
            )
        self.assertEqual(
            self.run_command("revise", self.board, "--templates", "auto"),
            (f"/api/boards/{self.board}/revise", {"layout": "auto"}),
        )

    def test_reject_ambiguous_or_unsafe_commands(self):
        for args in [
            ("propose",), ("automate", " "), ("pause", "../id"), ("setup",),
            ("automate", "goal", "ignored"), ("resume", self.board, "--notify"),
            ("revise", self.board), ("revise", self.board, "--drop-pct", "nan"),
        ]:
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.run_command(*args)

    def test_windows_piped_output_is_utf8(self):
        raw = subprocess.check_output(
            [sys.executable, str(ROOT / "open_agent_dashboard.py"), "propose", "--help"],
            env={**os.environ, "PYTHONIOENCODING": "cp950"},
        )
        self.assertIn("每天八點".encode(), raw)

    def test_classic_commands(self):
        for cmd in ("demo", "open"):
            self.assertEqual(self.run_command(cmd, "--no-browser"), (f"/api/{cmd}", {}))
        base = f"/api/boards/{self.board}"
        self.assertEqual(self.run_command("read", self.board, "--no-browser"), (base, None))
        self.assertEqual(self.run_command("refresh", self.board), (base + "/refresh", {}))
        self.assertEqual(self.run_command("recipe", self.board), (base + "/recipe", None))
        self.assertEqual(self.run_command("create", str(ROOT / "examples" / "github.json")),
                         ("/api/boards", json.loads((ROOT / "examples" / "github.json").read_text(encoding="utf-8"))))


@unittest.skipUnless(HAS_MCP, "pip install -r requirements-mcp.txt to run these tests")
class TestBridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        Path(self.tmp.name, "admin.token").write_text(SECRET + "\n")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeBoard)
        self.server.seen = []
        thread = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.env = {
            "OPEN_AGENT_DASHBOARD_PORT": str(self.server.server_port),
            "OPEN_AGENT_DASHBOARD_HOME": self.tmp.name,
            "OPEN_AGENT_DASHBOARD_TOKEN": "",
        }

    def test_stdio(self):
        asyncio.run(asyncio.wait_for(self.stdio_roundtrip(), timeout=25))

    async def stdio_roundtrip(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        # Stub only the daemon bootstrap. No real data or server processes are needed.
        bootstrap = (
            "import sys, runpy; from board import lifecycle; "
            "lifecycle.ensure_running=lambda:None; "
            "runpy.run_path(sys.argv[1], run_name='__main__')"
        )
        params = StdioServerParameters(
            command=sys.executable, args=["-c", bootstrap, str(ROOT / "mcp_bridge.py")], env=self.env, cwd=ROOT
        )
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
            info = await client.initialize()
            listing = await client.list_tools()
            names = {tool.name for tool in listing.tools}
            self.assertTrue(all(name.startswith("dashboard_") for name in names), names)
            self.assertEqual(info.serverInfo.name, "open-agent-dashboard")
            self.assertNotIn("relay_", info.instructions or "")
            self.assertNotIn("relay_", listing.model_dump_json())
            skill = (ROOT / "docs" / "SERVER-AGENT.md").read_text(encoding="utf-8")
            self.assertEqual(set(re.findall(r"\bdashboard_\w+", skill)), names)
            payload = {
                "title": "測試",
                "goal": "追蹤",
                "timezone": "Asia/Taipei",
                "sources": [
                    {"provider": "github", "target": "demo/repo", "metrics": ["stars"]},
                    {"provider": "inbox", "metrics": [{"key": "views", "label": "瀏覽"}]},
                ],
            }
            report = {"day": "2026-12-24", "values": {"views": None, "likes": 0}}
            extra = {"provider": "gsc", "metrics": ["clicks"], "daily_at": "08:00"}
            goal = {"goal": "每天追蹤搜尋點擊"}
            settings = {
                "daily_at": "07:00", "weekday": 0, "window_days": 7, "drop_pct": 20,
                "notify": False, "title": "搜尋趨勢", "warnings": ["僅含點擊"],
            }
            plan = {
                **goal, "timezone": "Asia/Taipei",
                "needs": [{"kind": "gsc", "metrics": ["clicks"]}],
            }
            mixed = {**goal, "layout": {"templates": ["pulse", "search"], "wide": ["hero"], "view": "flow"}}
            cases = [
                ("dashboard_automate", mixed, "POST", "/api/automate", mixed),
                ("dashboard_propose", mixed, "POST", "/api/propose", mixed),
                ("dashboard_propose", goal, "POST", "/api/propose", goal),
                ("dashboard_automate", goal, "POST", "/api/automate", goal),
                ("dashboard_propose", plan, "POST", "/api/propose", plan),
                ("dashboard_automate", plan, "POST", "/api/automate", plan),
                ("dashboard_propose", {**plan, "settings": settings}, "POST", "/api/propose", {**plan, **settings}),
                ("dashboard_automate", {**plan, "settings": settings}, "POST", "/api/automate", {**plan, **settings}),
                ("dashboard_catalog", {}, "GET", "/api/catalog", None),
                ("dashboard_list_boards", {}, "GET", "/api/boards", None),
                ("dashboard_read_board", {"board_id": "b_17"}, "GET", "/api/boards/b_17", None),
                ("dashboard_recipe", {"board_id": "b_17"}, "GET", "/api/boards/b_17/recipe", None),
                ("dashboard_create_board", payload, "POST", "/api/boards", payload),
                (
                    "dashboard_add_source",
                    {"board_id": "b_17", "source": extra},
                    "POST",
                    "/api/boards/b_17/sources",
                    {"source": extra},
                ),
                ("dashboard_create_demo", {}, "POST", "/api/demo", {}),
                ("dashboard_refresh", {"board_id": "b_17"}, "POST", "/api/boards/b_17/refresh", {}),
                ("dashboard_connect", {"source_id": "s-09"}, "POST", "/api/sources/s-09/connect", {}),
                (
                    "dashboard_submit_report",
                    {"source_id": "s-09", **report},
                    "POST",
                    "/api/sources/s-09/reports",
                    report,
                ),
            ]
            cases.extend(
                ("dashboard_manage", {"board_id": "b_17", "action": action}, "POST", "/api/boards/b_17/" + action, {})
                for action in ("setup", "pause", "resume")
            )
            revisions = (
                {"layout": "auto"}, {"layout": mixed["layout"]},
                {"notify": False, "weekday": 0}, {"weekday": None, "drop_pct": None},
                {"add_goal": "再加入 X 瀏覽數"},
            )
            cases.extend(
                ("dashboard_manage", {"board_id": "b_17", "action": "revise", "changes": changes},
                 "POST", "/api/boards/b_17/revise", changes)
                for changes in revisions
            )
            self.assertEqual(names, {c[0] for c in cases})
            for name, args, verb, route, expected in cases:
                result = await client.call_tool(name, args)
                self.assertFalse(result.isError, result)
                self.assertNotIn(SECRET, result.model_dump_json())
                self.assertEqual(result.structuredContent["message"], "檢查通過")
                self.assertEqual(self.server.seen[-1], (verb, route, "Bearer " + SECRET, expected))
            for board_id in ("../anything", "redirect", "denied"):
                result = await client.call_tool("dashboard_read_board", {"board_id": board_id})
                self.assertTrue(result.isError)
                self.assertNotIn(SECRET, result.model_dump_json())
            for name, args in [
                ("dashboard_automate", {**goal, "needs": [{"kind": "gsc", "token": "no"}]}),
                ("dashboard_propose", {**goal, "settings": {"daily_at": "12:00"}}),
                ("dashboard_automate", {**plan, "settings": {"token": "no"}}),
                ("dashboard_automate", {**plan, "settings": {"add_goal": "X"}}),
                ("dashboard_manage", {"board_id": "b_17", "action": "revise", "changes": {"add_goal": ""}}),
                ("dashboard_manage", {"board_id": "../x", "action": "setup"}),
                ("dashboard_manage", {"board_id": "b_17", "action": "stop"}),
                ("dashboard_manage", {"board_id": "b_17", "action": "revise", "changes": {"token": "no"}}),
                ("dashboard_manage", {"board_id": "b_17", "action": "revise"}),
                ("dashboard_manage", {"board_id": "b_17", "action": "resume", "changes": {"notify": True}}),
            ]:
                self.assertTrue((await client.call_tool(name, args)).isError)
            self.assertEqual(len(self.server.seen), len(cases) + 2)
            # Older hosts may still have a cached tool name. They must submit
            # the same valid arguments and execute exactly the same handler.
            legacy = await client.call_tool("relay_read_board", {"board_id": "b_17"})
            self.assertFalse(legacy.isError)
            self.assertEqual(legacy.structuredContent["message"], "檢查通過")
            self.assertEqual(self.server.seen[-1][1], "/api/boards/b_17")
            invalid = await client.call_tool("relay_manage", {"board_id": "b_17", "action": "stop"})
            self.assertTrue(invalid.isError)
            self.assertEqual(len(self.server.seen), len(cases) + 3)

    def test_auth_configuration(self):
        sys.path.insert(0, str(ROOT))
        try:
            import mcp_bridge as bridge
        finally:
            sys.path.pop(0)
        with patch.dict(os.environ, self.env):
            os.environ["OPEN_AGENT_DASHBOARD_TOKEN"] = "override"
            bridge.dashboard_catalog()
            self.assertEqual(self.server.seen[-1][2], "Bearer override")
            for port in ("localhost:80", "0", "8765/path", "65536"):
                os.environ["OPEN_AGENT_DASHBOARD_PORT"] = port
                with self.assertRaises(ValueError):
                    bridge.dashboard_catalog()
            self.assertEqual(len(self.server.seen), 1)
        legacy = {k.replace("OPEN_AGENT_DASHBOARD_", "RELAY_"): v for k, v in self.env.items()}
        with patch.dict(os.environ, legacy, clear=True):
            bridge.dashboard_catalog()
            self.assertEqual(self.server.seen[-1][2], "Bearer " + SECRET)
