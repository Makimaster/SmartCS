import pytest

from app.schemas.recommend import ChatMessage
from app.services.recommend import llm_recommender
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


@pytest.mark.asyncio
async def test_extract_needs_uses_rules_without_recommend_llm():
    needs = await extract_needs(
        [ChatMessage(role="user", content="推荐一款高颜值的小礼物送女朋友")]
    )

    assert needs.gift_for == "女朋友"
    assert needs.gender_target is None
    assert needs.style == "高颜值"
    assert needs.scenario == "送礼"
    assert needs.category_intent == "礼品"
    assert "高颜值" in needs.must_have
    assert needs.avoid == []


@pytest.mark.asyncio
async def test_extract_needs_rules_are_independent_from_llm_client():
    needs = await extract_needs(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")]
    )

    assert needs.gift_for == "女朋友"
    assert needs.budget_min == 150
    assert needs.budget_max == 250
    assert needs.style == "精致"
    assert needs.scenario == "送礼"


def test_recommender_has_no_internal_llm_need_extraction_artifacts():
    assert not hasattr(llm_recommender, "NEED_EXTRACTION_PROMPT")
    assert not hasattr(llm_recommender, "_parse_json_response")
    assert not hasattr(llm_recommender, "_normalize_list")
    assert not hasattr(llm_recommender, "settings")


@pytest.mark.asyncio
async def test_extract_needs_prefers_specific_category_over_gift_context():
    needs = await extract_needs(
        [
            ChatMessage(role="user", content="预算1000送男朋友"),
            ChatMessage(role="assistant", content="暂时没有找到适合送男朋友的商品"),
            ChatMessage(role="user", content="给我推荐几款手机"),
        ]
    )

    assert needs.gift_for == "男朋友"
    assert needs.scenario == "送礼"
    assert needs.category_intent == "3C数码"


@pytest.mark.asyncio
async def test_extract_needs_captures_avoid_terms():
    needs = await extract_needs(
        [ChatMessage(role="user", content="送女朋友礼物，预算300左右，不要口红，也别太实用")]
    )

    assert "口红" in needs.avoid
    assert "实用" in needs.avoid


@pytest.mark.asyncio
async def test_extract_needs_does_not_treat_avoided_terms_as_positive_preferences():
    needs = await extract_needs(
        [ChatMessage(role="user", content="送女朋友礼物，预算300左右，不要便宜，也别太实用")]
    )

    assert "便宜" in needs.avoid
    assert "实用" in needs.avoid
    assert needs.style is None
    assert "平价" not in needs.must_have
