"""The public name changes without cutting off the owner's saved work."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from board import lifecycle
from board.core import Relay
from board.spec import source_spec
from preview import preview


class IdentityTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(Path, "home", return_value=self.root))

    def test_home_selection_never_moves_existing_data(self):
        new = self.root / ".open-agent-dashboard"
        old = self.root / ".lslabs-relay"
        self.assertEqual(lifecycle.home(), new)
        old.mkdir()
        self.assertEqual(lifecycle.home(), old)
        new.mkdir()
        self.assertEqual(lifecycle.home(), new)
        self.assertTrue(old.is_dir())

    def test_previous_environment_can_be_overridden(self):
        for prefix, suffix, port in (("RELAY", "old", 1551), ("OPEN_AGENT_DASHBOARD", "new", 1552)):
            folder = self.root / suffix
            os.environ.update({
                prefix + "_HOME": str(folder),
                prefix + "_PORT": str(port),
                prefix + "_TOKEN": "fixture-" + suffix,
            })
            self.assertEqual(lifecycle.home(), folder)
            self.assertEqual(lifecycle.port(), port)
            self.assertEqual(Relay(folder).admin, "fixture-" + suffix)

    def test_same_database_and_vault_after_upgrade(self):
        first = Relay(self.root)
        bid = first.demo()["id"]
        encrypted = first.vault().encrypt(b"sample")
        self.assertEqual(first.db_path.name, "dashboard.db")
        first.db_path.rename(self.root / "relay.db")
        current = Relay(self.root)
        self.assertTrue(current.read(bid)["demo"])
        self.assertEqual(current.vault().decrypt(encrypted), b"sample")
        self.assertFalse(first.db_path.exists())

    def test_public_names_and_cli(self):
        self.assertEqual(Relay(self.root).catalog()["version"], "0.6.1")
        for name in ("OpenAgentDashboard.cmd", "open_agent_dashboard.py"):
            self.assertTrue((lifecycle.ROOT / name).is_file())
        cfg = subprocess.check_output(
            [sys.executable, "open_agent_dashboard.py", "config"], cwd=lifecycle.ROOT
        )
        self.assertEqual(list(json.loads(cfg)["mcpServers"]), ["open-agent-dashboard"])

    def test_launch_messages_use_current_name(self):
        page = self.root / "OpenAgentDashboard-Preview.html"
        user_keys = self.root / "real-user-keys"
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(user_keys)
        preview(page)
        self.assertFalse(user_keys.exists())
        self.assertEqual(os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"], str(user_keys))
        for path in (lifecycle.ROOT / "OpenAgentDashboard.cmd", lifecycle.ROOT / "skills/dashboard/assets/studio/index.html", page):
            text = path.read_text(encoding="utf-8")
            self.assertIn("OpenAgent Dashboard", text)
            self.assertNotIn("Relay", text)

    def test_existing_and_new_report_paths(self):
        for folder in ("dashboard", "relay"):
            path = "owner/repo/" + folder + "/social.json"
            source = source_spec({
                "provider": "github_report",
                "target": path,
                "metrics": [{"key": "views", "label": "Views"}],
                "daily_at": "09:00",
            })
            self.assertEqual(source["target"], path)
