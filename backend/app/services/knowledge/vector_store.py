"""Milvus 向量库交互（模块 1.2）。

Collection: faq_knowledge
Schema: id / question / answer / category / dense_vector / sparse_vector / metadata
索引: HNSW；按类目设置 Partition Key（产品/物流/售后/支付）。
"""


async def init_collection() -> None:
    """创建 collection 与索引（幂等）。TODO(模块1)。"""
    raise NotImplementedError


async def insert(records: list[dict]) -> int:
    """插入知识条目，返回成功条数。TODO(模块1)。"""
    raise NotImplementedError


async def delete(doc_id: str) -> bool:
    """删除条目。TODO(模块1)。"""
    raise NotImplementedError


async def search(dense_vec, sparse_vec, top_k: int = 20) -> list[dict]:
    """dense + sparse 混合召回。TODO(模块1)。"""
    raise NotImplementedError
