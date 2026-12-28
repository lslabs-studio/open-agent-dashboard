"""The desktop entry must be optional. Never change the real login settings in tests."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from board import lifecycle


class LauncherTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows health probe")
    def test_disconnected_port_does_not_block_startup(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with (
            patch.dict(os.environ, OPEN_AGENT_DASHBOARD_PORT=str(port)),
            patch.object(socket, "create_connection", side_effect=TimeoutError),
        ):
            self.assertFalse(lifecycle.healthy())

    def test_slow_existing_server_is_not_replaced(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            with (
                patch.dict(os.environ, OPEN_AGENT_DASHBOARD_PORT=str(sock.getsockname()[1])),
                patch.object(lifecycle, "api", side_effect=TimeoutError),
                patch.object(lifecycle.subprocess, "Popen") as spawn,
                self.assertRaisesRegex(RuntimeError, "逾時"),
            ):
                lifecycle.ensure_running()
            spawn.assert_not_called()

    def test_v01_never_reused(self):
        with (
            patch.object(lifecycle, "healthy", return_value=True),
            patch.object(lifecycle, "api", return_value={"providers": {}}),
            patch.object(lifecycle.subprocess, "Popen") as spawn,
            self.assertRaisesRegex(RuntimeError, "版本"),
        ):
            lifecycle.ensure_running()
        spawn.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows console windows")
    def test_background_start_never_opens_a_console_window(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=tmp),
            patch.object(lifecycle, "healthy", side_effect=[False, True]),
            patch.object(lifecycle, "_check_version"),
            patch.object(lifecycle.subprocess, "Popen") as spawn,
        ):
            lifecycle.ensure_running()
        flags = spawn.call_args.kwargs["creationflags"]
        self.assertTrue(flags & subprocess.CREATE_NO_WINDOW)
        # Windows ignores CREATE_NO_WINDOW when the process is also detached.
        self.assertFalse(flags & subprocess.DETACHED_PROCESS)

    def test_a_slow_start_is_waited_for(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=tmp),
            patch.object(lifecycle, "healthy", side_effect=[False, lifecycle.NotAnswering("slow"), True]),
            patch.object(lifecycle, "_check_version") as ready,
            patch.object(lifecycle.subprocess, "Popen") as spawn,
        ):
            spawn.return_value.poll.return_value = None
            lifecycle.ensure_running()
        ready.assert_called_once()

    def test_immediate_start_failure_is_reported(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=tmp),
            patch.object(lifecycle, "healthy", return_value=False),
            patch.object(lifecycle.subprocess, "Popen") as spawn,
            patch.object(lifecycle.time, "sleep") as sleep,
            self.assertRaisesRegex(RuntimeError, "service.log"),
        ):
            spawn.return_value.poll.return_value = 1
            lifecycle.ensure_running()
        self.assertLess(sleep.call_count, 3)

    def test_startup_logs_failure_without_leaking_secret_or_keeping_log_open(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, OPEN_AGENT_DASHBOARD_HOME=tmp):
            with (
                patch.object(lifecycle, "settings", side_effect=ValueError("private-token")),
                self.assertRaises(ValueError),
            ):
                lifecycle.serve()
            log = Path(tmp, "service.log")
            text = log.read_text(encoding="utf-8")
            self.assertIn("ValueError", text)
            self.assertNotIn("private-token", text)
            log.rename(Path(tmp, "checked.log"))

    @unittest.skipUnless(os.name == "nt" and shutil.which("uv"), "Windows installer with uv")
    def test_initial_install_without_a_writable_shared_cache(self):
        # Real uv, offline and dependency free. Replace GUI launch in the temporary copy.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = (lifecycle.ROOT / "OpenAgentDashboard.cmd").read_text(encoding="utf8")
            probe = command.replace('start "" ".venv\\Scripts\\pythonw.exe" "%~dp0launch.py"', "echo launch-ready")
            self.assertNotEqual(command, probe)
            (root / "OpenAgentDashboard.cmd").write_text(probe, encoding="utf8")
            (root / "pyproject.toml").write_text(
                '[project]\nname="local-probe"\nversion="1.0"\nrequires-python=">=3.11"\ndependencies=[]\n',
                encoding="utf8",
            )
            env = dict(os.environ, UV_PYTHON=sys._base_executable, UV_OFFLINE="1", TMP=tmp, TEMP=tmp)
            for key in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "UV_CACHE_DIR", "UV_NO_CACHE"):
                env.pop(key, None)
            subprocess.run(["uv", "lock", "--no-cache"], cwd=root, env=env, check=True,
                           capture_output=True, timeout=30)
            blocked = root / "not-a-directory"
            blocked.touch()
            env.update(UV_CACHE_DIR=str(blocked), TMP=str(blocked), TEMP=str(blocked))
            result = subprocess.run(["cmd.exe", "/d", "/c", "OpenAgentDashboard.cmd"],
                                    cwd=root, env=env, input=b"\n", check=False, capture_output=True,
                                    creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout[-350:])
            self.assertIn(b"launch-ready", result.stdout)
            self.assertTrue((root / ".venv/Scripts/pythonw.exe").is_file())

    def test_start_and_reopen(self):
        import launch

        with (
            patch.object(launch, "ensure_running") as ensure,
            patch.object(launch, "api") as api,
            patch.object(launch.webbrowser, "open") as show,
            patch.dict(os.environ, OPEN_AGENT_DASHBOARD_PORT="3456"),
        ):
            launch.main(["--background"])
            show.assert_not_called()
            api.assert_not_called()
            url = "http://127.0.0.1:3456/welcome/test"
            api.return_value = {"url": url}
            launch.main([])
            api.assert_called_once_with("/api/welcome", {})
            show.assert_called_once_with(url)
            self.assertEqual(ensure.call_count, 2)
            for invalid in ("https://example.com", "http://127.0.0.1:3456/not-welcome"):
                api.return_value = {"url": invalid}
                with self.assertRaises(RuntimeError):
                    launch.main([])
            self.assertEqual(show.call_count, 1)

    @unittest.skipUnless(os.name == "nt", "Windows login only")
    def test_overlong_login_command_never_touches_registry(self):
        import launch

        mock = MagicMock()
        path = Path("C:/", *["long directory"] * 20, "launch.py")
        with (
            patch.dict("sys.modules", winreg=mock),
            patch.object(launch, "__file__", str(path)),
            patch.object(Path, "is_file", return_value=True),
            self.assertRaisesRegex(RuntimeError, "路徑過長"),
        ):
            launch.set_login(True)
        mock.CreateKeyEx.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows login only")
    def test_login_explicit_only_and_reversible(self):
        import launch

        mock = MagicMock()
        mock.QueryValueEx.side_effect = FileNotFoundError
        # A ZIP may be extracted deep in a temporary directory while the
        # interpreter belongs to a different checkout. Model one installation.
        install = Path("C:/Program Files/OpenAgent Dashboard")
        with (
            patch.dict("sys.modules", winreg=mock),
            patch.object(launch, "__file__", str(install / "launch.py")),
            patch.object(launch.sys, "executable", str(install / ".venv/Scripts/python.exe")),
            patch.object(Path, "is_file", return_value=True),
            patch.object(launch, "ensure_running") as ensure,
            patch("sys.stdout"),
        ):
            launch.main(["--enable-login"])
            mock.SetValueEx.assert_called_once()
            cmd = mock.SetValueEx.call_args.args[-1]
            self.assertIn("pythonw.exe", cmd)
            self.assertIn(str(Path(launch.__file__).resolve()), cmd)
            self.assertTrue(cmd.endswith("--background"))
            mock.QueryValueEx.side_effect = None
            mock.QueryValueEx.return_value = (cmd, mock.REG_SZ)
            launch.main(["--enable-login"])
            mock.SetValueEx.assert_called_once()
            launch.main(["--disable-login"])
            mock.DeleteValue.assert_called_once()
            mock.QueryValueEx.return_value = ("another installation", mock.REG_SZ)
            for action in ("--enable-login", "--disable-login"):
                with self.assertRaises(RuntimeError):
                    launch.main([action])
            mock.DeleteValue.assert_called_once()
            mock.SetValueEx.assert_called_once()
            ensure.assert_not_called()
