"""Redis 客户端（会话缓存 / 检索结果缓存）。"""
import redis.asyncio as redis

from app.config import settings

redis_client: redis.Redis = redis.from_url(
    settings.redis_url, encoding="utf-8", decode_responses=True
)


async def get_redis() -> redis.Redis:
    return redis_client
