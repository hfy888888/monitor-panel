#!/bin/bash
set -e
# 用法: bash install-panel.sh 你的域名
DOMAIN="$1"
[ -z "$DOMAIN" ] && { echo "用法: bash install-panel.sh 你的域名"; exit 1; }
mkdir -p /opt/monitor
cp panel.py agent.py /opt/monitor/
sed -i "s/你的域名/$DOMAIN/g" /opt/monitor/panel.py /opt/monitor/agent.py
TOKEN=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')
read -rsp "设面板登录密码: " PASS; echo
cat > /etc/systemd/system/monitor-panel.service <<EOF
[Unit]
Description=Monitor Panel
After=network.target
[Service]
Environment=TOKEN=$TOKEN
Environment=PASS=$PASS
Environment=USER=admin
ExecStart=/usr/bin/python3 /opt/monitor/panel.py
Restart=always
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now monitor-panel
echo "面板已装: http://$DOMAIN:8899  用户名 admin"
echo "TOKEN 已写入 systemd，别外传。公网请套 HTTPS 反代到 8899。"
