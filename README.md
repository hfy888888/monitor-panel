# 自建探针（分享版，不含任何节点/密钥）

![预览](preview.png)
![预览2](preview2.png)

## 一键安装
```bash
curl -sL https://raw.githubusercontent.com/hfy888888/monitor-panel/main/onekey.sh | bash
```
## 删除
```bash
curl -sL https://raw.githubusercontent.com/hfy888888/monitor-panel/main/uninstall.sh | bash
```

## 说明
- 面板机 Linux VPS，默认 8899，公网请套 HTTPS 反代。
- 每台被监控机：面板点“＋ 添加服务器”，复制命令 root 执行。
- 60 秒上报：CPU/内存/磁盘/流量/三网延迟/解锁/IP风险。
- 换UI：面板点 🎨 换UI；换背景：替换 /opt/monitor/bg.jpg。
- TOKEN/PASS 只放 systemd，别外传。
