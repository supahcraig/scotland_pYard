output "public_ip" {
  description = "The fixed public address."
  value       = aws_eip.game.public_ip
}

output "url" {
  description = "Where the players go."
  value       = "http://${local.game_host}"
}

output "instance_id" {
  description = "For redeploy.sh, power.sh and `aws ssm start-session --target <id>`."
  value       = aws_instance.game.id
}

output "region" {
  value = var.region
}
