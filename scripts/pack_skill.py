"""Build a portable plugin with exactly the dashboard skill and its runtime assets."""

import argparse
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/dashboard/scripts"))

from oadlib import Oops, recipes
from oadlib.store import SKILL

ROOT = Path(__file__).resolve().parents[1]


def files():
    yield ROOT / "LICENSE"
    yield ROOT / "plugin.json"
    yield ROOT / ".claude-plugin/plugin.json"
    yield SKILL / "SKILL.md"
    for pattern in (
        "scripts/oad.py", "scripts/oadlib/*.py", "sources/*.json", "references/*.md",
        "assets/page.html", "assets/share.html", "assets/skill.js",
        "assets/words.json", "assets/sentences.json",
        "assets/studio/*.html", "assets/studio/*.js", "assets/studio/*.css",
        "assets/studio/templates.json", "assets/studio/FONTS.txt",
    ):
        yield from sorted(SKILL.glob(pattern))


def _payload():
    for path in files():
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Expected a regular source file: {path}")
        content = path.read_bytes()
        if path.parent.name == "sources":
            try:
                recipes.validate(json.loads(content), builtin=path.stem)
            except (Oops, ValueError, TypeError) as exc:
                raise ValueError(f"Expected a source recipe in {path.name}") from exc
        yield path.relative_to(ROOT).as_posix(), content


def pack(target):
    # Validate all local source files before creating a distributable archive.
    payload = list(_payload())
    with ZipFile(target, "x") as kit:
        for name, content in payload:
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            kit.writestr(info, content, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .zip file")
    pack(parser.parse_args().output)
