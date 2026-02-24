import redis.asyncio as redis

from app.config import get_settings

_pool: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = redis.from_url(settings.redis_url, decode_responses=True)
    return _pool
