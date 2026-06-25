"""混合检索 + 重排（模块 1.3）。

流程：缓存检查 → 查询改写 → 查询扩展(多变体) → 多路检索 → 去重合并 → RRF融合 → Reranker重排 → 质量过滤 → LLM二次判定 → 缓存写入
低分 / 无结果时返回空，由上层回复"暂时无法回答"，禁止幻觉。
"""
import hashlib
import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx
from openai import AsyncOpenAI

from app.config import settings
from app.db.redis_client import redis_client
from app.services.knowledge import embedding, vector_store
from app.services.knowledge.query_optimizer import expand_query, rewrite_query

logger = logging.getLogger(__name__)

RERANK_ENDPOINT = "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank"


def _get_rerank_api_key() -> str:
    return (
        settings.RERANK_API_KEY
        or settings.EMBEDDING_API_KEY
        or os.getenv("DASHSCOPE_API_KEY", "")
    )


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class RetrievedDoc:
    question: str
    answer: str
    category: str
    score: float
    metadata: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 主检索入口
# ---------------------------------------------------------------------------


async def retrieve(
    query: str,
    top_k: int = 5,
    category: str | None = None,
) -> list[RetrievedDoc]:
    """主检索入口（供 Agent 的 search_faq 工具调用）。

    流程:
    1. Redis 缓存检查
    2. 查询改写（LLM）
    3. 生成 dense + sparse 向量
    4. 两路检索（dense + sparse）
    5. RRF 融合
    6. Reranker 重排
    7. 质量过滤（仅 Reranker 成功时应用阈值）
    8. 缓存写入
    """
    # 1) 缓存检查
    cache_key = _cache_key(query, category, top_k)
    try:
        cached = await redis_client.get(cache_key)
        if cached:
            logger.debug("检索命中缓存: %s", cache_key)
            return [RetrievedDoc(**d) for d in json.loads(cached)]
    except Exception as e:
        logger.warning("Redis 缓存读取失败，跳过: %s", e)

    # 2) 查询改写
    try:
        rewritten = await rewrite_query(query)
        if rewritten and rewritten != query:
            query = rewritten
    except Exception as e:
        logger.warning("查询改写失败，使用原始查询: %s", e)

    # 2b) 查询扩展：生成同义变体查询，提高召回率
    search_queries = [query]
    try:
        expanded = await expand_query(query)
        if len(expanded) > 1:
            search_queries = expanded[:3]  # 最多取 3 个变体，控制检索开销
            logger.info("查询扩展: %d 个变体 → %s", len(search_queries), search_queries)
    except Exception as e:
        logger.warning("查询扩展失败，仅使用原始查询: %s", e)

    # 3) 多查询检索：为每个变体独立执行 dense + sparse 两路检索
    candidate_top_k = settings.RETRIEVE_CANDIDATE_TOP_K
    all_dense_hits: list[dict] = []
    all_sparse_hits: list[dict] = []

    for sq in search_queries:
        # 3a) 生成 dense 向量
        try:
            dense_vecs = await embedding.embed_dense([sq])
            if dense_vecs:
                dense_hits = await vector_store.search_dense(
                    dense_vecs[0], top_k=candidate_top_k, category=category
                )
                all_dense_hits.extend(dense_hits)
        except Exception as e:
            logger.warning("变体 '%s' dense 检索失败: %s", sq, e)

        # 3b) 生成 sparse 向量
        try:
            sparse_vecs = await embedding.embed_sparse([sq])
            if sparse_vecs and sparse_vecs[0]:
                sparse_hits = await vector_store.search_sparse(
                    sparse_vecs[0], top_k=candidate_top_k, category=category
                )
                all_sparse_hits.extend(sparse_hits)
        except Exception as e:
            logger.warning("变体 '%s' sparse 检索失败: %s", sq, e)

    if not all_sparse_hits:
        logger.info("本次检索未获得 sparse 结果，退化为纯 dense 检索")
    if not all_dense_hits and not all_sparse_hits:
        return []

    # 4) 按 ID 去重合并（同一文档在多变体中出现时保留最高分）
    dense_hits = _dedup_by_id(all_dense_hits)
    sparse_hits = _dedup_by_id(all_sparse_hits)

    # 5) RRF 融合
    if sparse_hits:
        fused = rrf_fuse(dense_hits, sparse_hits, k=settings.RRF_K)
    else:
        # 降级：无 sparse 结果时直接用 dense
        fused = dense_hits

    if not fused:
        return []

    # 6) Reranker 重排
    reranked_success = False
    try:
        reranked = await rerank(query, fused, top_k=top_k)
        if reranked:
            fused = reranked
            reranked_success = True
    except Exception as e:
        logger.warning("Reranker 失败，降级使用 RRF 融合结果: %s", e)
        fused = fused[:top_k]

    # 7) 组装结果（Reranker 成功时按阈值过滤尾部低分；统一截断到 top_k）
    results: list[RetrievedDoc] = []
    for hit in fused[:top_k]:
        doc = _to_doc(hit)
        if reranked_success and doc.score < settings.MIN_RELEVANCE_SCORE:
            logger.debug("过滤低分结果: score=%.4f < %.2f", doc.score, settings.MIN_RELEVANCE_SCORE)
            continue
        results.append(doc)

    # 7b) 低分兜底：阈值过滤后全空（说明 top 分也低于阈值），交 LLM 二次判定。
    #     可答 → 采用低分候选；不可答或 LLM 失败 → 返回空，避免幻觉。
    if reranked_success and not results:
        fallback = [_to_doc(hit) for hit in fused[:top_k]]
        if not fallback:
            return []
        try:
            if await _evaluate_quality(query, fallback):
                logger.info("质量自评判定可答，采用低分候选 (top_score=%.4f)", fallback[0].score)
                results = fallback
            else:
                logger.info("质量自评判定不可答，返回空 (top_score=%.4f)", fallback[0].score)
                return []
        except Exception as e:
            logger.warning("质量自评失败，按低分拒绝返回空: %s", e)
            return []

    # 8) 缓存写入
    if results:
        try:
            cache_data = json.dumps([asdict(r) for r in results], ensure_ascii=False)
            await redis_client.set(cache_key, cache_data, ex=settings.RAG_CACHE_TTL)
        except Exception as e:
            logger.warning("Redis 缓存写入失败，跳过: %s", e)

    return results


# ---------------------------------------------------------------------------
# 去重合并
# ---------------------------------------------------------------------------


def _dedup_by_id(hits: list[dict]) -> list[dict]:
    """多变体检索结果按文档 ID 去重，同一 ID 保留最高分。"""
    seen: dict[str, dict] = {}
    for hit in hits:
        doc_id = hit.get(vector_store.FIELD_ID, "")
        if not doc_id:
            continue
        if doc_id not in seen or hit.get("score", 0) > seen[doc_id].get("score", 0):
            seen[doc_id] = hit
    return list(seen.values())


def _to_doc(hit: dict) -> RetrievedDoc:
    """检索 hit dict → RetrievedDoc。"""
    return RetrievedDoc(
        question=hit.get(vector_store.FIELD_QUESTION, ""),
        answer=hit.get(vector_store.FIELD_ANSWER, ""),
        category=hit.get(vector_store.FIELD_CATEGORY, ""),
        score=hit.get("score", 0.0),
        metadata=hit.get(vector_store.FIELD_METADATA, {}),
    )


# ---------------------------------------------------------------------------
# RRF 融合
# ---------------------------------------------------------------------------


def rrf_fuse(
    dense_hits: list[dict],
    sparse_hits: list[dict],
    k: int = 60,
) -> list[dict]:
    """Reciprocal Rank Fusion 融合两路结果。

    RRF 分数 = Σ 1/(k + rank_i)
    两路结果按 ID 去重，按 RRF 分数降序排列。
    """
    rrf_scores: dict[str, float] = {}
    doc_map: dict[str, dict] = {}

    for rank, hit in enumerate(dense_hits, start=1):
        doc_id = hit.get(vector_store.FIELD_ID, "")
        if not doc_id:
            continue
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k + rank)
        doc_map[doc_id] = hit

    for rank, hit in enumerate(sparse_hits, start=1):
        doc_id = hit.get(vector_store.FIELD_ID, "")
        if not doc_id:
            continue
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k + rank)
        # sparse 侧的结果如果已存在于 doc_map，保留 dense 侧（内容一致）
        if doc_id not in doc_map:
            doc_map[doc_id] = hit

    # 按 RRF 分数降序
    sorted_ids = sorted(rrf_scores, key=rrf_scores.get, reverse=True)  # type: ignore

    results = []
    for doc_id in sorted_ids:
        doc = doc_map[doc_id].copy()
        doc["score"] = rrf_scores[doc_id]
        results.append(doc)

    return results


# ---------------------------------------------------------------------------
# Reranker
# ---------------------------------------------------------------------------


async def rerank(query: str, docs: list[dict], top_k: int = 5) -> list[dict]:
    """DashScope Reranker 重排。

    调用 DashScope Rerank API 对候选文档重排，返回 Top-K。
    失败时抛出异常，由调用方降级处理。
    """
    api_key = _get_rerank_api_key()
    if not api_key:
        raise ValueError("Rerank API Key 未配置（需设置 RERANK_API_KEY 或 EMBEDDING_API_KEY）")

    # 构建文档列表
    documents: list[str] = []
    for doc in docs:
        question = doc.get(vector_store.FIELD_QUESTION, "")
        answer = doc.get(vector_store.FIELD_ANSWER, "")
        documents.append(f"{question}\n{answer}" if question else answer)

    if not documents:
        return []

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            RERANK_ENDPOINT,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.RERANKER_MODEL,
                "input": {
                    "documents": documents,
                    "query": query,
                },
                "parameters": {
                    "top_n": top_k,
                    "return_documents": False,
                },
            },
        )
        resp.raise_for_status()
        data = resp.json()

    # 解析重排结果
    rerank_results = data.get("output", {}).get("results", [])
    results = []
    for item in rerank_results:
        idx = item.get("index", -1)
        if 0 <= idx < len(docs):
            doc = docs[idx].copy()
            doc["score"] = item.get("relevance_score", 0.0)
            results.append(doc)

    return results


# ---------------------------------------------------------------------------
# 质量自评
# ---------------------------------------------------------------------------

_EVAL_PROMPT_DIR = Path(__file__).parent / "prompts"


async def _evaluate_quality(query: str, docs: list[RetrievedDoc]) -> bool:
    """LLM 二次判定检索结果能否回答用户问题。"""
    template = (_EVAL_PROMPT_DIR / "evaluate_result.md").read_text(encoding="utf-8")
    candidates = "\n".join(
        f"{i+1}. [{d.category}] {d.answer[:300]}" for i, d in enumerate(docs[:5])
    )
    prompt = template.format(query=query, candidates=candidates)

    client = AsyncOpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
    resp = await client.chat.completions.create(
        model=settings.LLM_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=128,
        response_format={"type": "json_object"},
    )
    result = json.loads(resp.choices[0].message.content)
    return result.get("can_answer", True)


# ---------------------------------------------------------------------------
# 缓存
# ---------------------------------------------------------------------------


def _cache_key(query: str, category: str | None = None, top_k: int = 5) -> str:
    """生成 Redis 缓存 key: rag:{md5(query:category:top_k)}"""
    raw = f"{query}:{category or ''}:{top_k}"
    md5 = hashlib.md5(raw.encode()).hexdigest()
    return f"rag:{md5}"
