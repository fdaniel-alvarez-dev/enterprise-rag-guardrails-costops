variable "name" { type = string }
variable "aws_region" { type = string }
variable "ddb_table_name" { type = string }

variable "enable_bedrock" {
  type    = bool
  default = false
}

variable "bedrock_model_arns" {
  type    = list(string)
  default = []
}
