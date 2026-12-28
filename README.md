# DevelopmentSupport

開発・配布・診断処理を共通化するための試作基盤です。各製品固有の実装や配布形式は各リポジトリで管理します。

## 現状

- リリース: GitHub Actions Reusable Workflow、呼び出しテンプレート、オフライン検証。
- 通知: Actions の Job Summary と失敗 Annotation。外部通知・製品の診断送信は未実装。
- 診断: 同意と匿名化を前提とする仕様案。

**試作段階です。GitHub ホストランナーで合成配布物のビルド・ドラフト生成・ハッシュ照合を確認済みです。実製品への適用はこれからで、正式製品の公開とは独立しています。**

## ドキュメント

- [リリース共通基盤](docs/release.md)
- [製品別の導入計画](docs/adoption.md)
- [診断・失敗通知の設計](docs/diagnostics.md)

## ローカル検証

Windows上のPythonとPowerShellにて `python tests/smoke.py` を実行します。GitHub通信はモック化されています。

## ライセンス

MIT。詳細は [LICENSE](LICENSE) を参照してください。
