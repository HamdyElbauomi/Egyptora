# Where the site keeps data: PostgreSQL on RDS, uploaded files on S3, images in ECR, secrets in SSM Parameter Store.

data "aws_caller_identity" "current" {}

# ---------- database ----------

resource "random_password" "db" {
  length  = 32
  special = false # goes into a URL
}

resource "random_password" "readonly" {
  length  = 32
  special = false
}

resource "aws_db_subnet_group" "main" {
  name       = var.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "main" {
  identifier     = var.name
  engine         = "postgres"
  engine_version = "16"
  instance_class = var.db_instance_class

  allocated_storage     = 20
  max_allocated_storage = 50
  storage_type          = "gp3"
  storage_encrypted     = true

  db_name  = "egyptora"
  username = "egyptora_app"
  password = random_password.db.result

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]
  publicly_accessible    = false
  multi_az               = false

  backup_retention_period    = var.db_backup_days
  backup_window              = "01:00-02:00" # UTC: 3-4 am in Egypt
  maintenance_window         = "sun:02:30-sun:03:30"
  auto_minor_version_upgrade = true
  apply_immediately          = true

  # A demo site that is destroyed between uses: no final snapshot, no deletion protection.
  skip_final_snapshot = true
  deletion_protection = false
}

# ---------- uploaded files ----------

resource "aws_s3_bucket" "uploads" {
  bucket        = "${var.name}-uploads-${data.aws_caller_identity.current.account_id}"
  force_destroy = true # `terraform destroy` removes the photos too
}

resource "aws_s3_bucket_public_access_block" "uploads" {
  bucket                  = aws_s3_bucket.uploads.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "uploads" {
  bucket = aws_s3_bucket.uploads.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# ---------- container images ----------

resource "aws_ecr_repository" "app" {
  for_each             = toset(["api", "web"])
  name                 = "${var.name}-${each.key}"
  image_tag_mutability = "MUTABLE"
  force_delete         = true
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  for_each   = aws_ecr_repository.app
  repository = each.value.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 10 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

# ---------- secrets (SSM Parameter Store, encrypted) ----------

resource "random_password" "jwt" {
  length  = 64
  special = false
}

resource "random_password" "seed" {
  length  = 16
  special = false
}

resource "random_password" "admin" {
  length  = 20
  special = false
}

locals {
  db_host = aws_db_instance.main.address
  generated_secrets = {
    DATABASE_URL           = "postgresql+psycopg://egyptora_app:${random_password.db.result}@${local.db_host}:5432/egyptora"
    READONLY_DATABASE_URL  = "postgresql+psycopg://egyptora_ai_readonly:${random_password.readonly.result}@${local.db_host}:5432/egyptora"
    READONLY_ROLE_PASSWORD = random_password.readonly.result
    JWT_SECRET             = random_password.jwt.result
    SEED_PASSWORD          = random_password.seed.result
    ADMIN_PASSWORD         = random_password.admin.result
  }
  # Only the secrets Hamdy has set in the GitHub environment
  given_secrets = { for k, v in {
    LLM_API_KEY   = var.llm_api_key
    SMTP_PASSWORD = var.smtp_password
    SENTRY_DSN    = var.sentry_dsn
  } : k => v if v != "" }
  secrets = merge(local.generated_secrets, local.given_secrets)
}

resource "aws_ssm_parameter" "secret" {
  for_each = nonsensitive(toset(keys(local.secrets)))
  name     = "/${var.name}/${each.key}"
  type     = "SecureString"
  value    = local.secrets[each.key]
}
