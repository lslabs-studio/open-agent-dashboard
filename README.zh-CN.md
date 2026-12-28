# <img src="screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md)

**同一份数据，九种读法。** 用日历定位流量下滑的日期，查看两周的差额，再把结果打印成一页周报。下载一个 HTML 文件就能离线试用。想让指标每天自动更新，告诉 Agent 你要跟踪什么，再连接相应账号。

**[下载交互式模板库](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)** · [纯前端包](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip) · [完整本地版](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-v0.6.0.zip) · [版本说明](https://github.com/Wenqing950519/open-agent-dashboard/releases/tag/v0.6.0)

| [![增长概览](screenshots/growth-zh-CN.png)](screenshots/growth-zh-CN.png)<br>**[Growth Pulse](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)** · 增长概览 | [![流量分析](screenshots/analytics-zh-CN.png)](screenshots/analytics-zh-CN.png)<br>**[Traffic Lens](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)** · 流量分析 | [![监控中心](screenshots/signal-zh-CN.png)](screenshots/signal-zh-CN.png)<br>**[Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)** · 监控中心 |
| --- | --- | --- |
| [![协作流程](screenshots/flow-zh-CN.png)](screenshots/flow-zh-CN.png)<br>**[Agent Flow](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)** · 协作流程 | [![数据周报](screenshots/journal-zh-CN.png)](screenshots/journal-zh-CN.png)<br>**[Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)** · 数据周报 | [![每日分布](screenshots/calendar-zh-CN.png)](screenshots/calendar-zh-CN.png)<br>**[Activity Grid](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)** · 每日分布 |
| [![指标排行](screenshots/rank-zh-CN.png)](screenshots/rank-zh-CN.png)<br>**[Rank Board](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)** · 指标排行 | [![涨跌拆解](screenshots/changes-zh-CN.png)](screenshots/changes-zh-CN.png)<br>**[Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)** · 涨跌拆解 | [![全景指标墙](screenshots/wall-zh-CN.png)](screenshots/wall-zh-CN.png)<br>**[Metric Wall](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)** · 全景指标墙 |

点击图片查看完整截图，点击英文名称下载对应的交互式 HTML。首次打开模板库时，右上角选择 **简体中文**。九套模板使用同一份模拟数据。[桌面预览](screenshots/gallery-zh-CN.png) · [手机预览](screenshots/gallery-zh-CN-mobile.png) · [设计来源](docs/TEMPLATES.md)

## 离线试用

**切换模板。** 在浏览器中打开[模板库](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)，选一个模板，点击「用当前数据预览」。手机上先点「预览与排序」。点「下一套」就能保留数据和面板，比较不同布局。按 Esc 返回编辑器。

**搭配和分享。** 共有 **24 套组合、18 种分析面板**。每次可以选一到四套，自由排序、隐藏或设为全宽。「导出布局」生成的 JSON 只包含布局和面板设置，不含指标数值、授权信息或调度规则。其他人可以在自己的看板上点「导入布局」预览。

**查看前端。** 解压[纯前端包](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip)，打开 `index.html`。包内有 HTML、CSS、JavaScript、本地字体、模拟数据和九份 JSON。也可以在源码目录运行 `uv run --frozen preview.py` 重新生成离线文件。[前端指南](docs/FRONTEND.md)

## 交给 Agent 选择

> 每天早上八点比较搜索点击量、Instagram 和 X 的浏览量，环比上周下降 20% 才提醒我。

[示例看板](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Preview.html)中的搜索点击量从 9,263 降至 6,674，**周环比下降 27.95%**。可以打开 [Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html) 查哪一天的差额最大，切到 [Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html) 检查缺失数据，再用 [Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html) 打印周报。Agent Flow 的问答使用本地规则查询。

不指定模板时，系统自动选择。也可以说「每天八点看 IG 浏览量，用 Weekly Brief 版面」。切换模板无需额外授权，查看者的偏好仅保存在当前浏览器。所有者可以修改共享布局。

## 使用自己的数据

Windows 用户先安装 [uv](https://docs.astral.sh/uv/)，再双击 [OpenAgentDashboard.cmd](OpenAgentDashboard.cmd)。首次启动需要联网下载依赖。首页和看板可通过右上角的地球菜单切换四种语言，授权页面使用繁体中文。在看板点击左上角标志或侧栏的「新建看板」即可返回首页。本地解析器支持常见的中文和英文需求。

1. **描述需求。** 写下指标、频率和提醒条件。系统会建议 Agent 分工。
2. **连接账号。** 确认分工，授权所需的数据来源和通知渠道。
3. **关闭网页。** 电脑保持唤醒、本地服务持续运行时，任务按计划执行。提醒可以通过 Telegram 发送，也可以只保存到本地。

想先用真实数据试一下，可以在项目目录运行以下命令。公开 GitHub 仓库无需密钥，历史记录从第一次采集开始。请保管好返回的私人链接。

```sh
uv run --frozen open_agent_dashboard.py automate "Every day at 08:00, track GitHub octocat/Hello-World stars and forks."
```

## 支持的连接方式

| 来源 | 运行方式 | 需要确认的权限 |
| --- | --- | --- |
| Muse、Dots | 本地服务定时发出任务并核对回复 | Gmail、指定收件地址和允许的用途 |
| Grok Bot | 在原应用中发送预填的试运行与调度请求 | 私人 Drive 文件夹或 GitHub 仓库 |
| Search Console、GA4 | 本地服务定时读取指定资源 | Google 只读权限及资源选择 |
| 公开 GitHub | 每天记录快照 | 仓库名称 |

**v0.6.0** 用模拟交付验证了三方协作。真实服务的权限取决于各平台和账号。Gmail 授权包括发信和读取整个邮箱，Grok Bot 的远程任务需要在原应用中停止。[接入说明](docs/PERSONAL-AGENTS.md) · [Google 设置](docs/GOOGLE.md)

## 通过 CLI 或 MCP 使用

使用 `dashboard_propose` 预览分工，`dashboard_automate` 创建任务，`dashboard_read_board` 读取结果。运行 `uv run --frozen open_agent_dashboard.py config` 查看 MCP 配置，将其加入可信任的本地客户端。不要分享私有链接、令牌或数据目录。

[安装与升级](START-HERE.md) · [Agent 使用指南](skills/open-agent-dashboard/SKILL.md) · [自定义来源](docs/AGENTS-AND-DATA.md) · [测试记录](docs/VALIDATION.md)

由 **LS-Labs** 开发。详细技术文档以繁体中文为主。项目暂未指定开源许可证。[字体授权](docs/FONTS.txt) · [分享素材](docs/SHARING.md)
