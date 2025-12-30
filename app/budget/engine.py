from __future__ import annotations

from dataclasses import dataclass

from app.budget.models import BudgetDecision, TenantBudget, UsageRecord
from app.budget.storage import BudgetPolicyStore, utc_month_key
from app.metrics import BUDGET_BREACH
from app.schemas import DegradeMode


@dataclass(frozen=True)
class CostEstimate:
    input_tokens: int
    output_tokens: int
    cost_usd: float


class BudgetEngine:
    def __init__(
        self,
        store: BudgetPolicyStore,
        *,
        cost_per_1k_input_tokens_usd: float,
        cost_per_1k_output_tokens_usd: float,
        default_monthly_budget_usd: float = 50.0,
        default_per_request_budget_usd: float = 0.05,
    ) -> None:
        self._store = store
        self._in_cost = cost_per_1k_input_tokens_usd
        self._out_cost = cost_per_1k_output_tokens_usd
        self._default_budget = TenantBudget(
            tenant_id="__default__",
            monthly_budget_usd=default_monthly_budget_usd,
            per_request_budget_usd=default_per_request_budget_usd,
        )

    def get_or_default_budget(self, tenant_id: str) -> TenantBudget:
        budget = self._store.get_budget(tenant_id)
        if budget is None:
            return TenantBudget(
                tenant_id=tenant_id,
                monthly_budget_usd=self._default_budget.monthly_budget_usd,
                per_request_budget_usd=self._default_budget.per_request_budget_usd,
            )
        return budget

    def estimate_cost(self, *, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens / 1000.0) * self._in_cost + (output_tokens / 1000.0) * self._out_cost

    def decide(
        self,
        *,
        tenant_id: str,
        request_budget_usd: float | None,
        estimated_generation_cost_usd: float,
    ) -> BudgetDecision:
        budget = self.get_or_default_budget(tenant_id)
        month = utc_month_key()
        spend = self._store.month_spend(tenant_id, month)
        remaining = max(0.0, budget.monthly_budget_usd - spend)

        if remaining <= 0.0:
            BUDGET_BREACH.labels(tenant_id=tenant_id, reason="monthly_exhausted").inc()
            return BudgetDecision(
                allowed=False,
                degrade_mode=DegradeMode.deny,
                remaining_monthly_usd=0.0,
                reason="monthly_budget_exhausted",
            )

        effective_per_request = budget.per_request_budget_usd
        if request_budget_usd is not None:
            effective_per_request = min(effective_per_request, request_budget_usd)

        if remaining < effective_per_request:
            BUDGET_BREACH.labels(tenant_id=tenant_id, reason="low_remaining").inc()
            return BudgetDecision(
                allowed=True,
                degrade_mode=DegradeMode.cache_only,
                remaining_monthly_usd=remaining,
                reason="low_remaining_monthly_budget",
            )

        if effective_per_request < estimated_generation_cost_usd:
            BUDGET_BREACH.labels(tenant_id=tenant_id, reason="per_request_too_low").inc()
            return BudgetDecision(
                allowed=True,
                degrade_mode=DegradeMode.retrieval_only,
                remaining_monthly_usd=remaining,
                reason="per_request_budget_too_low_for_generation",
            )

        return BudgetDecision(
            allowed=True,
            degrade_mode=DegradeMode.normal,
            remaining_monthly_usd=remaining,
            reason=None,
        )

    def record_usage(
        self,
        *,
        tenant_id: str,
        cost_usd: float,
        input_tokens: int,
        output_tokens: int,
        degrade_mode: DegradeMode,
        cache_hit: bool,
    ) -> None:
        month = utc_month_key()
        self._store.add_usage(
            UsageRecord(
                tenant_id=tenant_id,
                month=month,
                cost_usd=cost_usd,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                degrade_mode=degrade_mode,
                cache_hit=cache_hit,
            )
        )

