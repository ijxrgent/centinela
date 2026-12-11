locals {
  bucket_estado = "centinela-estado-jurgen-7k3q"
}

resource "aws_s3_bucket" "estado" {
  bucket        = local.bucket_estado
  force_destroy = true # el contenido se regenera solo; se puede borrar sin miedo
}

resource "aws_s3_bucket_public_access_block" "estado" {
  bucket                  = aws_s3_bucket.estado.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_cloudfront_origin_access_control" "estado" {
  name                              = "centinela-estado-oac"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_distribution" "estado" {
  enabled             = true
  comment             = "Centinela - pagina de estado"
  default_root_object = "index.html"
  price_class         = "PriceClass_100"

  origin {
    domain_name              = aws_s3_bucket.estado.bucket_regional_domain_name
    origin_id                = "s3-estado"
    origin_access_control_id = aws_cloudfront_origin_access_control.estado.id
  }

  default_cache_behavior {
    target_origin_id       = "s3-estado"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true
    # Política administrada "CachingOptimized" (su ID es fijo en todas las cuentas).
    # Respeta el Cache-Control que pone la Lambda (5 minutos).
    cache_policy_id = "658327ea-f89d-4fab-a63d-7e88639e58f6"
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

# Solo ESTA distribución puede leer el bucket
data "aws_iam_policy_document" "estado_bucket" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.estado.arn}/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.estado.arn]
    }
  }
}

resource "aws_s3_bucket_policy" "estado" {
  bucket = aws_s3_bucket.estado.id
  policy = data.aws_iam_policy_document.estado_bucket.json
}