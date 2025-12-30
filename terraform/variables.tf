variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  type    = string
  default = "enterprise-rag-guardrails-costops"
}

variable "image_tag" {
  type    = string
  default = "latest"
}

variable "admin_api_key" {
  type      = string
  sensitive = true
  default   = "change-me"
}

variable "enable_bedrock" {
  type    = bool
  default = false
}

variable "bedrock_model_arns" {
  type    = list(string)
  default = []
  validation {
    condition     = var.enable_bedrock == false || length(var.bedrock_model_arns) > 0
    error_message = "When enable_bedrock=true, bedrock_model_arns must include at least one model ARN for least-privilege access."
  }
}

variable "model_provider" {
  type    = string
  default = "mock"
  validation {
    condition     = contains(["mock", "bedrock"], var.model_provider)
    error_message = "model_provider must be one of: mock, bedrock."
  }
}

variable "model_id" {
  type    = string
  default = "mock/enterprise-rag"
}

variable "use_bedrock" {
  type    = bool
  default = false
  validation {
    condition     = var.use_bedrock == false || (var.model_provider == "bedrock" && var.enable_bedrock == true)
    error_message = "When use_bedrock=true, set model_provider=\"bedrock\" and enable_bedrock=true."
  }
}

variable "opensearch_allow_from_public" {
  type    = bool
  default = true
}
