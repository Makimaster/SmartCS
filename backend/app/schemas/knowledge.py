"""知识库相关请求 Schema。"""
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    """知识库混合检索请求体。"""
    query: str = Field(..., description="检索查询文本")
    top_k: int = Field(default=5, ge=1, le=50, description="返回结果数")
    category: str | None = Field(default=None, description="按类目过滤：产品/物流/售后/支付")


class BatchDeleteRequest(BaseModel):
    """批量删除知识条目请求体。"""
    ids: list[str] = Field(default_factory=list, min_length=1, max_length=100)
