"""查询优化（模块 1.3）：问题改写 + 查询扩展。"""


async def rewrite_query(query: str, history: list[dict] | None = None) -> str:
    """补全省略、纠正错别字（结合对话历史）。TODO(模块1)。"""
    raise NotImplementedError


async def expand_query(query: str) -> list[str]:
    """同义词 / 近义词扩展。TODO(模块1)。"""
    raise NotImplementedError
