output "site_url" {
  description = "The site, over HTTPS (put this in the QR code)."
  value       = local.site_url
}

output "cluster" {
  value = aws_ecs_cluster.main.name
}

output "ecr_api" {
  value = aws_ecr_repository.app["api"].repository_url
}

output "ecr_web" {
  value = aws_ecr_repository.app["web"].repository_url
}

# For one-off tasks started by the workflow (aws ecs run-task)
output "task_subnets" {
  value = join(",", aws_subnet.public[*].id)
}

output "task_security_group" {
  value = aws_security_group.app.id
}

output "uploads_bucket" {
  value = aws_s3_bucket.uploads.bucket
}

output "admin_email" {
  value = var.admin_email
}
