# 給 Agent 與接入程式的交付規格

一般使用者可直接從 [OpenAgentDashboard.cmd](../OpenAgentDashboard.cmd) 開始。Muse、Grok Bot 與 Dots 走[內建的授權與交辦流程](PERSONAL-AGENTS.md)，不必另接 HTTP 端點或建立報表。以下規格供串接自訂助理或資料使用。

**對話宿主呼叫 OpenAgent Dashboard。** 受信任的本機宿主使用 [stdio 工具](../skills/open-agent-dashboard/SKILL.md)，把使用者原句交給 `dashboard_propose` 預覽，再以相同輸入呼叫 `dashboard_automate`。只傳 `goal` 即可。會理解更複雜需求的宿主也能使用以下格式。除了 `wikipedia`、`npm`、`pypi` 和 `github` 可以各放多個 `target`，每個 `kind` 在同張看板只出現一次。時間使用看板當地時區，沒有填 `timezone` 時採用這台電腦的時區，週一是 0。透過 `dashboard_catalog` 的 `automation.kinds` 可讀目前支援的欄位。

```json
{
  "goal": "每週一九點看 IG 和 X 上一週的瀏覽量，跌兩成才提醒我",
  "timezone": "Asia/Taipei",
  "needs": [
    {"kind":"instagram","metrics":["views"]},
    {"kind":"x","metrics":["views"]}
  ],
  "settings": {"daily_at":"09:00","weekday":0,"window_days":7,"drop_pct":20,"notify":true}
}
```

請求中不接受帳密。需要限制特定帳號或品牌時在每個角色加 `target`、`preferred`。原生 Google 需要實際資源的識別碼。GitHub 公開專案需填 `owner/repo`，npm 與 PyPI 填套件名稱，維基百科填語言加條目，例如 `zh:咖啡`。手動傳入的建議不會取得授權。若使用底層 HTTP API，請將 `settings` 內欄位移至頂層。自動看板的 `dashboard_recipe` 亦以扁平格式傳回，複製時要補回必要目標。

**OpenAgent Dashboard 呼叫已授權的 Agent。** 每次只向負責該角色的端點交付一份工作。程式在本機比較每日數字，其他 Agent 不會自動收到彼此的報告。原有來源可供第二張看板沿用，需擁有者確認。沿用的是資料讀取權，原連線改綁時會失效。多個帳號無從區分時不自動選擇。

## 本機 HTTP 介面

只接受本機 IPv4 網址，例如 `http://127.0.0.1:8801`。使用者在授權頁提供端點和配對金鑰。所有請求附 `Authorization: Bearer <配對金鑰>`。遠端服務不能只套上這個網址格式直接使用。請使用 Agent 提供的配對金鑰，勿提供看板管理權杖。

| 請求 | 收發內容 |
|---|---|
| `GET /capabilities` | 回傳 `{"name":"我的社群助理","kinds":["instagram","x"],"metrics":["views","likes"]}`。若只獲准一個帳號，另回傳 `target`。當使用者只指定其中一個平台或欄位時，按收到的工作範圍交付 |
| `POST /jobs` | 接收下方工作。請先保存 `Idempotency-Key` 再開工，重送同一把鍵只能回覆同一工作。可直接完成，或回 `{"status":"pending","id":"job-1"}`。等人核准時回 `{"status":"approval","id":"job-1"}` |
| `GET /jobs/job-1` | 程式用工作 ID 追蹤進度，原任務完成時回傳下方結果。重啟後有收據就接續查詢 |

工作範例如下。日期含起訖兩端，範例只列一期的兩筆資料。實際取數通常要求 28 天或兩段比較期中較長者。程式請使用請求中收到的確切日期。

```json
{
  "id":"job-key-1","kind":"instagram","target":"@demo",
  "metrics":["views"],"start":"2026-12-25","end":"2026-12-26",
  "instruction":"僅讀取指定來源的每日結算值，按來源日界交件。不得代填缺值或執行任何寫入。"
}
```

```json
{
  "id":"job-1","status":"complete",
  "result":{
    "kind":"instagram","target":"@demo",
    "rows":[
      {"day":"2026-12-25","values":{"views":1280}},
      {"day":"2026-12-26","values":{"views":null}}
    ]
  }
}
```

只回傳要求的數值欄位，未知值用 null。回覆每次最多 1 MiB。來源、目標、日期範圍、重複日期與欄位集合都會檢查。資料本身是否正確仍取決於提供者，尤其是模型生成的數值。作為驗收依據前請與原平台核對。完整範例可讀 [測試端點](../tests/test_local_agent.py)及[本機協定](../board/agent_protocol.py)。

## 既有日報

私人 GitHub 日報的位置例如 `owner/repo/dashboard/social.json`。請使用只限該儲存庫的 Contents 唯讀權杖，保留足夠的連續日期。檔案內容就是上面完成回覆中的 `result` 物件，最多 90 列。亦接受只有 `rows` 的[舊式日報](../examples/social.json)。舊格式沒有帳號證明，請確認原本的寫入者與檔案來源。程式會檢查儲存庫仍為私人狀態，未見當期資料時只重讀檔案。

CSV 請提供本機一般檔案的絕對路徑，UTF-8、4 MiB 以內。可用 `day,views` 或 `日期,瀏覽數` 作為表頭，每天一行，日期建議使用 YYYY-MM-DD。程式只讀取已授權的路徑，不會更新原檔或替其建立外部排程。欄位對照見 [local_agent.py](../board/local_agent.py)。

本機收件可由 MCP 工具 `dashboard_submit_report` 提交。若用 HTTP，請攜帶限定單一來源的 Bearer 金鑰，送到 `POST /api/sources/<source_id>/reports`。只送單日 `day`、`values`，且需已啟用收件。這條路徑只驗證收到的資料，無法證明對方的排程存在。
