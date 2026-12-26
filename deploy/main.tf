# One small instance in the default VPC, a fixed public address, a security
# group that opens the game port and nothing else, and an instance role that
# can do nothing but talk to Systems Manager (no SSH key, no SSH port).

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

# The current Amazon Linux 2023 image, by its public SSM parameter.
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-${var.architecture}"
}

resource "aws_security_group" "game" {
  name        = var.name
  description = "The game port, open to allowed_cidrs. Nothing else in."
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "the game"
    from_port   = var.game_port
    to_port     = var.game_port
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidrs
  }

  egress {
    description = "package repos, GitHub, SSM"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

data "aws_iam_policy_document" "assume_ec2" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "game" {
  name               = var.name
  assume_role_policy = data.aws_iam_policy_document.assume_ec2.json
}

# Shell access through `aws ssm start-session`, and nothing that could create
# AWS resources: a compromised box cannot spend on your behalf.
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.game.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "game" {
  name = var.name
  role = aws_iam_role.game.name
}

# The address exists before the instance so first boot can be told its own
# public name; the association below lands a few seconds after launch.
resource "aws_eip" "game" {
  domain = "vpc"
  tags   = { Name = var.name }
}

locals {
  game_host = var.game_port == 80 ? aws_eip.game.public_ip : "${aws_eip.game.public_ip}:${var.game_port}"
}

resource "aws_instance" "game" {
  ami                    = data.aws_ssm_parameter.al2023.value
  instance_type          = var.instance_type
  subnet_id              = sort(data.aws_subnets.default.ids)[0]
  vpc_security_group_ids = [aws_security_group.game.id]
  iam_instance_profile   = aws_iam_instance_profile.game.name

  user_data = templatefile("${path.module}/user_data.sh", {
    repo_url  = var.repo_url
    git_ref   = var.git_ref
    game_port = var.game_port
    game_host = local.game_host
    public_ip = aws_eip.game.public_ip
  })
  user_data_replace_on_change = true # a new git_ref means a fresh box

  # No surcharge for a runaway process: standard credits, not unlimited.
  credit_specification {
    cpu_credits = "standard"
  }

  # Only IMDSv2, so a request-forgery bug could not read the role credentials.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = 8
    encrypted   = true
  }

  # Amazon publishes a new image every few weeks. A routine apply (say, to
  # narrow allowed_cidrs mid-evening) must not rebuild the box under a
  # running game: a fresh image arrives only through -replace.
  lifecycle {
    ignore_changes = [ami]
  }

  tags = { Name = var.name }
}

resource "aws_eip_association" "game" {
  instance_id   = aws_instance.game.id
  allocation_id = aws_eip.game.id
}
