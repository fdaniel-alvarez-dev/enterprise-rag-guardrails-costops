output "ecr_repository_url" {
  value = module.ecr.repository_url
}

output "alb_dns_name" {
  value = module.ecs.alb_dns_name
}

output "ecs_cluster_name" {
  value = module.ecs.cluster_name
}

output "ecs_service_name" {
  value = module.ecs.service_name
}

output "dynamodb_table_name" {
  value = module.ddb.table_name
}

output "opensearch_endpoint" {
  value = module.opensearch.collection_endpoint
}

output "redis_endpoint" {
  value = module.redis.redis_endpoint
}
