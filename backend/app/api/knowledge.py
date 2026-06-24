"""知识库管理接口（模块 1 负责）。

串联 chunker → embedding → vector_store 完整流水线。
"""
import logging
import os
import shutil
import uuid
from typing import Any

from fastapi import APIRouter, UploadFile
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.core.response import ok
from app.schemas.knowledge import SearchRequest
from app.services.knowledge import chunker, embedding, retriever, vector_store

logger = logging.getLogger(__name__)

router = APIRouter()


class FAQItemRequest(BaseModel):
    question: str
    answer: str
    category: str = "其他"


def _serialize_record(record: dict) -> dict:
    metadata = record.get(vector_store.FIELD_METADATA) or {}
    return {
        "id": record.get(vector_store.FIELD_ID) or metadata.get("id") or "",
        "question": record.get(vector_store.FIELD_QUESTION, ""),
        "answer": record.get(vector_store.FIELD_ANSWER, ""),
        "category": record.get(vector_store.FIELD_CATEGORY, "其他"),
        "metadata": metadata,
    }


async def _build_faq_record(doc_id: str, req: FAQItemRequest) -> dict:
    text = f"问题：{req.question}\n答案：{req.answer}"
    dense = (await embedding.embed_texts([text]))[0]["dense"]
    try:
        sparse = (await embedding.embed_sparse([text]))[0]
    except Exception as e:
        logger.warning("FAQ sparse 向量生成失败，降级为空: %s", e)
        sparse = {}
    return {
        vector_store.FIELD_ID: doc_id,
        vector_store.FIELD_QUESTION: req.question,
        vector_store.FIELD_ANSWER: req.answer,
        vector_store.FIELD_CATEGORY: req.category,
        vector_store.FIELD_DENSE_VECTOR: dense,
        vector_store.FIELD_SPARSE_VECTOR: sparse,
        vector_store.FIELD_METADATA: {
            "source_file": "manual",
            "chunk_type": "faq",
            "chunk_index": 0,
        },
    }


# ---------------------------------------------------------------------------
# 类目推断
# ---------------------------------------------------------------------------

_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "产品": ["产品", "商品", "手机", "电脑", "壳", "膜", "耳机", "充电", "尺寸", "规格", "材质"],
    "物流": ["物流", "快递", "发货", "配送", "运费", "包邮", "送达", "揽件", "运单"],
    "售后": ["退换", "退货", "换货", "退款", "售后", "投诉", "维修", "保修", "质量问题"],
    "支付": ["支付", "付款", "发票", "银行卡", "微信支付", "支付宝", "分期", "优惠券"],
}

_CATEGORY_LABELS = ["产品", "物流", "售后", "支付", "其他"]


async def _infer_categories(texts: list[str]) -> list[str]:
    """批量 LLM 分类 + 关键词回退。"""
    # 关键词快速通道
    results: list[str] = []
    llm_inputs: list[tuple[int, str]] = []
    for i, t in enumerate(texts):
        scores = {cat: sum(1 for kw in kws if kw in t) for cat, kws in _CATEGORY_KEYWORDS.items()}
        best = max(scores, key=scores.get)  # type: ignore
        if scores[best] > 0:
            results.append(best)
        else:
            llm_inputs.append((i, t))
            results.append("其他")  # 占位

    if not llm_inputs:
        return results

    # LLM 批量分类
    try:
        items = "\n".join(f"{idx}: {txt[:200]}" for idx, txt in llm_inputs)
        prompt = (
            f"将以下文本按语义分类为：{'/'.join(_CATEGORY_LABELS)}。"
            f"每行输出 '序号:分类'，不要解释。\n{items}"
        )
        client = AsyncOpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)
        resp = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=256,
        )
        for line in resp.choices[0].message.content.strip().split("\n"):
            if ":" in line:
                idx_str, cat = line.split(":", 1)
                idx = int(idx_str.strip())
                cat = cat.strip()
                if idx < len(results) and cat in _CATEGORY_LABELS:
                    results[idx] = cat
    except Exception as e:
        logger.warning("LLM 类目分类失败，使用关键词结果: %s", e)

    return results


# ---------------------------------------------------------------------------
# 接口实现
# ---------------------------------------------------------------------------

@router.get("")
async def list_knowledge(page: int = 1, size: int = 20, category: str | None = None):
    """分页列出知识条目，供管理后台 FAQ 表格使用。"""
    page = max(page, 1)
    size = min(max(size, 1), 100)
    result = await vector_store.list_items(
        limit=size,
        offset=(page - 1) * size,
        category=category if category and category != "all" else None,
    )
    return ok(data={
        "items": [_serialize_record(item) for item in result.get("items", [])],
        "total": result.get("total", 0),
        "page": page,
        "size": size,
    })


@router.post("")
async def create_knowledge(req: FAQItemRequest):
    """新增单条 FAQ。"""
    doc_id = str(uuid.uuid4())
    record = await _build_faq_record(doc_id, req)
    await vector_store.insert([record])
    return ok(data=_serialize_record(record))


@router.put("/{doc_id}")
async def update_knowledge(doc_id: str, req: FAQItemRequest):
    """更新单条 FAQ：删除旧向量后重新写入。"""
    existing = await vector_store.get(doc_id)
    if existing is None:
        from app.core.exceptions import NotFoundError

        raise NotFoundError(f"知识条目 {doc_id} 不存在")
    await vector_store.delete(doc_id)
    record = await _build_faq_record(doc_id, req)
    await vector_store.insert([record])
    return ok(data=_serialize_record(record))


@router.post("/upload")
async def upload_document(file: UploadFile):
    """上传文档并自动解析、向量化入库。

    流程: 保存文件 → chunker 切分 → embedding 向量化 → vector_store 入库
    """
    if not file.filename:
        return ok(data=None, message="文件名不能为空")

    # 1) 保存上传文件到临时目录
    suffix = os.path.splitext(file.filename)[1].lower()
    if suffix.lstrip(".") not in {"md", "txt", "json", "csv"}:
        return ok(data=None, message=f"不支持的文件格式: {suffix}")

    upload_dir = settings.UPLOAD_DIR
    os.makedirs(upload_dir, exist_ok=True)
    tmp_path = os.path.join(upload_dir, file.filename)

    try:
        with open(tmp_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
    except Exception as e:
        logger.error("保存上传文件失败: %s", e)
        return ok(data=None, message=f"保存文件失败: {e}")

    try:
        # 2) chunker 切分
        chunks = chunker.process_document(tmp_path)
        if not chunks:
            return ok(data={"filename": file.filename, "chunk_count": 0, "status": "no_content"})

        # 3) 构建向量化输入 & 推断 category
        texts = [c.content for c in chunks]
        categories = await _infer_categories(texts)

        # 4) 生成 dense + sparse 向量
        embed_results = await embedding.embed_texts(texts)

        # 尝试获取 sparse 向量
        sparse_results: list[dict[str, float]] = [{}] * len(texts)
        try:
            sparse_results = await embedding.embed_sparse(texts)
        except Exception as e:
            logger.warning("Sparse 向量生成失败，降级为纯 dense: %s", e)

        # 5) 组装 records
        records: list[dict[str, Any]] = []
        for i, c in enumerate(chunks):
            record = {
                vector_store.FIELD_QUESTION: c.metadata.get("question", c.content[:200]),
                vector_store.FIELD_ANSWER: c.content,
                vector_store.FIELD_CATEGORY: categories[i],
                vector_store.FIELD_DENSE_VECTOR: embed_results[i]["dense"],
                vector_store.FIELD_SPARSE_VECTOR: sparse_results[i] if sparse_results else {},
                vector_store.FIELD_METADATA: {
                    "source_file": c.metadata.get("source_file", file.filename),
                    "chunk_type": c.metadata.get("chunk_type", "paragraph"),
                    "chunk_index": c.metadata.get("chunk_index", i),
                },
            }
            records.append(record)

        # 6) 幂等入库：先按来源文件清除旧版本，避免重复上传堆叠
        await vector_store.delete_by_source(file.filename)
        inserted = await vector_store.insert(records)

        return ok(data={
            "filename": file.filename,
            "chunk_count": len(chunks),
            "inserted": inserted,
            "status": "indexed",
        })

    except Exception as e:
        logger.error("文档处理入库失败: %s", e)
        return ok(data={"filename": file.filename, "status": "error", "error": str(e)})
    finally:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    """删除知识条目。"""
    success = await vector_store.delete(doc_id)
    return ok(data={"doc_id": doc_id, "deleted": success})


@router.delete("/source/{source_file:path}")
async def delete_by_source(source_file: str):
    """按来源文件名批量删除。"""
    count = await vector_store.delete_by_source(source_file)
    return ok(data={"source_file": source_file, "deleted_count": count})


@router.get("/stats")
async def knowledge_stats():
    """知识库统计：条目数、类目分布。"""
    try:
        result = await vector_store.stats()
    except Exception as e:
        logger.warning("知识库统计失败，返回空统计: %s", e)
        result = {"total": 0, "by_category": {}, "error": str(e)}
    return ok(data=result)


@router.post("/search")
async def search_knowledge(body: SearchRequest):
    """混合检索：查询改写 → dense+sparse 两路召回 → RRF 融合 → Reranker 重排。

    供管理后台调试及 Agent 的 search_faq 工具调用。
    """
    try:
        docs = await retriever.retrieve(body.query, top_k=body.top_k, category=body.category)
        results = [
            {
                "question": d.question,
                "answer": d.answer,
                "category": d.category,
                "score": d.score,
                "metadata": d.metadata,
            }
            for d in docs
        ]
        return ok(data={"query": body.query, "results": results})
    except Exception as e:
        logger.error("混合检索失败: %s", e)
        return ok(data={"query": body.query, "results": [], "error": str(e)})
