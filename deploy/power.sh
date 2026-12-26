#!/bin/bash
# Stop the instance between game nights (a stopped instance costs only its
# address, about $3.60 a month) and start it again. Usage: ./power.sh stop|start|status
set -euo pipefail
cd "$(dirname "$0")"
ID=$(terraform output -raw instance_id)
REGION=$(terraform output -raw region 2>/dev/null || echo us-east-2)
case "${1:-status}" in
  stop)  aws ec2 stop-instances  --region "$REGION" --instance-ids "$ID" --query 'StoppingInstances[0].CurrentState.Name' --output text ;;
  start) aws ec2 start-instances --region "$REGION" --instance-ids "$ID" --query 'StartingInstances[0].CurrentState.Name' --output text
         echo "back at $(terraform output -raw url) in about a minute" ;;
  status) aws ec2 describe-instances --region "$REGION" --instance-ids "$ID" --query 'Reservations[0].Instances[0].State.Name' --output text ;;
  *) echo "usage: $0 stop|start|status" >&2; exit 2 ;;
esac
