"""Run from the project root: python -m tests.scheduled_smoke (about 2 minutes).

Uses a temporary Relay home, two independent loopback agents and the real wall
clock. No browser, real account, cloud call, manual refresh or injected clock.
"""

import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from board.lifecycle import ROOT, api, healthy
from tests.test_local_agent import fixture_agent
from tests.test_workflow import days

ZONE = ZoneInfo("Asia/Taipei")


def now():
    return datetime.now(ZONE)


def log(event, **data):
    record = {"time": now().isoformat(timespec="seconds"), "event": event, **data}
    json.dump(record, sys.stdout)
    sys.stdout.write("\n")
    sys.stdout.flush()


async def create_plan(env):
    params = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "mcp_bridge.py")], env=env
    )
    async with stdio_client(params) as pipes, ClientSession(*pipes) as client:
        await client.initialize()
        due = (now() + timedelta(seconds=110)).replace(second=0, microsecond=0)
        goal = f"每天 {due:%H:%M} 追蹤 IG 和 X 的瀏覽量，週比下降 20% 就通知我"
        reply = await client.call_tool("dashboard_automate", {"goal": goal})
        if reply.isError or not reply.structuredContent:
            raise AssertionError("MCP did not return an automated board")
        return due, reply.structuredContent


class ScheduledSmoke(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "notifications"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.env = {"OPEN_AGENT_DASHBOARD_HOME": tmp.name, "OPEN_AGENT_DASHBOARD_PORT": str(self.port), "OPEN_AGENT_DASHBOARD_TOKEN": ""}
        self.enterContext(patch.dict(os.environ, self.env))
        self.addCleanup(self.stop)
        subprocess.run(
            [sys.executable, str(ROOT / "launch.py"), "--background"],
            check=True,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def stop(self):
        if healthy():
            api("/api/stop", {})
            self.wait(lambda: not healthy(), 8, "isolated service did not stop")
            log("stopped")

    def wait(self, condition, seconds, error):
        limit = time.monotonic() + seconds
        while not condition():
            if time.monotonic() >= limit:
                self.fail(error)
            time.sleep(0.25)

    def consent(self, ticket, **form):
        path = urlsplit(ticket).path
        self.assertTrue(path.startswith("/setup/"))
        conn = HTTPConnection("127.0.0.1", self.port, timeout=8)
        try:
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            conn.request(
                "POST" if form else "GET", path, urlencode(form) if form else None, headers
            )
            reply = conn.getresponse()
            body = reply.read()
            self.assertEqual(reply.status, 303 if form else 200)
            if not form:
                self.assertTrue(b"<form" in body)
            return reply.getheader("Location")
        finally:
            conn.close()

    def test_clock(self):
        due, plan = asyncio.run(asyncio.wait_for(create_plan(self.env), timeout=45))
        log("mcp_closed", due=due.isoformat(), pending=plan["automation"]["total"])
        self.assertEqual(plan["automation"]["ready"], 0)
        self.assertEqual(plan["automation"]["total"], 2)
        self.assertEqual(plan["automation"]["daily_at"], due.strftime("%H:%M"))
        self.assertTrue(plan["automation"]["notify"])
        self.assertTrue(healthy())
        current = now()
        ig = self.enterContext(fixture_agent("instagram", days(current), name="Mock IG"))
        x = self.enterContext(fixture_agent("x", days(current), name="Mock X"))
        url = plan["setup_url"]
        for agent in (x, ig):
            self.consent(url)
            url = self.consent(
                url, action="pair", url=agent.creds["url"], token=agent.creds["token"]
            )
        self.consent(url)
        self.consent(url, action="delivery", channel="local")
        board_path = "/api/boards/" + plan["id"]
        self.wait(lambda: api(board_path)["automation"]["ready"] == 2, 30, "initial jobs failed")
        initial = api(board_path)
        self.assertLess(now(), due)
        for role in initial["automation"]["roles"]:
            self.assertEqual(role["cycles"], 0)
            self.assertEqual(datetime.fromisoformat(role["next_run"]), due)
        self.assertEqual([len(a.jobs) for a in (ig, x)], [1, 1])
        self.assertFalse(list(self.folder.glob("*.md")))
        log("paired_and_warm", jobs=[1, 1], cycles=[0, 0], notifications=0)

        # Only change the data available at the two producers. Leave Relay idle
        # until an output appears on disk, including no read calls to the board.
        ig.rows, x.rows = days(due, 75), days(due, 110)
        timeout = max(0, (due - now()).total_seconds()) + 35
        self.wait(lambda: any(self.folder.glob("*.md")), timeout, "scheduled alert did not arrive")
        received = now()
        self.assertGreaterEqual(received, due)
        self.wait(
            lambda: "已存入本機" in api(board_path)["automation"]["delivery"], 5, "no receipt"
        )
        final = api(board_path)
        info = final["automation"]
        self.assertFalse(info["verified"])  # Initial sync is not a scheduled cycle.
        self.assertEqual(info["ready"], 2)
        for role in info["roles"]:
            self.assertEqual(role["cycles"], 1)
            self.assertEqual(datetime.fromisoformat(role["next_run"]), due + timedelta(days=1))
        changes = {item["status"]: item["change_pct"] for item in final["insights"]["checks"]}
        self.assertEqual(changes, {"alert": -25, "ok": 10})
        for agent in (ig, x):
            self.assertEqual(agent.requests.count("/jobs"), 2)
            self.assertEqual(len(agent.jobs), 2)
            self.assertTrue(all(job["kind"] == agent.kind for job in agent.jobs))
            self.assertNotIn(agent.creds["token"], json.dumps(final))
        notices = list(self.folder.glob("*.md"))
        self.assertEqual(len(notices), 1)
        self.assertIn("25", notices[0].read_text(encoding="utf-8"))
        log(
            "scheduled",
            jobs=[2, 2],
            cycles=[1, 1],
            changes=changes,
            notifications=len(notices),
            delay_seconds=round((received - due).total_seconds(), 2),
        )


if __name__ == "__main__":
    unittest.main()
