"""Exercise the files a user receives, in a directory without a source checkout."""

import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import board
from scripts import pack_skill

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/lslabs-studio/open-agent-dashboard"


def run(*args, cwd):
    return subprocess.run(
        [sys.executable, "-I", "-S", *args], cwd=cwd, capture_output=True,
        check=True, encoding="utf-8", timeout=30,
    ).stdout


class Packaging(unittest.TestCase):
    def test_unexpected_json_never_enters_the_plugin(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "skills/dashboard/sources/oauth-client-local.json"
            source.parent.mkdir(parents=True)
            source.write_text('{"client_secret":"mock-only"}', encoding="utf-8")
            target = folder / "plugin.zip"
            with (
                patch.object(pack_skill, "ROOT", folder),
                patch.object(pack_skill, "files", return_value=[source]),
                self.assertRaisesRegex(ValueError, "recipe"),
            ):
                pack_skill.pack(target)
            self.assertFalse(target.exists())

    def test_server_metadata_matches_runtime(self):
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        project = config["project"]
        self.assertEqual(project["version"], board.__version__)
        self.assertEqual(project["urls"]["Repository"], URL)
        self.assertEqual(project["scripts"]["open-agent-dashboard"], "open_agent_dashboard:cli")
        self.assertIn("tzdata", {d.split(">")[0] for d in project["dependencies"]})

    def test_skill_package_works_without_server_or_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            archive = folder / "plugin.zip"
            run(ROOT / "scripts/pack_skill.py", archive, cwd=folder)
            with zipfile.ZipFile(archive) as kit:
                names = kit.namelist()
                self.assertIn("skills/dashboard/SKILL.md", names)
                self.assertIn("skills/dashboard/scripts/oadlib/secrets.py", names)
                self.assertIn("skills/dashboard/references/google.md", names)
                self.assertIn(b"cryptography", kit.read("skills/dashboard/references/google.md"))
                self.assertIn("LICENSE", names)
                self.assertTrue(all(
                    name.startswith("skills/dashboard/")
                    or name in ("LICENSE", "plugin.json", ".claude-plugin/plugin.json")
                    for name in names
                ))
                self.assertFalse(any(n.endswith((".webp", ".woff2", ".pyc", ".key")) for n in names))
                self.assertEqual(sum(n.startswith("skills/dashboard/sources/") for n in names), 25)
                portable = json.loads(kit.read("plugin.json"))
                claude = json.loads(kit.read(".claude-plugin/plugin.json"))
                self.assertEqual(portable["repository"], URL)
                for key in ("name", "version", "repository", "description"):
                    self.assertEqual(portable[key], claude[key])
                kit.extractall(folder)
            script = folder / "skills/dashboard/scripts/oad.py"
            for look in ("today", "growth"):
                output = folder / look
                run(script, "--home-folder", folder / "home", "--pages-folder", output,
                    "example", "--look", look, "--no-open", cwd=folder)
                (page,) = output.glob("*.html")
                self.assertIn("OpenAgent Dashboard", page.read_text(encoding="utf-8"))

    def test_cli_and_manifests_keep_one_skill_version(self):
        plugin = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        code = 'import sys; sys.path.insert(0, sys.argv[1]); import oadlib; print(oadlib.VERSION)'
        version = run("-c", code, ROOT / "skills/dashboard/scripts", cwd=ROOT).strip()
        self.assertEqual(plugin["version"], version)
        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        (entry,) = marketplace["plugins"]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["description"], plugin["description"])
        self.assertTrue(marketplace["description"])
        self.assertEqual(entry["source"], "./")
        for readme in ROOT.glob("README*.md"):
            text = readme.read_text(encoding="utf-8")
            self.assertIn(f"/plugin install {plugin['name']}@{marketplace['name']}", text)
            self.assertIn(version, text)
            self.assertIn(board.__version__, text)
