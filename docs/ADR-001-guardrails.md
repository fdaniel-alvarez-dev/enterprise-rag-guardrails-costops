# ADR-001: Guardrails Design

## Context
Enterprise RAG systems face recurring failure modes:
- PII leakage (inputs or outputs)
- Prompt injection attempts that try to override policies
- Unsafe content generation
- Non-compliant structured outputs that break downstream systems

This repo implements a guardrails layer that is **policy-versioned** and observable.

## Decision
We implement the following guardrails, enforced for every `/chat` call:
1) **PII scrubbing**: regex-based email/phone redaction applied to input and output.
2) **Prompt injection heuristic**: phrase-based detection; when `injection_strict=true`, the system degrades to `retrieval-only`.
3) **Content safety check**: configurable denylist categories; unsafe outputs are replaced with a safe message and counted via Prometheus.
4) **JSONSchema output validation**: the final response is validated against a strict JSONSchema; failures return a safe response and increment a counter.
5) **Circuit breaker**: repeated model failures degrade to `retrieval-only` to preserve uptime and predictability.

Policies are stored with explicit versions. Cache keys include `policy_version` so policy updates automatically invalidate semantic cache entries.

## Consequences
- This design is fast and local-friendly (no external guardrails services required).
- Regex/heuristics are intentionally conservative; in production you can replace them with advanced detectors.
- Policy versioning makes changes auditable and reduces risk of stale cached responses violating new policies.

