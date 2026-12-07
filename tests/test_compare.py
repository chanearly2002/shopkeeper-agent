"""评测结果判定测试：判定器出错会让整套评测失去意义，所以每条规则都要有用例"""

import random
from datetime import date
from decimal import Decimal

from evals.compare import results_equal, values_equal

GOLD = [
    {"area": "华东", "支付金额": Decimal("3137307.44")},
    {"area": "华南", "支付金额": Decimal("1967840.95")},
    {"area": "华北", "支付金额": Decimal("1199174.27")},
]


def test_identical_results():
    assert results_equal(GOLD, GOLD)


def test_column_names_and_order_ignored():
    pred = [{"销售额": r["支付金额"], "大区": r["area"]} for r in GOLD]
    assert results_equal(pred, GOLD)


def test_extra_columns_allowed():
    pred = [{**r, "订单数": i} for i, r in enumerate(GOLD)]
    assert results_equal(pred, GOLD)


def test_missing_column_fails():
    pred = [{"area": r["area"]} for r in GOLD]
    assert not results_equal(pred, GOLD)


def test_row_order_only_when_required():
    reversed_rows = list(reversed(GOLD))
    assert results_equal(reversed_rows, GOLD, order_matters=False)
    assert not results_equal(reversed_rows, GOLD, order_matters=True)


def test_rows_must_stay_aligned():
    # 每列单独看都对，但金额和大区错位了
    pred = [
        {"area": a["area"], "支付金额": b["支付金额"]}
        for a, b in zip(GOLD, GOLD[1:] + GOLD[:1])
    ]
    assert not results_equal(pred, GOLD)


def test_numeric_tolerance_and_rounding():
    assert values_equal(3137307.44, 3137307.4400001)
    assert values_equal(0.12, 0.1234)  # 预测值保留两位小数
    assert values_equal(3137307.0, 3137307.44)  # 大金额取整
    assert not values_equal(0.0, 0.1234)  # 小数值不能靠取整蒙混
    assert not values_equal(3137307.44, 3137306.44)


def test_percent_scale_allowed():
    gold = [{"退款率": Decimal("0.0461")}]
    assert results_equal([{"退款率": 4.61}], gold)
    assert not results_equal([{"退款率": 46.1}], gold)


def test_percent_scale_only_for_ratio_columns():
    # 计数、金额整体放大 100 倍（例如把“分”当成“元”）不能判对
    assert not results_equal([{"n": 500}], [{"n": 5}])
    assert not results_equal([{"m": 1234567.0}], [{"m": Decimal("12345.67")}])
    # 全是 0 / 1 的整数列（像计数）也不算比率
    assert not results_equal([{"n": 100}, {"n": 0}], [{"n": 1}, {"n": 0}])
    # 负的增长率仍是比率
    assert results_equal([{"g": -5.2}], [{"g": Decimal("-0.052")}])


def test_multiset_match_independent_of_row_order():
    # 带取整容差时 1000.0 既“等于”1000.4 也等于 1000.0：贪心会把它先分给 1000.4，
    # 剩下的 1000.4 配不上 1000.0；正确的判定应与行顺序无关
    gold = [{"m": 1000.4}, {"m": 1000.0}]
    assert results_equal([{"m": 1000.0}, {"m": 1000.4}], gold)
    assert results_equal([{"m": 1000.4}, {"m": 1000.0}], gold)
    # 两个 1000.4 都只能配 1000.4，标准值 1000.0 没有对应的预测值
    assert not results_equal([{"m": 1000.4}, {"m": 1000.4}], gold)


def test_verdict_invariant_under_row_shuffle():
    # 性质测试：order_matters=False 时，打乱预测结果的行顺序不改变判定
    cases = [
        (GOLD, GOLD),
        ([{"销售额": r["支付金额"], "大区": r["area"]} for r in GOLD], GOLD),
        (
            [{"m": 1000.0}, {"m": 1000.4}, {"m": 7.25}],
            [{"m": 1000.4}, {"m": 1000.0}, {"m": 7.25}],
        ),
        (
            [{"a": "x", "v": 1000.0}, {"a": "x", "v": 1000.4}],
            [{"a": "x", "v": 1000.4}, {"a": "x", "v": 1000.0}],
        ),
    ]
    rng = random.Random(0)
    for pred, gold in cases:
        expected = results_equal(pred, gold)
        assert expected
        for _ in range(20):
            shuffled = pred[:]
            rng.shuffle(shuffled)
            assert results_equal(shuffled, gold) == expected


def test_types_normalized():
    gold = [{"d": date(2025, 6, 18), "n": 3}]
    assert results_equal([{"d": "2025-06-18", "n": Decimal("3")}], gold)


def test_different_row_counts_fail():
    assert not results_equal(GOLD[:2], GOLD)
    assert results_equal([], [])
    assert not results_equal([], GOLD)


def test_null_handling():
    assert results_equal([{"x": None}], [{"x": None}])
    assert not results_equal([{"x": 0}], [{"x": None}])


def test_year_month_labels_match_month_numbers():
    gold = [{"月份": 1, "销售额": 10.5}, {"月份": 2, "销售额": 20.0}]
    for labels in (
        ["2025-01", "2025-02"],
        [202501, 202502],
        ["202501", "202502"],
        ["2025年1月", "2025年2月"],
    ):
        pred = [{"m": labels[0], "amt": 10.5}, {"m": labels[1], "amt": 20.0}]
        assert results_equal(pred, gold), labels


def test_year_month_requires_single_year_and_aligned_rows():
    gold = [{"月份": 1, "销售额": 10.5}, {"月份": 2, "销售额": 20.0}]
    # 跨年的月份标签不换算：“1 月”指哪年说不清
    assert not results_equal(
        [{"m": "2024-01", "amt": 10.5}, {"m": "2025-02", "amt": 20.0}], gold
    )
    # 月份换算后仍要逐行对齐：金额挂错月份要判错
    assert not results_equal(
        [{"m": "2025-01", "amt": 20.0}, {"m": "2025-02", "amt": 10.5}], gold
    )
    # 月份值本身错了
    assert not results_equal(
        [{"m": "2025-03", "amt": 10.5}, {"m": "2025-02", "amt": 20.0}], gold
    )


def test_dates_match_date_keys():
    gold = [{"日期": 20251225, "销售额": 1.0}, {"日期": 20251226, "销售额": 2.0}]
    pred = [{"d": date(2025, 12, 25), "v": 1.0}, {"d": "2025-12-26", "v": 2.0}]
    assert results_equal(pred, gold)
    assert results_equal(
        gold, [{"d": "2025-12-25", "v": 1.0}, {"d": "2025-12-26", "v": 2.0}]
    )
    assert not results_equal(
        [{"d": "2025-12-24", "v": 1.0}, {"d": "2025-12-26", "v": 2.0}], gold
    )


def test_year_month_labels_in_both_directions():
    gold = [{"月份": 202501, "销售额": 10.5}, {"月份": 202502, "销售额": 20.0}]
    # 不同写法的年月标签互认
    assert results_equal(
        [{"m": "2025-01", "v": 10.5}, {"m": "2025-02", "v": 20.0}], gold
    )
    assert results_equal(
        [{"m": "2025年1月", "v": 10.5}, {"m": "2025年2月", "v": 20.0}], gold
    )
    # 标准答案是年月、模型输出月份数字（只涉及一个年份）
    assert results_equal([{"m": 1, "v": 10.5}, {"m": 2, "v": 20.0}], gold)
    # 年份不同不算相等
    assert not results_equal(
        [{"m": "2024-01", "v": 10.5}, {"m": "2024-02", "v": 20.0}], gold
    )


def test_year_month_across_years_keeps_the_year():
    gold = [{"月份": 202412, "v": 1.0}, {"月份": 202501, "v": 2.0}]
    assert results_equal([{"m": "2024-12", "v": 1.0}, {"m": "2025-01", "v": 2.0}], gold)
    # 跨年时月份数字说不清是哪年，不认
    assert not results_equal([{"m": 12, "v": 1.0}, {"m": 1, "v": 2.0}], gold)


def test_four_decimal_gold_accepts_precise_prediction():
    # MySQL 的 19 / 53 只保留 4 位小数；模型用浮点运算得到更精确的值
    gold = [{"比例": Decimal("0.3585")}]
    assert results_equal([{"比例": 0.3584905660377358}], gold)
    assert not results_equal([{"比例": 0.3586}], gold)
    # 只对正好 4 位小数的标准值放宽：12.50 这类金额不能把 12.53 判对
    assert not results_equal([{"金额": 12.53}], [{"金额": Decimal("12.50")}])
    assert not results_equal([{"v": 26.80443}], [{"v": Decimal("26.8043")}])


def test_allow_rounding_false_rejects_rounded_prediction():
    # fanout_05：错误口径的平均件数 2.1573 ROUND 到两位是 2.16，与标准值 2.1588 的舍入相同
    assert results_equal([{"x": 2.16}], [{"x": 2.1588}])
    assert not results_equal([{"x": 2.16}], [{"x": 2.1588}], allow_rounding=False)
    assert not values_equal(2.16, 2.1588, allow_rounding=False)
    # 金额取整同样算舍入
    assert not values_equal(1235.0, 1234.56, allow_rounding=False)


def test_allow_rounding_false_keeps_other_rules():
    # 关掉舍入规则不影响浮点容差、×100、4 位小数标准值的精度规则和时间标签换算
    assert results_equal([{"x": 0.1 + 0.2}], [{"x": 0.3}], allow_rounding=False)
    assert results_equal([{"r": 31.49}], [{"r": 0.3149}], allow_rounding=False)
    assert results_equal([{"r": 19 / 53}], [{"r": 0.3585}], allow_rounding=False)
    assert results_equal([{"m": "2025-01"}], [{"m": 202501}], allow_rounding=False)


def test_fixed_decimal_gold_column_accepts_precise_prediction():
    # mom_01：环比是 MySQL 定点除法，保留 6 位小数；模型输出更精确的百分数
    gold = [{"环比": Decimal("-0.056522")}, {"环比": Decimal("0.552951")}]
    pred = [{"环比(%)": -5.652209}, {"环比(%)": 55.295144}]
    assert results_equal(pred, gold)
    assert not results_equal([{"r": -5.6531}, {"r": 55.295144}], gold)
    # 按整列算小数位数：0.123450 末尾的 0 被去掉，仍按 6 位小数的舍入区间判断
    gold = [{"r": Decimal("0.123450")}, {"r": Decimal("0.234567")}]
    assert results_equal([{"r": 0.1234504}, {"r": 0.2345671}], gold)
    assert not results_equal([{"r": 0.12346}, {"r": 0.2345671}], gold)


def test_fixed_decimal_rule_does_not_hide_semantic_errors():
    # fanout_05 去掉 ROUND 后：错误口径 2.1573 与标准值 2.1588 相差 0.0015，远超舍入区间
    assert not results_equal(
        [{"x": 2.1573}], [{"x": Decimal("2.1588")}], allow_rounding=False
    )
    # 金额列只有 2 位小数，不享受定点数的容差
    assert not results_equal([{"m": 1234.567}], [{"m": Decimal("1234.56")}])
