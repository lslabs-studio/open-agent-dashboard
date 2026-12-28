# Contributing

Issues and pull requests are welcome in any language. 歡迎用任何語言回報問題或送 PR。

## The most useful thing you can add: a source

There are two editions in this repository. Almost everybody uses the first.

| | What it is | Where |
| --- | --- | --- |
| **The skill** | What people get when they give their AI the link. Instructions plus plain Python 3.9 without dependencies. | `skills/dashboard/` |
| The always-on edition | A local server with web setup pages. | `board/`, `launch.py`, [docs/SERVER.md](docs/SERVER.md) |

A new source for the skill is **one JSON file** in `skills/dashboard/sources/`. [How to write one](skills/dashboard/references/new-source.md). Try it, then send it:

```sh
python skills/dashboard/scripts/oad.py learn my-source.json
python skills/dashboard/scripts/oad.py add "Test" my-source name=value --dry-run
python tests/test_skill.py
```

In the pull request, say whether you tried it with a real account, and compare one number with what the service shows. Add the display names to `skills/dashboard/assets/words.json` if you can; leave languages you do not speak to us.

After a change to `assets/page.html` or `oadlib/sheets.py`, run `python docs/try/build.py`. It rebuilds the [try-it page](docs/try), which reads a pasted sheet in the browser. `tests/test_try.py` checks that it gives the same answers as the skill.

Changes to `SKILL.md` need a test with a fresh AI session that gets nothing but the link. Note what it said, how long the first real number took, and where it got stuck.

## Run the always-on edition from source

You need [uv](https://docs.astral.sh/uv/). It installs Python for you.

```sh
git clone https://github.com/lslabs-studio/open-agent-dashboard.git
cd open-agent-dashboard
uv run --frozen preview.py
uv run --frozen python -m unittest discover -s tests -t .
```

`preview.py` builds the offline pages that some tests open. The unit tests never use the network and take about a minute. On Windows, run them from PowerShell. Git Bash can make one test fail with `WinError 87`.

Use a separate data folder and port while developing, so you do not touch your own dashboards:

```sh
export OPEN_AGENT_DASHBOARD_HOME=/tmp/oad OPEN_AGENT_DASHBOARD_PORT=8799
sh start.sh
```

```powershell
$env:OPEN_AGENT_DASHBOARD_HOME = "$env:TEMP\oad"; $env:OPEN_AGENT_DASHBOARD_PORT = "8799"
uv run --frozen open_agent_dashboard.py welcome
```

Browser tests and the first-visit check need Playwright:

```sh
uv run --frozen --with playwright playwright install chromium
uv run --frozen --with playwright python -m unittest tests.dashboard_browser tests.onboarding_browser
uv run --frozen --with playwright python tests/journeys.py
```

## Other good first changes

| You want to | Start here |
| --- | --- |
| Add a source to the always-on edition | `board/public.py` reads it. `board/spec.py` names it (`NAMES`, `BUILTIN`, `PUBLIC`, `SETTLED`). Add a case to `tests/test_public.py`. |
| Understand more ways of asking | The word lists in `board/planner.py`. Add the sentence to `tests/test_planner.py`. |
| Fix or add a language | `board/locales/*.json` for setup pages and messages, `skills/dashboard/assets/studio/locale.js` for dashboards. A new language also goes in `LANGUAGES` in `board/i18n.py`. |
| Add a panel set or layout | `skills/dashboard/assets/studio/templates.json`, then the [frontend guide](docs/FRONTEND.md). |

## Rules that keep people safe

- Never replace a metric with a similar one. If it is not supported, say so and list what is.
- Never show invented or estimated numbers. A missing day stays missing.
- Consent, broad mailbox access and possible costs are stated where the owner decides.
- A view link must never lead to setup. Setup links stay single-use.
- Do not claim that an integration works until someone has tried it with a real account.
- Keep credentials, setup links and personal paths out of issues, tests and screenshots.

Your contribution is shared under the project's [MIT license](LICENSE).

Found a security problem? Open an issue that only says so, without details. A maintainer will arrange a private channel.
