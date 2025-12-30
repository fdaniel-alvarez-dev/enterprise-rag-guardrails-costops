# Terraform (AWS Mode)

This deploys the API to AWS with:
- VPC (public/private subnets)
- ECS Fargate service (FastAPI)
- OpenSearch Serverless (vector collection)
- ElastiCache Redis
- DynamoDB (budgets/policies/usage)
- IAM least privilege + CloudWatch logs

## Prereqs
- Terraform >= 1.6
- AWS credentials with permissions to create the resources above

## Deploy
```bash
cd terraform
terraform init
terraform apply
```

After apply, use the `alb_dns_name` output:
```bash
curl -fsS http://$(terraform output -raw alb_dns_name)/health
```

## Notes
- App runs in safe `MODEL_PROVIDER=mock` by default. Enable Bedrock by setting:
  - `-var 'model_provider=bedrock'`
  - `-var 'use_bedrock=true'`
  - `-var 'enable_bedrock=true'`
  - `-var 'bedrock_model_arns=[\"arn:aws:bedrock:REGION::foundation-model/MODEL_ID\"]'`

### Key variables (recommended)
- `admin_api_key`: protects `/admin/*` endpoints
- `image_tag`: the ECR image tag to deploy
- `opensearch_allow_from_public`: defaults to `true` for a functional default; set to `false` only after wiring VPC access for OpenSearch Serverless
