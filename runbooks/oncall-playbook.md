# On-Call Playbook

## Primary SLOs
- Availability: `/health` returns 200 and `status=ok|degraded`
- Latency: p95 `/chat` under configured threshold
- Safety: `rag_safety_violations_total` stable/low
- Cost controls: `rag_budget_breaches_total` expected and explainable

## First checks
1) Grafana dashboard: `observability/grafana-dashboards/rag-api-overview.json`
2) Prometheus alerts: `observability/prometheus-alerts/rag-alerts.yml`
3) API logs (JSON) in CloudWatch (AWS) or container logs (local)

## Common incidents
- Increased 5xx: check downstream dependencies (Redis/OpenSearch/Bedrock)
- Schema failures: check deployment/version skew; confirm `policy_version`
- Budget denies: confirm tenant budgets and usage storage health

