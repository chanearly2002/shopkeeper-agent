"""
会话展示记录仓储（SQLite）

两张表，与 LangGraph 检查点存在同一个 SQLite 文件里：
- chat_session：会话列表（标题取第一个问题、创建 / 更新时间、请求次数）
- chat_exchange：每次请求一条，保存用户这条消息和推给前端的事件序列（payload_json）

检查点负责让会话图“接着执行”，这两张表负责让前端“恢复成当时的样子”，两者各管各的。
一次请求只在正常结束时写入一条记录，与检查点保持一致：中途断开的请求不进入会话历史，也不写记录。
"""

import json
from datetime import datetime

import aiosqlite

SCHEMA = """
create table if not exists chat_session (
    thread_id      text primary key,
    title          text not null,
    created_at     text not null,
    updated_at     text not null,
    exchange_count integer not null default 0
);
create table if not exists chat_exchange (
    thread_id    text not null,
    seq          integer not null,
    user_text    text not null,
    is_resume    integer not null,
    payload_json text not null,
    created_at   text not null,
    primary key (thread_id, seq)
);
"""


def now_iso() -> str:
    """本地时间的 ISO 字符串，精确到秒"""
    return datetime.now().isoformat(timespec="seconds")


class SessionSQLiteRepository:
    """会话列表和每次请求的展示记录"""

    def __init__(self, connection: aiosqlite.Connection):
        self.connection = connection

    async def ensure_schema(self):
        """建表（已存在则跳过），服务启动时调用一次"""
        await self.connection.executescript(SCHEMA)
        await self.connection.commit()

    async def add_exchange(
        self,
        thread_id: str,
        title: str,
        user_text: str,
        is_resume: bool,
        events: list[dict],
        started_at: str | None = None,
    ) -> int:
        """
        追加一次请求的记录；会话不存在时用 title 新建。返回这条记录的序号

        started_at 是请求开始的时间（前端消息上显示的就是发送时间），记录在请求结束时才写入，
        不传时用当前时间；会话的 updated_at 总是写入时的时间
        """
        now = now_iso()
        started = started_at or now
        await self.connection.execute(
            "insert into chat_session (thread_id, title, created_at, updated_at) "
            "values (?, ?, ?, ?) on conflict(thread_id) do nothing",
            (thread_id, title, started, now),
        )
        async with self.connection.execute(
            "select coalesce(max(seq), 0) + 1 from chat_exchange where thread_id = ?",
            (thread_id,),
        ) as cursor:
            (seq,) = await cursor.fetchone()
        await self.connection.execute(
            "insert into chat_exchange values (?, ?, ?, ?, ?, ?)",
            (
                thread_id,
                seq,
                user_text,
                int(is_resume),
                json.dumps({"events": events}, ensure_ascii=False, default=str),
                started,
            ),
        )
        await self.connection.execute(
            "update chat_session set updated_at = ?, exchange_count = ? "
            "where thread_id = ?",
            (now, seq, thread_id),
        )
        await self.connection.commit()
        return seq

    async def list_sessions(self, limit: int = 200) -> list[dict]:
        """按最近更新排序的会话列表"""
        async with self.connection.execute(
            "select thread_id, title, created_at, updated_at, exchange_count "
            "from chat_session order by updated_at desc, rowid desc limit ?",
            (limit,),
        ) as cursor:
            rows = await cursor.fetchall()
        keys = ("thread_id", "title", "created_at", "updated_at", "exchange_count")
        return [dict(zip(keys, row)) for row in rows]

    async def get_session(self, thread_id: str) -> dict | None:
        """单个会话的基本信息，不存在时返回 None"""
        async with self.connection.execute(
            "select thread_id, title, created_at, updated_at, exchange_count "
            "from chat_session where thread_id = ?",
            (thread_id,),
        ) as cursor:
            row = await cursor.fetchone()
        keys = ("thread_id", "title", "created_at", "updated_at", "exchange_count")
        return dict(zip(keys, row)) if row else None

    async def get_exchanges(self, thread_id: str) -> list[dict]:
        """一个会话的全部请求记录，按发生顺序"""
        async with self.connection.execute(
            "select seq, user_text, is_resume, payload_json, created_at "
            "from chat_exchange where thread_id = ? order by seq",
            (thread_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [
            {
                "seq": seq,
                "user_text": user_text,
                "is_resume": bool(is_resume),
                "events": json.loads(payload)["events"],
                "created_at": created_at,
            }
            for seq, user_text, is_resume, payload, created_at in rows
        ]

    async def delete_session(self, thread_id: str) -> bool:
        """删除会话的展示记录，返回会话是否存在过"""
        cursor = await self.connection.execute(
            "delete from chat_session where thread_id = ?", (thread_id,)
        )
        existed = cursor.rowcount > 0
        await self.connection.execute(
            "delete from chat_exchange where thread_id = ?", (thread_id,)
        )
        await self.connection.commit()
        return existed
