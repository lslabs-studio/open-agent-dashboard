# OpenAgent Dashboard

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Use the [dashboard skill](skills/dashboard/SKILL.md) with a local AI assistant to turn a spreadsheet or a data source into a standalone HTML dashboard. It reads dates and currencies, compares periods and flags missing data. You can open the saved page offline.

[Try a spreadsheet offline](docs/try/index.html#en) · [Quick start](#quick-start) · [25 source recipes](skills/dashboard/sources) · [Optional local server](docs/SERVER.md)

![An example dashboard with sales and customer trends](screenshots/today-en.png)

## Quick start

**Just have a sheet?** Save [index.html](docs/try/index.html#en) with GitHub’s **Download raw file** button. Open the saved file in a browser and paste a table with dates, column names and numbers. It works without Python, an AI account or an upload. This snapshot has no automatic refresh.

**Use the skill.** Paste this into Claude Code or Codex on a computer where it can run Python 3.9+.

```text
Read https://github.com/lslabs-studio/open-agent-dashboard and use the dashboard skill to compare sales for the latest 7 completed days with the preceding 7. Ask me for my spreadsheet and show both date ranges.
```

**Try sample data.** From the extracted repository run the command below. It prints the path to a dashboard with invented numbers. This example uses only the Python standard library. Use `python3` where needed. This example produces a standalone preview. It does not add a dashboard to `read`.

```sh
python skills/dashboard/scripts/oad.py example shop --lang en --no-open
```

## What can I connect?

| Input | What to check |
| --- | --- |
| CSV, XLSX or a shared Google Sheet | Check ambiguous dates, mixed units and the first total against your sheet. A public link may expose the sheet to others. |
| GitHub stars, package downloads, public videos and other public data | Coverage and history depend on the upstream service. A website check measures availability, not visitors. |
| Stripe, Plausible, Cloudflare and other accounts | Grant the minimum read permissions at the provider. The script cannot verify every permission. For Stripe, add a source per currency, such as `currency=USD`. |
| Google Analytics or Search Console | [Service account setup](skills/dashboard/references/google.md) also requires `cryptography` in the Python environment running the skill. |
| An existing assistant connection or a file export | [Feed daily figures](skills/dashboard/references/other-ways.md). Only the assistant or the source can update those inputs. |

These [recipes](skills/dashboard/sources) describe supported data shapes. Offline tests do not certify 25 live integrations. Check the first reading. Keep overlapping figures such as card payments and total sales separate. The dashboard compares daily metrics. Keep the original rows for transaction-level analysis.

## Local files and account access

The skill writes dashboards to `~/Dashboards` and working data to `~/.open-agent-dashboard/skill` by default. The HTML contains your data. Check any share image before posting it. Values shown to the assistant may enter its conversation history.

The clipboard flow keeps the key out of your message. A program running as you can still access your files and clipboard. Use a trusted host. Windows uses DPAPI. macOS uses Keychain. Linux needs a working Secret Service and `secret-tool`. If protected storage is unavailable the skill refuses to save the key. On non-Windows systems, explicitly setting `OAD_KEYS=file` permits **unencrypted** account-only files.

Refresh is optional and requires permission to schedule a job on a running computer. Use `schedule --off` in the skill to stop it. The four built-in dashboard languages are English, Traditional Chinese, Simplified Chinese and Japanese.

## Install or contribute

**Version in this checkout** · Skill 1.0.1 and server 0.6.1 are unreleased candidates. The marketplace commands below use the public repository. To test this candidate, use the local files.

In Claude Code you can install from the repository marketplace.

```text
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

For a manual installation, copy [skills/dashboard](skills/dashboard) into your assistant’s local skills folder. To package only the portable plugin, run `python scripts/pack_skill.py OpenAgentDashboard-Skill.zip`. The ZIP omits the server, screenshots and gallery binaries.

[The optional server](docs/SERVER.md) has a web wizard, SQLite, an MCP bridge and its own Python 3.11+ dependencies. Installing the root Python project installs that edition. It has separate sources and schedules. Private agent integrations are experimental and have been tested with simulated replies.

[Security and backups](SECURITY.md) · [Contribute a recipe](CONTRIBUTING.md) · [Validation notes](docs/VALIDATION.md) · [MIT](LICENSE) · [Font licenses](docs/FONTS.txt) · [LS-Labs](https://lslabs.tw/en/tools/#open-title)
