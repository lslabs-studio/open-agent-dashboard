# OpenAgent Dashboard

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語**

パソコン上の AI アシスタントと [Dashboard スキル](skills/dashboard/SKILL.md) を使い、表計算ファイルや指定したデータから 1 ページの HTML ダッシュボードを作れます。日付や通貨を読み取り、前の期間と比較し、データがない日を表示します。保存したページはオフラインでも開けます。

[表を使ってオフラインで試す](docs/try/index.html#ja) · [はじめかた](#はじめかた) · [25 種類の取得設定](skills/dashboard/sources) · [常駐版](docs/SERVER.ja.md)

![サンプルデータで表示した売上と来客数の推移](screenshots/today-ja.png)

## はじめかた

**手元の表で試すには**、GitHub の [index.html](docs/try/index.html#ja) で **Download raw file** を選びます。保存したファイルをブラウザで開き、見出し、日付、数値を含む表を貼り付けてください。Python のインストールや AI へのログイン、表のアップロードは不要です。このページは自動更新されません。

**スキルを使うには**、パソコンで Python 3.9 以上を実行できる Claude Code または Codex に、次の文を送ります。

```text
https://github.com/lslabs-studio/open-agent-dashboard を読み、Dashboard スキルで直近の締め済み 7 日間とその前の 7 日間の売上を比較してください。まず表を受け取り、両方の期間の日付を示してください。
```

**サンプルを見るには**、展開したプロジェクトのフォルダーで次のコマンドを実行します。架空の数字で作ったページの保存先が表示されます。使うのは Python の標準ライブラリだけです。必要に応じて `python3` と入力してください。この例は独立したプレビューを作成するため、`read` には表示されません。

```sh
python skills/dashboard/scripts/oad.py example shop --lang ja --no-open
```

## つなげるもの

| データ | 確認すること |
| --- | --- |
| CSV、XLSX、共有された Google スプレッドシート | 日付の順序、単位、最初の合計を元の表と照合します。公開リンクを知っている他の人が表を読める場合があります。 |
| GitHub のスター、パッケージのダウンロード数、公開動画など | 取得範囲と履歴はサービスによって異なります。サイトの接続確認では訪問者数は取得できません。 |
| Stripe、Plausible、Cloudflare などのアカウント | 各サービスで必要な読み取り権限だけを付与します。スクリプトがすべての権限を検証できるわけではありません。Stripe は通貨ごとに `currency=USD` のように指定して追加します。 |
| Google Analytics、Search Console | [サービスアカウントの設定](skills/dashboard/references/google.md)では、スキルを実行する Python 環境に `cryptography` が必要です。 |
| アシスタントの既存のコネクターやエクスポートしたデータ | [日々の数字を渡します](skills/dashboard/references/other-ways.md)。更新には取得元かアシスタントから新しいデータを渡す必要があります。 |

[25 種類の取得設定](skills/dashboard/sources)にはデータの形式が定義されています。オフラインテストだけでは、各サービスに実際に接続できることは確認できません。最初の数値は元のデータと照合してください。売上合計に含まれるカード決済額は、合算せず別々に表示します。比較は日単位なので、個々の取引の確認には元のファイルも残してください。

## ファイルとアカウントの権限

初期設定ではダッシュボードは `~/Dashboards`、作業用データは `~/.open-agent-dashboard/skill` に保存されます。HTML には実際の数字が含まれます。共有用の画像も投稿前に確認してください。アシスタントが読み取った数値は会話履歴に残る可能性があります。

クリップボード経由でキーを渡すと、チャットに貼り付けずに済みます。同じアカウントで動くプログラムはファイルやクリップボードを読めるため、信頼できる環境で使ってください。Windows では DPAPI、macOS ではキーチェーン、Linux では Secret Service と `secret-tool` を使います。保護された保存先が使えないときは保存を拒否します。Windows 以外で `OAD_KEYS=file` を明示した場合に限り、本人だけが読める**暗号化されていないファイル**に保存できます。

自動更新にはスケジュールの登録許可と稼働中のパソコンが必要です。スキルの `schedule --off` で停止できます。日本語、英語、繁体字中国語、簡体字中国語を標準で用意しています。

## インストールと開発への参加

**バージョン** · このコードのスキル 1.0.1 と常時稼働版 0.6.1 はいずれも未公開の候補版です。次のマーケットプレイスの操作では公開版を使います。今回の変更を試すには手元のファイルを使ってください。

Claude Code ではプロジェクトのマーケットプレイスからインストールできます。

```text
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

手動でインストールするには、[skills/dashboard](skills/dashboard) をアシスタントのローカルの skills フォルダーにコピーします。`python scripts/pack_skill.py OpenAgentDashboard-Skill.zip` を実行すると、サーバー、画面キャプチャ、ギャラリーの画像とフォントを含まないプラグインを作れます。

[常駐版](docs/SERVER.ja.md)には Web 設定画面、SQLite、MCP ブリッジ、Python 3.11 以上で動く依存パッケージがあります。ルートの Python プロジェクトをインストールすると、この常駐版が入ります。データの取得設定とスケジュールはスキルとは別です。個人向けエージェントとの連携は実験段階で、模擬応答のみでテストしています。

[安全性とバックアップ](SECURITY.md) · [取得設定の追加](CONTRIBUTING.md) · [検証記録](docs/VALIDATION.md) · [MIT](LICENSE) · [フォントのライセンス](docs/FONTS.txt) · [LS-Labs](https://lslabs.tw/ja/tools/#open-title)
