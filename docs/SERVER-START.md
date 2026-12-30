# 常駐版的安裝與設定

> 這頁適用於選用的常駐版。若要讀取試算表並產生獨立 HTML，請從 [Dashboard Skill](../README.zh-TW.md) 開始。

[English](SERVER.md) · [繁體中文](SERVER.zh-TW.md) · [简体中文](SERVER.zh-CN.md) · [日本語](SERVER.ja.md)

以下外部下載是已發布的 0.6.0，未含 0.6.1 候選版更動。想先看看成品，下載[模板庫](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)就能試看九種整頁版面，混搭 24 套分析組合。想直接看追蹤結果，開啟[示範看板](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Preview.html)即可切換 7、14、28 天的走勢，查看哪些數字達到提醒門檻。離線檔都使用模擬資料，無須安裝或連結帳號。

[九套互動版面](TEMPLATES.md)各有一份可獨立開啟的 HTML。想改前端或套用別人分享的 JSON，解壓[純前端包](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip)，開啟 `index.html`，再從「我的組合」選「匯入版面」。手機上先按「預覽與排序」。[查看前端使用說明](FRONTEND.md)

建立自己的看板時，[首頁](../screenshots/templates-welcome.png)會列出九種版面的實拍。直接填需求可以讓系統自動搭配。想換風格，也能在句末加「用 Signal Desk 版面，搭配社群對照和活躍日曆」。[查看組合與儲存方式](TEMPLATES.md)

## 建立第一張看板

1. **啟動程式。** 在 Windows 完整解壓縮後雙擊 [OpenAgentDashboard.cmd](../OpenAgentDashboard.cmd)。第一次使用需要 [uv](https://docs.astral.sh/uv/) 和網路，啟動程式會準備 Python 與相依套件，沒有 uv 時會先詢問再安裝。macOS 與 Linux 請先安裝 uv，再執行 `sh start.sh`。若第一次安裝失敗，啟動程式會改用解壓資料夾存放暫存檔並自動重試一次，請選擇可寫入的資料夾。若已在舊版執行排程，先看下方的升級說明。
2. **寫下要追蹤的變化。** 例如「每天早上八點看 IG、X 和 Threads 的瀏覽量，跟前一週相比少兩成才通知我。」按「建立看板」後，看板會馬上建立。維基百科、npm、PyPI 和公開 GitHub 專案不用登入，會直接開啟看板。
3. **逐一連結資料。** 每個來源一頁，先選手上有哪一種：Google 帳號、AI 助理、CSV 報表檔，或其他 Agent。每個選項都會列出需要準備什麼。還沒準備好就按「稍後再做」，之後從看板的「繼續設定」或首頁的「我的看板」接著做。金鑰只在本機授權頁或原廠網站輸入。
4. **選擇怎麼收提醒。** 只有說了要通知才會出現這一步。「只存到本機」會把提醒寫進資料目錄下的 `notifications` 資料夾，不會跳出系統通知。使用 Telegram 則需要自己的 Bot 權杖與私人對話 ID。

想先用真實資料試跑又不必綁定私人帳號，可輸入「看維基百科「咖啡」和「茶」的瀏覽量」，來源可用時最多可讀取 60 天的歷史。GitHub 只提供目前總數，第一次讀取會留下快照，累積完整的比較期間後才判斷跌幅。

時間以這台電腦的時區為準。要改時間、改名稱或刪除看板，請從看板側欄或首頁「我的看板」打開「看板設定」。刪除會一併移除這張看板的歷史數字，無法復原。

## 讓現有 Agent 分工

跨平台整合仍在實驗階段，僅用模擬訊息驗證。請先確認每個帳號的權限、可能費用和授權方式，再決定要交給哪個 Agent。

> 每天早上八點由 Muse 看 IG 瀏覽量，Grok Bot 看 X 瀏覽量，Dots 看 Threads 瀏覽量，週比下降 20% 才通知我。

[Muse 與 Dots](PERSONAL-AGENTS.md) 由本機排程透過本人 Gmail 寄出任務。Grok Bot 需要你在原廠 App 核對並送出預填的試跑與排程要求。三者都不必預先製作報表，仍需有讀取各平台指標的權限。若要使用 Google 登入，先完成 [Google 設定](GOOGLE.md)。

已有支援[本機交辦規格](AGENTS-AND-DATA.md)的 Agent，在連結資料的步驟展開「其他 Agent 或程式」，選「這台電腦上的 Agent」。配對時可勾選讓它一起處理其他符合條件的來源。

## 關閉網頁後

電腦開機且背景程序運行時，看板會繼續按時更新。休眠或關機期間會暫停。在看板點左上角標誌或側欄的「新增看板」可回到首頁，查看、管理或新增看板。如果畫面顯示連結已使用或過期，再次雙擊 `OpenAgentDashboard.cmd` 即可重新開啟首頁。要追蹤更多平台，在設定的「完成」頁選「再加一個要追蹤的數字」，或對已接入的 Agent 說「這張再加 X 的瀏覽量」。

在專案目錄用 PowerShell 執行 `.\.venv\Scripts\python.exe open_agent_dashboard.py stop` 可停止本機服務。Grok Bot 的遠端排程需另在原廠確認停用。

## 安裝與升級

如果曾設定 Windows 登入自啟，請在舊版目錄執行 `.\.venv\Scripts\python.exe launch.py --disable-login` 停用原項目。升級後可依[進階操作](OPERATIONS.md)啟用新版。若 Windows 登入指令超過 260 字元，請將專案安裝到較短路徑再啟用自動登入後的背景服務。原本的 MCP 宿主也需要改用新路徑，重新載入 `dashboard_*` 工具。

畫面顯示「程式遇到沒有預期的狀況」時，請把資料目錄裡 `service.log` 的最後一行附在 [GitHub 回報](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=bug.yml)。這個檔案只記錄錯誤類型和程式位置，不含網址、帳號或金鑰。

- **已安裝 Python 3.11 以上**，也可在專案目錄依序執行 `python -m venv .venv` 及 `.\.venv\Scripts\python.exe -m pip install .`，完成後雙擊 `OpenAgentDashboard.cmd`。
- **從 v0.2.2、v0.3.0 或 v0.4.0 升級**，請在舊版目錄執行 `.\.venv\Scripts\python.exe open_agent_dashboard.py stop`，備份資料目錄。把新版解壓到新資料夾，再雙擊 `OpenAgentDashboard.cmd`。使用原本的資料目錄即可沿用既有看板和排程。v0.3.0 已選過的區塊會保留。
- **從 v0.2.1 或更早的本機版升級**，請先在舊版目錄執行 `.\.venv\Scripts\python.exe relay.py stop`，備份資料目錄，再啟動新版。不要同時用兩個版本操作同一份資料。
- **資料目錄** 預設為 `~/.open-agent-dashboard`。若新目錄尚未建立且 `~/.lslabs-relay` 已存在，程式會自動沿用舊資料夾。要指定其他位置，請設定 `OPEN_AGENT_DASHBOARD_HOME`。新金鑰預設在 `~/.open-agent-dashboard-keys`，自訂資料目錄則在其中的 `private` 子目錄。初次啟動前可用 `OPEN_AGENT_DASHBOARD_KEY_HOME` 另行指定位置。請連同 `*.ref` 備份資料與對應金鑰，不要公開任何一份。詳見[安全與備份](../SECURITY.md)。

## 接入對話工具

支援本機 stdio MCP 的宿主可在專案目錄執行 `.\.venv\Scripts\python.exe open_agent_dashboard.py config` 取得設定片段。這條指令只輸出設定。將片段合併到選定的宿主，保留既有工具。Windows 請先雙擊 `OpenAgentDashboard.cmd` 或獨立執行 `.\.venv\Scripts\python.exe launch.py --background`，避免宿主關閉時連帶終止排程。

接入後依[工具說明](SERVER-AGENT.md)處理需求，日常查詢使用 `dashboard_read_board`。若只能使用本機終端機，執行 `.\.venv\Scripts\python.exe open_agent_dashboard.py --help` 查看可用指令。純雲端對話無法直接連到本機的 `127.0.0.1`。
