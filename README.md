# <img src="screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**One dataset, nine ways to read it.** Zoom in on a traffic dip, follow agent deliveries, or print a weekly brief. Try all nine dashboards in a single offline file. For scheduled updates, describe what to watch and connect the accounts you need.

**[Download the interactive gallery](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)** · [Frontend kit](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip) · [Full local app](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-v0.6.0.zip) · [Release notes](https://github.com/Wenqing950519/open-agent-dashboard/releases/tag/v0.6.0)

| [![Growth](screenshots/growth-en.png)](screenshots/growth-en.png)<br>**[Growth Pulse](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)** · Growth | [![Analytics](screenshots/analytics-en.png)](screenshots/analytics-en.png)<br>**[Traffic Lens](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)** · Analytics | [![Monitor](screenshots/signal-en.png)](screenshots/signal-en.png)<br>**[Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)** · Monitor |
| --- | --- | --- |
| [![Workflow](screenshots/flow-en.png)](screenshots/flow-en.png)<br>**[Agent Flow](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)** · Workflow | [![Briefing](screenshots/journal-en.png)](screenshots/journal-en.png)<br>**[Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)** · Briefing | [![Calendar](screenshots/calendar-en.png)](screenshots/calendar-en.png)<br>**[Activity Grid](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)** · Calendar |
| [![Leaderboard](screenshots/rank-en.png)](screenshots/rank-en.png)<br>**[Rank Board](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)** · Leaderboard | [![Breakdown](screenshots/changes-en.png)](screenshots/changes-en.png)<br>**[Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)** · Breakdown | [![Wallboard](screenshots/wall-en.png)](screenshots/wall-en.png)<br>**[Metric Wall](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)** · Wallboard |

Click a screenshot to enlarge it or a template name to download that dashboard. All nine use the same simulated data. The gallery opens in Traditional Chinese. Choose **English**, **简体中文** or **日本語** at the top. [Compare the layouts](screenshots/views.png) · [Design credits](docs/TEMPLATES.md)

## Try it offline

**Explore.** Download the [gallery HTML](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html) and open it in your browser. Choose a template and click **Try with my data**. Use **Next layout** to compare the same metrics. Press Esc to return. On a phone, open **Preview & sort** first. No sign-in or server required.

**Mix and share.** Combine up to four of the **24 panel sets** built from **18 panels**. Change the order, hide a panel or make it full width. **Export JSON** saves a layout that someone else can try with **Import JSON**. The file contains no metric values, credentials or schedule.

**Explore the source.** Extract the [frontend kit](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip) and open `index.html`. It includes HTML, CSS, JavaScript, local fonts, sample data and nine JSON layouts. To build the offline files from this repository, run `uv run --frozen preview.py`. [Frontend guide](docs/FRONTEND.md) · [Desktop](screenshots/gallery-en.png) · [Mobile](screenshots/gallery-en-mobile.png)

## Let your agents choose

> Every day at 08:00, compare search clicks, Instagram views and X views. Alert me if any drop by 20% week over week.

In the [sample board](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Preview.html), search clicks fell from 9,263 to 6,674 **(−27.95%)**. Open [Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html) to find which dates contributed most. Use [Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html) to check for gaps or [Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html) for a [printable report](screenshots/weekly-print.png). The Q&A panel in Agent Flow uses local rules.

The service picks a layout automatically. To request a specific one, try `Track IG views every day at 8, use Weekly Brief style`. Choosing a layout does not grant account access. A viewer’s layout stays in that browser. The owner can change the shared default. [Layout configuration](docs/TEMPLATES.md) · [Design notes on 40 projects](docs/DESIGN-REFERENCES.md)

## Build your own dashboard

On Windows, install [uv](https://docs.astral.sh/uv/), then double-click **[OpenAgentDashboard.cmd](OpenAgentDashboard.cmd)**. The first launch downloads dependencies. The start page and dashboards offer four languages from the globe menu. Authorization screens use Traditional Chinese. Click the logo or **New dashboard** to return to the start page. The local planner recognizes common requests in English and Chinese.

1. **Describe the result.** Name the metrics, timing and alert threshold. Leave out agent names to get a suggested team.
2. **Connect the accounts.** Review the proposed assignments and grant access to the data and delivery channels. You can reuse a verified connection.
3. **Close the tab.** The local scheduler keeps running while your computer is awake and the service is active. Check the dashboard, ask a connected agent, or receive alerts via Telegram. Local alerts are saved as files.

**For a first run with real data**, try a public repository from the project folder. No API key is required. The command returns private setup and viewing links. GitHub history starts with the first snapshot.

```sh
uv run --frozen open_agent_dashboard.py automate "Every day at 08:00, track GitHub octocat/Hello-World stars and forks."
```

## Bring your own agents

> At 08:00 daily, ask Muse for Instagram views, Grok Bot for X views and Dots for Threads views. Alert me if any drop by 20% week over week.

| Source | Who schedules the work | What you approve |
| --- | --- | --- |
| Muse or Dots | The local service sends a task per role and checks the reply | Your Gmail account, each agent's dedicated address and permitted use |
| Grok Bot | The app receives a prefilled trial and routine request | Send it in Grok Bot and authorize a private Drive folder or GitHub repository |
| Search Console or GA4 | The local service reads each property on schedule | Read-only Google access and the property |
| Public GitHub | The local service records daily snapshots | A repository name |

**Integration status · v0.6.0.** The three personal-agent workflows were tested with simulated deliveries. Live access depends on each agent’s permissions, account eligibility and any required approvals. The Gmail route requests permission to send mail and read the full mailbox. Grok Bot routines must be stopped in the original app. [Integration details](docs/PERSONAL-AGENTS.md) · [Google setup](docs/GOOGLE.md)

## Run it from your own assistant

Use the CLI or a trusted local MCP host. Preview a plan with `dashboard_propose`, create it with `dashboard_automate` and read the results with `dashboard_read_board`. You can change the schedule or pause updates in the same conversation. The local setup page handles credentials.

```sh
uv run --frozen open_agent_dashboard.py config
```

This prints a configuration snippet. Merge it into your chosen host. On Windows, start the service separately with the launcher so it can outlive the chat session. Keep private links, tokens and the data directory out of shared files.

[Setup and upgrades](START-HERE.md) · [Agent guide](skills/open-agent-dashboard/SKILL.md) · [Custom sources](docs/AGENTS-AND-DATA.md) · [CLI and metric definitions](docs/OPERATIONS.md)

Built by **LS-Labs**. Detailed guides are in Traditional Chinese. No project-wide open-source license has been specified. [Bundled font licenses](docs/FONTS.txt) · [Share images and copy](docs/SHARING.md)
