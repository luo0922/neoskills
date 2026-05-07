# report_maker 与 template_maker 对接 neolyst 的改造设计

## 1. 总体概述

本次改造的目标，是把运行时模板来源和报告提交相关业务数据统一接到 `neolyst`。

`report_maker` 保持现有草稿解析、字段确认、模板渲染和输出 Word/PDF 的主流程不变。生成阶段所需的 Neolyst 数据读取统一通过 `neolyst` 接口完成。

模板的运行时来源不再是本地 `templates/` 目录，而是 `neolyst` 中保存的模板记录。机器处理并生成 Word/PDF 后，`report_maker` 调用 `save_report` 保存元数据，再通过 `upload_report_files` 上传文件。人工确认前，Neolyst 中已经存在该 `report_id` 对应的报告记录，状态为 `draft`。

本地 `templates/` 目录仍可保留为模板制作阶段的工作目录，用于编辑、验证和预览模板；但模板一旦发布，运行时事实来源统一以 `neolyst` 为准。

## 2. template_maker 制作模板调整：废弃 router.yaml

`router.yaml` 不再作为运行时模板选择的事实来源，也不再参与最终的 `report_type -> 模板` 判定。

`template_maker` 在制作模板时，不再需要维护 `router.yaml` 这套路由逻辑。若 `router.yaml` 或其他本地辅助组织方式继续保留，它们只服务于模板制作阶段的人类维护体验，不再影响运行时行为。

多个 `report_type` 共用同一模板的关系，不再通过本地路由文件表达，而是通过 `neolyst` 中的模板发布关系表达。

## 3. template_maker 发布模板：由 neolyst 负责入库

制作模板和发布模板是两件事。

`template_maker` 的主职责仍然是制作、修改、验证和预览本地模板。因为它知道做好的模板文件放在哪里，所以可以直接调用 `neolyst` 的发布接口，把模板提交到库里。

发布动作不绑定 `template_maker`。用户也可以直接指定模板文件给 `neolyst`，由 `neolyst` 独立完成模板发布。

发布时，`template_maker` 或其他调用方负责提供 `report_type + language` 和本地源文件路径；`neolyst` 负责上传到 Storage，并调用 Supabase 侧模板发布接口完成幂等写入。

主模板发布上传实际的 Word 模板和 `schema.yaml`。共享模板发布只声明当前 `report_type` 复用另一个已发布 `report_type` 的模板，不重复上传文件。

`upsert_template` 输入字段：

- `report_type`
- `language`
- `template_local_path`
- `schema_local_path`（可选，不上传 schema 文件时可省略）

`reuse_template` 输入字段：

- `report_type`
- `language`
- `same_as_report_type`

发布完成后，运行时模板来源统一为 `report_template` 表。记录中的 `template_file_path` 和 `schema_file_path` 共同定义一套模板资产。

`schema.yaml` 是模板资产的一部分，用于描述抽取字段和抽取约束。

若多个 `report_type` 共用同一模板，先用 `upsert_template` 发布主模板，再用 `reuse_template` 为其他 `report_type` 写入共享关系。例如先发布 `macro + en`，再声明 `quantitative + en` 复用 `macro`。

共享关系采用静态复制。若主模板后续重新上传并生成新路径，需要重新执行 `reuse_template`。

`reuse_template` 至少覆盖以下错误：

- 源模板未发布
- `language` 不一致
- `report_type` 复用自己

## 4. report_maker 获取模板：运行时只从 neolyst 解析

模板选择通过 `neolyst` 完成。`report_maker` 根据 `report_type` 和 `language` 调用 `resolve_template(report_type, language, dest_dir=".")` 获取当前使用的模板资产，不再从本地 `templates/` 目录读取模板。

这里的 `language` 来自当前报告的 `report_language`。运行时使用的 Word 模板和对应 `schema.yaml` 都以 `neolyst` 中保存的模板记录为准。

若多个 `report_type` 共用同一模板，则这些 `report_type` 在运行时都会解析到同一套模板资产路径。

模板解析规则如下：

- `resolve_template` 以 `report_type + language` 解析目标模板，返回 `{“template_local_path”: “...”, “schema_local_path”: str | None}`
- 若多个 `report_type` 共用同一模板资产，则这些 `report_type` 最终解析到同一组 `template_file_path` 与 `schema_file_path`
- `resolve_template` 支持可选 `dest_dir` 参数，默认下载到当前工作目录下的 `templates/{report_type}/{language}/`
- `report_maker` 不再维护额外的”报告类型 -> 模板类型”映射表

## 5. 提交前数据准备：字段来源与补齐规则

本章只说明提交字段来源。默认不做人工确认，只有字段缺失、格式异常、或 `validate_report` 校验失败时再交互；`contact_person` 始终通过交互确认。

`report_maker` 需要把机器处理结果映射成 `neolyst` 的 `save_report` 输入：

- 保存元数据的最小字段：`title`、`report_type`、`analysts`
- 提交前必须补齐：`report_language`、`contact_person`、`investment_thesis`、`coverage_id`、`ticker`、`rating`、`target_price`、`region_code`、`sector_id`
- 文件上传：`report_file`、`pdf_file` 通过 `upload_report_files` 上传；`model_file` 通过 `upload_model_file` 上传（公司类报告）

### 5.1 报告要素

| 字段 | 来源 | 备注 |
| --- | --- | --- |
| `title` | 报告制作阶段已确认 | 提交阶段不再重复确认；缺失视为前序流程出错 |
| `report_type` | 流程输入 | 进入 `report_maker` 前已确定 |
| `report_language` | 报告 `title` | 直接判断，不再交互确认 |
| `investment_thesis` | 报告摘要 | 经 LLM 压缩为 150 字以内概述，突出观点和新的变化 |
| `ticker` | `elements.yaml` | 公司类报告自动带入保存输入 |
| `rating` | `elements.yaml` | 公司类报告自动带入保存输入 |
| `target_price` | `elements.yaml` | 公司类报告自动带入保存输入 |
| `coverage_id` | `resolve_coverage(ticker, 1作 analyst_email)` | 公司类报告使用；未命中时，提示用户去 Neolyst 中补建或修正 Coverage，再回到当前流程继续提交 |
| `region_code` | `elements.yaml` | 行业类报告使用；不从正文抽取 |
| `sector_id` | `elements.yaml` | 行业类报告使用；不从正文抽取 |

### 5.2 分析师

| 字段 | 来源 | 备注 |
| --- | --- | --- |
| `analysts` | `elements.yaml` 中 `a1 ~ a8` 作者槽位 | 用 `resolve_analyst_by_email` 校验并标准化，`author_order` 按槽位顺序生成，最多 8 人 |
| `contact_person` | 用户交互 | 默认可展示 `1作 analyst_email`；最终值必须属于 `analysts[].analyst_email` |

### 5.3 文件

| 字段 | 来源 | 备注 |
| --- | --- | --- |
| `report_file` | `report_maker` 合成后的最终 Word 文件 | 作为本地文件路径传入后续上传流程 |
| `pdf_file` | `report_maker` 生成的最终 PDF 文件 | 作为本地文件路径传入后续上传流程 |
| `model_file` | 与原始报告一起进入流程的 Excel 模型文件 | 不在 `elements.yaml` 中；到提交准备阶段若仍缺失，再向用户索要 |

## 6. 保存报告：生成结果入库并在 neolyst 查看

`report_maker` 不再等待所有字段完全正确后才把结果写入 Neolyst。保存分三步完成：

1. `save_report` — 保存元数据，返回 `report_id`。文件字段（`report_file`、`pdf_file`、`model_file`）会被自动剥离，不影响 RPC 调用
2. `upload_report_files` — 上传 Word + PDF 文件，回写路径。须在 `save_report` 之后调用，report 必须处于 draft 或 rejected 状态
3. `upload_model_file` — 上传 Model 文件，回写路径（公司类报告）

首次保存后，Neolyst 中已经存在该 `report_id` 对应的报告记录，状态为 `draft`。后续如需补字段、重新保存、重新校验或重新提交，都围绕同一个 `report_id` 进行。

## 7. 后续流程：校验与提交

草稿保存后，不自动提交，用户可以上neolyst查看报告的生成情况。

用户明确发出提交报告的指令后，首先要调用 neolyst skill 的 `validate_report(client, report_id)` 执行提交前校验。只需要准备 `report_id`。
校验失败时，`validate_report` 返回完整错误；根据错误提示，与用户交互，补字段、修正数据、重新提交检验。
对于公司类报告，进入提交前还需要先能确定有效的 `coverage_id`；若 `coverage` 未命中或数据无效，要通过对话创建新的coverage。

校验通过后调用 neolyst skill 的 `submit_report(client, report_id)` 将该报告提交为 `submitted`。返回值中的 `status` 为 `"submitted"`。

## 变更

- 2026-04-21：将“draft 输入”改为“`save_report` 输入”。原因：源码当前对外接口为 `save_report`，`draft` 仅表示报告状态。
- 2026-04-21：删除“第一个 draft 版本”“`report.current_version_no`”等版本化表述。原因：当前实现围绕单个 `report_id` 运作，不再暴露报告版本号。
