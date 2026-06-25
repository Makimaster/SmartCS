"""推荐模块请求与响应契约。"""
from typing import Literal

from pydantic import BaseModel, Field

RecommendationStrategy = Literal["semantic", "popular", "collaborative"]


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class NeedTags(BaseModel):
    budget_min: float | None = None
    budget_max: float | None = None
    gender_target: str | None = None
    age_group: str | None = None
    style: str | None = None
    scenario: str | None = None
    category_intent: str | None = None
    gift_for: str | None = None
    must_have: list[str] = Field(default_factory=list)
    avoid: list[str] = Field(default_factory=list)

    def has_clear_need(self) -> bool:
        return any(
            [
                self.budget_min is not None,
                self.budget_max is not None,
                self.style,
                self.scenario,
                self.category_intent,
                self.gift_for,
                self.must_have,
            ]
        )


class PersonalizedRequest(BaseModel):
    conversation_history: list[ChatMessage]
    current_query: str | None = None
    user_id: str | None = None
    scene: str = "chat"
    limit: int = Field(default=5, ge=1, le=20)
    category: str | None = None
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)
    slots: dict = Field(default_factory=dict)


class RecommendedProduct(BaseModel):
    product_id: int
    name: str
    category: str
    price: float
    description: str
    tags: list[str] = Field(default_factory=list)
    image_url: str | None = None
    score: float = 0
    reason: str = ""


class RecommendationDebugInfo(BaseModel):
    fallback: bool = False
    retrieval_count: int = 0
    filtered_count: int = 0
    route_reason: str = ""


class RecommendationResult(BaseModel):
    strategy: RecommendationStrategy
    reason: str
    need_tags: NeedTags = Field(default_factory=NeedTags)
    products: list[RecommendedProduct] = Field(default_factory=list)
    debug_info: RecommendationDebugInfo = Field(default_factory=RecommendationDebugInfo)
