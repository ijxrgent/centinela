data "archive_file" "estado" {
  type        = "zip"
  source_dir  = "${path.module}/../estado"
  output_path = "${path.module}/build/estado.zip"
}

resource "aws_cloudwatch_log_group" "estado" {
  name              = "/aws/lambda/centinela-estado"
  retention_in_days = 7
}

resource "aws_iam_role" "estado" {
  name               = "centinela-estado-rol"
  assume_role_policy = data.aws_iam_policy_document.lambda_confianza.json
}

data "aws_iam_policy_document" "estado_permisos" {
  statement {
    sid       = "EscribirLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.estado.arn}:*"]
  }

  statement {
    sid     = "LeerHistorial"
    actions = ["dynamodb:Query"]
    resources = [
      aws_dynamodb_table.diario.arn,
      aws_dynamodb_table.resultados.arn,
    ]
  }

  statement {
    sid       = "PublicarPagina"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.estado.arn}/index.html"]
  }
}

resource "aws_iam_role_policy" "estado" {
  name   = "centinela-estado-permisos"
  role   = aws_iam_role.estado.id
  policy = data.aws_iam_policy_document.estado_permisos.json
}

resource "aws_lambda_function" "estado" {
  function_name    = "centinela-estado"
  role             = aws_iam_role.estado.arn
  runtime          = var.python_runtime
  handler          = "lambda_function.lambda_handler"
  filename         = data.archive_file.estado.output_path
  source_code_hash = data.archive_file.estado.output_base64sha256
  timeout          = 30
  memory_size      = 128

  environment {
    variables = {
      TABLA        = aws_dynamodb_table.resultados.name
      TABLA_DIARIO = aws_dynamodb_table.diario.name
      SITIOS_JSON  = jsonencode(var.sitios)
      BUCKET       = aws_s3_bucket.estado.bucket
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.estado,
    aws_iam_role_policy.estado,
  ]
}

resource "aws_lambda_function_event_invoke_config" "estado" {
  function_name                = aws_lambda_function.estado.function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 60
}

resource "aws_scheduler_schedule" "estado" {
  name                = "centinela-estado-cada-10-min"
  schedule_expression = "rate(10 minutes)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.estado.arn
    role_arn = aws_iam_role.scheduler.arn

    retry_policy {
      maximum_retry_attempts       = 0
      maximum_event_age_in_seconds = 60
    }
  }
}