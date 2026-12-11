output "tabla" {
  value = aws_dynamodb_table.resultados.name
}

output "tema_alertas_arn" {
  value = aws_sns_topic.alertas.arn
}

output "url_estado" {
  value = "https://${aws_cloudfront_distribution.estado.domain_name}"
}