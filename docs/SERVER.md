# <img src="../screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

This page is about the **always-on edition**: a local server with web setup pages. Most people want [the simple version](../README.md): give your AI one link.

[OpenAgent Dashboard on LS-Labs](https://lslabs.tw/en/tools/#open-title)

**English** · [繁體中文](SERVER.zh-TW.md) · [简体中文](SERVER.zh-CN.md) · [日本語](SERVER.ja.md)

**Write one sentence. Get a dashboard that keeps itself up to date.** It runs on your own computer, and you can start without an account or an API key.

![Typing a sentence and getting a dashboard with 28 days of Wikipedia page views](../screenshots/first-dashboard-en.gif)

*A real recording with public Wikipedia data.*

## Start

**Windows**

1. [Download the ZIP](https://github.com/lslabs-studio/open-agent-dashboard/archive/refs/heads/main.zip), then right-click it and choose **Extract All**.
2. Open the extracted folder and double-click **OpenAgentDashboard.cmd**. If Windows shows a warning, choose **More info**, then **Run anyway**.
3. The first start prepares Python for you with [uv](https://docs.astral.sh/uv/). If uv is missing, you are asked before it is installed. Your browser then opens the start page.

**macOS and Linux**

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```sh
git clone https://github.com/lslabs-studio/open-agent-dashboard.git
cd open-agent-dashboard
sh start.sh
```

**Only want a look?** [Download the sample gallery](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html) and open it. It is one HTML file with simulated data and needs no installation.

## What to type

These need no sign-in and show numbers right away. Write in English, Chinese or Japanese.

| You want to know | Try this |
| --- | --- |
| How much interest a topic gets | `Show Wikipedia views for "Coffee" and "Tea"` |
| Whether a package is growing | `Compare react and vue npm downloads every Monday at 9am` |
| How a Python package is doing | `PyPI downloads for pandas` |
| How an open source project is doing | `Stars and forks of astral-sh/uv` |

Wikipedia, npm and PyPI arrive with up to 60 days of history. GitHub only tells the current total, so its trend starts on the day you create the dashboard.

You can connect more later: Google Search Console, Google Analytics, Instagram, Facebook, Threads and X. Each one gets its own setup page that lists what you need before you begin. A CSV export works if you do not want to connect an account.

## Good to know

- **Your data stays with you.** Dashboards, numbers and encrypted keys are stored in a folder on your computer. The app contacts only the sources you ask for. There is no telemetry and no OpenAgent account.
- **Updates need your computer.** You can close the browser. Updates pause while the computer sleeps and catch up after it wakes.
- **Missing stays missing.** The app never fills gaps with estimates. If it cannot track something, it says so and lists what it can.
- **You stay in control.** Pause, rename, reschedule or delete a dashboard from its settings. Nothing is connected without your approval.
- **Sharing.** Dashboard links work only on your computer. To show someone your numbers, export a CSV or print the Weekly Brief as a PDF. To share only the design, export the layout as JSON.

## Nine layouts, one set of numbers

Switch any time without changing your data. Click a picture to download that layout as a sample page.

| [![Growth Pulse](../screenshots/growth-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)<br>**Growth Pulse** · Growth | [![Traffic Lens](../screenshots/analytics-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)<br>**Traffic Lens** · Analytics | [![Signal Desk](../screenshots/signal-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)<br>**Signal Desk** · Monitoring |
| --- | --- | --- |
| [![Agent Flow](../screenshots/flow-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)<br>**Agent Flow** · Workflow | [![Weekly Brief](../screenshots/journal-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)<br>**Weekly Brief** · Printable report | [![Activity Grid](../screenshots/calendar-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)<br>**Activity Grid** · Calendar |
| [![Rank Board](../screenshots/rank-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)<br>**Rank Board** · Ranking | [![Delta Explorer](../screenshots/changes-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)<br>**Delta Explorer** · What changed | [![Metric Wall](../screenshots/wall-en.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)<br>**Metric Wall** · Full screen |

There are also 24 panel sets to mix in. [All layouts and panels](TEMPLATES.md) · [Edit the frontend](FRONTEND.md)

## Bring your own agents

> At 08:00 daily, ask Muse for Instagram views, Grok Bot for X views and Dots for Threads views. Alert me if any drop by 20% week over week.

| Source | How it updates | What you approve |
| --- | --- | --- |
| Wikipedia, npm, PyPI, public GitHub | Read by the local service | Nothing |
| Search Console, Google Analytics | Read by the local service | Read-only Google access and the property |
| Muse, Dots | The local service sends a task and checks the reply | Your Gmail account, including reading the full mailbox |
| Grok Bot | You send a prepared request in the Grok app | A private Drive folder or GitHub repository |
| Your own local agent | A small [HTTP contract](AGENTS-AND-DATA.md) | A pairing key |

The public sources were tested with live data. The Google, Muse, Dots and Grok Bot routes were tested only with simulated replies, and what they can read depends on your account. Grok Bot schedules must also be stopped in the Grok app. [Agent details](PERSONAL-AGENTS.md) · [Google setup](GOOGLE.md)

## For developers

The same engine has a CLI and an MCP server.

```sh
uv run --frozen open_agent_dashboard.py automate "npm downloads for react"
uv run --frozen open_agent_dashboard.py config
```

The first command creates a dashboard and prints its private links. The second prints an MCP snippet for your assistant, which can then use `dashboard_propose`, `dashboard_automate` and `dashboard_read_board`. Start the service separately so it outlives the chat.

Python standard library plus `cryptography`, `httpx`, `mcp` and `tzdata`. No build step, no framework, no database server.

[CLI and metric definitions](OPERATIONS.md) · [Agent guide](SERVER-AGENT.md) · [What was tested](VALIDATION.md) · [Setup and upgrades](SERVER-START.md)

## Help shape it

Tell us [the sentence it did not understand](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml), or [what went wrong](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=bug.yml). Adding a public source or a language is a good first change. [How to contribute](../CONTRIBUTING.md)

Built by **LS-Labs**. The detailed guides are in Traditional Chinese. The code is [MIT licensed](../LICENSE): use, change and share it freely, and keep the notice. The bundled fonts have [their own license](FONTS.txt).
