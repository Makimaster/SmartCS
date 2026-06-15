"""混合检索 + 重排（模块 1.3）。

流程：dense + sparse 召回 -> RRF 融合 -> BGE-Reranker 重排 Top-20 -> 返回 Top-5。
低分 / 无结果时返回空，由上层回复"暂时无法回答"，禁止幻觉。
结果走 Redis 缓存，TTL=1h。
"""
from dataclasses import dataclass


@dataclass
class RetrievedDoc:
    question: str
    answer: str
    category: str
    score: float


async def retrieve(query: str, top_k: int = 5) -> list[RetrievedDoc]:
    """主检索入口（供 Agent 的 search_faq 工具调用）。TODO(模块1)。"""
    raise NotImplementedError


def rrf_fuse(dense_hits: list, sparse_hits: list, k: int = 60) -> list:
    """Reciprocal Rank Fusion 融合两路结果。TODO(模块1)。"""
    raise NotImplementedError


async def rerank(query: str, docs: list, top_k: int = 5) -> list:
    """BGE-Reranker 重排。TODO(模块1)。"""
    raise NotImplementedError
