# 人・開発ツールとの接続契約 v1

## 静的検査

`tools/project_check.py` は Git ルートを明示し、追跡済み・未追跡（標準の Git ignore を尊重）ファイルのうち対象のテキストだけを検査する。ネットワーク・製品ビルド・SDK 起動・コード実行・ファイル書き換え・管理者操作・通信はしない。通常の Git コマンド（root とファイル一覧）以外の対象プロジェクトの処理は呼び出さない。

```powershell
python tools/project_check.py --root 'C:/path/to/product'
python tools/project_check.py --root 'C:/path/to/product' --format json
python tests/check_standards.py
```

既存製品の作業コピーで実行する。開発の前後で評価結果と Git 差分を別途保存する。CLI 自体に書き込み先はないため JSON 保存は利用者が専用フォルダーを指定して行う。リポジトリに上書き保存しない。出力はローカルの評価用であり、外部送信には適さない。

| 検査ID | 内容 | 判定 |
| --- | --- | --- |
| DS001 / DS002 | README / LICENSE、または COPYING 等の候補有無 | 注意 |
| DS003 / DS004 | C# 製品に .editorconfig / Directory.Build.props が無い | 注意（製品固有構成で代替可） |
| DS005 | workflow 内の明確な第三者 Action 参照が完全 SHA 等で固定されていない | release 名の workflow は失敗、その他は注意 |
| DS006 | 明確な draft:false／自動公開に見える記述 | release 名の workflow は失敗、その他は注意 |
| DS007 | 個人 PC の固定パスに見えるコード | 注意（元の文字列は出力しない） |
| DS008 | CSJ 宣言コメントの既知形式と異なる行 | 注意（簡易構文検査だけ） |
| DS009 | 私有鍵 PEM ヘッダーに見える行 | 失敗（内容は出力しない、試験フィクスチャも要確認） |
| DS010 | Nullable を明示的に無効化した C# プロジェクト設定 | 注意（既存の意図的例外を確認） |
| DS011 | 解析できないファイル（リンク、非 UTF-8、長さ上限など） | 注意・未検証 |

完全 SHA の存在・出所確認、動的 YAML 式、release trigger/draft の意味解析、secret の網羅検出、C# 構文・型・CSJ 宣言対応やバイナリ検査は手動／製品テストが必要。文字列や YAML を完全な構文解析器では読まないため誤判定もあり得る。一件の疑いを理由に自動消去・自動置換しない。

検査上限: 最大3,000候補、テキスト1 MiB/件、合計32 MiB、最大500件所見。生成／依存／テンプレートなど明示した場所は対象外。候補が読み込めない／上限に達した場合は、結果を PASS としない。信頼済みのローカル作業コピーが対象であり、敵対的な同時ファイル変更に対する完全なサンドボックスではない。

## YMMDevStudio 等との接続（後続作業）

既存の開発環境管理・受入 CLI の終了コードに対応できる最小形式を使う。専用の Run ID、証跡 JSON/Markdown、既存の手動受入 Stage の記録や判定は開発ツール側が管理する。この小さい CLI に既存製品の管理機能を持ち込まない。コードの自動実行も要求しない。

```json
{
  "schemaVersion": 1,
  "checker": "DevelopmentSupport.StaticPolicy",
  "scope": "static-policy",
  "outcome": "PARTIAL",
  "exitCode": 2,
  "counts": {"candidates": 4, "scanned": 4, "skipped": 0, "errors": 0, "warnings": 1},
  "findings": [{"ruleId":"DS008","severity":"warning","path":"src/Example.cs","line":4,"message":"CSJ marker requires manual inspection."}]
}
```

- exit code: 0 PASS（静的対象のみ）／1 FAIL／2 PARTIAL／3 BLOCKED／4 UNVERIFIED／64 usage／130 cancelled。部分合格を製品の合格に昇格しない。非ゼロを一括で成功に変換しない。
- 呼び出し元は標準出力（単一 JSON object）と終了コードを両方検証し、unknown schema、型違反、終了コードと不一致、欠落、タイムアウト、切断を成功扱いしない。出力サイズと実行時間を制限する。
- `path` は対象 Git ルートからの相対パス。絶対パス、例外本文、ソース断片、秘密値を結果に出さない。相対ファイル名も非公開情報になり得るため証跡はローカル保存、公開する場合は集計と許可済み項目だけを別途確認する。
- 結果の閲覧を元の C# 変更、SDK 評価、外部送信許可と混同しない。YMMDevStudio の既存証跡形状を変更せず、将来の変換アダプターで `outcome` と所見を読み取り専用情報として扱う。
- 開発ツール自身の build/test/inspect/acceptance と独立させる。実機未受入は UNVERIFIED のまま。静的結果を Stage PASS として自動登録しない。実装時は、上記合成 JSON と不明 schema、不一致、部分合格、上限超過を用いて有効性を検証する。

開発ツールの実コード・実際の接続・実機 UI への組み込みはこの変更では行っていない。
