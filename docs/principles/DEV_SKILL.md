# Skill 开发规范

适用于新增、修改、迁移、测试或发布任意宿主项目中的 skill。

## 基准

- 必须遵守 [Agent Skills Specification](https://agentskills.io/specification)。
- 新增或修改 skill 前，必须明确触发条件、职责边界、输入、输出和失败处理方式。
- 不得直接调用或引用其他 skill 的代码或 CLI；跨 skill 协作必须通过指明目标 skill 语义的方式触发。

## `SKILL.md` 正文

- `SKILL.md` 正文必须写明该 skill 的职责边界，正文中的职责必须能补成“该 skill 负责 ...”。
- `SKILL.md` 正文只写运行时指令，不得写开发过程。
- `SKILL.md` 的运行步骤必须自洽，不得依赖 skill 目录外的文件。
- `SKILL.md` 中的路径必须基于当前 skill 根目录寻址。

## 文件归属

- skill 会读取的文档、模板、脚本和静态资源必须放在当前 skill 目录内。
- skill 内部的工具函数必须随 skill 自身存放，不得抽取为跨 skill 共享模块。

## 测试

- 新增或修改测试相关文件时，测试代码、测试样本、测试运行产物和 eval 文件必须分别放在 `tests/`、`tests/fixtures/`、`tests/results/` 和 `tests/evals/` 目录下。
- 新增或修改 skill 后，必须有 eval 测试；eval 必须验证应触发场景和不应触发场景，并包含用户 prompt、期望触发结果和可判定断言。

## Python skill 补充约定

### CLI 入口

- 需要被自动化脚本直接调用的 skill，必须提供稳定的命令行入口。
- CLI 入口只负责参数解析和格式转换，不得承载业务逻辑。
- CLI 输出必须为稳定的 stdout JSON，退出码必须为 0（成功）或 1（失败）。

### 寻址与 import

- Skill 执行时工作目录为 skill 根目录（即包含 `SKILL.md` 的目录）。
- import 语句必须从 `scripts.xxx` 开始，不得从 `skills.my_skill.scripts.xxx` 或仓库根目录开始。
- `SKILL.md` 和接口文档中的示例命令必须使用 `uv run python scripts/cli.py <command> [args]`，不得使用从仓库根目录出发的绝对路径。

### Python 环境与依赖

- Python skill 必须使用 `uv` 管理环境和依赖；首次使用前，必须在 skill 根目录执行 `uv sync`。
- 包含 `scripts/` 的 skill 必须有独立的 `pyproject.toml`，放在该 skill 根目录；不得在仓库根 `pyproject.toml` 中集中声明所有 skill 的依赖。

