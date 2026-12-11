locals {
  funciones = {
    verificador = aws_lambda_function.verificador.function_name
    alertas     = aws_lambda_function.alertas.function_name
    estado      = aws_lambda_function.estado.function_name
  }
}

# Una alarma de errores por cada Lambda
resource "aws_cloudwatch_metric_alarm" "errores" {
  for_each = local.funciones

  alarm_name          = "centinela-${each.key}-errores"
  alarm_description   = "Centinela mismo esta fallando: ${each.value}"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = each.value }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertas.arn]
  ok_actions          = [aws_sns_topic.alertas.arn]
}

# Dead man's switch: suena si el verificador DEJA de ejecutarse
resource "aws_cloudwatch_metric_alarm" "verificador_sin_ejecuciones" {
  alarm_name          = "centinela-verificador-sin-ejecuciones"
  alarm_description   = "El verificador no se ha ejecutado en 5 minutos"
  namespace           = "AWS/Lambda"
  metric_name         = "Invocations"
  dimensions          = { FunctionName = aws_lambda_function.verificador.function_name }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alertas.arn]
  ok_actions          = [aws_sns_topic.alertas.arn]
}