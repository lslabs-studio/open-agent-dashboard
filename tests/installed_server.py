"""Run against an installed wheel with python -I, outside the import path of the tree."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.metadata import distribution
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from board import __version__, httpd, zones


class InstalledServer(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.check_output(
            ["open-agent-dashboard", *args], cwd=self.folder, env=self.env, timeout=45, encoding="utf-8",
        ).strip()

    def stop(self):
        self.invoke("stop")
        for _ in range(30):
            if self.invoke("status") == "Stopped":
                return
            time.sleep(0.1)
        self.fail("Temporary server did not shut down")

    def test_installed_server(self):
        package = distribution("open-agent-dashboard")
        self.assertEqual(package.version, __version__)
        paths = {p.as_posix() for p in package.files}
        self.assertIn("board/keys.py", paths)
        self.assertIn("board/lifecycle.py", paths)
        self.assertTrue(any(dep.lower().startswith("cryptography") for dep in package.requires))
        self.assertTrue(any(dep.lower().startswith("pywin32") for dep in package.requires))
        self.assertIn("board/locales/ja.json", paths)
        self.assertFalse(any(p.startswith(("screenshots/", "tests/", "skills/dashboard/scripts/")) for p in paths))
        self.assertTrue(all((httpd.STATIC / name).is_file() for name in httpd.MIME))
        self.assertTrue(zones.valid("America/New_York"))
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.env = dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=self.folder,
                        OPEN_AGENT_DASHBOARD_PORT=str(port), OPEN_AGENT_DASHBOARD_TOKEN="")
        self.env.pop("OPEN_AGENT_DASHBOARD_KEY_HOME", None)
        config = json.loads(self.invoke("config"))["mcpServers"]["open-agent-dashboard"]
        self.assertTrue(Path(config["command"]).samefile(sys.executable))
        self.assertTrue(Path(config["args"][0]).is_file())
        self.addCleanup(self.stop)
        link = self.invoke("demo", "--no-browser")
        self.assertTrue(link.startswith(f"http://127.0.0.1:{port}/enter/"))
        (board,) = json.loads(self.invoke("list"))["boards"]
        self.assertTrue(board["demo"])
        data = json.loads(self.invoke("read", board["id"]))
        self.assertEqual(len(data["metrics"][0]["points"]), 28)
        with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{port}/static/locale.js", timeout=5) as response:
            self.assertGreater(len(response.read()), 1000)


if __name__ == "__main__":
    unittest.main()
