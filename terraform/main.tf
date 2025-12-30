module "vpc" {
  source = "./modules/vpc"
  name   = var.name
}

module "ecr" {
  source = "./modules/ecr"
  name   = var.name
}

module "ddb" {
  source = "./modules/dynamodb"
  name   = var.name
}

module "iam" {
  source         = "./modules/iam"
  name           = var.name
  aws_region     = var.aws_region
  ddb_table_name = module.ddb.table_name
  enable_bedrock     = var.enable_bedrock
  bedrock_model_arns = var.bedrock_model_arns
}

module "redis" {
  source              = "./modules/redis"
  name                = var.name
  vpc_id              = module.vpc.vpc_id
  vpc_cidr            = module.vpc.vpc_cidr
  private_subnet_ids   = module.vpc.private_subnet_ids
}

module "opensearch" {
  source = "./modules/opensearch_serverless"
  name   = var.name
  principal_arn = module.iam.task_role_arn
  allow_from_public = var.opensearch_allow_from_public
}

module "ecs" {
  source             = "./modules/ecs_service"
  name               = var.name
  vpc_id             = module.vpc.vpc_id
  public_subnet_ids  = module.vpc.public_subnet_ids
  private_subnet_ids = module.vpc.private_subnet_ids
  ecr_repo_url       = module.ecr.repository_url
  image_tag          = var.image_tag

  ddb_table_name   = module.ddb.table_name
  redis_endpoint   = module.redis.redis_endpoint
  opensearch_url   = module.opensearch.collection_endpoint
  aws_region       = var.aws_region
  admin_api_key    = var.admin_api_key
  model_provider   = var.model_provider
  model_id         = var.model_id
  use_bedrock      = var.use_bedrock

  task_role_arn           = module.iam.task_role_arn
  task_execution_role_arn = module.iam.task_execution_role_arn
}
