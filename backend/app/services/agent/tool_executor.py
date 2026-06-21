"""Tool Calling 调度器（模块 5.1）。

执行单个工具调用：超时控制 + 失败重试 1 次 + 异常兜底。
任何异常都转成 {"error": ...}，保证不会中断 Agent 主循环。
"""
import asyncio
import logging

from app.services.agent.tool_registry import TOOL_REGISTRY

logger = logging.getLogger("smartcs")

MAX_TOOL_LOOPS = 5
TOOL_TIMEOUT_SECONDS = 10


async def execute(tool_name: str, arguments: dict, context: dict | None = None) -> dict:
    """执行单个工具调用（带超时与重试），始终返回 dict。"""
    context = context or {}
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None:
        return {"error": f"未知工具: {tool_name}"}

    last_error = "未知错误"
    for attempt in range(2):  # 首次 + 重试 1 次
        try:
            return await asyncio.wait_for(
                tool.handler(arguments, context), timeout=TOOL_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            last_error = "工具调用超时"
            logger.warning("工具 %s 超时（第 %d 次）", tool_name, attempt + 1)
        except Exception as e:  # noqa: BLE001 - 兜底所有异常
            last_error = str(e)
            logger.warning("工具 %s 执行失败（第 %d 次）: %s", tool_name, attempt + 1, e)

    return {"error": f"{tool_name} 执行失败: {last_error}"}
