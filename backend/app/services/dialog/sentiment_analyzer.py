"""情感识别（模块 2.3）。

双轨分析：
1. LLM 语义打分（1-5）
2. 关键词规则匹配（兜底 + 增强）
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.services.llm.client import llm_client

PROMPTS_DIR = Path(__file__).parent / "prompts"

# ── 关键词规则 ────────────────────────────────────────────

# 强负面关键词 → 分数直接降到 1-2
_STRONG_NEGATIVE = re.compile(
    r"垃圾|骗子|投诉|举报|欺骗|坑人|太烂|差评|态度恶劣|奸商|无良|假货|次品"
)

# 负面关键词 → 分数倾向 2-3
_NEGATIVE = re.compile(
    r"退款|退货|不满意|失望|不好|太慢|等了很久|气死了|烦死了|什么破|烂了|坏了|质量差|不处理"
)

# 正面关键词 → 分数倾向 4-5
_POSITIVE = re.compile(
    r"谢谢|好评|推荐|不错|满意|喜欢|很好|太棒了|赞|完美|非常好|感谢|辛苦了|nice|good"
)


def _keyword_score(message: str) -> int | None:
    """基于关键词快速打分。无法确定时返回 None。"""
    if _STRONG_NEGATIVE.search(message):
        return 1
    if _NEGATIVE.search(message) and _POSITIVE.search(message):
        return None  # 混合情绪，交给 LLM
    if _NEGATIVE.search(message):
        return 2
    if _POSITIVE.search(message) and not _NEGATIVE.search(message):
        return 4
    # 转人工信号
    if re.search(r"转人工|人工客服|找真人|叫你们领导", message):
        return 2
    return None


def _extract_keywords(message: str) -> list[str]:
    """提取匹配到的情感关键词。"""
    found = []
    all_patterns = [
        (_STRONG_NEGATIVE, "强负面"),
        (_NEGATIVE, "负面"),
        (_POSITIVE, "正面"),
    ]
    for pattern, _ in all_patterns:
        found.extend(pattern.findall(message))
    return list(set(found))


async def analyze(message: str) -> int:
    """对用户消息进行情感分析，返回 1-5 的情感分。

    优先使用 LLM 语义分析，LLM 不可用时回退到关键词规则。

    Args:
        message: 用户消息文本
    Returns:
        情感分 1-5（1=极度不满，5=非常满意）
    """
    # 1. 关键词快速判断
    kw_score = _keyword_score(message)
    keywords = _extract_keywords(message)

    # 2. LLM 语义分析
    try:
        prompt = (PROMPTS_DIR / "sentiment.md").read_text(encoding="utf-8")
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": message},
        ]
        response = await llm_client.chat(
            messages,
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        # 提取 JSON
        import re as _re
        text = response.strip()
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            m = _re.search(r"\{[\s\S]*\}", text)
            parsed = json.loads(m.group(0)) if m else {}

        llm_score = int(parsed.get("score", 3))
        llm_score = max(1, min(5, llm_score))  # clamp [1,5]

        # 关键词与 LLM 结果融合：取较低分（保守策略）
        if kw_score is not None and kw_score < llm_score:
            return kw_score
        return llm_score

    except Exception:
        # 3. LLM 不可用时回退
        if kw_score is not None:
            return kw_score
        return 3  # 默认中性


def is_negative(sentiment_score: int, threshold: int = 2) -> bool:
    """判断情感分是否达到负面阈值。默认 ≤ 2 为负面。"""
    return sentiment_score <= threshold
