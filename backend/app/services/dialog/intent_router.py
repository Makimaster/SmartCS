"""意图路由 + 槽位填充（模块 2.1）。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from app.db.redis_client import redis_client
from app.services.dialog.intents import CONFIDENCE_THRESHOLD, Intent
from app.services.llm.client import llm_client

PROMPTS_DIR = Path(__file__).parent / "prompts"

# ── 意图统计 Redis Key ─────────────────────────────────────
_INTENT_STATS_KEY = "stats:intent_counts"
_INTENT_STATS_HOURLY = "stats:intent_counts:{hour}"  # 按小时分区


def _load_prompt(name: str) -> str:
    """加载 Prompt 模板文件。"""
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def _parse_json_response(text: str) -> dict:
    """从 LLM 回复中提取 JSON。

    兼容 LLM 偶尔包裹 ```json ... ``` 的情况。
    """
    text = text.strip()

    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取 ```json ... ``` 中的内容
    match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # 尝试找到第一个花括号块
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    raise ValueError(f"无法解析 LLM 返回的 JSON: {text[:200]}")


@dataclass
class IntentResult:
    """意图分类结果。"""

    intent: Intent
    confidence: float
    slots: dict = field(default_factory=dict)


async def classify(
    message: str, history: list[dict] | None = None
) -> IntentResult:
    """LLM + Few-shot 意图分类。

    流程：
    1. 加载 intent_classify.md 作为 system prompt
    2. 附加上下文历史 + 当前消息
    3. 调用 LLM 返回 {"intent": "...", "confidence": 0.xx}
    4. 意图校验 + 低置信度降级

    Args:
        message: 用户当前消息
        history: 对话历史 [{"role": "user"|"assistant", "content": "..."}]
    Returns:
        IntentResult（置信度 < 0.6 时降级为 FAQ_QUERY）
    """
    prompt = _load_prompt("intent_classify.md")
    messages: list[dict] = [{"role": "system", "content": prompt}]

    if history:
        messages.extend(history)

    messages.append({"role": "user", "content": message})

    response = await llm_client.chat(
        messages,
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    parsed = _parse_json_response(response)

    # 意图校验：映射字符串到枚举
    intent_str = parsed.get("intent", "FAQ_QUERY").upper().strip()
    confidence = float(parsed.get("confidence", 0.5))

    try:
        intent = Intent(intent_str)
    except ValueError:
        intent = Intent.FAQ_QUERY
        confidence = 0.3

    # 低置信度降级为 FAQ_QUERY
    if confidence < CONFIDENCE_THRESHOLD:
        intent = Intent.FAQ_QUERY
        confidence = max(confidence, 0.3)

    return IntentResult(intent=intent, confidence=confidence)


async def fill_slots(message: str, intent: Intent, history: list[dict] | None = None) -> dict:
    """从用户话术中抽取关键槽位。

    流程：
    1. 加载 slot_filling.md，注入当前意图和对话历史
    2. 调用 LLM 返回槽位 JSON
    3. 清洗并返回（手机号校验、金额类型转换等）

    Args:
        message: 用户当前消息
        intent: 已识别的意图（影响槽位抽取重点）
        history: 对话历史
    Returns:
        slot dict: {"order_id": ..., "phone": ..., "product_name": ..., ...}
    """
    prompt = _load_prompt("slot_filling.md")
    prompt = prompt.replace("{intent}", intent.value)
    history_str = ""
    if history:
        history_str = json.dumps(history, ensure_ascii=False, indent=2)
    prompt = prompt.replace("{history}", history_str)

    messages: list[dict] = [{"role": "system", "content": prompt}]
    messages.append({"role": "user", "content": message})

    response = await llm_client.chat(
        messages,
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    slots = _parse_json_response(response)

    # ── 清洗 & 校验 ──
    _clean_slots(slots)

    return slots


def _clean_slots(slots: dict) -> None:
    """原地清洗槽位数据。"""
    # 手机号校验：必须为 1 开头的 11 位数字
    phone = slots.get("phone")
    if phone and not re.match(r"^1\d{10}$", str(phone)):
        slots["phone"] = None

    # 金额转为 float
    for key in ("price_min", "price_max"):
        val = slots.get(key)
        if val is not None:
            try:
                slots[key] = float(val)
            except (ValueError, TypeError):
                slots[key] = None

    # 确保所有预期 key 存在
    expected_keys = [
        "order_id", "phone", "product_name",
        "price_min", "price_max", "category",
        "reason", "tracking_no",
    ]
    for k in expected_keys:
        slots.setdefault(k, None)


# ── 意图统计（模块 2.1，供数据看板使用）─────────────────────

async def record_intent(intent: Intent) -> None:
    """记录一次意图触发，写入 Redis 供数据看板查询。

    存储策略：
    - 总计数：stats:intent_counts → {intent: count} 哈希
    - 按小时分区：stats:intent_counts:{YYYYMMDDHH} → {intent: count}
      自动过期 72 小时后清理
    """
    now = datetime.now(timezone.utc)
    hour_key = _INTENT_STATS_HOURLY.format(hour=now.strftime("%Y%m%d%H"))
    intent_str = intent.value

    try:
        # 总计数 +1
        await redis_client.hincrby(_INTENT_STATS_KEY, intent_str, 1)

        # 按小时计数 +1，TTL 72h
        await redis_client.hincrby(hour_key, intent_str, 1)
        await redis_client.expire(hour_key, 72 * 3600)
    except Exception:
        pass  # Redis 不可用时静默跳过，不影响主流程


async def get_intent_stats(hours: int = 24) -> dict[str, int]:
    """获取最近 N 小时的意图触发统计。

    Args:
        hours: 统计时间窗口（小时），默认 24
    Returns:
        {intent_name: count} 字典
    """
    stats: dict[str, int] = {}
    now = datetime.now(timezone.utc)

    try:
        for offset in range(hours):
            hour_label = now.replace(minute=0, second=0, microsecond=0)
            # Python 3.13+ 兼容：手动构建
            from datetime import timedelta
            target = hour_label - timedelta(hours=offset)
            hour_key = _INTENT_STATS_HOURLY.format(hour=target.strftime("%Y%m%d%H"))
            data = await redis_client.hgetall(hour_key)
            for k, v in data.items():
                stats[k] = stats.get(k, 0) + int(v)
    except Exception:
        pass

    return stats
