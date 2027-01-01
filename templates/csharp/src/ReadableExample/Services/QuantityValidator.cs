using System;
using ReadableExample.Models;

namespace ReadableExample.Services;

/// <summary>指定上限を使って数量を判定する。I/O は担当しない。</summary>
//CSJ,class=QuantityValidator,数量判定器
public sealed class QuantityValidator
{
    //CSJ,field=_maximum,数量の上限
    private readonly int _maximum;

    /// <summary>上限が正数であることを保証して初期化する。</summary>
    /// <exception cref="ArgumentOutOfRangeException">上限が正数ではない場合。</exception>
    public QuantityValidator(
        //CSJ,parameter=maximum,設定上限
        int maximum)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(maximum);
        _maximum = maximum;
    }

    /// <summary>数量を判定する。呼び出し元は結果に応じて処理を選べる。</summary>
    //CSJ,method=Validate,数量を判定する
    public QuantityStatus Validate(
        //CSJ,parameter=quantity,入力数量
        int quantity)
    {
        // 不正値と通常の空状態を混同しない。
        if (quantity < 0)
        {
            return QuantityStatus.Invalid;
        }

        if (quantity == 0)
        {
            return QuantityStatus.Empty;
        }

        if (quantity > _maximum)
        {
            return QuantityStatus.TooLarge;
        }

        return QuantityStatus.Accepted;
    }
}
