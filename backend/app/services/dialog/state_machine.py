"""对话状态机（模块 2.2）。

IDLE → GREETING → INTENT_DETECTED → SLOT_FILLING → ACTION → RESPONSE → IDLE
                              ↕ CLARIFICATION（追问）
"""
from enum import Enum


class DialogState(str, Enum):
    IDLE = "IDLE"
    GREETING = "GREETING"
    INTENT_DETECTED = "INTENT_DETECTED"
    SLOT_FILLING = "SLOT_FILLING"
    CLARIFICATION = "CLARIFICATION"
    ACTION = "ACTION"
    RESPONSE = "RESPONSE"


def next_state(current: DialogState, event: str) -> DialogState:
    """状态转移函数。TODO(模块2)。"""
    raise NotImplementedError
