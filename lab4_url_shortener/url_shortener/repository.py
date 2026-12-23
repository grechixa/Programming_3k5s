from hashlib import sha256

from .redis_client import RedisClient

MAX_CODE_ATTEMPTS = 100


class CodeAttemptsExhausted(Exception):
    """Не удалось найти свободный короткий код."""


class LinkRepository:
    def __init__(self, redis: RedisClient) -> None:
        self._redis = redis

    async def create(self, url: str) -> str:
        base_code = sha256(url.encode("utf-8")).hexdigest()[:6]
        for attempt in range(MAX_CODE_ATTEMPTS):
            code = base_code if attempt == 0 else f"{base_code}-{attempt}"
            if await self._redis.set_if_absent(f"link:{code}", url):
                return code
            if await self.get(code) == url:
                return code

        raise CodeAttemptsExhausted

    async def get(self, code: str) -> str | None:
        return await self._redis.get(f"link:{code}")
