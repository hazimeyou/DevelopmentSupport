# 共通規約 v1 検証（初回）

| 項目 | 結果 |
| --- | --- |
| 既存リリース Workflow | オフライン smoke 22/22 合格。従来の合成 Hosted Pilot で確認した Workflow の blob と一致 |
| 規約チェック CLI | 27/27 合格。正常、欠落、未固定 Action、公開疑い、CSJ、匿名化境界、上限、Git ルート、読取専用性等 |
| 共通基盤の静的検査 | PASS、候補4件・検査4件、所見0、未検査0 |
| C# テンプレートの静的検査 | 独立した合成 Git 作業コピーで PASS、候補9件・検査9件、所見0 |
| C# テンプレートのビルド・実行 | Windows / SDK 11.0.101 / net10.0 / runtime 10.0.16、Release ビルド 警告0・エラー0、合成実行と6/6テスト PASS |

既存の release.yml、smoke.py、LICENSE は変更していない。共通 Workflow のホストテスト済み SHA は `2fefe0ffa98263aa15e44861ae6f9d7f8a4307a9`、Workflow blob は `c942b16738077ecf689fccd12607c8921ad9b977`。規約変更後も固定 SHA は更新しない。

検証は外部通信のない合成データを使用。C# サンプルは .NET 10 参照パックとランタイムがある Windows で SDK 11 を使った。長い仮想一時パスでは apphost と runtimeconfig のコピーに失敗したため、短い独立一時フォルダーで再実行して成功した。製品開発環境の設定や既存成果物は変更していない。

## 再実行

```powershell
python tests/smoke.py
python tests/check_standards.py
python tools/project_check.py --root . --format json
```

C# はテンプレートを新しい短い専用フォルダーにコピーして、[テンプレートの説明](../templates/csharp/README.md) を参照。既存製品とは独立に実行する。

## 未検証・対象外

- 実 CSJ / Visual Studio での別名表示、入力、コピーの実測。
- 静的検査の YMMDevStudio などへの実連携。
- 実製品に各規約を導入した後のビルド・実機・互換性・ライセンス・公開候補の受入。
- 実行時診断ライブラリ／サーバーへの接続、外部送信、タグ生成、公開。

静的ルールの PASS は上記項目の PASS を意味しない。OS の実リンク拒否はモックによる検証を含み、敵対的同時変更に対する完全な隔離を証明しない。
