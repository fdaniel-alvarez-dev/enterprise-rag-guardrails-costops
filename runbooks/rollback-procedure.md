# Rollback Procedure (AWS Mode)

## Canary rollback
1) Confirm elevated error rate/latency via metrics.
2) Stop canary: revert ECS task definition to previous revision.
3) Monitor `rag_api_requests_total{status=~"5.."}` and latency histograms for recovery.

## Infra rollback
If a Terraform change caused the issue:
1) `terraform plan` to confirm diffs.
2) `terraform apply` the last known good commit (or revert PR).
3) Validate dependencies (OpenSearch Serverless/ElastiCache/DynamoDB) are healthy.

