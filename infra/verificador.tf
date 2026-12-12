# Empaqueta la carpeta verificador/ en un zip (adiós Compress-Archive)
data "archive_file" "verificador" {
  type        = "zip"
  source_dir  = "${path.module}/../verificador"
  output_path = "${path.module}/build/verificador.zip"
}

# Grupo de logs con retención, creado ANTES que la Lambda
resource "aws_cloudwatch_log_group" "verificador" {
  name              = "/aws/lambda/centinela-verificador"
  retention_in_days = 7
}

resource "aws_iam_role" "verificador" {
  name               = "centinela-verificador-rol"
  assume_role_policy = data.aws_iam_policy_document.lambda_confianza.json
}

data "aws_iam_policy_document" "verificador_permisos" {
  statement {
    sid       = "EscribirLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.verificador.arn}:*"]
  }

  statement {
    sid       = "GuardarResultados"
    actions   = ["dynamodb:PutItem"]
    resources = [aws_dynamodb_table.resultados.arn]
  }

  statement {
    sid       = "SumarResumenDiario"
    actions   = ["dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.diario.arn]
  }
}

resource "aws_iam_role_policy" "verificador" {
  name   = "centinela-verificador-permisos"
  role   = aws_iam_role.verificador.id
  policy = data.aws_iam_policy_document.verificador_permisos.json
}

resource "aws_lambda_function" "verificador" {
  function_name    = "centinela-verificador"
  role             = aws_iam_role.verificador.arn
  runtime          = var.python_runtime
  handler          = "lambda_function.lambda_handler"
  filename         = data.archive_file.verificador.output_path
  source_code_hash = data.archive_file.verificador.output_base64sha256
  timeout          = 25
  memory_size      = 128

  environment {
    variables = {
      TABLA        = aws_dynamodb_table.resultados.name
      TABLA_DIARIO = aws_dynamodb_table.diario.name
      SITIOS       = join(",", [for s in var.sitios : s.url])
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.verificador,
    aws_iam_role_policy.verificador,
  ]
}

# Sin reintentos asíncronos: en un minuto llega la siguiente revisión
resource "aws_lambda_function_event_invoke_config" "verificador" {
  function_name                = aws_lambda_function.verificador.function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 60
}