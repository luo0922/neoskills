# report_extractor

## 1. 定位

`report_extractor` 只处理 `source: report`。

它负责两件事：

1. 从原始报告里提取 `source: report` 的字符串字段
2. 从原始报告里切出 `source: report` 的 `fragment` 字段

它不判断流程是否继续，也不组装完整字段总表。

## 2. 处理范围

它只处理下面两类字段：

- `type: string`
- `type: fragment`

它不处理 `source: market_data` 字段，也不处理 `type: image` 字段。

## 3. 输入

输入固定为：

- 原始报告 `.docx` 路径
- `source: report` 子集 schema
- `template.docx` 路径
- fragment 输出目录

输入约束：

- schema 只包含当前子 skill 需要处理的字段。
- `template.docx` 只是定位辅助输入，不是输出模板。

## 4. 输出

统一返回值契约以 [skill_overview.md](./skill_overview.md) 为准。

`report_extractor` 的返回值示意：

```json
{
  "results": {
    "ticker": "2507.HK",
    "body": "fragments/body.docx"
  },
  "issues": [
    {
      "field": "english_summary",
      "problem": "没法确定英文摘要的起止位置",
      "suggestion": "请确认英文摘要从哪一段开始，到哪一段结束"
    }
  ]
}
```

输出约束：

- `results` 只包含 `source: report` 中已经稳定提取出的字段。
- `type: string` 字段在 `results` 中写入最终文本值。
- `type: fragment` 字段在 `results` 中写入片段文件路径。
- 拿不准的字段不写入 `results`，直接写入 `issues`。

## 5. schema 和 `template.docx` 在这里分别做什么

### 5.1 schema 的作用

在 schema 里，`report_extractor` 只看这四个属性：

- `type`：决定字段按 `string` 提取，还是按 `fragment` 拆分
- `description`：帮助理解字段语义
- `example`：帮助判断结果格式
- `prompt`：提供字段位置、特征和边界线索

### 5.2 `template.docx` 的作用

`template.docx` 只是定位辅助输入。

它主要提供三类信息：

- 模板表格布局
- 标签和占位符位置
- `fragment` 的边界线索

`report_extractor` 用这些信息回到原始报告里找字段和切片段。它不把 `template.docx` 当输出模板，也不负责模板渲染。

## 6. `string` 字段规则

### 6.1 基本原则

字符串字段只在“已经稳定提取到最终值”时写入 `results`。

### 6.2 成功条件

字符串字段只有同时满足下面三个条件，才算成功：

- 定位来源明确
- 最终值符合字段预期格式
- 不依赖跨字段猜测

### 6.3 进入 `issues` 的情况

只要出现下面任一情况，就写入 `issues`：

- 无法定位
- 定位到多个候选，且无法唯一化
- 定位到了值，但格式与字段约束冲突，且无法无损修正

## 7. `fragment` 字段规则

### 7.1 成功标准

所有 `fragment` 字段都必须同时满足：

- 起始边界可定位
- 结束边界可定位
- 起止顺序合法
- 输出文件存在
- 输出 docx 文本内容非空

成功标准对所有 `fragment` 字段一致，无论字段属于摘要、正文还是英文摘要。

### 7.2 什么才算合法边界

边界只能建立在能落到文档结构元素的锚点上，比如：

- 段落文本
- 表格文本
- 章节标题
- appendix 或 disclosure 标记

下面三种情况都不允许：

- 只返回自然语言解释，不落到具体元素
- 找到多个候选后静默选第一个
- 找不到结束边界时，默认拿文档末尾冒充成功

### 7.3 fragment 产物形态

fragment 是独立可打开的 docx 文件，包含原段落、原表格、原图片、原 chart 关系，但不包含分节符段落、不包含节属性。最终文档的页眉、页脚、纸张、页边距由模板提供。

切片如何执行（容器定位、锚点四元组、整包复制策略）见 [template_pipeline.md](./template_pipeline.md)。

### 7.4 切片找不到时的兜底

模板锚点在原报告里精确匹配失败、命中多处或切片产物明显异常时，`report_extractor` 不会立刻写 issue，而是降级让上层 LLM 看 schema `prompt` 重新给锚点，再用同一套切片函数重切。降级仍失败时才写 issue。

降级流程的具体协议见 [template_pipeline.md](./template_pipeline.md) 的"降级模型"章节。

## 8. 参考文档

- [skill_overview.md](./skill_overview.md)：定义 report 链路的共享边界，以及 `report_extractor` 必须遵守的统一返回值契约。
- [skill_report_generator.md](./skill_report_generator.md)：定义 `report_extractor` 的上游调用方式、输入来源和 `issues` 的消费方式。
- [skill_report_composer.md](./skill_report_composer.md)：定义 `fragment` 在下游如何进入模板和最终文档。
- [template_pipeline.md](./template_pipeline.md)：定义切片机制、锚点抽象、降级模型的具体规则。
