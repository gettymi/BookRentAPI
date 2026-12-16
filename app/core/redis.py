import redis.asyncio as redis
from typing import AsyncGenerator
from app.core.config import settings

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

CATALOG_KEY_PATTERN = "books:*"


async def get_redis() -> AsyncGenerator[redis.Redis, None]:
    """
    FastAPI dependency that yields the async Redis client instance.
    """
    yield redis_client


async def invalidate_catalog(client: redis.Redis) -> None:
    """
    Drops every cached catalog page.

    Uses SCAN instead of KEYS: KEYS walks the whole keyspace in one blocking
    call and stalls every other Redis client while it runs. SCAN walks it in
    small batches. UNLINK frees the memory in the background.
    """
    batch: list[str] = []
    async for key in client.scan_iter(match=CATALOG_KEY_PATTERN, count=500):
        batch.append(key)
        if len(batch) >= 500:
            await client.unlink(*batch)
            batch.clear()
    if batch:
        await client.unlink(*batch)
