from __future__ import annotations

from typing import Any

from app.cache.types import CacheResult


class InMemorySemanticCache:
    def __init__(self) -> None:
        self._store: dict[str, dict[str, Any]] = {}

    def get(self, key: str, tenant_id: str) -> CacheResult:  # tenant_id kept for signature parity
        value = self._store.get(key)
        return CacheResult(hit=value is not None, value=value)

    def set(self, key: str, tenant_id: str, value: dict[str, Any]) -> None:
        self._store[key] = value
