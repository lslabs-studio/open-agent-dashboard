import asyncio
import importlib.util
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from board.lifecycle import api, ensure_running, healthy

ROOT = Path(__file__).resolve().parents[1]


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            unused = sock.getsockname()[1]
        self.env = {
            "OPEN_AGENT_DASHBOARD_HOME": self.tmp.name,
            "OPEN_AGENT_DASHBOARD_PORT": str(unused),
            "OPEN_AGENT_DASHBOARD_TOKEN": "",
        }
        update = patch.dict(os.environ, self.env)
        update.start()
        self.addCleanup(update.stop)
        self.addCleanup(self.stop)

    def stop(self):
        if healthy():
            api("/api/stop", {})
            for _ in range(60):
                if not healthy():
                    break
                time.sleep(0.05)

    def test_shutdown_aborts_health_check(self):
        with patch("board.lifecycle.api", side_effect=ConnectionAbortedError(10053, "aborted")):
            self.assertFalse(healthy())

    def test_background(self):
        ensure_running()
        self.assertTrue(healthy())
        first = api("/api/demo", {})
        self.stop()
        ensure_running()
        self.assertEqual(api("/api/boards")["boards"][0]["id"], first["id"])

    def test_service_releases_launcher_directory_and_keeps_relative_profile_paths(self):
        folder = Path(self.tmp.name)
        launcher = folder / "launcher"
        launcher.mkdir()
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(folder / "keys")
        env = dict(os.environ, OPEN_AGENT_DASHBOARD_HOME="..",
                   OPEN_AGENT_DASHBOARD_KEY_HOME="../keys")
        subprocess.run(
            [sys.executable, str(ROOT / "open_agent_dashboard.py"), "start"],
            cwd=launcher, env=env, check=True, capture_output=True, timeout=45,
        )
        # A long-lived child must not pin the caller's directory on Windows.
        launcher.rmdir()
        self.assertIn("boards", api("/api/boards"))

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP extra not installed")
    def test_mcp_launch(self):
        if os.name == "nt":
            # The Windows SDK client closes its entire Job Object on exit.
            # A worker started only inside stdio would be terminated with it.
            # Exercise the actual desktop/login entry in a separate process.
            subprocess.run(
                [sys.executable, str(ROOT / "launch.py"), "--background"],
                check=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.assertTrue(healthy())
        asyncio.run(asyncio.wait_for(self.run_mcp(), timeout=30))
        # Child bridge exited. No viewer has ever been opened.
        self.assertTrue(healthy())
        self.assertTrue(api("/api/boards")["boards"][0]["demo"])

    async def run_mcp(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(
            command=sys.executable, args=[str(ROOT / "mcp_bridge.py")], env=self.env
        )
        async with stdio_client(params) as pipes, ClientSession(*pipes) as client:
            await client.initialize()
            d = await client.call_tool("dashboard_create_demo", {})
            self.assertFalse(d.isError, d)
            read = await client.call_tool(
                "dashboard_read_board", {"board_id": d.structuredContent["id"]}
            )
            self.assertEqual(len(read.structuredContent["metrics"][0]["points"]), 28)
