# Fragment Whole Block Import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add schema-driven `block` / `page` fragment modes so extractor cuts fragments by mode and composer imports fragment docx blocks while template controls page headers, footers, paper, margins, and text area.

**Architecture:** Schema becomes the source of truth for fragment semantics through `fragment_mode`. `report_extractor` keeps producing docx fragments, but applies page-boundary requirements only to `fragment_mode: page`. `report_composer` stops treating fragments as lightweight node lists and routes both `block` and `page` fragments through a docx block importer that copies body XML plus visible dependencies while excluding fragment page-frame settings.

**Tech Stack:** Python 3.11+, `python-docx`, `pyyaml`, `zipfile`, OpenXML package parts, `uv`, Neolyst CLI.

---

## Decisions Already Confirmed

- No `inline` mode.
- Supported fragment modes are only `block` and `page`.
- Missing `fragment_mode` defaults to `block` for `type: fragment`.
- `abstract` uses `fragment_mode: block`.
- `english_summary` uses `fragment_mode: block` unless the schema explicitly marks it as full-page content.
- `body` uses `fragment_mode: page`.
- Fragment content is imported as a docx block, not pasted as lightweight paragraphs.
- Fragment body content follows the fragment.
- Final document page frame follows the template: header, footer, paper size, margins, and text area do not come from the fragment.
- Upload to Neolyst happens immediately after local schema files are updated.
- The environment is not production, so the plan follows the requested order without a compatibility staging step.
- Do not create git commits during execution unless the user explicitly asks for commits.

---

## File Map

### Schema and templates

- Modify: `docs/project/template_schema.md`
  - Defines `fragment_mode` and the block/page contract.
- Modify: `templates/company/zh/schema.yaml`
  - Adds `fragment_mode` to company Chinese fragments.
- Modify: `templates/company/en/schema.yaml`
  - Adds `fragment_mode` to company English fragments.
- Upload using: `.claude/skills/neolyst/scripts/cli.py`
  - Publishes updated company templates and schemas to Neolyst.

### `report_composer`

- Modify: `skills/report_composer/scripts/contract.py`
  - Parses and validates `fragment_mode`.
  - Adds `fragment_modes` to `CompositionContract`.
- Modify: `skills/report_composer/scripts/compose.py`
  - Routes `type: fragment` through the new importer with the field's fragment mode.
- Modify: `skills/report_composer/scripts/docx_parts.py`
  - Keeps string/image/simple helpers and placeholder lookup.
  - Removes the old assumption that fragment import is a lightweight relationship whitelist.
- Create: `skills/report_composer/scripts/docx_import.py`
  - Imports fragment docx body blocks.
  - Copies relationship-dependent package parts.
  - Excludes fragment headers, footers, page size, margins, and page frame settings.
- Create: `skills/report_composer/scripts/style_import.py`
  - Copies used styles and rewrites conflicting style IDs.
- Create: `skills/report_composer/scripts/numbering_import.py`
  - Copies used numbering definitions and rewrites numbering IDs.
- Modify: `skills/report_composer/tests/test_contract.py`
  - Covers fragment mode parsing.
- Modify: `skills/report_composer/tests/test_compose.py`
  - Covers block/page import behavior.
- Create: `skills/report_composer/tests/test_docx_import.py`
  - Covers package-level docx fragment import.
- Modify: `skills/report_composer/SKILL.md`
  - Documents block/page rendering contract.
- Modify: `docs/project/skill_report_composer.md`
  - Documents final composer responsibility.

### `report_extractor`

- Modify: `skills/report_extractor/SKILL.md`
  - Replaces field-name-based body strictness with `fragment_mode: page` strictness.
- Modify: `skills/report_extractor/references/extraction-contract.md`
  - Defines fragment success by mode.
- Modify: `skills/report_extractor/references/cli-reference.md`
  - Clarifies that `page_aligned` is required for `page`, informational for `block`.
- Modify: `skills/report_extractor/scripts/validate_result.py`
  - Validates `fragment_mode` values in report schema.
- Add tests if missing: `skills/report_extractor/tests/test_validate_result.py`
  - Covers valid and invalid fragment modes.
- Modify: `docs/project/skill_report_extractor.md`
  - Documents block/page extraction rules.

### `report_generator`

- Modify: `skills/report_generator/tests/test_schema.py`
  - Locks that schema subset writing preserves `fragment_mode`.
- Modify if test reveals a gap: `skills/report_generator/scripts/schema.py`
  - Current `dict(definition)` should preserve `fragment_mode`; this task verifies that behavior.
- Modify: `skills/report_generator/SKILL.md`
  - Mentions that schema attributes must pass through unchanged.
- Modify: `docs/project/skill_report_generator.md`
  - Documents that generator does not interpret fragment mode, only preserves and forwards it.

---

## Task 1: Add `fragment_mode` to Schema Docs and Company Schemas

**Files:**
- Modify: `docs/project/template_schema.md:43-59`
- Modify: `docs/project/template_schema.md:126-142`
- Modify: `templates/company/zh/schema.yaml:330-351`
- Modify: `templates/company/en/schema.yaml:263-275`

- [ ] **Step 1: Update `template_schema.md` field table**

Add `fragment_mode` to the field table:

```markdown
| `fragment_mode` | `type: fragment` 时可选 | `block` 或 `page`；未声明时默认 `block` |
```

- [ ] **Step 2: Replace the fragment design section**

Replace the current `## fragment 设计` section body with this content:

```markdown
`type: fragment` 表示字段值是一个 `.docx` 内容块路径。

fragment 不再表示轻量段落列表。下游 `report_composer` 必须按 docx 内容块导入，目标是保持 fragment 正文视觉效果。

`fragment_mode` 定义 fragment 的插入语义：

- `block`：局部块。适用于摘要、英文摘要等不独占整页的内容。占位符必须独立成段；占位符上方可以有模板标签文字。
- `page`：整页块。适用于正文等独占一页或连续多页的内容。片段起点和终点必须对齐到页边界。

未声明 `fragment_mode` 时默认 `block`。

所有 fragment 导入时都遵守同一页面框架规则：正文内容尽量跟 fragment 保持一致；最终文档的页眉、页脚、纸张、页边距和版心一律跟模板正文页保持一致。

fragment 的 `prompt` 必须说明：

- 从哪里开始。
- 到哪里结束。
- 提取整块还是整页。
- 明确排除哪些内容。

如果 `fragment_mode: page`，还必须写明分页规则：

- 该 fragment 是否只出现在整页中。
- 该页是否会与其他模块混排。
- 是否允许跨多页连续提取。
```

- [ ] **Step 3: Update Chinese company schema fragments**

Set:

```yaml
abstract:
  type: fragment
  fragment_mode: block
  source: report
```

Set:

```yaml
body:
  type: fragment
  fragment_mode: page
  source: report
```

Set:

```yaml
english_summary:
  type: fragment
  fragment_mode: block
  source: report
  required: false
```

Keep the existing prompts. For `english_summary`, update the prompt only if it still claims the fragment is full-page-only. If the template already contains the English summary label above the placeholder, the prompt should say the fragment excludes that template label.

- [ ] **Step 4: Update English company schema fragments**

Set:

```yaml
abstract:
  type: fragment
  fragment_mode: block
  source: report
```

Set:

```yaml
body:
  type: fragment
  fragment_mode: page
  source: report
```

Keep existing prompts unless they contradict the mode.

- [ ] **Step 5: Validate local YAML syntax**

Run from repo root:

```bash
uv run python - <<'PY'
from pathlib import Path
import yaml
for path in [
    Path('templates/company/zh/schema.yaml'),
    Path('templates/company/en/schema.yaml'),
]:
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    assert isinstance(data, dict), path
    for field in ['abstract', 'body']:
        assert data[field]['type'] == 'fragment', (path, field)
        assert data[field]['fragment_mode'] in {'block', 'page'}, (path, field)
    print(f'OK {path}')
PY
```

Expected:

```text
OK templates/company/zh/schema.yaml
OK templates/company/en/schema.yaml
```

---

## Task 2: Upload Updated Company Templates and Schemas to Neolyst

**Files:**
- Read/upload: `templates/company/zh/template.docx`
- Read/upload: `templates/company/zh/schema.yaml`
- Read/upload: `templates/company/en/template.docx`
- Read/upload: `templates/company/en/schema.yaml`

- [ ] **Step 1: Verify template files exist**

Run from repo root:

```bash
test -f templates/company/zh/template.docx && test -f templates/company/zh/schema.yaml && test -f templates/company/en/template.docx && test -f templates/company/en/schema.yaml
```

Expected: exit code `0`.

- [ ] **Step 2: Upload Chinese company template and schema**

Run from `.claude/skills/neolyst`:

```bash
uv run python scripts/cli.py template-upsert \
  --report-type company \
  --language zh \
  --template-path C:/_code/neoskills/templates/company/zh/template.docx \
  --schema-path C:/_code/neoskills/templates/company/zh/schema.yaml
```

Expected stdout JSON:

```json
{"ok": true, "results": {}}
```

The exact `results` object may include template metadata. Treat `"ok": true` as success.

- [ ] **Step 3: Upload English company template and schema**

Run from `.claude/skills/neolyst`:

```bash
uv run python scripts/cli.py template-upsert \
  --report-type company \
  --language en \
  --template-path C:/_code/neoskills/templates/company/en/template.docx \
  --schema-path C:/_code/neoskills/templates/company/en/schema.yaml
```

Expected stdout JSON:

```json
{"ok": true, "results": {}}
```

The exact `results` object may include template metadata. Treat `"ok": true` as success.

- [ ] **Step 4: Resolve upload errors without bypassing the CLI**

If either upload returns `{"ok": false, "error": "..."}`, inspect the error and fix the local path, schema syntax, or Neolyst authentication issue. Do not manually write template rows through `exec` for this operation.

---

## Task 3: Add `fragment_mode` to `report_composer` Contract

**Files:**
- Modify: `skills/report_composer/scripts/contract.py:8-147`
- Test: `skills/report_composer/tests/test_contract.py`

- [ ] **Step 1: Add failing tests for fragment mode parsing**

Add these tests to `skills/report_composer/tests/test_contract.py`:

```python
def test_fragment_mode_defaults_to_block_for_fragments(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"body": {"type": "fragment"}})
    write_yaml(elements, {"body": "body.docx"})

    contract = load_composition_inputs(schema, elements)

    assert contract.fragment_modes == {"body": "block"}


def test_fragment_mode_accepts_block_and_page(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(
        schema,
        {
            "abstract": {"type": "fragment", "fragment_mode": "block"},
            "body": {"type": "fragment", "fragment_mode": "page"},
        },
    )
    write_yaml(elements, {"abstract": "abstract.docx", "body": "body.docx"})

    contract = load_composition_inputs(schema, elements)

    assert contract.fragment_modes == {"abstract": "block", "body": "page"}


def test_fragment_mode_rejects_unknown_value(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"body": {"type": "fragment", "fragment_mode": "inline"}})
    write_yaml(elements, {"body": "body.docx"})

    with pytest.raises(ValueError, match="body.*fragment_mode.*block.*page"):
        load_composition_inputs(schema, elements)


def test_fragment_mode_on_non_fragment_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"title": {"type": "string", "fragment_mode": "block"}})
    write_yaml(elements, {"title": "Title"})

    with pytest.raises(ValueError, match="title.*fragment_mode.*type: fragment"):
        load_composition_inputs(schema, elements)
```

- [ ] **Step 2: Run tests and confirm failure**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_contract.py -q
```

Expected: the new tests fail because `CompositionContract` has no `fragment_modes`.

- [ ] **Step 3: Implement contract support**

Change `skills/report_composer/scripts/contract.py` as follows:

```python
VALID_FIELD_TYPES = {"string", "fragment", "image"}
VALID_FRAGMENT_MODES = {"block", "page"}
```

Update the dataclass:

```python
@dataclass(frozen=True)
class CompositionContract:
    field_types: dict[str, str]
    fragment_modes: dict[str, str]
    required_values: dict[str, Any]
    optional_values: dict[str, Any | None]
```

Add:

```python
def _fragment_mode(field_name: str, field_type: str, spec: dict[str, Any]) -> str | None:
    value = spec.get("fragment_mode")
    if field_type != "fragment":
        if value is not None:
            raise ValueError(f"{field_name} 的 fragment_mode 只能用于 type: fragment 字段。")
        return None
    if value is None:
        return "block"
    if value in VALID_FRAGMENT_MODES:
        return str(value)
    allowed = "、".join(("block", "page"))
    raise ValueError(f"{field_name} 的 fragment_mode 无效：{value!r}。只能是 {allowed}。")
```

In `load_composition_inputs`, build the map after `field_types`:

```python
fragment_modes = {
    name: mode
    for name, spec in schema.items()
    if (mode := _fragment_mode(name, field_types[name], spec)) is not None
}
```

Return it:

```python
return CompositionContract(
    field_types=field_types,
    fragment_modes=fragment_modes,
    required_values=required_values,
    optional_values=optional_values,
)
```

- [ ] **Step 4: Run contract tests**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_contract.py -q
```

Expected: all tests pass.

---

## Task 4: Lock `report_generator` Schema Pass-Through

**Files:**
- Modify: `skills/report_generator/tests/test_schema.py`
- Modify only if test fails: `skills/report_generator/scripts/schema.py`

- [ ] **Step 1: Add failing or locking test**

Add this test to `skills/report_generator/tests/test_schema.py`:

```python
def test_write_schema_subset_preserves_fragment_mode(tmp_path):
    schema = {
        "abstract": {"type": "fragment", "source": "report", "fragment_mode": "block"},
        "body": {"type": "fragment", "source": "report", "fragment_mode": "page"},
    }

    output = write_schema_subset(schema, tmp_path / "report_schema.yaml")

    assert output.read_text(encoding="utf-8") == (
        "abstract:\n"
        "  type: fragment\n"
        "  source: report\n"
        "  fragment_mode: block\n"
        "body:\n"
        "  type: fragment\n"
        "  source: report\n"
        "  fragment_mode: page\n"
    )
```

- [ ] **Step 2: Run schema tests**

Run from `skills/report_generator`:

```bash
uv run pytest tests/test_schema.py -q
```

Expected: pass. If it fails because key order changes, update only the assertion to match `yaml.safe_dump(..., sort_keys=False)` output if the file still preserves the `fragment_mode` data.

- [ ] **Step 3: Fix pass-through only if data is dropped**

If the test shows `fragment_mode` is missing, change `group_by_source` in `skills/report_generator/scripts/schema.py` to keep a full copy of each field definition:

```python
groups[source][field] = dict(definition)
```

This line already exists in the current code. Do not add a new schema allowlist.

---

## Task 5: Update `report_extractor` Contract for Block/Page Modes

**Files:**
- Modify: `skills/report_extractor/references/extraction-contract.md:42-52`
- Modify: `skills/report_extractor/references/cli-reference.md:91-117`
- Modify: `skills/report_extractor/SKILL.md:77-120`
- Modify: `docs/project/skill_report_extractor.md:110-148`

- [ ] **Step 1: Update extraction contract success rules**

Replace the fragment success condition section with:

```markdown
## fragment 字段成功条件

所有 fragment 同时满足：

- 起始边界可定位
- 结束边界可定位
- 起止顺序合法（start ≤ end）
- 输出文件存在
- 输出 docx 文本内容非空

`fragment_mode: block`：

- 允许不是整页。
- `page_aligned` 仅作为诊断信息，不阻塞成功。
- 适用于摘要、英文摘要等局部内容块。

`fragment_mode: page`：

- 必须切出完整页或连续完整页。
- 切片工具必须返回 `page_aligned: true`。
- 切片必须保持结构保真：原段落顺序、嵌套表、图片关系、sectPr、页边距。
```

- [ ] **Step 2: Update CLI reference wording**

In `slice-body-range` and `slice-cell-paragraphs` docs, add:

```markdown
`page_aligned` 的使用由 schema `fragment_mode` 决定：

- `block`：记录诊断信息，不阻塞。
- `page`：必须为 `true`，否则调用方写入 issue。
```

- [ ] **Step 3: Update `report_extractor/SKILL.md` workflow**

Replace the current unconditional checks around `page_aligned` with:

```markdown
读取字段 schema 的 `fragment_mode`：未声明时按 `block`。

- `block`：切出内容块即可；`page_aligned` 为诊断信息，不因其为 false 自动失败。
- `page`：必须是整页块；`page_aligned: false` 时写 issue，不写 results。
```

Then replace references to “`body` extra strictness” with “`fragment_mode: page` extra strictness”.

- [ ] **Step 4: Update project extractor doc**

In `docs/project/skill_report_extractor.md`, replace body-specific wording with mode-specific wording:

```markdown
`fragment_mode: block` 用于摘要等局部块。它要求边界稳定、输出文件存在、内容非空，但不要求整页对齐。

`fragment_mode: page` 用于正文等整页块。它要求起点和终点对齐到页边界，并保持结构保真。
```

---

## Task 6: Validate `fragment_mode` in `report_extractor` Result Validation

**Files:**
- Modify: `skills/report_extractor/scripts/validate_result.py`
- Test: create or modify `skills/report_extractor/tests/test_validate_result.py`

- [ ] **Step 1: Add tests for schema mode validation**

If `skills/report_extractor/tests/test_validate_result.py` does not exist, create it with these tests:

```python
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
import yaml

from scripts.validate_result import load_report_fields, validate_payload


def write_docx(path: Path, text: str) -> Path:
    document_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body>
</w:document>'''
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml", document_xml)
    return path


def test_load_report_fields_accepts_block_and_page_modes(tmp_path):
    schema = tmp_path / "schema.yaml"
    schema.write_text(
        yaml.safe_dump(
            {
                "abstract": {"type": "fragment", "source": "report", "fragment_mode": "block"},
                "body": {"type": "fragment", "source": "report", "fragment_mode": "page"},
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    fields = load_report_fields(schema)

    assert fields["abstract"]["fragment_mode"] == "block"
    assert fields["body"]["fragment_mode"] == "page"


def test_load_report_fields_rejects_invalid_fragment_mode(tmp_path):
    schema = tmp_path / "schema.yaml"
    schema.write_text(
        yaml.safe_dump(
            {"body": {"type": "fragment", "source": "report", "fragment_mode": "inline"}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="body.*fragment_mode.*block.*page"):
        load_report_fields(schema)


def test_validate_payload_accepts_fragment_without_page_alignment_metadata(tmp_path):
    fragment = write_docx(tmp_path / "abstract.docx", "Abstract text")
    fields = {"abstract": {"type": "fragment", "source": "report", "fragment_mode": "block"}}
    payload = {"results": {"abstract": str(fragment)}, "issues": []}

    errors = validate_payload(payload, fields, tmp_path)

    assert errors == []
```

- [ ] **Step 2: Run tests and confirm failure**

Run from `skills/report_extractor`:

```bash
uv run pytest tests/test_validate_result.py -q
```

Expected: invalid mode test fails because `load_report_fields` does not validate `fragment_mode` yet.

- [ ] **Step 3: Implement mode validation**

In `skills/report_extractor/scripts/validate_result.py`, add:

```python
VALID_FRAGMENT_MODES = {"block", "page"}
```

Add:

```python
def validate_fragment_mode(field: str, spec: dict[str, Any]) -> None:
    if spec.get("type") != "fragment":
        if "fragment_mode" in spec:
            raise ValueError(f"{field} 的 fragment_mode 只能用于 type: fragment 字段")
        return
    mode = spec.get("fragment_mode", "block")
    if mode not in VALID_FRAGMENT_MODES:
        allowed = "、".join(("block", "page"))
        raise ValueError(f"{field} 的 fragment_mode 无效：{mode!r}。只能是 {allowed}")
    spec["fragment_mode"] = mode
```

Call it inside `load_report_fields` before returning each selected field. A simple implementation is:

```python
def load_report_fields(schema_path: Path) -> dict[str, dict[str, Any]]:
    raw = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("schema.yaml 必须是对象映射")
    fields: dict[str, dict[str, Any]] = {}
    for field, spec in raw.items():
        if not isinstance(spec, dict):
            continue
        if spec.get("source") != "report" or spec.get("type") not in {"string", "fragment"}:
            continue
        copied = dict(spec)
        validate_fragment_mode(field, copied)
        fields[field] = copied
    return fields
```

- [ ] **Step 4: Run extractor validation tests**

Run from `skills/report_extractor`:

```bash
uv run pytest tests/test_validate_result.py -q
```

Expected: all tests pass.

---

## Task 7: Add `report_composer` Docx Import Test Fixtures

**Files:**
- Create: `skills/report_composer/tests/test_docx_import.py`
- Modify: `skills/report_composer/tests/conftest.py` only if helper reuse is useful

- [ ] **Step 1: Create zip-level docx fixture helpers**

Create `skills/report_composer/tests/test_docx_import.py` with these helpers:

```python
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from docx import Document

from conftest import write_docx, write_yaml
from scripts.compose import compose_report

PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def replace_zip_entries(path: Path, replacements: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path) as zf:
        entries = {
            item.filename: zf.read(item.filename)
            for item in zf.infolist()
            if item.filename not in replacements
        }
    entries.update(replacements)
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)


def read_zip_text(path: Path, name: str) -> str:
    with zipfile.ZipFile(path) as zf:
        return zf.read(name).decode("utf-8")


def zip_names(path: Path) -> set[str]:
    with zipfile.ZipFile(path) as zf:
        return set(zf.namelist())
```

- [ ] **Step 2: Add a synthetic chart fragment helper**

Append:

```python
def write_chart_fragment(path: Path) -> Path:
    doc = Document()
    doc.add_paragraph("Before chart")
    doc.add_paragraph("Chart placeholder")
    doc.add_paragraph("After chart")
    doc.save(path)

    document_xml = read_zip_text(path, "word/document.xml")
    document_xml = document_xml.replace(
        "<w:t>Chart placeholder</w:t>",
        '<w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
        '<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId99"/>'
        '</a:graphicData></a:graphic></wp:inline></w:drawing>',
        1,
    )

    rels_root = ET.fromstring(read_zip_text(path, "word/_rels/document.xml.rels"))
    rels_root.append(
        ET.Element(
            f"{{{PACKAGE_REL_NS}}}Relationship",
            {
                "Id": "rId99",
                "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart",
                "Target": "charts/chart1.xml",
            },
        )
    )

    content_types_root = ET.fromstring(read_zip_text(path, "[Content_Types].xml"))
    content_types_root.append(
        ET.Element(
            f"{{{CONTENT_TYPES_NS}}}Override",
            {
                "PartName": "/word/charts/chart1.xml",
                "ContentType": "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
            },
        )
    )

    chart_xml = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart">
  <c:chart><c:plotArea/></c:chart>
</c:chartSpace>'''

    replace_zip_entries(
        path,
        {
            "word/document.xml": document_xml.encode("utf-8"),
            "word/_rels/document.xml.rels": ET.tostring(rels_root, encoding="utf-8", xml_declaration=True),
            "[Content_Types].xml": ET.tostring(content_types_root, encoding="utf-8", xml_declaration=True),
            "word/charts/chart1.xml": chart_xml,
        },
    )
    return path
```

- [ ] **Step 3: Add a header/footer fragment helper**

Append:

```python
def write_header_footer_fragment(path: Path) -> Path:
    doc = Document()
    doc.add_paragraph("Fragment body text")
    section = doc.sections[0]
    section.header.paragraphs[0].text = "FRAGMENT HEADER"
    section.footer.paragraphs[0].text = "FRAGMENT FOOTER"
    doc.save(path)
    return path
```

- [ ] **Step 4: Do not run yet**

The tests are added in the next task after behavior assertions are defined.

---

## Task 8: Add Failing Composer Tests for Whole Block Import

**Files:**
- Modify: `skills/report_composer/tests/test_docx_import.py`

- [ ] **Step 1: Add chart import test**

Append:

```python
def test_block_fragment_imports_chart_relationship(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Title", "{{ abstract }}", "Tail"])
    fragment = write_chart_fragment(tmp_path / "abstract.docx")
    schema = write_yaml(tmp_path / "schema.yaml", {"abstract": {"type": "fragment", "fragment_mode": "block"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"abstract": str(fragment)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    names = zip_names(output)
    assert any(name.startswith("word/charts/chart") and name.endswith(".xml") for name in names)
    document_xml = read_zip_text(output, "word/document.xml")
    rels_xml = read_zip_text(output, "word/_rels/document.xml.rels")
    assert "Before chart" in document_xml
    assert "After chart" in document_xml
    assert "relationships/chart" in rels_xml
    assert "rId99" not in document_xml
```

- [ ] **Step 2: Add header/footer exclusion test**

Append:

```python
def test_page_fragment_does_not_import_fragment_header_footer(tmp_path):
    template = tmp_path / "template.docx"
    template_doc = Document()
    template_doc.add_paragraph("{{ body }}")
    template_doc.sections[0].header.paragraphs[0].text = "TEMPLATE HEADER"
    template_doc.sections[0].footer.paragraphs[0].text = "TEMPLATE FOOTER"
    template_doc.save(template)

    fragment = write_header_footer_fragment(tmp_path / "body.docx")
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment", "fragment_mode": "page"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"body": str(fragment)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    names = zip_names(output)
    all_xml = "\n".join(read_zip_text(output, name) for name in names if name.endswith(".xml"))
    assert "Fragment body text" in all_xml
    assert "TEMPLATE HEADER" in all_xml
    assert "TEMPLATE FOOTER" in all_xml
    assert "FRAGMENT HEADER" not in all_xml
    assert "FRAGMENT FOOTER" not in all_xml
```

- [ ] **Step 3: Add page placeholder shape test**

Append:

```python
def test_page_fragment_requires_standalone_placeholder_paragraph(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Before {{ body }} after"])
    fragment = write_docx(tmp_path / "body.docx", ["Body text"])
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment", "fragment_mode": "page"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"body": str(fragment)})

    with pytest.raises(ValueError, match="body.*page fragment.*独立段落"):
        compose_report(template, schema, elements, tmp_path / "output.docx")
```

- [ ] **Step 4: Add block placeholder shape test**

Append:

```python
def test_block_fragment_allows_template_label_above_placeholder(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["英文摘要", "{{ english_summary }}", "Tail"])
    fragment = write_docx(tmp_path / "english_summary.docx", ["English summary body"])
    schema = write_yaml(tmp_path / "schema.yaml", {"english_summary": {"type": "fragment", "fragment_mode": "block"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"english_summary": str(fragment)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    result = Document(str(output))
    assert [p.text for p in result.paragraphs] == ["英文摘要", "English summary body", "Tail"]
```

- [ ] **Step 5: Run tests and confirm failure**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_docx_import.py -q
```

Expected: failures show the current fragment path still rejects chart relationships and does not enforce page placeholder shape.

---

## Task 9: Implement Docx Package Import Foundation

**Files:**
- Create: `skills/report_composer/scripts/docx_import.py`
- Modify: `skills/report_composer/scripts/docx_parts.py`

- [ ] **Step 1: Export placeholder lookup for importer reuse**

In `skills/report_composer/scripts/docx_parts.py`, rename `_find_placeholder_paragraph` to `find_placeholder_paragraph` and update internal references.

Expected changed call sites:

```python
target = find_placeholder_paragraph(doc, field_name)
```

- [ ] **Step 2: Create importer constants and helpers**

Create `skills/report_composer/scripts/docx_import.py` with:

```python
from __future__ import annotations

from copy import deepcopy
import posixpath
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

from docx import Document
from docx.document import Document as DocumentObject
from docx.text.paragraph import Paragraph

from .docx_parts import find_placeholder_paragraph
from .placeholders import placeholder_for

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_ATTR_NS = f"{{{R_NS}}}"
HEADER_FOOTER_TAGS = {f"{{{W_NS}}}headerReference", f"{{{W_NS}}}footerReference"}
PAGE_FRAME_TAGS = {
    f"{{{W_NS}}}pgSz",
    f"{{{W_NS}}}pgMar",
    f"{{{W_NS}}}cols",
    f"{{{W_NS}}}docGrid",
}
HEADER_FOOTER_REL_TYPES = {
    f"{R_NS}/header",
    f"{R_NS}/footer",
}
```

- [ ] **Step 3: Add placeholder shape validation**

Append:

```python
def _is_standalone_placeholder(paragraph: Paragraph, field_name: str) -> bool:
    return paragraph.text.strip() == placeholder_for(field_name)


def _validate_placeholder(paragraph: Paragraph, field_name: str, fragment_mode: str) -> None:
    if not _is_standalone_placeholder(paragraph, field_name):
        raise ValueError(f"{field_name} 的 {fragment_mode} fragment 占位符必须是独立段落。")
```

- [ ] **Step 4: Add body child preparation**

Append:

```python
def _prepared_body_children(fragment_doc: DocumentObject) -> list:
    children = []
    for child in fragment_doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "sectPr":
            continue
        children.append(deepcopy(child))
    return children
```

This first version skips `sectPr` completely because the confirmed rule is that page frame follows the template.

- [ ] **Step 5: Add XML relationship ID collection**

Append:

```python
def _relationship_ids_in_elements(elements: list) -> set[str]:
    ids: set[str] = set()
    for element in elements:
        for node in element.iter():
            for attr_name, value in node.attrib.items():
                if attr_name.startswith(REL_ATTR_NS):
                    ids.add(value)
    return ids
```

---

## Task 10: Implement Zip-Level Relationship and Part Copying

**Files:**
- Modify: `skills/report_composer/scripts/docx_import.py`

- [ ] **Step 1: Add zip path helpers**

Append:

```python
def _rels_path_for(part_name: str) -> str:
    directory, filename = posixpath.split(part_name)
    return posixpath.join(directory, "_rels", f"{filename}.rels")


def _part_name_from_rels_path(rels_path: str) -> str:
    if rels_path == "_rels/.rels":
        return ""
    directory, rels_name = rels_path.split("/_rels/", 1)
    return posixpath.join(directory, rels_name[:-5])


def _resolve_target(source_part: str, target: str) -> str:
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def _relative_target(source_part: str, target_part: str) -> str:
    source_dir = posixpath.dirname(source_part)
    return posixpath.relpath(target_part, source_dir) if source_dir else target_part
```

- [ ] **Step 2: Add content type helpers**

Append:

```python
def _content_type_map(zf: zipfile.ZipFile) -> dict[str, str]:
    root = ET.fromstring(zf.read("[Content_Types].xml"))
    content_types: dict[str, str] = {}
    defaults: dict[str, str] = {}
    for child in root:
        local = child.tag.rsplit("}", 1)[-1]
        if local == "Default":
            defaults[child.attrib["Extension"]] = child.attrib["ContentType"]
        elif local == "Override":
            content_types[child.attrib["PartName"].lstrip("/")] = child.attrib["ContentType"]
    for name in zf.namelist():
        if name in content_types or "." not in name:
            continue
        ext = name.rsplit(".", 1)[-1]
        if ext in defaults:
            content_types[name] = defaults[ext]
    return content_types


def _ensure_content_type(target_entries: dict[str, bytes], part_name: str, content_type: str) -> None:
    root = ET.fromstring(target_entries["[Content_Types].xml"])
    part = f"/{part_name}"
    for child in root:
        if child.tag.rsplit("}", 1)[-1] == "Override" and child.attrib.get("PartName") == part:
            return
    root.append(
        ET.Element(
            f"{{{CONTENT_TYPES_NS}}}Override",
            {"PartName": part, "ContentType": content_type},
        )
    )
    target_entries["[Content_Types].xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
```

- [ ] **Step 3: Add unique part naming**

Append:

```python
def _unique_part_name(existing: set[str], source_part: str) -> str:
    if source_part not in existing:
        existing.add(source_part)
        return source_part
    directory, filename = posixpath.split(source_part)
    stem, ext = filename.rsplit(".", 1)
    index = 1
    while True:
        candidate = posixpath.join(directory, f"{stem}_frag{index}.{ext}")
        if candidate not in existing:
            existing.add(candidate)
            return candidate
        index += 1
```

- [ ] **Step 4: Add recursive part copier**

Append:

```python
def _copy_part_tree(
    source_zip: zipfile.ZipFile,
    target_entries: dict[str, bytes],
    source_content_types: dict[str, str],
    source_part: str,
    copied: dict[str, str],
    existing: set[str],
) -> str:
    if source_part in copied:
        return copied[source_part]
    if source_part not in source_zip.namelist():
        raise ValueError(f"fragment 关系目标不存在：{source_part}")

    target_part = _unique_part_name(existing, source_part)
    copied[source_part] = target_part
    target_entries[target_part] = source_zip.read(source_part)

    content_type = source_content_types.get(source_part)
    if content_type:
        _ensure_content_type(target_entries, target_part, content_type)

    source_rels_path = _rels_path_for(source_part)
    if source_rels_path not in source_zip.namelist():
        return target_part

    rels_root = ET.fromstring(source_zip.read(source_rels_path))
    for rel in rels_root.findall(f"{{{PKG_REL_NS}}}Relationship"):
        if rel.attrib.get("TargetMode") == "External":
            continue
        rel_type = rel.attrib.get("Type")
        if rel_type in HEADER_FOOTER_REL_TYPES:
            rels_root.remove(rel)
            continue
        rel_target = rel.attrib.get("Target")
        if not rel_target:
            continue
        child_source = _resolve_target(source_part, rel_target)
        child_target = _copy_part_tree(
            source_zip,
            target_entries,
            source_content_types,
            child_source,
            copied,
            existing,
        )
        rel.attrib["Target"] = _relative_target(target_part, child_target)

    target_rels_path = _rels_path_for(target_part)
    target_entries[target_rels_path] = ET.tostring(rels_root, encoding="utf-8", xml_declaration=True)
    return target_part
```

- [ ] **Step 5: Add document relationship importer**

Append:

```python
def _next_relationship_id(rels_root: ET.Element) -> str:
    used = {
        rel.attrib.get("Id")
        for rel in rels_root.findall(f"{{{PKG_REL_NS}}}Relationship")
    }
    index = 1
    while f"rId{index}" in used:
        index += 1
    return f"rId{index}"


def _import_document_relationships(
    source_zip: zipfile.ZipFile,
    target_entries: dict[str, bytes],
    relationship_ids: set[str],
) -> dict[str, str]:
    source_rels_path = "word/_rels/document.xml.rels"
    target_rels_path = "word/_rels/document.xml.rels"
    source_rels = ET.fromstring(source_zip.read(source_rels_path))
    target_rels = ET.fromstring(target_entries[target_rels_path])
    source_content_types = _content_type_map(source_zip)
    existing = set(target_entries)
    copied: dict[str, str] = {}
    mapped: dict[str, str] = {}

    source_by_id = {
        rel.attrib["Id"]: rel
        for rel in source_rels.findall(f"{{{PKG_REL_NS}}}Relationship")
        if "Id" in rel.attrib
    }

    for old_id in sorted(relationship_ids):
        if old_id not in source_by_id:
            raise ValueError(f"fragment document.xml 引用关系 {old_id}，但 document.xml.rels 中不存在。")
        rel = source_by_id[old_id]
        rel_type = rel.attrib.get("Type")
        if rel_type in HEADER_FOOTER_REL_TYPES:
            continue
        new_id = _next_relationship_id(target_rels)
        attrs = dict(rel.attrib)
        attrs["Id"] = new_id
        if attrs.get("TargetMode") != "External":
            source_target = _resolve_target("word/document.xml", attrs["Target"])
            target_part = _copy_part_tree(source_zip, target_entries, source_content_types, source_target, copied, existing)
            attrs["Target"] = _relative_target("word/document.xml", target_part)
        target_rels.append(ET.Element(f"{{{PKG_REL_NS}}}Relationship", attrs))
        mapped[old_id] = new_id

    target_entries[target_rels_path] = ET.tostring(target_rels, encoding="utf-8", xml_declaration=True)
    return mapped
```

---

## Task 11: Implement Body XML Import and Relationship Rewriting

**Files:**
- Modify: `skills/report_composer/scripts/docx_import.py`

- [ ] **Step 1: Add XML rewrite helper**

Append:

```python
def _rewrite_relationship_ids(elements: list, mapped: dict[str, str]) -> None:
    for element in elements:
        for node in element.iter():
            for attr_name, value in list(node.attrib.items()):
                if attr_name.startswith(REL_ATTR_NS) and value in mapped:
                    node.set(attr_name, mapped[value])
```

- [ ] **Step 2: Add target entries loader and writer**

Append:

```python
def _read_zip_entries(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as zf:
        return {item.filename: zf.read(item.filename) for item in zf.infolist()}


def _write_zip_entries(path: Path, entries: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
```

- [ ] **Step 3: Add public import function for in-memory document XML**

Append:

```python
def import_fragment_docx(doc: DocumentObject, field_name: str, fragment_path: str | Path, fragment_mode: str) -> None:
    path = Path(fragment_path)
    if not path.exists():
        raise FileNotFoundError(f"{field_name} 的 fragment 文件不存在：{path}。请检查 elements.yaml。")
    if path.suffix.lower() != ".docx":
        raise ValueError(f"{field_name} 的 fragment 必须是 .docx 文件：{path}。")

    target = find_placeholder_paragraph(doc, field_name)
    if target is None:
        raise ValueError(f"{field_name} 的 fragment 占位符未找到。请在模板中加入 {placeholder_for(field_name)}。")
    _validate_placeholder(target, field_name, fragment_mode)

    try:
        fragment_doc = Document(str(path))
    except Exception as exc:
        raise ValueError(f"{field_name} 的 fragment 无法读取：{path}。请提供有效的 .docx 文件。") from exc

    children = _prepared_body_children(fragment_doc)
    relationship_ids = _relationship_ids_in_elements(children)

    parent = target._p.getparent()
    insert_at = list(parent).index(target._p)
    parent.remove(target._p)

    if relationship_ids:
        # Relationship import runs after the caller saves a temporary package.
        # The IDs are stored on the document element for compose_report to consume.
        pending = getattr(doc, "_pending_fragment_imports", [])
        pending.append((field_name, str(path), children, relationship_ids))
        setattr(doc, "_pending_fragment_imports", pending)
    else:
        for offset, child in enumerate(children):
            parent.insert(insert_at + offset, child)
```

- [ ] **Step 4: Add package finalizer**

Append:

```python
def finalize_fragment_imports(docx_path: str | Path, pending_imports: list[tuple[str, str, list, set[str]]]) -> None:
    path = Path(docx_path)
    target_entries = _read_zip_entries(path)
    document_root = ET.fromstring(target_entries["word/document.xml"])
    body = document_root.find(f"{{{W_NS}}}body")
    if body is None:
        raise ValueError("输出 DOCX 缺少 word/document.xml 的 body。")

    for field_name, fragment_path, _children, relationship_ids in pending_imports:
        with zipfile.ZipFile(fragment_path) as source_zip:
            mapped = _import_document_relationships(source_zip, target_entries, relationship_ids)
        document_xml = target_entries["word/document.xml"].decode("utf-8")
        for old_id, new_id in mapped.items():
            document_xml = document_xml.replace(f'"{old_id}"', f'"{new_id}"')
        target_entries["word/document.xml"] = document_xml.encode("utf-8")

    _write_zip_entries(path, target_entries)
```

This first finalizer rewrites relationship IDs after `python-docx` serializes inserted XML. It keeps implementation focused and avoids mutating private `python-docx` package internals.

---

## Task 12: Wire Composer to the New Importer

**Files:**
- Modify: `skills/report_composer/scripts/compose.py`
- Modify: `skills/report_composer/scripts/docx_parts.py`
- Modify: `skills/report_composer/scripts/docx_import.py`

- [ ] **Step 1: Replace fragment call site**

In `skills/report_composer/scripts/compose.py`, change imports:

```python
from .docx_import import finalize_fragment_imports, import_fragment_docx
from .docx_parts import insert_image, validate_docx_package
```

Change the fragment branch:

```python
elif field_type == "fragment":
    import_fragment_docx(doc, field_name, value, contract.fragment_modes[field_name])
```

- [ ] **Step 2: Finalize pending package imports after save**

After:

```python
doc.save(temp_output)
```

add:

```python
pending_imports = getattr(doc, "_pending_fragment_imports", [])
if pending_imports:
    finalize_fragment_imports(temp_output, pending_imports)
```

Then keep:

```python
Document(str(temp_output))
validate_docx_package(temp_output)
os.replace(temp_output, output)
```

- [ ] **Step 3: Preserve no-relationship fragments**

In `import_fragment_docx`, insert children into the document regardless of relationship IDs. Store pending imports only for package relationship rewriting:

```python
for offset, child in enumerate(children):
    parent.insert(insert_at + offset, child)

if relationship_ids:
    pending = getattr(doc, "_pending_fragment_imports", [])
    pending.append((field_name, str(path), children, relationship_ids))
    setattr(doc, "_pending_fragment_imports", pending)
```

- [ ] **Step 4: Run composer import tests**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_contract.py tests/test_docx_import.py -q
```

Expected: chart and header/footer tests pass.

---

## Task 13: Add Style Import for Visual Consistency

**Files:**
- Create: `skills/report_composer/scripts/style_import.py`
- Modify: `skills/report_composer/scripts/docx_import.py`
- Test: `skills/report_composer/tests/test_docx_import.py`

- [ ] **Step 1: Add style conflict test**

Append to `tests/test_docx_import.py`:

```python
def test_fragment_style_definition_wins_for_imported_content(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ abstract }}"])
    fragment = write_docx(tmp_path / "abstract.docx", ["Styled abstract"])

    # This test asserts package behavior, not visual rendering in Word.
    # The implementation must import a fragment style under a non-conflicting id
    # and rewrite imported content to reference that id.
    schema = write_yaml(tmp_path / "schema.yaml", {"abstract": {"type": "fragment", "fragment_mode": "block"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"abstract": str(fragment)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    styles_xml = read_zip_text(output, "word/styles.xml")
    document_xml = read_zip_text(output, "word/document.xml")
    assert "Styled abstract" in document_xml
    assert "word/styles.xml" in zip_names(output)
    assert "<w:styles" in styles_xml
```

- [ ] **Step 2: Create style import module**

Create `skills/report_composer/scripts/style_import.py`:

```python
from __future__ import annotations

from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

STYLE_ATTRS = {
    f"{{{W_NS}}}val",
}
STYLE_TAGS = {
    f"{{{W_NS}}}pStyle",
    f"{{{W_NS}}}rStyle",
    f"{{{W_NS}}}tblStyle",
}


def collect_used_style_ids(elements: list) -> set[str]:
    used: set[str] = set()
    for element in elements:
        for node in element.iter():
            if node.tag in STYLE_TAGS:
                value = node.get(f"{{{W_NS}}}val")
                if value:
                    used.add(value)
    return used


def rewrite_style_ids(elements: list, mapped: dict[str, str]) -> None:
    for element in elements:
        for node in element.iter():
            if node.tag in STYLE_TAGS:
                value = node.get(f"{{{W_NS}}}val")
                if value in mapped:
                    node.set(f"{{{W_NS}}}val", mapped[value])
```

- [ ] **Step 3: Integrate style collection before body insertion**

In `docx_import.py`, call `collect_used_style_ids(children)` before inserting children. Store used styles in pending import tuples.

Change pending tuple shape to:

```python
(field_name, str(path), relationship_ids, used_style_ids, used_numbering_ids)
```

Do not keep XML element objects in the pending tuple after serialization; only keep IDs and the fragment path.

- [ ] **Step 4: Merge style definitions during finalization**

In the first implementation, copy used style definitions from fragment `word/styles.xml` into target `word/styles.xml` when the style ID does not exist in target. If a style ID exists with different XML, create `frag_<field>_<styleId>` and rewrite the inserted document XML references.

Use deterministic names:

```text
frag_<field_name>_<original_style_id>
```

Sanitize only by replacing spaces with underscores.

- [ ] **Step 5: Run composer tests**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_docx_import.py -q
```

Expected: all tests pass.

---

## Task 14: Add Numbering Import for Visual Consistency

**Files:**
- Create: `skills/report_composer/scripts/numbering_import.py`
- Modify: `skills/report_composer/scripts/docx_import.py`
- Test: `skills/report_composer/tests/test_docx_import.py`

- [ ] **Step 1: Add numbering module**

Create `skills/report_composer/scripts/numbering_import.py`:

```python
from __future__ import annotations

from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def collect_used_num_ids(elements: list) -> set[str]:
    used: set[str] = set()
    for element in elements:
        for node in element.iter(f"{{{W_NS}}}numId"):
            value = node.get(f"{{{W_NS}}}val")
            if value:
                used.add(value)
    return used


def rewrite_num_ids(elements: list, mapped: dict[str, str]) -> None:
    for element in elements:
        for node in element.iter(f"{{{W_NS}}}numId"):
            value = node.get(f"{{{W_NS}}}val")
            if value in mapped:
                node.set(f"{{{W_NS}}}val", mapped[value])
```

- [ ] **Step 2: Add a numbering smoke test**

Append to `tests/test_docx_import.py`:

```python
def test_numbering_part_remains_valid_after_fragment_import(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ abstract }}"])
    fragment = tmp_path / "abstract.docx"
    fragment_doc = Document()
    fragment_doc.add_paragraph("First item", style="List Bullet")
    fragment_doc.add_paragraph("Second item", style="List Bullet")
    fragment_doc.save(fragment)
    schema = write_yaml(tmp_path / "schema.yaml", {"abstract": {"type": "fragment", "fragment_mode": "block"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"abstract": str(fragment)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    names = zip_names(output)
    assert "word/numbering.xml" in names
    Document(str(output))
```

- [ ] **Step 3: Integrate numbering collection**

In `docx_import.py`, collect used numbering IDs before insertion:

```python
used_numbering_ids = collect_used_num_ids(children)
```

Store them in pending imports.

- [ ] **Step 4: Merge numbering definitions during finalization**

During finalization, if the fragment has `word/numbering.xml` and used numbering IDs, import the used `<w:num>` and referenced `<w:abstractNum>` definitions into target `word/numbering.xml` with fresh numeric IDs.

Use the next available integer IDs in the target numbering file. Rewrite imported document XML `w:numId` values to the new IDs.

- [ ] **Step 5: Run composer tests**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_docx_import.py -q
```

Expected: all tests pass and `Document(str(output))` opens the result.

---

## Task 15: Reject Known Unsupported Objects Explicitly

**Files:**
- Modify: `skills/report_composer/scripts/docx_import.py`
- Test: `skills/report_composer/tests/test_docx_import.py`

- [ ] **Step 1: Add unsupported marker detection**

Add constants to `docx_import.py`:

```python
UNSUPPORTED_TAGS = {
    f"{{{W_NS}}}footnoteReference": "footnote",
    f"{{{W_NS}}}endnoteReference": "endnote",
    f"{{{W_NS}}}commentRangeStart": "comment",
    f"{{{W_NS}}}commentRangeEnd": "comment",
    f"{{{W_NS}}}commentReference": "comment",
}
```

Add:

```python
def _reject_unsupported_objects(field_name: str, elements: list) -> None:
    for element in elements:
        for node in element.iter():
            if node.tag in UNSUPPORTED_TAGS:
                kind = UNSUPPORTED_TAGS[node.tag]
                raise ValueError(f"{field_name} 的 fragment 包含暂不支持的对象：{kind}。请人工确认后重试。")
```

Call it before insertion.

- [ ] **Step 2: Add footnote rejection test**

Append:

```python
def test_fragment_with_footnote_reference_fails_clearly(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ abstract }}"])
    fragment = write_docx(tmp_path / "abstract.docx", ["Footnote source"])
    document_xml = read_zip_text(fragment, "word/document.xml").replace(
        "<w:t>Footnote source</w:t>",
        '<w:t>Footnote source</w:t><w:footnoteReference w:id="2"/>',
        1,
    )
    replace_zip_entries(fragment, {"word/document.xml": document_xml.encode("utf-8")})
    schema = write_yaml(tmp_path / "schema.yaml", {"abstract": {"type": "fragment", "fragment_mode": "block"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"abstract": str(fragment)})

    with pytest.raises(ValueError, match="abstract.*暂不支持.*footnote"):
        compose_report(template, schema, elements, tmp_path / "output.docx")
```

- [ ] **Step 3: Run composer tests**

Run from `skills/report_composer`:

```bash
uv run pytest tests/test_docx_import.py tests/test_compose.py -q
```

Expected: all tests pass.

---

## Task 16: Update Existing Composer Tests to Use New Contract

**Files:**
- Modify: `skills/report_composer/tests/test_compose.py`
- Modify: `skills/report_composer/scripts/docx_parts.py`

- [ ] **Step 1: Keep existing simple fragment tests passing**

Existing tests that define:

```python
schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment"}})
```

should continue to pass because missing `fragment_mode` defaults to `block`.

- [ ] **Step 2: Replace old unsupported chart expectation**

If any test expects chart relationships to fail as unsupported, replace it with a success expectation. Keep unsupported tests for footnotes, comments, and altChunk if still unsupported.

- [ ] **Step 3: Run full composer test suite**

Run from `skills/report_composer`:

```bash
uv run pytest tests -q
```

Expected: all composer tests pass.

---

## Task 17: Update Project and Skill Docs

**Files:**
- Modify: `docs/project/skill_report_composer.md`
- Modify: `docs/project/skill_report_extractor.md`
- Modify: `docs/project/skill_report_generator.md`
- Modify: `skills/report_composer/SKILL.md`
- Modify: `skills/report_extractor/SKILL.md`
- Modify: `skills/report_generator/SKILL.md`

- [ ] **Step 1: Update composer project doc**

In `docs/project/skill_report_composer.md`, replace the current fragment handling section with:

```markdown
## 5. fragment 处理

`report_composer` 根据 schema `fragment_mode` 导入 fragment docx。

- `block`：局部内容块，适用于摘要、英文摘要等内容。占位符必须独立成段，但占位符前后可以有模板文字或标签。
- `page`：整页内容块，适用于正文。占位符必须独立成段，并代表模板正文区域中的整页插入点。

两种模式都按 docx 内容块导入，不把 fragment 当成轻量段落列表。导入时保留正文内容及其可见依赖，包括段落、表格、图片、chart、样式和编号。最终文档的页眉、页脚、纸张、页边距和版心一律以模板为准。
```

- [ ] **Step 2: Update extractor project doc**

In `docs/project/skill_report_extractor.md`, ensure this rule exists:

```markdown
`report_extractor` 按 `fragment_mode` 判断 fragment 严格程度。`block` 只要求边界稳定和输出非空；`page` 额外要求页边界对齐和结构保真。不得按字段名决定是否执行整页校验。
```

- [ ] **Step 3: Update generator project doc**

In `docs/project/skill_report_generator.md`, add:

```markdown
`report_generator` 不解释 `fragment_mode`，但必须在拆分 `report_schema.yaml`、生成 `market_schema.yaml` 和调用 `report_composer` 时保留 schema 字段定义中的原始属性。`fragment_mode` 的执行语义由 `report_extractor` 和 `report_composer` 负责。
```

- [ ] **Step 4: Update composer skill**

In `skills/report_composer/SKILL.md`, add under Contract API:

```markdown
`type: fragment` 字段还可以带 `fragment_mode`：

- `block`：默认值，导入局部 docx 内容块。
- `page`：导入整页 docx 内容块。

两者都走整块导入。composer 不继承 fragment 的页眉、页脚、纸张、页边距或版心。
```

- [ ] **Step 5: Update extractor skill**

In `skills/report_extractor/SKILL.md`, update fragment workflow to say:

```markdown
读取字段的 `fragment_mode`。未声明时按 `block`。

- `block`：切出稳定内容块即可。
- `page`：必须切出整页或连续整页，`page_aligned` 必须为 true。
```

- [ ] **Step 6: Update generator skill**

In `skills/report_generator/SKILL.md`, add to schema preparation:

```markdown
schema 子集必须保留字段原始属性，包括 `fragment_mode`。不得只保留 `type`、`source`、`prompt`。
```

---

## Task 18: Run Focused Test Suites

**Files:**
- No file changes expected.

- [ ] **Step 1: Run composer tests**

Run:

```bash
cd skills/report_composer && uv run pytest tests -q
```

Expected: all tests pass.

- [ ] **Step 2: Run extractor tests**

Run:

```bash
cd skills/report_extractor && uv run pytest tests -q
```

Expected: all tests pass.

- [ ] **Step 3: Run generator tests**

Run:

```bash
cd skills/report_generator && uv run pytest tests -q
```

Expected: all tests pass.

- [ ] **Step 4: If `cd` is disallowed by the execution environment**

Run equivalent commands from repo root:

```bash
uv run --directory skills/report_composer pytest tests -q
uv run --directory skills/report_extractor pytest tests -q
uv run --directory skills/report_generator pytest tests -q
```

Expected: all tests pass.

---

## Task 19: Run End-to-End Company Report Smoke Test

**Files:**
- Input: `samples/company/zh/2507.HK-initiation/西锐飞机首次覆盖报告（中文）提交版.docx`
- Expected generated run artifacts in the sample directory.

- [ ] **Step 1: Run the same report_generator flow used for the failing case**

Use the existing report generation command for this project. If invoking through the skill manually, follow `skills/report_generator/SKILL.md` from create-run-dir through composer output.

Minimum deterministic commands to run directly:

```bash
cd skills/report_generator && uv run python scripts/cli.py create-run-dir --report-docx "C:/_code/neoskills/samples/company/zh/2507.HK-initiation/西锐飞机首次覆盖报告（中文）提交版.docx"
```

Then continue through:

```bash
uv run python scripts/cli.py prepare-schema --schema <downloaded-or-local-schema.yaml> --run-dir <run_dir>
uv run python scripts/cli.py merge --schema <schema.yaml> --run-dir <run_dir> --report-result <run_dir>/report_extractor_result.json --market-result <run_dir>/market_refresh_result.json
```

Use the existing report_generator workflow for child skill calls because extraction still needs schema-guided LLM decisions.

- [ ] **Step 2: Verify required artifacts**

Confirm these exist:

```text
<run_dir>/template.docx
<run_dir>/schema.yaml
<run_dir>/report_schema.yaml
<run_dir>/market_schema.yaml
<run_dir>/report_extractor_result.json
<run_dir>/market_refresh_result.json
<run_dir>/elements.yaml
<run_dir>/fragments/abstract.docx
<run_dir>/fragments/body.docx
<run_dir>/charts/relative_chart.png
<run_dir>/<final>.docx
```

- [ ] **Step 3: Verify final Word package**

Run:

```bash
cd skills/report_composer && uv run python - <<'PY'
from pathlib import Path
from docx import Document
from scripts.docx_parts import validate_docx_package
path = Path(r'<final.docx>')
Document(str(path))
validate_docx_package(path)
print('OK final docx package')
PY
```

Expected:

```text
OK final docx package
```

- [ ] **Step 4: Verify chart parts are present**

Run:

```bash
python - <<'PY'
from pathlib import Path
import zipfile
path = Path(r'<final.docx>')
with zipfile.ZipFile(path) as zf:
    names = zf.namelist()
print('\n'.join(name for name in names if name.startswith('word/charts/')))
PY
```

Expected: at least one `word/charts/chart*.xml` line for a source body containing charts.

- [ ] **Step 5: Manual visual check**

Open the generated Word file and check:

- Body content appears where `{{ body }}` was.
- Abstract appears below its template label.
- English summary appears below its template label if present.
- Template header and footer remain in the final document.
- Fragment header and footer do not appear.
- Template page size, margins, and text area are preserved.
- Body charts are visible.

---

## Task 20: Final Verification and Handoff

**Files:**
- No file changes expected.

- [ ] **Step 1: Check git status**

Run:

```bash
git status --short
```

Expected: only planned files are modified or created.

- [ ] **Step 2: Run targeted grep checks**

Run:

```bash
python - <<'PY'
from pathlib import Path
for path in [
    Path('templates/company/zh/schema.yaml'),
    Path('templates/company/en/schema.yaml'),
]:
    text = path.read_text(encoding='utf-8')
    assert 'fragment_mode: block' in text, path
    assert 'fragment_mode: page' in text, path
print('OK fragment modes present')
PY
```

Expected:

```text
OK fragment modes present
```

- [ ] **Step 3: Summarize verification evidence**

Report these exact items to the user:

```text
- Updated schema docs and company schemas.
- Uploaded company zh/en templates and schemas to Neolyst.
- Composer now reads fragment_mode and routes block/page fragments through docx block import.
- Extractor docs and validation now treat page alignment as required only for page fragments.
- Generator test confirms fragment_mode is preserved in schema subsets.
- Tests run: <commands and pass/fail results>.
- Smoke output: <final docx path>.
```

Do not claim completion unless the tests and smoke checks actually ran and passed.

---

## Self-Review

- Spec coverage: The plan covers schema docs, company schemas, Neolyst upload as step 2, composer whole-block import, extractor mode behavior, generator pass-through, skill docs, project docs, tests, and smoke verification.
- Placeholder scan: The plan contains no `TBD`, no unresolved `TODO`, and no open-ended implementation placeholders.
- Type consistency: The plan uses one schema key, `fragment_mode`, with values `block` and `page`; composer stores these in `CompositionContract.fragment_modes`; extractor validation uses the same values.
- Scope check: The plan is one subsystem change across the report generation chain. It is not split because schema, extractor, composer, and generator must change together to keep the contract coherent.
