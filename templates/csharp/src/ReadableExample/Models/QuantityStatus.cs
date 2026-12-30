namespace ReadableExample.Models;

/// <summary>数量を検査した結果。呼び出し側で表示方法を決める。</summary>
//CSJ,enum=QuantityStatus,数量の判定結果
public enum QuantityStatus
{
    //CSJ,field=Invalid,不正値
    Invalid,
    //CSJ,field=Empty,数量なし
    Empty,
    //CSJ,field=Accepted,有効範囲
    Accepted,
    //CSJ,field=TooLarge,上限超過
    TooLarge
}
