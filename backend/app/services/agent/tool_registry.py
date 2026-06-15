"""工具注册表（模块 5.1）。

统一管理各模块提供的 Tool，供 LLM Tool Calling 选择。
每个工具封装为 {name, description, parameters(JSON Schema), handler}。

工具清单（对接各模块）：
  search_faq(query)          -> 模块1 retriever.retrieve
  query_order(phone)         -> 模块3 order_service.query_by_phone
  track_logistics(order_id)  -> 模块3 logistics_service.track
  create_ticket(type, desc)  -> 模块3 ticket_service.create
  recommend_products(context)-> 模块4 strategies.recommend
  escalate_to_human(reason)  -> 模块2 escalation.create_handoff_ticket
"""
from collections.abc import Awaitable, Callable
from dataclasses import dataclass


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema
    handler: Callable[..., Awaitable]


# 工具注册表：各模块完成后在此登记自己的工具
TOOL_REGISTRY: dict[str, Tool] = {}


def register(tool: Tool) -> None:
    TOOL_REGISTRY[tool.name] = tool


def get_tool_specs() -> list[dict]:
    """返回供 LLM 使用的工具描述列表。TODO(模块5): 组装成 OpenAI tools 格式。"""
    raise NotImplementedError
