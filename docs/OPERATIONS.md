# 看板判讀與進階操作

## 看板怎麼判讀

上方先顯示達到門檻的項目和建議檢查方向。點指標卡看 7、14、28 天走勢、每日明細、比較起訖與資料缺口。右側可展開每項分工、最後收件和下次更新。對話端讀取相同的 `insights` 與 `automation`。畫面上的天數只影響顯示，不更改通知規則。

點擊、曝光、瀏覽量等採合計。活躍使用者、觸及採日均，跨日不重複人數不能從日資料相加得到。CTR 用總點擊除以總曝光，排名按曝光加權，粉絲與 GitHub 計數取期末快照。零基期、缺日與 null 均不產生百分比跌幅提醒。搜尋按美國太平洋日期預留三天，維基百科、npm 和 PyPI 按 UTC 預留兩天，GitHub 按 UTC，其他來源按看板時區取前一天，請確認來源資料的日界一致。同一張看板有多個來源使用相同指標時，畫面會在指標前加上來源名稱。

首次成功收件後可查看已建立的排程。每個自動角色都需有兩個連續到期時段的有效資料，要求通知時還要有目前收件方式的成功紀錄，`automation.verified` 才會為真。若一直未觸發門檻，無法宣稱通知已送達。本機通知是 Markdown 檔，Telegram 狀態表示其 API 已接收，無法證明本人已閱讀。

## 從對話或終端機操作

雙擊 [OpenAgentDashboard.cmd](../OpenAgentDashboard.cmd) 可建立看板。如果偏好只用對話，先按[安裝說明](SERVER-START.md)接入選定的宿主。以下 PowerShell 指令從專案目錄執行，供 Agent 或管理者使用。macOS 與 Linux 把 `.\.venv\Scripts\python.exe` 換成 `uv run --frozen`。將 BOARD_ID 替換成實際看板 ID。

```powershell
.\.venv\Scripts\python.exe launch.py --background
.\.venv\Scripts\python.exe open_agent_dashboard.py propose "每天八點比較搜尋點擊、IG 和 X 的瀏覽，週比跌兩成才提醒"
.\.venv\Scripts\python.exe open_agent_dashboard.py automate "每天八點比較搜尋點擊、IG 和 X 的瀏覽，週比跌兩成才提醒"
.\.venv\Scripts\python.exe open_agent_dashboard.py list
.\.venv\Scripts\python.exe open_agent_dashboard.py read BOARD_ID
.\.venv\Scripts\python.exe open_agent_dashboard.py setup BOARD_ID
.\.venv\Scripts\python.exe open_agent_dashboard.py revise BOARD_ID --add-goal "再追蹤 GA4 活躍使用者"
.\.venv\Scripts\python.exe open_agent_dashboard.py revise BOARD_ID --weekday 0 --daily-at 09:00
.\.venv\Scripts\python.exe open_agent_dashboard.py pause BOARD_ID
.\.venv\Scripts\python.exe open_agent_dashboard.py resume BOARD_ID
.\.venv\Scripts\python.exe open_agent_dashboard.py stop
```

沒有指定時區時使用這台電腦的時區。`propose` 只產生建議。`automate` 建立並回傳擁有者設定連結與唯讀連結。相同計畫重送沿用原板。增加新平台會保留原資料及授權，新增來源須另行允許。原有 v0.1 的一般看板與 [JSON 範例](../examples/growth.json) 仍可用 `open_agent_dashboard.py create` 建立，原本的 `demo` 保留。新版跨 Agent 示範用 `open_agent_dashboard.py sample`。

## 本機資料與停止方式

- 單人模式只監聽 `127.0.0.1`，預設埠 8765。可用 `OPEN_AGENT_DASHBOARD_PORT`、`OPEN_AGENT_DASHBOARD_HOME` 隔離實例。若在同一台電腦升級，先停止舊服務並備份原資料目錄，避免兩個版本共用同一份 SQLite。
- 預設資料目錄 `~/.open-agent-dashboard` 內有看板數字、通知、加密的來源憑證與 `*.ref`。新金鑰預設另存 `~/.open-agent-dashboard-keys`。若自行指定 `OPEN_AGENT_DASHBOARD_HOME`，預設放在其 `private` 子目錄。要分開放，請在初次啟動前指定 `OPEN_AGENT_DASHBOARD_KEY_HOME`。Windows 使用 DPAPI，macOS 與 Linux 以檔案權限限制存取。舊版 `admin.token`、`vault.key` 及手動維護的 `settings.env` 可能仍為明文。請按[安全與備份說明](../SECURITY.md)保護資料與金鑰。
- 私密入口連結 15 分鐘內有效。單板檢視連結只授予該板讀取權，同一瀏覽器已開啟過的看板可切換。管理者的 `open_agent_dashboard.py open` 能查看所有看板。範本會移除授權和獨立目標欄位，原始需求與標題仍可能提及帳號，分享前應檢查。
- 暫停或解綁可阻止新工作與失效回報，保留既有歷史。沿用同一來源的看板也會停止取得新資料。已送往遠端的工作、平台端授權及原廠排程需分別核對。
- 電腦休眠時暫停。Windows 登入後若要自動啟動，可自行執行 `launch.py --enable-login`，取消用 `launch.py --disable-login`，兩者均以專案虛擬環境 Python 執行。預設不改登入設定。
