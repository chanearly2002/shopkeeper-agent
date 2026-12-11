"""舍入复核测试：只靠舍入规则判对的作答要去掉舍入重新判"""

from evals.rounding import (
    CHECK_FAILED,
    CHECK_KEPT,
    CHECK_NO_ROUNDING,
    CHECK_REJECTED,
    judge,
    recheck_equal,
    relies_on_rounding,
    strip_rounding,
    unrounded_rows,
)


def test_strip_rounding_in_projections():
    sql = "SELECT ROUND(AVG(item_quantity), 2) AS a FROM fact_order"
    assert strip_rounding(sql) == "SELECT AVG(item_quantity) AS a FROM fact_order"


def test_strip_rounding_handles_nested_and_other_functions():
    sql = (
        "WITH t AS (SELECT u, ROUND(SUM(x), 2) AS s FROM f GROUP BY u) "
        "SELECT TRUNCATE(AVG(s), 1) AS a, FORMAT(SUM(s), 2) AS b, "
        "ROUND(CAST(SUM(s) AS DECIMAL(10, 4)) * 100, 2) AS c FROM t"
    )
    assert strip_rounding(sql) == (
        "WITH t AS (SELECT u, SUM(x) AS s FROM f GROUP BY u) "
        "SELECT AVG(s) AS a, SUM(s) AS b, SUM(s) * 100 AS c FROM t"
    )


def test_strip_rounding_keeps_filters_and_groups():
    # WHERE 和按别名分组的舍入决定的是筛选和分组，不是表示形式
    sql = "SELECT ROUND(p) AS bucket, COUNT(*) AS n FROM t WHERE ROUND(x) = 1 GROUP BY bucket"
    assert strip_rounding(sql) is None
    sql = "SELECT ROUND(p) AS bucket, ROUND(AVG(x), 2) AS a FROM t GROUP BY bucket"
    assert strip_rounding(sql) == (
        "SELECT ROUND(p) AS bucket, AVG(x) AS a FROM t GROUP BY bucket"
    )


def test_strip_rounding_without_rounding_or_unparsable():
    assert strip_rounding("SELECT COUNT(*) FROM t") is None
    assert strip_rounding("SELECT (((") is None


def test_relies_on_rounding():
    gold = [{"x": 2.1588}]
    assert relies_on_rounding([{"x": 2.16}], gold, False)
    assert not relies_on_rounding([{"x": 2.1588}], gold, False)  # 严格相等
    assert not relies_on_rounding([{"x": 2.3}], gold, False)  # 本来就判错


def _executor(rows: list[dict] | Exception):
    """假的 execute：记录收到的 SQL，返回给定结果或抛出给定异常"""
    calls = []

    async def execute(sql: str, today: str | None) -> list[dict]:
        calls.append(sql)
        if isinstance(rows, Exception):
            raise rows
        return rows

    return execute, calls


GOLD = [{"x": 2.1588}]
ROUNDED_SQL = "SELECT ROUND(AVG(item_quantity), 2) AS a FROM fact_order"


async def test_judge_rejects_when_rounding_hides_difference():
    execute, calls = _executor([{"a": 2.1573}])
    passed, note = await judge(ROUNDED_SQL, [{"a": 2.16}], GOLD, False, None, execute)
    assert (passed, note) == (False, CHECK_REJECTED)
    assert calls == ["SELECT AVG(item_quantity) AS a FROM fact_order"]


async def test_judge_keeps_when_rounding_is_only_representation():
    execute, _ = _executor([{"a": 2.15881}])
    passed, note = await judge(ROUNDED_SQL, [{"a": 2.16}], GOLD, False, None, execute)
    assert (passed, note) == (True, CHECK_KEPT)


async def test_judge_falls_back_when_no_rounding_or_execution_fails():
    execute, calls = _executor([])
    passed, note = await judge(
        "SELECT 2.16 AS a", [{"a": 2.16}], GOLD, False, None, execute
    )
    assert (passed, note, calls) == (True, CHECK_NO_ROUNDING, [])
    execute, _ = _executor(RuntimeError("boom"))
    passed, note = await judge(ROUNDED_SQL, [{"a": 2.16}], GOLD, False, None, execute)
    assert (passed, note) == (True, CHECK_FAILED)


async def test_judge_without_rounding_needs_no_execution():
    execute, calls = _executor([])
    assert await judge("SELECT 1", [{"a": 2.1588}], GOLD, False, None, execute) == (
        True,
        None,
    )
    assert await judge("SELECT 1", [{"a": 3.0}], GOLD, False, None, execute) == (
        False,
        None,
    )
    assert calls == []


# ---------------------------------------------------------------------------
# 只去掉表示形式上的舍入：舍入后的值参与筛选、比较、排序、去重时不动
# ---------------------------------------------------------------------------


def test_strip_rounding_keeps_comparisons_inside_projections():
    sql = (
        "SELECT CASE WHEN ROUND(AVG(x), 2) >= 0.5 THEN 1 ELSE 0 END AS k, "
        "ROUND(AVG(x), 2) AS a FROM t"
    )
    assert strip_rounding(sql) == (
        "SELECT CASE WHEN ROUND(AVG(x), 2) >= 0.5 THEN 1 ELSE 0 END AS k, "
        "AVG(x) AS a FROM t"
    )


def test_strip_rounding_keeps_window_ordering():
    sql = (
        "SELECT u, ROUND(SUM(x), 2) AS s, "
        "RANK() OVER (ORDER BY ROUND(SUM(x), 2) DESC) AS r FROM t GROUP BY u"
    )
    assert strip_rounding(sql) == (
        "SELECT u, SUM(x) AS s, "
        "RANK() OVER (ORDER BY ROUND(SUM(x), 2) DESC) AS r FROM t GROUP BY u"
    )


def test_strip_rounding_inlines_having_and_order_by_alias():
    # 去掉输出列的舍入，但 HAVING / ORDER BY 仍按舍入后的值筛选和排序
    sql = (
        "SELECT u, ROUND(SUM(x), 2) AS s FROM t GROUP BY u "
        "HAVING s > 100 ORDER BY s DESC LIMIT 3"
    )
    assert strip_rounding(sql) == (
        "SELECT u, SUM(x) AS s FROM t GROUP BY u "
        "HAVING ROUND(SUM(x), 2) > 100 ORDER BY ROUND(SUM(x), 2) DESC LIMIT 3"
    )


def test_strip_rounding_follows_cte_columns_used_by_outer_query():
    # s 被外层 WHERE 用来筛选，a 只流向输出
    sql = (
        "WITH c AS (SELECT u, ROUND(SUM(x), 2) AS s, ROUND(AVG(x), 2) AS a "
        "FROM f GROUP BY u) SELECT u, s, a FROM c WHERE s > 100"
    )
    assert strip_rounding(sql) == (
        "WITH c AS (SELECT u, ROUND(SUM(x), 2) AS s, AVG(x) AS a "
        "FROM f GROUP BY u) SELECT u, s, a FROM c WHERE s > 100"
    )
    # 经过一层 CTE 再被排序：s → s2 → ORDER BY，一路追进去
    sql = (
        "WITH c AS (SELECT u, ROUND(SUM(x), 2) AS s FROM f GROUP BY u), "
        "d AS (SELECT u, s * 2 AS s2 FROM c) SELECT u FROM d ORDER BY s2 LIMIT 3"
    )
    assert strip_rounding(sql) is None
    # 外层只是原样输出、再按它排序：排序依赖 CTE 里的舍入
    sql = (
        "WITH c AS (SELECT u, ROUND(SUM(x), 2) AS s FROM f GROUP BY u) "
        "SELECT u, s FROM c ORDER BY s DESC LIMIT 3"
    )
    assert strip_rounding(sql) is None


def test_strip_rounding_derived_table_used_in_arithmetic_only():
    sql = (
        "SELECT a.u, ROUND(a.s / b.s, 4) AS r FROM "
        "(SELECT u, ROUND(SUM(x), 2) AS s FROM t GROUP BY u) AS a JOIN "
        "(SELECT u, SUM(y) AS s FROM t GROUP BY u) AS b ON a.u = b.u"
    )
    assert strip_rounding(sql) == (
        "SELECT a.u, a.s / b.s AS r FROM "
        "(SELECT u, SUM(x) AS s FROM t GROUP BY u) AS a JOIN "
        "(SELECT u, SUM(y) AS s FROM t GROUP BY u) AS b ON a.u = b.u"
    )


def test_strip_rounding_scalar_subqueries():
    # 条件里的标量子查询决定筛选；输出列里的只流向输出
    assert (
        strip_rounding("SELECT x FROM t WHERE x > (SELECT ROUND(AVG(x), 2) FROM t)")
        is None
    )
    assert strip_rounding("SELECT (SELECT ROUND(SUM(x), 2) FROM t) / 3 AS r") == (
        "SELECT (SELECT SUM(x) FROM t) / 3 AS r"
    )


def test_strip_rounding_keeps_deduplication():
    assert strip_rounding("SELECT DISTINCT ROUND(x, 1) AS v FROM t") is None
    assert (
        strip_rounding("SELECT ROUND(x, 1) AS v FROM t UNION SELECT ROUND(y, 1) FROM s")
        is None
    )
    assert strip_rounding(
        "SELECT ROUND(x, 1) AS v FROM t UNION ALL SELECT ROUND(y, 1) FROM s"
    ) == ("SELECT x AS v FROM t UNION ALL SELECT y FROM s")


# ---------------------------------------------------------------------------
# 归因里的比较也要做舍入复核
# ---------------------------------------------------------------------------


def test_recheck_equal():
    mutant = [{"x": 2.1573}]
    # 只靠舍入才相等：去掉舍入后的结果说了算
    assert not recheck_equal([{"x": 2.16}], [{"x": 2.1588}], mutant, False)
    assert recheck_equal([{"x": 2.16}], [{"x": 2.15731}], mutant, False)
    # 没有可去掉的舍入（unrounded 为 None）时沿用原来的比较
    assert recheck_equal([{"x": 2.16}], None, mutant, False)
    # 严格相等、本来就不等的不受影响
    assert recheck_equal([{"x": 2.1573}], [{"x": 9.9}], mutant, False)
    assert not recheck_equal([{"x": 3.0}], [{"x": 2.1573}], mutant, False)


def test_classify_error_rechecks_rounding_against_mutants():
    from evals.compare import results_equal
    from evals.mutations import Mutant, classify_error

    gold = [{"x": 2.1588}]
    paid = Mutant(("paid_filter",), "漏了已支付过滤", "")
    rows = [(paid, [{"x": 2.1573}])]
    pred = [{"x": 2.16}]
    # 不复核：2.16 是两个值共同的舍入，归为“漏了已支付过滤”
    assert (
        classify_error(pred, gold, rows, None, False, results_equal) == "漏了已支付过滤"
    )
    # 复核：去掉舍入后是 2.1500，与变异不等
    assert (
        classify_error(
            pred,
            gold,
            rows,
            None,
            False,
            results_equal,
            pred_equal=lambda p, r, o: recheck_equal(p, [{"x": 2.15}], r, o),
        )
        is None
    )


async def test_unrounded_rows():
    execute, calls = _executor([{"a": 2.1573}])
    assert await unrounded_rows(ROUNDED_SQL, None, execute) == [{"a": 2.1573}]
    assert calls == ["SELECT AVG(item_quantity) AS a FROM fact_order"]
    assert await unrounded_rows("SELECT 1", None, execute) is None
    assert await unrounded_rows(None, None, execute) is None
    execute, _ = _executor(RuntimeError("boom"))
    assert await unrounded_rows(ROUNDED_SQL, None, execute) is None


def test_strip_rounding_ordinal_references():
    # ORDER BY 2 按位置引用：排序仍按舍入后的值
    assert strip_rounding(
        "SELECT u, ROUND(SUM(x), 2) FROM t GROUP BY u ORDER BY 2 DESC LIMIT 3"
    ) == ("SELECT u, SUM(x) FROM t GROUP BY u ORDER BY ROUND(SUM(x), 2) DESC LIMIT 3")
    # GROUP BY 1 按位置分组：分组列的舍入不动
    assert strip_rounding(
        "SELECT ROUND(p) AS b, ROUND(AVG(x), 2) AS a FROM t GROUP BY 1"
    ) == ("SELECT ROUND(p) AS b, AVG(x) AS a FROM t GROUP BY 1")
    # 外层 ORDER BY 2 排的是 CTE 里舍入后的列
    assert (
        strip_rounding(
            "WITH c AS (SELECT u, ROUND(SUM(x), 2) AS s FROM f GROUP BY u) "
            "SELECT u, s FROM c ORDER BY 2 DESC LIMIT 3"
        )
        is None
    )


# ---------------------------------------------------------------------------
# 按作用域解析外层的列，不再按列名一律当作被引用
# ---------------------------------------------------------------------------

_CTE_S = "WITH c AS (SELECT u, ROUND(SUM(x), 2) AS s FROM f GROUP BY u) "


def test_strip_rounding_resolves_qualified_columns():
    # 外层筛选的 g.s 是物理表的列，与 CTE 的 s 同名但无关
    assert strip_rounding(
        _CTE_S + "SELECT c.u, c.s FROM c JOIN g ON c.u = g.u WHERE g.s > 1"
    ) == (
        "WITH c AS (SELECT u, SUM(x) AS s FROM f GROUP BY u) "
        "SELECT c.u, c.s FROM c JOIN g ON c.u = g.u WHERE g.s > 1"
    )
    # 带表名指向 CTE：不动
    assert (
        strip_rounding(
            _CTE_S + "SELECT c.u, c.s FROM c JOIN g ON c.u = g.u WHERE c.s > 1"
        )
        is None
    )


def test_strip_rounding_same_name_in_two_ctes():
    # 两个 CTE 都有输出列 s，只有 b.s 被筛选
    sql = (
        "WITH a AS (SELECT u, ROUND(SUM(x), 2) AS s FROM f GROUP BY u), "
        "b AS (SELECT u, ROUND(AVG(y), 2) AS s FROM g GROUP BY u) "
        "SELECT a.u, a.s, b.s AS s2 FROM a JOIN b ON a.u = b.u WHERE b.s > 1"
    )
    assert strip_rounding(sql) == (
        "WITH a AS (SELECT u, SUM(x) AS s FROM f GROUP BY u), "
        "b AS (SELECT u, ROUND(AVG(y), 2) AS s FROM g GROUP BY u) "
        "SELECT a.u, a.s, b.s AS s2 FROM a JOIN b ON a.u = b.u WHERE b.s > 1"
    )


def test_strip_rounding_through_star_and_union():
    # SELECT * 透传后被外层排序
    assert (
        strip_rounding(
            _CTE_S + ", d AS (SELECT * FROM c) SELECT u FROM d ORDER BY s DESC LIMIT 3"
        )
        is None
    )
    # 派生表是 UNION ALL：外层筛选 v 时各成员的 v 都不动，只输出时都去掉
    union = (
        "(SELECT 1 AS k, ROUND(SUM(x), 2) AS v FROM f "
        "UNION ALL SELECT 2, ROUND(SUM(y), 2) FROM g) AS t"
    )
    assert strip_rounding(f"SELECT k, v FROM {union} WHERE v > 0") is None
    assert strip_rounding(f"SELECT k, v FROM {union}") == (
        "SELECT k, v FROM (SELECT 1 AS k, SUM(x) AS v FROM f "
        "UNION ALL SELECT 2, SUM(y) FROM g) AS t"
    )


# ---------------------------------------------------------------------------
# 用乘除写的舍入
# ---------------------------------------------------------------------------


def test_strip_rounding_scaled_integer_rounding():
    assert strip_rounding("SELECT FLOOR(AVG(x) * 100) / 100 AS a FROM t") == (
        "SELECT AVG(x) * 100 / 100 AS a FROM t"
    )
    assert strip_rounding(
        "SELECT CEIL(AVG(x) * 100) / 100.0 AS a, CAST(SUM(x) * 100 AS SIGNED) / 100 AS b, "
        "FLOOR(AVG(x) * 10000 + 0.5) / 100 AS pct FROM t"
    ) == (
        "SELECT AVG(x) * 100 / 100.0 AS a, SUM(x) * 100 / 100 AS b, "
        "AVG(x) * 10000 / 100 AS pct FROM t"
    )
    assert strip_rounding("SELECT (FLOOR(AVG(x) * 100)) / 100 AS a FROM t") == (
        "SELECT (AVG(x) * 100) / 100 AS a FROM t"
    )


def test_strip_rounding_keeps_bucketing_and_filters():
    # 分桶、取整周数不是舍入；条件里的手写舍入决定筛选
    assert (
        strip_rounding("SELECT FLOOR(age / 10) * 10 AS b, COUNT(*) FROM t GROUP BY b")
        is None
    )
    assert strip_rounding("SELECT FLOOR(DATEDIFF(a, b) / 7) AS w FROM t") is None
    assert strip_rounding("SELECT u FROM t WHERE FLOOR(x * 100) / 100 > 1") is None
