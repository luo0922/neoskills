# results / issues 契约

`report_maker` 的所有 CLI 命令和所有子 skill 的返回值都遵循同一形态。这份文件解释每个字段的含义、调用方应如何消费、产生 issue 的判断尺度。

## 形态

```json
{
  "results": {"<field>": <value>, ...},
  "issues": [
    {"field": "<可选>", "problem": "<必填>", "suggestion": "<必填>"}
  ]
}
```

- `results` 与 `issues` 必须同时存在。
- 命令成功且无 issue 时，`issues` 是空数组，**不是**省略。
- 退出码：`issues` 为空时 `0`，否则 `1`。

## 字段语义

### results

`results` 只放"已经稳定可用"的值。

- `type: string` 字段：写最终展示文本。
- `type: fragment` 字段：写片段 docx 文件路径（绝对路径或相对调用方可解析的路径）。
- `type: image` 字段：写图片文件路径。
- 步骤产物（如 `run_dir`、`elements_yaml`、`final_docx`）：写绝对路径字符串。
- 步骤元信息（如 `model_file`、`title_source`）：按命令各自定义。

不写入 `results` 的情况：

- 字段没拿到稳定值（写 issue 替代）
- `required: false` 且本次没值
- 任何运行状态、源标签、配置元数据

### issues

`issues` 表达"调用方需要处理的事项"，既包含错误也包含需要确认的项。

每条 issue：

- `problem`：发生了什么、为什么是问题（必填）
- `suggestion`：调用方应如何处理（必填）
- `field`：涉及具体字段时写；整次运行的问题不写（可选）

候选项、背景、必要上下文写在 `problem` 里，不要拆到额外字段。

## 子 skill 返回值

`report_extractor` 与 `market_refresh` 都遵循同一契约。`report_maker` 的 `merge` 命令读取它们的 result JSON 文件后：

- 把所有 `issues` 合并
- 验证 `results` 中字段类型与 schema 一致（不一致写新 issue）
- 验证 `results` 中字段不在 schema 中（写新 issue）
- 验证不同 result JSON 对同一字段写入了不同值（写新 issue）
- 校验必填字段是否齐全（缺则写 issue）

任一项失败时，`merge` 不写 `elements.yaml`，而是把状态文件 `<run_dir>/{report_extractor_result,market_refresh_result,issues}.json` 留给调用方处理。

## 子 skill 输出 fragment / image 路径的规范

子 skill 返回的 fragment / image 路径可以是：

- 绝对路径：`/abs/path/body.docx`
- 相对其 result JSON 所在目录的路径：`fragments/body.docx`

`report_maker` 的 `merge` 命令会按 result JSON 所在目录解析相对路径。子 skill 自身约定优先用相对路径以方便迁移运行目录。

## 何时新建 issue 而不是抛异常

- CLI 命令执行的输入越界、文件缺失、契约不一致 → issue
- 程序内部 bug、不可恢复的异常 → 抛 Python 异常并 traceback（避免静默写 issue 蒙混过关）
