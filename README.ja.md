<div align="center">

<img src="screenshots/logo.svg" height="64" width="64" alt="">

# OpenAgent Dashboard

**AIにリンクを1つ渡すと、自分の数字が1ページになる。**

売上、動画、サイトの訪問者、何年もつけてきたあの表。<br>Claude や Codex がデータを探し、一緒につないで、ページに仕上げます。

[![MITライセンス](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE) ![Claude Code と Codex に対応](https://img.shields.io/badge/works_with-Claude_Code_%C2%B7_Codex-2563eb) ![25種類の取得元を内蔵](https://img.shields.io/badge/sources-25_built_in-2563eb) ![依存パッケージなし](https://img.shields.io/badge/dependencies-0-2563eb)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語**

[**ブラウザで試す**](https://lslabs-studio.github.io/open-agent-dashboard/try/#ja) · [はじめかた](#はじめかた) · [つなげるもの](#つなげるもの) · [よくある質問](#よくある質問)

</div>

![売上が16%増、店舗売上が7.1%減と書かれた1枚のページ。数字ごとに折れ線が付いている](screenshots/today-ja.png)

## はじめかた

[Claude Code](https://claude.com/download) か [Codex](https://chatgpt.com/download) に、これを貼り付けます。

```text
https://github.com/lslabs-studio/open-agent-dashboard を読んで、セットアップしてください。
```

AIが見たい数字を聞いて、つないで、ページを開きます。最初の本物の数字は、たいてい1分以内に出ます。

**Claude も Codex もまだなら、** [ブラウザに表を貼り付けてみてください](https://lslabs-studio.github.io/open-agent-dashboard/try/#ja)。何が増えて何が減ったか、10秒でわかります。登録はいりません。スマートフォンでも使えます。

## なぜ作ったか

AIにダッシュボードを頼むと、見本データの入ったきれいなページが出てきます。そして最後に一言。「次に API キーを設定してください」。

どのキーを？ どの画面で？ 権限はどれを？ たいていのダッシュボードは、ここで止まります。

その先をAIに教えるのが OpenAgent Dashboard です。

| ふつうに頼むと | OpenAgent Dashboard なら |
| --- | --- |
| 「`.env` に API キーを書いてください」 | 正しい画面を開いて、押すボタンを教える |
| 全権限のキーをチャットに貼る | 読み取り専用のキーが、クリップボードからパソコンの暗号化された保管場所へ直接入る |
| 見本データ | 自分の数字。取得元と一緒に確かめたもの |
| チャットを閉じたら終わり | パソコンの中の1ファイル。毎朝新しくなる |

## こんなふうに進みます

> **あなた：** 小さなカフェをやってます。毎日の売上を表につけていて、ここにあります
>
> **AI：** すぐページになりました。この7日間の売上は43万1,700円で、その前の7日間より約14%少なめでした。来客数は約4%減なので、1人あたりの金額が下がったのが大きいです（約1,460円→約1,310円）。
>
> **あなた：** カードはStripeを使ってるんですけど、それも入れられますか？
>
> **AI：** 入れられます。3分くらいです。見学者用の入館証のような、見るだけのキーを1つ作ります。支払いは見えますが、お金は動かせません。キーができたらコピーだけして「コピーした」と教えてください。こちらでそのまま読み取ります。
>
> **あなた：** あ、あと5分で開店だ。手短にお願いします
>
> **AI：** では、Stripeは閉店後にしましょう。落ち着いたら「Stripeの続き」と送ってください。今日もいい日になりますように。

設定画面も入力フォームもありません。話せば進みます。何語でも大丈夫です。

## 見たいものを、そのまま言う

| こんな人 | こう言えば |
| --- | --- |
| お店をやっている | `Stripeの売上と売上表を1ページで見たい。` |
| 動画を作っている | `新しいYouTube動画の調子を毎朝見たい。` |
| サイトを運営している | `訪問者数を見せて。2割減ったら教えて。` |
| ソフトを作っている | `プロジェクトのダウンロード数とスターと訪問者を見たい。` |
| 週報を書いている | `報告用の表で、今週と先週を比べて。` |
| 自分の記録をつけている | `体重と支出の表から1ページ作って。` |
| 旅行の準備中 | `ウォンのレートとソウルの天気を見たい。` |

## つなげるもの

AIはいちばん楽な方法から試します。だから、ほとんどのページはキーなしで作れます。

| | |
| --- | --- |
| **ログイン不要** | YouTubeチャンネル、あらゆるサイト、GitHub、npm、PyPI、Docker Hub、Hugging Face、App Store、Steam、Wikipedia、Bluesky、Hacker News、天気、為替、暗号資産 |
| **もうパソコンにあるもの** | Excel、CSV、Googleスプレッドシート、自分のGitHubプロジェクトの訪問者、Claude Code と Codex の使用量 |
| **読み取り専用のキー1本** | Stripe、Gumroad、Plausible、Cloudflare、YouTubeの登録者数 |
| **Google** | Search Console、Analytics |
| **AIがすでに持っているコネクター** | Shopify、Notion、Etsy など、AIが読めるものなら何でも |
| **APIのあるサービス** | AIが資料を読んで、[取得元を自分で書きます](skills/dashboard/references/new-source.md) |

表は、いつもの書き方のまま読めます。`12/28(月)`、`令和8年12月28日`、`¥1,150`、`3万`、結合セル、上に書いたメモがあっても大丈夫です。

## 数字は手元に

- **パソコンの中の1ファイル。** アカウントもサーバーも追跡もありません。
- **読み取り専用。** Stripe の全権限キーは、その場で断ります。
- **AIにキーは見えません。** わかるのは、つながったかどうかだけです。
- **キーの行き先は1つだけ。** そのサービス以外には送りません。

素の Python で約2,900行、依存パッケージはゼロ。[すべてここで読めます](skills/dashboard/scripts)。

## 好きな形に

あとは話しかけるだけです。「メルマガも足して」「毎朝更新して」「売上が2割落ちたら教えて」「壁のテレビ用に大きくして」「印刷できる報告書にして」。同じ数字のまま、見た目を変えることもできます。

![同じ数字の9種類の見た目](screenshots/views.png)

## 見せびらかす

シェアボタンを押すと、1週間の動きが1枚の画像になります。実際の金額は載りません。一緒に付いてくる文章を友だちが自分のAIに貼れば、友だちの数字で同じページができます。

![割合だけが載ったシェア画像](screenshots/share-ja.png)

## スキルとして入れる

どのチャットでも使えるようにするには：

**Claude Code**

```
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

**Codex、Cursor、そのほかのエージェント**

```
npx skills add lslabs-studio/open-agent-dashboard
```

## よくある質問

**無料ですか？** 無料です。MITライセンスで公開しています。いつもの Claude や ChatGPT のアプリの中で動きます。Codex は ChatGPT の無料プランでも使え、Claude Code は Pro プランから使えます。

**自動で更新されますか？** 「毎朝8時に更新して」と言えば、パソコンがついているときに更新します。

**何語に対応していますか？** 何語で話しかけても大丈夫です。ページは英語、繁体字中国語、簡体字中国語、日本語を内蔵し、それ以外はAIがその場で書きます。

**Instagram、TikTok、X は？** ファイルに書き出すか、ログイン済みのAIアシスタントに表をつけてもらいます。[やり方はこちら](skills/dashboard/references/other-ways.md)。

**やめるときは？** AIに「ダッシュボードを消して」と言ってください。元のファイルはそのまま残ります。

**サーバーで動かせますか？** 設定画面が付いた[常時稼働版](docs/SERVER.ja.md)があります。Muse、Dots、Grok Bot に作業を任せることもできます。

## 参加する

新しい取得元は、小さな JSON ファイル1つです。[書いてみる](skills/dashboard/references/new-source.md)か、[ほしいものを教えてください](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)。そのほかは [CONTRIBUTING.md](CONTRIBUTING.md) に。

[MIT](LICENSE) · [LS-Labs](https://lslabs.tw/en/tools/#open-title) 製作 · AIエージェントは [AGENTS.md](AGENTS.md) から · [フォントのライセンス](docs/FONTS.txt)
