# 看板設計參考與取捨

[九種版面實拍](../screenshots/views.png) · [離線模板庫](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html) · [版面與區塊代號](TEMPLATES.md)

這一輪檢視了 41 個連結，Kiranism 重複一次，共 40 個不同的公開儲存庫。下表左欄連到實際閱讀的原始碼、文件或介面示意圖。中欄說明 OpenAgent Dashboard 的設計選擇，並非宣稱兩個產品具備相同功能。

這些專案的授權各不相同。部分專案另有企業版條款或限制模板再散布，例如 [Square UI 的授權文件](https://github.com/zerostaticthemes/square-ui/blob/master/LICENSE.md)。此版本以本機 HTML、CSS、JavaScript 與 SVG 重新實作。沒有散布這些專案的程式碼、介面截圖或品牌素材。縮圖均為 OpenAgent Dashboard 本身的實拍，使用模擬資料。內附八套拉丁字型的[授權與著作權聲明](FONTS.txt)。

## 用同一份資料搭配風格

- **找出哪天開始下滑**　選「成長總覽」點選長條查值，再切到「漲跌拆解」，篩選下降的日期。成對長條會標出本期和前期同一位置的兩個日期。
- **排查交付缺口**　選「監控中心」確認各來源缺少哪天，再切「協作流程」點選對應的 Agent。查核的是交付狀態，沒有從流量數字推斷根因。
- **整理可列印的報告**　選「數據週報」，先從每日點陣核對缺報，再以列印預覽確認報告。這份[示範週報](../screenshots/weekly-print.png)可印成一頁 A4。

[九套獨立介面](TEMPLATES.md)分為兩組。Traffic Lens、Agent Flow 和 Signal Desk 的介面在 [editions.js](../skills/dashboard/assets/studio/editions.js) 與 [editions.css](../skills/dashboard/assets/studio/editions.css)。其餘六套在 [surfaces.js](../skills/dashboard/assets/studio/surfaces.js) 與 [surfaces.css](../skills/dashboard/assets/studio/surfaces.css)。共用整頁結構由 [views.js](../skills/dashboard/assets/studio/views.js) 與 [style.css](../skills/dashboard/assets/studio/style.css) 控制。[plots.js](../skills/dashboard/assets/studio/plots.js) 負責日期、座標與查值。[studio.js](../skills/dashboard/assets/studio/studio.js) 編輯組合，[widgets.js](../skills/dashboard/assets/studio/widgets.js) 顯示分析區塊。[locale.js](../skills/dashboard/assets/studio/locale.js) 處理四語介面，[templates.json](../skills/dashboard/assets/studio/templates.json) 記錄名稱、預設配對與參考來源。[layouts.py](../board/layouts.py) 驗證輸入並處理自動搭配。

## 主圖與讀值

| 閱讀位置 | 本機版採用的做法或取捨 | 上游授權 |
| --- | --- | --- |
| [Midday](https://github.com/midday-ai/midday/blob/main/apps/dashboard/src/components/charts/base-charts.tsx) · [畫面](https://github.com/midday-ai/midday/blob/main/github.png) | 以同色系的線條、紋理和留白控制閱讀順序。數據週報用斜線區分面積，列印時仍可辨識。 | [文件](https://github.com/midday-ai/midday/blob/main/LICENSE) |
| [Dub](https://github.com/dubinc/dub.link/blob/main/apps/web/ui/analytics/analytics-area-chart.tsx) | 把主要結果放在面積圖上方。成長總覽在圖內保留期間、來源和鍵盤查值。 | [文件](https://github.com/dubinc/dub.link/blob/main/LICENSE.md) |
| [Umami](https://github.com/umami-software/umami/blob/master/src/app/%28main%29/websites/%5bwebsiteId%5d/WebsiteMetricsBar.tsx) | 同一列指標共用格式化規則。流量分析的指標帶同時顯示最新值、日期和前日增減。 | [文件](https://github.com/umami-software/umami/blob/master/LICENSE) |
| [Plausible](https://github.com/plausible/analytics/blob/master/assets/js/dashboard/stats/graph/visitor-graph.tsx) · [畫面](https://github.com/plausible/analytics/blob/master/.github/plausible-analytics-dashboard.webp) | 參考指標帶和主圖共用一個表面的設計。切換指標會一起換掉刻度、單位和比較依據。 | [文件](https://github.com/plausible/analytics/blob/master/LICENSE.md) |
| [Evidence](https://github.com/evidence-dev/evidence/blob/main/core/src/user-components/tags/bigvalue/BigValue.svelte) | 把主數字、比較值和解說分層。主圖顯示本期合計或聚合值，最新單日觀測另列。 | [文件](https://github.com/evidence-dev/evidence/blob/main/LICENSE) |
| [OpenPanel](https://github.com/Openpanel-dev/openpanel/blob/main/apps/start/src/components/overview/overview-chart-toggle.tsx) | 折線、柱狀、同期對照與逐日明細共享選取狀態，無須各建一張圖。 | [文件](https://github.com/Openpanel-dev/openpanel/blob/main/LICENSE.md) |
| [Tremor Dashboard](https://github.com/tremorlabs/template-dashboard-oss/blob/main/src/components/ui/overview/DashboardChartCard.tsx) · [畫面](https://github.com/tremorlabs/template-dashboard-oss/blob/main/public/og_github.jpg) | 前後期有各自的日期與讀值。游標移到某天時，也能看到前一期相同位置的日期。 | [文件](https://github.com/tremorlabs/template-dashboard-oss/blob/main/LICENSE.md) |
| [Supabase](https://github.com/supabase/supabase/blob/master/apps/studio/components/interfaces/ProjectHome/ProjectUsageSectionDeltas.tsx) | 把使用量與比較基準放在附近。每日分布點選日期可得精確數字，顏色只負責顯示相對大小。 | [文件](https://github.com/supabase/supabase/blob/master/LICENSE) |
| [TailAdmin Next](https://github.com/TailAdmin/free-nextjs-admin-dashboard/blob/main/src/components/main/dashboard/ecommerce/monthly-sales-chart/index.tsx) | 單一系列的直條由零起算，最高日加深。主圖可從線圖切到這個模式。 | [文件](https://github.com/TailAdmin/free-nextjs-admin-dashboard/blob/main/LICENSE) |

## 監控與協作

| 閱讀位置 | 本機版採用的做法或取捨 | 上游授權 |
| --- | --- | --- |
| [Langfuse](https://github.com/langfuse/langfuse/blob/main/web/src/features/widgets/components/DashboardWidget.tsx) | 把元件的資料狀態與圖表分開。沒收到資料時呈現等待、授權或失敗原因，不畫示範線。 | [文件](https://github.com/langfuse/langfuse/blob/main/LICENSE) |
| [Phoenix](https://github.com/Arize-ai/phoenix/blob/main/js/app/src/pages/trace/TracePage.tsx) | 由追蹤頁取得逐項展開的想法。選流程節點能定位到對應來源，這裡不宣稱能追蹤 Agent 內部每一步。 | [文件](https://github.com/Arize-ai/phoenix/blob/main/LICENSE) |
| [Helicone](https://github.com/Helicone/helicone/blob/main/web/components/templates/dashboard/dashboardPage.tsx) | 期間選單獨立於圖表切換。7、14、28 天控制觀看範圍，任務本身的比較窗另行顯示。 | [文件](https://github.com/Helicone/helicone/blob/main/LICENSE) |
| [Grafana](https://github.com/grafana/grafana/blob/main/public/app/plugins/panel/timeseries/TimeSeriesPanel.tsx) | 讓時間序列共用同一個游標日期。滑鼠、觸控滑桿和鍵盤都能逐日比對。 | [文件](https://github.com/grafana/grafana/blob/main/LICENSE) |
| [SigNoz](https://github.com/SigNoz/signoz/blob/main/frontend/src/pages/MessagingQueues/MQGraph/MQGraph.tsx) · [畫面](https://github.com/SigNoz/signoz/blob/main/docs/readme-assets/monitor/apm.png) | 把多張曲線對齊為一個監控區。以首筆非零值為基準比較指數，原始值另列，支援同步查值及百分位數排序。 | [文件](https://github.com/SigNoz/signoz/blob/main/LICENSE) |
| [Sure](https://github.com/we-promise/sure/blob/main/app/views/pages/dashboard/_balance_sheet.html.erb) · [畫面](https://github.com/we-promise/sure/blob/main/docs/screenshots/dashboard-light.webp) | 將資金流向圖改為日值流向，線寬按有效觀測筆數計算。右欄提供本機規則查詢。 | [文件](https://github.com/we-promise/sure/blob/main/LICENSE) |
| [Infisical](https://github.com/Infisical/infisical/blob/main/frontend/src/pages/v4/cert-manager/DashboardPage/DashboardPage.tsx) | 參考狀態彙整與細項的分離。先顯示就緒來源數，再展開每一個待授權或待交件的項目。 | [文件](https://github.com/Infisical/infisical/blob/main/LICENSE) |
| [OpenStatus](https://github.com/openstatusHQ/openstatus/blob/main/packages/services/src/status-timeline/uptime.ts) | 用有值的日期標示覆蓋情況。到件條逐日檢查指標完整性，這裡的比例不代表服務可用率。 | [文件](https://github.com/openstatusHQ/openstatus/blob/main/LICENSE) |
| [Plane](https://github.com/makeplane/plane/blob/preview/apps/web/components/home/root.tsx) | 從工作區首頁的分工方式整理協作資訊。誰負責、現在的狀態與上次交付時間可以一起查。 | [文件](https://github.com/makeplane/plane/blob/preview/LICENSE.txt) |
| [OpenReplay](https://github.com/openreplay/openreplay/blob/main/mcp_app/src/components/SessionList.tsx) | 將事件列表中的次要資訊折疊到明細。摘要列只保留來源、負責人和狀態。 | [文件](https://github.com/openreplay/openreplay/blob/main/LICENSE) |
| [World Monitor](https://github.com/koala73/worldmonitor/blob/main/src/components/MapContainer.ts) | 採用主視圖搭配周邊訊號的閱讀方式。現有來源沒有地理欄位，因此以時間軸取代地圖。 | [文件](https://github.com/koala73/worldmonitor/blob/main/LICENSE) |
| [Shadcn Dashboard](https://github.com/shadcndashboard/shadcndashboard/blob/main/src/components/dashboards/modern/total-orders.tsx) · [畫面](https://github.com/shadcndashboard/shadcndashboard/blob/main/public/images/homepage.webp) | 參考分段環形的比例表達。新版協作流程用細環呈現各類每日變化的筆數占比。 | [文件](https://github.com/shadcndashboard/shadcndashboard/blob/main/LICENSE) |

## 排序、組合與查證

| 閱讀位置 | 本機版採用的做法或取捨 | 上游授權 |
| --- | --- | --- |
| [PostHog](https://github.com/PostHog/posthog/blob/master/products/dashboards/frontend/components/DashboardGridBackground.tsx) | 早期協作流程用點陣格線協助對齊節點。新版改採 Sure 的留白與流向圖，讓線寬和標籤更好讀。 | [文件](https://github.com/PostHog/posthog/blob/master/LICENSE) |
| [Metabase](https://github.com/metabase/metabase/blob/master/frontend/src/metabase/dashboard/components/DashCard/DashCard.tsx) | 將卡片轉成追查入口。按差距最大的日期，能從週報切到前後兩期的原始數字。 | [文件](https://github.com/metabase/metabase/blob/master/LICENSE.txt) |
| [Apache Superset](https://github.com/apache/superset/blob/master/superset-frontend/src/dashboard/components/DashboardGrid.tsx) | 參考儀表板網格的拖放互動。右側清單拖曳可改分析區塊順序，鍵盤也有上移與下移。 | [文件](https://github.com/apache/superset/blob/master/LICENSE.txt) |
| [Lightdash](https://github.com/lightdash/lightdash/blob/main/packages/frontend/src/components/DashboardTiles/DashboardChartTile.tsx) | 圖表要帶著篩選與來源脈絡。排行保留資料截止日，點選一列後明細仍使用同一個指標。 | [文件](https://github.com/lightdash/lightdash/blob/main/LICENSE) |
| [Papermark](https://github.com/papermark/papermark/blob/main/components/analytics/visitors-table.tsx) | 參考可排序的訪客表。按變化率切換順序，缺少前期的列保留在後方。 | [文件](https://github.com/papermark/papermark/blob/main/LICENSE) |
| [Twenty](https://github.com/twentyhq/twenty/blob/main/packages/twenty-front/src/modules/page-layout/components/PageLayoutGridLayout.tsx) | 區分檢視與編輯。移動區塊時先在草稿預覽，再決定是否套用或儲存。 | [文件](https://github.com/twentyhq/twenty/blob/main/LICENSE) |
| [Rybbit](https://github.com/rybbit-io/rybbit/blob/master/docs/content/docs/%28docs%29/dashboards.mdx) | 保存跨次開啟的排列。將看板的共用預設和個人瀏覽器偏好分開管理。 | [文件](https://github.com/rybbit-io/rybbit/blob/master/LICENSE.md) |
| [Frappe Insights](https://github.com/frappe/insights/blob/develop/frontend/src2/dashboard/DashboardItem.vue) | 同一個區塊渲染器負責縮圖、右側預覽和正式看板。只以看板已有的欄位繪圖。 | [文件](https://github.com/frappe/insights/blob/develop/license.txt) |
| [Formbricks](https://github.com/formbricks/formbricks/blob/main/docs/adr/0026-dashboard-filters-only-narrow.md) | 採用篩選只能縮小原範圍的原則。切換模板和日期不會新增帳號、提升權限或擴充欄位。 | [文件](https://github.com/formbricks/formbricks/blob/main/LICENSE) |

## 版面、導覽與適用範圍

| 閱讀位置 | 本機版採用的做法或取捨 | 上游授權 |
| --- | --- | --- |
| [Kiranism](https://github.com/Kiranism/next-shadcn-dashboard-starter/blob/main/src/features/overview/components/overview.tsx) | 參考寬主欄與窄側欄的比例。整頁有一個首要問題，窄螢幕則優先顯示主題區。 | [文件](https://github.com/Kiranism/next-shadcn-dashboard-starter/blob/main/LICENSE) |
| [Polar](https://github.com/polarsource/polar/blob/main/clients/apps/web/src/components/Layout/Dashboard/DashboardSidebar.tsx) | 將導覽收合到圖示。協作流程與監控中心使用窄側欄，讓出更多顯示面積。 | [文件](https://github.com/polarsource/polar/blob/main/LICENSE) |
| [Appwrite](https://github.com/appwrite/console/blob/main/README.md) | 閱讀 Console 的設計說明。全景指標牆沿用相同操作位置，透過分段圓環切換每日變化與資料完整度。 | [文件](https://github.com/appwrite/console/blob/main/LICENSE) |
| [Mantis](https://github.com/codedthemes/mantis-free-react-admin-template/blob/master/vite/src/components/MainCard.jsx) | 控制卡片的標題、內距與邊框。全景模式只在目前選取的指標加外框。 | [文件](https://github.com/codedthemes/mantis-free-react-admin-template/blob/master/LICENSE) |
| [Admin One](https://github.com/justboil/admin-one-vue-tailwind/blob/master/src/views/HomeView.vue) | 沿用頂端數值配合圖表的閱讀順序。漲跌拆解將變化率與每日差額分在兩側。 | [文件](https://github.com/justboil/admin-one-vue-tailwind/blob/master/LICENSE) |
| [Shadcn Admin](https://github.com/satnaing/shadcn-admin/blob/main/src/features/dashboard/index.tsx) | 參考主次欄比例與斷點設定。排行在手機保留最新值和變化率，其餘數值可點入主圖查看。 | [文件](https://github.com/satnaing/shadcn-admin/blob/main/LICENSE) |
| [ShadcnStore](https://github.com/shadcnstore/shadcn-dashboard-landing-template/blob/main/features/overview/overview-page.tsx) · [畫面](https://github.com/shadcnstore/shadcn-dashboard-landing-template/blob/main/.github/screenshots/overview.webp) | 參考總覽的左右欄。成長總覽左邊排列指標與每日長條，右邊用半圓儀表對照高峰。 | [文件](https://github.com/shadcnstore/shadcn-dashboard-landing-template/blob/main/LICENSE) |
| [Square UI](https://github.com/zerostaticthemes/square-ui/blob/master/README.md) | 僅比較公開目錄如何依使用情境分類。沒有移植元件或模板，也沒有提供以此專案命名的樣式。 | [文件](https://github.com/zerostaticthemes/square-ui/blob/master/LICENSE.md) |
| [Art Design Pro](https://github.com/Daymychen/art-design-pro/blob/main/src/components/core/cards/art-stats-card/index.vue) | 讓重點數字先於次要註解被讀到。漲跌拆解顯示變化幅度，旁邊列上升、持平和下降天數。 | [文件](https://github.com/Daymychen/art-design-pro/blob/main/LICENSE) |
| [Soybean Admin](https://github.com/soybeanjs/soybean-admin/blob/main/src/views/home/index.vue) | 依可用寬度改變欄數。全景指標牆在手機排成單欄，數值仍保有完整標籤。 | [文件](https://github.com/soybeanjs/soybean-admin/blob/main/LICENSE) |
