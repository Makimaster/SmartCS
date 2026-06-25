"""Embedding 服务（模块 1.2）。

调用 DashScope（阿里云）Embedding API 生成 dense + sparse 向量。
- DashScope / 百炼的 text-embedding-v4 支持 dense 向量，sparse 通过原生接口尽力获取
- OpenAI 兼容协议，走 AsyncOpenAI 客户端
- 批量处理 + 信号量限流
"""
import asyncio
import logging
import os
from typing import Any

from openai import AsyncOpenAI

from app.config import settings

logger = logging.getLogger(__name__)

DASHSCOPE_MAX_BATCH_SIZE = 10

# ---------------------------------------------------------------------------
# 客户端初始化
# ---------------------------------------------------------------------------

def _get_api_key() -> str:
    """优先取 EMBEDDING_API_KEY，其次取 DASHSCOPE_API_KEY 环境变量。"""
    return settings.EMBEDDING_API_KEY or os.getenv("DASHSCOPE_API_KEY", "")


def _get_client() -> AsyncOpenAI:
    """懒初始化 AsyncOpenAI 客户端。"""
    return AsyncOpenAI(
        api_key=_get_api_key(),
        base_url=settings.EMBEDDING_BASE_URL,
    )


def _effective_batch_size() -> int:
    return max(1, min(settings.EMBEDDING_BATCH_SIZE, DASHSCOPE_MAX_BATCH_SIZE))


# ---------------------------------------------------------------------------
# 核心接口
# ---------------------------------------------------------------------------

async def embed_texts(texts: list[str]) -> list[dict[str, Any]]:
    """批量生成 dense + sparse 向量。

    Args:
        texts: 待向量化的文本列表

    Returns:
        [{"dense": [float, ...], "sparse": {str: float}}]
        - dense: 1024 维浮点向量
        - sparse: 稀疏向量，格式为 {token_id_str: weight}，若无则为空 dict

    Raises:
        ValueError: API Key 未配置
        RuntimeError: API 调用失败
    """
    if not texts:
        return []

    api_key = _get_api_key()
    if not api_key:
        raise ValueError(
            "Embedding API Key 未配置，请设置 EMBEDDING_API_KEY 或 DASHSCOPE_API_KEY"
        )

    results: list[dict[str, Any]] = [None] * len(texts)  # type: ignore
    semaphore = asyncio.Semaphore(settings.EMBEDDING_MAX_CONCURRENCY)

    async def _embed_batch(batch_idx: int, batch: list[str]) -> None:
        async with semaphore:
            try:
                client = _get_client()
                # DashScope / 百炼 text-embedding-v4 的 OpenAI 兼容调用
                # dimensions 参数指定 dense 向量维度
                resp = await client.embeddings.create(
                    model=settings.EMBEDDING_MODEL,
                    input=batch,
                    dimensions=settings.EMBEDDING_DIM,
                    encoding_format="float",
                )
                for i, item in enumerate(resp.data):
                    dense = item.embedding
                    # DashScope OpenAI 兼容模式不返回 sparse 向量
                    # sparse 将通过 DashScope 原生 API 获取（见 embed_sparse）
                    results[batch_idx + i] = {"dense": dense, "sparse": {}}
            except Exception as e:
                logger.error("Embedding API 调用失败: %s", e)
                raise RuntimeError(f"Embedding API 调用失败: {e}") from e

    # 分批 + 并发
    batch_size = _effective_batch_size()
    tasks = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        tasks.append(_embed_batch(i, batch))

    await asyncio.gather(*tasks)
    return results


async def embed_dense(texts: list[str]) -> list[list[float]]:
    """仅生成 dense 向量（便捷方法）。

    Returns:
        list of dense vectors, each is list[float]
    """
    results = await embed_texts(texts)
    return [r["dense"] for r in results]


async def embed_sparse(texts: list[str]) -> list[dict[str, float]]:
    """生成 sparse 向量（DashScope 原生 API）。

    DashScope 原生 Embedding API 支持通过 output_type 参数获取稀疏向量。
    若原生 API 不可用，则返回空 dict 列表（检索时降级为纯 dense）。

    Returns:
        list of sparse vectors, each is {token_str: weight}
    """
    if not texts:
        return []

    api_key = _get_api_key()
    if not api_key:
        return [{}] * len(texts)

    try:
        import httpx

        sparse_results: list[dict[str, float]] = []
        batch_size = _effective_batch_size()
        semaphore = asyncio.Semaphore(settings.EMBEDDING_MAX_CONCURRENCY)

        async def _sparse_batch(batch: list[str]) -> list[dict[str, float]]:
            async with semaphore:
                async with httpx.AsyncClient(timeout=30) as http_client:
                    resp = await http_client.post(
                        "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": settings.EMBEDDING_MODEL,
                            "input": {"texts": batch},
                            "parameters": {
                                "output_type": "sparse",  # 请求稀疏向量
                            },
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()

                    batch_sparse: list[dict[str, float]] = []
                    emb_list = data.get("output", {}).get("embeddings", [])
                    for emb in emb_list:
                        # DashScope sparse 格式: {"token_id": weight, ...}
                        sparse_dict = emb.get("sparse_embedding", {})
                        # 转为 {str: float} 格式，Milvus 要求 key 为 str
                        batch_sparse.append(
                            {str(k): float(v) for k, v in sparse_dict.items()}
                        )
                    # 不足的补空 dict
                    while len(batch_sparse) < len(batch):
                        batch_sparse.append({})
                    return batch_sparse

        # 分批
        tasks = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            tasks.append(_sparse_batch(batch))

        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        for br in batch_results:
            if isinstance(br, Exception):
                logger.warning("Sparse embedding 调用失败，降级为空: %s", br)
                sparse_results.extend([{}] * batch_size)
            else:
                sparse_results.extend(br)

        # 截断到实际长度
        return sparse_results[: len(texts)]

    except Exception as e:
        logger.warning("Sparse embedding 不可用，降级为纯 dense: %s", e)
        return [{}] * len(texts)
