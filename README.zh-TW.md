# <img src="screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**同一份數據，九種讀法。** 從日曆找出流量下滑的日期，切到漲跌拆解核對差額，再把結果印成一頁週報。下載單一 HTML 就能離線體驗。想每天自動更新，只要說出追蹤需求並連結所需帳號。

**[下載互動模板庫](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)** · [純前端包](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip) · [完整本機版](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-v0.6.0.zip) · [版本說明](https://github.com/Wenqing950519/open-agent-dashboard/releases/tag/v0.6.0)

| [![成長總覽](screenshots/dashboard.png)](screenshots/dashboard.png)<br>**[Growth Pulse](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)** · 成長總覽 | [![流量分析](screenshots/analytics.png)](screenshots/analytics.png)<br>**[Traffic Lens](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)** · 流量分析 | [![監控中心](screenshots/signal.png)](screenshots/signal.png)<br>**[Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)** · 監控中心 |
| --- | --- | --- |
| [![協作流程](screenshots/flow.png)](screenshots/flow.png)<br>**[Agent Flow](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)** · 協作流程 | [![數據週報](screenshots/journal.png)](screenshots/journal.png)<br>**[Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)** · 數據週報 | [![每日分布](screenshots/calendar.png)](screenshots/calendar.png)<br>**[Activity Grid](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)** · 每日分布 |
| [![指標排行](screenshots/rank.png)](screenshots/rank.png)<br>**[Rank Board](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)** · 指標排行 | [![漲跌拆解](screenshots/changes.png)](screenshots/changes.png)<br>**[Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)** · 漲跌拆解 | [![全景指標牆](screenshots/wall.png)](screenshots/wall.png)<br>**[Metric Wall](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)** · 全景指標牆 |

點圖片看完整實拍，點英文名稱下載該套互動 HTML。九套都用同一份模擬資料。模板庫右上角可選繁中、簡中、日文或英文。[九套並排比較](screenshots/views.png) · [設計出處](docs/TEMPLATES.md)

## 先試模板，免安裝、免登入

**只開一個檔案。** 用瀏覽器開啟[離線模板庫](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)。選一款設計後，手機先按「預覽與排序」，再按「用目前資料試看」，按「下一套」就能保留同一份數字與分析區塊換版面。按 Esc 回到草稿。

**分享你的搭配。** 從 **24 套分析組合** 任選一到四套，共有 **18 種區塊**。可以排序、隱藏或設為全寬。按「匯出版面」取得 JSON，別人可以在自己的看板「匯入版面」先試用。檔案只存版面與區塊設定，不含帳號、數據或排程。

**直接改前端。** 解壓[純前端包](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip)，用瀏覽器開啟 `index.html`。內含可編輯的 HTML、CSS、JavaScript、本機字型、示範資料和九份 JSON 配置。[前端使用說明](docs/FRONTEND.md) · [桌機模板庫](screenshots/templates.png) · [手機模板庫](screenshots/templates-mobile.png)

## 讓 Agent 自動選版面

> 每天八點比較搜尋點擊、Instagram 與 X 的瀏覽，週比跌兩成才提醒。

[示範看板](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Preview.html)中，搜尋點擊從 9,263 次降到 6,674 次，**週減 27.95%**。從[漲跌拆解](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)找出哪天差距最大，切到[監控中心](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)查缺報，再用[數據週報](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)印出 [A4 報告](screenshots/weekly-print.png)。協作流程的問答欄使用本機規則查值。

省略風格，系統會自動選擇。也可以說「每天八點看 IG 瀏覽量，用 Weekly Brief 版面，搭配流量分析和監控中心」。系統會選數據週報、社群對照和異常追蹤，只需要連結 IG 的資料來源。檢視者的偏好留在瀏覽器，擁有者則能修改共用預設。[版面與區塊代號](docs/TEMPLATES.md) · [40 個公開專案的設計取捨](docs/DESIGN-REFERENCES.md)

## 用自己的資料建立看板

Windows 使用者先安裝 [uv](https://docs.astral.sh/uv/)，再雙擊 **[OpenAgentDashboard.cmd](OpenAgentDashboard.cmd)**。第一次啟動會連網準備執行環境。首頁與看板可從右上角的地球選單切換四種語言，授權頁使用繁體中文。在看板點左上角標誌或側欄的「新增看板」就能回到首頁。可用中英文描述常見追蹤需求。

1. **說出想看的變化。** 寫下指標、時間和提醒條件。沒指定 Agent 時，系統會推薦分工。
2. **確認資料權限。** 按畫面連結需要的帳號和收件方式。已有驗證過的來源可以沿用。
3. **關掉網頁。** 電腦保持喚醒、背景服務持續運行，排程就會繼續。可以在對話中查詢、打開看板，或讓 Telegram 傳送提醒。選「只存到本機」會留下檔案。

**想先用真實資料試跑**，在專案目錄的終端機貼上這一行。讀取公開 GitHub 專案無須金鑰，執行後會取得私人設定與看板連結。歷史數據從第一次讀取開始累積。

```powershell
uv run --frozen open_agent_dashboard.py automate "每天八點看 GitHub octocat/Hello-World 的 Stars 和 Forks"
```

## 讓不同 Agent 在同一張看板合作

> 每天早上八點由 Muse 看 IG 瀏覽量，Grok Bot 看 X 瀏覽量，Dots 看 Threads 瀏覽量，週比下降 20% 才通知我。

| 來源 | 系統如何更新 | 你需要確認的事 |
| --- | --- | --- |
| Muse、Dots | 由本機排程依分工寄出任務，核對對應回信 | 本人 Gmail、各自的專屬地址及帳號使用許可 |
| Grok Bot | 預填試跑、建立排程和交件要求 | 在原廠 App 按送出，授權私人 Drive 資料夾或 GitHub 儲存庫 |
| Search Console、GA4 | 本機定時讀取指定資源 | Google 唯讀權限與資源選擇 |
| 公開 GitHub | 本機記錄每日快照 | 專案名稱 |

**v0.6.0 本機驗證版**已用模擬交件測過三方協作。實際帳號能讀取哪些數字、是否需要逐次核准，取決於各平台。Gmail 授權範圍包含寄信及讀取整個信箱，Grok Bot 的遠端排程需回原廠停用。[三家接入與限制](docs/PERSONAL-AGENTS.md) · [Google 設定](docs/GOOGLE.md)

## 在原本的 AI 助理裡使用

支援 CLI 與本機 MCP。助理先用 `dashboard_propose` 建議分工，以 `dashboard_automate` 建立看板，再用 `dashboard_read_board` 回答問題。之後可以說「改成每週一早上九點」或「先暫停」，帳號密鑰只在授權頁填寫。

```powershell
uv run --frozen open_agent_dashboard.py config
```

這條指令只輸出設定片段，請合併到選定的宿主。Windows 先雙擊啟動檔，讓本機服務在對話關閉後繼續運作。私人連結、權杖和本機資料目錄請勿分享。

[安裝與升級](START-HERE.md) · [Agent 操作指南](skills/open-agent-dashboard/SKILL.md) · [自訂來源](docs/AGENTS-AND-DATA.md) · [CLI 與指標計算方式](docs/OPERATIONS.md)

由 **LS-Labs** 開發。[分享圖與貼文](docs/SHARING.md)

在原始碼目錄執行 `uv run --frozen preview.py` 可重建全部離線檔。專案尚未指定開源授權條款。[內附字型授權](docs/FONTS.txt)
