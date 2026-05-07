# Report Generator Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `skills/report_generator/`, the top-level report generation coordinator that creates a run directory, validates full schema, groups fields by `source`, merges child skill payloads, stops on `issues`, and writes formal `elements.yaml` only when no issues remain.

**Architecture:** Keep deterministic work in Python modules under `skills/report_generator/scripts/`: run directory creation, schema validation, source grouping, payload/result validation, issue file writing, and elements writing. Keep cross-skill orchestration in `skills/report_generator/SKILL.md`; Python must not import or subprocess other skills. Tests drive each deterministic module before implementation.

**Tech Stack:** Python 3.12+, `PyYAML`, `pytest`, `uv`, Agent Skills `SKILL.md` conventions.

---

## File Structure

- Create `skills/report_generator/SKILL.md`: runtime workflow, trigger scope, inputs, outputs, cross-skill boundary, CLI usage, and stop rules.
- Create `skills/report_generator/__init__.py`: package marker only.
- Create `skills/report_generator/scripts/__init__.py`: package marker only.
- Create `skills/report_generator/scripts/issues.py`: issue payload helpers and JSON writing.
- Create `skills/report_generator/scripts/runtime.py`: create run directory beside source `.docx`, using `_2`, `_3` suffixes on conflicts.
- Create `skills/report_generator/scripts/schema.py`: load YAML with duplicate-key detection, validate field definitions, and group by supported `source`.
- Create `skills/report_generator/scripts/results.py`: validate child payloads, merge results, validate result keys/types/file paths, and enforce required values.
- Create `skills/report_generator/scripts/elements.py`: write formal `elements.yaml` only when the merged payload has no issues.
- Create `skills/report_generator/scripts/cli.py`: deterministic command-line wrapper for setup/schema/merge operations; it does not call other skills.
- Create `skills/report_generator/tests/conftest.py`: test helpers for YAML, JSON, docx placeholder files, and fixtures under `tmp_path`.
- Create `skills/report_generator/tests/test_runtime.py`: run directory behavior.
- Create `skills/report_generator/tests/test_schema.py`: schema duplicate/type/source/grouping behavior.
- Create `skills/report_generator/tests/test_results.py`: child payload merge and validation behavior.
- Create `skills/report_generator/tests/test_elements.py`: formal elements writing and issue stop behavior.
- Create `skills/report_generator/tests/test_cli_and_boundaries.py`: CLI behavior and “no cross-skill Python import/subprocess” scan.
- Do not modify `skills/report_maker/`; it is only a reference for run-directory user experience.

## Validation Commands

- Baseline import: `uv run python -c "import yaml, pytest; print('baseline ok')"`
- Runtime tests: `uv run pytest skills/report_generator/tests/test_runtime.py -q`
- Schema tests: `uv run pytest skills/report_generator/tests/test_schema.py -q`
- Results tests: `uv run pytest skills/report_generator/tests/test_results.py -q`
- Elements tests: `uv run pytest skills/report_generator/tests/test_elements.py -q`
- CLI/boundary tests: `uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py -q`
- Full skill tests: `uv run pytest skills/report_generator/tests -q`
- Existing neighboring tests: `uv run pytest skills/report_extractor/tests/test_result_io.py skills/market_refresh/tests/test_contract.py -q`

---

### Task 1: Scaffold Skill and Runtime Directory

**Files:**
- Create: `skills/report_generator/SKILL.md`
- Create: `skills/report_generator/__init__.py`
- Create: `skills/report_generator/scripts/__init__.py`
- Create: `skills/report_generator/scripts/issues.py`
- Create: `skills/report_generator/scripts/runtime.py`
- Create: `skills/report_generator/tests/conftest.py`
- Create: `skills/report_generator/tests/test_runtime.py`

- [ ] **Step 1: Create skill folder with skill-creator**

Run from the worktree root:

```bash
uv run python C:/Users/user/.claude/plugins/cache/claude-plugins-official/skill-creator/020446a4294f/skills/skill-creator/scripts/init_skill.py report_generator --path skills --resources scripts --interface display_name="Report Generator" --interface short_description="Coordinate report extraction into elements.yaml" --interface default_prompt="Use report_generator to create a run directory, coordinate report extraction, and produce elements.yaml or issues."
```

Expected: `skills/report_generator/` exists with `SKILL.md` and `scripts/`.

If this path is unavailable, create the directory manually with the files listed in this task. Do not create files outside `skills/report_generator/`.

- [ ] **Step 2: Write the failing runtime tests**

Create `skills/report_generator/tests/conftest.py`:

```python
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
from docx import Document


REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def write_yaml(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_docx(path: Path, paragraphs: list[str] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    for text in paragraphs or ["report"]:
        doc.add_paragraph(text)
    doc.save(path)
    return path


def write_png(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        bytes.fromhex(
            "89504E470D0A1A0A0000000D4948445200000001000000010802000000907753DE"
            "0000000C49444154789C6360F8CF000003010101C9FE92EF0000000049454E44AE426082"
        )
    )
    return path
```

Create `skills/report_generator/tests/test_runtime.py`:

```python
from __future__ import annotations

from skills.report_generator.scripts.runtime import create_run_dir


def test_create_run_dir_next_to_docx(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")

    result = create_run_dir(report)

    assert result["results"] == {"run_dir": str(tmp_path / "draft")}
    assert result["issues"] == []
    assert (tmp_path / "draft").is_dir()


def test_create_run_dir_uses_suffix_when_name_exists(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")
    (tmp_path / "draft").mkdir()
    (tmp_path / "draft_2").mkdir()

    result = create_run_dir(report)

    assert result["results"] == {"run_dir": str(tmp_path / "draft_3")}
    assert result["issues"] == []
    assert (tmp_path / "draft_3").is_dir()


def test_create_run_dir_returns_issue_when_docx_missing(tmp_path):
    result = create_run_dir(tmp_path / "missing.docx")

    assert result["results"] == {}
    assert result["issues"] == [
        {
            "problem": f"原始 docx 不存在：{tmp_path / 'missing.docx'}",
            "suggestion": "请提供存在的 .docx 文件路径",
        }
    ]


def test_create_run_dir_returns_issue_when_input_is_not_docx(tmp_path):
    report = tmp_path / "draft.txt"
    report.write_text("not docx", encoding="utf-8")

    result = create_run_dir(report)

    assert result["results"] == {}
    assert result["issues"] == [
        {
            "problem": f"输入文件不是 .docx：{report}",
            "suggestion": "请提供原始研究报告 .docx 文件",
        }
    ]
```

- [ ] **Step 3: Run runtime tests to verify RED**

Run:

```bash
uv run pytest skills/report_generator/tests/test_runtime.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'skills.report_generator'` or `ImportError` for `create_run_dir`.

- [ ] **Step 4: Implement issue helper and runtime directory creation**

Create `skills/report_generator/__init__.py`:

```python
from __future__ import annotations
```

Create `skills/report_generator/scripts/__init__.py`:

```python
from __future__ import annotations
```

Create `skills/report_generator/scripts/issues.py`:

```python
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def new_payload() -> dict[str, Any]:
    return {"results": {}, "issues": []}


def add_issue(
    payload: dict[str, Any],
    problem: str,
    suggestion: str,
    *,
    field: str | None = None,
) -> None:
    issue = {"problem": problem, "suggestion": suggestion}
    if field is not None:
        issue = {"field": field, **issue}
    payload["issues"].append(issue)


def write_json(path: str | Path, payload: dict[str, Any]) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output
```

Create `skills/report_generator/scripts/runtime.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from skills.report_generator.scripts.issues import add_issue, new_payload


def _candidate_run_dir(report_path: Path, suffix: int) -> Path:
    if suffix == 1:
        return report_path.with_suffix("")
    return report_path.with_name(f"{report_path.stem}_{suffix}")


def create_run_dir(report_docx: str | Path) -> dict[str, Any]:
    payload = new_payload()
    report_path = Path(report_docx)
    if not report_path.exists():
        add_issue(payload, f"原始 docx 不存在：{report_path}", "请提供存在的 .docx 文件路径")
        return payload
    if report_path.suffix.lower() != ".docx":
        add_issue(payload, f"输入文件不是 .docx：{report_path}", "请提供原始研究报告 .docx 文件")
        return payload

    suffix = 1
    while _candidate_run_dir(report_path, suffix).exists():
        suffix += 1
    run_dir = _candidate_run_dir(report_path, suffix)
    try:
        run_dir.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        add_issue(payload, f"运行目录不可写：{run_dir}，{exc}", "请检查原始 docx 同级目录权限")
        return payload

    payload["results"]["run_dir"] = str(run_dir)
    return payload
```

- [ ] **Step 5: Run runtime tests to verify GREEN**

Run:

```bash
uv run pytest skills/report_generator/tests/test_runtime.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit Task 1**

```bash
git add skills/report_generator/SKILL.md skills/report_generator/__init__.py skills/report_generator/scripts/__init__.py skills/report_generator/scripts/issues.py skills/report_generator/scripts/runtime.py skills/report_generator/tests/conftest.py skills/report_generator/tests/test_runtime.py
git commit -m "feat: scaffold report generator runtime"
```

---

### Task 2: Schema Loading, Validation, and Source Grouping

**Files:**
- Create: `skills/report_generator/scripts/schema.py`
- Create: `skills/report_generator/tests/test_schema.py`

- [ ] **Step 1: Write failing schema tests**

Create `skills/report_generator/tests/test_schema.py`:

```python
from __future__ import annotations

import pytest

from skills.report_generator.scripts.schema import load_schema, group_by_source, write_schema_subset


def test_load_schema_rejects_duplicate_fields(tmp_path):
    schema_path = tmp_path / "schema.yaml"
    schema_path.write_text(
        "ticker:\n  type: string\n  source: report\nticker:\n  type: string\n  source: market_data\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="字段 'ticker' 重复"):
        load_schema(schema_path)


def test_load_schema_requires_type_and_source(tmp_path, write_yaml):
    schema_path = write_yaml(
        tmp_path / "schema.yaml",
        {
            "ticker": {"type": "string", "source": "report"},
            "title": {"source": "report"},
            "price": {"type": "string"},
        },
    )

    payload = load_schema(schema_path)

    assert payload["results"] == {
        "schema": {
            "ticker": {"type": "string", "source": "report"},
            "title": {"source": "report"},
            "price": {"type": "string"},
        }
    }
    assert payload["issues"] == [
        {"field": "title", "problem": "schema 字段缺少 type", "suggestion": "请在 schema.yaml 中为该字段补充 type"},
        {"field": "price", "problem": "schema 字段缺少 source", "suggestion": "请在 schema.yaml 中为该字段补充 source"},
    ]


def test_group_by_source_rejects_unsupported_source():
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "price": {"type": "string", "source": "market_data"},
        "foo": {"type": "string", "source": "manual"},
    }

    payload = group_by_source(schema)

    assert payload["results"] == {
        "groups": {
            "report": {"ticker": {"type": "string", "source": "report"}},
            "market_data": {"price": {"type": "string", "source": "market_data"}},
        }
    }
    assert payload["issues"] == [
        {"field": "foo", "problem": "不支持的 source：manual", "suggestion": "请改为 report 或 market_data，或另开 spec 支持新 source"}
    ]


def test_write_schema_subset_preserves_field_order(tmp_path):
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "title": {"type": "string", "source": "report"},
    }

    output = write_schema_subset(schema, tmp_path / "report_schema.yaml")

    assert output == tmp_path / "report_schema.yaml"
    assert output.read_text(encoding="utf-8") == "ticker:\n  type: string\n  source: report\ntitle:\n  type: string\n  source: report\n"
```

- [ ] **Step 2: Run schema tests to verify RED**

Run:

```bash
uv run pytest skills/report_generator/tests/test_schema.py -q
```

Expected: FAIL with `ModuleNotFoundError` or `ImportError` for `skills.report_generator.scripts.schema`.

- [ ] **Step 3: Implement schema loading and grouping**

Create `skills/report_generator/scripts/schema.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from skills.report_generator.scripts.issues import add_issue, new_payload

SUPPORTED_SOURCES = {"report", "market_data"}


class DuplicateKeyLoader(yaml.SafeLoader):
    pass


def _construct_mapping_without_duplicates(loader: DuplicateKeyLoader, node: yaml.nodes.MappingNode) -> dict[Any, Any]:
    keys: set[Any] = set()
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if key in keys:
            raise ValueError(f"字段 {key!r} 重复")
        keys.add(key)
        mapping[key] = loader.construct_object(value_node)
    return mapping


DuplicateKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping_without_duplicates,
)


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=DuplicateKeyLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"schema.yaml 无法解析：{path}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("schema.yaml 必须是字段映射")
    for field in data:
        if not isinstance(field, str) or not field.strip():
            raise ValueError(f"schema 字段名必须是非空字符串：{field!r}")
    return data


def load_schema(schema_path: str | Path) -> dict[str, Any]:
    path = Path(schema_path)
    schema = _read_yaml(path)
    payload = new_payload()
    payload["results"]["schema"] = schema
    for field, definition in schema.items():
        if not isinstance(definition, dict):
            add_issue(payload, "schema 字段定义必须是映射", "请把该字段改成包含 type 和 source 的映射", field=field)
            continue
        if "type" not in definition:
            add_issue(payload, "schema 字段缺少 type", "请在 schema.yaml 中为该字段补充 type", field=field)
        if "source" not in definition:
            add_issue(payload, "schema 字段缺少 source", "请在 schema.yaml 中为该字段补充 source", field=field)
    return payload


def group_by_source(schema: dict[str, dict[str, Any]]) -> dict[str, Any]:
    payload = new_payload()
    groups: dict[str, dict[str, dict[str, Any]]] = {"report": {}, "market_data": {}}
    for field, definition in schema.items():
        source = definition.get("source")
        if source not in SUPPORTED_SOURCES:
            add_issue(payload, f"不支持的 source：{source}", "请改为 report 或 market_data，或另开 spec 支持新 source", field=field)
            continue
        groups[source][field] = dict(definition)
    payload["results"]["groups"] = groups
    return payload


def write_schema_subset(schema: dict[str, dict[str, Any]], output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(schema, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path
```

- [ ] **Step 4: Run schema tests to verify GREEN**

Run:

```bash
uv run pytest skills/report_generator/tests/test_schema.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit Task 2**

```bash
git add skills/report_generator/scripts/schema.py skills/report_generator/tests/test_schema.py
git commit -m "feat: validate report generator schema"
```

---

### Task 3: Result Payload Merge and Validation

**Files:**
- Create: `skills/report_generator/scripts/results.py`
- Create: `skills/report_generator/tests/test_results.py`

- [ ] **Step 1: Write failing results tests**

Create `skills/report_generator/tests/test_results.py`:

```python
from __future__ import annotations

from skills.report_generator.scripts.results import merge_child_payloads, validate_required_results


def test_merge_child_payloads_accepts_valid_results(tmp_path, write_docx, write_png):
    fragment = write_docx(tmp_path / "body.docx")
    image = write_png(tmp_path / "chart.png")
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "body": {"type": "fragment", "source": "report"},
        "relative_chart": {"type": "image", "source": "market_data"},
    }

    payload = merge_child_payloads(
        schema,
        {"results": {"ticker": "2507 HK", "body": str(fragment)}, "issues": []},
        {"results": {"relative_chart": str(image)}, "issues": []},
    )

    assert payload == {
        "results": {"ticker": "2507 HK", "body": str(fragment), "relative_chart": str(image)},
        "issues": [],
    }


def test_merge_child_payloads_stops_on_child_issue():
    schema = {"ticker": {"type": "string", "source": "report"}}

    payload = merge_child_payloads(
        schema,
        {"results": {}, "issues": [{"field": "ticker", "problem": "无法定位", "suggestion": "请检查草稿"}]},
        {"results": {}, "issues": []},
    )

    assert payload == {
        "results": {},
        "issues": [{"field": "ticker", "problem": "无法定位", "suggestion": "请检查草稿"}],
    }


def test_merge_child_payloads_rejects_unknown_result_key():
    schema = {"ticker": {"type": "string", "source": "report"}}

    payload = merge_child_payloads(schema, {"results": {"extra": "x"}, "issues": []})

    assert payload["results"] == {}
    assert payload["issues"] == [
        {"field": "extra", "problem": "result key 不在完整 schema 中", "suggestion": "请修正子 skill 输出，只返回 schema 中声明的字段"}
    ]


def test_merge_child_payloads_rejects_conflicting_duplicate_values():
    schema = {"ticker": {"type": "string", "source": "report"}}

    payload = merge_child_payloads(
        schema,
        {"results": {"ticker": "2507 HK"}, "issues": []},
        {"results": {"ticker": "2507.HK"}, "issues": []},
    )

    assert payload["results"] == {"ticker": "2507 HK"}
    assert payload["issues"] == [
        {"field": "ticker", "problem": "result key 被重复写入不同值", "suggestion": "请检查子 skill 分组，确保同一字段只由一个 source 负责"}
    ]


def test_merge_child_payloads_rejects_missing_fragment_or_image_path(tmp_path):
    schema = {
        "body": {"type": "fragment", "source": "report"},
        "relative_chart": {"type": "image", "source": "market_data"},
    }

    payload = merge_child_payloads(
        schema,
        {"results": {"body": str(tmp_path / "missing.docx")}, "issues": []},
        {"results": {"relative_chart": str(tmp_path / "missing.png")}, "issues": []},
    )

    assert payload["results"] == {}
    assert payload["issues"] == [
        {"field": "body", "problem": "fragment 路径不存在", "suggestion": "请确认子 skill 已生成该片段文件"},
        {"field": "relative_chart", "problem": "image 路径不存在", "suggestion": "请确认子 skill 已生成该图片文件"},
    ]


def test_validate_required_results_adds_issue_for_missing_required_field():
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "company_en": {"type": "string", "source": "report", "required": False},
    }

    payload = validate_required_results(schema, {"company_en": "Cirrus"})

    assert payload == {
        "results": {"company_en": "Cirrus"},
        "issues": [{"field": "ticker", "problem": "required 字段缺少稳定值", "suggestion": "请补齐该字段后再生成正式 elements.yaml"}],
    }
```

- [ ] **Step 2: Run results tests to verify RED**

Run:

```bash
uv run pytest skills/report_generator/tests/test_results.py -q
```

Expected: FAIL with `ModuleNotFoundError` or `ImportError` for `skills.report_generator.scripts.results`.

- [ ] **Step 3: Implement result validation and merge**

Create `skills/report_generator/scripts/results.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from skills.report_generator.scripts.issues import add_issue, new_payload


def _is_payload(value: Any) -> bool:
    return isinstance(value, dict) and isinstance(value.get("results"), dict) and isinstance(value.get("issues"), list)


def _required(definition: dict[str, Any]) -> bool:
    value = definition.get("required", True)
    return bool(value)


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _accept_value(field: str, field_type: str, value: Any, payload: dict[str, Any]) -> bool:
    if field_type == "string":
        if isinstance(value, str):
            return True
        add_issue(payload, "string result 值必须是字符串", "请修正子 skill 输出类型", field=field)
        return False
    if field_type == "fragment":
        if isinstance(value, str) and Path(value).exists():
            return True
        add_issue(payload, "fragment 路径不存在", "请确认子 skill 已生成该片段文件", field=field)
        return False
    if field_type == "image":
        if isinstance(value, str) and Path(value).exists():
            return True
        add_issue(payload, "image 路径不存在", "请确认子 skill 已生成该图片文件", field=field)
        return False
    add_issue(payload, f"未知字段 type：{field_type}", "请修正 schema.yaml 中的 type", field=field)
    return False


def merge_child_payloads(schema: dict[str, dict[str, Any]], *child_payloads: dict[str, Any]) -> dict[str, Any]:
    payload = new_payload()
    for child in child_payloads:
        if not _is_payload(child):
            add_issue(payload, "子 skill 返回值不是 results/issues 结构", "请让子 skill 返回 {'results': {}, 'issues': []} 结构")
            continue
        payload["issues"].extend(child["issues"])
        for field, value in child["results"].items():
            if field not in schema:
                add_issue(payload, "result key 不在完整 schema 中", "请修正子 skill 输出，只返回 schema 中声明的字段", field=field)
                continue
            if field in payload["results"]:
                if payload["results"][field] != value:
                    add_issue(payload, "result key 被重复写入不同值", "请检查子 skill 分组，确保同一字段只由一个 source 负责", field=field)
                continue
            field_type = schema[field].get("type")
            if _accept_value(field, field_type, value, payload):
                payload["results"][field] = value
    return payload


def validate_required_results(schema: dict[str, dict[str, Any]], results: dict[str, Any]) -> dict[str, Any]:
    payload = new_payload()
    payload["results"].update(results)
    for field, definition in schema.items():
        if _required(definition) and _is_empty(results.get(field)):
            add_issue(payload, "required 字段缺少稳定值", "请补齐该字段后再生成正式 elements.yaml", field=field)
    return payload
```

- [ ] **Step 4: Run results tests to verify GREEN**

Run:

```bash
uv run pytest skills/report_generator/tests/test_results.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit Task 3**

```bash
git add skills/report_generator/scripts/results.py skills/report_generator/tests/test_results.py
git commit -m "feat: merge report generator child results"
```

---

### Task 4: Formal Elements and Issue Files

**Files:**
- Create: `skills/report_generator/scripts/elements.py`
- Create: `skills/report_generator/tests/test_elements.py`

- [ ] **Step 1: Write failing elements tests**

Create `skills/report_generator/tests/test_elements.py`:

```python
from __future__ import annotations

import json

import yaml

from skills.report_generator.scripts.elements import finalize_elements, write_stop_files


def test_finalize_elements_writes_formal_yaml_without_metadata(tmp_path):
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "body": {"type": "fragment", "source": "report"},
        "relative_chart": {"type": "image", "source": "market_data"},
        "optional_note": {"type": "string", "source": "report", "required": False},
    }
    results = {"ticker": "2507 HK", "body": "body.docx", "relative_chart": "relative_chart.png"}

    payload = finalize_elements(schema, results, [], tmp_path)

    assert payload == {"results": {"elements_yaml": str(tmp_path / "elements.yaml")}, "issues": []}
    assert yaml.safe_load((tmp_path / "elements.yaml").read_text(encoding="utf-8")) == {
        "ticker": "2507 HK",
        "body": "body.docx",
        "relative_chart": "relative_chart.png",
        "optional_note": "",
    }


def test_finalize_elements_does_not_write_formal_yaml_when_issues_exist(tmp_path):
    schema = {"ticker": {"type": "string", "source": "report"}}
    issues = [{"field": "ticker", "problem": "缺失", "suggestion": "补齐"}]

    payload = finalize_elements(schema, {}, issues, tmp_path)

    assert payload == {"results": {}, "issues": issues}
    assert not (tmp_path / "elements.yaml").exists()


def test_write_stop_files_writes_child_results_and_issues(tmp_path):
    report_payload = {"results": {"ticker": "2507 HK"}, "issues": []}
    market_payload = {"results": {}, "issues": [{"problem": "ticker 缺失", "suggestion": "补齐 ticker"}]}
    issues = [{"problem": "ticker 缺失", "suggestion": "补齐 ticker"}]

    output = write_stop_files(tmp_path, report_payload, market_payload, issues)

    assert output == {
        "report_extractor_result": str(tmp_path / "report_extractor_result.json"),
        "market_refresh_result": str(tmp_path / "market_refresh_result.json"),
        "issues": str(tmp_path / "issues.json"),
    }
    assert json.loads((tmp_path / "report_extractor_result.json").read_text(encoding="utf-8")) == report_payload
    assert json.loads((tmp_path / "market_refresh_result.json").read_text(encoding="utf-8")) == market_payload
    assert json.loads((tmp_path / "issues.json").read_text(encoding="utf-8")) == issues
```

- [ ] **Step 2: Run elements tests to verify RED**

Run:

```bash
uv run pytest skills/report_generator/tests/test_elements.py -q
```

Expected: FAIL with `ModuleNotFoundError` or `ImportError` for `skills.report_generator.scripts.elements`.

- [ ] **Step 3: Implement elements and issue file writing**

Create `skills/report_generator/scripts/elements.py`:

```python
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from skills.report_generator.scripts.issues import new_payload


def finalize_elements(
    schema: dict[str, dict[str, Any]],
    results: dict[str, Any],
    issues: list[dict[str, Any]],
    run_dir: str | Path,
) -> dict[str, Any]:
    payload = new_payload()
    if issues:
        payload["issues"].extend(issues)
        return payload

    elements = {field: results.get(field, "") for field in schema}
    output = Path(run_dir) / "elements.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(yaml.safe_dump(elements, allow_unicode=True, sort_keys=False), encoding="utf-8")
    payload["results"]["elements_yaml"] = str(output)
    return payload


def _write_json(path: Path, data: Any) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(path)


def write_stop_files(
    run_dir: str | Path,
    report_extractor_payload: dict[str, Any],
    market_refresh_payload: dict[str, Any],
    issues: list[dict[str, Any]],
) -> dict[str, str]:
    root = Path(run_dir)
    return {
        "report_extractor_result": _write_json(root / "report_extractor_result.json", report_extractor_payload),
        "market_refresh_result": _write_json(root / "market_refresh_result.json", market_refresh_payload),
        "issues": _write_json(root / "issues.json", issues),
    }
```

- [ ] **Step 4: Run elements tests to verify GREEN**

Run:

```bash
uv run pytest skills/report_generator/tests/test_elements.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit Task 4**

```bash
git add skills/report_generator/scripts/elements.py skills/report_generator/tests/test_elements.py
git commit -m "feat: write report generator elements"
```

---

### Task 5: CLI and Cross-Skill Boundary Checks

**Files:**
- Create: `skills/report_generator/scripts/cli.py`
- Create: `skills/report_generator/tests/test_cli_and_boundaries.py`

- [ ] **Step 1: Write failing CLI and boundary tests**

Create `skills/report_generator/tests/test_cli_and_boundaries.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from skills.report_generator.scripts.cli import main


FORBIDDEN_IMPORTS = (
    "skills.report_extractor",
    "skills.market_refresh",
    "skills.report_composer",
    "skills.neolyst",
)


def test_cli_prepare_creates_run_dir_and_schema_subsets(tmp_path, write_docx, write_yaml):
    report = write_docx(tmp_path / "draft.docx")
    schema = write_yaml(
        tmp_path / "schema.yaml",
        {
            "ticker": {"type": "string", "source": "report"},
            "current_price": {"type": "string", "source": "market_data"},
        },
    )
    output = tmp_path / "prepare.json"

    code = main(["prepare", "--report-docx", str(report), "--schema", str(schema), "--output-json", str(output)])

    assert code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    run_dir = Path(payload["results"]["run_dir"])
    assert run_dir == tmp_path / "draft"
    assert Path(payload["results"]["report_schema"]).read_text(encoding="utf-8") == "ticker:\n  type: string\n  source: report\n"
    assert Path(payload["results"]["market_schema"]).read_text(encoding="utf-8") == "current_price:\n  type: string\n  source: market_data\n"
    assert payload["issues"] == []


def test_cli_merge_writes_elements_when_no_issues(tmp_path, write_yaml, write_json):
    schema = write_yaml(tmp_path / "schema.yaml", {"ticker": {"type": "string", "source": "report"}})
    report_payload = write_json(tmp_path / "report.json", {"results": {"ticker": "2507 HK"}, "issues": []})
    market_payload = write_json(tmp_path / "market.json", {"results": {}, "issues": []})
    output = tmp_path / "merge.json"

    code = main(
        [
            "merge",
            "--schema",
            str(schema),
            "--run-dir",
            str(tmp_path),
            "--report-result",
            str(report_payload),
            "--market-result",
            str(market_payload),
            "--output-json",
            str(output),
        ]
    )

    assert code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload == {"results": {"elements_yaml": str(tmp_path / "elements.yaml")}, "issues": []}
    assert (tmp_path / "elements.yaml").exists()


def test_cli_merge_writes_stop_files_when_issues_exist(tmp_path, write_yaml, write_json):
    schema = write_yaml(tmp_path / "schema.yaml", {"ticker": {"type": "string", "source": "report"}})
    report_payload = write_json(tmp_path / "report.json", {"results": {}, "issues": [{"field": "ticker", "problem": "缺失", "suggestion": "补齐"}]})
    market_payload = write_json(tmp_path / "market.json", {"results": {}, "issues": []})
    output = tmp_path / "merge.json"

    code = main(
        [
            "merge",
            "--schema",
            str(schema),
            "--run-dir",
            str(tmp_path),
            "--report-result",
            str(report_payload),
            "--market-result",
            str(market_payload),
            "--output-json",
            str(output),
        ]
    )

    assert code == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["results"] == {}
    assert payload["issues"] == [{"field": "ticker", "problem": "缺失", "suggestion": "补齐"}]
    assert (tmp_path / "report_extractor_result.json").exists()
    assert (tmp_path / "market_refresh_result.json").exists()
    assert (tmp_path / "issues.json").exists()
    assert not (tmp_path / "elements.yaml").exists()


def test_report_generator_python_does_not_import_or_subprocess_other_skills():
    scripts = Path("skills/report_generator/scripts")
    text = "\n".join(path.read_text(encoding="utf-8") for path in scripts.glob("*.py"))

    for forbidden in FORBIDDEN_IMPORTS:
        assert forbidden not in text
    assert "subprocess" not in text
```

- [ ] **Step 2: Run CLI and boundary tests to verify RED**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py -q
```

Expected: FAIL with `ModuleNotFoundError` or `ImportError` for `skills.report_generator.scripts.cli`.

- [ ] **Step 3: Implement deterministic CLI**

Create `skills/report_generator/scripts/cli.py`:

```python
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from skills.report_generator.scripts.elements import finalize_elements, write_stop_files
from skills.report_generator.scripts.issues import new_payload, write_json
from skills.report_generator.scripts.results import merge_child_payloads, validate_required_results
from skills.report_generator.scripts.runtime import create_run_dir
from skills.report_generator.scripts.schema import group_by_source, load_schema, write_schema_subset


def _read_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_output(path: str | Path, payload: dict[str, Any]) -> None:
    write_json(path, payload)


def _prepare(args: argparse.Namespace) -> int:
    runtime_payload = create_run_dir(args.report_docx)
    if runtime_payload["issues"]:
        _write_output(args.output_json, runtime_payload)
        return 1

    schema_payload = load_schema(args.schema)
    if schema_payload["issues"]:
        _write_output(args.output_json, schema_payload)
        return 1

    schema = schema_payload["results"]["schema"]
    grouped_payload = group_by_source(schema)
    run_dir = Path(runtime_payload["results"]["run_dir"])
    if grouped_payload["issues"]:
        _write_output(args.output_json, grouped_payload)
        return 1

    groups = grouped_payload["results"]["groups"]
    payload = new_payload()
    payload["results"] = {
        "run_dir": str(run_dir),
        "report_schema": str(write_schema_subset(groups["report"], run_dir / "report_schema.yaml")),
        "market_schema": str(write_schema_subset(groups["market_data"], run_dir / "market_schema.yaml")),
        "fragments_dir": str(run_dir / "fragments"),
        "charts_dir": str(run_dir / "charts"),
    }
    Path(payload["results"]["fragments_dir"]).mkdir(parents=True, exist_ok=True)
    Path(payload["results"]["charts_dir"]).mkdir(parents=True, exist_ok=True)
    _write_output(args.output_json, payload)
    return 0


def _merge(args: argparse.Namespace) -> int:
    schema_payload = load_schema(args.schema)
    schema = schema_payload["results"].get("schema", {})
    report_payload = _read_json(args.report_result)
    market_payload = _read_json(args.market_result)
    merged = merge_child_payloads(schema, report_payload, market_payload)
    required = validate_required_results(schema, merged["results"])
    issues = [*schema_payload["issues"], *merged["issues"], *required["issues"]]

    if issues:
        write_stop_files(args.run_dir, report_payload, market_payload, issues)
        payload = {"results": {}, "issues": issues}
        _write_output(args.output_json, payload)
        return 1

    payload = finalize_elements(schema, merged["results"], [], args.run_dir)
    _write_output(args.output_json, payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare and finalize report_generator deterministic artifacts.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--report-docx", required=True)
    prepare.add_argument("--schema", required=True)
    prepare.add_argument("--output-json", required=True)
    prepare.set_defaults(func=_prepare)

    merge = subparsers.add_parser("merge")
    merge.add_argument("--schema", required=True)
    merge.add_argument("--run-dir", required=True)
    merge.add_argument("--report-result", required=True)
    merge.add_argument("--market-result", required=True)
    merge.add_argument("--output-json", required=True)
    merge.set_defaults(func=_merge)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run CLI and boundary tests to verify GREEN**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit Task 5**

```bash
git add skills/report_generator/scripts/cli.py skills/report_generator/tests/test_cli_and_boundaries.py
git commit -m "feat: add report generator cli"
```

---

### Task 6: Runtime SKILL.md Workflow

**Files:**
- Modify: `skills/report_generator/SKILL.md`
- Test: `skills/report_generator/tests/test_cli_and_boundaries.py`

- [ ] **Step 1: Write failing SKILL.md content test**

Append this test to `skills/report_generator/tests/test_cli_and_boundaries.py`:

```python

def test_skill_md_describes_agent_orchestration_and_boundaries():
    text = Path("skills/report_generator/SKILL.md").read_text(encoding="utf-8")

    assert "name: report_generator" in text
    assert "source: report" in text
    assert "source: market_data" in text
    assert "report_extractor" in text
    assert "market_refresh" in text
    assert "neolyst" in text
    assert "有 issues 时停止" in text
    assert "不调用 report_composer" in text
    assert "Python 代码不得 import 或 subprocess 其他 skill" in text
```

- [ ] **Step 2: Run SKILL.md test to verify RED**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py::test_skill_md_describes_agent_orchestration_and_boundaries -q
```

Expected: FAIL because `SKILL.md` lacks the required runtime workflow language.

- [ ] **Step 3: Replace SKILL.md with runtime workflow**

Write `skills/report_generator/SKILL.md`:

```markdown
---
name: report_generator
description: 当用户说「生成报告」、「处理研报」、「做研报」、「生成研究报告」并需要从原始 docx 和 report_type 生成 elements.yaml 或 issues 时使用。该 skill 是报告生成链路的顶层入口，负责协调 neolyst、report_extractor 和 market_refresh。
---

# report_generator

`report_generator` 负责从原始 `.docx` 和 `report_type` 生成正式 `elements.yaml`，或在发现 `issues` 时停止。

## 职责边界

负责：

- 接收原始 `.docx` 路径和 `report_type`。
- 判断报告语言；无法稳定判断时写 issue，不猜测。
- 通过 `neolyst` 获取运行时 `template.docx` 和 `schema.yaml`。
- 创建本次运行目录。
- 读取完整 schema，检查字段定义和 source。
- 按 `source` 拆分 schema。
- 协调 `report_extractor` 处理 `source: report` 字段。
- 协调 `market_refresh` 处理 `source: market_data` 字段。
- 汇总 `results/issues`。
- 有 issues 时停止；无 issues 时写正式 `elements.yaml`。

不负责：

- 不生成最终 Word。
- 不调用 report_composer。
- 不生成 PDF。
- 不保存、上传或提交 Neolyst 报告。
- 不处理人工补值或重试闭环。

## 硬边界

Python 代码不得 import 或 subprocess 其他 skill。

跨 skill 协作只能由 agent 按本 workflow 调用：

- `neolyst`
- `report_extractor`
- `market_refresh`

Python 只做确定性工作：运行目录、schema 校验、source 分组、结果合并、issue 文件、elements.yaml。

## 输入

- 原始 `.docx` 路径。
- `report_type`。

## 工作流

### 1. 判断语言

根据用户输入、文件名和报告内容判断报告语言。

- 能稳定判断：使用 `zh` 或 `en`。
- 不能稳定判断：写入 issue，要求用户明确语言，停止。

### 2. 通过 neolyst 获取模板

调用 `neolyst` 的模板解析能力，传入：

- `report_type`
- 语言
- 下载目标目录：本次运行目录的父级或本次运行目录

结果必须包含：

- `template.docx`
- `schema.yaml`

缺少任一文件时，写 issue 并停止。

### 3. 准备运行目录和 schema 子集

运行：

```bash
uv run python skills/report_generator/scripts/cli.py prepare --report-docx <原始.docx> --schema <schema.yaml> --output-json <prepare.json>
```

成功后读取 `prepare.json`：

- `run_dir`
- `report_schema`
- `market_schema`
- `fragments_dir`
- `charts_dir`

如果 `prepare.json` 中有 issues，停止。

### 4. 调用 report_extractor

使用 `report_extractor` 处理 `source: report` 字段。

传入：

- 原始 `.docx` 路径。
- `report_schema`。
- `template.docx` 路径。
- `fragments_dir`。
- result JSON 输出路径：`<run_dir>/report_extractor_result.json`。

返回结构必须是：

```json
{"results": {}, "issues": []}
```

### 5. 获得 ticker

`ticker` 必须来自已经稳定获得的结果。

- 如果 `report_extractor_result.json` 的 `results.ticker` 存在且非空，使用它。
- 否则写 issue，不调用 market_refresh，不猜测 ticker。

### 6. 调用 market_refresh

使用 `market_refresh` 处理 `source: market_data` 字段。

传入：

- `market_schema`。
- 稳定获得的 `ticker`。
- 历史推荐数据；没有稳定数据时传空数组。
- `charts_dir`。
- result JSON 输出路径：`<run_dir>/market_refresh_result.json`。

命令形式：

```bash
uv run python skills/market_refresh/scripts/cli.py --schema <market_schema> --ticker <ticker> --output-dir <charts_dir> --history-json <history.json> --output-json <run_dir>/market_refresh_result.json
```

### 7. 合并结果并决定是否停止

运行：

```bash
uv run python skills/report_generator/scripts/cli.py merge --schema <schema.yaml> --run-dir <run_dir> --report-result <run_dir>/report_extractor_result.json --market-result <run_dir>/market_refresh_result.json --output-json <run_dir>/report_generator_result.json
```

如果返回码为 `1` 或 `report_generator_result.json` 有 issues：

- 有 issues 时停止。
- 已写入 `report_extractor_result.json`。
- 已写入 `market_refresh_result.json`。
- 已写入 `issues.json`。
- 不生成正式 `elements.yaml`。
- 不调用 report_composer。

如果无 issues：

- 正式 `elements.yaml` 位于 `<run_dir>/elements.yaml`。
- 不继续生成 Word、PDF 或 Neolyst 报告。

## 完成检查

- [ ] `elements.yaml` 只在无 issues 时存在。
- [ ] `elements.yaml` 只包含 schema 字段和值，不含 `source`、`type`、`required` 或运行状态。
- [ ] 有 issues 时存在 `issues.json`。
- [ ] 子 skill result JSON 都保留在运行目录。
- [ ] 没有调用 report_composer。
- [ ] Python 代码没有 import 或 subprocess 其他 skill。
```

- [ ] **Step 4: Run SKILL.md test to verify GREEN**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py::test_skill_md_describes_agent_orchestration_and_boundaries -q
```

Expected: PASS.

- [ ] **Step 5: Commit Task 6**

```bash
git add skills/report_generator/SKILL.md skills/report_generator/tests/test_cli_and_boundaries.py
git commit -m "docs: define report generator workflow"
```

---

### Task 7: Full Verification and Spec Coverage

**Files:**
- Verify only; do not add new files unless a test exposes a gap.

- [ ] **Step 1: Run full report_generator tests**

Run:

```bash
uv run pytest skills/report_generator/tests -q
```

Expected: PASS.

- [ ] **Step 2: Run neighboring contract tests**

Run:

```bash
uv run pytest skills/report_extractor/tests/test_result_io.py skills/market_refresh/tests/test_contract.py -q
```

Expected: PASS.

- [ ] **Step 3: Run import smoke**

Run:

```bash
uv run python -c "from skills.report_generator.scripts.runtime import create_run_dir; from skills.report_generator.scripts.schema import load_schema; from skills.report_generator.scripts.results import merge_child_payloads; print('report_generator ok')"
```

Expected: `report_generator ok`.

- [ ] **Step 4: Search for forbidden cross-skill imports**

Run:

```bash
uv run python - <<'PY'
from pathlib import Path
text = '\n'.join(path.read_text(encoding='utf-8') for path in Path('skills/report_generator/scripts').glob('*.py'))
for forbidden in ['skills.report_extractor', 'skills.market_refresh', 'skills.report_composer', 'skills.neolyst', 'subprocess']:
    assert forbidden not in text, forbidden
print('boundary ok')
PY
```

Expected: `boundary ok`.

- [ ] **Step 5: Review changed files**

Run:

```bash
git status --short
git diff --stat
git diff -- skills/report_generator
```

Expected: changes are limited to `skills/report_generator/` and the plan/spec workflow files intentionally touched in this branch.

- [ ] **Step 6: Commit verification fixes if any**

Only if Step 1–4 required fixes:

```bash
git add skills/report_generator
git commit -m "test: verify report generator core"
```

---

## Spec Coverage Self-Review

- Goal: `skills/report_generator/` created in Task 1.
- Input `.docx` and `report_type`: SKILL.md in Task 6 defines user-facing inputs; Python handles `.docx` path in Task 1.
- Independent run directory: Task 1 covers default location and suffixing.
- Neolyst template/schema: Task 6 defines agent workflow and required outputs; Python does not call Neolyst.
- Full schema read and duplicate field validation: Task 2.
- Required `type` and `source`: Task 2.
- Supported sources: Task 2.
- Source grouping: Task 2 and CLI prepare in Task 5.
- Child skill collaboration: Task 6.
- Results/issues merge: Task 3 and Task 5.
- Stop on issues: Task 4 and Task 5.
- Formal `elements.yaml` only without issues: Task 4 and Task 5.
- No Word/PDF/Neolyst submission/report_composer: Task 6 and boundary test in Task 6.
- No cross-skill Python import/subprocess: Task 5 boundary test and Task 7 verification.
- Tests stay under `skills/report_generator/tests/`: all tests in this plan use that path.

No unresolved spec gaps remain in this plan.
