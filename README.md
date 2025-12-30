# enterprise-rag-guardrails-costops

Enterprise-grade Retrieval-Augmented Generation (RAG) API with **guardrails** (PII scrubbing, injection defense, schema validation) and **cost controls** (per-tenant budgets + graceful degradation). Runs locally in **<15 minutes** with Docker Compose and ships **Terraform** for AWS.

## 30-second overview (Recruiter Test)
- **Problem**: Enterprise RAG needs strong safety controls and predictable spend.
- **Solution**: FastAPI service with policy-versioned guardrails + DynamoDB-backed budget engine + Redis semantic cache + OpenSearch vector retrieval.
- **Business impact**: Prevents unsafe outputs, reduces hallucinations via grounding, and enforces budgets with graceful degradation.
- **Proof**: Unit/integration/e2e tests + offline eval + drift monitor + dashboards + alerts + CI security scans + DAST.

## Architecture (Local + AWS)
```mermaid
flowchart LR
  U[Client] -->|/chat| API[FastAPI RAG API]
  API --> GR["Guardrails<br/>PII + safety + injection + schema"]
  API --> BUD["Budget Engine<br/>per-tenant + per-request"]
  API --> C[(Redis Semantic Cache)]
  API --> RET["Retrieval<br/>OpenSearch vector / FAISS fallback"]
  API --> LLM["Bedrock (optional)<br/>Mock by default"]
  BUD -->|usage| DDB["(DynamoDB in AWS)<br/>SQLite in local"]
  RET --> OS[(OpenSearch)]
```

## Quickstart (Local Mode)
Prereqs: Docker + Docker Compose.

```bash
cp .env.example .env
make run-local
```

Seed sample policies/budgets and ingest sample docs:
```bash
make setup
make seed-policies seed-budgets ingest
```

Try it:
```bash
curl -s http://localhost:8000/health | jq
curl -s -X POST http://localhost:8000/chat -H "content-type: application/json" -d '{"tenant_id":"acme","query":"What is our refund policy?"}' | jq
```

Admin endpoints (require `X-Admin-API-Key: $ADMIN_API_KEY`):
```bash
curl -s -X POST http://localhost:8000/admin/budget \
  -H "content-type: application/json" -H "X-Admin-API-Key: local-admin" \
  -d '{"tenant_id":"acme","monthly_budget_usd":1.0,"per_request_budget_usd":0.05}'
```

## Run tests
```bash
make setup
make test
make integration   # requires docker compose services
make e2e
```

## Demo script
1) Start stack: `make run-local`
2) Seed + ingest: `make setup && make seed-policies seed-budgets ingest`
3) Call `/chat` for grounded answers (with citations)
4) Lower budget via `/admin/budget` and watch degradation (cache-only → retrieval-only → deny)
5) Open `/metrics` and inspect cache hit/budget breach counters

## AWS Mode (Terraform)
See `terraform/README.md` for prerequisites and deployment steps. The app runs in **mock mode by default**; set `MODEL_PROVIDER=bedrock` and provide AWS credentials to enable Bedrock calls.

## Where to look
- API: `app/main.py`
- Guardrails: `app/guardrails/`
- Budget engine: `app/budget/`
- Retrieval: `app/retrieval/`
- Cache: `app/cache/`
- Scripts: `scripts/`
- Dashboards/alerts: `observability/`
- Runbooks: `runbooks/`
- ADR: `docs/ADR-001-guardrails.md`
- Architecture doc: `docs/ARCHITECTURE.md`
