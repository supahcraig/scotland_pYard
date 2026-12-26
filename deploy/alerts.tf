# Two cheap guardrails, both off unless alert_email is set: a monthly budget,
# and an alarm if the box starts pushing a lot of traffic out.

locals {
  alerts = var.alert_email != "" ? 1 : 0
}

resource "aws_sns_topic" "alerts" {
  count = local.alerts
  name  = "${var.name}-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  count     = local.alerts
  topic_arn = aws_sns_topic.alerts[0].arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_cloudwatch_metric_alarm" "network_out" {
  count               = local.alerts
  alarm_name          = "${var.name}-network-out"
  alarm_description   = "More than 5 GB left the game server in an hour."
  namespace           = "AWS/EC2"
  metric_name         = "NetworkOut"
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = 5 * 1024 * 1024 * 1024
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { InstanceId = aws_instance.game.id }
  alarm_actions       = [aws_sns_topic.alerts[0].arn]
}

resource "aws_budgets_budget" "monthly" {
  count        = local.alerts
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.alert_email]
  }
}
