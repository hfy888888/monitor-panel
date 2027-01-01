# 自建探针（分享版，不含任何节点/密钥）

## 1. 面板机（选一台长期机）
```bash
mkdir -p /opt/monitor && cp panel.py agent.py /opt/monitor/
# 编辑 /opt/monitor/panel.py 顶部：EXPIRY/QUOTA_GB/RESET_DAY 按你的机器填；把“你的域名”换成你的域名
cat > /etc/systemd/system/monitor-panel.service <<EOF
[Unit]
Description=Monitor Panel
After=network.target
[Service]
Environment=TOKEN=自己设一个长随机串
Environment=PASS=面板登录密码
Environment=USER=admin
ExecStart=/usr/bin/python3 /opt/monitor/panel.py
Restart=always
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload && systemctl enable --now monitor-panel
```
面板默认监听 8899（HTTP）。公网用请在前面套 HTTPS 反代（Caddy/Nginx/Cloudflare Tunnel），或只内网/Tailscale 访问。

## 2. 每台被监控机
面板里点“＋ 添加服务器”，复制安装命令，在新机 root 执行（把机器名换成你的名字）。
或手动：把 agent.py 放到 /opt/monitor/，建 monitor-agent.service，Environment 里填 NAME/TOKEN/PANEL=https://你的域名/report。

## 说明
- 60 秒上报一次：CPU/内存/磁盘/流量/三网延迟/解锁徽章/IP 风险。
- 流量：卡片按账单周期，排行/总览按自然月。
- TOKEN/PASS 只放 systemd 环境变量，别发给别人。

![预览](preview.png)

## 一键安装
```bash
curl -sL https://raw.githubusercontent.com/hfy888888/monitor-panel/main/onekey.sh | bash
```
## 删除
```bash
curl -sL https://raw.githubusercontent.com/hfy888888/monitor-panel/main/uninstall.sh | bash
```

![预览2](preview2.png)
