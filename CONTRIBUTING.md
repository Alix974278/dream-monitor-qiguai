# 贡献指南

本项目规模较小，默认采用主干开发：`main` 始终保持可发布状态，功能与缺陷修复使用短生命周期分支，验证通过后尽快合回 `main`。

## 分支命名

- 新功能：`feat/<简短描述>`，例如 `feat/board-filter`
- 缺陷修复：`fix/<简短描述>`，例如 `fix/login-helper`
- 紧急修复：`hotfix/<版本>-<简短描述>`
- 发布准备：`release/<版本号>`

分支名使用小写字母和连字符，合入后删除分支。

## 提交信息

使用中文 Conventional Commits：

```text
<类型>(<范围>): <简要描述>

<正文：原因与方案>

<脚注：关联 Issue / BREAKING CHANGE>
```

- 类型保留英文：`feat`、`fix`、`docs`、`test`、`refactor`、`perf`、`chore`、`ci` 等
- 范围与描述使用中文，描述为动宾短语，不超过 50 个字符，末尾不加句号
- 一次提交只处理一件事；破坏性变更在脚注中标明 `BREAKING CHANGE:` 并给出迁移方法
- 关联需求或缺陷使用 `Closes #123` 或 `Refs #123`

示例：`fix(登录): 补齐 DES 辅助脚本并修复命令行登录`

## 提交前检查

```bash
cd dream-monitor
python -m pip install -r requirements.txt
python check_local.py
node tests/test_board_ui.cjs
node tests/test_board_updates.cjs
```

- 需要 Python 3.10+；`cli.py login` 与 DES 相关测试需要 Node.js
- 离线测试不访问外网、不登录真实账号、不发起真实报名
- 不要提交 `config.yaml`、`data/`、`__pycache__/` 等运行产物和本地凭据（已由 `.gitignore` 排除）
- 部分业务文件受哈希基线测试保护，修改前请先阅读 [源码地图](docs/SOURCE_MAP.md)

## Pull Request

- 使用仓库自带的 [PR 模板](.github/PULL_REQUEST_TEMPLATE.md) 填写变更说明、测试方法与影响范围
- 合并前确认 CI 的离线测试通过，并至少在本地运行一遍上述测试命令
- 部署相关改动请同时更新 [Linux 部署说明](dream-monitor/LINUX_DEPLOY.md)
