---
name: report_composer
description: 把已经准备好的 elements.yaml 渲染进 Word 模板，输出最终 docx。处理 string / fragment / image 三种字段，并在渲染前做 schema/elements 一致性校验。
---

# report_composer

## 职责

按 `schema.yaml` 的字段定义，把 `elements.yaml` 里的字段值渲染进 `template.docx`，输出最终 Word 文件。

不做的事：从原始报告里取字段值（`report_extractor` 负责）、刷新市场数据（`market_refresh` 负责）、生成 PDF（`report_generator` 负责）。

首次使用：在 skill 根目录执行 `uv sync`。所有 `uv run python` 命令从本 skill 根目录执行。

## CLI

```bash
uv run python scripts/cli.py compose \
  --template <template.docx> \
  --schema <schema.yaml> \
  --elements <elements.yaml> \
  --output <output.docx>
```

成功：`{"ok": true, "results": {"output_docx": "..."}}`，退出码 0。
失败：`{"ok": false, "error": "..."}`，退出码 1。

```bash
uv run python scripts/cli.py validate-output <output.docx>
```

校验最终 docx：没有未渲染占位符、所有关系都能解析。

## 字段渲染规则

| schema type | 模板写法 | 渲染方式 |
|---|---|---|
| string | `{{ field }}` | 替换为文本 |
| fragment | `{{ field }}` | 嵌入 fragment.docx 的段落和表格（替换占位符所在段落） |
| image | `{{ field }}` | 嵌入图片，默认宽 15cm |

模板不需要为 fragment 字段写 `{{p field}}` 这种特殊语法——composer 会自动处理。

### 页眉字段

schema 中标记 `header: true` 的字段在主体渲染后写入页眉。composer 通过 `[Table_header]` 标记定位页眉表格，按字段名映射到固定单元格位置（保留原格式）。

当前支持的页眉字段：

| 写入位置 | 内容 | 格式 |
|---------|------|------|
| row 1, col 0 | 公司名称 (ticker) | `company_cn (ticker)` 或 `company_en (ticker)` |
| row 1, col 1 | 评级变动 | `首次覆盖优于大市\nInitiate with OUTPERFORM`（中英双行） |

## 引擎

底层用 `docxtpl`（Jinja2 + python-docx）。它负责：

- Jinja2 占位符替换、控制流（`{% if %}`、`{% for %}`）、过滤器
- 跨 run 拆分修复（Word 把 `{{a}}` 拆到多个 `<w:r>` 时自动合并）
- Subdoc 嵌入：fragment 的 chart、image、embeddings 等所有 OPC part 自动按需复制

机制详见 [docs/project/template_pipeline.md](../../docs/project/template_pipeline.md)。
详细契约见 [references/composition-contract.md](references/composition-contract.md)。
