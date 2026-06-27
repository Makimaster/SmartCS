"""模块 2 单元测试：意图识别与多轮对话管理。"""
import json

import pytest

from app.services.dialog.escalation import is_explicit_escalate, should_escalate, urgency_level
from app.services.dialog.intent_router import _parse_json_response
from app.services.dialog.intents import CONFIDENCE_THRESHOLD, Intent
from app.services.dialog.sentiment_analyzer import _keyword_score, analyze, is_negative
from app.services.dialog.state_machine import (
    DialogState,
    determine_slot_filling_event,
    generate_slot_question,
    get_missing_slots,
    intent_to_event,
    is_slots_complete,
    next_state,
    should_continue_slot_filling,
)


# ═══════════════════════════════════════════════════════════════
# 状态机测试
# ═══════════════════════════════════════════════════════════════

class TestStateMachine:
    """状态机流转测试。"""

    def test_idle_to_greeting(self):
        assert next_state(DialogState.IDLE, "start") == DialogState.GREETING

    def test_idle_skip_to_intent(self):
        assert next_state(DialogState.IDLE, "message") == DialogState.INTENT_DETECTED

    def test_greeting_to_intent(self):
        assert next_state(DialogState.GREETING, "message") == DialogState.INTENT_DETECTED

    def test_intent_chitchat(self):
        assert next_state(DialogState.INTENT_DETECTED, "chitchat") == DialogState.RESPONSE

    def test_intent_escalate(self):
        assert next_state(DialogState.INTENT_DETECTED, "escalate") == DialogState.RESPONSE

    def test_intent_no_action(self):
        assert next_state(DialogState.INTENT_DETECTED, "no_action_needed") == DialogState.RESPONSE

    def test_intent_slots_complete(self):
        assert next_state(DialogState.INTENT_DETECTED, "slots_complete") == DialogState.ACTION

    def test_intent_slots_missing(self):
        assert next_state(DialogState.INTENT_DETECTED, "slots_missing") == DialogState.SLOT_FILLING

    def test_slot_filling_complete(self):
        assert next_state(DialogState.SLOT_FILLING, "slots_complete") == DialogState.ACTION

    def test_slot_filling_clarification(self):
        assert next_state(DialogState.SLOT_FILLING, "ask_clarification") == DialogState.CLARIFICATION

    def test_slot_filling_max_retries(self):
        assert next_state(DialogState.SLOT_FILLING, "max_retries") == DialogState.RESPONSE

    def test_clarification_complete(self):
        assert next_state(DialogState.CLARIFICATION, "slots_complete") == DialogState.ACTION

    def test_clarification_still_unclear(self):
        assert next_state(DialogState.CLARIFICATION, "still_unclear") == DialogState.SLOT_FILLING

    def test_action_to_response(self):
        assert next_state(DialogState.ACTION, "done") == DialogState.RESPONSE

    def test_response_continue(self):
        assert next_state(DialogState.RESPONSE, "continue") == DialogState.INTENT_DETECTED

    def test_response_end(self):
        assert next_state(DialogState.RESPONSE, "end") == DialogState.ENDED

    def test_unknown_event_keeps_state(self):
        assert next_state(DialogState.RESPONSE, "unknown") == DialogState.RESPONSE


class TestIntentToEvent:
    """意图 → 事件映射测试。"""

    def test_chitchat(self):
        assert intent_to_event(Intent.CHITCHAT, False) == "chitchat"
        assert intent_to_event(Intent.CHITCHAT, True) == "chitchat"

    def test_escalate_human(self):
        assert intent_to_event(Intent.ESCALATE_HUMAN, False) == "escalate"

    def test_faq_no_action(self):
        assert intent_to_event(Intent.FAQ_QUERY, False) == "no_action_needed"
        assert intent_to_event(Intent.FAQ_QUERY, True) == "no_action_needed"

    def test_recommend_no_action(self):
        assert intent_to_event(Intent.PRODUCT_RECOMMEND, True) == "no_action_needed"

    def test_order_status_slots_complete(self):
        assert intent_to_event(Intent.ORDER_STATUS, True) == "slots_complete"

    def test_order_status_slots_missing(self):
        assert intent_to_event(Intent.ORDER_STATUS, False) == "slots_missing"

    def test_after_sales_slots_complete(self):
        assert intent_to_event(Intent.AFTER_SALES, True) == "slots_complete"


class TestSlotsComplete:
    """槽位完整度判断。"""

    def test_order_status_phone(self):
        assert is_slots_complete(Intent.ORDER_STATUS, {"phone": "13812341234"}) is True

    def test_order_status_order_id(self):
        assert is_slots_complete(Intent.ORDER_STATUS, {"order_id": "20240615001"}) is True

    def test_order_status_both(self):
        assert is_slots_complete(
            Intent.ORDER_STATUS,
            {"phone": "13812341234", "order_id": "20240615001"},
        ) is True

    def test_order_status_none(self):
        assert is_slots_complete(Intent.ORDER_STATUS, {}) is False

    def test_after_sales_complete(self):
        assert is_slots_complete(
            Intent.AFTER_SALES,
            {"phone": "13812341234", "reason": "尺码太小"},
        ) is True

    def test_after_sales_missing_reason(self):
        assert is_slots_complete(
            Intent.AFTER_SALES,
            {"phone": "13812341234"},
        ) is False

    def test_after_sales_missing_phone(self):
        assert is_slots_complete(
            Intent.AFTER_SALES,
            {"reason": "质量差"},
        ) is False

    def test_faq_always_complete(self):
        assert is_slots_complete(Intent.FAQ_QUERY, {}) is True

    def test_chitchat_always_complete(self):
        assert is_slots_complete(Intent.CHITCHAT, {}) is True

    def test_recommend_always_complete(self):
        assert is_slots_complete(Intent.PRODUCT_RECOMMEND, {}) is True


class TestSlotFillingRetry:
    """追问次数与事件判断。"""

    def test_within_limit(self):
        assert should_continue_slot_filling(0) is True
        assert should_continue_slot_filling(1) is True
        assert should_continue_slot_filling(2) is True

    def test_exceed_limit(self):
        assert should_continue_slot_filling(3) is False
        assert should_continue_slot_filling(5) is False

    def test_determine_event_complete(self):
        assert determine_slot_filling_event(True, 0) == "slots_complete"

    def test_determine_event_ask(self):
        assert determine_slot_filling_event(False, 1) == "ask_clarification"

    def test_determine_event_max(self):
        assert determine_slot_filling_event(False, 3) == "max_retries"


# ═══════════════════════════════════════════════════════════════
# 情感分析测试
# ═══════════════════════════════════════════════════════════════

class TestKeywordScore:
    """关键词情感打分（无需 LLM）。"""

    def test_strong_negative(self):
        assert _keyword_score("你们是骗子吧！") == 1
        assert _keyword_score("太垃圾了这质量") == 1
        assert _keyword_score("我要投诉你们") == 1

    def test_negative(self):
        assert _keyword_score("等了三天还没发货，太慢了") == 2
        assert _keyword_score("质量差想退款") == 2

    def test_positive(self):
        assert _keyword_score("很好很满意谢谢") == 4
        assert _keyword_score("这个太好了，赞") == 4

    def test_neutral(self):
        assert _keyword_score("帮我查一下订单") is None

    def test_escalate_signal(self):
        assert _keyword_score("转人工") == 2
        assert _keyword_score("我要找人工客服") == 2

    def test_mixed_emotion(self):
        # 正负混合 → 交给 LLM（同时包含正向和负向关键词）
        assert _keyword_score("谢谢但太慢了质量也差") is None


class TestIsNegative:
    """负面情感判断。"""

    def test_negative(self):
        assert is_negative(1) is True
        assert is_negative(2) is True

    def test_not_negative(self):
        assert is_negative(3) is False
        assert is_negative(4) is False
        assert is_negative(5) is False


# ═══════════════════════════════════════════════════════════════
# 转人工测试
# ═══════════════════════════════════════════════════════════════

class TestShouldEscalate:
    """转人工判断逻辑。"""

    def test_sentiment_low(self):
        should, reason = should_escalate(
            sentiment_history=[2, 1],
            message="太慢了",
            fail_count=0,
        )
        assert should is True
        assert "情感分" in reason

    def test_sentiment_low_just_one(self):
        should, _ = should_escalate(
            sentiment_history=[2],
            message="太慢了",
            fail_count=0,
        )
        assert should is False  # 仅 1 轮不触发

    def test_explicit(self):
        should, reason = should_escalate(
            sentiment_history=[3, 3],
            message="转人工！",
            fail_count=0,
        )
        assert should is True
        assert "转人工" in reason

    def test_max_fail(self):
        should, reason = should_escalate(
            sentiment_history=[3, 3, 3],
            message="这个我不太清楚",
            fail_count=3,
        )
        assert should is True
        assert "无法处理" in reason

    def test_no_escalate(self):
        should, reason = should_escalate(
            sentiment_history=[4, 3],
            message="帮我查一下订单",
            fail_count=1,
        )
        assert should is False
        assert reason == ""


class TestIsExplicitEscalate:
    """明确转人工意图检测。"""

    def test_explicit_phrases(self):
        assert is_explicit_escalate("转人工") is True
        assert is_explicit_escalate("帮我转人工客服") is True
        assert is_explicit_escalate("我要找真人") is True
        assert is_explicit_escalate("叫你们领导来") is True
        assert is_explicit_escalate("我要投诉") is True

    def test_not_explicit(self):
        assert is_explicit_escalate("帮我查订单") is False
        assert is_explicit_escalate("我想退货") is False
        assert is_explicit_escalate("") is False


class TestUrgencyLevel:
    """紧急程度判定。"""

    def test_high_sentiment_1(self):
        assert urgency_level(1, "质量太差") == "high"

    def test_high_sentiment_2(self):
        assert urgency_level(2, "太慢了") == "high"

    def test_high_explicit(self):
        assert urgency_level(3, "转人工！") == "high"

    def test_medium(self):
        assert urgency_level(3, "帮我查一下") == "medium"
        assert urgency_level(4, "谢谢") == "medium"


# ═══════════════════════════════════════════════════════════════
# JSON 解析测试
# ═══════════════════════════════════════════════════════════════

class TestParseJsonResponse:
    """LLM 返回 JSON 解析。"""

    def test_plain_json(self):
        result = _parse_json_response('{"intent": "FAQ_QUERY", "confidence": 0.92}')
        assert result == {"intent": "FAQ_QUERY", "confidence": 0.92}

    def test_with_markdown_fence(self):
        result = _parse_json_response(
            '```json\n{"intent": "ORDER_STATUS", "confidence": 0.88}\n```'
        )
        assert result == {"intent": "ORDER_STATUS", "confidence": 0.88}

    def test_with_markdown_no_lang(self):
        result = _parse_json_response(
            '```\n{"intent": "CHITCHAT", "confidence": 0.95}\n```'
        )
        assert result == {"intent": "CHITCHAT", "confidence": 0.95}

    def test_with_extra_text(self):
        result = _parse_json_response(
            '根据分析，意图是：\n{"intent": "AFTER_SALES", "confidence": 0.75}'
        )
        assert result == {"intent": "AFTER_SALES", "confidence": 0.75}

    def test_nested_json(self):
        result = _parse_json_response(
            '{"score": 3, "keywords": ["退款", "退货"]}'
        )
        assert result == {"score": 3, "keywords": ["退款", "退货"]}

    def test_invalid_json_raises(self):
        with pytest.raises(ValueError):
            _parse_json_response("这不是 JSON 格式的回复")


# ═══════════════════════════════════════════════════════════════
# 意图枚举测试
# ═══════════════════════════════════════════════════════════════

class TestIntentEnum:
    """意图枚举完整性。"""

    def test_all_intents(self):
        intents = list(Intent)
        assert len(intents) == 6
        assert Intent.FAQ_QUERY in intents
        assert Intent.ORDER_STATUS in intents
        assert Intent.AFTER_SALES in intents
        assert Intent.PRODUCT_RECOMMEND in intents
        assert Intent.CHITCHAT in intents
        assert Intent.ESCALATE_HUMAN in intents

    def test_str_value(self):
        assert Intent.FAQ_QUERY.value == "FAQ_QUERY"
        assert Intent.ESCALATE_HUMAN.value == "ESCALATE_HUMAN"

    def test_confidence_threshold(self):
        assert CONFIDENCE_THRESHOLD == 0.6


# ═══════════════════════════════════════════════════════════════
# 槽位追问文本生成测试（新增 2.2）
# ═══════════════════════════════════════════════════════════════

class TestMissingSlots:
    """缺失槽位检测。"""

    def test_order_status_no_info(self):
        missing = get_missing_slots(Intent.ORDER_STATUS, {})
        assert missing == ["phone"]  # 优先问手机号

    def test_order_status_has_phone(self):
        missing = get_missing_slots(
            Intent.ORDER_STATUS, {"phone": "13812341234"}
        )
        assert missing == []

    def test_order_status_has_order_id(self):
        missing = get_missing_slots(
            Intent.ORDER_STATUS, {"order_id": "20240615001"}
        )
        assert missing == []

    def test_after_sales_missing(self):
        missing = get_missing_slots(Intent.AFTER_SALES, {"phone": "13812341234"})
        assert "reason" in missing
        assert "phone" not in missing

    def test_after_sales_complete(self):
        missing = get_missing_slots(
            Intent.AFTER_SALES,
            {"phone": "13812341234", "reason": "尺码太小"},
        )
        assert missing == []

    def test_faq_no_required(self):
        assert get_missing_slots(Intent.FAQ_QUERY, {}) == []
        assert get_missing_slots(Intent.CHITCHAT, {}) == []


class TestSlotQuestion:
    """追问文本生成。"""

    def test_single_missing(self):
        q = generate_slot_question(["phone"])
        assert "手机号" in q

    def test_order_id(self):
        q = generate_slot_question(["order_id"])
        assert "订单号" in q

    def test_reason(self):
        q = generate_slot_question(["reason"])
        assert "原因" in q or "售后" in q

    def test_multiple_missing(self):
        q = generate_slot_question(["phone", "reason"])
        assert "手机号" in q
        assert "；" in q  # 分号拼接

    def test_empty(self):
        assert generate_slot_question([]) == ""

    def test_unknown_slot(self):
        # 未知槽位不生成文本
        assert generate_slot_question(["unknown_slot"]) == ""
