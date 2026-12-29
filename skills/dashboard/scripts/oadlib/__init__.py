"""OpenAgent Dashboard for Python 3.9+. Only Google service account signing needs cryptography."""

import sys

VERSION = "1.0.1"
REPO = "https://github.com/lslabs-studio/open-agent-dashboard"


class Oops(Exception):
    """Something the agent can explain or fix. The text never contains a key or a response body."""


def say(*lines, error=False):
    """Reserve stdout for results. Scheduled pythonw runs can have neither stream."""
    stream = (sys.stderr or sys.stdout) if error else sys.stdout
    if stream is not None:
        stream.write("\n".join(map(str, lines)) + "\n")
