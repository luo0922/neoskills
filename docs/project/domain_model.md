# Domain Model（概念模型）

## 文档定位

本文是 Neolyst 的业务概念地图，用来说明系统里有哪些业务域、核心概念是什么、概念之间如何关联。它位于数据库模型之前，是数据库建模、接口设计和业务规则讨论的上游依据。

本文采用概念模型口径，只定义业务概念和关系。当前数据库模型用来对照实现状态，不反向决定概念边界。详细业务规则见 [requirements.md](./requirements.md)，数据库职责和工程规范见 [neolyst_db.md](./neolyst_db.md)。

## 业务域地图

```mermaid
flowchart LR
    identity[身份与权限]
    analyst[分析师档案]
    coverage[研究覆盖]
    report[报告生产]
    template[模板体系]
    review[审核发布]
    compliance[合规检查]
    reference[基础字典]
    storage[文件存储]

    identity --> analyst
    analyst --> coverage
    analyst --> report
    coverage --> report
    template --> report
    reference --> analyst
    reference --> coverage
    reference --> report
    report --> review
    compliance --> report
    compliance --> review
    report --> storage
    template --> storage
```

| 业务域 | 说明 | 主要概念 | 数据库映射 |
|--------|------|----------|------------|
| 身份与权限 | 定义谁能进入系统、以什么角色操作数据。 | 内部用户、业务角色、Admin、SA、Analyst | `auth.users`、JWT role、RLS |
| 分析师档案 | 记录分析师的业务属性，不等同于登录账号。 | 分析师档案、邮箱、SFC 编号、所属区域 | `analyst` |
| 研究覆盖 | 定义机构正在覆盖哪些公司或证券标的，以及由哪些分析师负责。 | Coverage、Ticker、ISIN、Coverage 分析师关系 | `coverage`、`coverage_analyst` |
| 报告生产 | 承载研究报告的元数据、署名、文件和状态。 | Report、Report Type、Report Language、Contact Person、Investment Thesis | `report` |
| 模板体系 | 定义不同报告类型和语言使用的模板及 schema。 | Report Template、Template File、Schema File | `report_template`、Storage `templates` |
| 审核发布 | 管理报告从草稿到提交、发布、退回的流程和审计。 | Report Status、Report Status Log、Published、Rejected | `report.status`、`report_status_log` |
| 合规检查 | 承载提交和发布前的合规要求。 | SFC 编号 | `analyst.sfc` |
| 基础字典 | 提供系统共用的受控分类。 | Region、Sector、Rating、Report Type | `region`、`sector`、`rating`、`report_type` |
| 文件存储 | 存放模板文件和报告文件。 | Report File、Template File、Upload Path | Supabase Storage |

## 术语表

### 系统与角色

| 术语 | 定义 | 数据库映射 |
|------|------|------------|
| Neolyst | 内部研究报告生产系统，覆盖报告创建、编辑、审核和发布前管理。 | 项目级业务域 |
| Neolyst-DB | Neolyst 的服务端数据子系统，提供表、RPC、RLS 和文件权限能力。 | `supabase/` |
| 内部用户 | 使用 Neolyst 的公司内部人员。 | `auth.users` |
| 业务角色 | 内部用户在系统中的权限身份。当前包括 `admin`、`sa`、`analyst`。 | JWT role |
| Admin | 系统管理员，负责基础数据、Coverage、模板和报告管理。 | RLS 角色 |
| SA | 合规人员，负责审核、发布和退回报告。 | RLS 角色 |
| Analyst | 分析师，负责创建 Coverage、创建报告和提交自己的报告。 | RLS 角色 |
| 分析师档案 | 分析师的业务资料，包括姓名、邮箱、区域、SFC 编号和启用状态。 | `analyst` |

### 覆盖与分类

| 术语 | 定义 | 数据库映射 |
|------|------|------------|
| Coverage | 研究覆盖标的，主要表示一个被覆盖的上市公司或证券标的。 | `coverage` |
| Coverage 分析师关系 | Coverage 与负责分析师之间的关系，并记录署名顺序。 | `coverage_analyst` |
| Ticker | 股票代码或标的代码。 | `coverage.ticker`、`report.ticker` |
| ISIN | 国际证券识别码，用于唯一识别证券。 | `coverage.isin` |
| Sector | 行业分类。 | `sector` |
| Region | 区域或市场。用于分析师归属和报告覆盖范围。 | `region` |
| Rating | 投资评级。 | `rating` |

### 报告

| 术语 | 定义 | 数据库映射 |
|------|------|------------|
| Report | 一篇研究报告的系统记录，包含标题、类型、状态、署名、关联标的和文件路径。 | `report` |
| Report Type | 报告类型。当前包括 `company`、`sector`、`company_flash`、`sector_flash`、`macro`、`strategy`、`quantitative`、`bond`。 | `report_type` |
| Report Language | 报告语言。 | `report.report_language` |
| Report Owner | 报告创建人。创建后不可转移，用于权限判断。 | `report.owner_user_id` |
| Lead Analyst | 报告第一署名分析师。 | `report.lead_analyst_email` |
| Analyst List | 报告全部署名分析师，包含 Lead Analyst。 | `report.analyst_emails` |
| Contact Person | 报告实际联系人，必须属于 Analyst List。 | `report.contact_person` |
| Investment Thesis | 投资论点摘要。 | `report.investment_thesis` |
| Target Price | 目标价。 | `report.target_price` |
| Report Status | 报告状态。 | `report.status` |
| Draft | 草稿状态。报告仍可编辑和上传文件。 | `draft` |
| Submitted | 已提交待审状态。报告进入 SA 审核范围。 | `submitted` |
| Published | 已发布状态。报告已通过审核，并记录发布人和发布时间。 | `published` |
| Rejected | 已退回状态。SA 退回报告，并必须填写退回原因。 | `rejected` |
| Report Status Log | 报告状态流转日志，用于审计。 | `report_status_log` |

### 模板、文件与合规

| 术语 | 定义 | 数据库映射 |
|------|------|------------|
| Report Template | 某个报告类型和语言对应的模板配置。 | `report_template` |
| Template File | 用于生成报告的 Word 模板。 | Storage `templates` |
| Schema File | 描述模板字段结构的 schema 文件。 | Storage `templates` |
| Report File | 报告对应的 Word、PDF 和 Model 文件。 | Storage `reports`、`report.*_path` |
| Upload Path | 服务端生成的文件上传路径。 | `reports/{report_id}/{category}/{timestamp}/` |
| SFC 编号 | 分析师证券期货从业资格编号。 | `analyst.sfc` |

## 概念关系

### 用户、角色与分析师

内部用户通过 Supabase Auth 登录。业务角色从 JWT 中读取，用于控制系统权限。

分析师档案记录业务信息，通过邮箱与登录账号逻辑关联。一个内部用户可以有 Analyst 角色，但 Analyst 角色不等于分析师档案本身。

### 分析师与 Coverage

Coverage 表示研究覆盖标的。一个 Coverage 可以关联多名分析师，系统用 Coverage 分析师关系记录负责人员和署名顺序。

Coverage 必须归属一个 Sector。Ticker 和 ISIN 用于识别 Coverage。

### Coverage 与 Report

公司类报告围绕 Coverage 展开，提交前必须关联 Coverage。报告中也会保存 Ticker，便于展示和检索。

非公司类报告不一定关联 Coverage。行业类报告主要关联 Sector，宏观、策略、量化和债券类报告通常关联 Region。

### Report 与 Analyst

报告保存 Lead Analyst 和 Analyst List。Lead Analyst 是第一署名分析师；Analyst List 是完整署名列表。

Contact Person 表示报告实际联系人。业务上它应属于 Analyst List。

### Report 与 Template

报告生成依赖模板。系统按 Report Type 和 Report Language 定位 Report Template，再找到 Template File 和 Schema File。

Report Type 是业务分类，Report Template 是生成配置。一个 Report Type 可以有中文和英文两套模板。

### Report 与文件

Report 关联 Word、PDF 和 Model 文件。当前数据库模型只记录最新路径，不记录文件版本实体。

模板文件和报告文件都存放在 Supabase Storage。模板文件属于模板体系，报告文件属于报告生产流程。

### Report 与审核发布

报告从 Draft 提交为 Submitted 后进入 SA 审核。SA 可以发布报告，也可以退回报告。

业务概念中的状态流转是：

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted
    submitted --> published
    submitted --> rejected
    submitted --> draft
    rejected --> draft
```

每次状态变化都会形成 Report Status Log。日志记录操作人、时间、前后状态、退回原因和报告快照。

### Report 与合规

合规要求主要作用在报告提交和发布前。当前数据库模型已保存 SFC 编号。

这些概念仍属于业务地图的一部分，因为它们决定报告能否提交或发布。

## 数据库模型映射

当前数据库模型已映射以下核心概念：

| 概念 | 数据库对象 |
|------|--------------|
| 内部用户 | `auth.users` |
| 业务角色 | JWT role、RLS |
| 分析师档案 | `analyst` |
| Coverage | `coverage` |
| Coverage 分析师关系 | `coverage_analyst` |
| 区域 | `region` |
| 行业 | `sector` |
| 评级 | `rating` |
| 报告类型 | `report_type` |
| 报告 | `report` |
| 报告状态日志 | `report_status_log` |
| 报告模板 | `report_template` |
| 模板文件 | Storage `templates` |
| 报告文件 | Storage `reports` |

## 系统尚未实现的概念

以下概念属于业务模型，但当前系统尚未完整实现。后续实现时，应先回到本文确认概念边界，再设计数据库模型、接口和流程。

| 概念 | 业务含义 | 缺口 |
|------|----------|----------|
| Certificate 确认 | 分析师提交报告前确认合规声明。 | 缺少数据记录和提交校验。 |
| StockList 合规检查 | 发布前检查报告涉及公司是否存在机构利益关系。 | 缺少数据模型和检查流程。 |
| Report Version | 每次保存报告内容形成新版本。 | 缺少版本模型；当前只记录最新文件路径。 |
| Company Model 文件必填 | `company` 报告提交时必须有 Model 文件。 | 已有 `model_path` 字段，但提交校验未强制。 |
| Report 字段矩阵 | 不同报告类型有不同必填字段。 | 数据库校验只覆盖部分通用规则。 |
| SFC 自动查询 | 从外部 SFC 数据源查询并填充牌照信息。 | 已有 `analyst.sfc` 字段，但缺少自动查询和回填流程。 |
| Neoport 发布同步 | 已发布报告同步到外部客户系统。 | 不在当前系统内。 |
