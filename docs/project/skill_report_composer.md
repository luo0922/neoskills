# report_composer

## 1. 它做什么

`report_composer` 只做一件事：按 schema 的字段 `type`，把已经准备好的字段内容写进 Word 模板。

它不关心字段来源，也不决定字段取值。这些事由 `report_generator` 处理。调用 `report_composer` 时，所有字段都已经整理进完整的 `elements.yaml`。

Word 合成必须是确定性的脚本流程，一次调用完成最终 Word 输出。`SKILL.md` 只说明触发条件、输入输出和验收检查，不负责逐字段拼接，也不让 LLM 控制合成过程。

## 2. 输入

`report_composer` 接收三个内容输入：

- `template.docx`：要写入的 Word 模板
- `schema.yaml`：同一模板对应的字段规则
- `elements.yaml` 文件路径：最终要进入模板的字段内容

`report_composer` 还接收一个输出路径参数，用来确定最终 Word 写到哪里。

`schema.yaml` 提供字段集合和字段 `type`。`elements.yaml` 只提供字段最终值，其中已经包含 `string` 字段的最终展示值、`fragment` 文件路径和 `image` 文件路径。

`report_composer` 不从字段名或字段值形态猜测类型。

## 3. 输出

`report_composer` 按调用方传入的输出路径写出最终 Word，并返回最终 Word 文件路径。

它不生成 PDF。最终 PDF 由 `report_generator` 基于最终 Word 生成。

## 4. 字段怎么写进模板

`report_composer` 只看字段的 `type`：

- `string`：占位符替换
- `fragment`：插入 Word 片段
- `image`：插入图片

它不按 `source` 分配字段，也不按字段来源写分支。

它不得按字段名写分支，也不得使用固定 marker 常量处理特定字段。`fragment` 和 `image` 字段也使用同名占位符定位写入位置。

## 5. fragment 处理

`report_composer` 把 fragment docx 嵌入到模板中对应占位符的位置。

- 占位符必须独立成段，或独立位于某个表格 cell 内
- 占位符前后可以有模板文字或标签，模板文字与 fragment 内容并存
- fragment 内的段落、表格、图片、chart、样式、编号一并导入
- 最终文档的页眉、页脚、纸张、页边距、版心一律以模板为准

`report_composer` 不判断 fragment 的起止边界。边界是否正确，是 `report_extractor` 的职责。

具体的渲染机制（依赖的库、占位符替换、chart 关系如何复制）见 [template_pipeline.md](./template_pipeline.md)。

## 6. 不负责

这些事不属于 `report_composer`：

- 读取完整 schema 并按 `source` 分配字段
- 从原始报告里提取字段
- 刷新市场数据
- 决定字段覆盖顺序
- 生成最终 PDF

## 7. 参考文档

- [skill_overview.md](./skill_overview.md)：定义报告生成流程的共享规则。
- [skill_report_generator.md](./skill_report_generator.md)：定义 `elements.yaml` 怎么生成，以及 PDF 怎么生成。
- [skill_report_extractor.md](./skill_report_extractor.md)：定义 `fragment` 字段怎么切出来。
- [skill_market_refresh.md](./skill_market_refresh.md)：定义文本字段和图表图片怎么生成。
