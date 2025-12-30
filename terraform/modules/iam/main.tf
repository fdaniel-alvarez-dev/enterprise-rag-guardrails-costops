data "aws_caller_identity" "current" {}

data "aws_iam_policy_document" "ecs_tasks" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "task_execution" {
  name               = "${var.name}-task-exec"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks.json
}

resource "aws_iam_role_policy_attachment" "task_exec_attach" {
  role      = aws_iam_role.task_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role" "task" {
  name               = "${var.name}-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks.json
}

data "aws_iam_policy_document" "task_policy" {
  statement {
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Query"]
    resources = ["arn:aws:dynamodb:${var.aws_region}:${data.aws_caller_identity.current.account_id}:table/${var.ddb_table_name}"]
  }

  # Required to call OpenSearch Serverless data plane (further restricted by collection access policy).
  statement {
    actions   = ["aoss:APIAccessAll"]
    resources = ["*"]
  }

  dynamic "statement" {
    for_each = var.enable_bedrock ? [1] : []
    content {
      actions   = ["bedrock:InvokeModel"]
      resources = length(var.bedrock_model_arns) > 0 ? var.bedrock_model_arns : ["*"]
    }
  }
}

resource "aws_iam_policy" "task" {
  name   = "${var.name}-task-policy"
  policy = data.aws_iam_policy_document.task_policy.json
}

resource "aws_iam_role_policy_attachment" "task_attach" {
  role      = aws_iam_role.task.name
  policy_arn = aws_iam_policy.task.arn
}

output "task_execution_role_arn" {
  value = aws_iam_role.task_execution.arn
}

output "task_role_arn" {
  value = aws_iam_role.task.arn
}
