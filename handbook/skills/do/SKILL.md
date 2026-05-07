---
name: do
description: 当用户显式输入 $do 或 /do，并希望选择 docs/superpowers/specs/ 中的 spec 后，在执行 session 中按已确认 spec 自动推进实现时使用。
---

# Do

该 skill 负责选择 `docs/superpowers/specs/*.md` 中的 spec，并按 spec 自动推进实现。

执行 session 不重新讨论需求，不重新做方案取舍。不能自动推进时，停止并输出阻塞报告。

## 原则

**执行 session 不向用户提问。** 不等待用户选择执行方式，不在 task 间停顿确认，不把被调 skill 的手交环节转给用户。所有由被调 skill 带来的"请选择"、"你希望"、"哪种方式"，一律由 `do` 自行决定（采用推荐值/默认值），自动连续推进。

唯一例外：触发下方"停止规则"时输出阻塞报告，等待用户回到主控 session 处理。

## 入口

1. 用户显式使用 `$do` 或 `/do` 时，进入 do 流程。
2. 如果用户已指定 spec 路径或文件名，运行 `uv run python handbook/skills/do/scripts/do.py --spec <路径或文件名>`。
   - 匹配到一个：直接读取该 spec。
   - 匹配到多个：展示候选列表，让用户回复数字后使用 `--select <编号>` 读取。
   - 未找到：提示未找到。
3. 否则运行 `uv run python handbook/skills/do/scripts/do.py`，展示可执行 spec 列表，等待用户回复数字后运行 `uv run python handbook/skills/do/scripts/do.py --select <编号>` 读取。

## 执行流程

1. 默认使用 Superpowers 推荐路径。
2. 读取 spec 指定的项目文档。
3. **REQUIRED SUB-SKILL:** 使用 `superpowers:using-git-worktrees` 创建隔离 worktree。
4. **REQUIRED SUB-SKILL:** 使用 `superpowers:writing-plans` 根据 spec 写 implementation plan。覆盖其"Execution Handoff"环节：写完后不停止，不等待用户选择，直接进入下一步。
5. 默认使用 `superpowers:subagent-driven-development` 执行 plan；不能使用 subagent 时，使用 `superpowers:executing-plans`。
6. 不要自动 merge、push、创建 PR 或 discard。只有用户明确要求这些动作时，才执行这些动作。

## 停止规则

出现下面任一情况时，必须停止执行，并输出阻塞报告：

- 需要用户凭据、生产权限或外部系统权限。
- 基线测试失败。
- implementation plan 暴露 spec 缺口。
- 代码审查发现 Critical 或 Important 问题，且修复会改变 spec 边界。
- 需要 merge、push、创建 PR 或 discard，但用户没有明确要求。

阻塞报告必须包含：

- 简短结论：用 1 到 3 句话说明现在为什么不能继续。
- 为什么停下来：先用人能看懂的话说明为什么不能继续，不要只复述规则条款。
- 对应停止条件：引用触发的 `do` 停止条件。
- 直接现象和证据，包括命令、错误摘要、文件路径或代码位置。
- 深层原因分析。
- 已选择的 spec 路径。
- 当前 worktree 路径和分支名。
- 已完成的步骤。
- 当前 session 已经做出的本地变更清单。


## 归档

用户确认完成、放弃或暂不执行，并说“归档这个 spec”“归档这个任务”或“归档这个工作”时，把当前 spec 移到 `docs/superpowers/specs/archive/`。

归档只移动当前已选择的 spec。不要移动 `docs/superpowers/specs/` 中的其他文件。
