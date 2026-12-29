"""OpenAgent Dashboard for Python 3.9+. Only Google service account signing needs cryptography."""

VERSION = "1.0.1"
REPO = "https://github.com/lslabs-studio/open-agent-dashboard"


class Oops(Exception):
    """Something the agent can explain or fix. The text never contains a key or a response body."""
