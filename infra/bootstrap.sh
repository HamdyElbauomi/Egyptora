#!/usr/bin/env bash
# One-time setup, run once by the account owner in AWS CloudShell (eu-north-1). Already done for account
# 066356374688 on 2026-12-16 (trust policy updated 2026-12-17 for the ID-based subject); kept here so the setup can be repeated on a new account.
# Creates what Terraform itself needs and cannot create:
#   1. the S3 bucket that holds Terraform's state (versioned, private)
#   2. GitHub's OIDC identity provider, so GitHub Actions can sign in without AWS keys
#   3. the role the "AWS" workflow takes on, trusted only for this repository's "aws" environment
# Safe to run twice. Afterwards: in GitHub, Settings → Environments → New environment "aws", with yourself as a
# required reviewer and only the main branch allowed.
export AWS_PAGER=""
region=eu-north-1
repo=HamdyElbauomi/Egyptora
# GitHub now sends the subject with the owner's and repository's numeric IDs (they never change, so a new
# account or repository with the same name can't match). Both forms are accepted.
repo_with_ids=HamdyElbauomi@190223752/Egyptora@1406494125
account=$(aws sts get-caller-identity --query Account --output text)
bucket="egyptora-tfstate-$account"

# 1. state bucket
if ! aws s3api head-bucket --bucket "$bucket" 2>/dev/null; then
  aws s3api create-bucket --bucket "$bucket" --region "$region" \
    --create-bucket-configuration LocationConstraint="$region"
fi
aws s3api put-bucket-versioning --bucket "$bucket" --versioning-configuration Status=Enabled
aws s3api put-public-access-block --bucket "$bucket" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

# 2. GitHub's OIDC provider
provider="arn:aws:iam::$account:oidc-provider/token.actions.githubusercontent.com"
if ! aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$provider" >/dev/null 2>&1; then
  aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1
fi

# 3. the deploy role: only workflow runs of this repository in its "aws" environment (which needs the owner's
# approval) can take it on.
cat > /tmp/trust.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Federated": "$provider"},
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
        "token.actions.githubusercontent.com:sub": [
          "repo:$repo_with_ids:environment:aws",
          "repo:$repo:environment:aws"
        ]
      }
    }
  }]
}
EOF
if aws iam get-role --role-name egyptora-github-deploy >/dev/null 2>&1; then
  aws iam update-assume-role-policy --role-name egyptora-github-deploy --policy-document file:///tmp/trust.json
else
  aws iam create-role --role-name egyptora-github-deploy --assume-role-policy-document file:///tmp/trust.json
fi
aws iam attach-role-policy --role-name egyptora-github-deploy \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess

echo "state bucket: $bucket"
aws iam get-role --role-name egyptora-github-deploy --query Role.Arn --output text
