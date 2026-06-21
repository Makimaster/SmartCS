# 模块 1 RAG 缺陷修复 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在模块 1（知识库 / RAG）自有范围内，修复 4 个真实正确性缺陷 + 4 个低风险小清理，并把跨模块约定写进数据契约文档，不改任何别人模块的代码。

**Architecture:** 全部改动落在 `backend/app/services/knowledge/`、`backend/app/api/knowledge.py`、`backend/app/config.py`（仅读）与 `docs/`。采用 TDD：纯函数（缓存 key、字节截断）写单测；带外部依赖的逻辑（检索质量自评、上传幂等）用 monkeypatch 打桩，不连真实 Milvus/Redis/LLM。每个任务独立提交。

**Tech Stack:** Python 3.11、FastAPI、pytest 8.3 + pytest-asyncio 0.25、pymilvus 2.5、openai(兼容协议)、httpx、redis.asyncio。

**分支：** 当前 `feat-chengkai-rag`，所有提交都在此分支。

**不在本计划范围（已与用户确认，仅文档化、不改代码）：** 共享 LLM 客户端 stub（#5）、`retrieve` 返回类型序列化（#7）、对话历史透传（#8）——这些是模块 5/组长的职责，仅在 Task 7 写进契约文档。

---

## File Structure

| 文件 | 改动 | 责任 |
|------|------|------|
| `backend/pytest.ini` | 新建 | 开启 pytest-asyncio auto 模式，使异步测试可直接收集 |
| `backend/app/services/knowledge/retriever.py` | 修改 | #1 质量自评死代码、#2b 缓存 key 漏 top_k、#13 重复日志、#12 sparse 诊断日志 |
| `backend/app/services/knowledge/vector_store.py` | 修改 | #2 字节安全截断，防 VARCHAR 溢出 |
| `backend/app/api/knowledge.py` | 修改 | #4 上传幂等、#10 使用 settings.UPLOAD_DIR |
| `backend/app/services/knowledge/embedding.py` | 修改 | #11 删除误导性 HF_ENDPOINT 副作用 |
| `backend/tests/test_retriever_cache_key.py` | 新建 | #2b/#3 缓存 key 单测 |
| `backend/tests/test_vector_store_truncate.py` | 新建 | #2 截断单测 |
| `backend/tests/test_retriever_quality_eval.py` | 新建 | #1 质量自评可达性测试 |
| `backend/tests/test_knowledge_upload_dedup.py` | 新建 | #4 上传幂等测试 |
| `docs/data-contracts.md` | 修改 | 登记模块 1 接口契约 + 跨模块约定（#5/#6/#7/#8）|

---

## Task 1: 开启 pytest 异步测试支持

**Files:**
- Create: `backend/pytest.ini`

- [ ] **Step 1: 创建 pytest 配置**

`backend/pytest.ini`:

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

- [ ] **Step 2: 确认现有冒烟测试仍通过**

Run: `cd backend && pytest tests/test_health.py -v`
Expected: PASS（`test_health` 1 passed）

- [ ] **Step 3: Commit**

```bash
git add backend/pytest.ini
git commit -m "test: 开启 pytest-asyncio auto 模式，支持模块1异步单测"
```

---

## Task 2: 修复 #3 检索缓存 key 漏 top_k

**问题：** [retriever.py:339-343](../../../backend/app/services/knowledge/retriever.py#L339-L343) 的 `_cache_key(query, category)` 不含 `top_k`。先以 `top_k=5` 命中缓存后，`top_k=20` 的请求只会拿到 5 条旧结果。

**Files:**
- Modify: `backend/app/services/knowledge/retriever.py`
- Test: `backend/tests/test_retriever_cache_key.py`

- [ ] **Step 1: 写失败测试**

`backend/tests/test_retriever_cache_key.py`:

```python
"""缓存 key 必须随 top_k 变化（修复 #3）。"""
from app.services.knowledge import retriever


def test_cache_key_varies_by_top_k():
    assert retriever._cache_key("q", None, 5) != retriever._cache_key("q", None, 20)


def test_cache_key_stable_for_same_args():
    assert retriever._cache_key("退货", "售后", 5) == retriever._cache_key("退货", "售后", 5)


def test_cache_key_varies_by_category():
    assert retriever._cache_key("q", "售后", 5) != retriever._cache_key("q", "物流", 5)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && pytest tests/test_retriever_cache_key.py -v`
Expected: FAIL（`test_cache_key_varies_by_top_k` 处 `TypeError: _cache_key() takes ... 2 positional arguments but 3 were given`）

- [ ] **Step 3: 修改 `_cache_key` 签名，纳入 top_k**

把 [retriever.py:339-343](../../../backend/app/services/knowledge/retriever.py#L339-L343) 替换为：

```python
def _cache_key(query: str, category: str | None = None, top_k: int = 5) -> str:
    """生成 Redis 缓存 key: rag:{md5(query:category:top_k)}"""
    raw = f"{query}:{category or ''}:{top_k}"
    md5 = hashlib.md5(raw.encode()).hexdigest()
    return f"rag:{md5}"
```

- [ ] **Step 4: 更新调用处传入 top_k**

把 [retriever.py:60](../../../backend/app/services/knowledge/retriever.py#L60) 这一行：

```python
    cache_key = _cache_key(query, category)
```

改为：

```python
    cache_key = _cache_key(query, category, top_k)
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && pytest tests/test_retriever_cache_key.py -v`
Expected: PASS（3 passed）

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/knowledge/retriever.py backend/tests/test_retriever_cache_key.py
git commit -m "fix(rag): 缓存 key 纳入 top_k，避免不同 top_k 复用旧结果 (#3)"
```

---

## Task 3: 修复 #2 表格/长答案 VARCHAR 溢出

**问题：** [vector_store.py:99](../../../backend/app/services/knowledge/vector_store.py#L99) `answer` 字段 `max_length=4096`，但 chunker 把整张表格作为不切分的单 chunk。超长内容入库会被 Milvus 拒绝，该条目静默丢失。入库前做**字节安全截断**（按 UTF-8 字节截断，既满足字符上限也满足字节上限，且不切坏多字节汉字）。

**Files:**
- Modify: `backend/app/services/knowledge/vector_store.py`
- Test: `backend/tests/test_vector_store_truncate.py`

- [ ] **Step 1: 写失败测试**

`backend/tests/test_vector_store_truncate.py`:

```python
"""入库前字节安全截断，防 VARCHAR 溢出（修复 #2）。"""
from app.services.knowledge import vector_store


def test_truncate_ascii_cuts_to_limit():
    assert vector_store._truncate_to_bytes("hello", 3) == "hel"


def test_truncate_returns_original_when_within_limit():
    assert vector_store._truncate_to_bytes("hi", 10) == "hi"


def test_truncate_does_not_break_multibyte_char():
    # 每个汉字 UTF-8 占 3 字节；限 7 字节只能放下 2 个完整汉字（6 字节），
    # 第 3 个汉字被部分截断的字节应被丢弃，而不是产生乱码。
    out = vector_store._truncate_to_bytes("退货政策", 7)
    assert out == "退货"
    assert len(out.encode("utf-8")) <= 7
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && pytest tests/test_vector_store_truncate.py -v`
Expected: FAIL（`AttributeError: module 'app.services.knowledge.vector_store' has no attribute '_truncate_to_bytes'`）

- [ ] **Step 3: 新增常量与截断辅助函数**

在 [vector_store.py:41](../../../backend/app/services/knowledge/vector_store.py#L41) 字段名常量块之后、`# 客户端管理` 注释之前，插入：

```python
# VARCHAR 字节上限（与 init_collection 中 Schema 的 max_length 对齐）
MAX_QUESTION_BYTES = 1024
MAX_ANSWER_BYTES = 4096


def _truncate_to_bytes(s: str, max_bytes: int) -> str:
    """按 UTF-8 字节安全截断，不切坏多字节字符。

    截到 max_bytes 字节既保证字节数达标，也保证字符数 <= max_bytes，
    因此对 Milvus VARCHAR（无论按字符还是字节计长）都安全。
    """
    encoded = s.encode("utf-8")
    if len(encoded) <= max_bytes:
        return s
    return encoded[:max_bytes].decode("utf-8", errors="ignore")
```

- [ ] **Step 4: 在 insert 中应用截断**

在 [vector_store.py:178-185](../../../backend/app/services/knowledge/vector_store.py#L178-L185) 的补全循环里，把：

```python
    # 补全 id
    for r in records:
        if FIELD_ID not in r or not r[FIELD_ID]:
            r[FIELD_ID] = str(uuid.uuid4())
        # 确保 metadata 是 dict（Milvus JSON 字段要求）
        if FIELD_METADATA not in r:
            r[FIELD_METADATA] = {}
        elif isinstance(r[FIELD_METADATA], str):
            r[FIELD_METADATA] = json.loads(r[FIELD_METADATA])
```

替换为：

```python
    # 补全 id + 截断超长文本，防 VARCHAR 溢出
    for r in records:
        if FIELD_ID not in r or not r[FIELD_ID]:
            r[FIELD_ID] = str(uuid.uuid4())
        # 确保 metadata 是 dict（Milvus JSON 字段要求）
        if FIELD_METADATA not in r:
            r[FIELD_METADATA] = {}
        elif isinstance(r[FIELD_METADATA], str):
            r[FIELD_METADATA] = json.loads(r[FIELD_METADATA])
        # 字节安全截断 question / answer
        if isinstance(r.get(FIELD_QUESTION), str):
            original = r[FIELD_QUESTION]
            r[FIELD_QUESTION] = _truncate_to_bytes(original, MAX_QUESTION_BYTES)
            if r[FIELD_QUESTION] != original:
                logger.warning("question 超长已截断: %d -> %d 字节",
                               len(original.encode("utf-8")), MAX_QUESTION_BYTES)
        if isinstance(r.get(FIELD_ANSWER), str):
            original = r[FIELD_ANSWER]
            r[FIELD_ANSWER] = _truncate_to_bytes(original, MAX_ANSWER_BYTES)
            if r[FIELD_ANSWER] != original:
                logger.warning("answer 超长已截断: %d -> %d 字节",
                               len(original.encode("utf-8")), MAX_ANSWER_BYTES)
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && pytest tests/test_vector_store_truncate.py -v`
Expected: PASS（3 passed）

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/knowledge/vector_store.py backend/tests/test_vector_store_truncate.py
git commit -m "fix(rag): 入库前字节安全截断 question/answer，防 VARCHAR 溢出丢条目 (#2)"
```

---

## Task 4: 修复 #1 质量自评死代码（让 LLM 二次判定真正可达）

**问题：** [retriever.py:144-172](../../../backend/app/services/knowledge/retriever.py#L144-L172) 第 7 步先把 `score < MIN_RELEVANCE_SCORE` 的结果全部过滤掉，于是 `results[0].score` 必然 `>= 阈值`，第 7b 步 `if top_score < MIN_RELEVANCE_SCORE` 恒为 False，`_evaluate_quality()` 永不执行——与 CHECKLIST 声称的"低分时 LLM 二次判定"不符。

**修复思路（忠于 CHECKLIST 原意，非优化）：** 阈值过滤后若结果全空（说明 top 分也低于阈值），才交 LLM 判定"这些候选能否回答问题"——可答则采用低分候选，不可答（或 LLM 失败）则返回空，避免幻觉。同时顺手修掉一个隐患：rerank 返回空列表（无异常）时 `fused` 未截断到 `top_k`，统一改为遍历 `fused[:top_k]`。

**Files:**
- Modify: `backend/app/services/knowledge/retriever.py`
- Test: `backend/tests/test_retriever_quality_eval.py`

- [ ] **Step 1: 写失败测试**

`backend/tests/test_retriever_quality_eval.py`:

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && pytest tests/test_retriever_quality_eval.py -v`
Expected: FAIL（`test_low_score_..._keeps` 断言 `called["hit"]` 处 KeyError / `assert None is True`——证明 `_evaluate_quality` 当前从未被调用）

- [ ] **Step 3: 新增 hit→RetrievedDoc 辅助函数（DRY）**

在 [retriever.py:198](../../../backend/app/services/knowledge/retriever.py#L198) `_dedup_by_id` 函数之后插入：

```python
def _to_doc(hit: dict) -> RetrievedDoc:
    """检索 hit dict → RetrievedDoc。"""
    return RetrievedDoc(
        question=hit.get(vector_store.FIELD_QUESTION, ""),
        answer=hit.get(vector_store.FIELD_ANSWER, ""),
        category=hit.get(vector_store.FIELD_CATEGORY, ""),
        score=hit.get("score", 0.0),
        metadata=hit.get(vector_store.FIELD_METADATA, {}),
    )
```

- [ ] **Step 4: 重构第 7 / 7b 步**

把 [retriever.py:144-172](../../../backend/app/services/knowledge/retriever.py#L144-L172) 整段（从 `# 7) 质量过滤` 注释到 7b 块结束）替换为：

```python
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
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && pytest tests/test_retriever_quality_eval.py -v`
Expected: PASS（2 passed）

- [ ] **Step 6: 跑模块 1 全部测试，确认无回归**

Run: `cd backend && pytest tests/ -v`
Expected: PASS（含 test_health、cache_key、truncate、quality_eval）

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/knowledge/retriever.py backend/tests/test_retriever_quality_eval.py
git commit -m "fix(rag): 修复质量自评死代码，低分结果真正交 LLM 二次判定 (#1)"
```

---

## Task 5: 修复 #4 重复上传产生重复条目

**问题：** [knowledge.py:148-149](../../../backend/app/api/knowledge.py#L148-L149) 上传时直接 insert，不先清旧版本。同名文件重传会在库里堆叠重复向量。`vector_store.delete_by_source` 已实现，入库前调用一次即可幂等。

**Files:**
- Modify: `backend/app/api/knowledge.py`
- Test: `backend/tests/test_knowledge_upload_dedup.py`

- [ ] **Step 1: 写失败测试**

`backend/tests/test_knowledge_upload_dedup.py`:

```python
"""上传应先按来源文件删除旧版本再入库，保证幂等（修复 #4）。"""
import io

from fastapi.testclient import TestClient

from app.main import app
from app.api import knowledge as knowledge_api
from app.services.knowledge import chunker


def test_upload_deletes_old_before_insert(monkeypatch):
    calls: list[tuple] = []

    def fake_process(path, **kwargs):
        return [chunker.Chunk(
            content="问题: A\n答案: B",
            metadata={"chunk_type": "faq", "source_file": "faq.md",
                      "question": "A", "answer": "B", "chunk_index": 0},
        )]

    monkeypatch.setattr(knowledge_api.chunker, "process_document", fake_process)

    async def fake_infer(texts):
        return ["售后"] * len(texts)

    monkeypatch.setattr(knowledge_api, "_infer_categories", fake_infer)

    async def fake_embed_texts(texts):
        return [{"dense": [0.1, 0.2], "sparse": {}} for _ in texts]

    async def fake_embed_sparse(texts):
        return [{} for _ in texts]

    monkeypatch.setattr(knowledge_api.embedding, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(knowledge_api.embedding, "embed_sparse", fake_embed_sparse)

    async def fake_delete_by_source(src):
        calls.append(("delete", src))
        return 0

    async def fake_insert(records):
        calls.append(("insert", len(records)))
        return len(records)

    monkeypatch.setattr(knowledge_api.vector_store, "delete_by_source", fake_delete_by_source)
    monkeypatch.setattr(knowledge_api.vector_store, "insert", fake_insert)

    client = TestClient(app)
    resp = client.post(
        "/api/knowledge/upload",
        files={"file": ("faq.md", io.BytesIO(b"Q: A\nA: B"), "text/markdown")},
    )

    assert resp.status_code == 200
    # delete_by_source 必须在 insert 之前调用，且针对正确的文件名
    assert [c[0] for c in calls] == ["delete", "insert"]
    assert calls[0] == ("delete", "faq.md")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && pytest tests/test_knowledge_upload_dedup.py -v`
Expected: FAIL（`assert ['insert'] == ['delete', 'insert']`——当前没有 delete 调用）

- [ ] **Step 3: 入库前先删旧版本**

把 [knowledge.py:148-149](../../../backend/app/api/knowledge.py#L148-L149)：

```python
        # 6) 入库
        inserted = await vector_store.insert(records)
```

替换为：

```python
        # 6) 幂等入库：先按来源文件清除旧版本，避免重复上传堆叠
        await vector_store.delete_by_source(file.filename)
        inserted = await vector_store.insert(records)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd backend && pytest tests/test_knowledge_upload_dedup.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/knowledge.py backend/tests/test_knowledge_upload_dedup.py
git commit -m "fix(rag): 上传入库前按来源文件清旧版本，保证幂等 (#4)"
```

---

## Task 6: 低风险小清理（#10 / #11 / #12 / #13）

无独立行为测试，改后跑全套确认无回归即可。

**Files:**
- Modify: `backend/app/services/knowledge/embedding.py`（#11）
- Modify: `backend/app/services/knowledge/retriever.py`（#12 / #13）
- Modify: `backend/app/api/knowledge.py`（#10）

- [ ] **Step 1: #11 删除误导性 HF_ENDPOINT 副作用**

向量化走的是 DashScope 远程 API，不加载本地 HF 模型，这行设置无意义且误导。删除 [embedding.py:64-65](../../../backend/app/services/knowledge/embedding.py#L64-L65)：

```python
    # 设置 HF 镜像（供后续本地模型加载使用）
    os.environ["HF_ENDPOINT"] = settings.HF_ENDPOINT
```

（`os` 模块在 `_get_api_key` 里仍用到 `os.getenv`，import 保留不动。）

- [ ] **Step 2: #13 删除重复的「查询改写」日志**

`query_optimizer.rewrite_query` 内部已打印改写日志，retriever 这里重复了。把 [retriever.py:70-76](../../../backend/app/services/knowledge/retriever.py#L70-L76)：

```python
    try:
        rewritten = await rewrite_query(query)
        if rewritten and rewritten != query:
            logger.info("查询改写: '%s' -> '%s'", query, rewritten)
            query = rewritten
    except Exception as e:
        logger.warning("查询改写失败，使用原始查询: %s", e)
```

替换为：

```python
    try:
        rewritten = await rewrite_query(query)
        if rewritten and rewritten != query:
            query = rewritten
    except Exception as e:
        logger.warning("查询改写失败，使用原始查询: %s", e)
```

- [ ] **Step 3: #12 增加 sparse 退化诊断日志**

便于联调时确认 sparse 是否真有返回。在 [retriever.py:116](../../../backend/app/services/knowledge/retriever.py#L116) 的：

```python
    if not all_dense_hits and not all_sparse_hits:
        return []
```

之前插入一行：

```python
    if not all_sparse_hits:
        logger.info("本次检索未获得 sparse 结果，退化为纯 dense 检索")
    if not all_dense_hits and not all_sparse_hits:
        return []
```

- [ ] **Step 4: #10 上传目录改用配置项**

把 [knowledge.py:100](../../../backend/app/api/knowledge.py#L100)：

```python
    upload_dir = os.path.join(tempfile.gettempdir(), "smartcs_uploads")
```

替换为：

```python
    upload_dir = settings.UPLOAD_DIR
```

然后删除已不再使用的 import [knowledge.py:8](../../../backend/app/api/knowledge.py#L8)：

```python
import tempfile
```

- [ ] **Step 5: 跑全套测试确认无回归**

Run: `cd backend && pytest tests/ -v`
Expected: PASS（全部测试，含 dedup 测试仍通过——`settings.UPLOAD_DIR` 默认 `/tmp/smartcs_uploads`，`os.makedirs(..., exist_ok=True)` 可创建）

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/knowledge/embedding.py backend/app/services/knowledge/retriever.py backend/app/api/knowledge.py
git commit -m "chore(rag): 清理 HF_ENDPOINT 死代码/重复日志，补 sparse 诊断日志，上传目录对齐配置 (#10-#13)"
```

---

## Task 7: 数据契约登记模块 1 接口与跨模块约定

把跨模块约定写进"接口宪法"，不改代码，避免模块 2/5 联调踩坑。

**Files:**
- Modify: `docs/data-contracts.md`

- [ ] **Step 1: 扩写模块 1 契约段落**

把 [data-contracts.md:42-43](../../../docs/data-contracts.md#L42-L43)：

```markdown
### 模块 1 知识库 `/api/knowledge`
- `POST /upload` · `DELETE /{doc_id}` · `GET /stats` · `POST /search`
```

替换为：

````markdown
### 模块 1 知识库 `/api/knowledge`

**接口清单**
- `POST /upload`（multipart 文件，`.md/.txt/.json/.csv`）→ `{filename, chunk_count, inserted, status}`；同名文件重传幂等（先删旧版本再入库）
- `DELETE /{doc_id}` → `{doc_id, deleted}`
- `DELETE /source/{source_file}` → `{source_file, deleted_count}`
- `GET /stats` → `{total, by_category}`
- `POST /search`，入参 `{query, top_k=5(1..50), category?}` → `{query, results:[{question, answer, category, score, metadata}]}`

**类目词表（跨模块强约定）**
`category` 是 Milvus partition key，过滤时**精确匹配**以下 5 个中文串之一，传其它值会过滤为空且不报错：

```
产品 / 物流 / 售后 / 支付 / 其他
```

> 模块 2（意图/槽位）与模块 5（Agent）在调用检索传 `category` 时，必须用上述词表，不要自造英文或近义词。

**Agent 工具契约（供模块 5）**
- `search_faq` 的 handler = `app.services.knowledge.retriever.retrieve(query: str, top_k: int = 5, category: str | None = None)`
- 返回 `list[RetrievedDoc]`（dataclass：`question/answer/category/score/metadata`）。模块 5 包装为工具结果时需自行序列化为 JSON（可参照 `POST /search` 的转换样板）。
- 无结果 / 低分不可答时返回空列表，上层据此回复"暂时无法回答"，**禁止幻觉**。
- `retrieve` 目前不接收对话历史；多轮指代消解由模块 5 在调用前自行改写 query，或后续再扩展该参数。

**待办（依赖他人，非模块 1 范围）**
- 模块 1 当前在 `query_optimizer` / `retriever` / `api/knowledge` 三处各自 `new AsyncOpenAI`。待组长把 `app/services/llm/client.py` 的统一客户端落地后，这三处迁移到共享客户端。
````

- [ ] **Step 2: Commit**

```bash
git add docs/data-contracts.md
git commit -m "docs: 登记模块1知识库接口契约与跨模块约定（类目词表/工具契约）"
```

---

## Self-Review

- **Spec coverage：** 已确认范围 #1（Task 4）、#2（Task 3）、#3（Task 2）、#4（Task 5）、#10-#13（Task 6）、跨模块文档 #5/#6/#7/#8（Task 7）全部有对应任务。
- **类型一致性：** `_cache_key(query, category, top_k)`、`_truncate_to_bytes(s, max_bytes)`、`_to_doc(hit)`、`_evaluate_quality(query, docs)` 在定义与调用处签名一致；`RetrievedDoc` 字段（question/answer/category/score/metadata）全计划统一。
- **无占位符：** 所有代码步骤均给出完整替换内容，无 TODO/「类似上文」。
- **依赖顺序：** Task 1 先建异步测试配置，后续含 `@pytest.mark.asyncio` 的测试才能收集；Task 2-6 互不冲突，可顺序提交。
````
