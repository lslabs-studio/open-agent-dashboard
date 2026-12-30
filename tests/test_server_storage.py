"""Always-on edition. These tests use only isolated profiles and synthetic values."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

from board import lifecycle
from board.core import Relay


class ServerStorage(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(root).resolve()
        self.data = self.root / ".open-agent-dashboard"
        self.enterContext(patch.object(Path, "home", return_value=self.root))
        self.enterContext(patch.dict(os.environ, {}, clear=True))

    def test_default_profile_keeps_keys_out_of_the_database_directory(self):
        relay = Relay(self.data)
        encrypted = relay.vault().encrypt(b"test")
        for name in ("vault.key", "admin.token"):
            self.assertFalse((self.data / name).exists())
        self.assertEqual(lifecycle.admin_token(), relay.admin)
        self.assertEqual(Relay(self.data).vault().decrypt(encrypted), b"test")
        self.assertTrue((self.data / "dashboard.db").is_file())

    def test_explicit_key_location_and_restart(self):
        keys = self.root / "keys"
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(keys)
        relay = Relay(self.data)
        encrypted = relay.vault().encrypt(b"test")
        lifecycle.save_google(self.data, "client", "fixture-only")
        self.assertFalse((self.data / "settings.env").exists())
        del os.environ["GOOGLE_CLIENT_ID"], os.environ["GOOGLE_CLIENT_SECRET"]
        lifecycle.settings()
        self.assertEqual(os.environ["GOOGLE_CLIENT_SECRET"], "fixture-only")
        self.assertEqual(Relay(self.data).vault().decrypt(encrypted), b"test")
        self.assertEqual(lifecycle.admin_token(), relay.admin)
        files = {p for p in keys.rglob("*") if p.is_file()}
        self.assertEqual(len(files), 3)
        if os.name == "nt":
            for path in files:
                contents = path.read_bytes()
                self.assertNotIn(relay.admin.encode(), contents)
                self.assertNotIn(b"fixture-only", contents)
                self.assertTrue(contents.startswith(b"dpapi:"))
        else:
            for path in files:
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_two_profiles_do_not_share_keys(self):
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(self.root / "keys")
        first = Relay(self.data)
        other = Relay(self.root / "second")
        self.assertNotEqual(first.admin, other.admin)

    def test_corruption_does_not_rotate_a_key_or_accept_an_empty_token(self):
        Relay(self.data)
        (saved,) = (self.root / ".open-agent-dashboard-keys").iterdir()
        bad = b"dpapi:YmFk" if os.name == "nt" else b""
        saved.write_bytes(bad)
        with self.assertRaises(RuntimeError):
            Relay(self.data)
        self.assertEqual(saved.read_bytes(), bad)

    @unittest.skipIf(os.name == "nt", "POSIX permissions only")
    def test_refuses_reading_keys_from_a_public_directory_or_file(self):
        Relay(self.data)
        (saved,) = (self.root / ".open-agent-dashboard-keys").iterdir()
        for path in (saved, saved.parent):
            with self.subTest(path=path):
                mode = path.stat().st_mode
                path.chmod(mode | 0o004)
                with self.assertRaises(RuntimeError):
                    Relay(self.data)
                path.chmod(mode)

    def test_older_local_files_remain_readable_without_rewriting_them(self):
        self.data.mkdir()
        token = self.data / "admin.token"
        key = self.data / "vault.key"
        token.write_text("old-local-admin", encoding="utf-8")
        key.write_bytes(Fernet.generate_key())
        encrypted = Fernet(key.read_bytes()).encrypt(b"test")
        relay = Relay(self.data)
        self.assertEqual(relay.admin, "old-local-admin")
        self.assertEqual(lifecycle.admin_token(), relay.admin)
        self.assertEqual(relay.vault().decrypt(encrypted), b"test")
        self.assertEqual(token.read_text(encoding="utf-8"), "old-local-admin")

    def test_relocating_a_key_directory_requires_the_old_keys(self):
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(self.root / "keys")
        relay = Relay(self.data)
        relay.vault()
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(self.root / "empty")
        with self.assertRaisesRegex(RuntimeError, "key"):
            Relay(self.data)
        self.assertFalse(any((self.root / "empty").rglob("vault.key")))
        os.environ["OPEN_AGENT_DASHBOARD_KEY_HOME"] = str(self.root / "keys")
        self.assertEqual(Relay(self.data).admin, relay.admin)
