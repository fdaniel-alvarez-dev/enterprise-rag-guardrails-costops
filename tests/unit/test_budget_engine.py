from __future__ import annotations

import os
import tempfile

from app.budget.engine import BudgetEngine
from app.budget.models import TenantBudget, UsageRecord
from app.budget.storage import SqliteBudgetPolicyStore, utc_month_key
from app.schemas import DegradeMode


def test_budget_degrades_cache_only_when_low_remaining() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "t.sqlite3")
        store = SqliteBudgetPolicyStore(path=path)
        store.upsert_budget(TenantBudget(tenant_id="t", monthly_budget_usd=1.0, per_request_budget_usd=0.5))
        engine = BudgetEngine(store, cost_per_1k_input_tokens_usd=0.001, cost_per_1k_output_tokens_usd=0.002)

        # Spend most of the budget.
        store.add_usage(
            UsageRecord(
                tenant_id="t",
                month=utc_month_key(),
                cost_usd=0.75,
                input_tokens=1,
                output_tokens=1,
                degrade_mode=DegradeMode.normal,
                cache_hit=False,
            )
        )

        decision = engine.decide(
            tenant_id="t",
            request_budget_usd=None,
            estimated_generation_cost_usd=0.1,
        )
        assert decision.degrade_mode == DegradeMode.cache_only


def test_budget_denies_when_exhausted() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "t.sqlite3")
        store = SqliteBudgetPolicyStore(path=path)
        store.upsert_budget(TenantBudget(tenant_id="t", monthly_budget_usd=0.0, per_request_budget_usd=0.01))
        engine = BudgetEngine(store, cost_per_1k_input_tokens_usd=0.001, cost_per_1k_output_tokens_usd=0.002)
        decision = engine.decide(
            tenant_id="t",
            request_budget_usd=None,
            estimated_generation_cost_usd=0.001,
        )
        assert decision.allowed is False
        assert decision.degrade_mode == DegradeMode.deny
