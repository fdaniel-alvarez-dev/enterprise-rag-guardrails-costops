variable "name" { type = string }
variable "vpc_id" { type = string }
variable "public_subnet_ids" { type = list(string) }
variable "private_subnet_ids" { type = list(string) }
variable "ecr_repo_url" { type = string }
variable "image_tag" { type = string }

variable "ddb_table_name" { type = string }
variable "redis_endpoint" { type = string }
variable "opensearch_url" { type = string }
variable "aws_region" { type = string }
variable "admin_api_key" { type = string }

variable "model_provider" { type = string }
variable "model_id" { type = string }
variable "use_bedrock" { type = bool }

variable "task_role_arn" { type = string }
variable "task_execution_role_arn" { type = string }
