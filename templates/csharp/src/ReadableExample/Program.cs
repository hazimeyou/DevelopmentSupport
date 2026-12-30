using System;
using ReadableExample.Models;
using ReadableExample.Services;

namespace ReadableExample;

/// <summary>合成入力から数量判定の流れを表示する実行入口。</summary>
//CSJ,class=Program,実行入口
internal static class Program
{
    private static int Main()
    {
        // 実ユーザー情報を使わず、例示用の数量だけで動作を確認する。
        //CSJ,variable=quantities,確認する数量一覧
        int[] quantities = { -1, 0, 1, 10, 11 };

        //CSJ,variable=validator,数量判定担当
        QuantityValidator validator = new QuantityValidator(10);
        foreach (int quantity in quantities)
        {
            //CSJ,variable=status,判定結果
            QuantityStatus status = validator.Validate(quantity);
            Console.WriteLine($"{quantity}: {status}");
        }

        return 0;
    }
}
