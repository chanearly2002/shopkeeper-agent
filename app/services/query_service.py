"""
问数查询服务

负责把 API 层传入的自然语言问题转换成一次 LangGraph 工作流执行：
创建本轮输入（或回答反问的恢复指令）、组装 Runtime Context、按 thread_id 驱动多轮会话图，
消费会话图 astream 的流式输出，并统一包装成 SSE 文本返回给路由层。

- 同一个 thread_id 的请求按顺序执行（进程内的 asyncio.Lock），避免两次请求交错让历史错乱
- 注入了展示记录仓储（HTTP 服务）时，请求正常结束后把推给前端的事件序列存下来，供刷新页面、
  切换历史会话时恢复界面；中途断开的请求不保存，与检查点保持一致
"""

import asyncio
import json
import uuid
from collections import defaultdict

from langchain_huggingface import HuggingFaceEndpointEmbeddings
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.context import DataAgentContext
from app.agent.session_graph import get_session_graph
from app.agent.state import SessionState
from app.conf.app_config import app_config
from app.core.log import logger
from app.core.session_record import compact_events, exchange_title
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMySQLRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.repositories.qdrant.sql_example_qdrant_repository import (
    SqlExampleQdrantRepository,
)
from app.repositories.qdrant.term_qdrant_repository import TermQdrantRepository
from app.repositories.sqlite.session_sqlite_repository import (
    SessionSQLiteRepository,
    now_iso,
)

# 每个会话一把锁：本地单进程足够，同一会话的第二个请求会等前一个结束
_thread_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


class QueryService:
    """封装一次问数查询所需的业务编排逻辑"""

    def __init__(
        self,
        meta_mysql_repository: MetaMySQLRepository,
        embedding_client: HuggingFaceEndpointEmbeddings,
        dw_mysql_repository: DWMySQLRepository,
        column_qdrant_repository: ColumnQdrantRepository,
        metric_qdrant_repository: MetricQdrantRepository,
        value_es_repository: ValueESRepository,
        term_qdrant_repository: TermQdrantRepository,
        sql_example_qdrant_repository: SqlExampleQdrantRepository,
        session_repository: SessionSQLiteRepository | None = None,
    ):
        # MySQL 仓储分别负责元数据补全和真实数仓环境信息读取
        self.meta_mysql_repository = meta_mysql_repository
        self.dw_mysql_repository = dw_mysql_repository

        # 召回链路依赖的向量检索、Embedding 和全文检索能力由依赖层注入
        self.embedding_client = embedding_client
        self.column_qdrant_repository = column_qdrant_repository
        self.metric_qdrant_repository = metric_qdrant_repository
        self.value_es_repository = value_es_repository
        self.term_qdrant_repository = term_qdrant_repository
        self.sql_example_qdrant_repository = sql_example_qdrant_repository
        # 展示记录仓储只在 HTTP 服务里注入；调试脚本和评测不写历史会话
        self.session_repository = session_repository

    @classmethod
    def from_sessions(cls, meta_session: AsyncSession, dw_session: AsyncSession):
        """
        用两个数据库 Session 和已初始化的全局客户端组装服务

        供本地调试和评测 runner 使用；HTTP 接口通过 api/dependencies.py 的依赖注入组装
        """
        from app.clients.embedding_client_manager import embedding_client_manager
        from app.clients.es_client_manager import es_client_manager
        from app.clients.qdrant_client_manager import qdrant_client_manager

        qdrant = qdrant_client_manager.client
        return cls(
            meta_mysql_repository=MetaMySQLRepository(meta_session),
            embedding_client=embedding_client_manager.client,
            dw_mysql_repository=DWMySQLRepository(dw_session),
            column_qdrant_repository=ColumnQdrantRepository(qdrant),
            metric_qdrant_repository=MetricQdrantRepository(qdrant),
            value_es_repository=ValueESRepository(es_client_manager.client),
            term_qdrant_repository=TermQdrantRepository(qdrant),
            sql_example_qdrant_repository=SqlExampleQdrantRepository(qdrant),
        )

    def build_context(self) -> DataAgentContext:
        """组装图执行需要的外部依赖，节点通过 runtime.context 读取"""
        return DataAgentContext(
            column_qdrant_repository=self.column_qdrant_repository,
            embedding_client=self.embedding_client,
            metric_qdrant_repository=self.metric_qdrant_repository,
            value_es_repository=self.value_es_repository,
            meta_mysql_repository=self.meta_mysql_repository,
            dw_mysql_repository=self.dw_mysql_repository,
            term_qdrant_repository=self.term_qdrant_repository,
            sql_example_qdrant_repository=self.sql_example_qdrant_repository,
        )

    async def query(
        self,
        query: str,
        today: str | None = None,
        thread_id: str | None = None,
        resume: str | None = None,
    ):
        """
        在 thread_id 对应的会话里执行一轮问数，并逐段产出 SSE 消息

        - 不传 thread_id 时新建会话；第一条消息总是 session 事件，告诉前端本轮所属的会话
        - 传 resume 时表示回答上一条反问：从暂停处恢复，而不是开始新的一轮
        - 会话图在反问处暂停时，产出 clarify 事件，本次请求随即结束
        """
        thread_id = thread_id or uuid.uuid4().hex
        yield _sse({"type": "session", "thread_id": thread_id})
        async with _thread_locks[thread_id]:
            # 记录里的时间取请求开始时，与前端发送消息时显示的时间一致
            started_at = now_iso()
            events: list[dict] = []
            async for event in self._run(query, today, thread_id, resume):
                events.append(event)
                yield _sse(event)
            # 走到这里说明请求正常结束（客户端中途断开时，上面的 yield 会抛出 GeneratorExit）
            await self._record(thread_id, query, resume is not None, events, started_at)

    async def _run(
        self, query: str, today: str | None, thread_id: str, resume: str | None
    ):
        """驱动会话图执行一轮，逐个产出要推给前端的事件（dict）"""
        graph = get_session_graph()
        # Context 保存本次图执行需要复用的外部依赖，节点通过 runtime.context 读取
        context = self.build_context()
        # 会话图的 checkpointer 按 thread_id 读取和保存历史
        config = {"configurable": {"thread_id": thread_id}}
        try:
            if resume is not None:
                # 没有待回答的反问时直接恢复，图会以空输入运行，必须先检查
                if not await pending_clarification(config):
                    yield {
                        "type": "error",
                        "message": "当前会话没有待回答的反问，请直接提问",
                    }
                    return
                graph_input = Command(resume=resume)
            else:
                # 新的一轮：原话 + 本轮字段的初值；today 显式传入时覆盖会话里的“今天”。
                # 即使上一轮停在反问处，带新输入调用也会丢弃那次反问、从头开始
                graph_input = SessionState(
                    user_input=query, clarified=False, clarification=None
                )
                if today:
                    graph_input["today"] = today
            # custom 是节点写出的进度、改写、回答和结果消息；updates 用来发现 interrupt
            async for mode, chunk in graph.astream(
                input=graph_input,
                config=config,
                context=context,
                stream_mode=["custom", "updates"],
            ):
                if mode == "custom":
                    yield chunk
                elif "__interrupt__" in chunk:
                    question = chunk["__interrupt__"][0].value
                    yield {"type": "clarify", **question}
        except Exception as e:
            # 流式接口已经开始返回后不能再改 HTTP 状态码，因此把异常也包装成一条事件
            yield {"type": "error", "message": str(e)}

    async def _record(
        self,
        thread_id: str,
        query: str,
        is_resume: bool,
        events: list[dict],
        started_at: str,
    ):
        """保存这次请求的展示记录；保存失败只记日志，不影响已经返回给前端的结果"""
        if self.session_repository is None:
            return
        try:
            await self.session_repository.add_exchange(
                thread_id,
                exchange_title(query),
                query,
                is_resume,
                compact_events(events, app_config.conversation.saved_result_rows),
                started_at,
            )
        except Exception as e:
            logger.warning(f"保存会话记录失败：{e}")


async def pending_clarification(config: dict) -> dict | None:
    """会话当前是否停在反问处；是则返回反问的内容（question、options）"""
    snapshot = await get_session_graph().aget_state(config)
    for task in snapshot.tasks:
        for item in task.interrupts:
            return item.value
    return None


def _sse(event: dict) -> str:
    """
    把一条事件包装成 SSE 文本

    SSE 要求每条消息以 data: 开头，并以两个换行符结束；
    ensure_ascii=False 保留中文文案，default=str 兜底处理日期等非 JSON 类型
    """
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
