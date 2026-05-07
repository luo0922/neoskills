# principles/

跨项目通用规范目录。

这里放换一个项目通常仍然成立的规则，不放项目特有的业务说明。

## 文件分工

- [`AGENT_RULES.md`](./AGENT_RULES.md)：Claude Code 等 coding agent 的沟通和工作区约定。
- [`DEV_ARCHITECTURE.md`](./DEV_ARCHITECTURE.md)：开发侧架构边界、RPC 职责划分、Supabase 职责边界。
- [`DEV_SUPABASE.md`](./DEV_SUPABASE.md)：Supabase 迁移、schema 和数据库操作规范。
- [`DEV_SKILL.md`](./DEV_SKILL.md)：skill 开发、测试代码、测试样本和测试结果文件规范。
- [`DOCUMENT.md`](./DOCUMENT.md)：文档定位、章节拆分、分类口径、去重、迁移和引用规则。
- [`DOCUMENT_GLOBAL.md`](./DOCUMENT_GLOBAL.md)：全局文档的定义和判断口径。
- [`DOCUMENT_LOCAL.md`](./DOCUMENT_LOCAL.md)：局部文档的定义，以及 README 和代码注释的分工。

## 怎么选

- 需要约束 agent 沟通或工作区操作时，读 `AGENT_RULES.md`。
- 修改 Python 代码或判断职责边界时，读 `DEV_ARCHITECTURE.md`。
- 修改 Supabase、schema 或迁移时，读 `DEV_SUPABASE.md`。
- 开发或测试 skill 时，读 `DEV_SKILL.md`。
- 整理文档或判断文档归属时，先读 `DOCUMENT.md`；再按需要看 `DOCUMENT_GLOBAL.md` 或 `DOCUMENT_LOCAL.md`。
