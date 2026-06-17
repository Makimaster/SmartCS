"""低分结果应触发 LLM 质量自评（修复 #1 死代码）。"""
import pytest

from app.services.knowledge import retriever, vector_store


@pytest.fixture
def patch_pipeline(monkeypatch):
    """把检索全链路打桩：缓存空、改写/扩展原样、dense 命中一条、sparse 空、
    rerank 返回低分（< MIN_RELEVANCE_SCORE）以强制走质量自评分支。"""
    async def fake_get(key):
        return None

    async def fake_set(key, val, ex=None):
        return True

    monkeypatch.setattr(retriever.redis_client, "get", fake_get)
    monkeypatch.setattr(retriever.redis_client, "set", fake_set)

    async def fake_rewrite(q, history=None):
        return q

    async def fake_expand(q):
        return [q]

    monkeypatch.setattr(retriever, "rewrite_query", fake_rewrite)
    monkeypatch.setattr(retriever, "expand_query", fake_expand)

    async def fake_dense(texts):
        return [[0.1, 0.2, 0.3]]

    async def fake_sparse(texts):
        return [{}]

    monkeypatch.setattr(retriever.embedding, "embed_dense", fake_dense)
    monkeypatch.setattr(retriever.embedding, "embed_sparse", fake_sparse)

    async def fake_search_dense(vec, top_k=20, category=None):
        return [{
            vector_store.FIELD_ID: "doc1",
            vector_store.FIELD_QUESTION: "退货政策是什么",
            vector_store.FIELD_ANSWER: "7 天无理由退货",
            vector_store.FIELD_CATEGORY: "售后",
            vector_store.FIELD_METADATA: {},
            "score": 0.5,
        }]

    monkeypatch.setattr(retriever.vector_store, "search_dense", fake_search_dense)

    async def fake_rerank(query, docs, top_k=5):
        out = []
        for d in docs:
            d = dict(d)
            d["score"] = 0.1  # 低于默认 MIN_RELEVANCE_SCORE=0.3
            out.append(d)
        return out

    monkeypatch.setattr(retriever, "rerank", fake_rerank)


@pytest.mark.asyncio
async def test_low_score_triggers_quality_eval_and_keeps(monkeypatch, patch_pipeline):
    called = {}

    async def fake_eval(query, docs):
        called["hit"] = True
        return True  # LLM 认可

    monkeypatch.setattr(retriever, "_evaluate_quality", fake_eval)

    results = await retriever.retrieve("退货", top_k=5)
    assert called.get("hit") is True          # 死代码已复活，确实被调用
    assert len(results) == 1                   # LLM 认可 → 保留低分候选


@pytest.mark.asyncio
async def test_low_score_quality_eval_rejects(monkeypatch, patch_pipeline):
    async def fake_eval(query, docs):
        return False  # LLM 判定不可答

    monkeypatch.setattr(retriever, "_evaluate_quality", fake_eval)

    results = await retriever.retrieve("无关问题", top_k=5)
    assert results == []                       # 不可答 → 空，禁止幻觉
