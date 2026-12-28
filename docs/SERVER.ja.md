# <img src="../screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

このページは**常時稼働版**の説明です。ローカルサーバーとWeb設定画面があります。多くの方には、AIにリンクを渡すだけの[かんたんな版](../README.ja.md)が向いています。

[LS-Labs のツール一覧](https://lslabs.tw/ja/tools/#open-title)

[English](SERVER.md) · [繁體中文](SERVER.zh-TW.md) · [简体中文](SERVER.zh-CN.md) · **日本語**

**ひとこと書くだけで、自動で更新されるダッシュボードができます。** 自分のパソコンで動き、アカウント登録も API キーもなしで始められます。

![文章を入力すると、Wikipedia の28日分の閲覧数がダッシュボードに表示される](../screenshots/first-dashboard-ja.gif)

*Wikipedia の公開データを使った実際の操作画面です。*

## はじめかた

**Windows**

1. [ZIP をダウンロード](https://github.com/lslabs-studio/open-agent-dashboard/archive/refs/heads/main.zip)し、右クリックして「すべて展開」を選びます。
2. 展開したフォルダーを開き、**OpenAgentDashboard.cmd** をダブルクリックします。Windows の警告が出たら「詳細情報」から「実行」を選びます。
3. 初回は [uv](https://docs.astral.sh/uv/) で Python を準備します。uv がない場合は、確認してからインストールします。準備が終わるとブラウザでスタート画面が開きます。

**macOS と Linux**

[uv](https://docs.astral.sh/uv/getting-started/installation/) を入れてから、次を実行します。

```sh
git clone https://github.com/lslabs-studio/open-agent-dashboard.git
cd open-agent-dashboard
sh start.sh
```

**まず見てみたい方へ** [サンプルギャラリーをダウンロード](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)して開いてください。HTML ファイル1つで、インストールは不要です。数値はサンプルです。

## 書き方の例

次の例はログイン不要で、すぐに数字が出ます。日本語、英語、中国語で書けます。

| 知りたいこと | 入力例 |
| --- | --- |
| 話題への関心 | `ウィキペディアの「コーヒー」と「紅茶」の閲覧数を見る` |
| パッケージの伸び | `毎週月曜9時に react と vue の npm ダウンロード数を比較` |
| Python パッケージの状況 | `pandas の PyPI ダウンロード数` |
| オープンソースの状況 | `astral-sh/uv のスター数とフォーク数` |

Wikipedia、npm、PyPI は作成した時点で最大60日分の履歴を表示します。GitHub は現在の合計しか公開していないため、推移は作成した日から記録します。

あとから Google 検索、Google アナリティクス、Instagram、Facebook、Threads、X もつなげられます。設定はソースごとに1ページで、必要なものを最初に示します。アカウントをつなぎたくない場合は、書き出した CSV も使えます。

## 知っておきたいこと

- **データは手元に残ります。** ボード、数値、暗号化したキーは、パソコンのフォルダーに保存します。通信するのは指定したソースだけです。利用状況の収集はなく、OpenAgent のアカウントも要りません。
- **更新にはパソコンの起動が必要です。** ブラウザは閉じてかまいません。スリープ中は止まり、復帰後に追いつきます。
- **ないデータは補いません。** 推定値で埋めることはありません。追跡できないものはそう伝え、できるものを示します。
- **いつでも変更できます。** ボードの設定で、停止、名前や時刻の変更、削除ができます。同意なしにアカウントをつなぐことはありません。
- **共有。** ボードのリンクは自分のパソコンでだけ開けます。数値を見せるには CSV を書き出すか、Weekly Brief を PDF に印刷します。デザインだけを渡すなら、レイアウトを JSON で書き出せます。

## 同じ数字を9つの見せ方で

データはそのままで、いつでも切り替えられます。画像を押すと、そのレイアウトのサンプルをダウンロードできます。

| [![Growth Pulse](../screenshots/growth-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)<br>**Growth Pulse** · 成長サマリー | [![Traffic Lens](../screenshots/analytics-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)<br>**Traffic Lens** · アクセス分析 | [![Signal Desk](../screenshots/signal-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)<br>**Signal Desk** · モニタリング |
| --- | --- | --- |
| [![Agent Flow](../screenshots/flow-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)<br>**Agent Flow** · 連携フロー | [![Weekly Brief](../screenshots/journal-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)<br>**Weekly Brief** · 印刷できる週報 | [![Activity Grid](../screenshots/calendar-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)<br>**Activity Grid** · 日別分布 |
| [![Rank Board](../screenshots/rank-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)<br>**Rank Board** · ランキング | [![Delta Explorer](../screenshots/changes-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)<br>**Delta Explorer** · 増減の内訳 | [![Metric Wall](../screenshots/wall-ja.png)](https://github.com/lslabs-studio/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)<br>**Metric Wall** · 全画面 |

24種類のパネルセットも組み合わせられます。[レイアウトとパネルの一覧](TEMPLATES.md) · [フロントエンドの編集](FRONTEND.md)

## 手持ちのエージェントと使う

> 毎日8時に Muse で Instagram、Grok Bot で X、Dots で Threads の閲覧数を見て、前週より20%下がったら知らせて。

| ソース | 更新のしかた | 承認すること |
| --- | --- | --- |
| Wikipedia、npm、PyPI、公開 GitHub | ローカルサービスが読み取り | なし |
| Search Console、Google アナリティクス | ローカルサービスが読み取り | Google の読み取り権限とプロパティ |
| Muse、Dots | ローカルサービスが依頼を送り、返信を確認 | 本人の Gmail（メールボックス全体の読み取りを含む） |
| Grok Bot | 用意された依頼を Grok アプリで自分で送信 | 非公開の Drive フォルダーか GitHub リポジトリ |
| 自作のローカルエージェント | 簡単な [HTTP 仕様](AGENTS-AND-DATA.md) | ペアリングキー |

公開ソースは実際のデータで確認しました。Google、Muse、Dots、Grok Bot は模擬の返信だけで確認しています。読み取れる範囲はアカウントによって異なります。Grok Bot の定期実行は、Grok アプリでも停止してください。[エージェントの詳細](PERSONAL-AGENTS.md) · [Google の設定](GOOGLE.md)

## 開発者向け

同じ仕組みを CLI と MCP サーバーからも使えます。

```sh
uv run --frozen open_agent_dashboard.py automate "react の npm ダウンロード数"
uv run --frozen open_agent_dashboard.py config
```

1行目はボードを作り、専用リンクを表示します。2行目は MCP の設定例を表示します。アシスタントに追加すると `dashboard_propose`、`dashboard_automate`、`dashboard_read_board` を使えます。会話を閉じても更新が続くよう、サービスは別に起動してください。

使うのは Python 標準ライブラリと `cryptography`、`httpx`、`mcp`、`tzdata` だけです。ビルド工程、フレームワーク、データベースサーバーはありません。

[CLI と指標の定義](OPERATIONS.md) · [エージェント向けガイド](SERVER-AGENT.md) · [検証した内容](VALIDATION.md) · [インストールと更新](SERVER-START.md)

## 参加する

[伝わらなかった文章](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)や[うまくいかなかったこと](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=bug.yml)を教えてください。公開ソースや言語の追加は、最初の貢献に向いています。[参加方法](../CONTRIBUTING.md)

開発は **LS-Labs**。詳しい資料は主に繁体字中国語です。コードは [MIT ライセンス](../LICENSE)です。著作権表示を残せば、自由に利用、変更、再配布できます。同梱フォントには[個別のライセンス](FONTS.txt)が適用されます。
