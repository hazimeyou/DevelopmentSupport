# DevelopmentSupport

開発・配布・診断処理を共通化するための試作基盤です。各製品固有の実装や配布形式は各リポジトリで管理します。

## 現状

- リリース: GitHub Actions Reusable Workflow、呼び出しテンプレート、オフライン検証。
- 通知: Actions の Job Summary と失敗 Annotation。外部通知・製品の診断送信は未実装。
- 診断: ローカル優先・許可項目・明示同意を前提とする設計と既存支援ライブラリとの接続境界。
- 開発規約: C# の読みやすさ、CSJ、README、移行チェック、静的検査 CLI と小規模サンプル。

**試作段階です。GitHub ホストランナーで合成配布物のビルド・ドラフト生成・ハッシュ照合を確認済みです。実製品への適用はこれからで、正式製品の公開とは独立しています。**

## ドキュメント

- [リリース共通基盤](docs/release.md)
- [製品別の導入計画](docs/adoption.md)
- [診断・失敗通知の設計](docs/diagnostics.md)
- [実行時診断と共通基盤の境界](docs/diagnostics-integration.md)
- [共通 C# / 開発規約 v1](docs/coding-standard.md)
- [共通規約の安全な移行](docs/standards-adoption.md)
- [静的検査と開発ツールの接続契約](docs/tool-integration.md)
- [共通規約 v1 検証結果](docs/standards-verification.md)
- [C# の小規模テンプレート](templates/csharp/)・[移行チェックシート](templates/standards-checklist.md)

## ローカル検証

Python 3.10 以降と PowerShell を使います。GitHub 通信はモック化されています。

- `python tests/smoke.py` — 既存のリリース共通 Workflow のオフライン検証
- `python tests/check_standards.py` — 規約チェック CLI の正常・異常系検証
- `python tools/project_check.py --root <検査対象のGitルート>` — 読み取り専用チェック。JSON は `--format json` を追加。

## ライセンス

MIT。詳細は [LICENSE](LICENSE) を参照してください。

## 自動試験時の作業干渉防止
[自動試験の非干渉規約（NT-01〜NT-06）](docs/background-testing.md)を参照。通常テストと実機GUI受入を分離する。各製品への適用・実測は個別作業。

- python tests/check_background_policy.py — 非干渉規約およびテンプレート参照の静的検査（実機GUIの検査ではない）。
