from __future__ import annotations

from dataclasses import dataclass

from app.schemas import DegradeMode


@dataclass(frozen=True)
class TenantBudget:
    tenant_id: str
    monthly_budget_usd: float
    per_request_budget_usd: float


@dataclass(frozen=True)
class BudgetDecision:
    allowed: bool
    degrade_mode: DegradeMode
    remaining_monthly_usd: float
    reason: str | None


@dataclass(frozen=True)
class UsageRecord:
    tenant_id: str
    month: str
    cost_usd: float
    input_tokens: int
    output_tokens: int
    degrade_mode: DegradeMode
    cache_hit: bool

