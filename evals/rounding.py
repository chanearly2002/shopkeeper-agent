"""
舍入复核：只靠“接受四舍五入”才判对的作答，去掉舍入函数重新执行再判

evals/compare.py 接受模型对结果做了四舍五入（ROUND 到 1~4 位小数等）。这条规则会放过影响小于
舍入精度的口径错误：fanout_05 漏了已支付过滤、按下单日期筛选，平均件数 2.1573，ROUND 到两位是
2.16，与标准值 2.1588 的舍入相同。check_dataset 只能保证本题的 trap_sql 保留两位小数后可区分，
管不到其他错误写法。

复核办法：作答判对、但关掉舍入规则就不相等时，把模型 SQL 里 SELECT 输出列上的舍入
（ROUND、TRUNCATE、FORMAT、CAST AS DECIMAL）去掉重新执行，用不舍入的结果再判一次：
- 仍然相等：判对，舍入只是表示形式
- 不相等：判错，舍入掩盖了差异
- 找不到可去掉的舍入函数、或去掉后执行失败：沿用原来的判定，在复核说明里注明

只去掉 SELECT 输出列上的舍入，WHERE、GROUP BY、ORDER BY、JOIN 条件里的不动（那里的舍入改变的是
筛选和分组，不是表示形式）；输出列被 GROUP BY / HAVING 按别名引用时也不动。执行 SQL 的函数由调用方传入，避免与 evals/runner.py 循环导入
"""

from collections.abc import Awaitable, Callable

import sqlglot
from sqlglot import exp

from evals.compare import results_equal

# execute(sql, today) -> 结果行
Execute = Callable[[str, str | None], Awaitable[list[dict]]]

# 复核结论，写进 CaseResult.rounding_check
CHECK_KEPT = "只靠舍入规则判对：去掉舍入后仍与标准答案相等"
CHECK_REJECTED = "只靠舍入规则判对：去掉舍入后与标准答案不等，判错"
CHECK_NO_ROUNDING = "只靠舍入规则判对：SQL 输出列上没有可去掉的舍入函数，沿用原判定"
CHECK_FAILED = "只靠舍入规则判对：去掉舍入后执行失败，沿用原判定"


def _is_rounding(node: exp.Expression) -> bool:
    """是不是会丢掉精度的舍入：ROUND、TRUNCATE、FORMAT、CAST AS DECIMAL"""
    if isinstance(node, (exp.Round, exp.Trunc, exp.NumberToStr)):
        return True
    return (
        isinstance(node, exp.Cast)
        and node.to is not None
        and node.to.this == exp.DataType.Type.DECIMAL
    )


def strip_rounding(sql: str) -> str | None:
    """去掉各层 SELECT 输出列上的舍入函数；没有可去掉的或解析失败时返回 None"""
    try:
        tree = sqlglot.parse_one(sql, read="mysql")
    except sqlglot.errors.ParseError:
        return None
    if tree is None:
        return None
    changed = False
    for select in tree.find_all(exp.Select):
        # 按输出列的别名分组（GROUP BY bucket）时，舍入决定的是分组，不能去掉
        grouped = {
            c.name
            for clause in (select.args.get("group"), select.args.get("having"))
            if clause is not None
            for c in clause.find_all(exp.Column)
        }
        for projection in select.expressions:
            if projection.alias_or_name in grouped:
                continue
            # 先收集再替换，边遍历边改会跳过嵌套的舍入（ROUND(CAST(... AS DECIMAL), 2)）
            nodes = [n for n in projection.walk() if _is_rounding(n)]
            for node in reversed(nodes):
                node.replace(node.this)
                changed = True
    return tree.sql(dialect="mysql") if changed else None


def relies_on_rounding(
    pred_rows: list[dict], gold_rows: list[dict], order_matters: bool
) -> bool:
    """判对，但关掉“接受四舍五入”就不相等"""
    return results_equal(pred_rows, gold_rows, order_matters) and not results_equal(
        pred_rows, gold_rows, order_matters, allow_rounding=False
    )


async def judge(
    sql: str,
    pred_rows: list[dict],
    gold_rows: list[dict],
    order_matters: bool,
    today: str | None,
    execute: Execute,
) -> tuple[bool, str | None]:
    """判分：返回（是否答对，舍入复核说明）；不需要复核时说明为 None"""
    if not relies_on_rounding(pred_rows, gold_rows, order_matters):
        return results_equal(pred_rows, gold_rows, order_matters), None
    unrounded = strip_rounding(sql)
    if unrounded is None:
        return True, CHECK_NO_ROUNDING
    try:
        rows = await execute(unrounded, today)
    except Exception:
        return True, CHECK_FAILED
    if results_equal(rows, gold_rows, order_matters):
        return True, CHECK_KEPT
    return False, CHECK_REJECTED
