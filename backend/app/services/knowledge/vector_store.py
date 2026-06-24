"""Milvus 向量库交互（模块 1.2）。

Collection: faq_knowledge
Schema: id / question / answer / category / dense_vector / sparse_vector / metadata
索引: HNSW (dense) + SPARSE_INVERTED_INDEX (sparse)
Partition Key: category（产品/物流/售后/支付/其他）
"""
import asyncio
import json
import logging
import uuid
from typing import Any

from pymilvus import (
    CollectionSchema,
    DataType,
    FieldSchema,
    MilvusClient,
)

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

COLLECTION_NAME = "faq_knowledge"

CATEGORY_PARTITION_VALUES = ["产品", "物流", "售后", "支付", "其他"]

# Milvus 字段名
FIELD_ID = "id"
FIELD_QUESTION = "question"
FIELD_ANSWER = "answer"
FIELD_CATEGORY = "category"
FIELD_DENSE_VECTOR = "dense_vector"
FIELD_SPARSE_VECTOR = "sparse_vector"
FIELD_METADATA = "metadata"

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


# ---------------------------------------------------------------------------
# 客户端管理
# ---------------------------------------------------------------------------

_client: MilvusClient | None = None


def _get_client() -> MilvusClient:
    """获取 Milvus 客户端单例。"""
    global _client
    if _client is None:
        _client = MilvusClient(
            uri=f"http://{settings.MILVUS_HOST}:{settings.MILVUS_PORT}",
        )
    return _client


async def _run_sync(func, *args, **kwargs):
    """将同步 Milvus 调用包装到线程池，避免阻塞事件循环。"""
    return await asyncio.to_thread(func, *args, **kwargs)


# ---------------------------------------------------------------------------
# Collection 初始化
# ---------------------------------------------------------------------------

async def init_collection() -> None:
    """创建 collection 与索引（幂等），应用启动时调用。"""
    client = _get_client()

    def _init():
        if client.has_collection(COLLECTION_NAME):
            logger.info("Collection '%s' 已存在，跳过创建", COLLECTION_NAME)
            return

        # Schema 定义
        fields = [
            FieldSchema(
                name=FIELD_ID,
                dtype=DataType.VARCHAR,
                max_length=64,
                is_primary=True,
                description="主键 UUID",
            ),
            FieldSchema(
                name=FIELD_QUESTION,
                dtype=DataType.VARCHAR,
                max_length=1024,
                description="FAQ 问题 / chunk 摘要",
            ),
            FieldSchema(
                name=FIELD_ANSWER,
                dtype=DataType.VARCHAR,
                max_length=4096,
                description="FAQ 答案 / chunk 正文",
            ),
            FieldSchema(
                name=FIELD_CATEGORY,
                dtype=DataType.VARCHAR,
                max_length=32,
                is_partition_key=True,
                description="类目分区键：产品/物流/售后/支付/其他",
            ),
            FieldSchema(
                name=FIELD_DENSE_VECTOR,
                dtype=DataType.FLOAT_VECTOR,
                dim=settings.EMBEDDING_DIM,
                description="BGE-M3 dense 向量",
            ),
            FieldSchema(
                name=FIELD_SPARSE_VECTOR,
                dtype=DataType.SPARSE_FLOAT_VECTOR,
                description="sparse 向量（SPLADE/BM25）",
            ),
            FieldSchema(
                name=FIELD_METADATA,
                dtype=DataType.JSON,
                description="来源文件、chunk_type、chunk_index 等",
            ),
        ]

        schema = CollectionSchema(fields=fields, description="FAQ 知识库")
        client.create_collection(
            collection_name=COLLECTION_NAME,
            schema=schema,
        )

        # 索引
        index_params = client.prepare_index_params()

        # Dense 向量 HNSW 索引
        index_params.add_index(
            field_name=FIELD_DENSE_VECTOR,
            index_type="HNSW",
            metric_type="COSINE",
            params={"M": 16, "efConstruction": 256},
        )

        # Sparse 向量倒排索引
        index_params.add_index(
            field_name=FIELD_SPARSE_VECTOR,
            index_type="SPARSE_INVERTED_INDEX",
            metric_type="IP",
            params={"drop_ratio_build": 0.2},
        )

        client.create_index(
            collection_name=COLLECTION_NAME,
            index_params=index_params,
        )

        # 加载到内存
        client.load_collection(COLLECTION_NAME)
        logger.info("Collection '%s' 创建完成并已加载", COLLECTION_NAME)

    await _run_sync(_init)


# ---------------------------------------------------------------------------
# 数据操作
# ---------------------------------------------------------------------------

async def insert(records: list[dict]) -> int:
    """插入知识条目，返回成功条数。

    每条 record 需包含:
        question, answer, category, dense_vector, sparse_vector, metadata
    若缺 id 则自动生成 UUID。
    """
    if not records:
        return 0

    client = _get_client()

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

    def _insert():
        client.insert(collection_name=COLLECTION_NAME, data=records)
        client.flush(collection_name=COLLECTION_NAME)
        return len(records)

    try:
        count = await _run_sync(_insert)
        logger.info("成功插入 %d 条知识条目", count)
        return count
    except Exception as e:
        logger.error("插入知识条目失败: %s", e)
        raise


async def delete(doc_id: str) -> bool:
    """按 id 删除单条知识条目。"""
    client = _get_client()

    def _delete():
        client.delete(
            collection_name=COLLECTION_NAME,
            filter=f'{FIELD_ID} == "{doc_id}"',
        )
        client.flush(collection_name=COLLECTION_NAME)
        return True

    try:
        return await _run_sync(_delete)
    except Exception as e:
        logger.error("删除知识条目失败 (id=%s): %s", doc_id, e)
        return False


async def delete_by_source(source_file: str) -> int:
    """按来源文件名批量删除，返回删除条数。"""
    client = _get_client()

    def _delete():
        # 先查询匹配的条目数
        result = client.query(
            collection_name=COLLECTION_NAME,
            filter=f'metadata["source_file"] == "{source_file}"',
            output_fields=[FIELD_ID],
        )
        ids = [r[FIELD_ID] for r in result]
        if ids:
            client.delete(
                collection_name=COLLECTION_NAME,
                filter=f'{FIELD_ID} in {json.dumps(ids)}',
            )
        return len(ids)

    try:
        count = await _run_sync(_delete)
        logger.info("按来源文件 '%s' 删除 %d 条", source_file, count)
        return count
    except Exception as e:
        logger.error("按来源文件删除失败 (%s): %s", source_file, e)
        return 0


async def get(doc_id: str) -> dict | None:
    """按 id 查询单条知识条目。"""
    client = _get_client()

    def _get():
        result = client.query(
            collection_name=COLLECTION_NAME,
            filter=f'{FIELD_ID} == "{doc_id}"',
            output_fields=[FIELD_ID, FIELD_QUESTION, FIELD_ANSWER, FIELD_CATEGORY, FIELD_METADATA],
        )
        return result[0] if result else None

    try:
        return await _run_sync(_get)
    except Exception as e:
        logger.error("查询知识条目失败 (id=%s): %s", doc_id, e)
        return None


async def list_items(
    limit: int = 20,
    offset: int = 0,
    category: str | None = None,
) -> dict[str, Any]:
    """分页列出知识条目，供管理后台使用。"""
    client = _get_client()

    def _list():
        filter_expr = f'{FIELD_CATEGORY} == "{category}"' if category else ""
        total_result = client.query(
            collection_name=COLLECTION_NAME,
            filter=filter_expr,
            output_fields=["count(*)"],
        )
        total = total_result[0].get("count(*)", 0) if total_result else 0
        items = client.query(
            collection_name=COLLECTION_NAME,
            filter=filter_expr,
            output_fields=[FIELD_ID, FIELD_QUESTION, FIELD_ANSWER, FIELD_CATEGORY, FIELD_METADATA],
            limit=limit,
            offset=offset,
        )
        return {"items": items, "total": total}

    try:
        return await _run_sync(_list)
    except Exception as e:
        logger.error("列出知识条目失败: %s", e)
        return {"items": [], "total": 0}


# ---------------------------------------------------------------------------
# 查询
# ---------------------------------------------------------------------------

async def search(
    dense_vec: list[float],
    sparse_vec: dict[str, float] | None = None,
    top_k: int = 20,
    category: str | None = None,
) -> list[dict]:
    """dense + sparse 混合检索。

    返回 Top-K 候选，供 retriever.py 做 RRF 融合和 Rerank。
    每条结果: {id, question, answer, category, metadata, score}
    """
    client = _get_client()

    def _search():
        filter_expr = None
        if category:
            filter_expr = f'{FIELD_CATEGORY} == "{category}"'

        results = client.search(
            collection_name=COLLECTION_NAME,
            data=[dense_vec],  # 主搜索用 dense
            anns_field=FIELD_DENSE_VECTOR,
            search_params={"metric_type": "COSINE", "params": {"ef": 128}},
            limit=top_k,
            filter=filter_expr,
            output_fields=[FIELD_QUESTION, FIELD_ANSWER, FIELD_CATEGORY, FIELD_METADATA],
        )

        # 解析结果
        hits = []
        if results and results[0]:
            for hit in results[0]:
                entity = hit.get("entity", {})
                hits.append(
                    {
                        FIELD_ID: hit.get("id", ""),
                        FIELD_QUESTION: entity.get(FIELD_QUESTION, ""),
                        FIELD_ANSWER: entity.get(FIELD_ANSWER, ""),
                        FIELD_CATEGORY: entity.get(FIELD_CATEGORY, ""),
                        FIELD_METADATA: entity.get(FIELD_METADATA, {}),
                        "score": hit.get("distance", 0.0),
                    }
                )
        return hits

    try:
        return await _run_sync(_search)
    except Exception as e:
        logger.error("知识库检索失败: %s", e)
        return []


async def search_sparse(
    sparse_vec: dict[str, float],
    top_k: int = 20,
    category: str | None = None,
) -> list[dict]:
    """纯 sparse 检索。

    Args:
        sparse_vec: 稀疏向量，格式 {token_id_str: weight}
        top_k: 返回条数
        category: 按类目过滤

    Returns:
        每条结果: {id, question, answer, category, metadata, score}
    """
    client = _get_client()

    def _search():
        filter_expr = None
        if category:
            filter_expr = f'{FIELD_CATEGORY} == "{category}"'

        results = client.search(
            collection_name=COLLECTION_NAME,
            data=[sparse_vec],
            anns_field=FIELD_SPARSE_VECTOR,
            search_params={"metric_type": "IP"},
            limit=top_k,
            filter=filter_expr,
            output_fields=[FIELD_QUESTION, FIELD_ANSWER, FIELD_CATEGORY, FIELD_METADATA],
        )

        hits = []
        if results and results[0]:
            for hit in results[0]:
                entity = hit.get("entity", {})
                hits.append(
                    {
                        FIELD_ID: hit.get("id", ""),
                        FIELD_QUESTION: entity.get(FIELD_QUESTION, ""),
                        FIELD_ANSWER: entity.get(FIELD_ANSWER, ""),
                        FIELD_CATEGORY: entity.get(FIELD_CATEGORY, ""),
                        FIELD_METADATA: entity.get(FIELD_METADATA, {}),
                        "score": hit.get("distance", 0.0),
                    }
                )
        return hits

    try:
        return await _run_sync(_search)
    except Exception as e:
        logger.error("Sparse 检索失败: %s", e)
        return []


async def search_dense(
    dense_vec: list[float],
    top_k: int = 20,
    category: str | None = None,
) -> list[dict]:
    """纯 dense 检索（便捷方法）。"""
    return await search(dense_vec, sparse_vec=None, top_k=top_k, category=category)


# ---------------------------------------------------------------------------
# 统计
# ---------------------------------------------------------------------------

async def stats() -> dict[str, Any]:
    """知识库统计：总条目数 + 按 category 分布。"""
    client = _get_client()

    def _stats():
        # 总数
        result = client.query(
            collection_name=COLLECTION_NAME,
            filter="",
            output_fields=["count(*)"],
        )
        total = result[0].get("count(*)", 0) if result else 0

        # 按类目统计
        by_category: dict[str, int] = {}
        for cat in CATEGORY_PARTITION_VALUES:
            cat_result = client.query(
                collection_name=COLLECTION_NAME,
                filter=f'{FIELD_CATEGORY} == "{cat}"',
                output_fields=["count(*)"],
            )
            by_category[cat] = cat_result[0].get("count(*)", 0) if cat_result else 0

        return {"total": total, "by_category": by_category}

    try:
        return await _run_sync(_stats)
    except Exception as e:
        logger.error("知识库统计查询失败: %s", e)
        return {"total": 0, "by_category": {}}
