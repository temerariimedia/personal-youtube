# AWS Secrets Manager for application secrets

resource "aws_secretsmanager_secret" "pvsp_secrets" {
  name        = "${var.cluster_name}/pvsp-secrets"
  description = "PVSP application secrets (database, redis, jwt, etc.)"

  recovery_window_in_days = 7

  tags = {
    Name        = "${var.cluster_name}-pvsp-secrets"
    Environment = var.environment
    Project     = "PVSP"
  }
}

# Secret values (initial values - should be rotated)
resource "aws_secretsmanager_secret_version" "pvsp_secrets" {
  secret_id = aws_secretsmanager_secret.pvsp_secrets.id

  secret_string = jsonencode({
    DATABASE_PASSWORD      = var.database_password
    REDIS_PASSWORD         = var.redis_password
    JWT_SECRET             = var.jwt_secret
    OPENSEARCH_PASSWORD    = var.opensearch_password
    CLOUDFRONT_PRIVATE_KEY = var.cloudfront_private_key
  })

  lifecycle {
    ignore_changes = [secret_string]
  }
}

# IAM policy for services to read secrets
resource "aws_iam_policy" "secrets_read" {
  name        = "${var.cluster_name}-secrets-read"
  description = "Policy to read PVSP secrets from Secrets Manager"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret",
        ]
        Resource = aws_secretsmanager_secret.pvsp_secrets.arn
      },
      {
        Effect = "Allow"
        Action = [
          "kms:Decrypt",
        ]
        Resource = "*"
        Condition = {
          StringEquals = {
            "kms:ViaService" = "secretsmanager.${var.aws_region}.amazonaws.com"
          }
        }
      }
    ]
  })

  tags = {
    Name        = "${var.cluster_name}-secrets-read"
    Environment = var.environment
  }
}

variable "database_password" {
  description = "Database password (will be stored in Secrets Manager)"
  type        = string
  sensitive   = true
  default     = ""
}

variable "redis_password" {
  description = "Redis password (will be stored in Secrets Manager)"
  type        = string
  sensitive   = true
  default     = ""
}

variable "jwt_secret" {
  description = "JWT secret key (will be stored in Secrets Manager)"
  type        = string
  sensitive   = true
  default     = ""
}

variable "opensearch_password" {
  description = "OpenSearch master user password (will be stored in Secrets Manager)"
  type        = string
  sensitive   = true
  default     = ""
}

variable "cloudfront_private_key" {
  description = "CloudFront private key for signed URLs (will be stored in Secrets Manager)"
  type        = string
  sensitive   = true
  default     = ""
}
