terraform {
  backend "local" {}
  required_version = ">= 1.10.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
provider "aws" {
  region = var.region
  default_tags { tags = { Project = "searchops-lab", Purpose = "learning" } }
}
variable "region" { default = "ap-southeast-2" }
# Exact subject from GitHub's OIDC settings; includes immutable owner/repository IDs.
variable "github_oidc_subject" {
  default = "repo:Itissn@147510864/SearchOps-Lab@1486943498:ref:refs/heads/main"
}
data "aws_caller_identity" "me" {}
locals { prefix = "searchops-lab-${data.aws_caller_identity.me.account_id}" }

resource "aws_s3_bucket" "lab" {
  bucket        = local.prefix
  force_destroy = true # This dedicated lab bucket contains only generated experiments/state.
}
resource "aws_s3_bucket_public_access_block" "lab" {
  bucket                  = aws_s3_bucket.lab.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "lab" {
  bucket = aws_s3_bucket.lab.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "lab" {
  bucket = aws_s3_bucket.lab.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_lifecycle_configuration" "lab" {
  bucket = aws_s3_bucket.lab.id
  rule {
    id     = "expire-old-demo-artifacts"
    status = "Enabled"
    filter { prefix = "artifacts/" }
    expiration { days = 7 }
    noncurrent_version_expiration { noncurrent_days = 7 }
    abort_incomplete_multipart_upload { days_after_initiation = 1 }
  }
}
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}
resource "aws_iam_role" "instance" {
  name = "searchops-lab-instance"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole"
  }] })
}
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.instance.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}
resource "aws_iam_role_policy" "instance_artifacts" {
  role = aws_iam_role.instance.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${aws_s3_bucket.lab.arn}/artifacts/*"] },
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = ["arn:aws:logs:${var.region}:${data.aws_caller_identity.me.account_id}:log-group:/searchops-lab/*:*"] }
  ] })
}
resource "aws_iam_instance_profile" "instance" {
  name = "searchops-lab-instance"
  role = aws_iam_role.instance.name
}
resource "aws_iam_role" "github" {
  name = "searchops-lab-github"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity",
    Principal = { Federated = aws_iam_openid_connect_provider.github.arn },
    Condition = { StringEquals = {
      "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com",
      "token.actions.githubusercontent.com:sub" = var.github_oidc_subject
    } }
  }] })
}
resource "aws_iam_role_policy" "github" {
  role = aws_iam_role.github.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["s3:ListBucket", "s3:GetBucketLocation"], Resource = [aws_s3_bucket.lab.arn] },
    { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], Resource = ["${aws_s3_bucket.lab.arn}/artifacts/*", "${aws_s3_bucket.lab.arn}/state/*"] },
    { Effect = "Allow", Action = ["ec2:Describe*", "ssm:DescribeInstanceInformation", "ssm:GetCommandInvocation", "cloudwatch:DescribeAlarms", "cloudwatch:ListTagsForResource", "logs:DescribeLogGroups", "logs:ListTagsForResource"], Resource = ["*"] },
    { Effect = "Allow", Action = ["ssm:GetParameter"], Resource = ["arn:aws:ssm:${var.region}::parameter/aws/service/ami-amazon-linux-latest/*"] },
    { Effect = "Allow", Action = ["ssm:SendCommand"], Resource = ["arn:aws:ssm:${var.region}::document/AWS-RunShellScript"] },
    { Effect = "Allow", Action = ["ssm:SendCommand"], Resource = ["arn:aws:ec2:${var.region}:${data.aws_caller_identity.me.account_id}:instance/*"], Condition = { StringEquals = { "ssm:resourceTag/Project" = "searchops-lab" } } }
  ] })
}
output "bucket" { value = aws_s3_bucket.lab.id }
output "github_role_arn" { value = aws_iam_role.github.arn }
output "instance_profile" { value = aws_iam_instance_profile.instance.name }
