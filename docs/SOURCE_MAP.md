# 源码地图

面向维护者的目录索引。业务源码全部在 `dream-monitor/`，服务器部署相关文件在 `dream-monitor/deploy/`，部署与运维步骤见 [`dream-monitor/LINUX_DEPLOY.md`](../dream-monitor/LINUX_DEPLOY.md)。

## 目录结构

```text
.
├── README.md                     项目入口说明
├── CREDITS.md / LICENSE          来源与许可证
├── docs/SOURCE_MAP.md            本文件
└── dream-monitor/                应用源码（v2.5.1）
    ├── run_local.py              本地/服务器启动入口（生成 config.yaml 后调用 gui_server.main）
    ├── gui_server.py             HTTP 服务：路由、会话、用户 Hub、定时任务接口
    ├── autosign.py               精确定时调度器（独立线程等待、有限重试、状态落库）
    ├── monitor.py                活动抓取、详情补全、状态 diff、事件通知
    ├── dmclient.py               到梦空间客户端：协议封装、限速、登录、报名接口
    ├── dmcrypto.py / dm_des.py   请求加密与签名、密码 DES
    ├── des_helper.js             dmclient CLI 登录调用的 Node DES 辅助脚本
    ├── users.py                  多用户存储：账号、加密密码、会话、定时计划（users.db）
    ├── store.py / detail_cache.py  活动 SQLite 持久化与跨用户详情缓存
    ├── rules.py / board_rules.py   字段归一化、筛选规则、报名资格判断
    ├── notify.py                 多渠道通知（Server 酱/Bark/钉钉/企业微信/Telegram/邮件/Webhook/控制台）
    ├── cli.py / share.py / watch.py  命令行入口、分享页查询、名额监控
    ├── precision/                校时与提交核心
    │   ├── clock.py              Clock / FrozenClock（UTC 与单调时钟映射）
    │   ├── time_sync.py          多提供商 NTP 采样与交叉校验
    │   ├── authority.py          TimeAuthority（后台校时与任务冻结）
    │   └── signup.py             报名提交流程的精确计时上下文
    ├── ui/                       无框架单页：index/login/admin + app/board/login/admin JS + CSS
    ├── tests/                    离线测试（Python unittest + Node 断言脚本）
    ├── deploy/                   Linux 部署：dream-monitor.service、install-app.sh
    ├── config.example.yaml       配置模板（首次启动复制为 config.yaml）
    ├── requirements.txt          Python 依赖（PyYAML、requests）
    ├── LINUX_DEPLOY.md           Linux 部署/验证/运维/回滚文档
    ├── VERSION / CHANGELOG.md    版本与变更记录
    └── V24_* / V25_* / VALIDATION*.md  基线 JSON 被测试引用；其余为历史验证记录，保留作溯源
```

## 入口与数据流

- **网页看板**：`run_local.py` → `gui_server.main()` → `ThreadingHTTPServer`（默认 `0.0.0.0:8770`）→ `Hub` → `Monitor` / `DreamClient` / `autosign.Scheduler`；页面在 `ui/`。
- **定时报名**：`users.auto_*` 表 → `Scheduler.tick()` 发现任务 → 提前准备 → 按 `precision.clock` 的单调截止时间提交 → 核验结果并落库。
- **登录**：网页 `POST /api/login` → `cli_api.login_account()` → `dm_des.encrypt_password()` → `/v2/login/phone`，token 写入 `users.db`；密码用 `data/secret.key` AES-256-CBC 加密保存。
- **命令行**：`cli.py {init,login,probe,once,run,test-notify,events}`；`login` 走 `DreamClient.login_phone()` → `des_helper.js`（需 Node.js）。
- **运行时数据**：`data/users.db`、`data/secret.key`、`data/identity.json`、`data/users/<uid>.db`、`config.yaml`（均由 `.gitignore` 排除，不要提交）。

## 测试

- 离线测试全量入口：`python check_local.py`（带外网访问拦截，不登录真实账号、不发起真实报名）。
- 前端断言：`node tests/test_board_ui.cjs`、`node tests/test_board_updates.cjs`。
- 新增的 Linux 迁移测试：`tests/test_linux_migration.py`（`des_helper.js` 与纯 Python DES 对齐）。

## 约束

- `tests/test_v25_preservation.py`、`tests/test_original_compat.py` 用 SHA-256 校验了一批业务文件与上一版本字节一致；修改这些业务文件前先确认是否需要同步更新基线。
- 上游发布包 `dream-monitor-v2.5.1-source.zip` 留在仓库根目录作为来源存档。
