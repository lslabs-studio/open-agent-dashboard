# 選一個主畫面，再組合分析區塊

[打開模板庫](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html) · [試看看板](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Preview.html) · [開始建立](SERVER-START.md) · [40 個設計參考與取捨](DESIGN-REFERENCES.md)

首頁、看板頂部的地球選單和模板庫右上角都可以切換繁體中文、简体中文、日本語與 English。模板的英文名稱可用在需求裡，原參考名稱也保留為別名。切換語言會重新載入畫面。封面縮圖固定使用繁中示範，進入試看後會套用所選語言。

同一張看板可以有 **9 種整頁版面**。版面決定第一屏怎麼讀，下面還可以從 **24 套組合** 中選一到四套，使用 **18 種分析區塊**。不選也能直接說需求。系統會依來源、提醒條件和更新頻率安排版面。

[![同一份模擬資料的九種檢視](../screenshots/views.png)](../screenshots/views.png)

| 整頁版面與實拍 | 適合的操作 | 選用建議搭配時的區塊組合 | 可指定的風格名稱 |
| --- | --- | --- | --- |
| [成長總覽](../screenshots/dashboard.png) `growth` | 聚焦一個指標，對照各平台的最新表現 | 每日焦點 | ShadcnStore、Dub、TailAdmin、TailAdmin Next、Kiranism |
| [流量分析](../screenshots/analytics.png) `analytics` | 在同一張主圖切換來源與觀察區間 | 社群對照 | Plausible、Umami、OpenPanel、Tremor Dashboard、Formbricks |
| [監控中心](../screenshots/signal.png) `signal` | 沿著同一條時間軸，逐日比對多個來源 | 異常追蹤 | SigNoz、Grafana、OpenStatus、World Monitor、OpenReplay |
| [協作流程](../screenshots/flow.png) `flow` | 從資料來源一路看到 Agent 交件與授權 | 協作進度 | Sure、Langfuse、Phoenix、Plane、Infisical |
| [數據週報](../screenshots/journal.png) `journal` | 把跨期變化、判斷依據與趨勢排成報告 | 週報精選 | Midday、Evidence、Polar、Metabase |
| [每日分布](../screenshots/calendar.png) `calendar` | 從日曆的深淺找出高峰，點日期核對數值 | 活躍日曆 | Rybbit、Frappe Insights、PostHog、Supabase |
| [指標排行](../screenshots/rank.png) `rank` | 依漲跌幅排序，點一列查看前後期走勢 | 漲跌雷達 | Twenty、Papermark、Lightdash、Shadcn Admin |
| [漲跌拆解](../screenshots/changes.png) `changes` | 逐日拆開兩期差額，找出變化最大的一天 | 變化拆解 | Helicone、Apache Superset、Art Design Pro、Admin One |
| [全景指標牆](../screenshots/wall.png) `wall` | 用分段圓環比較漲跌或到件比例 | 工作總覽 | Shadcn Dashboard、Mantis、Soybean Admin、Appwrite |

## 九套可獨立使用的模板

想先試操作，下載下表任一個 HTML，直接用瀏覽器打開。想改版型或換資料，解壓[純前端包](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip)，打開 `index.html`。包內有九個入口、九份版面 JSON 和可直接修改的前端原始碼。詳見[前端使用說明](FRONTEND.md)。

| 可操作的本機檔 | 桌機與手機實拍 | 對照上游畫面 |
| --- | --- | --- |
| [Growth Pulse · 成長總覽](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html) | [桌機](../screenshots/dashboard.png) · [手機](../screenshots/dashboard-mobile.png) | [TailAdmin](https://github.com/TailAdmin/free-nextjs-admin-dashboard/blob/main/banner.png) |
| [Traffic Lens · 流量分析](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html) | [桌機](../screenshots/analytics.png) · [手機](../screenshots/analytics-mobile.png) | [Plausible](https://github.com/plausible/analytics/blob/master/.github/plausible-analytics-dashboard.webp) |
| [Signal Desk · 監控中心](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html) | [桌機](../screenshots/signal.png) · [手機](../screenshots/signal-mobile.png) | [SigNoz](https://github.com/SigNoz/signoz/blob/main/docs/readme-assets/monitor/apm.png) |
| [Agent Flow · 協作流程](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html) | [桌機](../screenshots/flow.png) · [手機](../screenshots/flow-mobile.png) | [Sure](https://github.com/we-promise/sure/blob/main/docs/screenshots/dashboard-light.webp) |
| [Weekly Brief · 數據週報](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html) | [桌機](../screenshots/journal.png) · [手機](../screenshots/journal-mobile.png) | [Midday](https://github.com/midday-ai/midday/blob/main/github.png) |
| [Activity Grid · 每日分布](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html) | [桌機](../screenshots/calendar.png) · [手機](../screenshots/calendar-mobile.png) | [Supabase](https://github.com/supabase/supabase/blob/master/apps/www/public/images/github/supabase-dashboard.png) |
| [Rank Board · 指標排行](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html) | [桌機](../screenshots/rank.png) · [手機](../screenshots/rank-mobile.png) | [Twenty](https://github.com/twentyhq/twenty/blob/main/packages/twenty-website/public/images/readme/v2-crm-tools-light.webp) |
| [Delta Explorer · 漲跌拆解](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html) | [桌機](../screenshots/changes.png) · [手機](../screenshots/changes-mobile.png) | [Apache Superset](https://github.com/apache/superset/blob/master/docs/static/img/screenshots/dashboard.jpg) |
| [Metric Wall · 全景指標牆](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html) | [桌機](../screenshots/wall.png) · [手機](../screenshots/wall-mobile.png) | [Shadcn Dashboard](https://github.com/shadcndashboard/shadcndashboard/blob/main/public/images/homepage.webp) |

**成長總覽** 以 Outfit 和亮藍色標出主數字。按 Ctrl + K 找指標，點長條核對單日數值。右側半圓儀表顯示最新值占所選期間高峰的比例。

**數據週報** 以 Hedvig Letters Sans、Serif 和 Geist Mono 搭配石墨底色、細白線與斜紋。高峰排行、每日點陣和圓形摘要各能查值。列印時自動改用白底，可看[示範週報](../screenshots/weekly-print.png)。

**每日分布** 採用綠色強調的深灰控制台。切換上方的指標頁籤後，面積圖、長條和日曆同步切換。點日期可查當天落在什麼位置，區分低點與缺報。

**指標排行** 用紫色小圖保留每列趨勢。搜尋指標、篩選漲跌、按欄排序，或切成分組卡片。點選記錄即可讀取該項的比較與明細。

**漲跌拆解** 在左側篩選方向並調整最小差額。成對長條、每日正負差額和變化分布跟著更新。選取一組長條即可核對兩期原始數值。

**全景指標牆** 採用黑白分段圓環，各指標並排。切換「每日變化」和「資料完整度」，分別查看漲跌天數與到件比例。點圓環查趨勢，或全螢幕顯示在第二螢幕。

**流量分析** 使用 Inter、獨立工具列、指標分頁和紫色面積圖。上方數字標出比較週期，天數選單控制時間軸。在主圖上水平拖曳可以放大一段日期，按日期旁的 × 或圖上按 Esc 還原。展開排行後點日期會回到完整曲線的對應點。原圖的訪客與網址明細換成本機來源及每日排行。

**協作流程** 採用 [Sure 介面的 Geist 與 Geist Mono](https://github.com/we-promise/sure/blob/main/app/assets/tailwind/application.css)，左側為圖示導覽，中央雙欄可收合，右側按條件查值。流向圖線寬代表各來源的有效日值筆數，一個指標同一天算一筆。右端依前一日變化分組，首日或中斷後第一筆歸入「起始」。問答只讀這張看板，支援最高日、最低日、平均、最近值、期間比較及交件狀態。使用預設規則，沒有呼叫外部模型。小螢幕按頂部機器人圖示開啟。

**監控中心** 使用深色細框、Inter 標題與 IBM Plex Mono 數字表。各圖以最晚回報日為右界。多來源相對走勢以各自首筆非零值為 100，原始值分圖顯示。P50、P95、P99 按該區間內非缺漏日值從小到大排列，取排名向上取整的觀測值。最後一欄顯示原看板的週期比較。單一來源另顯示逐日變化率。游標、滑桿及方向鍵都可逐日查值。

九套設計使用原本的看板資料、品牌和繁中介面，重寫導覽、圖表與操作。中文依裝置字型顯示。共用明細可以展開核對，未收到資料時直接顯示來源狀態。下方仍能加上自選分析區塊。

## 一句話指定

在建立看板的需求欄輸入「每天八點看 IG 瀏覽量，用 Weekly Brief 版面，搭配 Traffic Lens 和 Signal Desk」。系統會選「數據週報」的整頁結構，搭配「社群對照」和「異常追蹤」。這三個名稱只影響版面，不會增加帳號連結。

本機解析器支援「用＋上表名稱＋版面或風格」，句末可加「搭配＋組合名稱」，例如「用監控中心版面，搭配社群對照和活躍日曆」。兩套共用每日熱度圖，所以會得到五個不同的區塊。也能以參考名稱選對應的建議搭配。若同時選了模板庫或傳入結構化設定，明確選取的設定優先。這套本機規則使用已登記的名稱，不會下載或執行第三方介面。

## 操作與儲存

- **第一次建立**　在[本機首頁](../screenshots/templates-welcome.png)填需求即可。也可以先點整頁預覽，再按「混搭分析區塊」。手機按「預覽與排序」，可調順序、隱藏區塊或設為全寬。按「放大示範畫面」可以左右切換示範圖，點圖可放大查看細節。按「選用組合」後再提交需求。
- **試用新風格**　側欄可立即切換整頁版面並保留原有分析區塊。若想先試再決定，從「模板與版面」選擇風格，按「用目前資料試看」。按「下一套」可保留區塊並切換整頁設計。按 Esc 或「回模板庫」返回草稿。「改用建議搭配」會以表中的一套組合替換草稿裡的分析區塊。
- **只調整自己的查看方式**　按「保留版面」或「套用到此瀏覽器」。無法使用瀏覽器儲存空間時，偏好僅在當次檢視有效。按「還原看板預設」可清除。共用預設改變時會以新預設為準。
- **修改共用預設**　從擁有者設定的「完成」頁按「編輯看板模板」，拖曳或用上下箭頭調整順序，按「儲存共用版面」。也可選「恢復自動搭配」。版面變更沿用既有任務與授權。
- **分享版面**　按「匯出版面」下載 JSON，另一張看板可以用「匯入版面」載入草稿。手機先開「預覽與排序」。只會匯出整頁版面、組合、排序後的區塊及全寬設定，不含指標數值、授權、排程或篩選條件。

![模板庫與組合預覽，使用模擬資料](../screenshots/templates.png)

封面、首頁和設定頁使用示範資料。從看板內打開編輯器，分析區塊和試看會使用這張看板的可讀資料。尚未授權的來源會標示等待狀態。離線 HTML 整份都使用模擬資料。

「漲跌拆解」把兩期同一位置的日期配對，點日期可跳回兩期走勢。按圖表右上方的按鈕，能切換線圖、柱狀、前期對照和每日明細。沒有足夠的前期資料時，前期對照不會出現。匯出 CSV 時使用各指標在所選天數內的原始日值，缺報留空。「數據週報」提供[瀏覽器列印](../screenshots/weekly-print.png)，「全景指標牆」在支援的瀏覽器可切換全螢幕。

## 24 套分析組合

| 名稱與代號 | 類別 | 預設區塊 | 設計參考 |
| --- | --- | --- | --- |
| 每日焦點 `pulse` | 營運 | 焦點趨勢、漲跌排行、交件進度 | Tabler、Evidence |
| 社群對照 `social` | 成長 | 多指標走勢、前後期對照、每日熱度 | TailAdmin、Umami |
| 活躍日曆 `activity` | 分布 | 每日熱度、星期分布、高低點 | Observable Plot、Frappe Charts |
| 異常追蹤 `watch` | 監控 | 提醒清單、焦點趨勢、逐日到件 | Grafana、Netdata |
| 協作進度 `sprint` | 協作 | 交件進度、Agent 分工、來源狀態 | Uptime Kuma、OpenStatus |
| 週報精選 `report` | 比較 | 比較摘要、兩期變化線、漲跌排行 | Metabase、Evidence |
| 主管晨報 `brief` | 營運 | 比較摘要、焦點趨勢、提醒清單、Agent 分工 | AdminLTE、Metabase |
| 搜尋洞察 `search` | 成長 | 每日柱狀圖、前後期對照、高低點 | Plausible、Matomo |
| 星期節奏 `weekday` | 分布 | 星期分布、每日柱狀圖、每日明細 | Apache ECharts、Observable Plot |
| 資料健檢 `quality` | 監控 | 資料完整度、逐日到件、來源狀態 | Grafana、Uptime Kuma |
| 交件清單 `queue` | 協作 | Agent 分工、逐日到件、資料完整度 | Glance、Homepage |
| 同期對照 `compare` | 比較 | 前後期對照、多指標走勢、比較摘要 | shadcn/ui、Tremor |
| 工作總覽 `desk` | 營運 | 多指標走勢、交件進度、來源狀態、近期變化 | Glance、Homepage |
| 網站流量 `traffic` | 成長 | 焦點趨勢、星期分布、資料完整度 | Umami、Matomo |
| 波動區間 `range` | 分布 | 高低點、每日熱度、每日柱狀圖 | Apache Superset、Apache ECharts |
| 到件紀錄 `delivery` | 監控 | 逐日到件、交件進度、Agent 分工 | Uptime Kuma、OpenStatus |
| 團隊交接 `team` | 協作 | 來源狀態、Agent 分工、比較摘要 | CoreUI、Glance |
| 漲跌雷達 `movement` | 比較 | 漲跌排行、兩期變化線、多指標走勢 | Tremor、Redash |
| 數字日誌 `ledger` | 營運 | 每日明細、高低點、焦點趨勢 | Flowbite、Redash |
| 開源專案 `repo` | 成長 | 近期變化、每日柱狀圖、高低點 | Tabler、shadcn/ui |
| 時序細讀 `calendar` | 分布 | 每日柱狀圖、每日熱度、每日明細 | Apache ECharts、Frappe Charts |
| 缺報排查 `audit` | 監控 | 來源狀態、資料完整度、提醒清單、逐日到件 | Netdata、OpenStatus |
| 協作控制台 `ops` | 協作 | Agent 分工、交件進度、提醒清單、多指標走勢 | AdminLTE、CoreUI |
| 變化拆解 `change` | 比較 | 兩期變化線、前後期對照、近期變化 | Apache Superset、Plausible |

每日走勢、熱度與分布會跟著選取的指標及 7、14、28 天範圍更新。比較期和警示門檻沿用任務設定。「資料完整度」分母是選取範圍內已有紀錄的首末日期之間的天數，包含中途缺漏。缺值不當作零。各指標的短走勢與前後期長條分別縮放，請用標示的數字比較。

## 由 Agent 設定

CLI 預覽分工與版面，不建立任務。

```sh
uv run --frozen open_agent_dashboard.py propose "每天八點看 IG 瀏覽量" --view signal --templates social,activity
```

`automate` 和 `revise` 也接受 `--view` 和 `--templates`。只給 `--view` 會採用該版面的建議組合。要保留原有區塊，請讀取目前的 `layout`，僅替換 `view` 後完整傳回。用 `revise <board_id> --templates auto` 恢復自動搭配。

MCP 由 `dashboard_catalog` 取得 `templates.views`、`templates.presets`、`templates.blocks` 與 `templates.max`。`dashboard_propose` 和 `dashboard_automate` 的 `layout` 可省略。修改既有看板時，將下列物件作為 `dashboard_manage` 的參數，替換看板識別碼。

```json
{
  "board_id": "b_17",
  "action": "revise",
  "changes": {
    "layout": {
      "view": "signal",
      "templates": ["social", "activity"],
      "blocks": ["heat", "lines", "duel", "days", "peaks"],
      "wide": ["heat"]
    }
  }
}
```

省略 `blocks` 會依選取順序納入所有區塊。指定時只顯示清單內的區塊，至少保留一項。`wide` 只能包含已顯示的區塊。傳入 `"layout": "auto"` 恢復自動選擇。只接受[模板目錄](../skills/dashboard/assets/studio/templates.json)內的代號，無法在版面設定內加入 HTML、腳本或遠端元件。

## 分析區塊沿用的 25 個參考專案

這份區塊清單和[整頁設計的 40 個參考](DESIGN-REFERENCES.md)有部分重疊。下表列出各區塊的設計想法及授權檔。圖表、互動和縮圖由本機程式繪製，並未打包這些專案的原始碼、商標圖或截圖。編輯器的欄寬及排序參考 GridStack 與 React Grid Layout，支援拖曳及鍵盤操作。開啟模板不必連線或另外安裝套件。點選外部參考連結才會離開本機。

| 參考專案 | 在 OpenAgent Dashboard 的應用 | 上游授權檔 |
| --- | --- | --- |
| [Tabler](https://github.com/tabler/tabler) | 把大數字和短趨勢放在同一卡片 | [MIT](https://github.com/tabler/tabler/blob/dev/LICENSE) |
| [AdminLTE](https://github.com/ColorlibHQ/AdminLTE) | 在首屏並列摘要與工作進度 | [MIT](https://github.com/ColorlibHQ/AdminLTE/blob/master/LICENSE) |
| [CoreUI](https://github.com/coreui/coreui-free-bootstrap-admin-template) | 用同一列對齊來源、負責者和狀態 | [MIT](https://github.com/coreui/coreui-free-bootstrap-admin-template/blob/main/LICENSE) |
| [Flowbite](https://github.com/themesberg/flowbite-admin-dashboard) | 讓每日明細和摘要一起出現 | [MIT](https://github.com/themesberg/flowbite-admin-dashboard/blob/main/LICENSE) |
| [TailAdmin](https://github.com/tailadmin/free-react-tailwind-admin-dashboard) | 多平台趨勢分成可獨立讀取的小圖 | [MIT](https://github.com/TailAdmin/free-react-tailwind-admin-dashboard/blob/main/LICENSE.md) |
| [shadcn/ui](https://github.com/shadcn-ui/ui) | 用一致的卡片與時間切換控制比較 | [MIT](https://github.com/shadcn-ui/ui/blob/main/LICENSE.md) |
| [Tremor](https://github.com/tremorlabs/tremor) | 以正負方向區分排行條與跨期變化 | [Apache-2.0](https://github.com/tremorlabs/tremor/blob/main/LICENSE) |
| [Grafana](https://github.com/grafana/grafana) | 將門檻和資料缺口分成不同面板 | [AGPL-3.0](https://github.com/grafana/grafana/blob/main/LICENSE) |
| [Apache Superset](https://github.com/apache/superset) | 同一組資料切換分布與跨期視角 | [Apache-2.0](https://github.com/apache/superset/blob/master/LICENSE.txt) |
| [Metabase](https://github.com/metabase/metabase) | 先讀摘要，再往下查比較數字 | [AGPL-3.0 與商業條款，依目錄區分](https://github.com/metabase/metabase/blob/master/LICENSE.txt) |
| [Redash](https://github.com/getredash/redash) | 用排名與表格核對圖表變動 | [BSD-2-Clause](https://github.com/getredash/redash/blob/master/LICENSE) |
| [Evidence](https://github.com/evidence-dev/evidence) | 主數字旁標註期間和變化幅度 | [MIT](https://github.com/evidence-dev/evidence/blob/main/LICENSE) |
| [Umami](https://github.com/umami-software/umami) | 把來源趨勢放在同一時間範圍內檢視 | [MIT](https://github.com/umami-software/umami/blob/master/LICENSE) |
| [Plausible](https://github.com/plausible/analytics) | 搭配短期趨勢與前期數值 | [AGPL-3.0](https://github.com/plausible/analytics/blob/master/LICENSE.md) |
| [Matomo](https://github.com/matomo-org/matomo) | 按分析目的自由挑選小工具 | [GPL-3.0](https://github.com/matomo-org/matomo/blob/6.x-dev/LICENSE) |
| [Uptime Kuma](https://github.com/louislam/uptime-kuma) | 方格逐天顯示資料到件與缺漏 | [MIT](https://github.com/louislam/uptime-kuma/blob/master/LICENSE) |
| [Glance](https://github.com/glanceapp/glance) | 多個來源排在一個工作總覽 | [AGPL-3.0](https://github.com/glanceapp/glance/blob/main/LICENSE) |
| [Homepage](https://github.com/gethomepage/homepage) | 將同類來源及待辦事項放在一起 | [GPL-3.0](https://github.com/gethomepage/homepage/blob/dev/LICENSE) |
| [Netdata](https://github.com/netdata/netdata) | 把異常和最近來源狀態放在一起查閱 | [GPL-3.0](https://github.com/netdata/netdata/blob/master/LICENSE) |
| [Apache ECharts](https://github.com/apache/echarts) | 以柱狀、熱度與高低點互相驗證 | [Apache-2.0](https://github.com/apache/echarts/blob/master/LICENSE) |
| [Observable Plot](https://github.com/observablehq/plot) | 用格子表示日期與數值的對應 | [ISC](https://github.com/observablehq/plot/blob/main/LICENSE) |
| [Frappe Charts](https://github.com/frappe/charts) | 用顏色深淺呈現活動量 | [MIT](https://github.com/frappe/charts/blob/master/LICENSE) |
| [GridStack](https://github.com/gridstack/gridstack.js) | 編輯器提供排序與全寬切換 | [MIT](https://github.com/gridstack/gridstack.js/blob/master/LICENSE) |
| [React Grid Layout](https://github.com/react-grid-layout/react-grid-layout) | 同一組版面隨螢幕寬度重新排列 | [MIT](https://github.com/react-grid-layout/react-grid-layout/blob/master/LICENSE) |
| [OpenStatus](https://github.com/openstatusHQ/openstatus) | 把來源狀態與逐日紀錄一起呈現 | [AGPL-3.0](https://github.com/openstatusHQ/openstatus/blob/main/LICENSE) |

授權欄為參考專案的辨識資訊。上游部分目錄、企業功能、付費模板及素材可能另有條款，請以對應版本的授權檔為準。
