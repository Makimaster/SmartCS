"""L2 语义推荐（模块 4.2）。

从对话提取需求标签（性别/年龄/价位/风格/场景）-> Embedding -> Milvus 商品检索
-> LLM 润色推荐理由。Prompt: prompts/product_recommend.md
"""


async def recommend(conversation_history: list[dict]) -> dict:
    """语义推荐主入口。TODO(模块4)。"""
    raise NotImplementedError


async def extract_needs(conversation_history: list[dict]) -> dict:
    """提取需求标签。TODO(模块4)。"""
    raise NotImplementedError
