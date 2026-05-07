# report_composer 设计

## 背景

`report_composer` 是报告生成链路里的 Word 合成 skill。

上游已经在本次运行目录写出正式 `elements.yaml` 文件。`elements.yaml` 只保存字段最终值，不保存字段类型和运行状态。字段类型来自同一次运行下载的 `schema.yaml`。

旧 `skills/report_maker` 的合成实现混入了字段提取、市场图表、模板特定 marker、分析师上下文、语言判断和后处理。本次不能把旧流程迁移为新 composer，只能参考其中少量 Word XML 技术。

## 目标

- 新建 `skills/report_composer/`。
- 接收 `template.docx` 路径、`schema.yaml` 路径、`elements.yaml` 路径和 `output_docx_path`。
- 一次性生成最终 Word 文件。
- 只按 schema 字段的 `type` 处理字段。
- 支持 `string`、`fragment` 和 `image` 三类字段。
- 合成后校验模板中没有残留占位符。
- 对外返回最终 Word 路径。

## 不做

- 不提取原始报告字段。
- 不刷新市场数据。
- 不生成图表。
- 不生成 PDF。
- 不调用 `neolyst`。
- 不判断报告流程是否继续。
- 不跨 skill import 或调用其他 skill 的 Python 脚本。
- 不把旧 `report_maker` 当成可迁移实现。

## 输入与输出

输入路径：

- `template.docx`：运行时模板文件路径。
- `schema.yaml`：同一模板对应的字段契约文件路径。
- `elements.yaml`：字段最终值文件路径。

输出参数：

- `output_docx_path`：最终 Word 写入路径，由调用方决定。

输出结果：

- 成功时返回最终 Word 路径。
- 失败时返回明确错误，不生成看似成功的 Word。

`schema.yaml` 文件负责提供字段集合和 `type`。`elements.yaml` 文件负责提供字段值。composer 不接收内存里的完整 elements 对象，也不从字段名或值形态猜测字段类型。

## 执行方式

合成必须是确定性脚本流程。

`report_composer` 对外提供一个主入口，例如：

```text
compose_report(template_path, schema_path, elements_path, output_docx_path) -> Path
```

主入口一次完成：

1. 读取 schema 和 elements。
2. 校验字段集合。
3. 修复 Word run 拆分导致的占位符断裂。
4. 替换 `type: string` 字段。
5. 插入 `type: fragment` 字段。
6. 插入 `type: image` 字段。
7. 写出最终 Word。
8. 校验无残留占位符。

内部可以拆成小函数。过程控制不得交给 LLM，也不得靠 `SKILL.md` 逐字段拼接。`SKILL.md` 只说明触发条件、输入输出、CLI/API 用法和验收检查。

## 字段处理规则

composer 只按 schema 的 `type` 分派：

- `string`：替换模板中的同名占位符。
- `fragment`：把 `elements[field]` 指向的 Word 片段插入同名占位符位置。
- `image`：把 `elements[field]` 指向的图片插入同名占位符位置。

不得按字段名写业务分支，例如：

- `abstract`
- `body`
- `english_summary`
- `relative_chart`
- `recommendation_chart`
- `ticker`
- `company`

分析师槽位 `a1_*` 到 `a8_*` 在 composer 中只是普通 `string` 字段。composer 不解释分析师业务含义，不复制分析师认证段落，不根据分析师数量改模板结构。

## 占位符规则

占位符由字段名确定，例如 `{{ company }}` 或模板引擎支持的等价写法。

`fragment` 和 `image` 也使用同名占位符定位插入位置。composer 不使用固定 marker 常量，例如 `BODY_MARKER` 或 `RELATIVE_CHART_MARKER`。

Word 可能把占位符拆到多个 run 中。composer 可以修复这种结构问题，但修复逻辑必须字段无关。

## 缺失字段规则

schema 字段默认必填。`required: false` 表示可选。

- required 字段在 elements 中缺失：失败。
- required 字段值为空：失败，除非 schema 明确允许空值。
- optional 字段缺失或为空：跳过对应写入，并移除或清空对应占位符。
- elements 中存在 schema 外字段：失败。

这条规则只针对模板合成输入，不替代上游字段提取和市场数据生成的 `issues` 处理。

## fragment 规则

`type: fragment` 的值必须是可读 `.docx` 文件路径。

插入时保留 fragment 的段落、表格、嵌套表格、图片关系和必要的节属性。实现可以参考旧代码里的 deepcopy、media 复制和 sectPr 保留方法，但必须重写为字段无关逻辑。

找不到占位符、片段文件不存在、片段无法读取或插入后文档损坏时，直接失败。

## image 规则

`type: image` 的值必须是可读图片文件路径。

图片插入位置由同名占位符决定。图片尺寸策略应由通用规则或 schema 后续扩展决定，不能按 `relative_chart`、`recommendation_chart` 等字段名写死。

找不到占位符、图片文件不存在或图片无法插入时，直接失败。

## 错误处理

下列情况必须失败：

- `template.docx` 不存在或无法读取。
- `schema.yaml` 不存在或无法解析。
- `elements.yaml` 不存在或无法解析。
- schema 字段名重复。
- required schema 字段在 elements 中缺失。
- elements 中存在 schema 外字段。
- 字段 `type` 不是 `string`、`fragment` 或 `image`。
- required 字段无法写入模板。
- fragment 或 image 文件不存在。
- 合成后仍存在未处理占位符。

失败信息必须指出字段名、问题和建议处理方向。

## 旧代码使用原则

旧 `skills/report_maker` 只能作为反例和局部 Word XML 技术参考。

可以参考的技术点：

- Word run 拆分占位符修复。
- XML deepcopy 保留格式。
- fragment 插入时的 media 复制。
- sectPr 保留和恢复。
- 嵌套表格遍历。

不得迁移的内容：

- 字段别名表。
- 固定 marker 常量。
- 默认摘要、正文、英文摘要、附录锚点。
- 图表生成。
- yfinance 补字段。
- 旧 `renderer.py` 的整体流程。
- 按具体字段名写的业务分支。

## 测试

测试应覆盖：

- `string` 占位符替换。
- Word run 拆分占位符替换。
- `fragment` 插入。
- `image` 插入。
- optional 字段缺失。
- required 字段缺失。
- schema 外字段失败。
- fragment 文件不存在失败。
- image 文件不存在失败。
- 合成后无残留占位符。
- 代码中没有字段名专属处理路径。

测试样本和测试结果文件只放在 `skills/report_composer/tests/`。

## 后续影响

如果本 spec 确认并实现，后续可考虑把下面长期决策补入 `docs/project`：

- `report_composer` 需要同时读取 `schema.yaml` 文件路径和 `elements.yaml` 文件路径。
- `report_composer` 是确定性脚本合成 skill。
- composer 只能按 `type` 分派，不按字段名分派。
