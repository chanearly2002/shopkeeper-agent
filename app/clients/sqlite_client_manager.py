"""
SQLite 客户端管理器

本地会话持久化用一个 SQLite 文件（conversation.sqlite_path）保存两类数据：
- LangGraph 检查点：会话图的状态（历史轮次、上一轮结果、停在反问处的暂停点），服务重启后能接着聊
- 展示记录：每次请求推给前端的事件序列，刷新页面或切换历史会话时用来恢复界面（见 SessionSQLiteRepository）

两类数据各用一个连接：检查点由 AsyncSqliteSaver 自己管理事务，展示记录的读写单独提交，
避免一个连接上交错的事务互相提交对方的半截写入。文件开启 WAL，读写可以并发。
"""

from pathlib import Path

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.conf.app_config import ConversationConfig, app_config

ROOT = Path(__file__).parents[2]


class SQLiteClientManager:
    """管理会话 SQLite 文件的两个连接和检查点保存器"""

    def __init__(self, config: ConversationConfig):
        path = Path(config.sqlite_path)
        # 相对路径按项目根目录解析，与从哪个目录启动服务无关（Windows 上也一样）
        self.path = path if path.is_absolute() else ROOT / path
        self.saver: AsyncSqliteSaver | None = None
        self.connection: aiosqlite.Connection | None = None
        self._saver_connection: aiosqlite.Connection | None = None

    async def _connect(self) -> aiosqlite.Connection:
        """打开一个连接并开启 WAL"""
        connection = await aiosqlite.connect(self.path)
        await connection.execute("PRAGMA journal_mode=WAL")
        return connection

    async def init(self):
        """创建目录、打开连接并建好检查点表；展示记录的表由仓储的 ensure_schema 建"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._saver_connection = await self._connect()
        self.saver = AsyncSqliteSaver(self._saver_connection)
        await self.saver.setup()
        self.connection = await self._connect()

    async def close(self):
        """关闭两个连接"""
        for connection in (self.connection, self._saver_connection):
            if connection is not None:
                await connection.close()
        self.connection = self._saver_connection = self.saver = None


sqlite_client_manager = SQLiteClientManager(app_config.conversation)

if __name__ == "__main__":
    import asyncio

    async def test():
        """建库建表，打印检查点表和文件位置，验证本地环境可用"""
        await sqlite_client_manager.init()
        async with sqlite_client_manager.connection.execute(
            "select name from sqlite_master where type = 'table' order by name"
        ) as cursor:
            print([row[0] for row in await cursor.fetchall()])
        print(sqlite_client_manager.path)
        await sqlite_client_manager.close()

    asyncio.run(test())
