"""Pequeno armazenamento chave-valor com prazo: Redis, ou memória se o Redis cair."""
import time
from threading import Lock
from typing import Optional

import redis

from app.core.config import settings

class _NoRedis:
    """Usado quando REDIS_URL está vazio (site publicado sem Redis): tudo vai para a memória."""

    def __getattr__(self, name):
        raise redis.ConnectionError("Redis não configurado")


def make_client(**kwargs):
    if not settings.REDIS_URL.strip():
        return _NoRedis()
    return redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1, **kwargs)


_redis = make_client(decode_responses=True)
_memory: dict[str, tuple[str, float]] = {}
_lock = Lock()


def _mem_get(key: str) -> Optional[str]:
    with _lock:
        value, expires = _memory.get(key, (None, 0.0))
        if value is None or expires < time.time():
            _memory.pop(key, None)
            return None
        return value


def get(key: str) -> Optional[str]:
    try:
        return _redis.get(key)
    except redis.RedisError:
        return _mem_get(key)


def set(key: str, value: str, ttl_seconds: int) -> None:
    try:
        _redis.set(key, value, ex=ttl_seconds)
    except redis.RedisError:
        with _lock:
            _memory[key] = (value, time.time() + ttl_seconds)


def incr(key: str, ttl_seconds: int) -> int:
    """Soma 1 e devolve o total. O prazo começa na primeira vez."""
    try:
        pipe = _redis.pipeline()
        pipe.incr(key)
        pipe.expire(key, ttl_seconds, nx=True)
        return int(pipe.execute()[0])
    except redis.RedisError:
        with _lock:
            value, expires = _memory.get(key, ("0", 0.0))
            if expires < time.time():
                value, expires = "0", time.time() + ttl_seconds
            count = int(value) + 1
            _memory[key] = (str(count), expires)
            return count


def delete(key: str) -> None:
    try:
        _redis.delete(key)
    except redis.RedisError:
        with _lock:
            _memory.pop(key, None)
