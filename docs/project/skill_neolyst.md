
### 定位

- `neolyst skill` 是 Neolyst 业务能力的统一入口，供用户直接调用，也供上游 skill（如 `report_maker`）程序化调用。
- `neolyst skill` 只暴露稳定的业务接口，不暴露底层表操作、RPC 细节或存储实现。
- 上游调用方负责生成报告产物、补齐业务信息，并按 `neolyst skill` 契约组装输入。
- `neolyst skill` 负责认证、文件上传、参数整理和服务端接口调用。
- `neolyst skill` 不负责与用户补字段，不替上游做业务决策，也不在本地重做数据库规则。

### 对 `neolyst db` 的依赖

- `neolyst skill` 依赖 `neolyst db` 提供稳定的服务端接口。
- 权限、一致性、状态流转和路径规则由 `neolyst db` 保证；`neolyst skill` 只调用，不重复实现。

### 错误语义

- 所有接口失败时直接抛出具体错误，不做静默吞错或模糊提示。
- 错误信息必须足够明确，让上游 LLM 或人工能据此补字段、重新确认或中止流程。

### 执行身份

- `neolyst skill` 使用自身维护的 Neolyst 账号执行数据库操作，所有操作以实际执行者身份为准。
- 审计遵循“谁保存 / 提交，系统就记谁”；分析师身份只用于署名，不影响审计记录。
- `neolyst skill` 不做代理执行。
- 角色与权限模型由 `neolyst db` 定义；`neolyst skill` 只需兼容，不在本文重复。

### 模板调用前提

- 模板相关调用必须提供 `report_type` 和 `language`。
- `neolyst skill` 只传递模板定位输入，不定义模板表结构、唯一性约束或物理路径规则。

### 报告保存接口边界

- `neolyst skill` 对外暴露稳定的报告保存接口；接口名称、输入字段和返回结构由 `neolyst skill` 定义并维护。
- 报告保存接口的具体输入契约只写在 `skills/neolyst/references/interfaces.md`。
