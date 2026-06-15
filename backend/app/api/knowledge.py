"""知识库管理接口（模块 1 负责）。"""
from fastapi import APIRouter, UploadFile

from app.core.response import ok

router = APIRouter()


@router.post("/upload")
async def upload_document(file: UploadFile):
    """上传文档并自动解析、向量化入库。

    TODO(模块1): 调用 services.knowledge.chunker + embedding + vector_store。
    """
    return ok({"filename": file.filename, "status": "received"})


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    """删除知识条目。TODO(模块1)。"""
    return ok({"doc_id": doc_id, "deleted": True})


@router.get("/stats")
async def knowledge_stats():
    """知识库统计：条目数、类目分布。TODO(模块1)。"""
    return ok({"total": 0, "by_category": {}})


@router.post("/search")
async def search_knowledge(query: str):
    """测试检索：返回 Top-5 召回结果及分数（供管理后台调试）。TODO(模块1)。"""
    return ok({"query": query, "results": []})
