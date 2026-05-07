# market_refresh 重做提示词

```text
你在 C:\_code\neoskills 工作。默认用中文沟通。请严格遵守 AGENTS.md。

任务：
根据 docs/project/skill_market_refresh.md，重新从零开发一个新的 market_refresh / market-refresh skill。

业务需求：
具体业务需求、输入输出、字段规则、格式规则、图表规则和职责边界，以 docs/project/skill_market_refresh.md 及其引用的 project 文档为准，不在提示词中重复定义。

范围：
- 只做需求理解、方案确认、TDD 实现、验证和提交。
- 不复用已有实现。
- 不直接复制旧提交。
- 不直接复用 skills/report_maker 的旧脚本，只能在理解需求时参考其思路。

必须使用 superpowers 流程：
1. 先调用并遵守 superpowers:using-superpowers。
2. 开始方案前使用 superpowers:brainstorming。
3. 开发前使用 superpowers:using-git-worktrees，在项目根目录 .worktrees/ 下创建隔离 worktree。
4. 写代码前使用 superpowers:test-driven-development，先写失败测试，再写实现。
5. 创建或修改 SKILL.md 时使用 skill-creator，并遵守 Claude 官方 skill 规范。
6. 写 skill 文档时使用 elements-of-style / writing-clearly-and-concisely。
7. 完成前使用 superpowers:verification-before-completion，必须用新跑的验证结果支撑完成声明。
8. 如果需要写实施计划，再使用 superpowers:writing-plans；不要跳过前置确认。

开始前必须阅读：
- AGENTS.md
- docs/principles/DOCUMENT.md
- docs/principles/DEV_ARCHITECTURE.md
- docs/principles/DEV_SUPABASE.md
- docs/project/skill_market_refresh.md
- docs/project/skill_overview.md
- docs/project/skill_report_generator.md
- Claude 官方 skill 规范文档

架构与目录要求：
- 禁止跨 skill import Python 代码。
- 不要直接 import `skills/report_maker` 或 `skills/neolyst`。
- Python 项目依赖管理、环境同步和执行优先使用 `uv`。
- 测试代码、测试样本和测试结果文件必须放在该 skill 自己的 `tests/` 目录下。
- 临时文件只允许放在 `/tmp/` 或 `~/tmp/`，不要在项目根目录创建临时文件。
- skill 真身放在仓库的 `skills/` 下。
- `.claude/skills` 和 `.agents/skills` 已由用户处理为指向 `skills/` 的链接；不要重复处理。
- skill 命名必须符合 Claude 官方规范。
- 如果使用 hyphen-case 文件夹名，应保证与项目文档中的 `market_refresh` 概念清晰对应。

验证要求：
- 必须跑该 skill 的定向测试。
- 必须跑 skill 结构校验。
- 全仓库测试如因既有无关模块失败，不要把它当作本任务失败；但必须明确说明。
- 完成后提交代码。
```
