import pytest

from app.schemas.recommend import ChatMessage
from app.services.recommend.llm_recommender import extract_needs


@pytest.mark.asyncio
async def test_extract_needs_for_gift_budget_and_style():
    needs = await extract_needs(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")]
    )

    assert needs.gift_for == "女朋友"
    assert needs.budget_min == 150
    assert needs.budget_max == 250
    assert needs.style == "精致"
    assert needs.scenario == "送礼"
    assert needs.category_intent == "礼品"


@pytest.mark.asyncio
async def test_extract_needs_budget_prefix_without_qualifier_is_ceiling():
    needs = await extract_needs(
        [ChatMessage(role="user", content="预算200送女朋友")]
    )

    assert needs.budget_min is None
    assert needs.budget_max == 200


@pytest.mark.asyncio
async def test_extract_needs_for_student_dorm_low_budget():
    needs = await extract_needs(
        [ChatMessage(role="user", content="推荐一些学生党宿舍好物，最好100以内")]
    )

    assert needs.age_group == "学生党"
    assert needs.scenario == "宿舍"
    assert needs.budget_max == 100
    assert "平价" in needs.must_have
