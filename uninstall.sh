#!/bin/bash
set -e
systemctl disable --now monitor-panel monitor-agent 2>/dev/null || true
rm -f /etc/systemd/system/monitor-panel.service /etc/systemd/system/monitor-agent.service
systemctl daemon-reload
rm -rf /opt/monitor
echo "探针已删除"
