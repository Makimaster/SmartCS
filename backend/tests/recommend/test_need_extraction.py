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
async def test_extract_needs_uses_llm_to_complete_implicit_tags(monkeypatch):
    async def fake_chat(messages, temperature=None, max_tokens=None, response_format=None):
        return """
        {
          "budget_min": null,
          "budget_max": null,
          "gender_target": "女性",
          "age_group": null,
          "style": "治愈",
          "scenario": "送礼",
          "category_intent": "礼品",
          "gift_for": "女朋友",
          "must_have": ["高颜值", "有氛围感"],
          "avoid": ["太普通"]
        }
        """

    monkeypatch.setattr(llm_recommender.llm_client, "chat", fake_chat)

    needs = await extract_needs(
        [ChatMessage(role="user", content="想买个有氛围感的小礼物，她会喜欢的那种")]
    )

    assert needs.gift_for == "女朋友"
    assert needs.gender_target == "女性"
    assert needs.style == "治愈"
    assert needs.scenario == "送礼"
    assert needs.category_intent == "礼品"
    assert "高颜值" in needs.must_have
    assert "有氛围感" in needs.must_have
    assert needs.avoid == ["太普通"]


@pytest.mark.asyncio
async def test_extract_needs_falls_back_to_rules_when_llm_fails(monkeypatch):
    async def fake_chat(messages, temperature=None, max_tokens=None, response_format=None):
        raise RuntimeError("LLM unavailable")

    monkeypatch.setattr(llm_recommender.llm_client, "chat", fake_chat)

    needs = await extract_needs(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")]
    )

    assert needs.gift_for == "女朋友"
    assert needs.budget_min == 150
    assert needs.budget_max == 250
    assert needs.style == "精致"
    assert needs.scenario == "送礼"
