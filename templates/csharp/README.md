# 読みやすい C# のミニテンプレート

数量が指定範囲内かを判定する合成例。ファイル、SDK、実ユーザー情報、ネットワークにはアクセスしない。`src/ReadableExample/ReadableExample.csproj` を Visual Studio で開き、以下の順で読む。

1. `Program.cs`: 処理の入口と出力
2. `Models/QuantityStatus.cs`: 結果データの種類
3. `Services/QuantityValidator.cs`: 検証の責務
4. `tests/ReadableExample.Tests/Program.cs`: 境界値と異常値の確認

CSJ の Original 以外のプロファイルで宣言直前の `//CSJ,class=...` 等が日本語表示の対象になる想定。通常の C# 識別子は英語のまま。利用中の CSJ で別名表示と入力・コピー・ビルドを実測する。

.NET 10 SDK と参照パック・ランタイムを用意して PowerShell から実行。

```powershell
dotnet run --project src/ReadableExample
dotnet run --project tests/ReadableExample.Tests
```

テストは合成データ6件、成功時終了コード0。依存なしの例なので NuGet.Config で外部取得を止めている。実製品のテストフレームワーク、SDK、依存固定は製品ごとに維持する。

## 新規／既存プロジェクトで利用する場合

- 新規: 必要なフォルダーと .editorconfig、Directory.Build.props を参考にし、製品用の名前・TFM・依存、README、既存承認済みライセンス等を明示する。サンプル名のまま配布しない。
- 既存: 設定の上書き禁止。既存の改行、Nullable、ImplicitUsings、Analyzers、警告の扱い、公開 API を確認して部分移行する。NuGet.Config をそのままコピーしない。
- ID・実行環境・更新方式は各製品の仕様に合わせる。共通リリース呼び出しテンプレートは一律自動適用しない。
- サンプルソースは DevelopmentSupport の MIT ライセンスで利用できる。新規製品に MIT を採用するか、第三者依存の条件が何かは別途確認する。正式公開や通知外部送信はこのテンプレートに含まれない。

## 自動試験の非干渉
通常ビルド・テストはバックグラウンドで行い、標準出力と標準エラーを個別に記録する。製品側でダイアログ・ブラウザ・外部ツールを提供する場合は、テスト用mock/DIに置換できるよう分離する。警告・確認の製品版の既定動作は変えない。実機GUI受入は本人許可の別枠として扱う。詳細は DevelopmentSupport の docs/background-testing.md（NT-01〜NT-06）。
