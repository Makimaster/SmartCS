"""统一 LLM 客户端（全员共享）。

各模块（意图识别、推荐话术、摘要、Agent 等）都通过这里调用 LLM，
避免重复实现。底层走 OpenAI 兼容协议（Qwen / DeepSeek 均支持）。
"""
from collections.abc import AsyncGenerator

from openai import AsyncOpenAI

from app.config import settings


class LLMClient:
    def __init__(self):
        self.provider = settings.LLM_PROVIDER
        self.model = settings.LLM_MODEL
        api_key = settings.LLM_API_KEY
        base_url = settings.LLM_BASE_URL
        if api_key:
            self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        else:
            self._client = None

    def _ensure_client(self):
        if self._client is None:
            raise RuntimeError(
                "LLM 客户端未配置，请在 .env 中设置 LLM_API_KEY 和 LLM_BASE_URL"
            )

    async def chat(
        self,
        messages: list[dict],
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> str:
        """一次性返回完整回复。

        Args:
            messages: [{"role": "system"|"user"|"assistant", "content": str}]
            temperature: 模型温度，不传则使用全局配置
            max_tokens: 最大生成 token 数
            response_format: 如 {"type": "json_object"} 强制 JSON 输出
        """
        self._ensure_client()
        params: dict = {
            "model": self.model,
            "messages": messages,
        }
        if temperature is not None:
            params["temperature"] = temperature
        else:
            params["temperature"] = settings.LLM_TEMPERATURE
        if max_tokens is not None:
            params["max_tokens"] = max_tokens
        if response_format is not None:
            params["response_format"] = response_format

        resp = await self._client.chat.completions.create(**params)
        return resp.choices[0].message.content or ""

    async def stream(
        self, messages: list[dict], temperature: float | None = None
    ) -> AsyncGenerator[str, None]:
        """流式返回 token，供 SSE 使用。"""
        self._ensure_client()
        params: dict = {
            "model": self.model,
            "messages": messages,
            "stream": True,
        }
        if temperature is not None:
            params["temperature"] = temperature
        else:
            params["temperature"] = settings.LLM_TEMPERATURE

        stream_resp = await self._client.chat.completions.create(**params)
        async for chunk in stream_resp:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def is_configured(self) -> bool:
        """LLM 是否已配置（有 API Key）。未配置时上层走降级逻辑。"""
        return self._client is not None

    async def chat_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        temperature: float | None = None,
    ):
        """带工具调用（Function Calling）的对话。

        返回 OpenAI 原始 message 对象，含 .content 与 .tool_calls，
        供 Agent 编排器（模块5）驱动 ReAct 循环。
        """
        self._ensure_client()
        params: dict = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "temperature": temperature
            if temperature is not None
            else settings.LLM_TEMPERATURE,
        }
        resp = await self._client.chat.completions.create(**params)
        return resp.choices[0].message


llm_client = LLMClient()
