data "archive_file" "alertas" {
  type        = "zip"
  source_dir  = "${path.module}/../alertas"
  output_path = "${path.module}/build/alertas.zip"
}

resource "aws_cloudwatch_log_group" "alertas" {
  name              = "/aws/lambda/centinela-alertas"
  retention_in_days = 7
}

resource "aws_iam_role" "alertas" {
  name               = "centinela-alertas-rol"
  assume_role_policy = data.aws_iam_policy_document.lambda_confianza.json
}

data "aws_iam_policy_document" "alertas_permisos" {
  statement {
    sid       = "EscribirLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.alertas.arn}:*"]
  }

  statement {
    sid = "LeerStream"
    actions = [
      "dynamodb:DescribeStream",
      "dynamodb:GetRecords",
      "dynamodb:GetShardIterator",
      "dynamodb:ListStreams",
    ]
    resources = [aws_dynamodb_table.resultados.stream_arn]
  }

  statement {
    sid       = "BuscarAnterior"
    actions   = ["dynamodb:Query"]
    resources = [aws_dynamodb_table.resultados.arn]
  }

  statement {
    sid       = "EnviarAlerta"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.alertas.arn]
  }
}

resource "aws_iam_role_policy" "alertas" {
  name   = "centinela-alertas-permisos"
  role   = aws_iam_role.alertas.id
  policy = data.aws_iam_policy_document.alertas_permisos.json
}

resource "aws_lambda_function" "alertas" {
  function_name    = "centinela-alertas"
  role             = aws_iam_role.alertas.arn
  runtime          = var.python_runtime
  handler          = "lambda_function.lambda_handler"
  filename         = data.archive_file.alertas.output_path
  source_code_hash = data.archive_file.alertas.output_base64sha256
  timeout          = 15
  memory_size      = 128

  environment {
    variables = {
      TABLA         = aws_dynamodb_table.resultados.name
      TOPIC_ARN     = aws_sns_topic.alertas.arn
      UMBRAL_ALERTA = tostring(var.umbral_alerta)
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.alertas,
    aws_iam_role_policy.alertas,
  ]
}

resource "aws_lambda_event_source_mapping" "stream_a_alertas" {
  event_source_arn              = aws_dynamodb_table.resultados.stream_arn
  function_name                 = aws_lambda_function.alertas.arn
  starting_position             = "LATEST"
  batch_size                    = 10
  maximum_retry_attempts        = 2
  maximum_record_age_in_seconds = 3600

  # Solo invoca la Lambda con registros nuevos: los borrados del TTL ni la despiertan
  filter_criteria {
    filter {
      pattern = jsonencode({ eventName = ["INSERT"] })
    }
  }
}