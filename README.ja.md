# <img src="screenshots/logo.svg" height="32" width="32" alt=""> OpenAgent Dashboard

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語**

**同じデータを、9通りのダッシュボードで。** カレンダーでアクセスが落ちた日を見つけ、前週との差を調べて、週報を1枚にまとめられます。HTML ファイルを1つ開くだけで体験できます。毎日更新したい場合は、追跡したい項目をエージェントに伝えてアカウントを接続します。

**[テンプレート集をダウンロード](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)** · [フロントエンド版](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip) · [ローカルアプリ一式](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-v0.6.0.zip) · [リリース情報](https://github.com/Wenqing950519/open-agent-dashboard/releases/tag/v0.6.0)

| [![成長サマリー](screenshots/growth-ja.png)](screenshots/growth-ja.png)<br>**[Growth Pulse](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-GrowthPulse.html)** · 成長サマリー | [![アクセス分析](screenshots/analytics-ja.png)](screenshots/analytics-ja.png)<br>**[Traffic Lens](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-TrafficLens.html)** · アクセス分析 | [![モニタリング](screenshots/signal-ja.png)](screenshots/signal-ja.png)<br>**[Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html)** · モニタリング |
| --- | --- | --- |
| [![連携フロー](screenshots/flow-ja.png)](screenshots/flow-ja.png)<br>**[Agent Flow](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-AgentFlow.html)** · 連携フロー | [![週次レポート](screenshots/journal-ja.png)](screenshots/journal-ja.png)<br>**[Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html)** · 週次レポート | [![日別分布](screenshots/calendar-ja.png)](screenshots/calendar-ja.png)<br>**[Activity Grid](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-ActivityGrid.html)** · 日別分布 |
| [![指標ランキング](screenshots/rank-ja.png)](screenshots/rank-ja.png)<br>**[Rank Board](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-RankBoard.html)** · 指標ランキング | [![増減の内訳](screenshots/changes-ja.png)](screenshots/changes-ja.png)<br>**[Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html)** · 増減の内訳 | [![指標モニター](screenshots/wall-ja.png)](screenshots/wall-ja.png)<br>**[Metric Wall](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-MetricWall.html)** · 指標モニター |

画像をクリックすると拡大できます。英語のテンプレート名から各 HTML をダウンロードできます。初回は右上の言語メニューで **日本語** を選んでください。全画面で共通のサンプルデータを使っています。[PC での表示](screenshots/gallery-ja.png) · [スマートフォンでの表示](screenshots/gallery-ja-mobile.png) · [参考にしたプロジェクト](docs/TEMPLATES.md)

## ブラウザだけで試す

**表示を切り替える。** [テンプレート集](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Templates.html)をブラウザで開き、デザインを選んで「このデータで試す」を押します。スマートフォンでは先に「プレビューと並べ替え」を開きます。「次のデザイン」で指標やパネルを保ったまま別の画面に切り替えられます。Esc キーで編集に戻ります。

**組み合わせて共有する。** **18種類のパネル**で構成された **24セット** から、最大4セットを選びます。順序や幅を変えたり、不要なパネルを隠したりできます。「書き出す」で保存した JSON を別のボードで読み込めます。指標の値、認証情報、実行予定は含まれません。

**フロントエンドを見る。** [フロントエンド版](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Frontend.zip)を展開して `index.html` を開きます。HTML、CSS、JavaScript、フォント、サンプルデータ、9種類のレイアウト設定が入っています。ソースから作り直すには `uv run --frozen preview.py` を実行します。[利用ガイド](docs/FRONTEND.md)

## エージェントに選択を任せる

> 毎朝8時に検索クリック数と Instagram、X の閲覧数を比較し、前週から20%以上減った場合だけ通知する。

[サンプル](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-Preview.html)では、検索クリック数が9,263回から6,674回に **27.95% 減少** しています。[Delta Explorer](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-DeltaExplorer.html) で差が大きい日を調べ、[Signal Desk](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-SignalDesk.html) で欠測を確認し、[Weekly Brief](https://github.com/Wenqing950519/open-agent-dashboard/releases/download/v0.6.0/OpenAgentDashboard-WeeklyBrief.html) で週報を印刷できます。Agent Flow の質問欄はローカルのルールに従って回答します。

指定がなければ、レイアウトは自動で決まります。指定する場合の入力例は `Track IG views every day at 8, use Weekly Brief style` です。表示の変更でアカウントの権限が増えることはありません。閲覧者の設定はブラウザに保存され、所有者は共有の初期設定を変更できます。

## 自分のデータを使う

Windows では [uv](https://docs.astral.sh/uv/) をインストールして [OpenAgentDashboard.cmd](OpenAgentDashboard.cmd) をダブルクリックします。初回は依存パッケージを取得するためネット接続が必要です。スタート画面とボードは右上の地球アイコンから4言語に切り替えられます。**認証の画面は繁体字中国語です。** ボードのロゴかサイドバーの「新しいボード」でスタート画面に戻れます。 追跡の依頼には英語または中国語を使ってください。

1. **確認したいことを伝える。** 指標、頻度、通知条件を入力すると、担当のエージェントが提案されます。
2. **アカウントを接続する。** 分担を確認し、データ取得と通知に必要なアクセスを許可します。
3. **タブを閉じる。** PC がスリープに入らず、ローカルサービスが動いていれば、定期処理は続きます。通知先は Telegram またはローカルファイルを選べます。

まず実際のデータで試すには、プロジェクトのフォルダで次のコマンドを実行します。公開 GitHub リポジトリに API キーは不要です。履歴は初回の取得から始まります。出力された専用リンクは公開しないでください。

```sh
uv run --frozen open_agent_dashboard.py automate "Every day at 08:00, track GitHub octocat/Hello-World stars and forks."
```

## データの取得方法

| 取得元 | 実行方法 | 必要な確認 |
| --- | --- | --- |
| Muse、Dots | ローカルサービスから定期的に依頼し、返信を確認 | Gmail、送信先、利用目的 |
| Grok Bot | 事前入力された試行と定期実行の依頼を公式アプリで送信 | 非公開の Drive フォルダまたは GitHub リポジトリ |
| Search Console、GA4 | 指定したプロパティを定期的に読み取り | Google の読み取り権限とプロパティ |
| 公開 GitHub | 毎日のスナップショット | リポジトリ名 |

**v0.6.0** では3つのエージェントの連携を模擬データで検証しました。実際に使える機能は各サービスとアカウントの権限に依存します。Gmail は送信とメールボックス全体の読み取り権限を求めます。Grok Bot の定期実行は公式アプリで停止してください。[接続の詳細](docs/PERSONAL-AGENTS.md) · [Google の設定](docs/GOOGLE.md)

## CLI と MCP

`dashboard_propose` で分担を確認し、`dashboard_automate` で作成、`dashboard_read_board` で結果を取得します。`uv run --frozen open_agent_dashboard.py config` で設定例を表示し、信頼できるローカルの MCP クライアントに追加します。専用リンク、トークン、データディレクトリは共有しないでください。

[インストールと更新](START-HERE.md) · [エージェント向けガイド](skills/open-agent-dashboard/SKILL.md) · [データソースの追加](docs/AGENTS-AND-DATA.md) · [検証記録](docs/VALIDATION.md)

開発は **LS-Labs**。詳しい技術資料は主に繁体字中国語です。プロジェクト全体のオープンソースライセンスは未指定です。[フォントのライセンス](docs/FONTS.txt) · [紹介用素材](docs/SHARING.md)
