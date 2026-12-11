"""
舍入复核：只靠“接受四舍五入”才判对的作答，去掉表示形式上的舍入重新执行再判

evals/compare.py 接受模型对结果做了四舍五入（ROUND 到 1~4 位小数等）。这条规则会放过影响小于
舍入精度的口径错误：fanout_05 漏了已支付过滤、按下单日期筛选，平均件数 2.1573，ROUND 到两位是
2.16，与标准值 2.1588 的舍入相同。check_dataset 只能保证本题的 trap_sql 保留两位小数后可区分，
管不到其他错误写法。

复核办法：作答判对、但关掉舍入规则就不相等时，把模型 SQL 里只影响表示形式的舍入
（ROUND、TRUNCATE、FORMAT、CAST AS DECIMAL，以及用乘除写的 FLOOR(x * 100) / 100、
CEIL(x * 100) / 100、CAST(x * 100 AS SIGNED) / 100、FLOOR(x * 100 + 0.5) / 100）去掉重新执行，用不舍入的结果再判一次：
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
- CTE、派生表的输出列被外层用来筛选、关联、分组、排序时不动，沿着引用关系一层层往里追。
  外层的列按作用域解析到它来自哪个 CTE / 派生表的第几个输出列（sqlglot 的 scope）：带表名的列只看
  那张表；不带表名的列在本层 FROM / JOIN 里所有有同名输出列的 CTE / 派生表里都算（SQL 本身没有歧义时
  只会有一个）；SELECT * 透传时继续往里找；物理表的列不影响 CTE
- SELECT DISTINCT 和 UNION（去重）里的舍入不动：舍入决定了哪些行算重复

执行 SQL 的函数由调用方传入，避免与 evals/runner.py 循环导入。
判分（judge）之外，失败归因也要做同样的复核：变异匹配（evals/diagnose.py 的 error_type）用
recheck_equal，干预实验（intervene）直接用 judge，否则舍入同样会让一个作答“等于”某个变异或标准答案
"""

from collections.abc import Awaitable, Callable

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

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


_INTEGER_TYPES = {
    exp.DataType.Type.TINYINT,
    exp.DataType.Type.SMALLINT,
    exp.DataType.Type.INT,
    exp.DataType.Type.BIGINT,
    exp.DataType.Type.UINT,
    exp.DataType.Type.UBIGINT,
}


def _unparen(node: exp.Expression) -> exp.Expression:
    """去掉外层括号"""
    while isinstance(node, exp.Paren):
        node = node.this
    return node


def _power_of_ten(node: exp.Expression) -> bool:
    """是不是 10、100、1000……这样的数字字面量"""
    node = _unparen(node)
    if not isinstance(node, exp.Literal) or node.is_string:
        return False
    try:
        value = float(node.this)
    except ValueError:
        return False
    return any(value == 10**k for k in range(1, 9))


def _scaled_rounding(node: exp.Expression) -> exp.Expression | None:
    """
    用乘除写的舍入：FLOOR(x * 100) / 100、CEIL(x * 100) / 100、CAST(x * 100 AS SIGNED) / 100、
    FLOOR(x * 100 + 0.5) / 100。是的话返回其中取整的那个节点，否则返回 None

    要求分母和放大倍数都是 10 的幂，FLOOR(age / 10) * 10 这类分桶写法不算
    """
    if not isinstance(node, exp.Div) or not _power_of_ten(node.expression):
        return None
    inner = _unparen(node.this)
    integer_cast = (
        isinstance(inner, exp.Cast)
        and inner.to is not None
        and inner.to.this in _INTEGER_TYPES
    )
    if not (isinstance(inner, (exp.Floor, exp.Ceil)) or integer_cast):
        return None
    scaled = _half_removed(_unparen(inner.this))
    if isinstance(scaled, exp.Mul) and (
        _power_of_ten(scaled.this) or _power_of_ten(scaled.expression)
    ):
        return inner
    return None


def _half_removed(node: exp.Expression) -> exp.Expression:
    """x * 100 + 0.5 去掉 + 0.5（四舍五入的手写法）"""
    if isinstance(node, exp.Add):
        for keep, half in ((node.this, node.expression), (node.expression, node.this)):
            half = _unparen(half)
            if isinstance(half, exp.Literal) and not half.is_string:
                if half.this in ("0.5", ".5"):
                    return _unparen(keep)
    return node


def _is_rounding(node: exp.Expression) -> bool:
    """是不是会丢掉精度的舍入：ROUND、TRUNCATE、FORMAT、CAST AS DECIMAL，以及用乘除写的舍入"""
    if isinstance(node, (exp.Round, exp.Trunc, exp.NumberToStr)):
        return True
    if (
        isinstance(node, exp.Cast)
        and node.to is not None
        and node.to.this == exp.DataType.Type.DECIMAL
    ):
        return True
    return _scaled_rounding(node) is not None


def _unround(node: exp.Expression) -> None:
    """原地去掉一处舍入：函数换成它的参数；FLOOR(x * 100) / 100 换成 x * 100 / 100"""
    inner = _scaled_rounding(node)
    if inner is None:
        node.replace(node.this)
        return
    # 先在原树上找到乘法（去掉 + 0.5），再替换取整节点；分子分母不变，结果等于 x
    inner.replace(_half_removed(_unparen(inner.this)).copy())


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


def _member_selects(node: exp.Expression) -> list[exp.Select]:
    """一个 SELECT 或 UNION 里按顺序的各个 SELECT（UNION 的输出列名取第一个）"""
    node = _unparen(node)
    if isinstance(node, exp.Subquery):
        return _member_selects(node.this)
    if isinstance(node, exp.SetOperation):
        return _member_selects(node.this) + _member_selects(node.expression)
    return [node] if isinstance(node, exp.Select) else []


class _Lineage:
    """把列解析到它来自哪个 CTE / 派生表的第几个输出列（基于 sqlglot 的 scope）"""

    def __init__(self, tree: exp.Expression):
        self.scopes = {id(s.expression): s for s in traverse_scope(tree)}

    def outputs(self, source: Scope, name: str) -> list[tuple[exp.Select, int]]:
        """CTE / 派生表 source 里名叫 name 的输出列：（各成员 SELECT，下标）"""
        members = _member_selects(source.expression)
        if not members:
            return []
        first = members[0]
        names = [p.alias_or_name for p in first.expressions]
        if name in names:
            i = names.index(name)
            return [(m, i) for m in members if i < len(m.expressions)]
        # SELECT * 透传：到它自己的来源里继续找
        if any(isinstance(p, exp.Star) for p in first.expressions):
            scope = self.scopes.get(id(first))
            if scope is not None:
                return self.columns_of(scope, name, None)
        return []

    def columns_of(
        self, scope: Scope, name: str, table: str | None
    ) -> list[tuple[exp.Select, int]]:
        """本层 FROM / JOIN 里，列 table.name 来自哪些 CTE / 派生表的输出列"""
        found = []
        for alias, (_, source) in scope.selected_sources.items():
            if isinstance(source, Scope) and (not table or alias == table):
                found += self.outputs(source, name)
        return found

    def resolve(self, column: exp.Column, select: exp.Select):
        """一个列（出现在 select 里）来自哪些 CTE / 派生表的输出列"""
        scope = self.scopes.get(id(select))
        if scope is None:
            return []
        return self.columns_of(scope, column.name, column.table or None)


def _semantic_outputs(
    tree: exp.Expression, selects: list[exp.Select]
) -> set[tuple[int, int]]:
    """
    被用来筛选、关联、分组、排序或比较的输出列：（id(SELECT)，下标）

    从各层的筛选、关联、分组、排序、比较位置出发，按作用域把列解析到 CTE / 派生表的输出列，
    再沿这些输出列的表达式一层层往里追
    """
    lineage = _Lineage(tree)
    marked: set[tuple[int, int]] = set()
    pending: list[tuple[exp.Select, int]] = []

    def mark(select: exp.Select, index: int) -> None:
        if (id(select), index) not in marked:
            marked.add((id(select), index))
            pending.append((select, index))

    for select in selects:
        names = [p.alias_or_name for p in select.expressions]
        for column in select.find_all(exp.Column):
            if column.find_ancestor(exp.Select) is not select:
                continue
            if not _semantic_position(column, select):
                continue
            key, _ = _clause_of(column, select)
            # GROUP BY / HAVING / ORDER BY 按别名引用本层的输出列
            if key in ("group", "having", "order") and not column.table:
                if column.name in names:
                    i = names.index(column.name)
                    projection = select.expressions[i]
                    # HAVING / ORDER BY 引用带舍入的输出列：会写进舍入后的表达式，不算
                    if key == "group" or not _has_rounding(projection):
                        mark(select, i)
                    continue
            for source_select, i in lineage.resolve(column, select):
                mark(source_select, i)
        # GROUP BY 1 / ORDER BY 1 按位置引用
        for arg in ("group", "order"):
            clause = select.args.get(arg)
            for item in clause.expressions if clause is not None else []:
                n = _ordinal(item)
                if n is None or not 1 <= n <= len(select.expressions):
                    continue
                if arg == "group" or not _has_rounding(select.expressions[n - 1]):
                    mark(select, n - 1)
    # 被用到的输出列由哪些列算出来，这些列在下一层也算被用到
    while pending:
        select, index = pending.pop()
        for column in select.expressions[index].find_all(exp.Column):
            if column.find_ancestor(exp.Select) is select:
                for source_select, i in lineage.resolve(column, select):
                    mark(source_select, i)
    return marked


def strip_rounding(sql: str) -> str | None:
    """去掉只影响表示形式的舍入（见模块说明）；没有可去掉的或解析失败时返回 None"""
    try:
        tree = sqlglot.parse_one(sql, read="mysql")
    except sqlglot.errors.ParseError:
        return None
    if tree is None:
        return None
    selects = list(tree.find_all(exp.Select))
    try:
        semantic = _semantic_outputs(tree, selects)
    except Exception:
        # sqlglot 建不出作用域（写法太特殊）时不冒险，按没有可去掉的舍入处理
        return None
    changed = False
    for select in selects:
        if _deduplicates(select) or _semantic_subquery(select):
            continue
        for position, projection in enumerate(select.expressions, 1):
            name = projection.alias_or_name
            # 被筛选、关联、分组、排序或比较用到的（包括同一层 GROUP BY 引用的）不动
            if (id(select), position - 1) in semantic:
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
                _unround(node)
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
