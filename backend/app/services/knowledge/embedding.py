"""Embedding 服务（模块 1.2）。

调用 BGE-M3 / text2vec 生成 dense + sparse 向量，批量处理 + 限流。
"""


async def embed_dense(texts: list[str]) -> list[list[float]]:
    """生成稠密向量。TODO(模块1)。"""
    raise NotImplementedError


async def embed_sparse(texts: list[str]) -> list[dict]:
    """生成稀疏向量（term -> weight）。TODO(模块1)。"""
    raise NotImplementedError
