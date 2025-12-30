from __future__ import annotations

import hashlib
import json
from typing import Any

import orjson
import redis

from app.cache.types import CacheResult
from app.metrics import CACHE_HITS, CACHE_MISSES


def _stable_hash(payload: dict[str, Any]) -> str:
    raw = orjson.dumps(payload, option=orjson.OPT_SORT_KEYS)
    return hashlib.sha256(raw).hexdigest()


def build_cache_key(
    *,
    tenant_id: str,
    normalized_query: str,
    policy_version: int,
    model_id: str,
    retrieval_config: dict[str, Any],
) -> str:
    suffix = _stable_hash(
        {
            "q": normalized_query,
            "policy_version": policy_version,
            "model_id": model_id,
            "retrieval": retrieval_config,
        }
    )
    return f"ragcache:{tenant_id}:{suffix}"


class SemanticCache:
    def __init__(self, client: redis.Redis[bytes], ttl_seconds: int) -> None:
        self._redis = client
        self._ttl_seconds = ttl_seconds

    def get(self, key: str, tenant_id: str) -> CacheResult:
        raw = self._redis.get(key)
        if raw is None:
            CACHE_MISSES.labels(tenant_id=tenant_id).inc()
            return CacheResult(hit=False, value=None)
        CACHE_HITS.labels(tenant_id=tenant_id).inc()
        return CacheResult(hit=True, value=json.loads(raw))

    def set(self, key: str, tenant_id: str, value: dict[str, Any]) -> None:
        payload = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        self._redis.setex(key, self._ttl_seconds, payload)
