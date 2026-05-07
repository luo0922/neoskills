# docs/

项目文档总入口。

## 目录地图

| 目录 | 用途 | 先读 |
|------|------|------|
| [`project/`](./project/) | 本项目的业务、架构、领域模型和 skill 设计文档。 | [`project/README.md`](./project/README.md) |
| [`principles/`](./principles/) | 跨项目通用的 agent、文档、架构、数据库和 skill 开发规范。 | [`principles/README.md`](./principles/README.md) |
| [`notes/`](./notes/) | 从实践中沉淀的经验草稿和操作指南。成熟后再提炼进 `principles/`。 | [`notes/README.md`](./notes/README.md) |
| [`superpowers/`](./superpowers/) | 经过确认的 spec 和实现计划，供 Superpowers workflow 执行。 | `superpowers/specs/`、`superpowers/plans/` |

## 推荐阅读路径

- **第一次了解项目**：先读 [`project/overview.md`](./project/overview.md)，再读 [`project/architecture.md`](./project/architecture.md)。
- **修改业务规则**：先读 [`project/requirements.md`](./project/requirements.md)，再读相关子系统文档。
- **修改 skill**：先读 [`project/skill_overview.md`](./project/skill_overview.md)，再读对应的 `project/skill_*.md`。
- **整理文档**：先读 [`principles/DOCUMENT.md`](./principles/DOCUMENT.md) 和 [`principles/DOCUMENT_LOCAL.md`](./principles/DOCUMENT_LOCAL.md)。
- **修改 Python 代码**：先读 [`principles/DEV_ARCHITECTURE.md`](./principles/DEV_ARCHITECTURE.md)。
- **修改数据库或 Supabase 相关内容**：先读 [`principles/DEV_SUPABASE.md`](./principles/DEV_SUPABASE.md) 和 [`project/neolyst_db.md`](./project/neolyst_db.md)。

## 文档归属规则

- 跨项目仍然成立的规则，放在 `principles/`。
- 只属于本项目的业务规则、架构和领域模型，放在 `project/`。
- 尚未成熟、来自实践复盘的经验，先放在 `notes/`。
- 已确认的设计和执行计划，放在 `superpowers/specs/` 或 `superpowers/plans/`。
- 同一条规则只写在一个权威位置；其他文档只引用，不复制展开。
- 无法判断归属时，先讨论边界，再写正文。
