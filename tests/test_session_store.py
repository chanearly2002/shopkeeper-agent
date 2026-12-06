"""会话持久化的测试：展示记录的整理（纯函数）和 SQLite 仓储的读写"""

import asyncio
import json
from datetime import date, datetime
from decimal import Decimal

import aiosqlite

from app.core.session_record import (
    TITLE_MAX_CHARS,
    compact_events,
    exchange_outcome,
    exchange_title,
)
from app.repositories.sqlite.session_sqlite_repository import SessionSQLiteRepository

EVENTS = [
    {"type": "session", "thread_id": "t1"},
    {"type": "progress", "step": "生成SQL", "status": "running"},
    {
        "type": "rewrite",
        "standalone_question": "2025 年华东的销售额",
        "intent": "followup",
    },
    {
        "type": "result",
        "data": [
            {"日期": date(2025, 12, 1), "销售额": Decimal("12.50")},
            {"日期": date(2025, 12, 2), "销售额": Decimal("8")},
            {"日期": date(2025, 12, 3), "销售额": Decimal("1.25")},
        ],
        "sql": "select 1",
        "truncated": False,
        "max_rows": 1000,
    },
]


def test_compact_events_drops_session_and_caps_rows():
    events = compact_events(EVENTS, max_rows=2)
    assert [e["type"] for e in events] == ["progress", "rewrite", "result"]
    result = events[-1]
    # 只保留前 2 行，取值与实时推送（json.dumps(default=str)）时完全相同
    assert result["data"] == [
        {"日期": "2025-12-01", "销售额": "12.50"},
        {"日期": "2025-12-02", "销售额": "8"},
    ]
    assert result["saved_truncated"] is True
    # 没超过上限时不加标记，原事件不被修改
    assert "saved_truncated" not in compact_events(EVENTS, max_rows=10)[-1]
    assert EVENTS[-1]["data"][0]["销售额"] == Decimal("12.50")


def test_saved_values_match_sse():
    row = {
        "金额": Decimal("9931711.70"),
        "时间": datetime(2025, 12, 1, 10, 0),
        "人数": 3,
        "比例": 0.25,
        "名称": "华东",
        "空": None,
    }
    sent = json.loads(json.dumps(row, ensure_ascii=False, default=str))
    saved = compact_events([{"type": "result", "data": [row]}], max_rows=10)
    assert saved[0]["data"] == [sent]


def test_title_and_outcome():
    assert exchange_title("  2025 年\n华东的销售额  ") == "2025 年 华东的销售额"
    long = "问" * 100
    assert len(exchange_title(long)) == TITLE_MAX_CHARS and exchange_title(
        long
    ).endswith("…")
    assert exchange_outcome(EVENTS) == "result"
    assert exchange_outcome([{"type": "progress"}]) is None


def test_repository_roundtrip(tmp_path):
    async def run():
        async with aiosqlite.connect(tmp_path / "agent.sqlite") as conn:
            repo = SessionSQLiteRepository(conn)
            await repo.ensure_schema()
            await repo.ensure_schema()  # 重复建表不报错

            events = compact_events(EVENTS, max_rows=200)
            assert (
                await repo.add_exchange("a", "第一个问题", "第一个问题", False, events)
                == 1
            )
            # 同一会话再加一条：标题保持第一个问题，序号递增
            assert (
                await repo.add_exchange("a", "第二个问题", "第二个问题", False, []) == 2
            )
            # 记录时间取请求开始时；会话的更新时间是写入时
            await repo.add_exchange(
                "b", "另一个会话", "另一个会话", False, [], "2000-01-01T08:00:00"
            )
            (b_exchange,) = await repo.get_exchanges("b")
            assert b_exchange["created_at"] == "2000-01-01T08:00:00"
            assert (await repo.get_session("b"))["updated_at"] > "2000-01-01T08:00:00"

            sessions = await repo.list_sessions()
            # 最近更新的在前；同一秒内按写入顺序
            assert [s["thread_id"] for s in sessions] == ["b", "a"]
            a = await repo.get_session("a")
            assert (a["title"], a["exchange_count"]) == ("第一个问题", 2)
            assert await repo.get_session("missing") is None

            exchanges = await repo.get_exchanges("a")
            assert [e["seq"] for e in exchanges] == [1, 2]
            assert exchanges[0]["events"] == events and not exchanges[0]["is_resume"]

            assert await repo.delete_session("a") is True
            assert await repo.get_exchanges("a") == []
            assert await repo.delete_session("a") is False
            assert [s["thread_id"] for s in await repo.list_sessions()] == ["b"]

    asyncio.run(run())
