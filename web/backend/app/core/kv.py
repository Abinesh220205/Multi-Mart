"""Tiny key/value facade over Redis with an in-process fallback (used for rate limiting, token deny-list, job locks)."""
from __future__ import annotations

import logging
import threading
import time

from app.core.config import settings

logger = logging.getLogger(__name__)


class KV:
    def __init__(self) -> None:
        self._redis = None
        self._tried = False
        self._mem: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def _client(self):
        if self._tried:
            return self._redis
        self._tried = True
        if settings.REDIS_URL:
            try:
                import redis

                client = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1, decode_responses=True)
                client.ping()
                self._redis = client
            except Exception as exc:  # pragma: no cover - depends on infra
                logger.warning("Redis unavailable (%s); using in-memory fallback", exc)
        return self._redis

    # -- memory helpers
    def _mem_get(self, key: str) -> str | None:
        item = self._mem.get(key)
        if not item:
            return None
        value, expires = item
        if expires < time.time():
            self._mem.pop(key, None)
            return None
        return value

    def incr(self, key: str, ttl: int) -> int:
        client = self._client()
        if client is not None:
            try:
                pipe = client.pipeline()
                pipe.incr(key)
                pipe.expire(key, ttl, nx=True)
                return int(pipe.execute()[0])
            except Exception as exc:  # pragma: no cover
                logger.warning("Redis incr failed: %s", exc)
        with self._lock:
            current = self._mem_get(key)
            expires = self._mem[key][1] if current is not None else time.time() + ttl
            value = int(current or 0) + 1
            self._mem[key] = (str(value), expires)
            return value

    def set(self, key: str, ttl: int, value: str = "1") -> None:
        client = self._client()
        if client is not None:
            try:
                client.setex(key, ttl, value)
                return
            except Exception as exc:  # pragma: no cover
                logger.warning("Redis set failed: %s", exc)
        with self._lock:
            self._mem[key] = (value, time.time() + ttl)

    def exists(self, key: str) -> bool:
        client = self._client()
        if client is not None:
            try:
                return bool(client.exists(key))
            except Exception as exc:  # pragma: no cover
                logger.warning("Redis exists failed: %s", exc)
        with self._lock:
            return self._mem_get(key) is not None

    def acquire_lock(self, key: str, ttl: int) -> bool:
        client = self._client()
        if client is not None:
            try:
                return bool(client.set(key, "1", nx=True, ex=ttl))
            except Exception as exc:  # pragma: no cover
                logger.warning("Redis lock failed: %s", exc)
        with self._lock:
            if self._mem_get(key) is not None:
                return False
            self._mem[key] = ("1", time.time() + ttl)
            return True

    def clear_memory(self) -> None:
        with self._lock:
            self._mem.clear()


kv = KV()
