---
name: report_extractor
description: "处理 source=report 字段。从原始 docx 报告里提取普通字段值（string）和正文片段（fragment）。封装减法切片器：复制原始报告，按锚点定位容器，删容器外内容，输出 fragment.docx。string 字段提供按 cell_path 取文本工具，复杂解析交给调用方。"
---

# report_extractor

## 职责

按 schema 定义，从原始报告（docx）里取出 `source: report` 的字段值。

- string 字段 → 输出文本到 `results`
- fragment 字段 → 输出切好的 docx 文件路径到 `results`
- image 字段不归本 skill

不做的事：刷市场数据、渲染模板、生成 PDF、保存 elements.yaml。

首次使用：在 skill 根目录执行 `uv sync`。所有命令从 skill 根目录跑。

## 核心机制

**减法切片**：fragment 不是从空白模板开始拼装，而是复制原始报告整包，再按锚点删掉不需要的内容。原报告里所有图表、嵌入对象、引用关系都自动保留。

**两种容器**：
- 节容器：用 `outer_before` / `outer_after` 在 body 顶层切一段
- cell 容器：用 `cell_path` 直接定位某个表格单元格

**容器内剥离**（可选）：`inner_before` / `inner_after` 是按顺序紧贴容器开头/末尾的锚点列表，匹配上的元素丢弃（用来去掉每段开头的标题、Summary 标识等）。

## CLI

### inspect-docx

把 docx body 结构 dump 成 JSON，用于 LLM 找锚点。

```bash
uv run python scripts/cli.py inspect-docx <docx> [--max-chars 400]
```

返回 `body` 数组（每个顶层元素一条记录）和 `tables` 数组（每张顶层表展开成 rows × cells）。

### scan-template

列模板里所有字段的占位符位置 + 守卫关系。

```bash
uv run python scripts/cli.py scan-template <template.docx>
```

每个字段返回：
- `placeholders` 数组：每条含 `body_index` 或 `cell_path` 二选一
- `guarded_by`：包住本字段的最近 `{% if X %}` 的字段名（无则 null）
- `co_guarded`：同守卫块里的所有字段名

`cell_path` 形如 `[[0, 8, 1]]`：第 0 个顶层表的 (row=8, col=1) 格子；嵌套表追加 `(nested_seq, row, col)`。

### read-cell

按 `cell_path` 读 cell 内的纯文本，给 string 字段的提取用。

```bash
uv run python scripts/cli.py read-cell <docx> --cell-path-json <path-to-cellpath.json>
```

cellpath.json 内容形如 `[[0, 8, 1]]`。返回 `paragraphs` 数组和 `joined`（用 `\n` 拼接）。
拿到文本后由调用方按 `schema.prompt` 拆字段。

### slice

按锚点切 fragment.docx。

```bash
# 节容器
uv run python scripts/cli.py slice <report.docx> \
  --out <out.docx> \
  --outer-before "<text>" \
  --outer-after "<text>" \
  [--inner-before "<a1>" "<a2>" ...] \
  [--inner-after  "<a1>" "<a2>" ...]

# cell 容器
uv run python scripts/cli.py slice <report.docx> \
  --out <out.docx> \
  --cell-path-json <cellpath.json> \
  [--inner-before "<a1>" ...]
```

锚点匹配规则：归一化（NBSP→空格、折叠空白、strip）后严格 `==`。**不支持子串、不支持模糊。**

`outer_before` / `outer_after` 必须在 body 里精确命中 0 或 1 次：
- 0 次 → 失败，返回 `{"diagnosis": {"phase": "outer_before", "match_count": 0}}`
- 多次 → 失败，返回 `match_count: N`，请用更长更独特的锚点

切片后产物的形态保证：
- body 内不含中间 `<w:sectPr>` 段（节属性已剥离）
- 头尾纯空段已删
- 末尾保留游离 `<w:sectPr>`（docx 合法性）

### validate-fragment

校验 fragment.docx 形态。

```bash
uv run python scripts/cli.py validate-fragment <fragment.docx>
```

成功返回 `{"valid": true, "paragraph_count": N, "table_count": N}`。

### write-result / validate-result

写读 `result.json`（`results` + `issues` 结构）。

```bash
echo '{"results": {...}, "issues": [...]}' \
  | uv run python scripts/cli.py write-result --output <result.json>

uv run python scripts/cli.py validate-result \
  --result-json <result.json> \
  --schema <schema.yaml> \
  --template <template.docx>
```

`validate-result` 校验：必填字段是否在 `results`；fragment 字段值是否是有效路径；守卫一致性（同 `co_guarded` 槽位部分有值部分缺值时报 `slot_incomplete`）。

## 工作流

参见 [references/extraction-workflow.md](references/extraction-workflow.md)。

## 失败处理

每条 `slice` 失败都带 `diagnosis`，含 `phase`（哪一步出错）、`anchor_text`、`match_count`。调用方用这些信息判断是改锚点重试，还是回退到 LLM 全局扫（L3）。

详细见 [references/anchor-resolution.md](references/anchor-resolution.md)。
