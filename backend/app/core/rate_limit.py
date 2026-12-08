import asyncio
from collections import defaultdict, deque
import logging
import time
from typing import Deque, Dict, Optional, Tuple

from fastapi import Depends, Request
from redis.asyncio import Redis

from app.config.settings import get_settings
from app.core.exceptions import RateLimitExceededError
from app.core.tenant_context import TenantContext, get_tenant_context

logger = logging.getLogger("easybiz.rate_limit")

_LUA_INCR_EXPIRE = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end
local ttl = redis.call("TTL", KEYS[1])
return {current, ttl}
"""


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    real_ip = request.headers.get("X-Real-IP")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


class RateLimiter:
    """Redis-backed fixed-window rate limiter with safe in-memory sliding-window fallback."""

    def __init__(self) -> None:
        self._redis: Optional[Redis] = None
        self._redis_loop: Optional[asyncio.AbstractEventLoop] = None
        self._memory_buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock: Optional[asyncio.Lock] = None
        self._lock_loop: Optional[asyncio.AbstractEventLoop] = None
        self._redis_warned = False

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        if self._lock is None or self._lock_loop is not loop:
            self._lock = asyncio.Lock()
            self._lock_loop = loop
        return self._lock

    def _get_redis(self) -> Optional[Redis]:
        settings = get_settings()
        if not settings.REDIS_URL:
            return None
        loop = asyncio.get_running_loop()
        if self._redis is None or self._redis_loop is not loop:
            self._redis = Redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
            self._redis_loop = loop
        return self._redis

    async def check_limit(
        self, bucket_key: str, *, limit: int, window_seconds: int = 60
    ) -> Tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        if limit <= 0:
            return True, 0

        full_key = f"easybiz:rl:{bucket_key}"
        client = self._get_redis()
        if client is not None:
            try:
                res = await client.eval(_LUA_INCR_EXPIRE, 1, full_key, window_seconds)
                count = int(res[0])
                ttl = max(int(res[1]), 1)
                self._redis_warned = False
                if count > limit:
                    return False, ttl
                return True, 0
            except Exception as exc:
                if not self._redis_warned:
                    logger.warning(
                        "Redis unavailable for rate limiting (%s); falling back to in-memory store.",
                        type(exc).__name__,
                    )
                    self._redis_warned = True

        # Safe in-memory sliding-window fallback
        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._get_lock():
            dq = self._memory_buckets[full_key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])))
                return False, retry_after
            dq.append(now)
            return True, 0

    async def ping_redis(self) -> Tuple[bool, str]:
        """Check live Redis health without throwing."""
        client = self._get_redis()
        if client is None:
            return False, "unconfigured"
        try:
            ok = await client.ping()
            return bool(ok), "ok" if ok else "failed"
        except Exception as exc:
            return False, type(exc).__name__

    async def reset(self) -> None:
        """Clear in-memory buckets and any test rate-limit keys in Redis."""
        async with self._get_lock():
            self._memory_buckets.clear()
        client = self._get_redis()
        if client is not None:
            try:
                keys = [k async for k in client.scan_iter(match="easybiz:rl:*")]
                if keys:
                    await client.delete(*keys)
            except Exception:
                pass


rate_limiter = RateLimiter()


async def rate_limit_auth(request: Request) -> None:
    """Enforce strict IP-based rate limiting on authentication endpoints."""
    settings = get_settings()
    if not settings.RATE_LIMIT_ENABLED:
        return
    ip = _extract_client_ip(request)
    allowed, retry_after = await rate_limiter.check_limit(
        f"auth:{ip}",
        limit=settings.RATE_LIMIT_AUTH_PER_MINUTE,
        window_seconds=60,
    )
    if not allowed:
        raise RateLimitExceededError(retry_after_seconds=retry_after)


async def rate_limit_ai(
    tenant: TenantContext = Depends(get_tenant_context),
) -> TenantContext:
    """Enforce per-business/user rate limiting on AI chat and workflow endpoints."""
    settings = get_settings()
    if not settings.RATE_LIMIT_ENABLED:
        return tenant
    allowed, retry_after = await rate_limiter.check_limit(
        f"ai:{tenant.business_id}:{tenant.user_id}",
        limit=settings.RATE_LIMIT_AI_PER_MINUTE,
        window_seconds=60,
    )
    if not allowed:
        raise RateLimitExceededError(retry_after_seconds=retry_after)
    return tenant
