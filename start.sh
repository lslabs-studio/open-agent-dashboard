#!/bin/sh
# Start OpenAgent Dashboard on macOS or Linux and open the start page.
cd "$(dirname "$0")" || exit 1
if ! command -v uv >/dev/null 2>&1; then
  PATH="$HOME/.local/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "OpenAgent Dashboard needs uv, a free tool that prepares Python for it."
  echo "Install it from https://docs.astral.sh/uv/getting-started/installation/ and run this file again."
  exit 1
fi
exec uv run --frozen open_agent_dashboard.py welcome "$@"
