# Budget Controls (Sample)

Each tenant has a monthly budget and a per-request budget.
When budgets are constrained, the system degrades in this sequence:
1) cache-only
2) retrieval-only (no generation)
3) deny with a friendly message

