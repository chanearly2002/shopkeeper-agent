"""
舍入复核：只靠“接受四舍五入”才判对的作答，去掉表示形式上的舍入重新执行再判

evals/compare.py 接受模型对结果做了四舍五入（ROUND 到 1~4 位小数等）。这条规则会放过影响小于
舍入精度的口径错误：fanout_05 漏了已支付过滤、按下单日期筛选，平均件数 2.1573，ROUND 到两位是
2.16，与标准值 2.1588 的舍入相同。check_dataset 只能保证本题的 trap_sql 保留两位小数后可区分，
管不到其他错误写法。

复核办法：作答判对、但关掉舍入规则就不相等时，把模型 SQL 里只影响表示形式的舍入
（ROUND、TRUNCATE、FORMAT、CAST AS DECIMAL）去掉重新执行，用不舍入的结果再判一次：
- 仍然相等：判对，舍入只是表示形式
- 不相等：判错，舍入掩盖了差异
- 找不到可去掉的舍入函数、或去掉后执行失败：沿用原来的判定，在复核说明里注明

哪些舍入只影响表示形式（strip_rounding）：舍入后的值只流向输出，不参与筛选、分组、排序和比较。
- 各层 SELECT 输出列上的舍入可以去掉，包括 CTE、派生表和输出列里的标量子查询
- 决定筛选和分组的不动：WHERE、JOIN 条件、GROUP BY 里的舍入；输出列里比较（CASE WHEN ROUND(x, 2) >= 0.5）
  和窗口 PARTITION BY / ORDER BY 里的舍入；WHERE 等条件里的标量子查询（x > (SELECT ROUND(AVG(x), 2) ...)）
- 输出列被同一层 GROUP BY 引用（按别名或 GROUP BY 1 按位置）时不动：舍入决定分组，去掉后无法单独保留；
  被 HAVING、ORDER BY 引用（按别名或 ORDER BY 1）时，先把舍入后的表达式原样写进 HAVING / ORDER BY，
  再去掉输出列上的舍入，筛选和排序不变
- CTE、派生表的输出列被外层用来筛选、关联、分组、排序时不动，沿着引用关系一层层往里追
  （外层按名字匹配，同名的列一律当作被引用，宁可少去掉）
- SELECT DISTINCT 和 UNION（去重）里的舍入不动：舍入决定了哪些行算重复

执行 SQL 的函数由调用方传入，避免与 evals/runner.py 循环导入。
判分（judge）之外，失败归因也要做同样的复核：变异匹配（evals/diagnose.py 的 error_type）用
recheck_equal，干预实验（intervene）直接用 judge，否则舍入同样会让一个作答“等于”某个变异或标准答案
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

# SELECT 里决定筛选、关联、分组、排序的子句
_SEMANTIC_ARGS = {"where", "joins", "group", "having", "order", "qualify"}


def _is_rounding(node: exp.Expression) -> bool:
    """是不是会丢掉精度的舍入：ROUND、TRUNCATE、FORMAT、CAST AS DECIMAL"""
    if isinstance(node, (exp.Round, exp.Trunc, exp.NumberToStr)):
        return True
    return (
        isinstance(node, exp.Cast)
        and node.to is not None
        and node.to.this == exp.DataType.Type.DECIMAL
    )


def _semantic_within(node: exp.Expression, top: exp.Expression) -> bool:
    """从 node 往上到 top（不含）之间有没有比较、或窗口的 PARTITION BY / ORDER BY"""
    child, parent = node, node.parent
    while parent is not None and child is not top:
        if isinstance(parent, exp.Predicate):
            return True
        if isinstance(parent, exp.Window) and child.arg_key in (
            "partition_by",
            "order",
        ):
            return True
        child, parent = parent, parent.parent
    return False


def _clause_of(node: exp.Expression, select: exp.Select) -> tuple[str, exp.Expression]:
    """node 在 select 的哪个子句里：返回（子句名，该子句下的顶层节点）"""
    child = node
    while child.parent is not None and child.parent is not select:
        child = child.parent
    return child.arg_key, child


def _semantic_position(node: exp.Expression, select: exp.Select) -> bool:
    """node（列或子查询）在 select 里是否用来筛选、关联、分组、排序或比较"""
    key, top = _clause_of(node, select)
    if key in _SEMANTIC_ARGS:
        return True
    return key == "expressions" and _semantic_within(node, top)


def _is_table_source(select: exp.Select) -> bool:
    """CTE 或 FROM / JOIN 里的派生表：输出列以名字被外层引用"""
    parent = select.parent
    while isinstance(parent, exp.SetOperation):
        parent = parent.parent
    if isinstance(parent, exp.CTE):
        return True
    return isinstance(parent, exp.Subquery) and isinstance(
        parent.parent, (exp.From, exp.Join)
    )


def _semantic_subquery(select: exp.Select) -> bool:
    """WHERE、比较等位置上的子查询（标量子查询、IN 子查询）：输出直接参与筛选"""
    if _is_table_source(select):
        return False
    node = select
    while isinstance(node.parent, (exp.Subquery, exp.SetOperation)):
        node = node.parent
    owner = node.parent.find_ancestor(exp.Select) if node.parent else None
    if owner is None:
        return False
    # IN (SELECT ...)、EXISTS 等直接挂在比较下面
    return isinstance(node.parent, exp.Predicate) or _semantic_position(node, owner)


def _deduplicates(select: exp.Select) -> bool:
    """SELECT DISTINCT 或去重的 UNION：舍入决定哪些行算重复"""
    if select.args.get("distinct"):
        return True
    parent = select.parent
    while isinstance(parent, exp.SetOperation):
        if parent.args.get("distinct"):
            return True
        parent = parent.parent
    return False


def _ordinal(node: exp.Expression) -> int | None:
    """GROUP BY 1 / ORDER BY 1 这类按位置引用输出列的序号"""
    if isinstance(node, exp.Ordered):
        node = node.this
    if isinstance(node, exp.Literal) and not node.is_string and node.this.isdigit():
        return int(node.this)
    return None


def _self_references(
    select: exp.Select, arg: str, name: str, position: int
) -> list[exp.Expression]:
    """
    同一层 GROUP BY / HAVING / ORDER BY 里引用第 position 个输出列的地方：
    按别名（不带表名的同名列）或按位置（GROUP BY 1、ORDER BY 1）
    """
    clause = select.args.get(arg)
    if clause is None:
        return []
    refs: list[exp.Expression] = [
        c
        for c in clause.find_all(exp.Column)
        if name and not c.table and c.name == name
        if c.find_ancestor(exp.Select) is select
    ]
    if arg in ("group", "order"):
        for item in clause.expressions:
            if _ordinal(item) == position:
                refs.append(item.this if isinstance(item, exp.Ordered) else item)
    return refs


def _has_rounding(projection: exp.Expression) -> bool:
    """输出列里有没有舍入函数"""
    return any(_is_rounding(n) for n in projection.walk())


def _semantic_names(tree: exp.Expression, selects: list[exp.Select]) -> set[str]:
    """被用来筛选、关联、分组、排序或比较的列名，沿 CTE / 派生表的输出列一层层往里追"""
    # 本层带舍入的别名输出列：HAVING / ORDER BY 引用它们时会写进舍入后的表达式
    aliases = {
        id(s): {
            p.alias_or_name
            for p in s.expressions
            if isinstance(p, exp.Alias) and _has_rounding(p)
        }
        for s in selects
    }
    names = set()
    for column in tree.find_all(exp.Column):
        select = column.find_ancestor(exp.Select)
        if select is None or not _semantic_position(column, select):
            continue
        key, _ = _clause_of(column, select)
        # HAVING / ORDER BY 按别名引用本层带舍入的输出列：会把舍入后的表达式写进去，不算被引用
        if key in ("having", "order") and not column.table:
            if column.name in aliases[id(select)]:
                continue
        names.add(column.name)
    # GROUP BY 1 / ORDER BY 1 按位置引用：被引用的输出列里的列都算被用到
    # （ORDER BY 引用带舍入的输出列时同样会写进舍入后的表达式，不算）
    for select in selects:
        for arg in ("group", "order"):
            clause = select.args.get(arg)
            for item in clause.expressions if clause is not None else []:
                n = _ordinal(item)
                if n is None or not 1 <= n <= len(select.expressions):
                    continue
                projection = select.expressions[n - 1]
                if arg == "order" and _has_rounding(projection):
                    continue
                names.update(c.name for c in projection.find_all(exp.Column))
    # 外层用到的列，在 CTE / 派生表里由哪些列算出来，这些列也算被用到
    changed = True
    while changed:
        changed = False
        for select in selects:
            if not _is_table_source(select):
                continue
            for projection in select.expressions:
                if projection.alias_or_name not in names:
                    continue
                for column in projection.find_all(exp.Column):
                    if column.name not in names:
                        names.add(column.name)
                        changed = True
    return names


def strip_rounding(sql: str) -> str | None:
    """去掉只影响表示形式的舍入（见模块说明）；没有可去掉的或解析失败时返回 None"""
    try:
        tree = sqlglot.parse_one(sql, read="mysql")
    except sqlglot.errors.ParseError:
        return None
    if tree is None:
        return None
    selects = list(tree.find_all(exp.Select))
    semantic = _semantic_names(tree, selects)
    changed = False
    for select in selects:
        if _deduplicates(select) or _semantic_subquery(select):
            continue
        source = _is_table_source(select)
        for position, projection in enumerate(select.expressions, 1):
            name = projection.alias_or_name
            if _self_references(select, "group", name, position):
                continue
            if source and name in semantic:
                continue
            # 先收集再替换，边遍历边改会跳过嵌套的舍入（ROUND(CAST(... AS DECIMAL), 2)）
            nodes = [
                n
                for n in projection.walk()
                if _is_rounding(n)
                and not _semantic_within(n, projection)
                and n.find_ancestor(exp.Select) is select
            ]
            if not nodes:
                continue
            # HAVING / ORDER BY 引用它时，写进舍入后的原表达式，筛选和排序不变
            original = (
                projection.this if isinstance(projection, exp.Alias) else projection
            )
            refs = _self_references(select, "order", name, position)
            if isinstance(projection, exp.Alias):
                refs += _self_references(select, "having", name, position)
            else:
                # 没有别名时只认按位置引用（同名列指的是表里的列）
                refs = [r for r in refs if not isinstance(r, exp.Column)]
            for ref in refs:
                ref.replace(original.copy())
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


async def unrounded_rows(
    sql: str | None, today: str | None, execute: Execute
) -> list[dict] | None:
    """去掉舍入后重新执行的结果；没有可去掉的舍入或执行失败时返回 None"""
    stripped = strip_rounding(sql) if sql else None
    if stripped is None:
        return None
    try:
        return await execute(stripped, today)
    except Exception:
        return None


def recheck_equal(
    pred_rows: list[dict],
    unrounded: list[dict] | None,
    ref_rows: list[dict],
    order_matters: bool,
) -> bool:
    """带舍入复核的比较：只靠舍入规则才相等时，改用去掉舍入后的结果比较（unrounded 为 None 时沿用）"""
    if not results_equal(pred_rows, ref_rows, order_matters):
        return False
    if unrounded is None or not relies_on_rounding(pred_rows, ref_rows, order_matters):
        return True
    return results_equal(unrounded, ref_rows, order_matters)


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
