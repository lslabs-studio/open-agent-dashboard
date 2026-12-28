# If you are an AI agent

**Someone gave you this repository and wants a dashboard.** That is the normal case. Do this:

1. Get the files, unless you already have them:
   `git clone --depth 1 https://github.com/lslabs-studio/open-agent-dashboard ~/.open-agent-dashboard/repo`
   No git? Download and unpack `https://github.com/lslabs-studio/open-agent-dashboard/archive/refs/heads/main.zip` there.
   If the folder exists already, run `git -C ~/.open-agent-dashboard/repo pull --ff-only`.
2. Read `skills/dashboard/SKILL.md` in it and follow it. Nothing else needs to be read or installed.
3. Talk to them in their language, in your own words, starting from what you already know about them. They may not know what a repository, a terminal or an API is. If they clearly do, skip the basics.

You do not need the server, `uv`, `requirements.txt`, `launch.py` or anything in `board/`. Those belong to the separate always-on edition in `docs/SERVER.md`.

To keep the skill for next time, offer once at the end, not at the start: in Claude Code `/plugin marketplace add lslabs-studio/open-agent-dashboard` and `/plugin install open-agent-dashboard@lslabs`, or for Codex and others `npx skills add lslabs-studio/open-agent-dashboard`.

**You are here to change the code.** Read `CONTRIBUTING.md`.
