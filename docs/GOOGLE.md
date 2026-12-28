# Google 授權設定

自架者準備一組 OAuth 用戶端。Gmail 派工、Search Console 和 GA4 三者各自授權，只開啟要用的 API。已經設定 Google 登入的電腦可沿用同一用戶端，新增 Gmail API、權限與回呼網址。

## 自架者的一次性設定

1. 在 [Google Cloud Console](https://console.cloud.google.com/) 建立或選取專案，至「API 和服務 → 程式庫」啟用需要的 API，見下表。
2. 至「Google Auth Platform → Branding」依指示設定應用程式名稱與聯絡信箱。在「Audience」選擇適用對象。若使用 External 且處於 Testing，在 Test users 加入會登入的 Google 帳號。在 Data Access 只加入下表所需範圍。
3. 至「Clients → Create client」選 **Web application**。在 Authorized redirect URIs 加入 Gmail 使用的 `http://127.0.0.1:8765/oauth/gmail` 或 Search Console、GA4 使用的 `http://127.0.0.1:8765/oauth/callback`。同時使用就加入兩條。若自訂 `OPEN_AGENT_DASHBOARD_PORT`，請同步修改連接埠。不要加尾斜線或改寫為 localhost。
4. 在設定步驟選「用 Google 帳號登入」，把取得的 Client ID 與 Client secret 貼到頁面上，按「儲存並繼續」就會立即生效，可略過第 5 步。也可以自行設為執行環境變數，或寫入資料目錄內的 `settings.env`。頁面同樣存到這個檔案。全新安裝使用 `~/.open-agent-dashboard/settings.env`。沿用舊版資料時請寫入 `~/.lslabs-relay/settings.env`，自訂 `OPEN_AGENT_DASHBOARD_HOME` 時則使用該目錄。每行一項，請替換下方範例。只讓執行程式的帳號讀取，勿貼進對話、提交到 Git 或放進看板模板。
5. 在專案根目錄執行 `.\.venv\Scripts\python.exe open_agent_dashboard.py stop`。再雙擊 [OpenAgentDashboard.cmd](../OpenAgentDashboard.cmd)，或執行 `.\.venv\Scripts\python.exe open_agent_dashboard.py start` 重新載入設定。

```dotenv
GOOGLE_CLIENT_ID=YOUR_CLIENT_ID.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=YOUR_CLIENT_SECRET
```

| 資料來源 | 啟用的 API | 所需範圍 |
|---|---|---|
| Muse、Dots 寄件及收件 | Gmail API | `https://www.googleapis.com/auth/gmail.send` 和 `https://www.googleapis.com/auth/gmail.readonly` |
| Search Console | Google Search Console API | `https://www.googleapis.com/auth/webmasters.readonly` |
| GA4 | Google Analytics Admin API、Google Analytics Data API | `https://www.googleapis.com/auth/analytics.readonly` |

## 連結 Gmail

在設定步驟選「請 Muse 每天回報」或「請 Dots 每天回報」，按「下一步」，再按「連結 Gmail」登入本人的非共用信箱。此時還不會寄信。依照[各家綁定步驟](PERSONAL-AGENTS.md)分開核對專屬收件人與發信範圍。這兩項 [Gmail 權限](https://developers.google.com/workspace/gmail/api/auth/scopes)容許以你的名義寄信和讀取整個信箱。程式只查取任務回信，Google 核發的權限範圍仍涵蓋其他郵件。正式提供給其他使用者之前需評估 Google 對受限權限的驗證要求。

沒有 OAuth 用戶端時，頁面會直接提供應用程式密碼的步驟，可使用個人 `@gmail.com` 配合 [Google 應用程式密碼](https://support.google.com/accounts/answer/185833)。須已啟用兩步驟驗證且帳號允許此功能。這個選項按固定的 Gmail SMTP 與 IMAP 地址連線，授予的權限較廣，優先採 OAuth。只在本機頁面填入為 OpenAgent Dashboard 建立的專屬密碼，勿提供帳號的一般密碼。

每個本機資料目錄只能連結一個寄件信箱。更換前先確認受影響的看板，解除後會停止使用此信箱的所有派工。在 Google 帳戶內另行撤銷應用程式授權或刪除專屬密碼。已寄出的工作和郵件仍可能存在。

## 連結 Search Console 或 GA4

對 Agent 說「每天早上九點幫我追蹤網站的搜尋點擊、曝光和 GA4 活躍使用者」。在**執行 OpenAgent Dashboard 的同一台電腦**開啟 Agent 提供的授權連結，登入有該資源讀取權限的 Google 帳號並同意，再選擇 Search Console 網站或 GA4 資源。若同時使用兩者，分別完成兩次綁定。只要背景程序持續執行，就能關閉看板和瀏覽器。

- Search Console 每次向前查詢 30 天，取最近最多 14 個已有最終資料的網頁搜尋日期。日期按太平洋時間劃分，點閱率顯示為百分比。
- GA4 按資源所在時區讀取截至昨天的 14 個日曆日。使用者為活躍使用者，瀏覽量含網頁與應用程式畫面。近期數據仍可能修訂。

**為何一週後又要授權？** Google 對 External 且處於 Testing 的應用程式核發的更新權杖通常只有 7 天效期。本專案的範圍超過基本身分資料，適用此限制。失效後重新綁定即可。長期運行前，請依 Google 的發布和驗證要求選擇合適的應用程式狀態。使用者撤銷授權也會中止更新。

官方說明包含 [同意畫面](https://developers.google.com/workspace/guides/configure-oauth-consent)、[Web OAuth 與離線存取](https://developers.google.com/identity/protocols/oauth2/web-server)、[更新權杖效期](https://developers.google.com/identity/protocols/oauth2#expiration)、[Search Console 報表](https://developers.google.com/webmaster-tools/v1/searchanalytics/query)、[GA4 資源清單](https://developers.google.com/analytics/devguides/config/admin/v1/rest/v1beta/accountSummaries/list) 與 [GA4 日期範圍](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/DateRange)。
