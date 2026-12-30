# <img src="../screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

**常駐版**是選用的本機伺服器，與[獨立 Skill](../README.zh-TW.md)共用看板版面，設定流程、資料來源和排程各自獨立。這份程式碼是 **0.6.1 未發布候選版**。下方的 main 下載連結與 0.6.0 範例未包含這次更動。

[LS-Labs 工具與開源](https://lslabs.tw/tools/#open-title)

[English](SERVER.md) · **繁體中文** · [简体中文](SERVER.zh-CN.md) · [日本語](SERVER.ja.md)

輸入想追蹤的變化，再確認要連結哪些來源。用示範資料或公開來源開始，不必註冊 OpenAgent 帳號。

![輸入一句話後，看板顯示 28 天的維基百科瀏覽量](../screenshots/first-dashboard-zh-TW.gif)

*實際操作錄影，使用維基百科的公開資料。*

## 開始使用

**Windows**

1. [下載 ZIP](https://github.com/lslabs-studio/open-agent-dashboard/archive/refs/heads/main.zip)，在檔案上按右鍵，選「解壓縮全部」。
2. 確認來源後，打開解壓縮的資料夾，雙擊 **OpenAgentDashboard.cmd**。若 Windows 阻擋執行，請先查核檔案。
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

這些例子用公開 API，支援中文、英文和日文。第一次更新可能受來源狀態或流量限制影響。

| 想知道 | 可以這樣寫 |
| --- | --- |
| 某個話題有多少人在看 | `看維基百科「咖啡」和「茶」的瀏覽量` |
| 套件有沒有成長 | `每週一早上九點比較 react 和 vue 的 npm 下載量` |
| Python 套件的狀況 | `pandas 的 PyPI 下載量` |
| 開源專案的狀況 | `astral-sh/uv 的星數和 fork 數` |

常駐版會向維基百科、npm 和 PyPI 請求最多 60 天的歷史。GitHub 提供目前總數，走勢從首次成功讀取開始累積。

Google Search Console 與 Google Analytics 透過 Google OAuth 連結。Instagram、Facebook、Threads 與 X 要提供匯出的 CSV，或授權能讀取指定帳號的 Agent。

## 使用前先知道

- **本機資料。** 用同一個作業系統帳號執行的程式可能讀到看板和憑證。常駐版新建的金鑰在 Windows 使用 DPAPI，在 macOS 與 Linux 用限本人讀寫的檔案。升級前請看[儲存與備份](../SECURITY.md)。
- **更新條件。** 網頁可以關掉。電腦要保持清醒，常駐程式也要持續執行。中斷期間的資料能否補齊取決於上游。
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

**實驗性整合**需分別授權。Gmail 權限涵蓋以你的名義寄信與讀取整個信箱。外部 Agent（含 Hermes 與 Perplexity）可能消耗付費額度。Telegram 可收到報表。遠端排程也要到原廠停用。離線測試採模擬回覆。[Agent 說明](PERSONAL-AGENTS.md) · [Google 設定](GOOGLE.md) · [驗收紀錄](VALIDATION.md)

## 給開發者

在全新 Python 3.11 以上虛擬環境，從本機專案根目錄執行下列指令。示範看板用模擬資料，會印出私人連結。看完再執行最後一行停止服務。

```sh
python -m pip install .
open-agent-dashboard demo --no-browser
open-agent-dashboard stop
```

```sh
uv run --frozen open_agent_dashboard.py automate "react 的 npm 下載量"
uv run --frozen open_agent_dashboard.py config
```

第一行會建立看板並印出私人連結。第二行會印出 MCP 設定片段，加進你的助理後就能使用 `dashboard_propose`、`dashboard_automate` 和 `dashboard_read_board`。請另外啟動服務，對話關閉後排程才會繼續。

常駐版使用 SQLite。[pyproject.toml](../pyproject.toml) 列出所有依賴，含各平台的 `tzdata` 和 Windows 的 `pywin32`。wheel 內含 Studio 與 MCP 橋接程式，獨立 Skill 腳本另外打包。

[CLI 與指標計算方式](OPERATIONS.md) · [Agent 操作指南](SERVER-AGENT.md) · [測過哪些項目](VALIDATION.md) · [安裝與升級](SERVER-START.md)

## 一起改進

告訴我們[哪一句話它沒聽懂](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)，或[哪裡出了問題](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=bug.yml)。新增公開來源或語言很適合當第一個貢獻。[如何參與](../CONTRIBUTING.md)

由 **LS-Labs** 開發。程式碼採用 [MIT 授權](../LICENSE)，可以自由使用、修改和散布，只需保留授權聲明。內附字型依[各自的授權](FONTS.txt)。[分享圖與貼文](SHARING.md)
