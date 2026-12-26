variable "region" {
  description = "AWS region for the game server."
  type        = string
  default     = "us-east-2"
}

variable "profile" {
  description = "AWS CLI profile to use. Leave null to use AWS_PROFILE or the default credential chain."
  type        = string
  default     = null
}

variable "name" {
  description = "Name for the instance and everything around it."
  type        = string
  default     = "scotland-pyard"
}

variable "instance_type" {
  description = "A burstable type is plenty: the whole server idles at about 50 MB. t3.nano works too; t4g.* needs architecture = arm64."
  type        = string
  default     = "t3.micro"
}

variable "architecture" {
  description = "CPU architecture of the Amazon Linux 2023 image: x86_64 for t3.*, arm64 for t4g.*."
  type        = string
  default     = "x86_64"
  validation {
    condition     = contains(["x86_64", "arm64"], var.architecture)
    error_message = "architecture must be x86_64 or arm64."
  }
}

variable "game_port" {
  description = "Port the game listens on and the security group opens. 80 keeps the URL short."
  type        = number
  default     = 80
}

variable "allowed_cidrs" {
  description = "Who may reach the game port. Everyone by default; narrow it to one house's address when you can."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "repo_url" {
  description = "Public git repository the instance clones on first boot. No credentials are placed on the box."
  type        = string
  default     = "https://github.com/supahcraig/scotland_pYard.git"
}

variable "git_ref" {
  description = "Branch, tag or commit to run."
  type        = string
  default     = "main"
}

variable "alert_email" {
  description = "Where the budget and outbound-traffic alarms go. Empty disables both."
  type        = string
  default     = ""
}

variable "monthly_budget_usd" {
  description = "Monthly spend that triggers the budget email (at 80% actual and at 100% forecast)."
  type        = number
  default     = 15
}
