"""统一 LLM 客户端（全员共享）。

各模块（意图识别、推荐话术、摘要、Agent 等）都通过这里调用 LLM，
避免重复实现。底层走 OpenAI 兼容协议（Qwen / DeepSeek 均支持）。

TODO(组长/模块5): 接入真实 SDK（如 openai AsyncOpenAI），实现 chat / stream。
"""
from collections.abc import AsyncGenerator

from app.config import settings


class LLMClient:
    def __init__(self):
        self.provider = settings.LLM_PROVIDER
        self.model = settings.LLM_MODEL
        # TODO: self._client = AsyncOpenAI(api_key=..., base_url=...)

    async def chat(self, messages: list[dict], **kwargs) -> str:
        """一次性返回完整回复。

        Args:
            messages: [{"role": "user"|"system"|"assistant", "content": str}]
        """
        raise NotImplementedError("TODO: 接入真实 LLM SDK")

    async def stream(self, messages: list[dict], **kwargs) -> AsyncGenerator[str, None]:
        """流式返回 token，供 SSE 使用。"""
        raise NotImplementedError("TODO: 接入真实 LLM 流式 SDK")
        yield  # pragma: no cover


llm_client = LLMClient()
