# S3 backend for Terraform state storage

resource "aws_s3_bucket" "terraform_state" {
  bucket = "${var.cluster_name}-terraform-state-${var.environment}"

  tags = {
    Name        = "${var.cluster_name}-terraform-state"
    Environment = var.environment
    Purpose     = "Terraform state storage"
  }
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets  = true
}

# DynamoDB table for state locking
resource "aws_dynamodb_table" "terraform_state_lock" {
  name           = "${var.cluster_name}-terraform-state-lock"
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = "LockID"

  attribute {
    name = "LockID"
    type = "S"
  }

  tags = {
    Name        = "${var.cluster_name}-terraform-state-lock"
    Environment = var.environment
    Purpose     = "Terraform state locking"
  }
}

# Outputs for backend configuration
output "terraform_state_bucket" {
  value       = aws_s3_bucket.terraform_state.id
  description = "S3 bucket for Terraform state"
}

output "terraform_state_lock_table" {
  value       = aws_dynamodb_table.terraform_state_lock.name
  description = "DynamoDB table for Terraform state locking"
}
