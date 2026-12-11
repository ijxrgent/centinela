data "aws_iam_policy_document" "scheduler_confianza" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "centinela-scheduler-rol"
  assume_role_policy = data.aws_iam_policy_document.scheduler_confianza.json
}

data "aws_iam_policy_document" "scheduler_permisos" {
  statement {
    actions = ["lambda:InvokeFunction"]
    resources = [
      aws_lambda_function.verificador.arn,
      aws_lambda_function.estado.arn,
    ]
  }
}

resource "aws_iam_role_policy" "scheduler" {
  name   = "centinela-scheduler-permisos"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler_permisos.json
}

resource "aws_scheduler_schedule" "cada_minuto" {
  name                = "centinela-cada-minuto"
  schedule_expression = "rate(1 minute)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.verificador.arn
    role_arn = aws_iam_role.scheduler.arn

    retry_policy {
      maximum_retry_attempts       = 0
      maximum_event_age_in_seconds = 60
    }
  }
}