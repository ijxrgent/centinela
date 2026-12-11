data "aws_caller_identity" "actual" {}

# El proveedor OIDC ya existe (lo comparte con la veterinaria): solo lo leemos
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

locals {
  repo          = "ijxrgent/centinela"
  region        = "us-east-2"
  cuenta        = data.aws_caller_identity.actual.account_id
  bucket_estado = "centinela-tfstate-jurgen-7k3q"
}

# ---------- Confianza: QUIÉN puede usar el rol ----------
data "aws_iam_policy_document" "github_confianza" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }

    # El token tiene que ser para AWS
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # Y venir de ESTE repo, desde la rama main
    # GitHub incluye los IDs permanentes de la cuenta y del repo (usuario@ID/repo@ID):
    # así, si alguien registrara el mismo nombre en el futuro, no podría usar este rol.
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:ijxrgent@180128280/centinela@1482670179:ref:refs/heads/main"]
    }
  }
}

# Ojo: el nombre NO empieza por "centinela-", a propósito (ver abajo)
resource "aws_iam_role" "github" {
  name               = "github-actions-centinela"
  assume_role_policy = data.aws_iam_policy_document.github_confianza.json
}

# ---------- Permisos: QUÉ puede hacer el pipeline ----------
data "aws_iam_policy_document" "github_permisos" {
  statement {
    sid       = "EstadoListar"
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${local.bucket_estado}"]
  }

  statement {
    sid       = "EstadoLeerEscribir"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::${local.bucket_estado}/centinela/*"]
  }

  statement {
    sid     = "Dynamo"
    actions = ["dynamodb:*"]
    resources = [
      "arn:aws:dynamodb:${local.region}:${local.cuenta}:table/centinela-*",
    ]
  }

  statement {
    sid       = "Lambdas"
    actions   = ["lambda:*"]
    resources = ["arn:aws:lambda:${local.region}:${local.cuenta}:function:centinela-*"]
  }

  statement {
    sid = "ConexionStream"
    actions = [
      "lambda:CreateEventSourceMapping",
      "lambda:GetEventSourceMapping",
      "lambda:UpdateEventSourceMapping",
      "lambda:DeleteEventSourceMapping",
      "lambda:ListEventSourceMappings",
      "lambda:ListTags",
      "lambda:TagResource",
      "lambda:UntagResource",
    ]
    resources = ["*"]
  }

  statement {
    sid = "Roles"
    actions = [
      "iam:GetRole", "iam:CreateRole", "iam:DeleteRole", "iam:UpdateRole",
      "iam:UpdateAssumeRolePolicy", "iam:TagRole", "iam:UntagRole", "iam:ListRoleTags",
      "iam:PutRolePolicy", "iam:GetRolePolicy", "iam:DeleteRolePolicy",
      "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
      "iam:ListInstanceProfilesForRole", "iam:PassRole",
    ]
    resources = ["arn:aws:iam::${local.cuenta}:role/centinela-*"]
  }

  statement {
    sid     = "Logs"
    actions = ["logs:*"]
    resources = [
      "arn:aws:logs:${local.region}:${local.cuenta}:log-group:/aws/lambda/centinela-*",
      "arn:aws:logs:${local.region}:${local.cuenta}:log-group:/aws/lambda/centinela-*:*",
    ]
  }

  statement {
    sid       = "LogsListar"
    actions   = ["logs:DescribeLogGroups"]
    resources = ["*"]
  }

  statement {
    sid       = "SNS"
    actions   = ["sns:*"]
    resources = ["arn:aws:sns:${local.region}:${local.cuenta}:centinela-*"]
  }

  statement {
    sid       = "Scheduler"
    actions   = ["scheduler:*"]
    resources = ["arn:aws:scheduler:${local.region}:${local.cuenta}:schedule/default/centinela-*"]
  }

  statement {
    sid       = "Alarmas"
    actions   = ["cloudwatch:*"]
    resources = ["arn:aws:cloudwatch:${local.region}:${local.cuenta}:alarm:centinela-*"]
  }

  statement {
    sid       = "AlarmasListar"
    actions   = ["cloudwatch:DescribeAlarms"]
    resources = ["*"]
  }

    statement {
    sid     = "BucketEstado"
    actions = ["s3:*"]
    resources = [
      "arn:aws:s3:::centinela-estado-*",
      "arn:aws:s3:::centinela-estado-*/*",
    ]
  }

  statement {
    sid     = "CloudFront"
    actions = ["cloudfront:*"]
    resources = [
      "arn:aws:cloudfront::${local.cuenta}:distribution/*",
      "arn:aws:cloudfront::${local.cuenta}:origin-access-control/*",
      "arn:aws:cloudfront::${local.cuenta}:cache-policy/*",
    ]
  }
}

resource "aws_iam_role_policy" "github" {
  name   = "github-actions-centinela-permisos"
  role   = aws_iam_role.github.id
  policy = data.aws_iam_policy_document.github_permisos.json
}

output "rol_github_arn" {
  value = aws_iam_role.github.arn
}