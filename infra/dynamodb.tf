resource "aws_dynamodb_table" "resultados" {
  name           = "centinela-resultados"
  billing_mode   = "PROVISIONED"
  read_capacity  = 1
  write_capacity = 1

  hash_key  = "url" # clave de partición
  range_key = "ts"  # clave de ordenación

  attribute {
    name = "url"
    type = "S"
  }

  attribute {
    name = "ts"
    type = "S"
  }

  ttl {
    attribute_name = "expira_en"
    enabled        = true
  }

  stream_enabled   = true
  stream_view_type = "NEW_IMAGE"
}

# Resumen diario por sitio: pre-agregación para la página de estado
resource "aws_dynamodb_table" "diario" {
  name           = "centinela-diario"
  billing_mode   = "PROVISIONED"
  read_capacity  = 1
  write_capacity = 1

  hash_key  = "url"
  range_key = "fecha" # "2026-12-11"

  attribute {
    name = "url"
    type = "S"
  }

  attribute {
    name = "fecha"
    type = "S"
  }

  ttl {
    attribute_name = "expira_en"
    enabled        = true
  }
}