# ポッドキャストエピソード更新手順

このドキュメントは、Geminiと協力してポッドキャストのエピソードを更新するための手順をまとめたものです。
回答は指定が無い限り日本語でお願いします。

---

## 基本的な更新フロー

1.  **ユーザーからの情報提供**: ユーザーは、新しいエピソードの元ネタをテキストで提供します。
2.  **Geminiによるファイル作成**: 提供された情報に基づき、Geminiは`content/`ディレクトリの最新エピソード番号を確認し、次の番号で新しいMarkdownファイル（例: `52.md`）を作成します。
    *   **Show Notesの構成ルール**: ポッドキャストで話しやすいように、ファイルのメインコンテンツは以下のセクション順で構成してください。
        1.  **試合結果**（直近の試合の詳細）
        2.  **ピッチ外の出来事**（戦術的・心理的な話題、選手・監督の動向など）
        3.  **その他ニュース＆噂**（移籍、インフラ、ライバルチームの動向など）

作業全体の流れについては、 `WORKFLOW.md` を参照してください。

---

## チーム状況ページ（日程・負傷者・移籍噂）の更新

トップページの「チーム最新状況」サマリーカードと、以下の固定ページ3種、および機械読取用データ（`/data/team_status.json`）は `content/data/team_status.json` で一元管理されています。

*   `/schedule/`（試合日程・結果・日本での視聴先ガイド）
*   `/injuries/`（負傷者・出場停止情報）
*   `/transfers/`（移籍情報・噂）
*   `/data/team_status.json`（公開JSONデータ）

ビルド時には `sitemap.xml` / `robots.txt` / `llms.txt` も自動生成されます。

### 更新手順
1. `content/data/team_status.json` の該当項目（`schedule.upcoming` / `schedule.results` / `injuries` / `transfers` / `broadcasts`）を更新し、`updated_at`（最終更新日）を書き換えます。
   - 試合結果に紐づくポッドキャスト回がある場合は `episode` にエピソード番号（例: `"74"`）を指定すると、自動で該当エピソードへのリンクが表示されます。
2. `python3 -m json.tool content/data/team_status.json > /dev/null` でJSONの構文チェックを行います。
3. ローカルでビルド・表示確認後、変更をコミット・push して公開サイトに反映します。

---

## ニュース＆会見まとめ（`/news/`）の自動収集

*   `/news/` ページは `content/data/news/index.json` および月別ファイル（`content/data/news/YYYY-MM.json`）から生成されます（初期表示は最新月のみ静的HTML出力、過去月はオンデマンド読み込み）。
*   収集・分類スクリプト: `scripts/fetch_news.py`（Python 3.12 標準ライブラリのみ）
*   自動実行ワークフロー: `.github/workflows/update-news.yml`（毎日1回・朝7時JST＋手動実行）
*   英語・スペイン語の会見・現地報道を自動で日本語見出し＆1〜2行要約にする場合は、GitHub リポジトリの `Settings > Secrets and variables > Actions` に `GEMINI_API_KEY` を登録してください（未設定でもエラーにならず、元タイトル＋Google翻訳リンク付きで動作します）。モデルを変更したい場合は Variables に `GEMINI_MODEL`（既定: `gemini-3.5-flash-lite`）を設定できます。

---

## 開発サーバーの起動

ローカルで開発サーバーを起動するには、以下の手順を実行します。

1.  仮想環境をアクティブにします。
    ```bash
    source venv/bin/activate
    ```
2.  開発サーバーを起動します。
    ```bash
    make devserver
    ```
    サーバーは `http://localhost:8000` で利用可能になります。
