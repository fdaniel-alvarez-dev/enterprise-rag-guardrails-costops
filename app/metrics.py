from __future__ import annotations

import os

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response

REQUESTS = Counter(
    "rag_api_requests_total",
    "Total API requests",
    ["endpoint", "method", "status"],
)
LATENCY = Histogram(
    "rag_api_request_latency_seconds",
    "API request latency (seconds)",
    ["endpoint", "method"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)

CACHE_HITS = Counter("rag_cache_hits_total", "Semantic cache hits", ["tenant_id"])
CACHE_MISSES = Counter("rag_cache_misses_total", "Semantic cache misses", ["tenant_id"])

BUDGET_BREACH = Counter("rag_budget_breaches_total", "Budget breach events", ["tenant_id", "reason"])
SAFETY_VIOLATIONS = Counter("rag_safety_violations_total", "Safety policy violations", ["tenant_id", "category"])
SCHEMA_FAILURES = Counter("rag_schema_failures_total", "JSONSchema validation failures", ["tenant_id"])
INJECTION_DETECTED = Counter("rag_injection_detected_total", "Prompt injection detected", ["tenant_id"])


def metrics_response() -> Response:
    payload = bytearray(generate_latest())
    extra_path = os.environ.get("DRIFT_METRICS_PATH", "data/drift_results.prom")
    if os.path.exists(extra_path):
        try:
            with open(extra_path, "rb") as f:
                extra = f.read()
            payload.extend(b"\n")
            payload.extend(extra)
        except Exception:
            # Best-effort: do not break /metrics if the drift file is unreadable.
            pass
    return Response(bytes(payload), media_type=CONTENT_TYPE_LATEST)
