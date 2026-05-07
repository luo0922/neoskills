# Handbook

跨项目复用的工作手册。

- `skills/discuss/`：通过 Superpowers brainstorming 讨论需求、边界和取舍，生成 spec。
- `skills/do/`：选择 `docs/superpowers/specs/*.md` spec，并在执行 session 中按 Superpowers 后续工作流自动推进。

## 目的

`discuss` / `do` 把需求讨论和代码执行分开。

人的精力应集中在主控 session：澄清问题、比较方案、确认取舍、定义边界和验收。执行 session 不应重新解释需求，也不应在缺少上下文时猜测人的意图。

`discuss` 使用 Superpowers brainstorming 生成 spec，把主控 session 的判断固化下来。`do` 从 spec 开始，接续 Superpowers 的 worktree、writing-plans、执行、验证、评审和收尾流程，让实现可以在隔离环境中自动推进。

`do` 的默认行为是自动执行。它不重新讨论需求，不要求用户选择执行方式，不自动 merge、push、创建 PR 或 discard。它只在 spec 缺口、项目规则冲突、基线失败、验证失败、权限缺失或需要业务判断时停止，并输出可带回 discuss session 的阻塞报告。

这两个 skill 是跨项目工作方式，不属于某个项目正在开发的业务 skill。因此它们适合安装到用户级 skills 目录，而不是放进每个项目的 `skills/` 目录。

## Spec 归档

`do` 只列出 `docs/superpowers/specs/` 第一层的 `*.md` 文件。已完成、放弃或暂不执行的 spec，手动移到 `docs/superpowers/specs/archive/`。

这样做可以让 `docs/superpowers/specs/` 保持为当前待处理列表，同时保留历史 spec 供后续追溯。

## 用户级安装

在仓库根目录运行下面命令，把 `discuss` 和 `do` 链接到用户级 skills 目录。链接指向当前仓库；移动仓库后必须重新运行安装命令。

### Codex

```powershell
$target = if ($env:CODEX_HOME) { Join-Path $env:CODEX_HOME "skills" } else { Join-Path $HOME ".codex\skills" }
New-Item -ItemType Directory -Force $target | Out-Null
foreach ($name in @("discuss", "do")) {
    $src = Join-Path (Get-Location) "handbook\skills\$name"
    $dst = Join-Path $target $name
    if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
    New-Item -ItemType Junction -Path $dst -Target $src | Out-Null
}
```

安装后在新的 Codex session 中使用 `$discuss` 和 `$do`。

### Claude Code

```powershell
$target = Join-Path $HOME ".claude\skills"
New-Item -ItemType Directory -Force $target | Out-Null
foreach ($name in @("discuss", "do")) {
    $src = Join-Path (Get-Location) "handbook\skills\$name"
    $dst = Join-Path $target $name
    if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
    New-Item -ItemType Junction -Path $dst -Target $src | Out-Null
}
```

安装后在新的 Claude Code session 中使用 `/discuss` 和 `/do`。
