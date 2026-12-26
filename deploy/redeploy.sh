#!/bin/bash
# Put the branch tip on the running instance and restart the game, over
# Systems Manager (no SSH). Usage: ./redeploy.sh [git_ref]
# Without a ref the instance stays on the ref it was built with.
# Needs: an SSO login (aws sso login) and a terraform state in this folder.
set -euo pipefail
cd "$(dirname "$0")"
ID=$(terraform output -raw instance_id)
REGION=$(terraform output -raw region 2>/dev/null || echo us-east-2)
REF=${1:-}

read -r -d '' SCRIPT <<EOS || true
set -e
cd /opt/scotland_pyard
sudo -u game git fetch --all --tags --prune
if [ -n "$REF" ]; then sudo -u game git checkout "$REF"; fi
sudo -u game git pull --ff-only || true
sudo -u game ./venv/bin/pip install -q -r requirements.txt
systemctl restart scotland_pyard
sleep 2
systemctl is-active scotland_pyard
sudo -u game git log --oneline -1
EOS

CMD_ID=$(aws ssm send-command --region "$REGION" --instance-ids "$ID" \
  --document-name AWS-RunShellScript \
  --parameters "$(jq -cn --arg s "$SCRIPT" '{commands: [$s]}')" \
  --query 'Command.CommandId' --output text)
aws ssm wait command-executed --region "$REGION" --command-id "$CMD_ID" --instance-id "$ID" || true
aws ssm get-command-invocation --region "$REGION" --command-id "$CMD_ID" --instance-id "$ID" \
  --query '{status: Status, out: StandardOutputContent, err: StandardErrorContent}' --output json
