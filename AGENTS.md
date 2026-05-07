@docs/principles/AGENT_RULES.md
# 规范读取

- 修改 Python 代码前，必须读取 [DEV_ARCHITECTURE.md](./docs/principles/DEV_ARCHITECTURE.md)；业务逻辑边界、RPC、Supabase 职责划分也由该文件约束。
- 修改 AGENTS.md 或编写文档时，必须读取 [DOCUMENT.md](./docs/principles/DOCUMENT.md)；文档定位、章节拆分、分类口径、去重、迁移，以及规则措辞、触发条件、冲突消歧都由该文件约束。
- 修改 Supabase 迁移或 schema 前，必须读取 [DEV_SUPABASE.md](./docs/principles/DEV_SUPABASE.md)。
- 编写 skill 测试代码、测试样本或测试结果文件前，必须读取 [DEV_SKILL.md](./docs/principles/DEV_SKILL.md)。

# 工作原则

- 修改文件前，必须先阅读与本次任务匹配的本地文档。
- 写实现计划前，若工作范围不清、存在多种实现路径或需求冲突，必须先向用户提出不确定问题，等待确认后再动笔。
- 写作面向人类的文案（文档、提交信息、PR 描述、错误消息）时，应用 `elements-of-style` skill。
- 同一任务同时触发 `elements-of-style` 与结构化 workflow skill 时，必须由结构化 workflow skill 决定产物格式、章节、步骤、保存路径和验证要求。
