# report_generator core 设计

## 背景

`report_generator` 是报告生成链路的唯一顶层入口。

本 spec 只定义核心编排：从用户输入的原始 `.docx` 和 `report_type` 开始，到生成正式 `elements.yaml` 或停止并返回 `issues` 为止。

最终 Word、PDF 和 Neolyst 提交由 `report_generator integration` spec 定义。

## 目标

- 新建或改造 `skills/report_generator/` 的核心流程。
- 接收原始 `.docx` 路径和 `report_type`。
- 为本次运行创建独立输出目录。
- 通过 `neolyst` 获取运行时 `template.docx` 和 `schema.yaml`。
- 读取完整 schema 并检查字段名唯一。
- 按 `source` 分组字段。
- 通过 skill 协作调用 `report_extractor` 和 `market_refresh`。
- 汇总子 skill 的 `results/issues`。
- 有 `issues` 时停止。
- 无 `issues` 时在本次运行目录生成正式 `elements.yaml` 文件。

## 不做

- 不生成最终 Word。
- 不调用 `report_composer`。
- 不生成 PDF。
- 不保存、上传或提交 Neolyst 报告。
- 不处理人工补值和重试闭环。
- 不跨 skill import 或调用其他 skill 的 Python 脚本。
- 不把旧 `report_maker` 当成实现基线。

## 输入与运行目录

输入：

- 原始 `.docx` 路径。
- `report_type`。

运行目录：

- 默认位于原始 `.docx` 同级。
- 默认目录名为原始 `.docx` 去掉扩展名后的文件名。
- 目录已存在时顺延为 `<文件名>_2`、`<文件名>_3`。
- 所有中间产物写入本次运行目录。
- 目录不可写时返回运行级 issue，不改写到其他目录。

## 模板和 schema

`report_generator` 通过 `neolyst` skill 获取运行时模板。

输入给 `neolyst` 的关键上下文：

- `report_type`
- 报告语言
- 下载目标目录

报告语言的判断规则应在 spec 实现阶段明确。若无法稳定判断语言，生成 issue，要求用户明确语言，不猜测模板。

获取结果必须包含：

- `template.docx`
- `schema.yaml`

缺少任一文件时停止并生成 issue。

## schema 处理

`report_generator` 是唯一读取完整 schema 的入口。

必须检查：

- schema 可解析。
- 每个字段都有 `type`。
- 每个字段都有 `source`。
- 字段名全局唯一。
- `source` 仅使用当前链路支持的处理方。

当前支持的 source：

- `report`
- `market_data`

不支持的 source 进入 issue，不静默跳过。

## source 分组

`report_generator` 按 `source` 拆分字段子集：

- `source: report` 字段交给 `report_extractor`。
- `source: market_data` 字段交给 `market_refresh`。

字段子集只包含子 skill 需要看到的字段。子 skill 不读取完整 schema，也不负责全局编排。

## 跨 skill 协作边界

`report_generator` 是组织流程的 skill，不是数据处理 skill。它的核心职责是在 SKILL.md 的 workflow 里编排其他 skill 的调用顺序，而不是用 Python 代码做流程控制。

原则：

- **流程编排写在 SKILL.md 的 workflow 里**，由 agent 按步骤执行。
- **Python 代码只做本 skill 内部的确定性工作**，例如 schema 校验、source 分组、results 合并、elements.yaml 写入。这些逻辑不依赖外部 skill，不涉及语义判断。
- **不用 Python 代码调用其他 skill**，无论是 import 还是 subprocess。调用 `neolyst`、`report_extractor`、`market_refresh` 的步骤全部写在 SKILL.md workflow 里，由 agent 直接执行对应 skill 的 CLI 命令。
- **不用 Python 代码做 agent 该做的事**，例如判断语言、处理非结构化输出、决定下一步怎么推进。

`report_generator` 的 Python 脚本不得导入或调用：

- `skills/report_extractor/scripts/...`
- `skills/market_refresh/scripts/...`
- `skills/report_composer/scripts/...`
- `skills/neolyst/scripts/...`

skill 之间只能由 agent 按对应 `SKILL.md` 触发，并传递字段数据、文件路径和必要上下文。

## 子 skill 输入

### report_extractor

传递：

- 原始 `.docx` 路径。
- `source: report` 子集 schema。
- `template.docx` 路径。
- fragment 输出目录。

返回：

- `results`
- `issues`

### market_refresh

传递：

- `source: market_data` 子集 schema。
- `ticker`。
- 历史推荐数据。
- 图表输出目录。

返回：

- `results`
- `issues`

`ticker` 应来自已稳定获得的字段结果。若调用 `market_refresh` 前无法稳定获得 ticker，则生成 issue，不猜测 ticker。

## results 汇总

子 skill 的返回结构固定为：

```json
{"results": {}, "issues": []}
```

`report_generator` 合并 `results` 时必须检查：

- result key 必须来自完整 schema。
- result key 不得重复写入不同值。
- result 值必须符合字段 `type` 的基本形态。
- fragment 和 image 路径存在。

冲突或非法结果进入 issue。

## issues 处理

任一子 skill 返回 `issues` 时，`report_generator core` 停止。

停止时写入：

- `report_extractor_result.json`
- `market_refresh_result.json`
- `issues.json`

可以写入 `partial_elements.yaml`，但它必须明确是未完成产物，不能被下游当成正式 `elements.yaml`。

有 issues 时不生成正式 `elements.yaml`，不调用 composer，不生成 Word，不进入 PDF 或 Neolyst。

本 spec 不设计人工补值、重试、字段覆盖或多轮确认。后续如需要，可另开 spec。

## elements.yaml 生成

只有全部 issues 清空后，才在本次运行目录生成正式 `elements.yaml` 文件。

`elements.yaml` 规则：

- 只包含 schema 中定义的字段。
- 字段名和 schema 保持一致。
- `type: string` 字段写最终展示值。
- `type: fragment` 字段写片段文件路径。
- `type: image` 字段写图片文件路径。
- 不写 `source`、`type`、`required`、`issues` 或运行状态。

生成前必须确认 required 字段都有稳定值。optional 字段按 schema 允许缺失或空值。

## 旧代码使用原则

旧 `report_maker` 只能作为反例和局部技术素材。

不得迁移：

- 字段别名表。
- 按字段名提取字段。
- 默认摘要、正文、英文摘要、附录识别规则。
- 找不到边界时静默 fallback。
- 旧 workflow 的整体流程。

可以参考：

- 运行目录和文件命名的用户体验。
- Word 结构检查思路。
- 测试 fixture 的组织方式。

## 测试

测试应覆盖：

- 运行目录不存在时创建成功。
- 运行目录重名时顺延。
- 运行目录不可写时生成 issue。
- schema 字段名重复失败。
- 不支持的 source 生成 issue。
- `source` 分组正确。
- 子 skill results 正确汇总。
- 子 skill issues 导致停止。
- result key 不在 schema 中时生成 issue。
- fragment/image 路径不存在时生成 issue。
- 无 issues 时在本次运行目录生成正式 `elements.yaml` 文件。
- 有 issues 时不生成正式 `elements.yaml`。
- 代码没有跨 skill Python import。

测试样本和测试结果文件只放在 `skills/report_generator/tests/`。

## 后续影响

如果本 spec 确认并实现，后续可考虑把下面长期决策补入 `docs/project`：

- `report_generator core` 有 issues 即停止。
- 正式 `elements.yaml` 文件只在 issues 清空后生成，并保存在本次运行目录。
- skill 间协作不通过 Python 脚本互调。
