# report_maker 调用 neolyst 清单

> 旧系统 `report_maker` 中所有操作 neolyst 的调用点，按调用顺序列出。

## 第一阶段：抽取与确认后（Phase 1）

### 调用 1 — 获取模板

| 属性 | 值 |
|------|------|
| 函数 | `resolve_template_for_report(report_type, language)` |
| 调用目标 | `template.py` → `client.table("report_template")` 直接查表 + Storage 下载 |
| 时机 | SKILL.md 1.4 加载模板时 |
| 路由 | 主目录 |
| 输入 | `report_type`, `language`, `dest_dir` |
| 做了什么 | 根据 `report_type + language` 查 neolyst 的 `report_template` 表，获取 `template_file_path` / `schema_file_path`；从 Storage 下载 `template.docx` 和 `schema.yaml` 到本地 `{dest_dir}/templates/{report_type}/{language}/` |
| 返回值 | `{"template_local_path": str, "schema_local_path": str \| None}` |
| 失败 | `ValueError`: 模板不存在或路径为空（未发布） |
| 适用范围 | 所有报告类型 |

### 调用 2~9 — 校验分析师（最多 8 次）

| 属性 | 值 |
|------|------|
| 外层函数 | `resolve_analysts_from_elements(elements)` |
| 内部调用 | `analyst.py` → `client.table("analyst")` 直接查表 |
| 时机 | `prepare_and_save_draft()` 第一步，或 SKILL.md 1.11 |
| 路由 | 主目录 |
| 输入 | elements.yaml 中 a1~a8 槽位的邮箱 |
| 做了什么 | 遍历 a1~a8，对每个非空邮箱执行 `resolve_analyst_by_email(client, email)`：查 analyst 表，校验存在且 `is_active=True`，返回完整记录 |
| 返回值 | `[{"analyst_email", "author_order", "analyst_id"}, ...]`（按 author_order 升序，最多 8 人） |
| 失败 | `ValueError`: 找不到分析师 / 分析师已停用 |
| 适用范围 | 所有报告类型（非公司类也必须有人） |

### 调用 3/10 — 查询 coverage（仅公司类报告）

| 属性 | 值 |
|------|------|
| 函数 | `resolve_coverage_for_report(ticker, first_analyst_email)` |
| 调用目标 | `coverage.py` → `resolve_coverage` RPC |
| 时机 | `prepare_and_save_draft()` 第二步 |
| 路由 | 主目录 |
| 输入 | `ticker`, `first_analyst_email` |
| 做了什么 | 调 `resolve_coverage` RPC，按 `ticker + 1作分析师邮箱` 定位覆盖记录 |
| 返回值 | `str`（coverage_id UUID） |
| 失败 | `ValueError`: 未命中、命中多条、数据异常。**不阻塞流程**，catch 后 coverage_id 为 None，后续由用户决策是否创建 |
| 适用范围 | `COMPANY_REPORT_TYPES` = ("company", "company_flash") |

### 调用 4/11 — 保存报告元数据

| 属性 | 值 |
|------|------|
| 函数 | `save_report(draft)` |
| 调用目标 | `report.py` → `upsert_report` RPC |
| 时机 | `prepare_and_save_draft()` 末尾，或 SKILL.md 1.11 |
| 路由 | 主目录 |
| 输入 | `{"title", "report_type", "report_language", "analysts", "report_file", "pdf_file", "contact_person", ...}` |
| 做了什么 | 调用 `upsert_report` RPC 写入 report 表。文件字段（report_file/pdf_file/model_file）在 Python 侧被自动剥离，不影响 RPC 调用 |
| 返回值 | `{"report_id": "uuid"}` |
| 失败 | `ValueError`: title 为 None、analysts 为空、RPC 内部校验不通过 |
| 适用范围 | 所有报告类型 |
| 备注 | 保存后 neolyst 中已存在该 report_id，状态为 `draft` |

## 第二阶段：渲染后提交（Phase 2）

### 调用 5/12 — 上传 Word + PDF

| 属性 | 值 |
|------|------|
| 函数 | `upload_report_files(report_id, report_file, pdf_file)` |
| 调用目标 | `upload_files.py` → `generate_upload_path` RPC + Storage 上传 + `update_report_doc_paths` RPC |
| 时机 | `submit_report_workflow()` 第一步 |
| 路由 | 主目录 |
| 输入 | `report_id`, `report_file`（Word 本地路径）, `pdf_file`（PDF 本地路径） |
| 做了什么 | 1. 调 `generate_upload_path` RPC 获取存储路径前缀<br>2. 上传 Word 和 PDF 到 Supabase Storage<br>3. 调 `update_report_doc_paths` RPC 回写 `word_path` 和 `pdf_path` |
| 返回值 | `{"report_id", "word_path", "pdf_path"}`（路径由 RPC 生成，客户端只拼接文件名） |
| 失败 | `ValueError`: 路径前缀无效、上传失败、RPC 无返回 |
| 前置条件 | report 必须处于 `draft` 或 `rejected` 状态 |
| 适用范围 | 所有报告类型 |

### 调用 6/13 — 上传模型文件（仅公司类报告）

| 属性 | 值 |
|------|------|
| 函数 | `upload_model(report_id, model_file)` |
| 调用目标 | `upload_files.py` → `generate_upload_path` RPC + Storage 上传 + `update_model_path` RPC |
| 时机 | `submit_report_workflow()`，5/12 之后 |
| 路由 | 主目录 |
| 输入 | `report_id`, `model_file`（Excel 本地路径） |
| 做了什么 | 同上，上传 Excel 到 Storage，回写 `model_path` |
| 返回值 | `{"report_id", "model_path"}` |
| 前置条件 | 必须有 `model_file` 且 `coverage_id` 非空才执行 |
| 适用范围 | `COMPANY_REPORT_TYPES` |

### 调用 7/14 — 提交前校验

| 属性 | 值 |
|------|------|
| 函数 | `validate_report(report_id)` |
| 调用目标 | `report.py` → `validate_report` RPC |
| 时机 | `submit_report_workflow()`，上传文件之后 |
| 路由 | 主目录 |
| 输入 | `report_id` |
| 做了什么 | 调 `validate_report` RPC。校验范围：report 存在且状态为 draft/rejected；word_path/pdf_path 非空；必填字段完整；分析师列表非空且 contact_person 在其中；每位分析师存在且 is_active；公司类 coverage_id 必填；sector_id/region_code 有值时验证存在性 |
| 返回值 | 通过：`None`；失败：抛出 `ValueError`（消息以"；"分隔所有失败项） |
| 适用范围 | 所有报告类型 |

### 调用 8/15 — 提交报告

| 属性 | 值 |
|------|------|
| 函数 | `submit_report(report_id)` |
| 调用目标 | `report.py` → `submit_report` RPC |
| 时机 | `submit_report_workflow()` 最后一步 |
| 路由 | 主目录 |
| 输入 | `report_id` |
| 做了什么 | 调 `submit_report` RPC，将报告状态从 `draft`/`rejected` 改为 `submitted`。RPC 内部自动调用 `validate_report` 做字段守门 |
| 返回值 | `{"report_id": "uuid", "status": "submitted"}` |
| 失败 | `ValueError`: 报告不存在、状态不是 draft/rejected、word_path/pdf_path 为空 |
| 适用范围 | 所有报告类型 |

## 汇总

| # | 调用 | 内部 RPC / 查表 | 公司类报告 | 行业类报告 |
|---|------|----------------|:---:|:---:|
| 1 | `resolve_template` | `report_template` 表 + Storage 下载 | ✅ | ✅ |
| 2~9 | `resolve_analyst_by_email`（× 最多8次） | `analyst` 表 | ✅ | ✅ |
| 3/10 | `resolve_coverage` | `resolve_coverage` RPC | ✅ | ❌ |
| 4/11 | `save_report` | `upsert_report` RPC | ✅ | ✅ |
| 5/12 | `upload_report_files` | `generate_upload_path` RPC + Storage + `update_report_doc_paths` RPC | ✅ | ✅ |
| 6/13 | `upload_model` | `generate_upload_path` RPC + Storage + `update_model_path` RPC | ✅ | ❌ |
| 7/14 | `validate_report` | `validate_report` RPC | ✅ | ✅ |
| 8/15 | `submit_report` | `submit_report` RPC | ✅ | ✅ |

**全路径调用统计**：公司类报告 **8 次直接 API 调用 + 最多 8 次分析师邮箱校验**；行业类报告 **6 次直接 API 调用 + 最多 8 次分析师校验**。

## 变更记录

- 2026-04-27：初始文档，基于 worktree 中 `report_maker` 的 `workflow.py`、`neolyst_integration.py` 和 `SKILL.md` 整理。
