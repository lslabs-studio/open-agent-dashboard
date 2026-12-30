"""Where things live. Private things in one hidden folder, finished pages in a visible one."""

import json
import os
import re
import tempfile
from pathlib import Path

from . import Oops

SKILL = Path(__file__).resolve().parents[2]


def home():
    return Path(os.environ.get("OAD_HOME") or Path.home() / ".open-agent-dashboard" / "skill")


def pages():
    return Path(os.environ.get("OAD_PAGES") or Path.home() / "Dashboards")


def private(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        folder.chmod(0o700)
    return folder


def write(path, text):
    """Replace in one step, so a page that is open never reloads half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".oad-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(temporary, str(path))
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def load(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except ValueError:
        raise Oops(f"{path} is damaged and cannot be read. Restore it or delete it.") from None


def slug(title):
    text = re.sub(r"[^\w]+", "-", title.strip().lower(), flags=re.UNICODE).strip("-_")[:48]
    if not text:
        raise Oops("Give the dashboard a name with at least one letter or digit.")
    return text


def boards():
    folder = home() / "boards"
    return sorted((load(file) for file in folder.glob("*.json")), key=lambda b: b["created"]) if folder.is_dir() else []


def board(name=None):
    found = boards()
    if not found:
        raise Oops('There is no dashboard yet. Create one with: add "Name" <source> ...')
    if name is None:
        if len(found) > 1:
            raise Oops("Say which dashboard: " + ", ".join(b["title"] for b in found))
        return found[0]
    for known in (lambda b: b["title"], lambda b: slug(b["title"]), lambda b: b["slug"]):
        for item in found:
            if known(item) in (name, slug(name)):
                return item
    raise Oops(f'No dashboard is called "{name}". There is: ' + ", ".join(b["title"] for b in found))


def save_board(item):
    private(home())
    write(home() / "boards" / (item["slug"] + ".json"), json.dumps(item, ensure_ascii=False, indent=2))


def data(item):
    return load(home() / "data" / (item["slug"] + ".json"), {})


def save_data(item, values):
    private(home())
    write(home() / "data" / (item["slug"] + ".json"), json.dumps(values, ensure_ascii=False))


def page(item):
    return pages() / (item["slug"] + ".html")


def auxiliary(slug):
    """Older dashboards may already own an example or sharing page's usual filename."""
    alternate = pages() / (slug + ".view.html")  # A board slug cannot contain a dot.
    if alternate.exists() or (home() / "boards" / (slug + ".json")).exists():
        return alternate
    return pages() / (slug + ".html")


def remove(item):
    for path in (home() / "boards" / (item["slug"] + ".json"), home() / "data" / (item["slug"] + ".json"), page(item), auxiliary(item["slug"] + "-share")):
        if path.exists():
            path.unlink()
