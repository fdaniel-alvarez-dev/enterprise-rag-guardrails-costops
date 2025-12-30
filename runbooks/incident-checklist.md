# Incident Checklist

## Declare
- Start incident channel and assign roles (IC, Comms, Ops)
- Capture start time, affected tenants, blast radius

## Triage
- Verify `/health` and `/metrics`
- Check error rate and latency alerts
- Identify dependency failures (Redis/OpenSearch/Bedrock/DynamoDB)

## Mitigation options
- Degrade to `retrieval-only` by reducing per-request budget or tripping circuit breaker thresholds
- Scale ECS tasks (AWS) / restart containers (local)
- Roll back to last known good release

## Post-incident
- Document root cause and remediation
- Add regression test or alert refinement

