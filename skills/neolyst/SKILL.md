---
name: neolyst
description: 当用户提到”neolyst”、”研报”、”查询分析师”、”上传模板”、”发布模板”、”创建 coverage”、”查询 coverage”、”查询报告”、”我的报告”、”查看报告”、”报告审计”、”报告状态日志”、”下载报告”、”下载模板”、”停用报告”、”编辑报告”、”修改报告”、”保存 draft”、”提交报告”、”校验报告”、”查询历史报告”、”发布报告”、”退回报告”、”reject”、”行业”、”sector”、”区域”、”region”、”rating”、”评级”、”report_type”、”报告类型”、”字典表”，或任何需要读写 Neolyst 数据库的操作时，使用此 skill。
---

# neolyst

Neolyst 数据库的唯一访问入口。用户和其他 skill 通过它完成所有 Neolyst 数据库操作——查询、写入、文件上传、状态流转。

两类调用场景共享同一套接口：
- **用户直接调用**：用户在对话中提到分析师、模板、coverage、报告等操作时，Claude 直接调用对应接口
- **skill 程序化调用**：report_maker 等上游 skill 在生成报告后，通过本 skill 的接口完成提交、上传和发布

首次使用：在 skill 根目录执行 `uv sync`。所有 `uv run python` 命令从本 skill 根目录执行。

所有接口通过 `uv run python scripts/cli.py <command> [args]` 调用。
输出为 stdout JSON：`{"ok": true, "results": {...}}`（成功）或 `{"ok": false, "error": "..."}`（失败）。退出码 0 成功，1 失败。

## 接口

完整签名、参数、返回值和代码示例见 `references/interfaces.md`。接口调用失败时，参考「错误处理策略」决定响应方式——不要把 ValueError 原文直接展示给用户。

### 报告生命周期

| CLI 命令 | 说明 |
|----------|------|
| `report-save --draft-json <path>` | 创建新报告或更新已有报告的元数据 |
| `upload-report-files --report-id <id> --report-file <path> --pdf-file <path>` | 上传报告正文（Word + PDF） |
| `upload-model-file --report-id <id> --model-file <path>` | 上传财务模型文件 |
| `report-validate --report-id <id>` | 提交前检查报告是否完整 |
| `report-submit --report-id <id>` | 将报告提交审批 |
| `report-retract --report-id <id>` | 撤回已提交的报告以便修改 |
| `report-publish --report-id <id>` | 审批通过后发布报告（SA/admin） |
| `report-reject --report-id <id> --reason <text>` | 退回不合格的报告要求修改（SA/admin） |
| `report-deactivate --report-id <id>` | 废弃不再使用的报告（admin） |

### Coverage

| CLI 命令 | 说明 |
|----------|------|
| `coverage-resolve --ticker <str> --first-analyst-email <str>` | 确认某股票是否已被分析师覆盖 |
| `coverage-create --input-json <path>` | 为新股票建立覆盖关系 |
| `coverage-list-history --ticker <str> --first-analyst-email <str>` | 查看某股票的历史研报记录 |

### 分析师

| CLI 命令 | 说明 |
|----------|------|
| `analyst-resolve-by-email --email <str>` | 通过邮箱获取分析师完整信息 |
| `analyst-search-by-name --name <str>` | 按姓名搜索分析师 |
| `analyst-upsert --input-json <path>` | 新增或更新分析师档案（admin） |
| `analyst-set-active --email <str> --is-active true\|false` | 启用或停用分析师账号（admin） |

### 模板

| CLI 命令 | 说明 |
|----------|------|
| `template-resolve --report-type <str> --language <str> [--dest-dir <path>]` | 获取指定类型的报告模板 |
| `template-upsert --report-type <str> --language <str> --template-path <path> [--schema-path <path>]` | 发布或更新报告模板 |
| `template-reuse --report-type <str> --language <str> --same-as <str>` | 让多种报告类型共用同一套模板 |

### 自由查询与写入

| CLI 命令 | 说明 |
|----------|------|
| `exec '<code>'` | 执行 Python 代码，`client` 已注入。通过 `result` 变量返回值 |

**返回值格式**（统一包装在 `{"ok": true, "results": ...}` 中）：

| `result` 类型 | results 内容 |
|---------------|-------------|
| Supabase 响应（有 `.data`） | `{"rows": result.data}` |
| dict | 直接作为 results |
| list | `{"rows": result}` |
| 其他 | `{"result": result}` |
| 未设置 | `{}` |

示例：
```bash
# 单行：查 report_type 字典表
uv run python scripts/cli.py exec 'result = client.table("report_type").select("*").eq("is_active", True).order("sort").execute()'
# → {"ok": true, "results": {"rows": [...]}}

# 多行：查报告后提取路径
uv run python scripts/cli.py exec '
row = client.table("report").select("word_path,pdf_path").eq("id", report_id).execute().data[0]
result = {"word_path": row["word_path"], "pdf_path": row["pdf_path"]}
'
# → {"ok": true, "results": {"word_path": "...", "pdf_path": "..."}}

# 写入：upsert rating
uv run python scripts/cli.py exec 'result = client.table("rating").upsert({"code": "OUTPERFORM", "name": "优于大市", "rank": 1}, on_conflict="code").execute()'
```

### 文件操作

| CLI 命令 | 说明 |
|----------|------|
| `file-download --storage-path <str> --local-path <str>` | 从 Storage 下载文件到本地 |
| `file-upload --storage-path <str> --local-path <str>` | 上传本地文件到 Storage |

`storage-path` 从 report 表的 `word_path` / `pdf_path` / `model_path` 字段获取。

## 报告状态机

```
  draft ──submit──→ submitted ──publish──→ published
    ↑                  │
    └── retract ←──────┤
                       ↓ reject
                    rejected
                       │
    └── retract ←──────┘
```

- `submit_report`：draft / rejected → submitted
- `retract_report`：submitted / rejected → draft
- `publish_report`：submitted → published（SA/admin）
- `reject_report`：submitted → rejected（SA/admin，需 reason）
- `deactivate_report`：任何状态，设 is_active=false（admin）

## 报告链接

报告保存到 neolyst 后，可通过 Web 查看元数据和文件：

```
{web_url}/reports/{report_id}/edit
```

`web_url` 取自 `neolyst.yaml`。示例：`http://neolyst-test.opendeip.ai/reports/2e6ddd69-0d87-4d40-b9e9-6e41fb7f77d0/edit`

每次 `report-save` 成功返回 `report_id` 后，向用户展示该链接。

## 典型工作流

新建并提交报告：

1. `coverage-resolve` → 获得 coverage_id（未命中则询问用户是否 `coverage-create`）
2. `report-save --draft-json <path>` → 获得 report_id
3. `upload-report-files --report-id <id> ...` → 上传 Word + PDF
4. `report-validate --report-id <id>` → 校验完整性（可选；submit 内部自动调用）
5. `report-submit --report-id <id>` → 提交审批

提交失败后沿用原 report_id，重新 `report-save` + `upload-report-files`，再 validate → submit。

## 报告表直接查询

用户通常不会提供 report_id（UUID）。根据用户意图选择查询入口，从结果中获取 report_id 后再调用操作接口。

| 用户意图 | 查询条件 |
|----------|----------|
| 某只股票的报告 | `.eq("ticker", ...)` |
| 某个状态的报告 | `.eq("status", ...)` — draft / submitted / published / rejected |
| 某分析师的报告 | `.eq("lead_analyst_email", ...)` |
| 按标题搜索 | `.ilike("title", "%关键词%")` |
| 某段时间内的报告 | `.gte("created_at", ...)` / `.lte("created_at", ...)` |

多条件可组合；默认加 `.eq("is_active", True)` 排除废弃报告。

所有查询通过 `exec` 执行，示例：
```bash
# 查某 ticker 下的活跃报告
uv run python scripts/cli.py exec 'result = client.table("report").select("id,title,status").eq("ticker", "VRT US").eq("is_active", True).order("created_at", desc=True).execute()'

# 按标题模糊搜索
uv run python scripts/cli.py exec 'result = client.table("report").select("id,title,status,ticker").ilike("title", "%Vertiv%").eq("is_active", True).execute()'
```

RLS 可见范围：admin 全部；SA 可见 submitted / published / rejected；analyst 可见自己 owned 的 + 所有 published。

查询示例、report_status_log 审计日志查询、报告文件下载，以及字典表操作，统一见 `references/direct-exec.md`。

## 模板发布（template_maker 集成）

`template_maker` 通过以下接口发布模板到 neolyst：

### `template-upsert` — 发布主模板

上传 Word 模板和 schema.yaml 到 neolyst，建立 `report_type + language` 的模板记录：

```bash
uv run python scripts/cli.py template-upsert \
  --report-type company --language zh \
  --template-path templates/company/template.docx \
  --schema-path templates/company/schema.yaml
```

### `template-reuse` — 建立模板共享关系

声明当前 `report_type` 复用另一个已发布的模板（不重复上传文件）：

```bash
uv run python scripts/cli.py template-reuse \
  --report-type quantitative --language zh --same-as macro
```

**约束**：
- 源模板必须已发布
- language 必须一致
- report_type 不能复用自己
- 共享关系为静态复制；主模板重新上传后需重新执行

## 字典表

`region`、`sector`、`rating`、`report_type` 通过 `exec` 命令用 `client.table()` 读写。其他表禁止直接写入，走专用接口或 RPC。详情和示例见 `references/direct-exec.md`「字典表」。

```bash
# 查所有活跃 report_type
uv run python scripts/cli.py exec 'result = client.table("report_type").select("*").eq("is_active", True).order("sort").execute()'

# 查所有 rating（按 rank 排序）
uv run python scripts/cli.py exec 'result = client.table("rating").select("code,name,rank").order("rank").execute()'

# 查 level 1 行业
uv run python scripts/cli.py exec 'result = client.table("sector").select("id,name_en,name_cn").eq("level", 1).eq("is_active", True).execute()'
```

## 认证

通过 `connection.get_client()` 获取 client。
若 `user.json` 不存在，向用户索取邮箱和密码后调用 `get_client(email=..., password=...)`。
认证流程、配置文件和测试连接约束详见 `references/authentication.md`。

## 业务约束

- `save_report`：`report_id` 首次为 `None`，后续沿用同一 ID；只保存元数据，不操作文件
- `upload_report_files` / `upload_model_file`：需在 `save_report` 之后调用，report 必须处于 draft 或 rejected 状态
- `create_coverage`：仅在 `resolve_coverage` 未命中且用户确认"Coverage 已完成审批"后调用
- `reuse_template`：静态路径复制；主模板重新上传后需重新执行才能同步
- `report_type` 取值和分析师列表约束见 README「业务常量」

## 参考文件

- **`references/interfaces.md`** — 所有接口的完整签名、参数、返回值和代码示例
- **`references/authentication.md`** — 认证流程、配置文件、凭据管理、首次使用、测试连接约束
- **`references/direct-exec.md`** — 直接查表操作（report / report_status_log / coverage / analyst / 字典表等），含查询示例、文件下载、RLS 约束速查
