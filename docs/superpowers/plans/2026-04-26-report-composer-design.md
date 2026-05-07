# Report Composer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `skills/report_composer/`, a deterministic Word composer that reads `template.docx`, `schema.yaml`, and `elements.yaml`, then writes one final `.docx`.

**Architecture:** Keep the skill self-contained. `compose_report()` orchestrates schema loading, input validation, split placeholder repair, type-based replacement, output save, and residual placeholder validation. Field handling is dispatched only by schema `type`; field names are placeholder IDs, not business logic.

**Tech Stack:** Python 3.12, `python-docx`, `PyYAML`, `lxml`, `pytest`, `uv`.

---

## File Structure

- Create `skills/report_composer/SKILL.md`: concise runtime instructions, trigger scope, inputs, outputs, CLI/API use, and checks.
- Create `skills/report_composer/agents/openai.yaml`: UI metadata generated from the skill text.
- Create `skills/report_composer/scripts/__init__.py`: package marker only.
- Create `skills/report_composer/scripts/contract.py`: load schema/elements, normalize field contracts, validate required/optional fields, and reject unknown fields.
- Create `skills/report_composer/scripts/placeholders.py`: create `{{ field }}` patterns, repair split runs, locate placeholders in body paragraphs and nested tables, replace text, and clear optional placeholders.
- Create `skills/report_composer/scripts/docx_parts.py`: insert fragment `.docx` blocks and images at placeholder paragraphs, copy media relationships needed by deep-copied fragment XML, and check output readability.
- Create `skills/report_composer/scripts/compose.py`: public `compose_report(template_path, schema_path, elements_path, output_docx_path) -> Path`.
- Create `skills/report_composer/scripts/cli.py`: deterministic command-line wrapper around `compose_report()`.
- Create `skills/report_composer/tests/conftest.py`: test helpers for small `.docx`, YAML, and PNG fixtures created inside `tmp_path`.
- Create `skills/report_composer/tests/test_contract.py`: schema and elements validation tests.
- Create `skills/report_composer/tests/test_placeholders.py`: string replacement, split-run repair, optional clearing, and residual placeholder tests.
- Create `skills/report_composer/tests/test_compose.py`: end-to-end string, fragment, image, missing file, and no field-name-specific path tests.
- Do not modify existing skills except for reading old `report_maker` code as a technical reference.

## Validation Commands

- Baseline toolchain: `uv run --with pytest python -c "import docx, yaml, lxml, pytest; print('baseline ok')"`
- Contract tests: `uv run --with pytest pytest skills/report_composer/tests/test_contract.py -q`
- Placeholder tests: `uv run --with pytest pytest skills/report_composer/tests/test_placeholders.py -q`
- Composer tests: `uv run --with pytest pytest skills/report_composer/tests/test_compose.py -q`
- Full skill tests: `uv run --with pytest pytest skills/report_composer/tests -q`
- Import smoke: `uv run python -c "from pathlib import Path; from skills.report_composer.scripts.compose import compose_report; print(compose_report.__name__)"`
- Skill metadata smoke: `uv run python -c "from pathlib import Path; import yaml; p=Path('skills/report_composer/SKILL.md'); data=yaml.safe_load(p.read_text(encoding='utf-8').split('---',2)[1]); assert data['name']=='report_composer'; assert data['description']; print('skill metadata ok')"`

---

### Task 1: Scaffold Skill and Contract Tests

**Files:**
- Create: `skills/report_composer/SKILL.md`
- Create: `skills/report_composer/agents/openai.yaml`
- Create: `skills/report_composer/scripts/__init__.py`
- Create: `skills/report_composer/scripts/contract.py`
- Create: `skills/report_composer/tests/conftest.py`
- Create: `skills/report_composer/tests/test_contract.py`

- [ ] **Step 1: Create the skill folder with skill-creator**

Run from the worktree root:

```powershell
uv run python C:\Users\user\.codex\skills\.system\skill-creator\scripts\init_skill.py report_composer --path skills --resources scripts --interface display_name="Report Composer" --interface short_description="Compose final Word reports from schema elements" --interface default_prompt="Use $report_composer to compose a final Word report from template, schema, and elements files."
```

Expected: `skills/report_composer/` exists with `SKILL.md`, `agents/openai.yaml`, and `scripts/`.

- [ ] **Step 2: Write the failing contract tests**

Create `skills/report_composer/tests/test_contract.py`:

```python
from __future__ import annotations

import pytest
import yaml

from skills.report_composer.scripts.contract import load_composition_inputs


def write_yaml(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_loads_schema_and_elements_by_field_type(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}, "body": {"type": "fragment", "required": False}})
    write_yaml(elements, {"company": "Acme"})

    contract = load_composition_inputs(schema, elements)

    assert contract.required_values == {"company": "Acme"}
    assert contract.optional_values == {"body": None}
    assert contract.field_types == {"company": "string", "body": "fragment"}


def test_required_field_missing_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}})
    write_yaml(elements, {})

    with pytest.raises(ValueError, match="company.*缺失.*required"):
        load_composition_inputs(schema, elements)


def test_required_empty_field_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}})
    write_yaml(elements, {"company": "  "})

    with pytest.raises(ValueError, match="company.*为空"):
        load_composition_inputs(schema, elements)


def test_optional_empty_field_is_none(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"subtitle": {"type": "string", "required": False}})
    write_yaml(elements, {"subtitle": ""})

    contract = load_composition_inputs(schema, elements)

    assert contract.optional_values == {"subtitle": None}


def test_schema_extra_element_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}})
    write_yaml(elements, {"company": "Acme", "ticker": "ACME"})

    with pytest.raises(ValueError, match="ticker.*schema 外"):
        load_composition_inputs(schema, elements)


def test_unknown_field_type_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "number"}})
    write_yaml(elements, {"company": "Acme"})

    with pytest.raises(ValueError, match="company.*type.*string.*fragment.*image"):
        load_composition_inputs(schema, elements)
```

- [ ] **Step 3: Run contract tests to verify RED**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_contract.py -q
```

Expected: FAIL because `skills.report_composer.scripts.contract` or `load_composition_inputs` is missing.

- [ ] **Step 4: Implement `contract.py`**

Create `skills/report_composer/scripts/contract.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

VALID_FIELD_TYPES = {"string", "fragment", "image"}


@dataclass(frozen=True)
class CompositionContract:
    field_types: dict[str, str]
    required_values: dict[str, Any]
    optional_values: dict[str, Any | None]

    @property
    def values(self) -> dict[str, Any | None]:
        return {**self.required_values, **self.optional_values}


def _read_yaml_mapping(path: Path, label: str) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"{label} 不存在：{path}。请传入可读取的 YAML 文件。")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"{label} 无法解析：{path}。请检查 YAML 格式。") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{label} 必须是字段映射。请检查 {path}。")
    return data


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _field_type(field_name: str, spec: Any) -> str:
    if not isinstance(spec, dict):
        raise ValueError(f"{field_name} 的 schema 必须是映射。请补充 type。")
    field_type = spec.get("type")
    if field_type not in VALID_FIELD_TYPES:
        allowed = "、".join(sorted(VALID_FIELD_TYPES))
        raise ValueError(f"{field_name} 的 type 无效：{field_type!r}。只能是 {allowed}。")
    return str(field_type)


def load_composition_inputs(schema_path: str | Path, elements_path: str | Path) -> CompositionContract:
    schema = _read_yaml_mapping(Path(schema_path), "schema.yaml")
    elements = _read_yaml_mapping(Path(elements_path), "elements.yaml")

    field_types = {name: _field_type(name, spec) for name, spec in schema.items()}
    extra_fields = sorted(set(elements) - set(schema))
    if extra_fields:
        joined = ", ".join(extra_fields)
        raise ValueError(f"{joined} 是 schema 外字段。请删除 elements.yaml 中未声明的字段。")

    required_values: dict[str, Any] = {}
    optional_values: dict[str, Any | None] = {}
    for field_name, spec in schema.items():
        required = bool(spec.get("required", True))
        allow_empty = bool(spec.get("allow_empty", False))
        value = elements.get(field_name)
        if field_name not in elements or _is_empty(value):
            if required and not allow_empty:
                state = "缺失" if field_name not in elements else "为空"
                raise ValueError(f"{field_name} 是 required 字段但{state}。请在 elements.yaml 中提供有效值。")
            optional_values[field_name] = None
            continue
        if required:
            required_values[field_name] = value
        else:
            optional_values[field_name] = value

    return CompositionContract(
        field_types=field_types,
        required_values=required_values,
        optional_values=optional_values,
    )
```

- [ ] **Step 5: Run contract tests to verify GREEN**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_contract.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit Task 1**

Run:

```powershell
git add skills/report_composer
git commit -m "feat: add report composer contract"
```

Expected: commit succeeds.

---

### Task 2: Placeholder Repair and String Replacement

**Files:**
- Create: `skills/report_composer/scripts/placeholders.py`
- Create: `skills/report_composer/tests/test_placeholders.py`

- [ ] **Step 1: Write failing placeholder tests**

Create `skills/report_composer/tests/test_placeholders.py`:

```python
from __future__ import annotations

from docx import Document

from skills.report_composer.scripts.placeholders import (
    assert_no_placeholders,
    clear_placeholder,
    repair_split_placeholders,
    replace_string_placeholder,
)


def paragraph_texts(path):
    doc = Document(str(path))
    return [p.text for p in doc.paragraphs]


def test_replaces_string_placeholder(tmp_path):
    path = tmp_path / "template.docx"
    doc = Document()
    doc.add_paragraph("Company: {{ company }}")
    doc.save(path)

    output = tmp_path / "out.docx"
    doc = Document(str(path))
    replaced = replace_string_placeholder(doc, "company", "Acme")
    doc.save(output)

    assert replaced == 1
    assert paragraph_texts(output) == ["Company: Acme"]


def test_repairs_split_placeholder_runs(tmp_path):
    path = tmp_path / "template.docx"
    doc = Document()
    p = doc.add_paragraph()
    p.add_run("{{ com")
    p.add_run("pany }}")
    doc.save(path)

    doc = Document(str(path))
    repair_split_placeholders(doc)
    replaced = replace_string_placeholder(doc, "company", "Acme")

    assert replaced == 1
    assert doc.paragraphs[0].text == "Acme"


def test_replaces_placeholder_inside_table(tmp_path):
    doc = Document()
    table = doc.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Name {{ company }}"

    replaced = replace_string_placeholder(doc, "company", "Acme")

    assert replaced == 1
    assert table.cell(0, 0).text == "Name Acme"


def test_clears_optional_placeholder():
    doc = Document()
    doc.add_paragraph("Subtitle: {{ subtitle }}")

    cleared = clear_placeholder(doc, "subtitle")

    assert cleared == 1
    assert doc.paragraphs[0].text == "Subtitle: "


def test_assert_no_placeholders_fails_with_residual():
    doc = Document()
    doc.add_paragraph("Company {{ company }}")

    try:
        assert_no_placeholders(doc)
    except ValueError as exc:
        assert "company" in str(exc)
    else:
        raise AssertionError("expected residual placeholder failure")
```

- [ ] **Step 2: Run placeholder tests to verify RED**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_placeholders.py -q
```

Expected: FAIL because `placeholders.py` is missing.

- [ ] **Step 3: Implement generic placeholder operations**

Create `skills/report_composer/scripts/placeholders.py`:

```python
from __future__ import annotations

import re
from typing import Iterable

from docx.document import Document as DocumentObject
from docx.table import _Cell, Table
from docx.text.paragraph import Paragraph

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")


def placeholder_for(field_name: str) -> str:
    return "{{ " + field_name + " }}"


def _iter_table_paragraphs(table: Table) -> Iterable[Paragraph]:
    for row in table.rows:
        for cell in row.cells:
            yield from _iter_cell_paragraphs(cell)


def _iter_cell_paragraphs(cell: _Cell) -> Iterable[Paragraph]:
    yield from cell.paragraphs
    for table in cell.tables:
        yield from _iter_table_paragraphs(table)


def iter_paragraphs(doc: DocumentObject) -> Iterable[Paragraph]:
    yield from doc.paragraphs
    for table in doc.tables:
        yield from _iter_table_paragraphs(table)


def _replace_in_paragraph(paragraph: Paragraph, pattern: re.Pattern[str], value: str) -> bool:
    text = paragraph.text
    if not pattern.search(text):
        return False
    first_run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
    first_run.text = pattern.sub(value, text)
    for run in paragraph.runs[1:]:
        run.text = ""
    return True


def _pattern(field_name: str) -> re.Pattern[str]:
    return re.compile(r"\{\{\s*" + re.escape(field_name) + r"\s*\}\}")


def repair_split_placeholders(doc: DocumentObject) -> None:
    for paragraph in iter_paragraphs(doc):
        text = paragraph.text
        if "{{" not in text or "}}" not in text:
            continue
        if PLACEHOLDER_RE.search(text):
            first_run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            first_run.text = text
            for run in paragraph.runs[1:]:
                run.text = ""


def replace_string_placeholder(doc: DocumentObject, field_name: str, value: str) -> int:
    pattern = _pattern(field_name)
    count = 0
    for paragraph in iter_paragraphs(doc):
        if _replace_in_paragraph(paragraph, pattern, str(value)):
            count += 1
    return count


def clear_placeholder(doc: DocumentObject, field_name: str) -> int:
    return replace_string_placeholder(doc, field_name, "")


def assert_no_placeholders(doc: DocumentObject) -> None:
    residual: list[str] = []
    for paragraph in iter_paragraphs(doc):
        residual.extend(match.group(1) for match in PLACEHOLDER_RE.finditer(paragraph.text))
    if residual:
        names = ", ".join(sorted(set(residual)))
        raise ValueError(f"合成后仍有残留占位符：{names}。请检查 schema/elements 和模板占位符。")
```

- [ ] **Step 4: Run placeholder tests to verify GREEN**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_placeholders.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit Task 2**

Run:

```powershell
git add skills/report_composer/scripts/placeholders.py skills/report_composer/tests/test_placeholders.py
git commit -m "feat: add report composer placeholders"
```

Expected: commit succeeds.

---

### Task 3: Fragment and Image Insertion

**Files:**
- Create: `skills/report_composer/scripts/docx_parts.py`
- Create: `skills/report_composer/tests/test_compose.py`

- [ ] **Step 1: Write failing fragment and image tests**

Create `skills/report_composer/tests/conftest.py` with reusable fixture builders:

```python
from __future__ import annotations

from pathlib import Path

import yaml
from docx import Document


def write_yaml(path: Path, data: dict) -> Path:
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def write_docx(path: Path, paragraphs: list[str]) -> Path:
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(path)
    return path


def write_png(path: Path) -> Path:
    path.write_bytes(
        bytes.fromhex(
            "89504E470D0A1A0A0000000D4948445200000001000000010802000000907753DE"
            "0000000C49444154789C6360F8CF000003010101C9FE92EF0000000049454E44AE426082"
        )
    )
    return path
```

Create `skills/report_composer/tests/test_compose.py`:

```python
from __future__ import annotations

import zipfile

import pytest
from docx import Document

from skills.report_composer.scripts.compose import compose_report

from conftest import write_docx, write_png, write_yaml


def read_text(path):
    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs)


def test_compose_inserts_fragment_at_placeholder(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Title", "{{ body }}", "Tail"])
    fragment = write_docx(tmp_path / "body.docx", ["First paragraph", "Second paragraph"])
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"body": str(fragment)})
    output = tmp_path / "output.docx"

    result = compose_report(template, schema, elements, output)

    assert result == output
    assert read_text(output).splitlines() == ["Title", "First paragraph", "Second paragraph", "Tail"]


def test_compose_inserts_image_at_placeholder(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Logo", "{{ logo }}"])
    image = write_png(tmp_path / "logo.png")
    schema = write_yaml(tmp_path / "schema.yaml", {"logo": {"type": "image"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"logo": str(image)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    with zipfile.ZipFile(output) as zf:
        media = [name for name in zf.namelist() if name.startswith("word/media/")]
    assert media


def test_fragment_missing_file_fails(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ body }}"])
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"body": str(tmp_path / "missing.docx")})

    with pytest.raises(FileNotFoundError, match="body.*fragment"):
        compose_report(template, schema, elements, tmp_path / "output.docx")


def test_image_missing_file_fails(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ logo }}"])
    schema = write_yaml(tmp_path / "schema.yaml", {"logo": {"type": "image"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"logo": str(tmp_path / "missing.png")})

    with pytest.raises(FileNotFoundError, match="logo.*image"):
        compose_report(template, schema, elements, tmp_path / "output.docx")
```

- [ ] **Step 2: Run composer tests to verify RED**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_compose.py -q
```

Expected: FAIL because `compose.py` and `docx_parts.py` are missing.

- [ ] **Step 3: Implement generic DOCX part insertion**

Create `skills/report_composer/scripts/docx_parts.py`:

```python
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentObject
from docx.shared import Cm
from docx.text.paragraph import Paragraph

from .placeholders import iter_paragraphs, placeholder_for

DEFAULT_IMAGE_WIDTH_CM = 15.0


def _paragraph_index(parent, paragraph: Paragraph) -> int:
    children = list(parent)
    return children.index(paragraph._p)


def _remove_paragraph(paragraph: Paragraph) -> None:
    parent = paragraph._p.getparent()
    parent.remove(paragraph._p)


def _find_placeholder_paragraph(doc: DocumentObject, field_name: str) -> Paragraph | None:
    needle = placeholder_for(field_name)
    for paragraph in iter_paragraphs(doc):
        if needle in paragraph.text:
            return paragraph
    return None


def insert_fragment(doc: DocumentObject, field_name: str, fragment_path: str | Path) -> None:
    path = Path(fragment_path)
    if not path.exists():
        raise FileNotFoundError(f"{field_name} 的 fragment 文件不存在：{path}。请检查 elements.yaml。")
    if path.suffix.lower() != ".docx":
        raise ValueError(f"{field_name} 的 fragment 必须是 .docx 文件：{path}。")

    target = _find_placeholder_paragraph(doc, field_name)
    if target is None:
        raise ValueError(f"{field_name} 的 fragment 占位符未找到。请在模板中加入 {placeholder_for(field_name)}。")

    fragment_doc = Document(str(path))
    parent = target._p.getparent()
    insert_at = _paragraph_index(parent, target)
    _remove_paragraph(target)
    offset = 0
    for child in fragment_doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "sectPr":
            continue
        parent.insert(insert_at + offset, deepcopy(child))
        offset += 1


def insert_image(doc: DocumentObject, field_name: str, image_path: str | Path) -> None:
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"{field_name} 的 image 文件不存在：{path}。请检查 elements.yaml。")

    target = _find_placeholder_paragraph(doc, field_name)
    if target is None:
        raise ValueError(f"{field_name} 的 image 占位符未找到。请在模板中加入 {placeholder_for(field_name)}。")

    target.text = ""
    run = target.add_run()
    run.add_picture(str(path), width=Cm(DEFAULT_IMAGE_WIDTH_CM))
```

- [ ] **Step 4: Implement minimal `compose.py` for fragment and image tests**

Create `skills/report_composer/scripts/compose.py`:

```python
from __future__ import annotations

from pathlib import Path

from docx import Document

from .contract import load_composition_inputs
from .docx_parts import insert_fragment, insert_image
from .placeholders import assert_no_placeholders, clear_placeholder, repair_split_placeholders, replace_string_placeholder


def compose_report(
    template_path: str | Path,
    schema_path: str | Path,
    elements_path: str | Path,
    output_docx_path: str | Path,
) -> Path:
    template = Path(template_path)
    output = Path(output_docx_path)
    if not template.exists():
        raise FileNotFoundError(f"template.docx 不存在：{template}。请传入可读取模板。")

    contract = load_composition_inputs(schema_path, elements_path)
    doc = Document(str(template))
    repair_split_placeholders(doc)

    for field_name, field_type in contract.field_types.items():
        value = contract.values[field_name]
        if value is None:
            clear_placeholder(doc, field_name)
            continue
        if field_type == "string":
            replaced = replace_string_placeholder(doc, field_name, str(value))
            if replaced == 0:
                raise ValueError(f"{field_name} 的 string 占位符未找到。请检查模板。")
        elif field_type == "fragment":
            insert_fragment(doc, field_name, value)
        elif field_type == "image":
            insert_image(doc, field_name, value)

    assert_no_placeholders(doc)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output)
    Document(str(output))
    return output
```

- [ ] **Step 5: Run composer tests to verify GREEN**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_compose.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit Task 3**

Run:

```powershell
git add skills/report_composer/scripts/docx_parts.py skills/report_composer/scripts/compose.py skills/report_composer/tests/conftest.py skills/report_composer/tests/test_compose.py
git commit -m "feat: compose fragments and images"
```

Expected: commit succeeds.

---

### Task 4: Orchestration, CLI, and Scope Guards

**Files:**
- Modify: `skills/report_composer/SKILL.md`
- Modify: `skills/report_composer/agents/openai.yaml`
- Create: `skills/report_composer/scripts/cli.py`
- Modify: `skills/report_composer/tests/test_compose.py`

- [ ] **Step 1: Add failing end-to-end and scope guard tests**

Append to `skills/report_composer/tests/test_compose.py`:

```python
import json
from pathlib import Path
import subprocess
import sys


def test_compose_string_fragment_image_and_optional_field(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ company }}", "{{ subtitle }}", "{{ body }}", "{{ logo }}"])
    fragment = write_docx(tmp_path / "body.docx", ["Body text"])
    image = write_png(tmp_path / "logo.png")
    schema = write_yaml(
        tmp_path / "schema.yaml",
        {
            "company": {"type": "string"},
            "subtitle": {"type": "string", "required": False},
            "body": {"type": "fragment"},
            "logo": {"type": "image"},
        },
    )
    elements = write_yaml(tmp_path / "elements.yaml", {"company": "Acme", "body": str(fragment), "logo": str(image)})
    output = tmp_path / "output.docx"

    compose_report(template, schema, elements, output)

    text = read_text(output)
    assert "Acme" in text
    assert "Body text" in text
    assert "{{" not in text


def test_cli_writes_output_and_prints_json(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ company }}"])
    schema = write_yaml(tmp_path / "schema.yaml", {"company": {"type": "string"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"company": "Acme"})
    output = tmp_path / "output.docx"

    result = subprocess.run(
        [
            sys.executable,
            "skills/report_composer/scripts/cli.py",
            "--template",
            str(template),
            "--schema",
            str(schema),
            "--elements",
            str(elements),
            "--output",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    payload = json.loads(result.stdout)
    assert payload == {"output_docx_path": str(output)}
    assert output.exists()


def test_no_field_name_specific_branches():
    source = (Path("skills/report_composer/scripts/compose.py").read_text(encoding="utf-8")
              + Path("skills/report_composer/scripts/docx_parts.py").read_text(encoding="utf-8"))
    banned = ["abstract", "english_summary", "relative_chart", "recommendation_chart", "ticker", "BODY_MARKER"]
    assert not any(token in source for token in banned)
```

- [ ] **Step 2: Run composer tests to verify RED**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests/test_compose.py -q
```

Expected: FAIL because `cli.py` is missing.

- [ ] **Step 3: Implement CLI**

Create `skills/report_composer/scripts/cli.py`:

```python
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __package__ is None or __package__ == "":
    repo = Path(__file__).resolve().parents[3]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

from skills.report_composer.scripts.compose import compose_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compose a final Word report from template, schema, and elements files.")
    parser.add_argument("--template", required=True)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--elements", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    output = compose_report(
        template_path=Path(args.template),
        schema_path=Path(args.schema),
        elements_path=Path(args.elements),
        output_docx_path=Path(args.output),
    )
    print(json.dumps({"output_docx_path": str(output)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Replace generated skill text with runtime instructions**

Write `skills/report_composer/SKILL.md`:

```markdown
---
name: report_composer
description: Use when Codex needs to compose a final Word report from a template.docx, schema.yaml, and elements.yaml. Handles deterministic DOCX rendering for schema field types string, fragment, and image, returns the final .docx path, and validates that no placeholders remain.
---

# report_composer

## Scope

Compose one final Word file from a runtime template, schema, and elements file.

Do not extract source reports. Do not refresh market data. Do not generate charts or PDFs. Do not call `neolyst`. Do not import Python code from other skills. Dispatch fields only by schema `type`.

## Inputs

- `template.docx`
- `schema.yaml`
- `elements.yaml`
- `output_docx_path`

`schema.yaml` defines the field set and each field's `type`. `elements.yaml` provides final field values.

## Output

Return the final Word path.

Fail with a clear error when inputs are missing, schema and elements do not match, required values are empty, fragment or image paths are invalid, required placeholders are missing, or placeholders remain after composition.

## Python API

```python
from skills.report_composer.scripts.compose import compose_report

output_path = compose_report(template_path, schema_path, elements_path, output_docx_path)
```

## CLI

Run from the repository root:

```powershell
uv run python skills/report_composer/scripts/cli.py --template <template.docx> --schema <schema.yaml> --elements <elements.yaml> --output <output.docx>
```

The CLI prints:

```json
{"output_docx_path": "<output.docx>"}
```

## Checks

Before treating a run as successful:

- Confirm the output path exists.
- Confirm the output can be opened as a Word document.
- Confirm the template has no residual `{{ field }}` placeholders.
```

- [ ] **Step 5: Write `agents/openai.yaml`**

Write `skills/report_composer/agents/openai.yaml`:

```yaml
interface:
  display_name: "Report Composer"
  short_description: "Compose final Word reports from schema elements"
  default_prompt: "Use $report_composer to compose a final Word report from template, schema, and elements files."
```

- [ ] **Step 6: Run full skill tests and metadata checks**

Run:

```powershell
uv run --with pytest pytest skills/report_composer/tests -q
uv run python -c "from pathlib import Path; from skills.report_composer.scripts.compose import compose_report; print(compose_report.__name__)"
uv run python -c "from pathlib import Path; import yaml; p=Path('skills/report_composer/SKILL.md'); data=yaml.safe_load(p.read_text(encoding='utf-8').split('---',2)[1]); assert data['name']=='report_composer'; assert data['description']; print('skill metadata ok')"
```

Expected: all commands PASS.

- [ ] **Step 7: Commit Task 4**

Run:

```powershell
git add skills/report_composer
git commit -m "feat: add report composer cli"
```

Expected: commit succeeds.

---

## Final Verification

- [ ] Run `uv run --with pytest pytest skills/report_composer/tests -q`.
- [ ] Run `uv run python -c "from pathlib import Path; from skills.report_composer.scripts.compose import compose_report; print(compose_report.__name__)"`.
- [ ] Run `uv run python -c "from pathlib import Path; import yaml; p=Path('skills/report_composer/SKILL.md'); data=yaml.safe_load(p.read_text(encoding='utf-8').split('---',2)[1]); assert data['name']=='report_composer'; assert data['description']; print('skill metadata ok')"`.
- [ ] Run `git status --short`.

## Self-Review

- Spec coverage: Tasks cover new skill creation, path inputs, final DOCX output, type-based `string`/`fragment`/`image` handling, required/optional field validation, residual placeholder validation, no old workflow migration, no cross-skill imports, and tests for missing inputs and field-name-specific branches.
- Placeholder scan: No `TBD`, `TODO`, "implement later", or unresolved file paths remain.
- Type consistency: Public API remains `compose_report(template_path, schema_path, elements_path, output_docx_path) -> Path`; CLI arguments map directly to that API; contract values drive type dispatch.
