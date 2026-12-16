# Egyptora on AWS (Phase 8). Everything the site needs, created and destroyed with one command.
# Runs from GitHub Actions (.github/workflows/aws.yml) through OIDC: no AWS keys anywhere.
# State lives in the bucket made by infra/bootstrap.sh; the bucket name is passed at `terraform init`.

terraform {
  required_version = ">= 1.10" # S3 state locking without DynamoDB (use_lockfile)

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  backend "s3" {
    key          = "egyptora/terraform.tfstate"
    region       = "eu-north-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "egyptora"
      ManagedBy = "terraform"
    }
  }
}
