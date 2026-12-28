# 共通リリース基盤 v0（ローカル試作）

## 構成
- `.github/workflows/release.yml` は呼び出し元の `workflow_call` 専用。製品ごとのスクリプトと配布名は各製品に残す。
- `templates/caller.yml` を製品の .github/workflows/release.yml に配置する前に、共通リポジトリ名と確認済み完全コミット SHA を設定すること。
- `templates/release-build.ps1` は未実装の状態では必ず失敗する。各製品がSDK固定、依存関係の検証、実ビルド、必要なテスト、パッケージ固有の検査を実装する。
- 既存の公開アセット名や配置、ABIは移行時に維持する。バージョンは vX.Y.Z タグから導出する。

## 動作
1. タグ Push は GitHub-hosted runner のみ許可し、イベント SHA を checkout（読み取り権限、資格情報非保持）。
2. 製品アダプターを実行。指定されたアセットのみを許可し、空ファイル・余剰ファイル・リンクを拒否する。
3. SHA256SUMS.txt と BUILD-PROVENANCE.json を生成し、Run ID・Attempt・元 SHA・製品名／容量／ダイジェスト・ツールチェーン識別子を残す。内部ログ／個人パスは含めない。
4. 書き込み権限の draft 専用ジョブは製品コードを実行せず、同じ実行の artifact の内容・SHAを再検証。タグ参照（注釈付きタグも剥がす）が元 SHA と一致する場合のみ進む。
5. 認証付き Releases 一覧を走査し、同じタグの既存ドラフト／正式リリースの双方を拒否する。API エラーは「不存在」と扱わない。
6. 既存タグにドラフトを作り、同じ候補ファイルを添付。アップロード応答と最終アセット一覧の SHA-256・名称・容量や draft 状態を確認。ダイジェスト未提供にも失敗する。正式公開を自動で実行するコードはない。
7. 成功・失敗を Actions の job summary に記録し、失敗時は annotation を出す。外部サービスや実行時テレメトリへの送信はなし。

## 手動 rehearsal
呼び出し元の既存デフォルトブランチに workflow_dispatch がある状態で手動実行する。ドラフトジョブは実行しない。ローカルでは同じ PowerShell アダプターの実試行と `python tests/smoke.py` によるオフライン模擬検証が可能。非公開の合成データ専用リポジトリで実行確認済み（下記）。

## 運用上の注意
- 共通 workflow と依存 Actions は確認済み SHA 固定。Action の SHA は既存の承認されたリリース方式を参照。Python を具体的なバージョンに設定している。各製品のSDK固定は製品アダプターの責務。
- 共通テンプレートを新規配置しただけでは実際のパッケージ品質を証明しない。製品固有の登録・構造・ファイル名・互換性の検査を移行時に定義する。
- 失敗したドラフトは自動削除・再利用しない。手動で原因確認し、必要な操作を個別承認すること。全ジョブ再実行は新 attempt の artifact を使用し、成功済みドラフトは上書き拒否する。失敗ジョブだけの再実行は artifact 名が異なるため拒否されることがある。
- GITHUB_TOKEN は呼び出し元の権限範囲のみ。公開基盤を非公開製品から利用する場合はアクセス設定確認が必要。不要な secrets: inherit を使わない。
- ダイジェストと出所の確認はマルウェアが存在しないことを証明しない。実際のリリース添付は初回サンドボックス実機検証が必要。

- タグは事前・直前・事後の参照確認を行う。ただしリリース REST API 自体には「タグが消えた場合に生成しない」という原子的オプションはない。運用前にバージョンタグの移動・削除防止ルールを確認する（自動変更は行わない）。
- アダプターはバージョンをビルド引数などで設定し、追跡済みソースファイルを変更したままにしない。checkout 時とビルド終了時の追跡済み状態を検査する。

## 参考資料（GitHub公式）
- https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- https://docs.github.com/en/rest/releases/assets
- https://docs.github.com/en/rest/releases/releases

## 試作時の検証
- Windows のローカル環境で `python tests/smoke.py` を実行し22/22合格。実PowerShellアダプター（合成ファイル）とローカル一時Gitリポジトリを使用。HTTPSは全件オフラインモック。
- 2つのYAMLファイルの構文読み込み成功。この時点では GitHub 上の実行は未検証だった。

## ランナー固定と呼び出し権限
- windows-2025 / ubuntu-24.04 / macos-15 の固定ラベルのみを受理する。ドラフト・通知は ubuntu-24.04。latest は OS 更新で固定 Python の取得に失敗し得るため使わない。
- 呼び出しジョブは contents: write を宣言する必要がある（GitHub はスキップ予定の draft ジョブも権限検査する）。実際の build と notification は contents: read、手動リハーサルでは draft 自体をスキップする。

## GitHub ホストランナーのパイロット（2026-12-29 JST）
- 検証済み Workflow commit: `2fefe0ffa98263aa15e44861ae6f9d7f8a4307a9`。製品側はこの完全 SHA を指定する。
- 初期 Workflow `a07c55ebb9de3c0c93f736662fdca63665fb4872` の合成データ専用の非公開テストで、タグなしの手動実行・アセット保存・ハッシュ照合が成功。指定外アセットは拒否され、ドラフトなし、失敗通知ジョブは成功。
- 試験タグから Windows 2025 ビルド → Ubuntu 24.04 の検証 → ドラフト作成 → 添付3件の SHA-256/サイズ照合 → 通知が成功。ドラフトは非公開のまま、正式公開なし。
- OS/固定Python不整合を実ランナー試験で検出し修正。最初の失敗時にもドラフトは生成されなかった。
- 実製品のSDK・パッケージ内容・互換性は個別導入時に追加検証する。実行時診断送信は未実装。
