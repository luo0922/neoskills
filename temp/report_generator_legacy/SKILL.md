---
name: report_generator
description: 当用户说「生成报告」、「处理研报」、「做研报」、「生成研究报告」并需要从原始 docx 和 report_type 生成 elements.yaml、最终 Word 或最终 PDF 时使用。该 skill 是报告生成链路的顶层入口，负责协调 neolyst、report_extractor、market_refresh、report_composer 和 word2pdf。
---

# report_generator

`report_generator` 负责从原始 `.docx` 和 `report_type` 生成正式 `elements.yaml`，再通过下游 skill 生成最终 Word 和 PDF。

首次使用：在 skill 根目录执行 `uv sync`。所有 `uv run python` 命令从本 skill 根目录执行。

## 职责边界

- 接收原始 `.docx` 路径和 `report_type`。
- 判断报告语言；无法稳定判断时写 issue，不猜测。
- 通过 `neolyst` 获取运行时 `template.docx` 和 `schema.yaml`。
- 创建本次运行目录。
- 读取完整 schema，检查字段定义和 source。
- 按 `source` 拆分 schema。
- 协调 `report_extractor` 处理 `source: report` 字段。
- 通过 `neolyst` 查询 coverage（`ticker` 非空时）。
- 通过 `neolyst` 按 coverage 查询历史评级（`ticker` 非空时）。
- 协调 `market_refresh` 处理 `source: market_data` 字段（`ticker` 非空时）。
- 汇总 `results/issues`。
- 有 issues 时对话询问用户补值，清空后继续。
- 无 issues 时写正式 `elements.yaml`。
- 协调 `report_composer` 基于 `template.docx`、`schema.yaml` 和 `elements.yaml` 生成最终 Word。
- 协调 `word2pdf` 把最终 Word 转成最终 PDF。
- 校验分析师（a1~a8 槽位），通过 `neolyst` 逐邮箱查询。
- 确认 `contact_person` 在分析师列表中。
- 构建 `draft.json` 并通过 `neolyst` 保存、上传和提交报告。
- 向用户汇总全部产物路径、`report_id` 和 issues。

## 输入

- 原始 `.docx` 路径。
- `report_type`：必须通过 neolyst CLI 查询（`uv run python scripts/cli.py exec 'result = client.table("report_type").select("*").eq("is_active", True).order("sort").execute()'`），禁止从文件名猜测。
- 模型文件路径（excel，可选）。

## 工作流

### 1. 创建运行目录

运行：

```bash
uv run python scripts/cli.py create-run-dir --report-docx <原始.docx>
```

成功后从 stdout JSON 读取：

- `run_dir`

如果返回中有 issues，停止。

### 2. 判断语言

根据用户输入、文件名和报告内容判断报告语言。

- 能稳定判断：使用 `zh` 或 `en`。
- 不能稳定判断：写入 issue，要求用户明确语言，停止。

### 3. 通过 neolyst 获取模板

调用 `neolyst` 的模板解析能力，传入：

- `report_type`
- 语言
- 下载目标目录：本次运行目录的父级或本次运行目录

结果必须包含：

- `template.docx`
- `schema.yaml`

缺少任一文件时，写 issue 并停止。

### 4. 处理文件

运行：

```bash
uv run python scripts/cli.py process-files --report-docx <原始.docx> [--model-file <模型文件>]
```

成功后从 stdout JSON 读取：

- `model_file`

如果返回中有 issues，停止。

### 5. 准备 schema 子集

运行：

```bash
uv run python scripts/cli.py prepare-schema --schema <schema.yaml> --run-dir <run_dir>
```

成功后从 stdout JSON 读取：

- `report_schema`
- `market_schema`
- `fragments_dir`
- `charts_dir`

如果返回中有 issues，停止。

### 6. 调用 report_extractor

使用 `report_extractor` 处理 `source: report` 字段。

传入：

- 原始 `.docx` 路径。
- `report_schema`。
- `template.docx` 路径。
- `fragments_dir`。
- result JSON 输出路径：`<run_dir>/report_extractor_result.json`。

返回结构必须是：

```json
{"results": {}, "issues": []}
```

### 7. 获得 ticker

从 `report_extractor_result.json` 的 `results.ticker` 获取。

- 存在且非空：使用它。
- 否则写 issue，不调用 market_refresh，不猜测 ticker。

### 8. 查询 coverage

`ticker` 非空时执行。`ticker` 为空时，跳过本步骤，并写空数组到 `<run_dir>/history.json`。

调用 `neolyst`，传入：
- 操作：coverage-resolve
- ticker：从 `report_extractor_result.json` 的 `results.ticker` 获取
- first-analyst-email：从 `report_extractor_result.json` 的 `results.a1_email` 获取

- 命中唯一：记录 `coverage_id`。
- 未命中（`ok: false`）：写入 issue，`coverage_id` 为 null。**不停止流程**。

### 9. 按 coverage 取历史评级

`ticker` 非空时执行；coverage 未命中或调用失败时也不停止。

调用 `neolyst`，传入：
- 操作：coverage-list-history
- ticker：同步骤 8
- first-analyst-email：同步骤 8

输出格式：

```json
[
  {"report_id": "uuid", "title": "...", "rating": "OUTPERFORM", "target_price": 140, "published_at": "2026-04-09T08:00:00+00:00"}
]
```

将结果转换为 market_refresh 所需的 history JSON 格式，每条保留：

- `date` → 来自 `published_at`
- `rating` → 来自 `rating`
- `price` → 来自该历史日期的收盘价（通过 yfinance 或行情源补查）
- `target` → 来自 `target_price`

写入 `<run_dir>/history.json`。

处理规则：
- 调用失败或返回空数组：写入空数组，不写 issue，不停止流程。
- 转换时缺失必要字段的项跳过。`price` 缺失时，尝试通过 yfinance 按 `published_at` 日期补查；无法补查时跳过该项。

### 10. 调用 market_refresh

调用 `market_refresh`，传入：
- `market_schema`：步骤 5 得到的 `market_schema`
- ticker：步骤 7 得到的 ticker
- 历史推荐数据：`<run_dir>/history.json`（步骤 9 生成，无数据时为 `[]`）
- 输出目录：`charts_dir`
- result JSON 输出路径：`<run_dir>/market_refresh_result.json`

### 11. 收集子 skill 的 issues 并对话处理

汇总 `report_extractor_result.json` 和 `market_refresh_result.json` 中的 `issues`。

对每个 issue，从完整 schema 中查该字段的 `required` 属性：

- **`required: false`**：字段可选，不阻塞流程。从对应 result JSON 的 `issues` 数组中移除此 issue，不要求用户补值。最终 `elements.yaml` 中不写入该字段。
- **未标记 `required` 或 `required: true`**：字段必填。对话询问用户这些字段的值。用户补充后，将值写入对应的 result JSON 文件（覆盖或新增 `results` 中的对应字段，移除对应的 issue）。

确认两个 result JSON 中**必填字段的** `issues` 都为空数组后，才继续下一步 merge。

### 12. 生成 elements.yaml

运行：

```bash
uv run python scripts/cli.py merge --schema <schema.yaml> --run-dir <run_dir> --report-result <run_dir>/report_extractor_result.json --market-result <run_dir>/market_refresh_result.json
```

成功后从 stdout JSON 读取：

- `elements_yaml`：`<run_dir>/elements.yaml`

如果返回码为 `1`，停止。

生成的 `elements.yaml`：
- 只包含 schema 字段和值，不含 `source`、`type`、`required` 或运行状态。
- `type: string` 字段写入最终展示值。
- `type: fragment` 字段写入片段文件路径。
- `type: image` 字段写入图片文件路径。
- `required: false` 且无 result 的字段不写入。

schema 子集必须保留字段原始属性，包括 `fragment_mode`。不得只保留 `type`、`source`、`prompt`。

### 13. 从 elements.yaml 获取标题

从 `<run_dir>/elements.yaml` 读取 `title` 字段。

- title 存在且非空：使用 sanitize 后的安全文件名。
- title 为空或不存在：写入 issue，回退使用 `final.docx` / `final.pdf`。

### 14. 规划本地产物路径

运行：

```bash
uv run python scripts/cli.py artifacts-plan --run-dir <run_dir> --title "<sanitized_title>"
```

若 title 为空，不带 `--title`：

```bash
uv run python scripts/cli.py artifacts-plan --run-dir <run_dir>
```

成功后从 stdout JSON 读取以报告标题命名的产物路径：

- `template_docx`
- `schema_yaml`
- `elements_yaml`
- `final_docx`（文件名由报告标题 sanitize 而来，如 `2025年年报点评_西锐飞机.docx`）
- `final_pdf`（同上，`.pdf` 后缀）
- `title_source`（仅当 `--title` 提供时）

如果返回码为 `1` 或有 issues，运行：

```bash
uv run python scripts/cli.py artifacts-failure --failed-step artifacts-plan --reason "<错误摘要>" --suggestion "检查 template.docx、schema.yaml 和 elements.yaml 是否都在运行目录中。" --elements-yaml <elements_yaml>
```

然后停止，并向用户返回已有产物和 issues。

### 15. 调用 report_composer 生成最终 Word

使用 `report_composer` skill，传入：

- `template_docx`
- `schema_yaml`
- `elements_yaml`
- `output_docx_path`：`final_docx`

`report_generator` 不在 Python 中 import 或 subprocess `report_composer`。如果 composer 失败，运行：

```bash
uv run python scripts/cli.py artifacts-failure --failed-step report_composer --reason "<错误摘要>" --suggestion "检查失败字段、模板占位符和 elements.yaml。" --elements-yaml <elements_yaml>
```

然后停止。

### 16. 调用 word2pdf 生成最终 PDF

调用 `word2pdf`，传入：
- 输入 Word：`final_docx`
- 输出 PDF：`final_pdf`

如果 PDF 转换失败，运行：

```bash
uv run python scripts/cli.py artifacts-failure --failed-step word2pdf --reason "<错误摘要>" --suggestion "检查 Word 转 PDF 服务和最终 Word 文件。" --elements-yaml <elements_yaml> --final-docx <final_docx>
```

然后停止。

### 17. 记录本地产物结果

Word 和 PDF 都生成后，运行：

```bash
uv run python scripts/cli.py artifacts-success --elements-yaml <elements_yaml> --final-docx <final_docx> --final-pdf <final_pdf>
```

如果返回码为 `1` 或有 issues，停止。

### 18. 校验分析师

从 `elements_yaml` 读取 `a1_email` ~ `a8_email` 字段。对每个非空值，调用 `neolyst`，传入：
- 操作：analyst-resolve-by-email
- email：当前迭代的分析师邮箱

- 成功时记录 `analyst_email` 和 `author_order`（`a1` → 1, ..., `a8` → 8）。
- 失败时（`ok: false`）写入 issue，停止。不要尝试用其他邮箱绕过。

所有邮箱校验通过后，构建 analysts 列表（按 `author_order` 升序）。

### 19. 询问 contact_person

对话询问用户 contact person 的 email。

- 用户提供后，校验该 email（大小写不敏感匹配）是否在 a1~a8 的邮箱列表中。
- 不在列表中时告知用户，要求重新提供。
- 用户确认后记录 `contact_person`。

### 20. 从 abstract 总结 investment_thesis

从 `<run_dir>/elements.yaml` 读取 `abstract` 字段。

- `abstract` 存在且非空：总结为 `investment_thesis`。
  - 字数 150 字以内。
  - 开头简明扼要说明观点，主要突出新的变化。
  - 将总结结果写入 `<run_dir>/investment_thesis.txt`。
- `abstract` 为空或不存在：写入 issue（`field: investment_thesis`），不阻塞流程。`investment_thesis` 在 draft.json 中为可选字段。

### 21. 构建 draft.json 并提交 neolyst

**构建 draft.json：**

从 `elements_yaml` + 前置步骤参数拼装 draft.json。字段与 neolyst 接口一致，只写入 elements.yaml 中存在且非空的字段。

必写字段：`title`、`report_type`、`analysts`（步骤 18 构建的列表）。

条件字段：`ticker`、`coverage_id`（步骤 8 命中时）、`rating`、`target_price`、`report_language`、`contact_person`、`investment_thesis`（来自 `<run_dir>/investment_thesis.txt`，文件存在且非空时写入）、`sector_id`、`region_code`。

写入 `<run_dir>/draft.json`。

**执行 neolyst 调用：**

依次调用 `neolyst`，传入：
1. 操作：report-save — draft-json：`<run_dir>/draft.json`
2. 操作：upload-report-files — report-id：上一步返回的 id，report-file：`final_docx`，pdf-file：`final_pdf`
3. 操作：upload-model-file — report-id：同上，model-file：`<model_file>`（`model_file` 非 null 时）
4. 操作：report-submit — report-id：同上

每一步调用失败时：
- 记录 issue（`field`、`problem`、`suggestion`）。
- 停止流程，不执行后续 neolyst 调用。
- 已写入的 issues 汇总到 `<run_dir>/issues.json`。

全部成功时，将 `report_id` 和 `status` 写入 `<run_dir>/submit_result.json`：

```json
{"report_id": "<uuid>", "status": "submitted"}
```

### 21. 汇总返回

向用户明确给出：

- `elements.yaml` 路径
- 最终 Word 路径
- 最终 PDF 路径
- `report_id`（提交成功时）
- `status`（提交成功时）
- 全部 issues（如有）

## 完成检查

- [ ] `elements.yaml` 只包含 schema 字段和值，不含 `source`、`type`、`required` 或运行状态。
- [ ] `draft.json` 只写 elements.yaml 中存在且非空的字段。
- [ ] Python 代码没有 import 或 subprocess 其他 skill。
- [ ] 有 issues 时存在 `issues.json`。
- [ ] 提交成功时存在 `final_docx`、`final_pdf` 和 `submit_result.json`。
