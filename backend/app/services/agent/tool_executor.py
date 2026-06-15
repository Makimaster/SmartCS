"""Tool Calling 调度器（模块 5.1）。

解析 LLM 返回的 tool_call -> 执行对应 handler -> 结果回传 LLM -> 继续推理。
约束：最大循环 5 轮防死循环；单次工具调用超时 ≤ 10s；失败重试 1 次后降级。
"""
from app.services.agent.tool_registry import TOOL_REGISTRY

MAX_TOOL_LOOPS = 5
TOOL_TIMEOUT_SECONDS = 10


async def execute(tool_name: str, arguments: dict):
    """执行单个工具调用（带超时与重试）。TODO(模块5)。"""
    raise NotImplementedError
