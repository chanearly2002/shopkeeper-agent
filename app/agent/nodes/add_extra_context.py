"""
额外上下文补全节点

负责在 SQL 生成前补齐不来自召回结果、但模型必须知道的运行环境信息
当前包括日期信息、问题里相对时间的换算结果和数据库方言/版本，后续可继续扩展权限、租户、时区等上下文
"""

from datetime import date

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState, DateInfoState, DBInfoState
from app.conf.app_config import app_config
from app.core.log import logger
from app.core.relative_time import format_time_ranges, resolve_relative_times


async def add_extra_context(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """补齐 SQL 生成所需的日期和数据库环境信息"""

    writer = runtime.stream_writer
    step = "添加额外上下文"
    writer({"type": "progress", "step": step, "status": "running"})
    try:
        dw_mysql_repository = runtime.context["dw_mysql_repository"]

        # 当前日期信息会帮助模型处理“今天 本月 本季度 最近 N 天”等相对时间表达
        # 优先级：请求里指定的 today > 配置 agent.today > 真实当前日期
        # 评测时每道题可以指定自己的“今天”，配置则让相对时间落在数仓实际有数据的区间内
        today_str = state.get("today") or app_config.agent.today
        today = date.fromisoformat(today_str) if today_str else date.today()
        date_str = today.strftime("%Y-%m-%d")
        weekday = today.strftime("%A")
        # 季度用整数，和 dim_date.quarter 的类型一致，避免模型写出 quarter = 'Q4' 这种查不到数据的条件
        quarter = (today.month - 1) // 3 + 1
        date_info = DateInfoState(date=date_str, weekday=weekday, quarter=quarter)
        # 相对时间由程序换算成具体日期，不让模型自己推算（弱模型常把“今年”写成去年）；
        # 没有相对时间时是空串，SQL 生成提示词与原来逐字节相同
        time_ranges = format_time_ranges(
            resolve_relative_times(state["query"], today), today
        )

        # 数据库方言和版本会影响函数名 日期运算 limit 语法等 SQL 细节
        db = await dw_mysql_repository.get_db_info()
        db_info = DBInfoState(**db)
        logger.info(f"数据库信息：{db_info}")
        logger.info(f"日期信息：{date_info}")
        if time_ranges:
            logger.info(f"相对时间换算：{time_ranges.strip()}")

        writer({"type": "progress", "step": step, "status": "success"})
        return {"date_info": date_info, "time_ranges": time_ranges, "db_info": db_info}

    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
