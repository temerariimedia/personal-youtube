# IAM Roles for Service Accounts (IRSA) for EKS pods

# OIDC provider for EKS (if not already created)
data "aws_eks_cluster" "main" {
  name = module.eks.cluster_name
}

data "tls_certificate" "eks" {
  url = data.aws_eks_cluster.main.identity[0].oidc[0].issuer
}

resource "aws_iam_openid_connect_provider" "eks" {
  count = var.create_oidc_provider ? 1 : 0

  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = [data.tls_certificate.eks.certificates[0].sha1_fingerprint]
  url             = data.aws_eks_cluster.main.identity[0].oidc[0].issuer

  tags = {
    Name        = "${var.cluster_name}-oidc"
    Environment = var.environment
  }
}

variable "create_oidc_provider" {
  description = "Whether to create OIDC provider (set to false if already exists)"
  type        = bool
  default     = true
}

# IAM role for upload service (S3 access)
resource "aws_iam_role" "upload_service" {
  name = "${var.cluster_name}-upload-service-irsa"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Federated = data.aws_eks_cluster.main.identity[0].oidc[0].issuer_arn
        }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = {
          StringEquals = {
            "${replace(data.aws_eks_cluster.main.identity[0].oidc[0].issuer, "https://", "")}:sub" = "system:serviceaccount:pvsp:upload-service"
            "${replace(data.aws_eks_cluster.main.identity[0].oidc[0].issuer, "https://", "")}:aud" = "sts.amazonaws.com"
          }
        }
      }
    ]
  })

  tags = {
    Name        = "${var.cluster_name}-upload-service-irsa"
    Environment = var.environment
  }
}

resource "aws_iam_role_policy" "upload_service_s3" {
  name = "${var.cluster_name}-upload-service-s3"
  role = aws_iam_role.upload_service.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket",
          "s3:CreateMultipartUpload",
          "s3:UploadPart",
          "s3:CompleteMultipartUpload",
          "s3:AbortMultipartUpload",
        ]
        Resource = [
          aws_s3_bucket.landing.arn,
          "${aws_s3_bucket.landing.arn}/*",
          aws_s3_bucket.output.arn,
          "${aws_s3_bucket.output.arn}/*",
        ]
      }
    ]
  })
}

# IAM role for transcode service (S3 access)
resource "aws_iam_role" "transcode_service" {
  name = "${var.cluster_name}-transcode-service-irsa"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Federated = data.aws_eks_cluster.main.identity[0].oidc[0].issuer_arn
        }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = {
          StringEquals = {
            "${replace(data.aws_eks_cluster.main.identity[0].oidc[0].issuer, "https://", "")}:sub" = "system:serviceaccount:pvsp:transcode-service"
            "${replace(data.aws_eks_cluster.main.identity[0].oidc[0].issuer, "https://", "")}:aud" = "sts.amazonaws.com"
          }
        }
      }
    ]
  })

  tags = {
    Name        = "${var.cluster_name}-transcode-service-irsa"
    Environment = var.environment
  }
}

resource "aws_iam_role_policy" "transcode_service_s3" {
  name = "${var.cluster_name}-transcode-service-s3"
  role = aws_iam_role.transcode_service.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket",
        ]
        Resource = [
          aws_s3_bucket.landing.arn,
          "${aws_s3_bucket.landing.arn}/*",
          aws_s3_bucket.output.arn,
          "${aws_s3_bucket.output.arn}/*",
        ]
      }
    ]
  })
}

# IAM role for all services (Secrets Manager access)
resource "aws_iam_role" "service_secrets" {
  name = "${var.cluster_name}-service-secrets-irsa"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Federated = data.aws_eks_cluster.main.identity[0].oidc[0].issuer_arn
        }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = {
          StringLike = {
            "${replace(data.aws_eks_cluster.main.identity[0].oidc[0].issuer, "https://", "")}:sub" = "system:serviceaccount:pvsp:*"
            "${replace(data.aws_eks_cluster.main.identity[0].oidc[0].issuer, "https://", "")}:aud" = "sts.amazonaws.com"
          }
        }
      }
    ]
  })

  tags = {
    Name        = "${var.cluster_name}-service-secrets-irsa"
    Environment = var.environment
  }
}

resource "aws_iam_role_policy_attachment" "service_secrets" {
  role       = aws_iam_role.service_secrets.name
  policy_arn = aws_iam_policy.secrets_read.arn
}

# Outputs for Kubernetes service account annotations
output "upload_service_role_arn" {
  value       = aws_iam_role.upload_service.arn
  description = "IAM role ARN for upload service IRSA"
}

output "transcode_service_role_arn" {
  value       = aws_iam_role.transcode_service.arn
  description = "IAM role ARN for transcode service IRSA"
}

output "service_secrets_role_arn" {
  value       = aws_iam_role.service_secrets.arn
  description = "IAM role ARN for service secrets IRSA"
}
