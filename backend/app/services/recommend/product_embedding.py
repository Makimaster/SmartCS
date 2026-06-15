"""商品向量化（模块 4.2）。

商品名称+描述+类目 拼接 -> Embedding -> Milvus collection: product_embeddings。
商品变更时增量同步。
"""


async def sync_product(product_id: int) -> None:
    """单个商品向量化入库（增量）。TODO(模块4)。"""
    raise NotImplementedError


async def rebuild_all() -> int:
    """全量重建商品向量，返回处理条数。TODO(模块4)。"""
    raise NotImplementedError
