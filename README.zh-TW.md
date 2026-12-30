# OpenAgent Dashboard

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

用 [Dashboard Skill](skills/dashboard/SKILL.md) 和電腦上的 AI 助理，把試算表或指定來源的數字做成一頁 HTML。程式會讀取日期與幣別、比較前後兩期，並標出缺資料的日子。做好的儀表板可以離線看。

[離線試用試算表](docs/try/index.html#zh-TW) · [開始使用](#開始使用) · [25 份來源設定](skills/dashboard/sources) · [選用的常駐版](docs/SERVER.zh-TW.md)

![以示範數字呈現營業額與來客數走勢](screenshots/today-zh-TW.png)

## 開始使用

**只想看一張表？** 在 GitHub 的 [index.html](docs/try/index.html#zh-TW) 按 **Download raw file**，用瀏覽器開啟下載的檔案，貼上含欄名、日期和數字的表格。這份快照不用安裝 Python、登入 AI 帳號或上傳資料，也不會自動更新。

**交給 AI 助理。** 如果電腦上的 Claude Code 或 Codex 可以執行 Python 3.9 以上版本，把這句話貼給它。

```text
讀 https://github.com/lslabs-studio/open-agent-dashboard，用 Dashboard Skill 比較最近 7 個已結束的日子與前 7 日的營業額。先跟我拿試算表，並列出兩段日期。
```

**先看範例。** 在解壓後的專案資料夾執行以下指令，終端機會印出範例頁的路徑。範例使用虛構數字，只需 Python 標準函式庫。有些系統的指令是 `python3`。這個指令只會產生獨立預覽頁，`read` 不會列出範例。

```sh
python skills/dashboard/scripts/oad.py example shop --lang zh-TW --no-open
```

## 可以接什麼

| 資料來源 | 先確認這些事 |
| --- | --- |
| CSV、XLSX、開放分享的 Google 試算表 | 核對日期順序、單位和第一筆合計。公開連結可能讓其他人讀到試算表。 |
| GitHub 星號數、套件下載量、公開影片等 | 可讀取的內容和歷史長度依平台而異。網站檢查只確認能否連線，無法取得訪客人數。 |
| Stripe、Plausible、Cloudflare 等帳號 | 在原平台只授予必要的讀取權限，腳本無法逐項驗證金鑰的權限。Stripe 請按幣別分開新增，例如 `currency=USD`。 |
| Google Analytics、Search Console | [服務帳號連線](skills/dashboard/references/google.md)另需在執行 Skill 的 Python 環境安裝 `cryptography`。 |
| 助理既有的連接器或匯出檔 | [傳入每天的數字](skills/dashboard/references/other-ways.md)，後續仍需由助理或來源提供新資料。 |

[25 份來源設定](skills/dashboard/sources)定義了資料格式，離線測試無法保證每個平台都能即時連線。請用原始資料核對第一筆數字。刷卡收入若已計入總營收，分開看就好。儀表板比較每日指標，逐筆查帳仍要保留原檔。

## 檔案與帳號權限

預設儀表板在 `~/Dashboards`，工作資料在 `~/.open-agent-dashboard/skill`。HTML 含實際數字，分享圖片前也請先檢查。助理讀到的數字可能會留在對話紀錄裡。

用剪貼簿交接金鑰，就不用把它貼進對話。以同一帳號執行的程式仍可能讀取檔案和剪貼簿，只在信任的環境使用。Windows 採用 DPAPI，macOS 採用鑰匙圈，Linux 需要正常運作的 Secret Service 和 `secret-tool`。保護機制無法使用時，Skill 預設拒絕儲存。非 Windows 系統明確設定 `OAD_KEYS=file` 後，可改存為僅限本人帳號讀取的**未加密檔案**。

排程需經同意，且電腦開著才能更新。給 Skill 下 `schedule --off` 可停用。內建頁面有繁中、簡中、英文和日文。

## 安裝與參與

**版本說明** · 這份程式碼的 Skill 1.0.1 與常駐版 0.6.1 都是未發布候選版。下方外掛市集指令讀取公開版本。要試這次修改，請用本機檔案。

在 Claude Code 可以從專案的外掛目錄安裝。

```text
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

手動安裝時，把 [skills/dashboard](skills/dashboard) 複製到助理的本機 skills 資料夾。執行 `python scripts/pack_skill.py OpenAgentDashboard-Skill.zip` 可單獨打包外掛，省去常駐服務、截圖、圖庫封面和字型。

[常駐版](docs/SERVER.zh-TW.md)另有網頁設定精靈、SQLite、MCP 橋接程式及 Python 3.11 以上版本的相依套件。從根目錄安裝 Python 專案會安裝這一版。它有自己的來源與排程。私人助理串接仍在實驗階段，目前僅用模擬回覆測試。

[安全與備份](SECURITY.md) · [貢獻來源設定](CONTRIBUTING.md) · [驗收紀錄](docs/VALIDATION.md) · [MIT](LICENSE) · [字型授權](docs/FONTS.txt) · [LS-Labs](https://lslabs.tw/tools/#open-title)
