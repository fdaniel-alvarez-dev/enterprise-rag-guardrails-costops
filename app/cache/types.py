from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CacheResult:
    hit: bool
    value: dict[str, Any] | None

