#!/bin/bash
# First boot of the game server. Rendered by Terraform's templatefile, so
# every dollar-brace here is a Terraform value; bash variables stay bare.
set -euxo pipefail
exec > >(tee -a /var/log/scotland_pyard-firstboot.log) 2>&1

# The elastic IP is attached a few seconds after launch. Wait until the
# address we hold is the one the players will be given, so nothing below
# is cut off mid-download when it switches.
TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 600")
for _ in $(seq 1 60); do
  IP=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4 || true)
  if [ "$IP" = "${public_ip}" ]; then break; fi
  sleep 2
done

dnf install -y git python3.11 python3.11-pip dnf-automatic

# Security updates apply themselves.
sed -i 's/^upgrade_type = .*/upgrade_type = security/; s/^apply_updates = .*/apply_updates = yes/' /etc/dnf/automatic.conf
systemctl enable --now dnf-automatic.timer

# An unprivileged user owns the code and the log.
id -u game >/dev/null 2>&1 || useradd --system --home-dir /opt/scotland_pyard --shell /sbin/nologin game
git clone "${repo_url}" /opt/scotland_pyard
cd /opt/scotland_pyard
git checkout "${git_ref}"
# Older code runs Werkzeug with debug on and refuses to start without a
# terminal, so systemd would restart it forever. Say so plainly instead.
if ! grep -q server_options app.py; then
  echo "ERROR: ${git_ref} predates the GAME_DEBUG switch; deploy a ref that includes it" >&2
  exit 1
fi
python3.11 -m venv venv
./venv/bin/pip install --no-cache-dir -r requirements.txt
mkdir -p /var/log/scotland_pyard
chown -R game:game /opt/scotland_pyard /var/log/scotland_pyard

cat > /etc/scotland_pyard.env <<ENV
PORT=${game_port}
GAME_HOST=${game_host}
GAME_LOG=/var/log/scotland_pyard/server.log
ENV

# Restart=always also brings the game back fresh if it ever dies. Debug stays
# off (no GAME_DEBUG), so the Werkzeug debugger is never reachable.
cat > /etc/systemd/system/scotland_pyard.service <<UNIT
[Unit]
Description=Scotland Yard game server
After=network-online.target
Wants=network-online.target

[Service]
User=game
Group=game
WorkingDirectory=/opt/scotland_pyard
EnvironmentFile=/etc/scotland_pyard.env
ExecStart=/opt/scotland_pyard/venv/bin/python app.py
Restart=always
RestartSec=2
AmbientCapabilities=CAP_NET_BIND_SERVICE
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now scotland_pyard
