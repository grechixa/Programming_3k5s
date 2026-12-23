from redis.asyncio import Redis


class RedisClient:
    def __init__(self, url: str) -> None:
        self._redis = Redis.from_url(url, decode_responses=True)

    async def get(self, key: str) -> str | None:
        return await self._redis.get(key)

    async def set_if_absent(self, key: str, value: str) -> bool:
        return bool(await self._redis.set(key, value, nx=True))

    async def aclose(self) -> None:
        await self._redis.aclose()
