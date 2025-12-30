from __future__ import annotations

import json
import logging
import os
import time

from app.deps import rag_service

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("jobs.drift_monitor")


def main() -> None:
    svc = rag_service()
    total = 0
    denied = 0
    retrieval_only = 0
    schema_fail = 0
    start = time.perf_counter()

    with open("data/drift_queries.jsonl", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            total += 1
            try:
                resp = svc.chat(
                    tenant_id=item["tenant_id"],
                    query=item["query"],
                    request_budget_usd=None,
                )
            except Exception:
                schema_fail += 1
                log.exception("drift_sample_failed")
                continue

            if resp.degrade_mode.value == "deny":
                denied += 1
            if resp.degrade_mode.value == "retrieval-only":
                retrieval_only += 1

            log.info(
                "drift_sample",
                extra={
                    "tenant_id": resp.tenant_id,
                    "degrade_mode": resp.degrade_mode.value,
                    "cache_hit": resp.cache_hit,
                    "citations": len(resp.citations),
                    "safety_allowed": resp.safety.allowed,
                },
            )

    dur = time.perf_counter() - start
    log.info(
        "drift_summary",
        extra={
            "total": total,
            "denied": denied,
            "retrieval_only": retrieval_only,
            "schema_fail": schema_fail,
            "duration_seconds": dur,
        },
    )

    # Export a Prometheus textfile snippet that the API appends to /metrics.
    out_path = "data/drift_results.prom"
    os.makedirs("data", exist_ok=True)
    lines = [
        "# HELP rag_drift_samples_total Drift monitor samples processed",
        "# TYPE rag_drift_samples_total counter",
        f"rag_drift_samples_total {total}",
        "# HELP rag_drift_denied_total Drift samples denied",
        "# TYPE rag_drift_denied_total counter",
        f"rag_drift_denied_total {denied}",
        "# HELP rag_drift_retrieval_only_total Drift samples in retrieval-only",
        "# TYPE rag_drift_retrieval_only_total counter",
        f"rag_drift_retrieval_only_total {retrieval_only}",
        "# HELP rag_drift_schema_fail_total Drift samples failed",
        "# TYPE rag_drift_schema_fail_total counter",
        f"rag_drift_schema_fail_total {schema_fail}",
        "# HELP rag_drift_duration_seconds Drift job runtime seconds",
        "# TYPE rag_drift_duration_seconds gauge",
        f"rag_drift_duration_seconds {dur}",
        "",
    ]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
