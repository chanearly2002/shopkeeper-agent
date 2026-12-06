"""
会话展示记录的纯函数工具

一次问数请求推给前端的 SSE 事件序列（进度、改写、结果、回答、反问、错误）原样保存下来，
前端恢复历史会话时用同一个事件处理函数逐条“回放”，恢复出来的样子与当时一致，不需要第二套渲染逻辑。

- compact_events：去掉 session 事件，把结果行截到上限，取值转成与实时推送时完全相同的 JSON 值
- exchange_title：会话标题取第一个问题，过长时截断
- exchange_outcome：这次请求的结局（result / answer / clarify / error），用于会话列表展示

不依赖项目配置和数据库，方便单元测试
"""

from typing import Any

# 会话标题最长字数，侧栏放得下
TITLE_MAX_CHARS = 40
OUTCOME_TYPES = ("result", "answer", "clarify", "error")


def as_sent(value: Any) -> Any:
    """
    把结果里的值转成实时推送时前端收到的样子

    SSE 用 json.dumps(default=str) 序列化，Decimal("12.50") 到前端是 "12.50"、datetime 是
    "2025-12-01 10:00:00"；保存时按同样的规则转换，恢复出来的表格与当时看到的逐字相同
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def _plain_rows(rows: Any, limit: int) -> tuple[Any, bool]:
    """结果行截到 limit 行并按实时推送的规则转换取值，返回（行，是否因保存上限被截断）"""
    if not isinstance(rows, list):
        return rows if isinstance(rows, (dict, list)) else as_sent(rows), False
    kept = [
        {k: as_sent(v) for k, v in row.items()} if isinstance(row, dict) else row
        for row in rows[:limit]
    ]
    return kept, len(rows) > limit


def compact_events(events: list[dict], max_rows: int) -> list[dict]:
    """
    整理一次请求的事件序列用于保存

    - session 事件不保存（会话 id 本来就是记录的键）
    - result 事件的 data 最多保留 max_rows 行，超出时加 saved_truncated: true，前端据此提示
    """
    kept: list[dict] = []
    for event in events:
        if event.get("type") == "session":
            continue
        if event.get("type") == "result":
            rows, cut = _plain_rows(event.get("data"), max_rows)
            event = {**event, "data": rows}
            if cut:
                event["saved_truncated"] = True
        kept.append(event)
    return kept


def exchange_title(question: str) -> str:
    """会话标题：第一个问题去掉首尾空白，过长时截断加省略号"""
    text = " ".join(question.split())
    return text if len(text) <= TITLE_MAX_CHARS else text[: TITLE_MAX_CHARS - 1] + "…"


def exchange_outcome(events: list[dict]) -> str | None:
    """一次请求的结局：最后一个 result / answer / clarify / error 事件的类型"""
    for event in reversed(events):
        if event.get("type") in OUTCOME_TYPES:
            return event["type"]
    return None
