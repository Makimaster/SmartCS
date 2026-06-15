"""对话状态机（模块 2.2）。

状态流转:
  IDLE → GREETING → INTENT_DETECTED → SLOT_FILLING → ACTION → RESPONSE → IDLE
                              ↕ CLARIFICATION（追问）
"""
from enum import Enum

from app.services.dialog.intents import Intent


class DialogState(str, Enum):
    IDLE = "IDLE"                      # 初始/空闲
    GREETING = "GREETING"              # 问候阶段
    INTENT_DETECTED = "INTENT_DETECTED"  # 意图已识别
    SLOT_FILLING = "SLOT_FILLING"      # 槽位填充（追问信息）
    CLARIFICATION = "CLARIFICATION"    # 澄清追问（用户回答不明确时）
    ACTION = "ACTION"                  # 执行动作（调用工具）
    RESPONSE = "RESPONSE"              # 生成回复
    ENDED = "ENDED"                    # 会话结束


# ── 状态转移表 ──────────────────────────────────────────────

_TRANSITIONS: dict[DialogState, dict[str, DialogState]] = {
    DialogState.IDLE: {
        "start": DialogState.GREETING,        # 用户首次发言
        "message": DialogState.INTENT_DETECTED,  # 直接跳过问候
    },
    DialogState.GREETING: {
        "message": DialogState.INTENT_DETECTED,  # 问候后进入意图识别
    },
    DialogState.INTENT_DETECTED: {
        "slots_complete": DialogState.ACTION,        # 槽位齐全，执行动作
        "slots_missing": DialogState.SLOT_FILLING,   # 缺槽位，追问
        "chitchat": DialogState.RESPONSE,            # 闲聊直接回复
        "escalate": DialogState.RESPONSE,            # 转人工跳过动作
        "no_action_needed": DialogState.RESPONSE,    # FAQ 类无需工具调用
    },
    DialogState.SLOT_FILLING: {
        "slots_complete": DialogState.ACTION,        # 追问成功，槽位补齐
        "ask_clarification": DialogState.CLARIFICATION,  # 用户回答模糊，需澄清
        "max_retries": DialogState.RESPONSE,         # 超过最大追问次数，降级回复
    },
    DialogState.CLARIFICATION: {
        "slots_complete": DialogState.ACTION,        # 澄清成功
        "still_unclear": DialogState.SLOT_FILLING,   # 仍不清楚，继续追问（累加计数）
        "max_retries": DialogState.RESPONSE,
    },
    DialogState.ACTION: {
        "done": DialogState.RESPONSE,                # 工具调用完成，生成回复
    },
    DialogState.RESPONSE: {
        "continue": DialogState.INTENT_DETECTED,     # 用户继续提问
        "end": DialogState.ENDED,                    # 会话结束
    },
}


def next_state(current: DialogState, event: str) -> DialogState:
    """状态转移函数。

    Args:
        current: 当前状态
        event: 触发事件
            - start: 会话开始
            - message: 收到用户消息
            - slots_complete: 槽位填充完成
            - slots_missing: 存在缺失槽位
            - chitchat / escalate / no_action_needed: 意图特殊处理
            - ask_clarification / still_unclear / max_retries: 追问流程
            - done: 动作完成
            - continue: 继续对话
            - end: 会话结束
    Returns:
        下一个状态。未匹配时保持当前状态不变。
    """
    state_map = _TRANSITIONS.get(current, {})
    return state_map.get(event, current)


# ── 意图 → 事件映射 ────────────────────────────────────────

def intent_to_event(intent: Intent, slots_complete: bool) -> str:
    """根据意图和槽位完整度，决定下一事件。

    Returns:
        事件名称，供 next_state() 使用。
    """
    if intent == Intent.CHITCHAT:
        return "chitchat"
    if intent == Intent.ESCALATE_HUMAN:
        return "escalate"
    if intent in (Intent.FAQ_QUERY, Intent.PRODUCT_RECOMMEND):
        return "no_action_needed"
    # ORDER_STATUS / AFTER_SALES 需要槽位
    if slots_complete:
        return "slots_complete"
    return "slots_missing"


# ── 追问逻辑 ────────────────────────────────────────────────

MAX_SLOT_RETRIES = 3  # 最大追问次数


def should_continue_slot_filling(retry_count: int) -> bool:
    """判断是否应继续追问。超过次数上限后停止。"""
    return retry_count < MAX_SLOT_RETRIES


def determine_slot_filling_event(slots_filled: bool, retry_count: int) -> str:
    """确定槽位填充阶段的下一步事件。

    Args:
        slots_filled: 当前轮是否成功填充了槽位
        retry_count: 当前追问次数（含本轮）
    Returns:
        事件名：slots_complete / ask_clarification / max_retries / still_unclear
    """
    if slots_filled:
        return "slots_complete"
    if retry_count >= MAX_SLOT_RETRIES:
        return "max_retries"
    return "ask_clarification"


# ── 必填槽位定义 ────────────────────────────────────────────

def get_required_slots(intent: Intent) -> list[str]:
    """获取某意图下的必填槽位。

    主要用于判断 slots_complete 的前提条件。
    """
    _REQUIRED: dict[Intent, list[str]] = {
        Intent.ORDER_STATUS: ["phone"],           # 至少需要手机号或订单号之一
        Intent.AFTER_SALES: ["phone", "reason"],  # 需要手机号+原因
        Intent.FAQ_QUERY: [],
        Intent.PRODUCT_RECOMMEND: [],
        Intent.CHITCHAT: [],
        Intent.ESCALATE_HUMAN: [],
    }
    return _REQUIRED.get(intent, [])


def is_slots_complete(intent: Intent, slots: dict) -> bool:
    """判断当前意图的必填槽位是否已完整。

    ORDER_STATUS 特殊处理：phone 或 order_id 满足其一即可。
    """
    if intent == Intent.ORDER_STATUS:
        return bool(slots.get("phone") or slots.get("order_id"))
    required = get_required_slots(intent)
    return all(slots.get(s) is not None for s in required)


# ── 追问文本生成（模块 2.2）─────────────────────────────────

_FOLLOW_UP_TEMPLATES: dict[str, str] = {
    "phone": "请问您的手机号是多少？",
    "order_id": "请问您的订单号是多少？",
    "reason": "请问是什么原因需要售后呢？（例如：尺码不合适、质量问题、不想要了等）",
    "product_name": "请问您指的是哪个商品呢？",
    "price_min": "请问您的预算大概是多少？",
}


def get_missing_slots(intent: Intent, slots: dict) -> list[str]:
    """获取当前意图下尚未填充的必填槽位列表。

    ORDER_STATUS 特殊处理：phone 和 order_id 都已填充才不算缺失。
    """
    required = get_required_slots(intent)
    if intent == Intent.ORDER_STATUS:
        has_phone = bool(slots.get("phone"))
        has_order = bool(slots.get("order_id"))
        if has_phone and has_order:
            return []
        if has_phone or has_order:
            return []
        return ["phone"]  # 优先问手机号

    return [s for s in required if slots.get(s) is None]


def generate_slot_question(missing_slots: list[str]) -> str:
    """根据缺失槽位生成自然追问文本。

    Args:
        missing_slots: 缺失的槽位名列表（由 get_missing_slots 返回）
    Returns:
        自然追问文本。单槽位返回专用模板，多槽位顺次拼接。
    """
    if not missing_slots:
        return ""

    questions = []
    for slot in missing_slots:
        tmpl = _FOLLOW_UP_TEMPLATES.get(slot)
        if tmpl:
            questions.append(tmpl)

    if len(questions) == 1:
        return questions[0]
    return "；".join(questions)


async def generate_slot_question_llm(
    missing_slots: list[str], intent: Intent, message: str
) -> str:
    """使用 LLM 生成更自然的追问文本（可选增强）。

    与 generate_slot_question() 的区别：
    - generate_slot_question() 是模板化快速追问，零延迟
    - 本函数调用 LLM 生成更人性化的话术，适合高频槽位

    Args:
        missing_slots: 缺失的槽位名
        intent: 当前意图
        message: 用户最新消息
    Returns:
        自然追问文本。LLM 不可用时回退到模板。
    """
    try:
        from app.services.llm.client import llm_client

        slots_desc = "、".join(missing_slots)
        prompt = (
            f"你是电商客服。用户意图是{intent.value}，需要获取以下信息：{slots_desc}。"
            f"请用一句自然友好的话询问用户，不要重复用户已经说过的内容。"
        )
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": message},
        ]
        response = await llm_client.chat(messages, temperature=0.7, max_tokens=80)
        if response and len(response) > 2:
            return response.strip()
    except Exception:
        pass

    # 回退到模板
    return generate_slot_question(missing_slots)
