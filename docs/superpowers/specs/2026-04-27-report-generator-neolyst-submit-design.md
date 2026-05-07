# report_generator done：补齐 neolyst 提交流程及输出文件名

## 目标与范围

把 `report_generator` 从"生成本地 Word + PDF 后停止"扩展到完整报告生成闭环——从接收输入到 neolyst 提交完成，覆盖需求文档 `skill_report_generator.md` 第 4 节全部步骤。

**本次做：**

- 补齐 SKILL.md 中输出文件名（用报告标题替代固定的 `final.docx`/`final.pdf`）
- 补齐 SKILL.md 中 neolyst 提交流程（校验分析师 → 查 coverage → 问 contact_person → save → upload → submit）
- 补齐 `prepare` CLI 对模型文件（Excel）的可选输入支持
- 补齐 `artifacts-plan` 对标题文件名的产出路径规划
- 补齐相应测试

**不做：**

- 不改动 `report_extractor`、`market_refresh`、`report_composer`、`word2pdf`、`neolyst` 的代码
- 不在 Python 中 import 或 subprocess 其他 skill
- 不处理 issues 补值后的重试闭环
- 不新增 Python 模块

## 冻结决策

| 决策 | 结论 |
|------|------|
| 实现方式 | Python 代码最小改动 + agent 编排 neolyst 调用 |
| 模型文件 | `prepare` 可选参数 `--model-file`，仅公司类报告且文件存在时上传 |
| neolyst 失败策略 | 不停止流程，记录 issue，继续后续步骤，最后汇总 |
| 输出文件名 | 从 elements.yaml `title` 生成，sanitize 后使用 |
| title sanitize 规则 | `[/\\:*?"<>\|]` → `_`，连续空格合并，首尾去空格，超 120 字符截断 |
| coverage 未命中 | 不阻塞，coverage_id 留空，由 agent 询问用户是否创建 |
| draft.json 字段 | 只写 elements.yaml 中存在且非空的字段，缺失的不写入 |

## 依据

- 需求文档：`docs/project/skill_report_generator.md`
- 旧系统参考：`temp/report_maker_neolyst_calls.md`
- 子 skill 接口：`skills/neolyst/references/interfaces.md`
- Skill 开发规范：`docs/principles/DEV_SKILL.md`

## 文件归属

| 文件 | 类型 | 说明 |
|------|------|------|
| `skills/report_generator/SKILL.md` | 长期 | 扩展工作流步骤 12-21 |
| `skills/report_generator/scripts/cli.py` | 长期 | `prepare` 加 `--model-file`；`artifacts-plan` 加标题输出路径 |
| `skills/report_generator/scripts/artifacts.py` | 长期 | `plan_local_artifacts` 接受标题参数，推算文件名 |
| `skills/report_generator/scripts/runtime.py` | 长期 | `create_run_dir` 记录 model_file 路径 |
| `skills/report_generator/tests/*.py` | 长期 | 对应测试 |
| `docs/superpowers/specs/2026-04-27-report-generator-neolyst-submit-design.md` | 本次 spec | 本文档 |

## 详细设计

### 1. 文件名 sanitize

```python
import re

_MAX_FILENAME_LENGTH = 120

def sanitize_filename(title: str) -> str:
    name = re.sub(r'[/\\:*?"<>|]', '_', title)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > _MAX_FILENAME_LENGTH:
        name = name[:_MAX_FILENAME_LENGTH].rstrip()
    return name
```

### 2. prepare CLI 扩展

```
prepare --report-docx <path> --schema <path> [--model-file <path>]
```

- `--model-file`：可选，提供时校验路径存在且后缀为 `.xlsx`/`.xls`，否则写 issue
- result 中增加 `model_file` 字段（字符串或 null）

### 3. artifacts-plan CLI 扩展

```
artifacts-plan --run-dir <path> [--title <str>]
```

- `--title`：可选，传入报告标题
- 提供 title 时：`final_docx` / `final_pdf` 用 sanitized 名称
- 不提供 title 时：回退现有行为，使用 `final.docx` / `final.pdf`
- `local_artifacts_result.json` 中新增 `title_source` 字段，记录标题来源

### 4. SKILL.md 新增工作流步骤（12-21）

**步骤 12：确定输出文件名**

从 elements.yaml 取 `title`，sanitize 得到安全文件名。title 为空时写 issue，回退使用 `final.docx`/`final.pdf`。

**步骤 13-16：本地产物生成**

与现有步骤 8-11 一致，仅 `artifacts-plan` 传入 `--title`。

**步骤 17：校验分析师**

从 elements.yaml 读取 a1~a8 字段。对每个非空邮箱调用：

```bash
uv run python skills/neolyst/scripts/cli.py analyst-resolve-by-email --email <email>
```

- 成功：记录 `analyst_email`、`author_order`
- 失败（ValueError）：记录 issue，不停止

**步骤 18：查询 coverage**

仅 `company` / `company_flash` 类型执行。

```bash
uv run python skills/neolyst/scripts/cli.py coverage-resolve --ticker <ticker> --first-analyst-email <a1邮箱>
```

- 命中：记录 `coverage_id`
- 未命中：记录 issue，coverage_id 为 null，不停止

**步骤 19：询问 contact_person**

提问用户提供 contact person email。校验该 email 在以大小写不敏感方式匹配 a1~a8 中的某个邮箱。

**步骤 20：构建 draft.json 并提交**

从 elements.yaml + 前置步骤数据拼 draft.json。字段名和 neolyst 接口保持一致，只写存在且非空的字段。

写入 `<run_dir>/draft.json`。

按序调用 neolyst CLI：

```bash
# 保存
uv run python skills/neolyst/scripts/cli.py report-save --draft-json <run_dir>/draft.json
# 上传正文
uv run python skills/neolyst/scripts/cli.py upload-report-files --report-id <id> --report-file <sanitized>.docx --pdf-file <sanitized>.pdf
# 上传模型（仅公司类 + 文件存在时）
uv run python skills/neolyst/scripts/cli.py upload-model-file --report-id <id> --model-file <path>
# 提交
uv run python skills/neolyst/scripts/cli.py report-submit --report-id <id>
```

每步失败记录 issue，不停止流程。成功后将 report_id、status 写入 `<run_dir>/submit_result.json`。

**步骤 21：汇总返回**

向用户输出：
- elements.yaml、最终 Word、最终 PDF 的本地路径
- report_id、status
- 所有 issues 汇总

### 5. 运行目录最终布局

```
<run_dir>/
├── template.docx
├── schema.yaml
├── report_schema.yaml
├── market_schema.yaml
├── fragments/
├── charts/
├── report_extractor_result.json
├── market_refresh_result.json
├── elements.yaml
├── <sanitized_title>.docx
├── <sanitized_title>.pdf
├── local_artifacts_result.json
├── draft.json
├── issues.json              ← 有 issues 时才写
└── submit_result.json       ← 提交成功时写
```

### 6. SKILL.md 完成检查更新

在现有 checklist 末尾增加：

- [ ] `prepare` 支持模型文件路径传入。
- [ ] `artifacts-plan` 接受标题参数，产出安全文件名。
- [ ] 分析师校验遍历 a1~a8，非空邮箱逐个查询。
- [ ] coverage 查询仅 company/company_flash 类型执行。
- [ ] contact_person 用户已确认且在分析师列表中。
- [ ] `draft.json` 仅含 schema 字段且值非空。
- [ ] neolyst 各步骤失败不中断，最终汇总 issues。
- [ ] 提交成功后有 `submit_result.json`。
- [ ] 最终汇总向用户给出全部产物路径和 report_id。

## 验证方式

```bash
cd skills/report_generator && uv run pytest tests/ -v
```

- 所有现有测试必须继续通过
- 新增测试覆盖：`--model-file` 参数、sanitize 逻辑、标题输出路径、`artifacts-plan --title`

## 风险与停止条件

- **SKILL.md 正文与 subagent 指令冲突**：禁止在 Python 侧 import 其他 skill 的规则保持不变，新增步骤仅通过 CLI 调用
- **旧 spec 删除**：`docs/superpowers/specs/2026-04-27-report-generator-neolyst-submit-design.md` 已在 git 中标记删除，本次写入覆盖它
- **neolyst 未认证**：步骤 17-20 依赖 neolyst 已登录（`user.json` 存在），未认证时记录 issue 停止

---

## Do Handoff

- **任务类型**：扩展已有 skill 的 SKILL.md + Python 模块 + 测试
- **必读上下文**：`skills/report_generator/SKILL.md`、`skills/report_generator/scripts/*.py`、`skills/report_generator/tests/*.py`、`docs/project/skill_report_generator.md`、`skills/neolyst/references/interfaces.md`
- **已冻结决策**：方案 B、文件名 sanitize 规则、失败不停止策略、模型文件可选
- **非目标**：不改动其他 skill、不新增 Python 模块、不实现 issue 重试闭环
- **允许修改范围**：`skills/report_generator/scripts/cli.py`、`skills/report_generator/scripts/artifacts.py`、`skills/report_generator/scripts/runtime.py`、`skills/report_generator/SKILL.md`、`skills/report_generator/tests/`
- **禁止修改范围**：其他 skill 目录、`skills/report_generator/scripts/schema.py`、`skills/report_generator/scripts/results.py`、`skills/report_generator/scripts/elements.py`、`skills/report_generator/scripts/issues.py`
- **停止条件**：测试失败、SKILL.md 与硬边界冲突（Python import 其他 skill）、现有 31 测试回归
