# Neolyst-DB 规范

## 定位

- `neolyst db` 是 Neolyst 业务域的服务端子系统，以表、RPC、RLS 和 Storage 提供稳定的数据与存储能力。
- `neolyst db` 负责保证权限、一致性、状态流转、路径生成和跨表约束。
- `neolyst db` 不负责与用户补字段，不组装上游业务上下文，也不处理 `neolyst skill` 的本地文件 I/O 或参数收集。

## 对外承诺

- 含业务逻辑的写操作必须通过服务端接口完成；调用方不得在客户端拼接底层表操作来复现同一套规则。
- `neolyst db` 必须对外提供可稳定依赖的授权、状态流转、原子写入和路径生成能力。
- 接口发现数据异常时必须显式失败，不得静默挑选记录继续执行。

## 数据库规范

### 服务端职责

- 业务数据一致性、状态流转、关系维护、主表/版本表同步的逻辑，必须在服务端实现。
- 纯读操作可直接查表；含业务逻辑的写操作必须走 RPC。
- 涉及路径规则、多表维护、跨表判断，以及“校验 + 写入”原子操作的能力，必须统一封装为服务端接口。

### 表规范

- 主键：默认 `uuid`。
- 时间字段：`created_at` / `updated_at`，使用 `timestamptz`。
- 外键：显式声明 `ON DELETE` 语义（如 `set null` / `cascade` / `restrict`）。
- 唯一性：需要唯一的业务键，默认由 DB 层唯一约束或唯一索引保证；存在例外时，必须单独声明。
- 日志表必须 append-only（例如报告状态历史）。
- 优先逻辑删除（is_active）或状态驱动，避免引用失效或外键问题。

### 授权规范

- RLS 是最终授权裁判。
- 角色判断统一来源于 JWT 角色字段。
- 系统按 `admin`、`sa`、`analyst` 三级角色控制访问权限。

### 模板规则

- 模板按 `report_type + language` 定位。
- `report_template.report_type` 即报告类型本身，不引入 `template_type`。
- 当前 DB 层只有 `report_template.id` 主键和 `(report_type, language)` 普通索引，没有唯一约束。
- 同一 `report_type + language` 组合出现重复记录时，服务端接口必须判为数据异常并失败。

### 存储架构规范

- 模板文件和报告文件统一使用 Supabase Storage。
- 存储文件访问权限由 RLS 控制。

#### 模板文件

- 路径由 RPC 统一生成，客户端禁止硬编码。
- 多个 `report_type` 可复用同一路径，共用模板资产。
- 当前路径格式为 `templates/{report_type}/{language}/template.docx` 和 `schema.yaml`。

#### 报告文件

- 上传路径由服务端 RPC 生成，客户端禁止硬编码。
- 仅 `draft` / `rejected` 状态的报告可生成上传路径。
- 当前路径格式为 `reports/{report_id}/{category}/{timestamp}/`（`category` 为 `report` 或 `model`）。

### 数据库工程

- Neolyst-DB 的唯一事实源是 `supabase/migrations/`。
- 迁移、测试、环境部署等工程规范统一遵循 [DEV_SUPABASE.md](../principles/DEV_SUPABASE.md)。
