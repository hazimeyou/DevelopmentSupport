using System;
using ReadableExample.Models;
using ReadableExample.Services;

namespace ReadableExample.Tests;

/// <summary>合成入力の回帰検証。失敗時は非ゼロの終了コードを返す。</summary>
//CSJ,class=Program,検証入口
internal static class Program
{
    private static int Main()
    {
        QuantityValidator validator = new QuantityValidator(10);
        int failures = 0;
        failures += Check(validator, -1, QuantityStatus.Invalid);
        failures += Check(validator, 0, QuantityStatus.Empty);
        failures += Check(validator, 1, QuantityStatus.Accepted);
        failures += Check(validator, 10, QuantityStatus.Accepted);
        failures += Check(validator, 11, QuantityStatus.TooLarge);

        try
        {
            _ = new QuantityValidator(0);
            Console.Error.WriteLine("Configuration validation failed.");
            failures++;
        }
        catch (ArgumentOutOfRangeException)
        {
            // 想定どおりの失敗だけを成功に数える。
        }

        Console.WriteLine($"{6 - failures}/6 passed.");
        return failures == 0 ? 0 : 1;
    }

    //CSJ,method=Check,期待値と比較する
    private static int Check(QuantityValidator validator, int quantity, QuantityStatus expected)
    {
        QuantityStatus actual = validator.Validate(quantity);
        if (actual == expected)
        {
            return 0;
        }

        Console.Error.WriteLine($"Unexpected result for fixture {quantity}.");
        return 1;
    }
}
