# Linux 部署说明（阿里云 ECS · IP + 端口直接访问）

本次部署目标：把 Windows 本地版「到梦空间活动看板」迁移到阿里云 Linux 服务器，保持原有功能不变，以 systemd 服务常驻运行，并让应用直接监听公网端口，通过 **IP + 端口** 访问（不绑定域名、不用 nginx 反代、不依赖 DNS/证书）。

> 下文用 `<SERVER_IP>`、`<SSH_PORT>`、`<HOSTNAME>` 作为占位符，实际值见本地运维备忘，不写入公开仓库。

## 当前部署位置

| 项目 | 值 |
|---|---|
| 访问入口 | **http://\<SERVER_IP>:8770/** |
| 主机 | `<SERVER_IP>`（Alibaba Cloud Linux 3，hostname `<HOSTNAME>`） |
| SSH | `ssh -p <SSH_PORT> root@<SERVER_IP>` |
| 程序目录 | `/opt/dream-monitor` |
| 运行用户 | `dreammonitor`（系统用户，无登录 shell；仅拥有 `data/` 与 `config.yaml`） |
| 运行时 | `/usr/bin/python3.11`（3.11.13，PyYAML 6.0，requests 2.34.2） |
| Node（CLI 登录用） | `/usr/bin/node` |
| 应用监听 | `0.0.0.0:8770`（`run_local.py --no-open --host 0.0.0.0 --port 8770`） |
| 主机防火墙 | ufw：`8770/tcp` 放行（可选 `UFW_ALLOW_FROM=<CIDR>` 限制来源） |
| systemd 单元 | `/etc/systemd/system/dream-monitor.service` |
| 数据目录 | `/opt/dream-monitor/data`（`users.db`、`secret.key`、`identity.json`、`users/`） |

### 入口说明

- 浏览器直接打开 `http://<SERVER_IP>:8770/` 即登录页，用自己的到梦空间账号登录（首次自动注册）。
- 应用进程本身监听 `0.0.0.0:8770`，公网请求不经过 nginx（响应头 `Server: DMDesk/2.2.2-local.2.3 Python/3.11.13`，可确认是应用直出）。
- 之前用过的 nginx 入口（`dm.mingyu1.top`、`metingapi.mingyu1.top/dmkj/`、IP 80 端口的 `dream-monitor-ip.conf`）均已移除；宝塔原来的 IP 停止页占位 vhost `html_<SERVER_IP>.conf` 已从备份恢复，`http://<SERVER_IP>/` 回到部署前的状态。
- 阿里云安全组实测已放行 TCP 8770（公网 `tcp 8770 OPEN`，curl 返回 200）。若之后安全组策略收紧，需要在阿里云控制台为 8770 添加入方向放行规则。

### 管理员页

应用的用户管理页只接受 `Host: 127.0.0.1/localhost` 的本机请求，经公网 `IP:8770` 访问 `/admin.html` 与 `/api/admin/*` 会返回 403。需要管理用户时用 SSH 隧道（本地端口被 Windows 保留时换一个高位端口）：

```bash
ssh -p <SSH_PORT> -N -L 8770:127.0.0.1:8770 root@<SERVER_IP>
# 本地浏览器打开 http://127.0.0.1:8770/admin.html
# 若本地 8770 被占：-L 127.0.0.1:28770:127.0.0.1:8770 -> http://127.0.0.1:28770/admin.html
```

管理员页必须在独立的 Chrome/Edge 标签页中打开；聊天侧栏或沙盒 iframe 会带 `Sec-Fetch-Site: cross-site`，被应用同源校验拒绝（报错「仅接受本机同源页面的管理请求」）。

## 迁移改动

没有修改上游任何已有 Python/JS/HTML 业务文件（v2.3/v2.4 的 39 项哈希保护测试保持通过）。新增与文档整理如下：

| 文件 | 作用 |
|---|---|
| `des_helper.js` | 补齐上游缺失的 DES 辅助脚本：`dmclient.des_encrypt()` 原先调用它但仓库未提交该文件，导致 `cli.py login` 在任意平台都失败。纯 Node.js 实现单块 DES-ECB 零填充，输出 16 位大写 hex，与 `dm_des.des_block()` 逐字节一致；超过 8 字节且未传 `trunc=1` 时明确报错 |
| `tests/test_linux_migration.py` | 回归测试：Node 可用性、短密码零填充、长密码截断、超长未截断报错、UTF-8 按字节截断、输出格式 |
| `deploy/dream-monitor.service` | systemd 单元：`--host 0.0.0.0 --port 8770`，`ProtectSystem=strict`、`ProtectHome=true`、`NoNewPrivileges=true`，仅可写 `data/` 与 `config.yaml` |
| `deploy/install-app.sh` | 幂等安装/升级脚本：建用户、初始化 `config.yaml`、固定主机名 hosts、放行 ufw 8770（`LC_ALL=C` 检测，支持 `UFW_ALLOW_FROM` 白名单）、装单元并启动、健康检查 |
| `requirements.txt` | `PyYAML>=6.0`、`requests>=2.25` |
| `README.md`（仓库根 + `dream-monitor/`） | 补充 Linux 服务器运行说明，修正浏览器访问地址为 `IP:8770` |
| `.gitignore`（仓库根） | 排除 `config.yaml`、`data/`、`__pycache__/`、`.venv/` 等运行产物与本地凭据 |
| `docs/SOURCE_MAP.md`（仓库根） | 源码地图：入口、模块职责、数据流、测试与目录约束 |

权限边界：代码与部署脚本归 `root:root`，`install-app.sh` 以 root 身份运行时不会执行服务用户可写的文件；只有 `data/` 与 `config.yaml` 归 `dreammonitor` 所有并可写。

服务器侧改动（可回滚）：

1. `dnf install python3.11 python3.11-pip python3.11-pyyaml`，并用清华源安装 `requests`（系统默认 `python3` 是 3.6，跑不了本项目的语法；宝塔内置 Python 3.13 目录权限 700，无法被服务用户使用，因此改用独立 Python 3.11）。
2. 新建系统用户 `dreammonitor`，`data/` 与 `config.yaml` 归其所有。
3. 安装并启用 `dream-monitor.service`，开机自启，监听 `0.0.0.0:8770`。
4. `ufw allow 8770/tcp comment "dream-monitor"`。
5. nginx 清理：删除之前新增的 `dream-monitor*.conf` 入口；从备份恢复宝塔原 `html_<SERVER_IP>.conf`。
6. `/etc/hosts` 增加三行（备份在 `/etc/hosts.bak-dream-monitor`，但该备份早于第 3 行）：
   - `127.0.0.1 <HOSTNAME>`：**必须**。应用绑定 `0.0.0.0` 时 `http.server` 会调用 `socket.getfqdn('0.0.0.0')`，Python 转而解析本机主机名；该 ECS 的 DNS 解析主机名会卡 20 秒以上，启动日志完全空白、端口也不监听。写入 hosts 后 `getfqdn` 0.01 秒返回。
   - `106.55.184.199 ntp.tencent.com ntp1.tencent.com`
   - `223.4.249.80 ntp1.aliyun.com`

   后两行原因：该 ECS 访问腾讯云 NTP 域名的 DNS 需 8–13 秒、`ntp1.aliyun.com` 解析到超时 IP，而项目 NTP 客户端总超时 1.25 秒，会导致多提供商交叉校时一直降级。固定解析后实测阿里云 + 腾讯云交叉校时 `ready`。

## 复现部署步骤

```bash
# 1) 上传代码到 /opt/dream-monitor（在仓库根目录打包 dream-monitor/ 内容）
tar -czf dream-monitor-deploy.tar.gz -C dream-monitor --exclude __pycache__ --exclude .git --exclude data .
scp -P <SSH_PORT> dream-monitor-deploy.tar.gz root@<SERVER_IP>:/tmp/
ssh -p <SSH_PORT> root@<SERVER_IP> 'mkdir -p /opt/dream-monitor && tar -xzf /tmp/dream-monitor-deploy.tar.gz -C /opt/dream-monitor'

# 2) 安装/启动 systemd 服务（幂等，升级时不会覆盖已有 config.yaml 与 data/）
ssh -p <SSH_PORT> root@<SERVER_IP> 'bash /opt/dream-monitor/deploy/install-app.sh'

# 2b) 可选：只允许指定来源访问 8770（默认对 Anywhere 放行）
ssh -p <SSH_PORT> root@<SERVER_IP> 'UFW_ALLOW_FROM=203.0.113.0/24 bash /opt/dream-monitor/deploy/install-app.sh'

# 3) 可选：固定 NTP 解析（见上）
ssh -p <SSH_PORT> root@<SERVER_IP> 'printf "\n106.55.184.199 ntp.tencent.com ntp1.tencent.com\n223.4.249.80 ntp1.aliyun.com\n" >> /etc/hosts'
```

首次部署前需安装 Python 3.11 及依赖：

```bash
dnf -y install python3.11 python3.11-pip python3.11-pyyaml
/usr/bin/python3.11 -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple requests
```

## 验证记录（2026-12-16 实测）

### 1. 离线测试

```text
check_local.py         -> Ran 150 tests ... OK
test_board_ui.cjs      -> Board UI: 14 offline assertions passed
test_board_updates.cjs -> tests 10 / pass 10 / fail 0
```

> Windows 上首次运行时 39 项哈希测试失败，原因是 Git `core.autocrlf=true` 把 LF 转成 CRLF；改为 LF 工作树后 146 项全部通过，服务器 Linux 检出（LF）下新增 4 项共 150 项全部通过。

### 2. 直接 IP + 端口入口（公网实测）

```text
tcp <SERVER_IP>:8770            -> OPEN
GET  http://<SERVER_IP>:8770/   -> 200（登录页，Server: DMDesk/2.2.2-local.2.3 Python/3.11.13）
GET  /login.html                  -> 200
GET  /app.css                     -> 200
GET  /login.js                    -> 200
GET  /api/me                      -> 401（未登录）
GET  /api/admin/users             -> 403（公网禁止本机管理员接口）
POST /api/login {}                -> {"ok": false, "error": "请填写账号和密码"}
POST /api/login 不存在的测试账号   -> {"ok": false, "error": "登录失败：[11002] 参数错误"}（请求已到达平台）
```

带会话验证（临时账号已彻底删除，`users_remaining=0`，服务重启清理了内存 Hub）：`/api/me` 返回会话用户；`/api/auto` 返回 `clock.ready=true, source=ntp`（阿里云 + 腾讯云）；带会话 `GET /` 返回看板 HTML 200；`/api/admin/users` 403；`POST /api/logout` 200 并清 Cookie。

### 3. 端口与防火墙

```text
ss -tlnp | grep 8770 -> LISTEN 0 5 0.0.0.0:8770 users:(("python3.11",...))
ufw status | grep 8770 -> 8770/tcp ALLOW Anywhere # dream-monitor
```

## 运维

```bash
# 状态 / 日志
systemctl status dream-monitor
journalctl -u dream-monitor -f

# 重启 / 停止
systemctl restart dream-monitor
systemctl stop dream-monitor

# 升级代码（保留 config.yaml 与 data/）
# 重新打包上传并解压到 /opt/dream-monitor（tar 不包含 config.yaml 与 data/，不会被覆盖）
bash /opt/dream-monitor/deploy/install-app.sh    # 内部会重启服务并做健康检查

# 备份用户数据
tar -czf /root/dream-monitor-data-$(date +%F).tgz -C /opt/dream-monitor data config.yaml

# 状态接口（浏览器登录后）: GET http://<SERVER_IP>:8770/api/state
# 定时任务与时钟状态:       GET http://<SERVER_IP>:8770/api/auto
```

定时报名使用进程内的单调时钟 + NTP 交叉校验（阿里云 + 腾讯云）。服务器时区为 `Asia/Shanghai`，NTP 系统同步处于 active 状态；应用自身不会修改系统时间。

## 回滚

```bash
# 1) 停用并删除服务与防火墙规则
systemctl disable --now dream-monitor
rm -f /etc/systemd/system/dream-monitor.service
systemctl daemon-reload
ufw delete allow 8770/tcp

# 2) 按需恢复 /etc/hosts（备份早于主机名固定行，恢复后主机名行也一并消失）
# cp /etc/hosts.bak-dream-monitor /etc/hosts

# 3) 按需删除程序与用户（data/ 里是用户数据，删除前先备份！）
# userdel dreammonitor; rm -rf /opt/dream-monitor
```

## 已知限制与未验证项

- **真实报名流程未验证**：没有可用的到梦空间账号，未执行真实登录、抓取活动、报名或取消报名（只验证到"请求已到达平台并被参数校验拒绝"这一层）。首次登录后请在页面核对活动列表、积分、定时报名状态。
- **仅 HTTP**：IP + 端口直接访问没有 TLS，登录凭据在网络中是明文；建议用 `UFW_ALLOW_FROM` 或云安全组把 8770 限制到可信来源，或后续加 HTTPS 反向代理。
- **管理员页仅限本机**：公网 `IP:8770/admin.html` 会 403，需 SSH 隧道访问 `127.0.0.1:8770`（见上）。
- **Windows 控制台响铃**：`notify.py` 的 `console.beep` 仅在 `sys.platform == "win32"` 时响铃；Linux 服务器无桌面控制台，其他通知渠道（Server 酱、Bark、钉钉、企业微信、Telegram、邮件、Webhook）与控制台打印不受影响。
- **`tools/sync_token.py` 上游未提交**：只影响单用户 CLI 在「账号密码登录失败后从手机内存捞 token」的回退路径；网页多用户模式使用账号密码直登（`login_account`），不依赖该脚本。
- **首次 DNS 解析偶发慢**：该 ECS 对 `5idream.net` 等域名偶发 8–13 秒解析超时（实测第二次即恢复），不影响已建立会话，但首次打开可能略慢。
- **安全组**：当前实测 8770 公网可达；如果阿里云安全组规则后续被改回默认拒绝，需要在控制台放行 TCP 8770。
