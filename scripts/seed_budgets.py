from __future__ import annotations

from app.budget.models import TenantBudget
from app.deps import budget_policy_store


def main() -> None:
    store = budget_policy_store()
    store.upsert_budget(TenantBudget(tenant_id="acme", monthly_budget_usd=1.0, per_request_budget_usd=0.05))
    store.upsert_budget(TenantBudget(tenant_id="tiny", monthly_budget_usd=0.01, per_request_budget_usd=0.001))
    print("seeded_budgets=acme,tiny")


if __name__ == "__main__":
    main()

