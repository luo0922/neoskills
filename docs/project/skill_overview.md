# Skill 总览

## 定位

本文档介绍项目内 skill 承载的功能、职责边界、协作关系和共用规则。
单个 skill 的详细规则写在对应 `skill_*.md`；报告模板 schema 字段规则写在 `template_schema.md`。

## 全局协作规则

- skill 是稳定业务能力入口，不是 Python 库。
- 顶层 skill 负责安排和推进流程；子 skill 负责自己的字段、文件或业务能力。
- 顶层 skill 决定流程继续、补齐、重试或终止。
- 子 skill 返回已经拿到的结果和需要调用方处理的事项。
- skill 之间的协作必须通过 skill 提示词触发。
- Python 代码不得跨 skill 目录直接 `import`，也不得把其他 skill 当库调用。
- skill 之间只传字段数据、文件路径和必要上下文。

## Skill 功能职责

本节只写每个 skill 的功能和职责边界。详细流程、接口和实现规则写在对应文档。

### `report_generator`

`report_generator` 是报告生成流程的唯一顶层入口。

`report_generator` 负责推进报告生成流程：获取模板和 schema、分配字段、汇总结果、生成 `elements.yaml`、生成 Word、生成 PDF，并调用 `neolyst` 保存和提交。

### `report_extractor`

`report_extractor` 处理 `source: report` 字段。

负责：

- 从原始报告提取普通字段。
- 切分 `abstract`、`body`、`english_summary` 等 fragment。

### `market_refresh`

`market_refresh` 处理 `source: market_data` 字段。

负责：

- 生成 `report_date`。
- 刷新价格、市值、52 周高低点等字段。
- 生成图表字段。
- 用本次获取的市场数据覆盖原始报告中的同名字段。

### `report_composer`

`report_composer` 是 Word 合成 skill。

负责：

- 按 schema 的 `type` 将 `elements.yaml` 写入模板。
- 替换 `string` 字段占位符。
- 插入 `fragment` Word 片段。
- 插入 `image` 图片。
- 输出最终 Word。
- 保留模板内置 appendix。

### `word2pdf`

`word2pdf` 是 Word 转 PDF skill。

负责：

- 通过 `http://convert-pdf.opendeip.ai` 把 `.doc` 或 `.docx` 转成 PDF。
- 接收输入 Word 路径和输出 PDF 路径，或输出目录。
- 输出目录存在时，生成与输入同名的 `.pdf`。
- 失败时返回调用方可见的错误信息。

### `neolyst`

`neolyst` 是 Neolyst 业务入口 skill。

负责：

- 对外提供稳定的 Neolyst 业务接口。
- 处理认证、文件上传、参数整理和服务端接口调用。
- 供用户直接调用，也供 `report_generator` 等上层 skill 调用。
- 在报告生成流程中，解析并下载运行时模板，保存 draft，上传最终 Word 和最终 PDF，并调用 `submit_report` 提交报告。

## 报告 schema 使用方式

schema 的字段定义和写法规则见 `template_schema.md`。

各 skill 使用 schema 的方式如下：

- `report_generator` 读取完整 schema，检查字段名全局唯一，并按 `source` 分配字段。
- `report_extractor` 接收分给自己的 `source: report` 字段，按 schema 识别字段和片段文件边界。
- `market_refresh` 接收分给自己的 `source: market_data` 字段，按 schema 生成市场字段和图表字段。
- `report_composer` 接收完整 schema 和完整 `elements.yaml`，按 schema 把内容写进模板。
- 子 skill 只接收分给自己的字段。
- 各 skill 只能按 schema 和分给自己的字段处理字段，不得按具体字段名写特殊处理。

## 报告字段处理 skill 返回内容规则

`report_extractor` 和 `market_refresh` 返回同一结构。后续新增同类报告字段处理 skill，也沿用这套结构。

```json
{
  "results": {
    "ticker": "2507.HK",
    "body": "C:/runs/report_01/body.docx"
  },
  "issues": [
    {
      "field": "english_summary",
      "problem": "没法确定英文摘要的起止位置",
      "suggestion": "请确认英文摘要从哪一段开始，到哪一段结束"
    },
    {
      "problem": "输出目录不可写",
      "suggestion": "请更换输出目录，或检查当前目录权限"
    }
  ]
}
```

### `results`

- `results` 存放已经确认、可以直接使用的最终值。
- `results` 的键直接使用字段名。
- `results` 只包含本次已经得到的字段。
- `type: string` 字段在 `results` 中写入最终展示值。
- `type: fragment` 字段在 `results` 中写入片段文件路径。
- `type: image` 字段在 `results` 中写入图片文件路径。

### `issues`

- `issues` 存放需要调用方处理的事项。
- `issues` 中，`problem` 和 `suggestion` 必填。
- `issues` 涉及具体字段时写 `field`；整次运行的问题可以不写 `field`。
- `issues` 既可以表达真正的错误，也可以表达需要确认或选择的事项。
- 候选项、背景和必要上下文直接写在 `problem` 中。

## 文档归属

- `skill_overview.md` 负责项目级 skill 功能职责、跨 skill 协作规则、共用规则和报告字段处理 skill 返回内容规则。
- `template_schema.md` 负责报告模板 schema 字段规则。
- `skill_report_generator.md` 写报告生成入口的输入、路径、主流程、PDF 生成，以及如何处理子 skill 返回内容。
- `skill_report_extractor.md` 写 `source: report` 字段提取和 `fragment` 切分规则。
- `skill_market_refresh.md` 写 `source: market_data` 字段生成规则。
- `skill_report_composer.md` 写模板写入和最终 Word 输出规则。
- `skill_neolyst.md` 写 `neolyst` skill 的业务边界。
- `word2pdf` 的运行规则写在 `skills/word2pdf/SKILL.md`，项目文档只记录其职责边界。
- 参考文档和临时文档不得单独定义与本文档冲突的返回内容结构。

## 尚未归属到 skill 的业务能力

- 文件齐全性检查
- 文件名相似度检查
- Model 一致性检查
- Coverage 关联检查
- SFC 牌照查询与填充
- StockList 合规检查
- 报告标题自动生成
- RQC/首席审批
- 报告审批（自动初筛）
- 输出的word，pdf文件名格式化
