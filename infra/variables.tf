variable "region" {
  description = "The project's AWS Region (fixed by the AWS project: Stockholm)."
  type        = string
  default     = "eu-north-1"
}

variable "name" {
  description = "Prefix for every resource name."
  type        = string
  default     = "egyptora"
}

variable "image_tag" {
  description = "Tag of the API and web images in ECR to run (the git commit, set by the workflow)."
  type        = string
  default     = "latest"
}

variable "alert_email" {
  description = "Where CloudWatch alarms are sent. AWS emails a confirmation link first."
  type        = string
  default     = "egyptora1@gmail.com"
}

variable "mail_from_address" {
  description = "Address the site's emails come from; with Gmail SMTP it must be the Gmail account itself."
  type        = string
  default     = "egyptora1@gmail.com"
}

variable "smtp_host" {
  type    = string
  default = "smtp.gmail.com"
}

variable "smtp_user" {
  type    = string
  default = "egyptora1@gmail.com"
}

variable "admin_email" {
  description = "The demo site's administrator account (created by the seed task)."
  type        = string
  default     = "admin@egyptora.app"
}

# Secrets that only Hamdy has. They come from the GitHub environment "aws" (TF_VAR_...), are stored in SSM
# Parameter Store as encrypted SecureStrings, and are passed to the containers only when set.
variable "llm_api_key" {
  type      = string
  default   = ""
  sensitive = true
}

variable "smtp_password" {
  description = "Gmail app password for smtp_user (Google account > Security > App passwords)."
  type        = string
  default     = ""
  sensitive   = true
}

variable "sentry_dsn" {
  type      = string
  default   = ""
  sensitive = true
}

variable "llm_model" {
  type    = string
  default = "nvidia/nemotron-3.5-super-vl-120b-a12b" # NVIDIA build (40 requests/min); text and images, thinking off
}

variable "llm_base_url" {
  type    = string
  default = "https://integrate.api.nvidia.com/v1"
}

variable "api_count" {
  description = "Number of API tasks. 2 keeps the site up while one is replaced."
  type        = number
  default     = 2
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_backup_days" {
  description = "Days of automatic RDS backups (point-in-time restore). Free-plan accounts are refused more than 1; set 7 after upgrading to the Paid plan."
  type        = number
  default     = 1
}

variable "services_on" {
  description = "false only for the first deploy, before the database is migrated: the services exist with no task."
  type        = bool
  default     = true
}
