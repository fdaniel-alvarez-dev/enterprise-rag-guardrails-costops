variable "name" { type = string }
variable "principal_arn" { type = string }

variable "allow_from_public" {
  type    = bool
  default = true
}
