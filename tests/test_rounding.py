"""舍入复核测试：只靠舍入规则判对的作答要去掉舍入重新判"""

from evals.rounding import (
    CHECK_FAILED,
    CHECK_KEPT,
    CHECK_NO_ROUNDING,
    CHECK_REJECTED,
    judge,
    relies_on_rounding,
    strip_rounding,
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
