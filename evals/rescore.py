"""
用当前判分规则给已提交的评测结果重新判分（只连 MySQL，不调用 LLM）

判分规则改动之后（如舍入复核，见 evals/rounding.py；定点数标准值的精度规则，见 evals/compare.py
规则 6），已提交结果的判定可能不再成立。本模块对每次有 SQL、能执行的作答重新执行模型 SQL 和标准 SQL，
按 evals/rounding.py 的 judge 再判一次：
- 判定不变：只记下舍入复核的结论（rounding_check，需要复核时才有）
- 由对变错：补上失败环节、错误类型（变异匹配）和结构差异，与 runner 答错时的处理相同
- 由错变对：失败环节改为通过，清掉错误类型和结构差异

问数流程报错、没有 SQL 的作答不重判（判分没有用到它们的结果）；直接基于结果回答的多轮作答也不重判。
用法：
    uv run python -m evals.rescore evals/results/glm-5.3-flash/quickfix           # 只看变化
    uv run python -m evals.rescore evals/results/*/* --write                       # 写回结果文件
写回时重算 summary.json（原来的准确率记在 meta.accuracy_before_rescore），重新生成 summary.md，
保留原报告里“与基线比较”一节和末尾以“> ”开头的说明
"""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from evals.dataset import load_dataset
from evals.diagnose import _dataset_of, _try, error_type, explain
from evals.rounding import judge
from evals.scoring import (
    STAGE_INVALID_SQL,
    STAGE_PASS,
    CaseResult,
    TurnResult,
    attribute_failure,
    attribute_turn_failure,
    render_dialog_markdown,
    render_markdown,
    summarize,
    summarize_dialogs,
)

REGRESSION_HEADER = "## 与基线比较"


async def rescore(run_dir: Path) -> tuple[list[dict], list[dict]]:
    """重判一次评测：返回（全部作答，判定变化或做了舍入复核的作答）"""
    from app.clients.mysql_client_manager import dw_mysql_client_manager
    from evals.runner import execute

    rows = [
        json.loads(line)
        for line in (run_dir / "results.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]
    multiturn = any("turn" in r for r in rows)
    items = {i["id"]: i for i in load_dataset(_dataset_of(run_dir, multiturn))}
    gold_cache: dict = {}
    mutant_cache: dict = {}
    changes = []
    dw_mysql_client_manager.init()
    try:
        for r in rows:
            if not r.get("sql") or r.get("stage") == STAGE_INVALID_SQL:
                continue
            item = items[r["case_id"]]
            t = (r.get("turn") or 1) - 1
            turn = item["turns"][t]
            today = item.get("today")
            key = (item["id"], t)
            if key not in gold_cache:
                gold_cache[key] = await execute(turn["gold_sql"], today)
            gold = gold_cache[key]
            pred = await _try(execute, r["sql"], today)
            if pred is None:
                continue
            passed, check = await judge(
                r["sql"], pred, gold, bool(turn.get("order_matters")), today, execute
            )
            was = r["passed"]
            if check is None and passed == was:
                continue
            r["rounding_check"] = check
            changes.append(
                {
                    "case": f"{r['case_id']}#{r['variant']}",
                    "before": was,
                    "passed": passed,
                    "check": check or "判分规则改动后判对",
                }
            )
            if passed == was:
                continue
            r["passed"] = passed
            if passed:
                r["stage"], r["error_type"], r["diff_facts"] = STAGE_PASS, None, []
                continue
            common = dict(
                error=r.get("error"),
                sql=r["sql"],
                recall_missing=r.get("recall_missing"),
                filter_missing=r.get("filter_missing"),
                sql_executable=True,
            )
            r["stage"] = (
                attribute_turn_failure(intent_correct=r.get("intent_correct"), **common)
                if multiturn
                else attribute_failure(**common)
            )
            r["error_type"] = await error_type(
                turn, item["category"], today, pred, gold, execute, mutant_cache, key
            )
            r["diff_facts"] = explain(r["sql"], turn["gold_sql"])
    finally:
        await dw_mysql_client_manager.close()
    return rows, changes


def _regression_block(md: str) -> str:
    """原报告里“与基线比较”一节（重新生成报告时没有基线，原样搬过来）"""
    if REGRESSION_HEADER not in md:
        return ""
    rest = md.split(REGRESSION_HEADER, 1)[1]
    body = rest.split("\n## ", 1)[0]
    return REGRESSION_HEADER + body.rstrip() + "\n\n"


def write_back(run_dir: Path, rows: list[dict]) -> dict:
    """写回 results.jsonl，重算 summary.json，重新生成 summary.md；返回新的汇总"""
    multiturn = any("turn" in r for r in rows)
    kind = TurnResult if multiturn else CaseResult
    # intent_correct 是 TurnResult 的属性，不是构造参数
    results = [
        kind(**{k: v for k, v in r.items() if k != "intent_correct"}) for r in rows
    ]
    (run_dir / "results.jsonl").write_text(
        "".join(json.dumps(r.to_dict(), ensure_ascii=False) + "\n" for r in results),
        encoding="utf-8",
    )
    path = run_dir / "summary.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    meta = old["meta"]
    meta.setdefault("accuracy_before_rescore", old.get("accuracy"))
    meta["rescored_rounding"] = (
        f"{date.today().isoformat()} 用 evals/rescore.py 重判：只靠舍入规则判对的作答，"
        "去掉输出列上的舍入函数重新执行再判（evals/rounding.py）"
    )
    summary = summarize_dialogs(results) if multiturn else summarize(results)
    path.write_text(
        json.dumps({"meta": meta, **summary}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    md_path = run_dir / "summary.md"
    old_md = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
    notes = [line for line in old_md.rstrip().splitlines() if line.startswith("> ")]
    render = render_dialog_markdown if multiturn else render_markdown
    text = render(summary, results, meta)
    block = _regression_block(old_md)
    if block:
        # 放在第一个二级标题之前，与 runner 生成的报告位置相同
        head, sep, tail = text.partition("\n## ")
        text = head.rstrip() + "\n\n" + block + sep.lstrip("\n") + tail
    text = text.rstrip()
    if notes:
        text += "\n\n" + "\n".join(notes)
    md_path.write_text(text + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(
        description="用当前判分规则给已提交的评测结果重新判分（不调用 LLM）"
    )
    parser.add_argument(
        "run_dirs", nargs="+", type=Path, help="含 results.jsonl 的目录"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="写回 results.jsonl、summary.json、summary.md",
    )
    args = parser.parse_args()
    for run_dir in args.run_dirs:
        if not (run_dir / "results.jsonl").exists():
            continue
        rows, changes = asyncio.run(rescore(run_dir))
        down = sum(c["before"] and not c["passed"] for c in changes)
        up = sum(not c["before"] and c["passed"] for c in changes)
        print(
            f"== {run_dir}：记录 {len(changes)} 次，由对变错 {down} 次，由错变对 {up} 次"
        )
        for c in changes:
            flip = (
                "不变"
                if c["before"] == c["passed"]
                else ("对→错" if c["before"] else "错→对")
            )
            print(f"   {c['case']:<32} {flip}  {c['check']}")
        if args.write and changes:
            summary = write_back(run_dir, rows)
            print(f"   已写回，准确率 {summary['accuracy']:.1%}")


if __name__ == "__main__":
    main()
