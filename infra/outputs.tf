output "tabla" {
  value = aws_dynamodb_table.resultados.name
}

output "tema_alertas_arn" {
  value = aws_sns_topic.alertas.arn
}