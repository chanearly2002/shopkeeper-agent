"""
历史会话接口路由

- GET    /api/sessions：会话列表，按最近使用排序
- GET    /api/sessions/{thread_id}：一个会话的全部请求记录（推给前端的事件序列），以及是否停在反问处
- DELETE /api/sessions/{thread_id}：删除会话的展示记录和全部检查点

展示记录和检查点都存在本地 SQLite 文件里（conversation.sqlite_path），服务重启后仍然可用。
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path

from app.api.dependencies import get_session_repository
from app.clients.sqlite_client_manager import sqlite_client_manager
from app.repositories.sqlite.session_sqlite_repository import SessionSQLiteRepository
from app.services.query_service import pending_clarification

session_router = APIRouter()

# 与 /api/query 的 thread_id 校验一致
ThreadId = Annotated[str, Path(max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]
Repo = Annotated[SessionSQLiteRepository, Depends(get_session_repository)]


@session_router.get("/api/sessions")
async def list_sessions(repo: Repo):
    """会话列表：thread_id、标题、创建 / 更新时间、请求次数"""
    return {"sessions": await repo.list_sessions()}


@session_router.get("/api/sessions/{thread_id}")
async def get_session(thread_id: ThreadId, repo: Repo):
    """恢复一个会话：全部请求记录，以及待回答的反问（没有时为 null）"""
    session = await repo.get_session(thread_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在或已删除")
    config = {"configurable": {"thread_id": thread_id}}
    return {
        **session,
        "exchanges": await repo.get_exchanges(thread_id),
        "pending_clarify": await pending_clarification(config),
    }


@session_router.delete("/api/sessions/{thread_id}")
async def delete_session(thread_id: ThreadId, repo: Repo):
    """删除展示记录和这个会话的全部检查点"""
    existed = await repo.delete_session(thread_id)
    if sqlite_client_manager.saver is not None:
        await sqlite_client_manager.saver.adelete_thread(thread_id)
    return {"deleted": existed}
