# Architecture Overview

This repo provides a production-oriented RAG API with **guardrails** and **cost controls**, designed to run locally in minutes and deploy to AWS with Terraform.

## Data flow (`POST /chat`)
1) **Budget pre-check** (per-tenant, per-request)
2) **Semantic cache lookup** (Redis; key includes `policy_version` + `model_id`)
3) **Guardrails (input)**: PII scrubbing + prompt-injection heuristic
4) **Retrieval**: OpenSearch vector search (local OpenSearch container; AWS OpenSearch Serverless)
5) **Generation**:
   - Default: **mock model** (deterministic, safe) to keep the repo runnable without credentials
   - Optional: **AWS Bedrock** when enabled via config/IAM
6) **Guardrails (output)**: safety checks + JSONSchema validation + PII scrubbing
7) **Usage accounting** (DynamoDB in AWS mode; SQLite in local mode)
8) **Degradation on budget breach**: cache-only → retrieval-only → deny

## Local mode
- `docker-compose.yml` starts:
  - FastAPI container
  - Redis
  - OpenSearch (single node; security disabled for speed)
- Data persistence:
  - SQLite file mounted at `data/local.sqlite3`

## AWS mode (Terraform)
- VPC with public subnets for ALB and private subnets for ECS tasks and Redis
- ECS Fargate service behind an ALB with `/health` health checks
- OpenSearch Serverless (vector collection)
- ElastiCache Redis
- DynamoDB single-table storage for policies/budgets/usage
- IAM task role with least-privilege access (Bedrock permission is opt-in)

## Observability
- Prometheus metrics exposed at `GET /metrics`
- Grafana dashboard JSON in `observability/grafana-dashboards/`
- Prometheus alert rules in `observability/prometheus-alerts/`
