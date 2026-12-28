# OpenAgent Dashboard · Frontend kit

Open **index.html** in a browser after extracting the full folder. All nine dashboards work offline. The globe menu in the header and the menu in the gallery offer English, 繁體中文, 简体中文 and 日本語. The sample data is simulated. No Python, build tool or account is required.

## Pick a starting point

| File | Template | Try this |
| --- | --- | --- |
| `growth.html` | Growth Pulse | Click a daily column to inspect the trend. |
| `analytics.html` | Traffic Lens | Drag over an interval to zoom. |
| `signal.html` | Signal Desk | Compare synchronized charts and sort by P95. |
| `flow.html` | Agent Flow | Inspect deliveries and ask “When was Instagram highest?” using local rules. |
| `journal.html` | Weekly Brief | Follow the dot tracker and print a briefing. |
| `calendar.html` | Activity Grid | Pick a day to link the calendar and two charts. |
| `rank.html` | Rank Board | Filter records and switch to grouped cards. |
| `changes.html` | Delta Explorer | Filter daily differences and inspect the underlying pair. |
| `wall.html` | Metric Wall | Switch the rings to data coverage and go full screen. |

## Reuse the layout

Select **Templates** and choose a style. Combine up to four panel sets and reorder the panels. **Try with my data** opens a live preview. **Next layout** cycles layouts while keeping your panel choices. **Back to gallery** returns to the editor. **Keep layout** keeps your choice in this browser if local storage is available.

**Export JSON** saves a small JSON file with four fields. **Import JSON** accepts that file or a recipe from `layouts/` as a draft. On a phone open **Preview & sort** first. The JSON contains identifiers for the layout, sets, ordered panels and full-width panels. Data, credentials, schedules, filters and date ranges stay out of it.

## Edit the frontend

- `data.js` contains the sample boards. To use a different snapshot, replace the array with a trusted array of board objects of the same shape. Use a JSON serializer. Keep the supporting files together and never include secrets. Anyone who gets the folder can read the data.
- `catalog.js` lists templates, starters and cover paths. The editable renderers are in `assets/editions.js` and `assets/surfaces.js`. Each has a corresponding CSS file. `assets/widgets.js` supplies the reusable panels. `assets/locale.js` contains translated controls and sample labels.
- The static kit displays snapshots. Automated collection and authorization require the full OpenAgent Dashboard service. These are independent implementations adapted to its metrics. The code is under the MIT license in `LICENSE`, and the font notices are in `FONTS.txt`. Keep both files when you share the kit.

## 繁體中文

解壓整個資料夾，開啟 **index.html**。選一款版面，再按「用目前資料試看」。試看時按「下一套」保留目前分析區塊，換一種整頁排版。也可以直接開上表的任一 HTML。搬移時請保留同一層的 JS 檔與 assets 資料夾。

在「我的組合」按「匯出版面」即可分享配置。收到 JSON 的人按「匯入版面」可先預覽，再自行決定是否套用。手機上先按「預覽與排序」。九個起始配置位於 layouts 資料夾。配置只含版面和區塊代號，不包含帳號、指標資料、日期與排程。

純前端版使用模擬快照，可編輯 data.js 更換資料。整個資料夾會包含這份快照，請勿放入憑證。要讓 Agent 自動更新看板，請使用完整本機版。

## 简体中文

解压整个文件夹，打开 **index.html**，在模板库右上角选择「简体中文」。选一个模板，点「用当前数据预览」。在手机上先打开「预览与排序」。点「下一套」即可换布局。也可以直接打开上表中的 HTML，请保留同目录的 JS 文件和 assets 文件夹。

「导出布局」只保存布局和面板设置。点「导入布局」可以预览 layouts 文件夹中的九份 JSON 配置。data.js 中是模拟数据，分享整个文件夹时也会带上这些数据，请勿写入密钥。需要自动更新时使用完整本地版。

## 日本語

フォルダ全体を展開して **index.html** を開き、右上の言語メニューで「日本語」を選びます。テンプレートを選んで「このデータで試す」を押すとプレビューが始まります。スマートフォンでは先に「プレビューと並べ替え」を開いてください。「次のデザイン」で表示を切り替えられます。各 HTML を開く際も JS ファイルと assets フォルダは移動しないでください。

「書き出す」で保存されるのはレイアウトの設定だけです。「読み込む」から layouts 内の JSON を選べます。フォルダごと共有すると data.js のデータも渡ります。認証情報は入れないでください。自動更新にはローカルアプリ一式が必要です。
