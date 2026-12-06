"""
会话展示记录的纯函数工具

一次问数请求推给前端的 SSE 事件序列（进度、改写、结果、回答、反问、错误）原样保存下来，
前端恢复历史会话时用同一个事件处理函数逐条“回放”，恢复出来的样子与当时一致，不需要第二套渲染逻辑。

- compact_events：去掉 session 事件，把结果行截到上限，转成可 JSON 序列化的基础类型
- exchange_title：会话标题取第一个问题，过长时截断
- exchange_outcome：这次请求的结局（result / answer / clarify / error），用于会话列表展示

不依赖项目配置和数据库，方便单元测试
"""

from typing import Any

from app.core.conversation import to_plain

# 会话标题最长字数，侧栏放得下
TITLE_MAX_CHARS = 40
OUTCOME_TYPES = ("result", "answer", "clarify", "error")


def _plain_rows(rows: Any, limit: int) -> tuple[Any, bool]:
    """结果行截到 limit 行并转成基础类型，返回（行，是否因保存上限被截断）"""
    if not isinstance(rows, list):
        return to_plain(rows), False
    kept = [
        {k: to_plain(v) for k, v in row.items()} if isinstance(row, dict) else row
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
