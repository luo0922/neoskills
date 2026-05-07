# report_generator 本地产物生成设计

## 背景

本 spec 接在 `report_generator core` 和 `report_composer` 之后。

前置条件：

- `report_generator core` 已在本次运行目录生成正式 `elements.yaml` 文件。
- 同一运行目录中已有 `template.docx` 和 `schema.yaml`。
- `report_composer` 已提供确定性 Word 合成入口。

本 spec 只定义从本地 `elements.yaml` 文件到最终 Word 和 PDF 的本地产物生成流程。

## 目标

- 调用 `report_composer` 生成最终 Word。
- 基于最终 Word 生成 PDF。
- 向用户返回关键本地产物路径。

## 不做

- 不重新提取字段。
- 不重新刷新市场数据。
- 不处理子 skill issues。
- 不设计人工补值和重试闭环。
- 不读取或写入 Neolyst 数据库。
- 不保存报告元数据。
- 不上传 Word 或 PDF。
- 不调用 `submit_report`。
- 不单独调用 `validate_report`。
- 不自动创建 coverage。
- 不上传 model 文件。
- 不处理发布、退回、撤回或废弃。
- 不跨 skill import 或调用其他 skill 的 Python 脚本。

## 输入

运行目录中必须已有：

- `template.docx`
- `schema.yaml`
- `elements.yaml`

还需要：

- `report_type`
- 原始报告路径

本 spec 不要求 Neolyst 凭据。只要本地输入文件齐全，就可以独立执行和验证。

## Word 合成

`report_generator` 通过 agent 触发 `report_composer` skill。

传递：

- `template.docx` 文件路径
- `schema.yaml` 文件路径
- `elements.yaml` 文件路径
- `output_docx_path`

`output_docx_path` 由 `report_generator` 决定。`report_composer` 只按该路径写最终 Word，不决定报告名或运行目录。

`report_generator` 不在 Python 中 import 或调用 `report_composer` 脚本。

composer 失败时，本地产物生成停止，并向用户展示失败字段和建议。

## PDF 生成

Word 成功生成后，`report_generator` 基于最终 Word 生成 PDF。

PDF 生成是 `report_generator` 的收尾职责。实现可以使用项目已有的 PDF 转换工具或系统命令，但必须满足：

- 输入是最终 Word。
- 输出路径由 `report_generator` 决定。
- 转换失败时停止。
- 不生成或声明只有 Word、没有 PDF 的完整本地产物。

## 输出

成功时向用户返回：

- `elements.yaml` 路径。
- 最终 Word 路径。
- 最终 PDF 路径。

失败时返回：

- 已成功生成的本地产物路径。
- 失败步骤。
- 错误原因。
- 建议下一步。

## 跨 skill 协作边界

skill 之间的 Python 脚本不得互相调用，也不得互相 import。

本地产物生成只能通过 agent 按 `SKILL.md` 触发：

- `report_composer`

`report_generator` 自己可以有脚本处理本 skill 内部的路径、PDF 转换状态和本地结果记录，但不得导入其他 skill 的代码。

## 错误处理

必须停止的情况：

- 正式 `elements.yaml` 不存在。
- `template.docx` 不存在。
- `schema.yaml` 不存在。
- composer 失败。
- 最终 Word 不存在。
- PDF 转换失败。
- 最终 PDF 不存在。

任何失败都不得伪装为本地产物生成成功。

## 旧代码使用原则

旧 `report_maker` 只能作为接口理解参考。

不得迁移：

- 旧 workflow 的完整提交流程。
- 自动从 `abstract` 截断生成 `investment_thesis`。
- 按 report_type 写死过多提交字段。
- 直接 import `skills.report_maker.scripts.neolyst_integration`。

可以参考：

- 运行目录和文件命名的用户体验。
- Word/PDF 输出路径的组织方式。

## 测试

测试应覆盖：

- composer 成功后生成最终 Word 路径。
- composer 失败时停止。
- PDF 转换成功。
- PDF 转换失败时停止。
- 成功时返回 `elements.yaml`、Word 和 PDF 路径。
- 失败时返回已生成产物、失败步骤、错误原因和建议下一步。
- 代码没有跨 skill Python import。

测试样本和测试结果文件只放在 `skills/report_generator/tests/`。

## 后续影响

如果本 spec 确认并实现，后续 Neolyst 提交 spec 可以把最终 Word 和 PDF 作为已完成前置产物，不再重复定义本地产物生成细节。

## Do Handoff

- 任务类型：拆分后的第一段实现；只实现 report_generator 本地产物生成。
- 必读上下文：`docs/superpowers/specs/2026-04-26-report-generator-core-design.md`、`docs/superpowers/specs/2026-04-26-report-composer-design.md`、本 spec、`docs/principles/DEV_SKILL.md`。
- 已冻结决策：本阶段只做到调用 composer 生成 Word，再把 Word 转成 PDF；不触碰 Neolyst 保存、上传和提交。
- 非目标：不做元数据映射，不查 coverage，不处理 `investment_thesis`，不调用 `save_report`、`upload_report_files`、`submit_report` 或 `validate_report`。
- 允许修改范围：`skills/report_generator/` 中与本地产物生成相关的 SKILL workflow、脚本、测试和 fixtures。
- 禁止修改范围：`skills/report_composer/`、`skills/neolyst/`、Supabase 迁移、长期项目文档，除非执行中发现本 spec 与现有接口不一致并先停止确认。
- 停止条件：composer 接口不满足本 spec、PDF 转换工具不可用或不可稳定验证、需要 Neolyst 凭据才能继续、发现必须改变长期架构决策。
