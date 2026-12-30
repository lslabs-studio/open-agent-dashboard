# Contributing

Issues and pull requests are welcome in any language. 歡迎用任何語言回報問題或送 PR。 Start a branch from `main` and include a regression test for a bug fix.

## Choose the piece you want to change

| Component | Scope | Requirements |
| --- | --- | --- |
| [Dashboard skill](skills/dashboard/SKILL.md) | Spreadsheet parsing, source recipes, comparisons, HTML and optional OS refresh jobs | Python 3.9+. Google service accounts also need [cryptography](skills/dashboard/references/google.md). |
| [Local server](docs/SERVER.md) | Web setup, SQLite history, scheduler, browser consent and an MCP bridge | Python 3.11+ and the root [project dependencies](pyproject.toml) |
| [Studio](skills/dashboard/assets/studio) | Shared layouts and controls | Both editions exercise these assets. See the [frontend guide](docs/FRONTEND.md). |

The editions have different data contracts. A new skill recipe does not automatically add a server connector. Keep the server out of the standalone plugin and preserve either path when changing the shared layouts.

### Add a skill source

Start with the [recipe format](skills/dashboard/references/new-source.md). Use a local test profile, a fixture without personal data and an offline test that checks the numbers. A new source goes in `skills/dashboard/sources/`. Add display names to `skills/dashboard/assets/words.json` in languages you know.

```sh
python skills/dashboard/scripts/oad.py learn my-source.json
python skills/dashboard/scripts/oad.py add "Test" my-source name=value --dry-run
python -m unittest discover -s tests -p "test_skill*.py"
```

Describe what was simulated and whether a real account was used. If authorized to run a live comparison, check the first number against the original source. For changes to `SKILL.md`, try the instructions in a fresh session and record what the assistant actually did. Keep real credentials and account identifiers out of the transcript.

After changing `assets/page.html`, `assets/share.html`, `assets/skill.js`, translations, sheet rules or [the try page](docs/try), run `python docs/try/build.py`. The parity tests compare selected spreadsheet fixtures across Python and JavaScript. They require Node.js.

### Change the optional server

Public sources live in `board/public.py` and `board/spec.py`. Request parsing lives in `board/planner.py`. Keep the source, metric and units exact and show missing data explicitly. For language changes, check `board/locales/*.json`, `board/i18n.py` and the Studio language selector.

Use a new `OPEN_AGENT_DASHBOARD_HOME` and free `OPEN_AGENT_DASHBOARD_PORT` when testing manually. If set, point `OPEN_AGENT_DASHBOARD_KEY_HOME` at a separate test directory. Do not reuse your working dashboards or private account grants.

## Run the checks

From a checkout with [uv](https://docs.astral.sh/uv/) and Node.js 22+ available, run these checks before generating preview files.

```sh
uv sync --locked
uvx ruff@0.17.6 check --ignore-noqa .
uv run --no-sync python -m unittest discover -s tests -t .
uv run --no-sync preview.py
uv build
python scripts/pack_skill.py OpenAgentDashboard-Skill.zip
```

The unit suite generates its own fixtures. It exercises local HTTP, SQLite and MCP and uses simulated upstream responses. The ZIP command requires a new output filename. CI also installs the wheel into an isolated environment and runs `python -I tests/installed_server.py`. See the [workflow](.github/workflows/ci.yml) for OS and version coverage.

### Browser checks

Set `OAD_BROWSER_TESTS=1` in the test shell (`$env:OAD_BROWSER_TESTS = "1"` in PowerShell or `export OAD_BROWSER_TESTS=1` in a POSIX shell). The tests use headless Chromium and isolated profiles.

```sh
uv run --frozen --with playwright==1.66.1 playwright install chromium
uv run --frozen --with playwright==1.66.1 python -m unittest tests.dashboard_browser tests.onboarding_browser tests.test_skill_render_browser
```

[tests/journeys.py](tests/journeys.py) is a separate **opt-in** exercise against public services. It can consume quota and produce screenshots. Private integrations also require the owner's explicit permission. See [validation history](docs/VALIDATION.md) and [security and backups](SECURITY.md).

Contributions are shared under the [MIT license](LICENSE).
