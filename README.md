# barca.fm

バルサ好きの二人による FC バルセロナ専門ポッドキャスト「barca.fm」の公式サイトです（Pelican 静的サイト生成）。

---

## ニュースアーカイブ仕様（`content/data/news/`）

`/news/` ページは、以下の **2系統の運用** が同じ一覧に合流できる統一データ形式（`schema_version: 2`）で管理しています。

- **GitHub Actions**（`scripts/fetch_news.py` / `.github/workflows/update-news.yml`）: RSS から毎日自動収集し、自動格付け・クラスタリング付きで即時公開（速さと網羅性担当）
- **Muse（外部エージェント）**: 定期的な裏取りによる確認済み格上げ、誤報の除外、小ネタ・SNS の追加、収録後の使用状況更新を **PR** で提案

### ファイル配置
- `content/data/news/index.json`: 月別アーカイブ目次（公開URL: `/data/news/index.json`）
- `content/data/news/YYYY-MM.json`: 月別ニュース項目リスト（公開URL: `/data/news/YYYY-MM.json`）

### 統一データスキーマ（各項目）

| フィールド | 型 | 説明・許容値 |
| :--- | :--- | :--- |
| `id` | string | 一意な識別子。Actions 由来は URL SHA-1 先頭12桁、Muse 由来は `muse-YYYYMMDD-<slug>` 等を推奨。**既存項目の `id` は変更禁止** |
| `month` | string | `"YYYY-MM"`（`date` の年月と一致させる） |
| `date` | string | `"YYYY-MM-DD"`（ソース公開日・JST） |
| `date_label` | string | 表示用日付（例: `"1/1（金）"`、省略時は自動補完） |
| `time` | string | `"HH:MM"`（時刻不明時は `""` 可） |
| `published_at` | string | ISO 8601 日時（省略時は `YYYY-MM-DDT00:00:00+09:00` 補完） |
| `category` | string | `team`（チーム・試合）／`interview`（会見・発言）／`transfer`（移籍・契約）／`club`（クラブ運営）／`lamasia`（ラ・マシア）／`trivia`（小ネタ・SNS、主に Muse 供給）／`video`（動画） |
| `title` | string | 日本語タイトル |
| `original_title` | string | 原文タイトル（任意） |
| `summary` | string | 日本語要約。背景・現地の反応を含む場合はその旨が分かる形で記述 |
| `reliability` | string | 格付け：`confirmed`（確定）／`reported`（報道）／`rumor`（噂・単独報道）／`unverified`（未検証） |
| `sources` | array | ソースリンク配列（複数可）：`[{"name": "媒体名", "url": "https://...", "lang": "ja\|en\|es"}]` |
| `source` / `url` / `lang` / `translate_url` | string | 後方互換用の代表ソース情報（`sources[0]` と自動同期） |
| `usage` | object | 使用状況：`{"status": "unused" \| "used" \| "skipped", "episode": null \| int}` |
| `verification` | string | 検証状態：`unverified`（未検証）／`verified`（確認済み）／`excluded`（除外） |
| `added_by` | string | 追加元：`actions` ／ `muse` |
| `cluster_id` | string | 同一トピックの共通ID（複数件まとまった場合に付与。単独は `""`） |
| `ai_translated` | bool | Gemini API による日本語要約済みかどうか |

---

### Muse が PR を作成する際のルール

1. **既存項目の `id` は絶対に変更しない**（Actions との突き合わせ・重複防止キー）。
2. **誤報や不要記事の除外は、要素を削除せず `"verification": "excluded"` に変更する**（削除すると再収集で復活するため）。`excluded` の項目は通常表示（`/news/` およびトップページ）では自動的に非表示になります。
3. **保護ルール**: `added_by: "muse"` または `verification: "verified"` / `"excluded"` の項目は、Actions の再収集時に**上書き・重複追加・自動翻訳・上限カット削除されません**（`id` および全 `sources[*].url` を正規化して突き合わせ）。
4. **新規項目の追加**: 該当月の `content/data/news/YYYY-MM.json` の `items` に追加してください。`"added_by": "muse"` を指定し、`id` は `muse-YYYYMMDD-<slug>` 形式など既存と重複しない値にしてください。
5. **収録後の使用状況更新**:
   ```json
   "usage": {
     "status": "used",
     "episode": 75
   }
   ```
   見送る場合は `"status": "skipped", "episode": null` とします。
6. **PR 前のバリデーション（推奨）**:
   ```bash
   python3 scripts/fetch_news.py --validate
   ```
   `index.json` や各月ファイルの `count` を再同期したい場合（正規化・クラスタリングのみ、ネットワーク通信なし）は以下を実行できます：
   ```bash
   python3 scripts/fetch_news.py --normalize-only
   ```

---

### 自動格付けルール（Actions）

`scripts/fetch_news.py` は `added_by: "actions"` かつ未保護の項目に対して以下を自動付与します。

1. ソースがクラブ公式ドメイン（`fcbarcelona.com` / `fcbarcelona.jp` 等）または公式媒体 → `confirmed`（確定）
2. 同一トピックを異なる2媒体以上が報道（クラスタ内または `sources` 内）→ `reported`（報道）
3. 単独媒体のみ → `rumor`（噂・単独報道）
4. 上記で判定できないもの（URL・媒体名欠落等）→ `unverified`（未検証）

※別媒体・別URLの同一トピック記事は削除せず保持し、`/news/` 上で「関連報道」としてクラスタ表示します。

---

### 収録者向け：Show Notes ピックモード（管理用・通常非表示）

- 一般閲覧者向けの通常表示（`/news/`）では、制作管理用のラベル（`確認済み／未検証`・`確定／報道／噂・単独報道`・`第◯回で使用／見送り`）および絞り込みトグル（`確認済みのみ`・`未使用のみ`）、ピック用チェックボックス・ボタンは**一切表示されません**（カテゴリ・月アーカイブ・関連報道クラスタのみ表示）。
- 収録時は **`/news/?pick=1`** で開くと、以下の収録者向け UI が動的に表示されます：
  - 各記事の検証状態・格付け・使用状況バッジ（`確認済み` は緑で強調）
  - 「確認済みのみ」「未使用のみ」絞り込みトグル
  - 複数選択チェックボックスと下部操作バー
- 複数項目を選んで「Show Notes 下書きを生成」を押すと、`### ピッチ外の出来事` / `### その他ニュース＆噂` / `### 情報ソース` 形式の Markdown をブラウザ上で生成してコピーできます。選択した記事 ID 一覧も表示されるため、収録後の `usage` 更新依頼にそのまま使えます。
