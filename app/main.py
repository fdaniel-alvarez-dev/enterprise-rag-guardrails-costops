from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import ORJSONResponse
from starlette.responses import Response

from app.budget.models import TenantBudget
from app.config import Settings
from app.deps import budget_policy_store, rag_service, redis_client, retrieval_backend, settings
from app.logging_setup import configure_logging
from app.metrics import LATENCY, REQUESTS, metrics_response
from app.schemas import BudgetUpsert, ChatRequest, PolicyUpsert

configure_logging(settings().log_level)

app = FastAPI(title="enterprise-rag-guardrails-costops", default_response_class=ORJSONResponse)


@app.middleware("http")
async def prom_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    start = time.perf_counter()
    status = 500
    try:
        resp = await call_next(request)
        status = resp.status_code
        return resp
    finally:
        endpoint = request.url.path
        method = request.method
        REQUESTS.labels(endpoint=endpoint, method=method, status=str(status)).inc()
        LATENCY.labels(endpoint=endpoint, method=method).observe(time.perf_counter() - start)


@app.get("/health")
def health(s: Settings = Depends(settings)) -> dict[str, Any]:  # noqa: B008
    checks: dict[str, Any] = {"redis": False, "retrieval": False}
    try:
        redis_client().ping()
        checks["redis"] = True
    except Exception:
        checks["redis_error"] = "unreachable"

    try:
        retrieval_backend().ensure_ready()
        checks["retrieval"] = True
    except Exception:
        checks["retrieval_error"] = "unreachable"

    return {"status": "ok" if all(v is True for k, v in checks.items() if k in ("redis", "retrieval")) else "degraded", "env": s.app_env, "checks": checks}


@app.get("/metrics")
def metrics() -> Response:
    return metrics_response()


@app.post("/chat")
def chat(req: ChatRequest) -> Any:
    return rag_service().chat(tenant_id=req.tenant_id, query=req.query, request_budget_usd=req.request_budget_usd)


def _require_admin(api_key: str | None, s: Settings) -> None:
    if api_key != s.admin_api_key:
        raise HTTPException(status_code=401, detail="unauthorized")


@app.post("/admin/budget")
def admin_budget(
    body: BudgetUpsert,
    x_admin_api_key: str | None = Header(default=None),
    s: Settings = Depends(settings),  # noqa: B008
) -> dict[str, bool]:
    _require_admin(x_admin_api_key, s)
    store = budget_policy_store()
    store.upsert_budget(
        TenantBudget(
            tenant_id=body.tenant_id,
            monthly_budget_usd=body.monthly_budget_usd,
            per_request_budget_usd=body.per_request_budget_usd,
        )
    )
    return {"ok": True}


@app.post("/admin/policies")
def admin_policies(
    body: PolicyUpsert,
    x_admin_api_key: str | None = Header(default=None),
    s: Settings = Depends(settings),  # noqa: B008
) -> dict[str, bool]:
    _require_admin(x_admin_api_key, s)
    store = budget_policy_store()
    store.upsert_policy(body)
    return {"ok": True}
