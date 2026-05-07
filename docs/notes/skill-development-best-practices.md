# Skill 开发最佳实践

本文档整理自近期 `report_extractor`、`market_refresh` 相关 session。它用于指导后续 skill 开发，不记录某个历史实现的保留版本。

## 1. 开发顺序

1. 开发新 skill 前，必须先读对应需求文档、项目原则文档和现有相关实现。
2. 任务边界不清时，必须先确认职责边界，再写实现计划。
3. 能手工跑通的复杂任务，必须先用真实样本手工跑一遍，再沉淀为 skill。
4. 创建或修改 `SKILL.md` 时，必须先使用 `skill-creator`。
5. 使用 `skill-creator` 后，必须按本项目契约复核生成结果，不要直接接受脚手架里的多余文件或默认结构。
6. 需要比较两个候选实现时，仅可把重复实现作为临时评估材料；比较完成后必须删除未采用实现。

## 2. 运行边界

1. skill 必须能独立部署。
2. skill 运行时只能依赖自己目录内的 `SKILL.md`、`references/`、`scripts/`、`assets/` 和 `tests/`。
3. skill 运行时禁止依赖仓库 `docs/` 下的需求和设计文档。
4. 项目 `docs/` 仅可作为开发依据，不可出现在 `SKILL.md` 的运行步骤里。
5. 运行契约必须内化到 `SKILL.md` 或 skill 自己的 `references/`。
6. `SKILL.md` 中的路径必须基于当前 skill 根目录寻址，不要写仓库相对路径或绝对路径。

推荐写法：

```markdown
把当前 `SKILL.md` 所在目录视为 `<skill-root>`。
使用 `./scripts/...` 调用脚本。
使用 `./references/...` 读取补充契约。
```

## 3. 目录结构

新 skill 默认使用以下结构：

```text
skill_name/
├── SKILL.md
├── references/
│   ├── contract.md
│   └── interfaces.md
├── scripts/
│   └── ...
└── tests/
    ├── fixtures/
    ├── results/
    └── test_*.py
```

各目录职责如下：

1. `SKILL.md` 只写触发条件、输入要求、执行步骤、工具清单、硬性边界和验收方式。
2. `references/` 写运行时需要按需加载的细节契约、接口说明和提示词模板。
3. `scripts/` 写可重复执行的确定性工具。
4. `tests/` 写测试代码、测试样本、期望结果和测试运行产物。
5. `assets/` 仅用于随 skill 发布且运行时需要读取的静态资源。

不要保留无明确运行用途的文件：

1. `agents/openai.yaml` 不是本项目 skill 的必需文件；没有加载方使用时必须删除。
2. `evals/evals.json` 不是 skill 标准强制文件；需要 eval 时必须放在 `tests/evals/`，并提供测试实际读取它。

## 4. `SKILL.md` 写法

1. frontmatter 的 `description` 必须写触发条件，不要写泛泛介绍。
2. 正文必须短，另一个 agent 读完后应能立即执行。
3. 正文不要写设计背景、历史来源、实现争论和旧方案对比。
4. 长规则必须下沉到 `references/`，并在需要时再读取。
5. 字段提取类 skill 必须明确要求读取 schema 中的 `prompt`、`description` 和 `example`。
6. `SKILL.md` 必须明确输出格式和失败处理方式。
7. `SKILL.md` 不要包含针对单个样本的字段名、标题、公司名或文档结构。

推荐主流程写法：

```markdown
1. 确认输入文件存在。
2. 读取 schema 子集。
3. 读取 template，定位占位符或锚点。
4. 调用脚本观察源文件结构。
5. 按字段 prompt 判断结果。
6. 写入 `results` 或 `issues`。
7. 调用校验脚本。
```

## 5. 脚本分工

脚本只做确定性工作。

1. 脚本可以解析文件、列出结构、定位锚点、裁剪片段、生成图表、写入 JSON、校验结果。
2. 脚本不要替 LLM 判断字段语义。
3. 脚本不要硬编码业务字段列表。
4. 脚本不要把一次样例的结构当作通用规则。
5. 脚本失败时必须返回可读错误或结构化 `issues`，不要静默跳过。

`report_extractor` 这类语义提取 skill 的分工：

1. LLM 读取 schema 的字段提示词。
2. LLM 用 template 判断占位符和语义锚点。
3. 脚本负责观察 docx、定位、切片、写结果和校验。
4. 字段是否可用、是否写入 `results`，由 LLM 按契约判断。

`market_refresh` 这类数据刷新 skill 的分工：

1. 脚本可以主导数据拉取、字段生成和图表生成。
2. 脚本必须过滤 `source: market_data` 字段。
3. 脚本必须处理空 ticker、未知字段、行情拉取失败和历史推荐缺失。
4. 缺失的市场数据必须写入 `issues`，禁止用 `0` 伪装缺失值。

## 6. 输出契约

所有子 skill 默认返回统一结构：

```json
{
  "results": {},
  "issues": []
}
```

输出规则：

1. 成功字段必须写入 `results`。
2. 无法稳定生成的字段必须写入 `issues`。
3. `issues` 必须说明字段、原因和上游可采取的动作。
4. fragment 或图片字段必须返回文件路径。
5. 文本字段必须按 schema 的 `example` 对齐格式和单位。
6. 输出必须落盘或由可验证脚本生成，不要只写在最终对话回复里。

每个需要产出结果文件的 skill 必须提供：

1. `write_result.py`：写入标准结果 JSON。
2. `validate_result.py`：校验字段范围、required 覆盖、文件存在性和空文件。
3. 对应测试：覆盖成功写入、缺字段、非法字段和缺失文件。

## 7. 测试要求

1. 新增或修改 skill 时，测试代码必须放在该 skill 自己的 `tests/` 目录。
2. 测试样本必须放在该 skill 自己的 `tests/fixtures/`。
3. 测试期望结果必须放在该 skill 自己的 `tests/results/`。
4. 测试运行产物必须放在该 skill 自己的 `tests/results/` 或测试创建的临时子目录。
5. Windows 下涉及 docx 文件时，测试不要依赖“先删除旧目录再写入”的策略；必须使用唯一 runtime 目录或确保文件句柄已释放。
6. 测试必须覆盖 `SKILL.md` 不引用 `docs/`。
7. 测试必须覆盖 `SKILL.md` 不写部署路径。
8. 测试必须覆盖脚本接口的 help、成功路径和关键失败路径。

定向验证命令优先使用：

```powershell
uv run pytest skills/<skill_name>/tests -q
```

全仓库测试存在既有基线失败时，不要用它阻塞当前 skill。必须记录失败原因，并继续执行该 skill 的定向测试和结构检查。

## 8. 代码风格

1. Python 代码必须优先使用独立函数组织。
2. 不要使用状态型类包装简单流程。
3. 只有数据结构能减少错误时，才使用轻量 dataclass。
4. provider 类能用函数替代时，必须改成函数接口。
5. 工具模块名必须直接表达职责，不要使用 `utils`、`tools`、`common`。
6. 标准库或成熟库已经解决的问题，必须直接调用。
7. 旧代码只能作为领域知识参考，不要复制旧业务流程和历史债务。

`market_refresh` 的函数式接口示例：

```python
fetch_snapshot(ticker)
fetch_price_history(ticker, years)
fetch_index_history(symbol, years)
```

## 9. 评估和取舍

比较两个实现时，按以下顺序判断：

1. 是否符合上游调用契约。
2. 是否能独立部署。
3. 是否有清楚的 `SKILL.md` 触发条件和执行步骤。
4. 是否把语义判断留给 LLM，把确定性工作交给脚本。
5. 是否有标准 `results/issues` 收口。
6. 是否有本 skill 自包含测试。
7. 是否能稳定失败，而不是静默给错值。
8. 是否少用类、少做抽象、少保留无用文件。

不要只看代码是否“工程化”。更复杂的对象模型、更多目录层级和更多配置文件，不等于更好的 skill。

## 10. 提交和清理

1. 提交前必须先跑该 skill 的定向测试。
2. 工作区有无关改动时，必须显式暂存本次 skill 的路径。
3. 提交信息必须简短说明本次改动。
4. 临时 worktree 必须放在项目根目录 `.worktrees/` 下。
5. 临时 worktree 合并后必须清理。
6. 根目录临时提示词或调试记录必须移到 `docs/notes/` 或删除。
7. 比较用的旧实现、旧分支和旧 worktree 在结论确认后必须删除。

## 11. 常见反模式

1. 先写大脚本，再用样例证明它“能跑”。
2. 在 Python 中写死字段名、占位符名或业务标题。
3. 在 `SKILL.md` 中引用项目 `docs/`。
4. 在 `SKILL.md` 中写 `skills/...` 或本机绝对路径。
5. 把背景解释和运行步骤混写在一起。
6. 把测试样本放在根目录、临时目录或其他 skill 目录。
7. 用 `0`、空字符串或占位图片伪装缺失数据。
8. 只返回对话文本，不写结果文件，不跑校验。
9. 保留没有加载方使用的 `agents/openai.yaml`。
10. 为了“通用”提前设计复杂类层级。
11. 比较结束后继续保留多个候选实现。
12. 提交时把其他 skill 的未完成改动混进来。

## 12. 开发前检查清单

开始写代码前，必须确认：

1. 已读项目原则文档。
2. 已读对应需求或设计文档。
3. 已明确该 skill 的输入、输出和上游调用方。
4. 已明确哪些判断由 LLM 做，哪些操作由脚本做。
5. 已明确运行时不能依赖哪些项目文档。
6. 已规划 `SKILL.md`、`references/`、`scripts/` 和 `tests/` 的职责。
7. 已定义定向测试命令和成功标准。

完成前，必须确认：

1. `SKILL.md` 不引用项目 `docs/`。
2. `SKILL.md` 不包含部署路径或绝对路径。
3. 所有测试样本和结果都在该 skill 的 `tests/` 下。
4. 输出使用 `results/issues`。
5. 缺失或不可靠数据进入 `issues`。
6. 定向测试通过。
7. 无用 metadata、运行残留和比较用旧实现已清理。
