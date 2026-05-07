# draft.json 拼装规则

第 21 步之前，`elements.yaml`、`<run_dir>/investment_thesis.txt`（可选）、analysts 列表、`coverage_id`、`contact_person` 都已就绪。把这些拼成 `<run_dir>/draft.json` 给 `neolyst` 的 `report-save`。

## 字段对照

### 必写

| draft.json 字段 | 来源 |
|----------------|------|
| `title` | `elements.yaml.title` |
| `report_type` | 用户初始输入的 `report_type` |
| `analysts` | 第 18 步构建的列表，按 `author_order` 升序 |

`analysts` 每条：`{"analyst_email": "<email>", "author_order": <int>}`。

### 条件写（elements.yaml 中存在且非空时才写）

| draft.json 字段 | 来源 |
|----------------|------|
| `report_id` | `<run_dir>/report_id.txt`（存在时读取；否则为 `null`，新建报告） |
| `ticker` | `elements.yaml.ticker` |
| `coverage_id` | 第 8 步的 `coverage_id`（命中时） |
| `rating` | `elements.yaml.rating` |
| `target_price` | `elements.yaml.target_price` |
| `report_language` | 第 2 步判定的语言 |
| `contact_person` | 第 19 步自动选定的 a1 邮箱 |
| `investment_thesis` | `<run_dir>/investment_thesis.txt`（文件存在且非空时） |
| `sector_id` | `elements.yaml.sector_id` |
| `region_code` | `elements.yaml.region_code` |

## 校验

- `analysts` 列表非空（至少一个 a1 邮箱通过 `analyst-resolve-by-email`）。
- `contact_person` 必须在 a1~a8 邮箱列表里（大小写不敏感）。
- `coverage_id` 仅在第 8 步命中时写，未命中时 **不写** 此字段（不是写 null）。

## neolyst 调用顺序

1. `report-save` → 返回 `report_id`，立即写入 `<run_dir>/report_id.txt`
2. `upload-report-files` → 传 `report_id`、`final_docx`、`final_pdf`
3. `upload-model-file` → 仅 `model_file` 非 null 时
4. `report-submit` → 传 `report_id`

任一步失败：

- 记 issue（含 `field`、`problem`、`suggestion`）
- 不再调用后续 neolyst 命令
- 已积累的 issues 写到 `<run_dir>/issues.json`
- `<run_dir>/report_id.txt` 保留不删除（重试时复用）

全部成功：写 `<run_dir>/submit_result.json`：

```json
{"report_id": "<uuid>", "status": "submitted"}
```

## 为什么不在 CLI 里加 build-draft

draft.json 字段依赖多个交互结果（contact_person 来自对话、coverage_id 来自 neolyst、investment_thesis 来自 LLM 总结）。把这堆装进一条 CLI 命令意味着上层得先把所有上下文序列化成参数，比直接由 LLM 拼 JSON 更复杂。draft.json 是纯 JSON 拼装，LLM 可以稳定生成，因此放在 SKILL.md 工作流里手工拼装。
