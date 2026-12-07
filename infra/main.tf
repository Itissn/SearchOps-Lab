terraform {
  required_version = ">= 1.10.0"
  backend "s3" { key = "state/searchops.tfstate" }
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
provider "aws" {
  region = var.region
  default_tags { tags = { Project = "searchops-lab", Purpose = "learning" } }
}
variable "region" { default = "ap-southeast-2" }
data "aws_ssm_parameter" "ami" { name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64" }
resource "aws_vpc" "lab" {
  cidr_block           = "10.47.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "searchops-lab" }
}
resource "aws_subnet" "lab" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = "10.47.1.0/24"
  map_public_ip_on_launch = true
}
resource "aws_internet_gateway" "lab" { vpc_id = aws_vpc.lab.id }
resource "aws_route_table" "lab" {
  vpc_id = aws_vpc.lab.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.lab.id
  }
}
resource "aws_route_table_association" "lab" {
  subnet_id      = aws_subnet.lab.id
  route_table_id = aws_route_table.lab.id
}
resource "aws_security_group" "lab" {
  name_prefix = "searchops-lab-"
  description = "No inbound ports; access via authenticated SSM only"
  vpc_id      = aws_vpc.lab.id
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_cloudwatch_log_group" "search" {
  name              = "/searchops-lab/search"
  retention_in_days = 3
}
resource "aws_instance" "search" {
  ami                                  = data.aws_ssm_parameter.ami.value
  instance_type                        = "t3.small"
  subnet_id                            = aws_subnet.lab.id
  vpc_security_group_ids               = [aws_security_group.lab.id]
  iam_instance_profile                 = "searchops-lab-instance"
  user_data                            = templatefile("${path.module}/user-data.sh", { region = var.region })
  user_data_replace_on_change          = true
  instance_initiated_shutdown_behavior = "stop"
  credit_specification { cpu_credits = "standard" }
  metadata_options {
    http_tokens   = "required"
    http_endpoint = "enabled"
  }
  root_block_device {
    volume_size           = 20
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }
  tags       = { Name = "searchops-learning" }
  depends_on = [aws_route_table_association.lab, aws_cloudwatch_log_group.search]
}
resource "aws_cloudwatch_metric_alarm" "cpu" {
  alarm_name          = "searchops-lab-high-cpu"
  namespace           = "AWS/EC2"
  metric_name         = "CPUUtilization"
  dimensions          = { InstanceId = aws_instance.search.id }
  comparison_operator = "GreaterThanThreshold"
  threshold           = 80
  evaluation_periods  = 2
  period              = 300
  statistic           = "Average"
  treat_missing_data  = "notBreaching"
}
output "instance_id" { value = aws_instance.search.id }
output "region" { value = var.region }
