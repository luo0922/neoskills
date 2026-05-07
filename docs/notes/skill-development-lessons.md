# Skill 开发 session 复盘与操作准则

本文档整理近期 `report_extractor`、`report-extractor`、`market_refresh` 相关 session 中暴露的问题。它不替代 [skill-development-best-practices.md](./skill-development-best-practices.md)，而是补充“为什么会出错”和“下次怎么操作”。

## 1. 关键问题复盘

### 1.1 调用了 `skill-creator`，但没有执行到位

问题：创建或修改 `SKILL.md` 时已经调用 `skill-creator`，但实现仍先沿用了旧的 `src/report_extractor` Python package 布局，后续才迁到 `scripts/`。

原因：把 `skill-creator` 当成“流程已满足”的标记，而不是把它的规范逐项落地。尤其是目录结构、运行入口、测试目录和 skill 自包含性没有在第一轮实现中逐项验收。

准则：

1. 调用 `skill-creator` 后，必须立刻列出可检查项。
2. 可检查项必须包含：`SKILL.md`、`references/`、`scripts/`、`tests/`、入口命令、测试位置、无旧结构残留。
3. 实现前必须先确认目录结构是否符合 skill 规范；不要先保留旧结构再“稍后收口”。
4. 请求方指出结构不合规时，必须优先修结构边界，不要先解释折中方案。

### 1.2 旧结构没有一次性收干净

问题：`report_extractor` 从 `src/report_extractor` 迁到 `scripts/` 时，最初只关注了模块导入，后来才继续清理 `pyproject.toml`、文档里的 `report-extractor` 命令、`uv pip install -e .` 和旧 `src/` 引用。

原因：把“测试能导入”误当成“结构迁移完成”。目录迁移实际上有三层：代码位置、运行入口、文档契约。

准则：

1. 结构迁移必须同时完成代码、测试、文档、残留检索四件事。
2. 删除旧结构前必须先跑定向测试；删除后必须再跑定向测试。
3. 残留检索至少覆盖：旧 import、旧命令、旧安装方式、旧目录名、旧 package 名。
4. 文档必须和真实命令一致；不能保留历史命令作为“兼容说明”。

### 1.3 直接脚本运行和包导入是两种不同边界

问题：`scripts/cli.py` 作为包导入时可用，但直接执行 `python scripts/cli.py --help` 时因相对导入失败。

原因：只测试了 `skills.report_extractor.scripts.*` 导入，没有先测试 skill 使用者会实际运行的脚本入口。

准则：

1. 每个 skill 的 CLI 必须同时测试 `import` 边界和直接脚本运行边界。
2. `scripts/cli.py --help` 应作为最小 smoke test。
3. 如果脚本要直接执行，必须处理 `__package__` 为空时的导入路径。
4. 不要把“pytest 能 import”当作“skill 可运行”。

### 1.4 Windows 编码问题被 smoke test 暴露

问题：`scripts/cli.py --help` 和异常输出在 Windows 下按 `gbk` 发字节，导致 UTF-8 消费方看到乱码。

原因：JSON 输出函数里单独处理了 stdout 编码，但 argparse help 和未捕获异常发生在 `_print_json` 之外。

准则：

1. CLI 入口必须在模块加载早期统一设置 stdout/stderr 编码。
2. 测试 CLI 输出编码时应检查原始 bytes 是否可按 UTF-8 解码，不要只用 `text=True`。
3. help、错误输出和 JSON 输出都属于 CLI 契约。
4. Windows 本地编码不是 UTF-8 时，不能假设父进程会正确解码。

### 1.5 黑盒测试不能只包一层单元测试

问题：最初已有端到端测试，但它直接 import `slicer` 和 `template_scan`，并不等于“模拟 skill 被调用”。

原因：混淆了三层测试：模块测试、CLI 测试、skill 工具链测试。

准则：

1. 模块测试验证函数行为。
2. CLI 测试验证脚本入口和参数契约。
3. skill 黑盒测试必须通过 `scripts/cli.py` 串起真实工具链。
4. 黑盒测试应校验最终 `results/issues` 和生成文件，而不是只校验中间函数。
5. 模拟 LLM 的 harness 可以存在字段解析逻辑，但必须明确它是测试代理，不是生产逻辑。

### 1.6 eval 和 pytest 的职责不同

问题：讨论 eval 时容易把 `evals.json` 当成普通测试文件，或者把真实 Claude 会话 eval 和确定性回归混在一起。

原因：eval 关注模型是否触发 skill、是否按 `SKILL.md` 执行；pytest 关注代码和契约是否稳定。

准则：

1. `evals.json` 只是评测用例描述，必须有测试或 runner 实际读取它。
2. 常规提交必须跑 pytest；模型会话 eval 不应作为普通 CI 门禁。
3. eval case 必须包含真实用户 prompt、`should_trigger`、期望输出和可判定断言。
4. 应触发和不应触发的 case 都要有；负例必须是近似场景，不要用无关任务凑数。
5. 本地 deterministic runner 只负责可重复断言；真实 Claude 会话 eval 应单独保存 workspace、输出、评分和人工反馈。

### 1.7 提交时混入无关改动

问题：提交 eval 配置时，误把旧 `skills/report-extractor/agents/openai.yaml` 删除带入提交，之后又追加恢复提交。

原因：提交前虽然看到了工作区状态，但没有确认 staged 区域是否只包含本次路径，也没有在 `git add` 后再看一次 staged diff。

准则：

1. 提交前必须先看 `git status --short`、`git diff`、`git diff --staged`。
2. `git add` 后必须再看一次 `git diff --staged --name-status`。
3. 有无关删除或根目录临时文件时，必须明确排除。
4. 误提交无关改动后，不要 amend 已发布或可能被引用的提交；优先追加恢复提交。
5. 提交信息必须反映实际改动范围，不要让标题掩盖混入文件。

### 1.8 全仓库测试不是当前可靠门禁

问题：`uv run pytest` 全仓库运行时，多个 skill 的 `tests/conftest.py` 发生 import mismatch；其他 skill 还存在外部服务和历史基线失败。

原因：仓库内多个 skill 的测试不是统一 pytest package 边界，且部分测试依赖外部 Supabase、本地模板路径或网络行情服务。

准则：

1. 当前 skill 开发的硬门禁是该 skill 的定向测试。
2. 全仓库测试失败时，必须记录失败原因，不要把无关失败归因到当前改动。
3. 多 skill 并行测试时，一个失败会取消其他并行任务；需要补跑未完成的 skill。
4. 如果要把全仓库测试作为门禁，必须先修 pytest import mode、外部服务 mock 或测试分层。

## 2. 推荐工作流

### 2.1 开始前

1. 读项目原则文档和对应 skill 设计文档。
2. 调用必要 skill，例如修改 `SKILL.md` 前调用 `skill-creator`。
3. 明确 skill 的运行边界：输入、输出、脚本、参考文档、测试目录。
4. 写出可验证目标，而不是只写“迁移 / 优化 / 修复”。

### 2.2 实现中

1. 先写一个最小失败测试。
2. 每次只推进一层边界：导入、CLI、文档、结果契约、eval。
3. 每完成一层就跑对应定向测试。
4. 发现新问题时，先判断是生产缺陷、测试缺陷还是环境缺陷。
5. 不把旧实现当最终结构；旧代码只能作为参考。

### 2.3 收尾前

1. 跑该 skill 全量测试。
2. 跑至少一个真实 CLI smoke test。
3. 做残留引用检索。
4. 检查 `SKILL.md`、`references/` 和脚本命令是否一致。
5. 检查新增测试样本、结果和 eval 是否都在该 skill 自己目录下。
6. 检查工作区是否有无关修改。

### 2.4 提交前

1. `git status --short`
2. `git diff`
3. 精确 `git add -- <paths>`
4. `git diff --staged --name-status`
5. `git diff --staged`
6. 确认 staged 内容只属于本次任务。
7. 提交。
8. 提交后再看 `git status --short`。

## 3. 测试分层标准

### 3.1 单元测试

用途：验证单个函数或模块行为。

示例：

- 占位符定位。
- 锚点定位。
- body range 切片。
- result JSON 校验。

### 3.2 CLI 测试

用途：验证脚本入口可被 skill 调用。

必须覆盖：

1. `--help` 能运行。
2. 输出 UTF-8。
3. 成功命令输出 JSON。
4. 关键失败路径有可读错误。

### 3.3 黑盒工具链测试

用途：模拟 LLM 按 `SKILL.md` 调用脚本。

必须覆盖：

1. 只通过 CLI 调用脚本。
2. 汇总 `results/issues`。
3. 检查 fragment 文件存在。
4. 检查 fragment 内容和基线一致。
5. 不直接 import 生产模块绕过 CLI。

### 3.4 Eval 测试

用途：验证真实用户 prompt 是否会触发 skill，以及输出是否符合预期。

建议结构：

```text
skills/<skill_name>/tests/evals/evals.json
skills/<skill_name>/tests/eval_runner.py
skills/<skill_name>/tests/test_evals.py
```

规则：

1. `evals.json` 放测试目录下，不放 skill 根目录。
2. 每个 case 必须有 `name`、`prompt`、`should_trigger`、`expected_output`、`files`、`assertions`。
3. 本地 runner 只验证可确定结果。
4. 真实 Claude 会话 eval 另存 workspace，不作为普通 pytest 必跑项。

## 4. 文档写法

### 4.1 `SKILL.md`

写运行协议，不写历史背景。

必须包含：

1. 什么时候触发。
2. 输入是什么。
3. 输出是什么。
4. 失败如何进入 `issues`。
5. 调用哪些脚本。
6. 交付前如何校验。

不要包含：

1. 旧实现迁移历史。
2. 项目 `docs/` 设计讨论。
3. 某个样本公司的具体内容。
4. 不再存在的命令或安装方式。

### 4.2 `references/`

写运行时需要的细节契约。

适合放：

1. CLI 参数说明。
2. 输出 JSON 契约。
3. 错误处理规则。
4. 字段判断标准。

### 4.3 `docs/notes/`

写复盘、取舍、开发经验。

适合放：

1. 为什么这样设计。
2. 哪些历史坑需要避免。
3. 未来开发 checklist。
4. 不适合塞进 `SKILL.md` 的背景说明。

## 5. 最小检查清单

后续每次改 skill，至少检查：

- [ ] 是否调用了适用 skill，且执行了它的检查项。
- [ ] 是否符合 `SKILL.md + references + scripts + tests` 结构。
- [ ] 是否没有 `src/`、独立 `pyproject.toml`、无用 agent 配置等旧结构。
- [ ] 是否有直接脚本运行测试。
- [ ] 是否有 UTF-8 输出测试。
- [ ] 是否有结果契约校验。
- [ ] 是否有黑盒工具链测试。
- [ ] 如有 eval，是否放在 `tests/evals/` 并被测试读取。
- [ ] 是否跑过该 skill 定向全量测试。
- [ ] 是否做过残留引用检索。
- [ ] 提交前 staged diff 是否只包含本次任务。

## 6. 应用到当前 report 系列 skill

`report_extractor`、`market_refresh`、`report_composer`、`report_generator` 这类 skill 应统一遵守：

1. 子 skill 只返回自己的 `results/issues`。
2. 总控负责 schema 分组和最终组装。
3. 子 skill 不写其他 source 字段。
4. 可重复动作进入 `scripts/`。
5. 语义判断写在 `SKILL.md` 和 schema prompt 的协作里。
6. 产物必须落盘并可校验。
7. 缺失、不确定、歧义都进 `issues`，不要填假值。
8. 文档目标状态写在 `docs/project/`，执行协议写在 skill 自己目录。
