# report_generator

## 1. 定位

`report_generator` 是报告生成流程的唯一顶层入口。

它负责：

- 读取完整 schema，并按 `source` 分配字段。
- 调用子 skill，并处理子 skill 返回的 `issues`。
- 生成完整 `elements.yaml`。
- 调用 `report_composer` 生成最终 Word。
- 基于最终 Word 生成最终 PDF。
- 推进最终输出和提交。

## 2. 目标与原则

`report_generator` 的目标不是把原始报告机械搬运到模板里，而是在可控前提下生成标准化报告。

- 先从原始文档中抽取要素和正文，再组装进模板。这样做的目的，是稳定生成格式统一、字段完整、流程可检查的标准化报告。
- 一类报告的处理应尽量由模板和 schema 完整定义。顶层流程、字段分配、正文切分和模板写入都应围绕这套定义运行，避免为单篇报告写特殊拆分逻辑或特殊组装逻辑。
- 初期正文处理优先保留原报告的视觉效果。只要不破坏标准化目标，正文、摘要等片段应尽量保持原有排版、图表和阅读体验，避免合成后的报告明显失真。

这三条原则同时约束 `report_generator` 及其下游子 skill：既要标准化，也要减少按个案定制，还要在现阶段尽量保真。

## 3. 输入

- 原始 `.docx` 路径
- `report_type`

## 4. 路径

- `report_generator` 为每次运行创建独立目录。
- 默认目录位于原始 `.docx` 同级。
- 默认目录名使用原始 `.docx` 去掉扩展名后的文件名。
- 目录已存在时，直接删除并重建同名目录。
- 中间产物和最终产物都写入这个目录。
- 目录不可写时，返回 `issue`，不改写到其他目录。

## 5. 主流程

- 接收 `report_type`、原始 `.docx` 路径、模型文件（excel，可选）路径。
- 先创建运行目录。
- 根据 `report_type` 和原始 `.docx` 识别出的语言，调用 `neolyst` 下载运行时模板和 `schema.yaml`。
- 校验原始 `.docx` 和模型文件。
- 读取完整 `schema.yaml`。
- 检查字段名是否全局唯一。
- 按 `source` 分配字段。
- 调用 `report_extractor` 处理 `source: report`。
- 从 `report_extractor` 结果读取 `ticker`。
- `ticker` 非空时，调用 `neolyst` 查询 coverage。
- `ticker` 非空时，调用 `neolyst` 按 coverage 取历史评级。
- `ticker` 非空时，调用 `market_refresh` 处理 `source: market_data`。
- 读取各子 skill 返回的 `results` 和 `issues`。
- 汇总已经拿到的 `results`。
- 若存在 `issues`，则对话询问用户这些字段的值。
- 生成完整 `elements.yaml`。
- 调用 `report_composer` 生成最终 Word。
- 基于最终 Word 调用 `word2pdf` 生成最终 PDF。
- 调用 `neolyst` 校验分析师。
- 询问用户 `contact person` 的 email。
- 从 `abstract` 中总结 `investment_thesis`，要求：字数 150 以内，开头简明扼要说明观点，主要突出新的变化。
- 调用 `neolyst` 保存报告。
- 调用 `neolyst` 上传最终 Word 和最终 PDF。
- 模型文件存在时，调用 `neolyst` 上传模型文件。
- 调用 `neolyst` 提交报告。
- 向用户明确给出 `elements.yaml`、最终 Word 和最终 PDF 的路径。

## 6. 子 skill 返回内容处理

子 skill 的统一返回内容规则以 [skill_overview.md](/C:/_code/neoskills/docs/project/skill_overview.md) 为准。

- `report_generator` 读取各子 skill 的 `results`。
- `report_generator` 把所有 `results` 汇总为最终字段名和值。
- `report_generator` 读取各子 skill 的 `issues`。
- 任一子 skill 返回 `issues` 时，`report_generator` 停止当前步骤，继续处理这些事项。
- 所有 `issues` 清空后，`report_generator` 才继续生成 `elements.yaml` 和推进后续流程。

## 7. 调用哪些 skill

### `report_extractor`

- 输入：原始 `.docx` 文件路径、分给 `report_extractor` 的 `source: report` schema、`template.docx` 文件路径
- 输出：`source: report` 字段的 `results` 和 `issues`

### `market_refresh`

- 输入：分给 `market_refresh` 的 `source: market_data` schema、`ticker`、历史评级上下文和输出目录
- 输出：`source: market_data` 字段的 `results` 和 `issues`
- 仅当 `ticker` 非空时调用

### `report_composer`

- 输入：`template.docx` 文件路径、`schema.yaml` 文件路径、`elements.yaml` 文件路径、最终 Word 输出路径
- 输出：最终 Word 路径

### `neolyst`

- 解析并下载实际使用的模板。
- 校验分析师。遍历 `elements.yaml` 中 `a1` ~ `a8` 槽位的邮箱，对每个非空邮箱查询 analyst 表，确认存在且 `is_active=True`。失败时停止并返回 issue。
- `ticker` 非空时查询 coverage。按 `ticker` 和第一作者邮箱调用 `resolve_coverage`，获取 `coverage_id`。未命中时不阻塞，由用户决策是否创建。
- `ticker` 非空时按 coverage 取历史评级；失败或空结果不阻塞，写空历史数据继续。
- 保存报告。
- 上传最终 Word 和最终 PDF。
- 模型文件存在时上传模型文件。
- 调用 `submit_report` 提交报告。`submit_report` 内部执行提交前校验，`report_generator` 不单独调用 `validate_report`。
- 模板解析、分析师校验、coverage 查询、历史评级查询、保存报告、上传文件和提交都直接通过 `neolyst` 完成。

## 8. `elements.yaml`

- `report_generator` 统一生成完整 `elements.yaml`。
- `elements.yaml` 只包含 schema 中定义的字段。
- `type: string` 字段写入最终展示值。
- `type: fragment` 字段写入片段文件路径。
- `type: image` 字段写入图片文件路径。

## 9. schema 属性透传

`report_generator` 不解释 `fragment_mode`，但必须在拆分 `report_schema.yaml`、生成 `market_schema.yaml` 和调用 `report_composer` 时保留 schema 字段定义中的原始属性。`fragment_mode` 的执行语义由 `report_extractor` 和 `report_composer` 负责。

## 10. 不负责

- `source: report` 字段提取细节
- `source: market_data` 字段生成细节
- docx 合成细节

## 11. 参考文档

- [skill_overview.md](/C:/_code/neoskills/docs/project/skill_overview.md)：定义 skill 功能职责、共用规则和子 skill 返回内容规则。
- [skill_report_extractor.md](/C:/_code/neoskills/docs/project/skill_report_extractor.md)：定义 `source: report` 字段的提取规则，以及 `fragment` 的切分规则。
- [skill_market_refresh.md](/C:/_code/neoskills/docs/project/skill_market_refresh.md)：定义 `source: market_data` 字段的生成规则和图表规则。
- [skill_report_composer.md](/C:/_code/neoskills/docs/project/skill_report_composer.md)：定义完整 `elements.yaml` 如何写入模板，以及最终 Word 如何输出。
