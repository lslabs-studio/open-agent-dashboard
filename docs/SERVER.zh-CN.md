# <img src="../screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

这一页说的是**常驻版**，有本机服务器和网页设置界面。多数人适合[简单的版本](../README.zh-CN.md)：把链接丢给你的 AI 就好。

[LS-Labs 工具与开源](https://lslabs.tw/zh-cn/tools/#open-title)

[English](SERVER.md) · [繁體中文](SERVER.zh-TW.md) · **简体中文** · [日本語](SERVER.ja.md)

**写一句话，就有一张会自己更新的看板。** 程序在你自己的电脑上运行，不必注册，也不用 API 密钥就能开始。

![输入一句话后，看板显示 28 天的维基百科浏览量](../screenshots/first-dashboard-zh-CN.gif)

*实际操作录屏，使用维基百科的公开数据。*

## 开始使用

**Windows**

1. [下载 ZIP](https://github.com/lslabs-studio/open-agent-dashboard/archive/refs/heads/main.zip)，在文件上点右键，选择“全部解压缩”。
2. 打开解压后的文件夹，双击 **OpenAgentDashboard.cmd**。如果 Windows 弹出警告，点“更多信息”，再点“仍要运行”。
3. 首次启动会用 [uv](https://docs.astral.sh/uv/) 准备 Python。电脑里没有 uv 时，会先问你再安装。完成后浏览器会打开首页。

**macOS 与 Linux**

先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，再运行：

```sh
git clone https://github.com/lslabs-studio/open-agent-dashboard.git
cd open-agent-dashboard
sh start.sh
```

**只想先看看？** [下载示例模板库](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)后直接打开。只有一个 HTML 文件，内容是模拟数据，不用安装。

## 可以怎么写

下面这些不用登录，马上就有数字。中文、英文、日文都可以。

| 想知道 | 可以这样写 |
| --- | --- |
| 某个话题有多少人在看 | `看维基百科「咖啡」和「茶」的浏览量` |
| 软件包有没有增长 | `每周一早上九点比较 react 和 vue 的 npm 下载量` |
| Python 软件包的情况 | `pandas 的 PyPI 下载量` |
| 开源项目的情况 | `astral-sh/uv 的星数和 fork 数` |

维基百科、npm 和 PyPI 一创建就有最多 60 天的历史。GitHub 只提供当前总数，走势从创建看板那天开始积累。

之后可以再连接 Google 搜索、Google Analytics、Instagram、Facebook、Threads 和 X。每个来源各有一页设置，会先列出需要准备什么。不想连接账号，也可以用导出的 CSV。

## 使用前先了解

- **数据留在你手上。** 看板、数字和加密后的密钥都存放在电脑里的一个文件夹。程序只会连接你要求的来源，没有使用跟踪，也不需要 OpenAgent 账号。
- **更新需要电脑开着。** 网页可以关掉。电脑睡眠时会暂停，唤醒后会补上。
- **缺就是缺。** 程序不会用估计值补洞。看不到的项目会直接告诉你，并列出可以看的。
- **随时可以改。** 在看板设置里可以暂停、改名、改时间或删除。没有你同意，不会连接任何账号。
- **分享。** 看板链接只能在你的电脑上打开。想给别人看数字，请导出 CSV，或把 Weekly Brief 打印成 PDF。只想分享设计，可以把版面导出成 JSON。

## 同一份数字，九种版面

随时可以换，不会影响数据。点图片可以下载该版面的示例页。

| [![Growth Pulse](../screenshots/growth-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)<br>**Growth Pulse** · 成长总览 | [![Traffic Lens](../screenshots/analytics-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)<br>**Traffic Lens** · 流量分析 | [![Signal Desk](../screenshots/signal-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)<br>**Signal Desk** · 监控中心 |
| --- | --- | --- |
| [![Agent Flow](../screenshots/flow-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)<br>**Agent Flow** · 协作流程 | [![Weekly Brief](../screenshots/journal-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)<br>**Weekly Brief** · 可打印的周报 | [![Activity Grid](../screenshots/calendar-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)<br>**Activity Grid** · 每日分布 |
| [![Rank Board](../screenshots/rank-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)<br>**Rank Board** · 指标排行 | [![Delta Explorer](../screenshots/changes-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)<br>**Delta Explorer** · 涨跌拆解 | [![Metric Wall](../screenshots/wall-zh-CN.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)<br>**Metric Wall** · 全屏 |

另外有 24 套分析组合可以搭配。[所有版面与面板](TEMPLATES.md) · [修改前端](FRONTEND.md)

## 找 Agent 一起做

> 每天早上八点由 Muse 看 IG 浏览量，Grok Bot 看 X 浏览量，Dots 看 Threads 浏览量，周比下降 20% 才通知我。

| 来源 | 如何更新 | 你需要同意 |
| --- | --- | --- |
| 维基百科、npm、PyPI、公开 GitHub | 本机服务直接读取 | 不需要 |
| Search Console、Google Analytics | 本机服务直接读取 | Google 只读权限与资源 |
| Muse、Dots | 本机服务寄出任务，再核对回信 | 本人 Gmail，包含读取整个邮箱 |
| Grok Bot | 由你在 Grok App 发送准备好的请求 | 私人 Drive 文件夹或 GitHub 仓库 |
| 自己的本机 Agent | 简单的 [HTTP 规格](AGENTS-AND-DATA.md) | 配对密钥 |

公开来源已用真实数据测过。Google、Muse、Dots 和 Grok Bot 只用模拟回复测过，实际能读到什么取决于你的账号。Grok Bot 的计划还要到 Grok App 停用。[Agent 接入说明](PERSONAL-AGENTS.md) · [Google 设置](GOOGLE.md)

## 给开发者

同一套核心也提供 CLI 和 MCP 服务器。

```sh
uv run --frozen open_agent_dashboard.py automate "react 的 npm 下载量"
uv run --frozen open_agent_dashboard.py config
```

第一行会创建看板并输出私人链接。第二行会输出 MCP 配置片段，加进你的助手后就能使用 `dashboard_propose`、`dashboard_automate` 和 `dashboard_read_board`。请另外启动服务，对话关闭后计划才会继续。

使用 Python 标准库，加上 `cryptography`、`httpx`、`mcp` 和 `tzdata`。没有构建步骤、前端框架或数据库服务器。

[CLI 与指标计算方式](OPERATIONS.md) · [Agent 操作指南](SERVER-AGENT.md) · [测过哪些项目](VALIDATION.md) · [安装与升级](SERVER-START.md)

## 一起改进

告诉我们[哪一句话它没听懂](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)，或[哪里出了问题](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=bug.yml)。新增公开来源或语言很适合当第一个贡献。[如何参与](../CONTRIBUTING.md)

由 **LS-Labs** 开发。详细文档以繁体中文为主。代码采用 [MIT 许可证](../LICENSE)，可以自由使用、修改和分发，只需保留许可声明。内附字体遵循[各自的许可](FONTS.txt)。
