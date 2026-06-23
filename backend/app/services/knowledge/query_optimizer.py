"""查询优化（模块 1.3）：问题改写 + 查询扩展。

- rewrite_query: 结合对话历史，将口语化/省略/错别字问题改写为标准检索问句
- expand_query: 生成同义/近义变体查询，提高召回率
- 使用 LLM（AsyncOpenAI 客户端），待项目统一客户端后替换
"""
import logging
from pathlib import Path

from openai import AsyncOpenAI

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 提示词模板
# ---------------------------------------------------------------------------

_PROMPTS_DIR = Path(__file__).parent / "prompts"
_rewrite_prompt_template: str | None = None


def _load_rewrite_prompt() -> str:
    """懒加载查询改写提示词模板。"""
    global _rewrite_prompt_template
    if _rewrite_prompt_template is None:
        path = _PROMPTS_DIR / "rewrite_query.md"
        _rewrite_prompt_template = path.read_text(encoding="utf-8")
    return _rewrite_prompt_template


# ---------------------------------------------------------------------------
# LLM 客户端
# ---------------------------------------------------------------------------


def _get_llm_client() -> AsyncOpenAI:
    """使用项目 LLM 配置创建客户端。"""
    return AsyncOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
    )


# ---------------------------------------------------------------------------
# 核心接口
# ---------------------------------------------------------------------------


async def rewrite_query(query: str, history: list[dict] | None = None) -> str:
    """结合对话历史改写查询，补全省略、纠正错别字。

    Args:
        query: 用户原始查询
        history: 对话历史 [{"role": "user/assistant", "content": "..."}]

    Returns:
        改写后的查询字符串。若改写失败则返回原始查询。
    """
    if not settings.LLM_API_KEY:
        logger.debug("LLM API Key 未配置，跳过查询改写")
        return query

    try:
        template = _load_rewrite_prompt()

        # 格式化对话历史（取最近 3 轮）
        history_str = ""
        if history:
            history_str = "\n".join(
                f"{h.get('role', 'user')}: {h.get('content', '')}"
                for h in history[-6:]
            )

        prompt = template.format(history=history_str, query=query)

        client = _get_llm_client()
        resp = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,  # 改写需要确定性
            max_tokens=256,
        )

        rewritten = resp.choices[0].message.content.strip()
        if not rewritten:
            return query

        logger.info("查询改写: '%s' -> '%s'", query, rewritten)
        return rewritten

    except Exception as e:
        logger.warning("查询改写失败，返回原始查询: %s", e)
        return query


async def expand_query(query: str) -> list[str]:
    """同义词 / 近义词扩展，生成多个变体查询。

    Returns:
        扩展后的查询列表（包含原始查询）。若扩展失败则仅返回原始查询。
    """
    if not settings.LLM_API_KEY:
        return [query]

    try:
        client = _get_llm_client()
        resp = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是检索查询扩展器。给定用户查询，生成3个语义相同但表述不同的变体查询，"
                        "用于提高检索召回率。每行输出一个变体，不要编号，不要解释。"
                    ),
                },
                {"role": "user", "content": query},
            ],
            temperature=0.5,
            max_tokens=256,
        )

        content = resp.choices[0].message.content.strip()
        variants = [line.strip() for line in content.split("\n") if line.strip()]

        # 合并去重
        all_queries = [query] + variants
        seen: set[str] = set()
        unique: list[str] = []
        for q in all_queries:
            if q not in seen:
                seen.add(q)
                unique.append(q)

        logger.info("查询扩展: '%s' -> %s", query, unique)
        return unique

    except Exception as e:
        logger.warning("查询扩展失败，返回原始查询: %s", e)
        return [query]
