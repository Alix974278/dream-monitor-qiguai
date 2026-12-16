# 到梦空间定时抢课助手

**提前选好想抢的课程或校园活动，设置「定时报名」，报名一开放，脚本就会用你的账号自动提交报名。** 程序可在 Windows 本机运行，也可部署到 Linux 服务器（见下方说明），设好任务后可以关闭看板网页，保持主程序运行、设备开机联网即可。

**[下载 v2.5.1 Windows 完整包](https://github.com/Alix974278/dream-monitor-qiguai/releases/download/v2.5.1/dream-monitor-v2.5.1-windows-x64.zip)** · [在线浏览源码](dream-monitor/) · [版本下载与更新记录](https://github.com/Alix974278/dream-monitor-qiguai/releases)

## 怎么定时抢课

1. **选课。** 登录后打开「我能报名」，最近要开抢的活动排在前面。卡片上的「报名开始」就是开抢时间，按北京时间显示。
2. **设定时。** 点开尚未开放、已公布报名开始时间的活动，点击「定时报名」并确认。已经开放报名的活动可以直接点「立即报名」。
3. **查结果。** 到点后，本机后台自动发起报名。打开「定时报名」查看任务状态，到「我的活动」核对报名记录。

## 挑课时可以看什么

- **资格和名额。** 「我能报名」会筛出当前账号已确认符合条件的活动，同时排除已报名、满员或已截止的场次。卡片显示剩余名额和开抢倒计时，平台暂未返回资格的活动可在「资格待确认」中查看。
- **列表更新。** 浏览时，后台发现变化会提示「有新数据」。点击后再更新列表，并尽量保留正在看的位置。

## 在 Windows 上使用

1. 下载上方的 **Windows 完整包** 并解压。包内已包含运行环境。
2. 双击 `dream-monitor/01-启动原版优化助手.cmd`，在打开的本地看板登录自己的账号。
3. 升级已有版本时，先关闭旧程序，把新版程序文件覆盖到原目录，保留自己的 `data` 文件夹和 `config.yaml`。

## 在 Linux 服务器上运行

源码在 `dream-monitor/`；要在服务器上长期运行，可以使用 `deploy/` 下的 systemd 单元和安装脚本。应用直接监听 `8770` 端口，通过 `http://<服务器IP>:8770/` 访问，不依赖 nginx 或域名。完整步骤（Python 3.10+、防火墙、主机名与 NTP 注意事项、管理员页 SSH 隧道）见 [Linux 部署说明](dream-monitor/LINUX_DEPLOY.md)。

## 从哪里看代码

[源码地图](docs/SOURCE_MAP.md)按入口、模块、测试和部署脚本整理了目录结构。[网页界面](dream-monitor/ui/)包含列表、筛选按钮和更新提醒。[报名资格判断](dream-monitor/board_rules.py)处理个人资格与时间，[本地服务](dream-monitor/gui_server.py)连接浏览器和后台。[定时任务](dream-monitor/autosign.py)、[校时与提交](dream-monitor/precision/)及[离线测试](dream-monitor/tests/)也可直接浏览。

## 来源与致谢

感谢 **LinXiaoAn（林小安）** 开源原项目 `dream-monitor`，也感谢上游贡献者。**奇怪同学**负责本衍生版的需求和维护，项目沿用了 Opus 修复版，后续改版与测试有 ChatGPT 和 Codex 辅助。[完整贡献说明](CREDITS.md) · [MIT 许可证](LICENSE)
