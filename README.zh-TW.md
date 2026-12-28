<div align="center">

<img src="screenshots/logo.svg" height="64" width="64" alt="">

# OpenAgent Dashboard

**把一個連結丟給 AI，拿到一頁你自己的數字。**

營業額、影片、網站訪客，還有那張你記了好幾年的試算表。<br>Claude 或 Codex 會找出資料、陪你接好，再做成一頁。

[![MIT 授權](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE) ![支援 Claude Code 與 Codex](https://img.shields.io/badge/works_with-Claude_Code_%C2%B7_Codex-2563eb) ![內建 25 種來源](https://img.shields.io/badge/sources-25_built_in-2563eb) ![零相依套件](https://img.shields.io/badge/dependencies-0-2563eb)

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[**在瀏覽器試試**](https://lslabs-studio.github.io/open-agent-dashboard/try/#zh-TW) · [開始使用](#開始使用) · [可以接什麼](#可以接什麼) · [常見問題](#常見問題)

</div>

![一個頁面，上面寫著營收多了 16%、店面營業額少了 7.1%，每個數字都有一條走勢線](screenshots/today-zh-TW.png)

## 開始使用

把這句話貼給 [Claude Code](https://claude.com/download) 或 [Codex](https://chatgpt.com/download)：

```text
讀 https://github.com/lslabs-studio/open-agent-dashboard 並幫我設定好。
```

AI 會問你想看什麼，幫你接好，然後打開頁面。第一個真實數字通常一分鐘內就到。

**還沒有 Claude 或 Codex？** [在瀏覽器貼上試算表](https://lslabs-studio.github.io/open-agent-dashboard/try/#zh-TW)，十秒就看得到哪些變多、哪些變少。免註冊，手機也能用。

## 為什麼做這個

請 AI 做儀表板，你會拿到一頁很漂亮的範例資料，最後附上一句：「接著填入你的 API key。」

哪一把 key？在哪一頁申請？權限要勾哪個？大部分的儀表板就停在這裡。

OpenAgent Dashboard 把剩下的事教給你的 AI。

| 直接請 AI 做 | 有了 OpenAgent Dashboard |
| --- | --- |
| 「請把 API key 填進 `.env`」 | 打開對的頁面，告訴你按哪個按鈕 |
| 把權限全開的金鑰貼進對話 | 唯讀金鑰從剪貼簿直接進系統的加密儲存區 |
| 範例資料 | 你的數字，而且和來源一起對過 |
| 對話關掉就沒了 | 一個檔案，放在你的電腦裡，每天早上更新 |

## 用起來像這樣

> **你：** 我開一間小咖啡店啦 每天營業額都記在試算表 在這
>
> **AI：** 弄好了，瀏覽器應該已經跳出來。最近 7 天是 86,340 元，比前 7 天少了快 14%，可是來客只少 4%。人差不多都有來，是每個人花得比較少，平均從 292 元掉到 262 元左右。
>
> **你：** 我們刷卡是用 Stripe 可以一起放嗎
>
> **AI：** 可以，大概 3 分鐘。我們要做一把唯讀金鑰，像訪客證，看得到付款紀錄，動不了錢。Stripe 給你那串字的時候按「複製」就好，不要貼到這裡，我直接從剪貼簿讀。
>
> **你：** 啊我五分鐘後要開店了
>
> **AI：** 那別趕在開店前弄。打烊後跟我說「接 Stripe」，我幫你開好頁面。先去忙，生意興隆！

沒有設定精靈，也沒有表單要填。你講，它做，用哪種語言都行。

## 想看什麼就直接說

| 你是 | 可以這樣說 |
| --- | --- |
| 開店的人 | `把 Stripe 收入和我的業績試算表放在同一頁。` |
| 拍影片的人 | `每天早上讓我看最新的 YouTube 影片表現。` |
| 經營網站的人 | `讓我看訪客數，掉兩成就通知我。` |
| 寫軟體的人 | `讓我看專案的下載量、星星數和訪客。` |
| 要交週報的人 | `用我的報表，比較這週和上週。` |
| 記錄生活的人 | `用我的體重和花費試算表做一頁。` |
| 準備出國的人 | `讓我看日圓匯率和大阪的天氣。` |

## 可以接什麼

AI 會先走最省事的那條路，所以大部分的頁面一把金鑰都用不到。

| | |
| --- | --- |
| **不用登入** | YouTube 頻道、任何網站、GitHub、npm、PyPI、Docker Hub、Hugging Face、App Store、Steam、維基百科、Bluesky、Hacker News、天氣、匯率、加密貨幣 |
| **本來就在你電腦裡** | Excel、CSV、Google 試算表、你的 GitHub 專案訪客、你的 Claude Code 與 Codex 用量 |
| **一把唯讀金鑰** | Stripe、Gumroad、Plausible、Cloudflare、YouTube 訂閱數 |
| **Google** | Search Console、Analytics |
| **你的 AI 已有的連接器** | Shopify、Notion、Etsy，以及任何它讀得到的服務 |
| **有 API 的服務** | AI 會去讀文件，[自己寫出來源](skills/dashboard/references/new-source.md) |

試算表照你原本的寫法就能讀：`12/28（一）`、`115/12/28`、`民國115年12月28日`、`NT$1,150`、`3萬`、合併儲存格、上面還有幾行備註都沒關係。

## 數字留在你手上

- **一個檔案，在你的電腦裡。** 沒有帳號、伺服器和追蹤。
- **只讀不寫。** Stripe 的全權限金鑰會直接被擋下。
- **AI 看不到金鑰。** 它只知道連線有沒有成功。
- **每把金鑰只有一個目的地。** 屬於哪個服務，就只送到哪裡。

大約 2,900 行純 Python，零相依套件。[每一行都攤開給你看](skills/dashboard/scripts)。

## 改成你要的樣子

繼續跟它說話就好：「加上我的電子報」「每天早上更新」「業績掉兩成就通知我」「放大給牆上的電視看」「做一份可以列印的報告」。同一組數字也能換上不同的外觀。

![同一組數字的九種外觀](screenshots/views.png)

## 秀給朋友看

分享按鈕會畫出一張圖，看得到這週的起伏，看不到實際金額。圖片附上一段文字，朋友貼給自己的 AI，就能用他的數字做出同樣的一頁。

![只有百分比的分享圖](screenshots/share-zh-TW.png)

## 安裝成 skill

想在每個對話都能用，就裝起來：

**Claude Code**

```
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

**Codex、Cursor 與其他 agent**

```
npx skills add lslabs-studio/open-agent-dashboard
```

## 常見問題

**要錢嗎？** 免費，採 MIT 授權。它跑在你本來就在用的 Claude 或 ChatGPT App 裡。Codex 在 ChatGPT 免費方案就有，Claude Code 從 Pro 方案開始提供。

**會自己更新嗎？** 說一聲「每天早上 8 點更新」，電腦開著就會更新。

**支援哪些語言？** 用什麼語言跟它說話都可以。頁面內建英文、繁體中文、簡體中文和日文，其他語言由你的 AI 現場寫好。

**Instagram、TikTok、X 呢？** 匯出檔案，或請已經登入那些帳號的 AI 助理幫你記成試算表。[做法在這裡](skills/dashboard/references/other-ways.md)。

**怎麼移除？** 跟 AI 說「移除我的 dashboard」，你原本的檔案都還在。

**可以跑在伺服器上嗎？** 有[常駐版](docs/SERVER.zh-TW.md)，附設定頁面，也能把工作交給 Muse、Dots 和 Grok Bot。

## 一起做

一個新來源就是一個小小的 JSON 檔。[寫一個](skills/dashboard/references/new-source.md)，或[告訴我們你缺哪一個](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)。其他說明在 [CONTRIBUTING.md](CONTRIBUTING.md)。

[MIT](LICENSE) · 由 [LS-Labs](https://lslabs.tw/tools/#open-title) 製作 · AI agent 請從 [AGENTS.md](AGENTS.md) 開始 · [字型授權](docs/FONTS.txt)
