# 連結 Muse、Grok Bot 和 Dots

雙擊 [OpenAgentDashboard.cmd](../OpenAgentDashboard.cmd) 後寫下需求，或直接對已接入的 Agent 說。可以交給程式推薦，也可以點名分工。

> 每天早上八點由 Muse 看 IG 瀏覽量，Grok Bot 看 X 瀏覽量，Dots 看 Threads 瀏覽量，週比下降 20% 才通知我。

OpenAgent Dashboard 會建立三項工作、共用的更新時間、前後兩週的比較、提醒門檻和看板。你不需要預先建好報表或排程。接著一次連結一個來源，畫面會標出目前在第幾步。

![設定步驟一次處理一個來源，並列出每種方式需要準備什麼](personal.png)

## 需要你確認的項目

| 選項 | 首次綁定 | 自動完成的工作 |
|---|---|---|
| 連結 Muse | 在 Muse 啟用專屬信箱，驗證只有你能使用的寄件地址。連結同一個 Gmail，填入自己的 `@muse.ai`，確認項目和用量 | 試寄一次唯讀任務，之後每期自動派工。資料由 Muse 透過原本的帳號權限讀取 |
| 連結 Dots | 確認帳號有 Dotmail，寄件地址須與 ChatGPT 帳號相同。填入自己的 `@dotmail.com` 或組織子網域地址。確認帳號和工作區規則允許自動處理本人報表回信 | 沿用已連結的寄件信箱，另行取得 Dots 的派工同意。依排程寄件，只收對應任務的回覆 |
| 連結 Grok Bot | 在原廠登入並授權來源與交件位置。在 Grok Bot 的設定步驟選用私人 Drive 或 GitHub。按「在 Grok Bot 試跑並設定排程」，核對原廠 App 的預填內容，按送出並依要求核准 | 產生即時試跑、建立或更新同一個 Routine 的要求，帶入帳號、指標、時區、截止日和檔名。自動查收第一份和後續資料 |

**完整授權分成兩層。** 先讓 Agent 讀到你要的資料，再授權本機程式派工或收件。能登入某個 Agent、看到社群帳號或開啟私人儲存庫，都不足以證明能讀取後台的指定指標。此版本沒有取得直接控制這三個個人帳號的原廠 OAuth。若來源缺權限或平台要求再次核准，看板會保留未完成狀態。試跑和後續工作都可能使用 Agent 額度。

### 信箱綁定與解除

使用 [Gmail 授權設定](GOOGLE.md) 連結寄件帳號。Gmail OAuth 包含以本人名義寄件及讀取整個信箱的範圍。應用程式密碼是權限更廣的進階選項。請勿提供共用信箱或一般帳號密碼。兩位 Agent 若無法共用同一個合格寄件地址，就不能同時透過這份安裝派工。

每個已授權角色每輪各寄一封，內容限該來源、追蹤目標、日期、時區、指標及回覆規格。OAuth 只追蹤寄件回傳的 Gmail 討論串，應用程式密碼模式在收件匣依地址與任務主旨查找。程式核對寄件人、收件人、郵件驗證資訊、任務代碼、日期和欄位。轉寄、引文、未經驗證的信件及不符格式的內容不作為數據。寄送結果不明時停止重送。已寄出而未收到有效回信，會在等待期後提示處理。不要在聊天中貼權杖或原始郵件。

解除寄件信箱前，頁面會顯示受影響的看板數量。解除後本機會停止相關派工。如需撤回 Google 的權限，另到 Google 帳戶處理。已寄出的信和已開始的工作無法收回。

### Grok Bot 交件與停用

- **Drive** 選一個已同步到本機、名稱唯一、未共用的私人資料夾，輸入本機完整路徑。使用實體鏡像目錄，避免捷徑及網路磁碟。本機程式只把資料夾末層名稱交給 Grok Bot。每個工作依資料截止日產生獨立檔名。重名時先確認原廠結果。
- **GitHub** 指定已初始化的私人儲存庫 `owner/repo`，可只有 README。Grok Bot 需另獲寫入權限，本機只需限該庫的 Contents 唯讀權杖。檔案由 Grok Bot 建立，Git 歷史可能保留舊資料。預填連結不含本機讀取權杖。
- **變更或停止** 更新時間後，需在 Grok Bot 重新送出預填的更新要求。在本機暫停、恢復或解除連線只會影響看板收件。設定的「完成」頁會保留原廠控制連結，請在 Grok Bot 確認對應的 Routine 已停止，避免繼續消耗額度。若原廠 App 未安裝、沒有登入或輸入欄位已有內容，請先處理後重新開啟。

## 為什麼選這些入口

依 2026-12-27 查閱的原廠文件，以下能力需分開判斷。

**Muse** 的[個人信箱](https://www.meta.com/help/superintelligence/1149305437517250/)可從經驗證的寄件人接收任務，部分要求仍可能要核准。[帳號連結](https://www.meta.com/en-gb/help/superintelligence/1687253048996149/)影響能用的資料。[Muse Connectors](https://platform.muse.ai/docs) 讓 Muse 呼叫外部工具，沒有據此推定第三方能控制個人 Muse。本機服務負責按時寄送任務。

**Dots** 的[原廠信箱說明](https://help.openai.com/en/articles/20001732-set-up-and-use-your-dots-email)要求核對寄件身分。產品資格、郵件驗證及管理員設定都可能影響投遞。[個人使用條款](https://openai.com/policies/terms-of-use/)對程式化擷取輸出有限制。信箱功能不構成批次處理許可，缺少適用許可就不要啟用此路徑。[MCP 事件訂閱](https://developers.openai.com/plugins/build/mcp-events)是另一種整合方式，需要合格的外掛與可由外部存取的服務。本機驗證未開通外部回呼。

**Grok Bot** 的[官方深層連結](https://docs.grok.com/grok-bot/deep-links)能預填最多 1,000 字元，使用者仍需按送出。[Routine](https://docs.grok.com/grok-bot/skills-routines-and-automations) 由 Bot 建立。[Webhook](https://docs.grok.com/grok-bot/routine-triggers) 依賴已有的 Routine，HTTP 成功回應也不足以確認交件。[Bot 信箱](https://docs.grok.com/grok-bot/computer-and-apps)不能單靠新信喚醒工作，排程發信也會卡在草稿確認。因此本版使用[檔案交付](https://docs.grok.com/grok-bot/files-and-results)，避免每次都要人代寄或手動下載。

## 如何知道真的在運行

第一份資料核對成功後，先比對原平台同一天、同帳號的數字。再關閉瀏覽器並保持電腦及背景服務運行，觀察兩次不同截止日的到期交件和通知。收到 Grok Bot 檔案只代表本機讀得到交件，無法單獨證明是 Routine 產製。查看[本機測試證據與尚待驗證項目](VALIDATION.md)。
