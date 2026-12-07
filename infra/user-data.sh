#!/bin/bash
set -euxo pipefail
# Stop after two hours on every boot. Stopped EBS storage still needs cleanup.
cat >/etc/systemd/system/searchops-stop.service <<'UNIT'
[Unit]
Description=Stop the learning instance
[Service]
Type=oneshot
ExecStart=/sbin/shutdown -h now
UNIT
cat >/etc/systemd/system/searchops-stop.timer <<'UNIT'
[Unit]
Description=Two-hour learning session limit
[Timer]
OnBootSec=2h
Unit=searchops-stop.service
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now searchops-stop.timer
dnf install -y docker python3
systemctl enable --now docker amazon-ssm-agent
echo 'vm.max_map_count=262144' >/etc/sysctl.d/99-searchops.conf
sysctl --system
mkdir -p /opt/searchops /var/lib/searchops-data
chown 1000:1000 /var/lib/searchops-data
docker run -d --name searchops-engine --restart unless-stopped \
  --memory=1536m -p 127.0.0.1:9200:9200 \
  -v /var/lib/searchops-data:/usr/share/opensearch/data \
  -e discovery.type=single-node -e DISABLE_SECURITY_PLUGIN=true \
  -e DISABLE_INSTALL_DEMO_CONFIG=true -e 'OPENSEARCH_JAVA_OPTS=-Xms512m -Xmx512m' \
  --log-driver=awslogs --log-opt awslogs-region=${region} \
  --log-opt awslogs-group=/searchops-lab/search --log-opt awslogs-stream=engine \
  opensearchproject/opensearch:3.3.2
# HTTP API is bound only to loopback. View it through an authenticated SSM tunnel.
cat >/etc/systemd/system/searchops-ui.service <<'UNIT'
[Unit]
Description=SearchOps teaching UI
After=docker.service
[Service]
User=ec2-user
WorkingDirectory=/opt/searchops/current
ExecStart=/usr/bin/python3 -m app.server
Restart=on-failure
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
