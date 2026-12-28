"""OpenAgent Dashboard, the part an AI agent drives. Standard library only, Python 3.9+."""

VERSION = "1.0.0"
REPO = "https://github.com/lslabs-studio/open-agent-dashboard"


class Oops(Exception):
    """Something the agent can explain or fix. The text never contains a key or a response body."""
