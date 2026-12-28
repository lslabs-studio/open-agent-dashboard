# <img src="../screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

這一頁說的是**常駐版**，有本機伺服器和網頁設定畫面。多數人適合[簡單的版本](../README.zh-TW.md)：把連結丟給你的 AI 就好。

[LS-Labs 工具與開源](https://lslabs.tw/tools/#open-title)

[English](SERVER.md) · **繁體中文** · [简体中文](SERVER.zh-CN.md) · [日本語](SERVER.ja.md)

**寫一句話，就有一張會自己更新的看板。** 程式在你自己的電腦上執行，不必註冊，也不用 API 金鑰就能開始。

![輸入一句話後，看板顯示 28 天的維基百科瀏覽量](../screenshots/first-dashboard-zh-TW.gif)

*實際操作錄影，使用維基百科的公開資料。*

## 開始使用

**Windows**

1. [下載 ZIP](https://github.com/lslabs-studio/open-agent-dashboard/archive/refs/heads/main.zip)，在檔案上按右鍵，選「解壓縮全部」。
2. 打開解壓縮後的資料夾，雙擊 **OpenAgentDashboard.cmd**。若 Windows 跳出警告，按「其他資訊」再按「仍要執行」。
3. 第一次啟動會用 [uv](https://docs.astral.sh/uv/) 準備 Python。電腦裡沒有 uv 時，會先問你再安裝。完成後瀏覽器會打開首頁。

**macOS 與 Linux**

先安裝 [uv](https://docs.astral.sh/uv/getting-started/installation/)，再執行：

```sh
git clone https://github.com/lslabs-studio/open-agent-dashboard.git
cd open-agent-dashboard
sh start.sh
```

**只想先看看？** [下載示範模板庫](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)後直接打開。只有一個 HTML 檔，內容是模擬資料，不用安裝。

## 可以怎麼寫

下面這些不用登入，馬上就有數字。中文、英文、日文都可以。

| 想知道 | 可以這樣寫 |
| --- | --- |
| 某個話題有多少人在看 | `看維基百科「咖啡」和「茶」的瀏覽量` |
| 套件有沒有成長 | `每週一早上九點比較 react 和 vue 的 npm 下載量` |
| Python 套件的狀況 | `pandas 的 PyPI 下載量` |
| 開源專案的狀況 | `astral-sh/uv 的星數和 fork 數` |

維基百科、npm 和 PyPI 一建立就有最多 60 天的歷史。GitHub 只提供目前總數，走勢從建立看板那天開始累積。

之後可以再連結 Google 搜尋、Google Analytics、Instagram、Facebook、Threads 和 X。每個來源各有一頁設定，會先列出需要準備什麼。不想連結帳號，也可以用匯出的 CSV。

## 使用前先知道

- **資料留在你手上。** 看板、數字和加密後的金鑰都存在電腦裡的一個資料夾。程式只會連到你要求的來源，沒有使用追蹤，也不需要 OpenAgent 帳號。
- **更新需要電腦開著。** 網頁可以關掉。電腦睡眠時會暫停，醒來後會補上。
- **缺就是缺。** 程式不會用估計值補洞。看不到的項目會直接告訴你，並列出可以看的。
- **隨時可以改。** 在看板設定裡可以暫停、改名、改時間或刪除。沒有你同意，不會連結任何帳號。
- **分享。** 看板連結只能在你的電腦上打開。想給別人看數字，請匯出 CSV，或把 Weekly Brief 印成 PDF。只想分享設計，可以把版面匯出成 JSON。

## 同一份數字，九種版面

隨時可以換，不會動到資料。點圖片可以下載該版面的示範頁。

| [![Growth Pulse](../screenshots/dashboard.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)<br>**Growth Pulse** · 成長總覽 | [![Traffic Lens](../screenshots/analytics.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)<br>**Traffic Lens** · 流量分析 | [![Signal Desk](../screenshots/signal.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)<br>**Signal Desk** · 監控中心 |
| --- | --- | --- |
| [![Agent Flow](../screenshots/flow.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)<br>**Agent Flow** · 協作流程 | [![Weekly Brief](../screenshots/journal.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)<br>**Weekly Brief** · 可列印的週報 | [![Activity Grid](../screenshots/calendar.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)<br>**Activity Grid** · 每日分布 |
| [![Rank Board](../screenshots/rank.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)<br>**Rank Board** · 指標排行 | [![Delta Explorer](../screenshots/changes.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)<br>**Delta Explorer** · 漲跌拆解 | [![Metric Wall](../screenshots/wall.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)<br>**Metric Wall** · 全螢幕 |

另外有 24 套分析組合可以搭配。[所有版面與區塊](TEMPLATES.md) · [修改前端](FRONTEND.md)

## 找 Agent 一起做

> 每天早上八點由 Muse 看 IG 瀏覽量，Grok Bot 看 X 瀏覽量，Dots 看 Threads 瀏覽量，週比下降 20% 才通知我。

| 來源 | 如何更新 | 你需要同意 |
| --- | --- | --- |
| 維基百科、npm、PyPI、公開 GitHub | 本機服務直接讀取 | 不需要 |
| Search Console、Google Analytics | 本機服務直接讀取 | Google 唯讀權限與資源 |
| Muse、Dots | 本機服務寄出任務，再核對回信 | 本人 Gmail，包含讀取整個信箱 |
| Grok Bot | 由你在 Grok App 送出準備好的要求 | 私人 Drive 資料夾或 GitHub 儲存庫 |
| 自己的本機 Agent | 簡單的 [HTTP 規格](AGENTS-AND-DATA.md) | 配對金鑰 |

公開來源已用真實資料測過。Google、Muse、Dots 和 Grok Bot 只用模擬回覆測過，實際能讀到什麼取決於你的帳號。Grok Bot 的排程還要到 Grok App 停用。[Agent 接入說明](PERSONAL-AGENTS.md) · [Google 設定](GOOGLE.md)

## 給開發者

同一套核心也提供 CLI 和 MCP 伺服器。

```sh
uv run --frozen open_agent_dashboard.py automate "react 的 npm 下載量"
uv run --frozen open_agent_dashboard.py config
```

第一行會建立看板並印出私人連結。第二行會印出 MCP 設定片段，加進你的助理後就能使用 `dashboard_propose`、`dashboard_automate` 和 `dashboard_read_board`。請另外啟動服務，對話關閉後排程才會繼續。

使用 Python 標準函式庫，加上 `cryptography`、`httpx`、`mcp` 和 `tzdata`。沒有建置步驟、前端框架或資料庫伺服器。

[CLI 與指標計算方式](OPERATIONS.md) · [Agent 操作指南](SERVER-AGENT.md) · [測過哪些項目](VALIDATION.md) · [安裝與升級](SERVER-START.md)

## 一起改進

告訴我們[哪一句話它沒聽懂](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)，或[哪裡出了問題](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=bug.yml)。新增公開來源或語言很適合當第一個貢獻。[如何參與](../CONTRIBUTING.md)

由 **LS-Labs** 開發。程式碼採用 [MIT 授權](../LICENSE)，可以自由使用、修改和散布，只需保留授權聲明。內附字型依[各自的授權](FONTS.txt)。[分享圖與貼文](SHARING.md)
