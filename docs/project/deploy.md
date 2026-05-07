# 测试环境部署

本文档记录如何将本地代码同步到测试服务器（Hermes）。服务器连接信息见 `test_env.md`。

## 同步流程

本地提交并推送到 GitHub 后，SSH 登录测试服务器执行：

```bash
ssh root@47.76.199.172
sync-neoskills
```

脚本位于服务器 `/root/bin/sync-neoskills`，源码见项目 `scripts/sync-neoskills.sh`。

## 脚本执行步骤

1. `git pull` — 从 GitHub 拉取最新代码到 `/root/project/neoskills`
2. `rsync --delete` — 将 `skills/` 目录同步到 Hermes 的 skill 目录 `/root/.hermes/skills/`
3. `uv sync` — 对每个含 `pyproject.toml` 的 skill 执行依赖安装

同步完成后，在 Hermes WebUI 刷新页面或新开会话即可使用更新后的 skill。

## 目录映射

| 本地路径 | 服务器路径 |
|---------|-----------|
| `skills/` | `/root/project/neoskills/skills/`（git 仓库） |
| — | `/root/.hermes/skills/`（Hermes 运行目录，rsync 目标） |
