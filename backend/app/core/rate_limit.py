"""Fixed-window rate limiting.

Uses Redis when ``REDIS_URL`` is configured (multi-instance safe);
falls back to an in-process counter so local dev needs no services.
"""

import logging
import time

from app.core.config import get_settings

logger = logging.getLogger("finsight.ratelimit")


class InMemoryLimiter:
    def __init__(self) -> None:
        self._windows: dict[str, tuple[int, int]] = {}  # key -> (window_start, count)

    def hit(self, key: str, limit: int, window_seconds: int) -> bool:
        """Record a request. Returns True if allowed, False if over limit."""
        now = int(time.time())
        window = now - (now % window_seconds)
        start, count = self._windows.get(key, (window, 0))
        if start != window:
            start, count = window, 0
        count += 1
        self._windows[key] = (start, count)
        if len(self._windows) > 10_000:  # bound memory under key churn
            self._windows = {k: v for k, v in self._windows.items() if v[0] == window}
        return count <= limit


class RedisLimiter:
    def __init__(self, url: str) -> None:
        import redis

        self._client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)

    def hit(self, key: str, limit: int, window_seconds: int) -> bool:
        now = int(time.time())
        window = now - (now % window_seconds)
        redis_key = f"rl:{key}:{window}"
        try:
            pipe = self._client.pipeline()
            pipe.incr(redis_key)
            pipe.expire(redis_key, window_seconds + 1)
            count, _ = pipe.execute()
            return int(count) <= limit
        except Exception:  # noqa: BLE001 — availability over strictness if Redis is down
            logger.warning("redis unavailable, rate limit check skipped")
            return True


def build_limiter():
    settings = get_settings()
    if settings.redis_url:
        try:
            limiter = RedisLimiter(settings.redis_url)
            logger.info("rate limiter: redis")
            return limiter
        except Exception:  # noqa: BLE001
            logger.warning("redis init failed, using in-memory limiter")
    return InMemoryLimiter()
