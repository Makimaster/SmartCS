"""模块 2：意图识别与多轮对话管理。

提供：
- intent_router: 意图分类 + 槽位填充 + 意图统计
- state_machine: 对话状态机流转 + 追问文本生成
- session_manager: Redis 会话管理
- sentiment_analyzer: 情感分析
- escalation: 转人工判断 + 工单生成 + 对话摘要
"""
from app.services.dialog.intent_router import (
    IntentResult,
    classify,
    fill_slots,
    get_intent_stats,
    record_intent,
)
from app.services.dialog.state_machine import (
    DialogState,
    determine_slot_filling_event,
    generate_slot_question,
    generate_slot_question_llm,
    get_missing_slots,
    intent_to_event,
    is_slots_complete,
    next_state,
    should_continue_slot_filling,
)
from app.services.dialog.session_manager import (
    append_turn,
    delete_session,
    get_history,
    get_session,
    save_session,
    update_context,
    update_slots,
    update_state,
)
from app.services.dialog.sentiment_analyzer import analyze, is_negative
from app.services.dialog.escalation import (
    create_handoff_ticket,
    generate_summary,
    is_explicit_escalate,
    should_escalate,
    urgency_level,
)
from app.services.dialog.intents import Intent

__all__ = [
    # intents
    "Intent",
    # intent_router
    "IntentResult",
    "classify",
    "fill_slots",
    "record_intent",
    "get_intent_stats",
    # state_machine
    "DialogState",
    "next_state",
    "intent_to_event",
    "is_slots_complete",
    "should_continue_slot_filling",
    "determine_slot_filling_event",
    "get_missing_slots",
    "generate_slot_question",
    "generate_slot_question_llm",
    # session_manager
    "get_session",
    "save_session",
    "append_turn",
    "get_history",
    "update_slots",
    "update_state",
    "update_context",
    "delete_session",
    # sentiment
    "analyze",
    "is_negative",
    # escalation + summary
    "should_escalate",
    "is_explicit_escalate",
    "create_handoff_ticket",
    "urgency_level",
    "generate_summary",
]
