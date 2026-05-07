---
name: report_maker
description: "当用户说生成研报、做研报、处理研报草稿、生成报告、出报告时触发。从原始 docx 与 report_type 出发，协调 neolyst、report_extractor、market_refresh、report_composer、word2pdf 完成完整生成流程，输出 elements.yaml、最终 Word、最终 PDF 与 report_id。用户未明说提交或 PDF 时同样触发。"
---

# report_maker

`report_maker` 是报告生成链路的顶层入口。从原始 `.docx` 与 `report_type` 出发，协调下游 skill 完成完整流程，输出 `elements.yaml`、最终 Word、最终 PDF 和 `report_id`。

> 首次使用：在 skill 根目录执行 `uv sync`。所有 `uv run python` 命令从本 skill 根目录执行。

## 职责边界

- 接收原始 `.docx` 路径和 `report_type`。
- 判断报告语言；无法稳定判断时写 issue，不猜测。
- 通过 `neolyst` 获取运行时 `template.docx` 和 `schema.yaml`。
- 创建本次运行目录。
- 读取完整 schema，按 `source` 拆分。
- 协调 `report_extractor` 处理 `source: report` 字段。
- `ticker` 非空时，通过 `neolyst` 查 coverage、取历史评级，然后协调 `market_refresh` 处理 `source: market_data`。
- 汇总子 skill 的 `results` / `issues`。
- 有 issues 时对话补值，全部清空后写 `elements.yaml`。
- 协调 `report_composer` 生成最终 Word。
- 协调 `word2pdf` 生成最终 PDF。
- 通过 `neolyst` 校验分析师、确认 contact_person、保存草稿、上传文件、提交报告。
- 向用户汇总产物路径与 `report_id`。

## 跨 skill 协作约束

`report_maker` 自身的 Python 代码不得 `import` 或 `subprocess` 其他 skill。下游 skill 的调用全部由本 skill 的 SKILL.md 工作流以语义指令的方式触发，让 LLM 调起对应 skill 完成任务。

## CLI

每条命令对应一个本地确定性步骤。所有命令输出 stdout JSON：

```
{"results": {...}, "issues": []}
```

退出码：`issues` 为空时 `0`，否则 `1`。

| 命令 | 用途 |
|------|------|
| `create-run-dir --report-docx <docx>` | 在原始 docx 同级创建独立运行目录（同名目录已存在则删除重建） |
| `process-files --report-docx <docx> [--model-file <xlsx>]` | 校验原始 docx 与可选模型文件 |
| `prepare-schema --schema <schema.yaml> --run-dir <dir>` | 拆 schema 为 `report_schema.yaml` + `market_schema.yaml`，建 `fragments/` 与 `charts/` |
| `merge --schema <schema.yaml> --run-dir <dir> --report-result <r.json> --market-result <m.json>` | 合并子 skill 输出，校验必填，写 `elements.yaml`；若有 issues 写出 stop 文件并退出 1 |
| `artifacts-plan --run-dir <dir> [--title <title>]` | 规划最终 Word/PDF 路径（title 经 sanitize 后用作文件名） |
| `artifacts-success --elements-yaml <p> --final-docx <p> --final-pdf <p>` | 记录三件最终产物存在 |
| `artifacts-failure --failed-step <step> --reason <r> --suggestion <s> [...]` | 记录某步失败 + 已存在的产物 |

## 输入

- 原始 `.docx` 路径
- `report_type`：以下取值之一，缓存自 neolyst `report_type` 字典表（`is_active=True`）：
  - `company` — 公司深度研究
  - `sector` — 行业深度研究
  - `company_flash` — 公司快讯
  - `sector_flash` — 行业快讯
  - `macro` — 宏观研究
  - `strategy` — 策略研究
  - `quantitative` — 量化研究
  - `bond` — 债券研究

  规则：先按用户口语描述匹配上面的字面值。匹配不上时（如出现新类型）调用 `neolyst` 查询活跃字典表确认，并提醒用户本 SKILL.md 需要补这条。**不得从文件名猜测。**
- 模型文件路径（excel，可选）

## 主流程

下面 22 步是给 LLM 的运行指令。除明确写"运行 `uv run python ...`"的步骤外，其它"调用 X"都是让 LLM 触发对应 skill。每步执行后必须读 stdout JSON 的 `issues`，非空则按指示停止或处理。

### 1. 创建运行目录

```bash
uv run python scripts/cli.py create-run-dir --report-docx <原始.docx>
```

从 `results.run_dir` 取运行目录。`issues` 非空则停止。

### 2. 判断语言

根据用户输入、文件名、报告内容判断语言。

- 能稳定判断：使用 `zh` 或 `en`。
- 不能稳定判断：写 issue 让用户明确语言，停止。

### 3. 通过 neolyst 获取模板

调用 `neolyst`，传 `report_type`、语言、下载目标目录。结果必须含 `template.docx` 与 `schema.yaml`，缺任一文件写 issue 并停止。

### 4. 处理文件

```bash
uv run python scripts/cli.py process-files --report-docx <原始.docx> [--model-file <模型文件>]
```

从 `results.model_file` 取（无模型文件时为 null）。

### 5. 准备 schema 子集

```bash
uv run python scripts/cli.py prepare-schema --schema <schema.yaml> --run-dir <run_dir>
```

从结果取 `report_schema`、`market_schema`、`fragments_dir`、`charts_dir`。

### 6. 调用 report_extractor

调用 `report_extractor` 处理 `source: report`，传：

- 原始 `.docx` 路径
- `report_schema`
- `template.docx` 路径
- `fragments_dir`
- result JSON 输出路径：`<run_dir>/report_extractor_result.json`

输出必须为 `{"results": {}, "issues": []}` 结构。

### 7. 获得 ticker

从 `report_extractor_result.json` 的 `results.ticker` 读取。

- 存在且非空：继续，ticker 将用于步骤 8–10。
- 空或缺失：跳过步骤 8–10，向 `<run_dir>/history.json` 写空数组，继续步骤 11。不猜测 ticker；ticker 若为 required 字段，步骤 12 会捕获缺失。

### 8. 查询 coverage

`ticker` 非空时执行；空时已在步骤 7 处理，直接跳过。

调用 `neolyst`：操作 `coverage-resolve`，传 `ticker` 和 `first-analyst-email`（来自 `results.a1_email`）。

- 命中：记 `coverage_id`。
- 未命中：记 `coverage_id = null`，不停止流程。

### 9. 按 coverage 取历史评级

`ticker` 非空时执行；coverage 未命中或调用失败也不停止。

调用 `neolyst`：操作 `coverage-list-history`，传入 `ticker`、`first-analyst-email`（同步骤 8）。

`coverage-list-history` 输出形如：

```json
[
  {"report_id": "uuid", "title": "...", "rating": "OUTPERFORM", "target_price": 140, "published_at": "2026-04-09T08:00:00+00:00"}
]
```

把每条转换为 market_refresh 所需的 history 结构，写入 `<run_dir>/history.json`。字段映射：

| history.json 字段 | 来源 |
|------------------|------|
| `date`   | 该条的 `published_at` |
| `rating` | 该条的 `rating` |
| `price`  | 该历史日期的收盘价（缺失时通过 yfinance 按 `published_at` 日期补查；仍无法补查则跳过该项） |
| `target` | 该条的 `target_price` |

处理规则：

- 调用失败或返回空数组：写空数组到 `history.json`，不写 issue，继续。
- 转换时缺失必要字段（`published_at` 或 `rating`）的项跳过。

### 10. 调用 market_refresh

`ticker` 非空时执行；空时已在步骤 7 跳过。

调用 `market_refresh`，传：

- `market_schema`
- `ticker`
- `<run_dir>/history.json`
- 输出目录：`charts_dir`
- result JSON 输出路径：`<run_dir>/market_refresh_result.json`

### 11. 收集子 skill 的 issues 并对话处理

汇总两份 result JSON 的 `issues`。对每个 issue 在完整 schema 中查 `required` 属性：

- `required: false`：从对应 result JSON 的 `issues` 中移除该项；最终 elements.yaml 不写入。
- 未标记或 `required: true`：对话询问用户值；用户补充后写入对应 result JSON 的 `results`，并移除对应 issue。

确认两份 result JSON 中**必填字段**的 issues 都为空数组后再继续。

### 12. 生成 elements.yaml

```bash
uv run python scripts/cli.py merge --schema <schema.yaml> --run-dir <run_dir> --report-result <run_dir>/report_extractor_result.json --market-result <run_dir>/market_refresh_result.json
```

退出码 1 表示仍有 issues，停止并回步骤 11 补值后重试。

生成的 `elements.yaml`：

- 只含 schema 字段和值，不含 `source` / `type` / `required` / 运行状态
- `type: string` 字段写最终展示值
- `type: fragment` 字段写片段文件路径
- `type: image` 字段写图片文件路径
- `required: false` 且无值的字段不写入

schema 子集必须保留字段原始属性，包括 `fragment_mode`，不得只保留 `type` / `source` / `prompt`。

### 12a. 计算评级变动

读 `<run_dir>/elements.yaml` 的 `rating`，以及步骤 9 写入的 `<run_dir>/history.json`。

**取上一次评级：**

从 `history.json` 按 `date` 降序，取第一条 `rating` 非 `NON_RATED` 且非空的记录。无可用记录时，上一次评级为"无"。

**查变动矩阵：**

按 `references/rating-change.md` 的变动矩阵，根据上一次评级和本次 `rating` 查表，得到 `rating_change`（中文）和 `rating_change_en`（英文）。

**写入 elements.yaml：**

将 `rating_change` 和 `rating_change_en` 追加写入 `<run_dir>/elements.yaml`。`rating` 为空或不存在时，跳过此步骤。

### 13. 从 elements.yaml 获取标题

读 `<run_dir>/elements.yaml` 的 `title`。

- 存在且非空：用它（下一步会 sanitize）。
- 为空或不存在：写 issue，回退使用 `final.docx` / `final.pdf`。

### 14. 规划本地产物路径

```bash
uv run python scripts/cli.py artifacts-plan --run-dir <run_dir> [--title <title>]
```

从 `results` 读：`template_docx`、`schema_yaml`、`elements_yaml`、`final_docx`、`final_pdf`、`title_source`（仅当 `--title` 提供时）。

`final_docx` 和 `final_pdf` 的文件名由步骤 13 的 title 经 sanitize 而来，例如：`2025年年报点评_西锐飞机.docx`、`2025年年报点评_西锐飞机.pdf`。title 为空时回退到 `final.docx` / `final.pdf`。

失败（退出码 1 或 issues 非空）：

```bash
uv run python scripts/cli.py artifacts-failure --failed-step artifacts-plan --reason "<错误摘要>" --suggestion "检查 template.docx、schema.yaml 和 elements.yaml 是否都在运行目录中。" --elements-yaml <elements_yaml>
```

然后停止，向用户返回已有产物和 issues。

### 15. 调用 report_composer 生成最终 Word

调用 `report_composer`，传：

- `template_docx`
- `schema_yaml`
- `elements_yaml`
- `output_docx_path`：`final_docx`

失败时：

```bash
uv run python scripts/cli.py artifacts-failure --failed-step report_composer --reason "<错误摘要>" --suggestion "检查失败字段、模板占位符和 elements.yaml。" --elements-yaml <elements_yaml>
```

然后停止。

### 16. 调用 word2pdf 生成最终 PDF

调用 `word2pdf`，传：

- 输入 Word：`final_docx`
- 输出 PDF：`final_pdf`

失败时：

```bash
uv run python scripts/cli.py artifacts-failure --failed-step word2pdf --reason "<错误摘要>" --suggestion "检查 Word 转 PDF 服务和最终 Word 文件。" --elements-yaml <elements_yaml> --final-docx <final_docx>
```

然后停止。

### 17. 记录本地产物

```bash
uv run python scripts/cli.py artifacts-success --elements-yaml <elements_yaml> --final-docx <final_docx> --final-pdf <final_pdf>
```

退出码 1 或 issues 非空则停止。

### 18. 校验并补全分析师

读 `elements.yaml` 的 `a1_email` ~ `a8_email`、`a1_en` ~ `a8_en`（以及 `a1_cn` ~ `a8_cn`，若 schema 含此字段）。

对每个有 `aN_en`（或 `aN_email`）的分析师槽位 N（N = 1..8），按以下优先级解析：

**阶段 A：邮箱解析**

若 `aN_email` 非空，调用 `neolyst`：操作 `analyst-resolve-by-email`，传该邮箱。

- 成功：记 `analyst_email` 和 `author_order`（N）。进入下一个槽位。
- 失败：进入阶段 B。

**阶段 B：姓名搜索**

若阶段 A 失败或 `aN_email` 为空但 `aN_en` 非空，调用 `neolyst`：操作 `analyst-search-by-name`，传 `aN_en`。

- 若 `aN_cn` 也非空且 `aN_en` 搜索无结果，再用 `aN_cn` 搜索一次。

按结果数量处理：

- **1 条匹配**：直接使用该匹配的 `email`，记 `author_order`（N）。
- **多条匹配**：用 `aN_sfc`（若非空）交叉筛选。筛到 1 条则使用；仍有多条则向用户展示候选列表，请用户选择。
- **0 条匹配**：进入阶段 C。

**阶段 C：兜底**

- `required: false`（a2 ~ a8）：跳过该槽位，不写 issue。
- `required: true`（仅 a1）：写 issue 并停止。

全部槽位处理完后，按 `author_order` 升序构建 analysts 列表。

### 19. 确定 contact_person

将步骤 18 解析后的 `a1_email` 设为 `contact_person`。不再对话询问用户。

### 20. 从 abstract 总结 investment_thesis

读 `elements.yaml` 的 `abstract`：

- 存在且非空：总结成 `investment_thesis`，要求字数 ≤ 150、开头观点先行、突出新变化；写到 `<run_dir>/investment_thesis.txt`。
- 为空或不存在：写 issue（`field: investment_thesis`）；不阻塞，draft.json 中此字段为可选。

### 21. 构建 draft.json 并提交 neolyst

**构建 draft.json：**

从 elements.yaml + 前置步骤拼装。必写：`title`、`report_type`、`analysts`（步骤 18 列表）。

条件字段（elements.yaml 中存在且非空时写入）：`ticker`、`coverage_id`（步骤 8 命中时）、`rating`、`target_price`、`report_language`、`contact_person`、`investment_thesis`（来自 `<run_dir>/investment_thesis.txt`，文件存在且非空）、`sector_id`、`region_code`。

**report_id 复用**：若 `<run_dir>/report_id.txt` 存在，读取其值作为 `report_id` 写入 draft.json（更新已有报告）；否则 `report_id` 为 `null`（新建报告）。

写入 `<run_dir>/draft.json`。

**执行 neolyst 调用，依次：**

1. `report-save`：传 `<run_dir>/draft.json`。成功后立即将返回的 `report_id` 写入 `<run_dir>/report_id.txt`。
2. `upload-report-files`：传 `report_id`、`final_docx`、`final_pdf`
3. `upload-model-file`：仅 `model_file` 非 null 时调用，传 `report_id` 与模型文件路径
4. `report-submit`：传 `report_id`

任一步失败：

- 记 issue（`field`、`problem`、`suggestion`）。
- 停止后续 neolyst 调用。
- 已写入的 issues 汇总到 `<run_dir>/issues.json`。
- `<run_dir>/report_id.txt` 保留不删除（重试时复用）。

全部成功：写 `<run_dir>/submit_result.json`：

```json
{"report_id": "<uuid>", "status": "submitted"}
```

### 22. 汇总返回

向用户明确给出：

- `elements.yaml` 路径
- 最终 Word 路径
- 最终 PDF 路径
- `report_id`（提交成功时）
- `status`（提交成功时）
- neolyst 报告链接（提交成功时）：`{web_url}/reports/{report_id}/edit`，`web_url` 取自 `neolyst.yaml`
- 全部 issues（如有）

## 完成检查

- `elements.yaml` 只含 schema 字段和值，不含 `source` / `type` / `required` 或运行状态
- `draft.json` 只写 elements.yaml 中存在且非空的字段
- `report_maker` 的 Python 代码没有 import 或 subprocess 其他 skill
- 有 issues 时存在 `<run_dir>/issues.json`
- 提交成功时存在 `final_docx`、`final_pdf` 与 `submit_result.json`

## 参考

- [references/results-issues-contract.md](references/results-issues-contract.md)：CLI 输出与子 skill 返回值结构的细节
- [references/draft-construction.md](references/draft-construction.md)：步骤 21 中 draft.json 的字段对照与拼装规则
- [references/rating-change.md](references/rating-change.md)：步骤 12a 评级变动计算的枚举表和查表逻辑
