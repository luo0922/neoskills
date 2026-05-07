# Report Generator Local Artifacts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend `report_generator` so a successful `elements.yaml` run continues to produce final Word and PDF local artifacts through `report_composer` and `word2pdf` skill boundaries.

**Architecture:** Keep cross-skill orchestration in `skills/report_generator/SKILL.md`. Add deterministic Python code only for local path planning, required input checks, artifact result recording, and final artifact verification. Do not import or subprocess `report_composer`, `word2pdf`, `neolyst`, `report_extractor`, or `market_refresh` from `report_generator` Python.

**Tech Stack:** Python 3.12, `uv`, `pytest`, existing `report_generator` scripts, existing `report_composer` skill, existing `word2pdf` skill.

---

## File Structure

- Create `skills/report_generator/scripts/artifacts.py`
  - Owns deterministic local artifact helpers.
  - Checks `template.docx`, `schema.yaml`, and `elements.yaml` exist.
  - Computes `final_docx` and `final_pdf` paths under the run directory.
  - Writes success/failure JSON payloads for local artifact generation.
  - Verifies final Word/PDF files exist.

- Modify `skills/report_generator/scripts/cli.py`
  - Add `artifacts-plan`, `artifacts-success`, and `artifacts-failure` subcommands.
  - Keep `prepare` and `merge` behavior unchanged.

- Modify `skills/report_generator/SKILL.md`
  - Change the boundary from “stops at `elements.yaml`” to “stops at local Word/PDF artifacts.”
  - Add agent workflow steps: call `report_composer`, then call `word2pdf`.
  - Keep Python boundary: no import or subprocess of other skills.

- Modify `skills/report_generator/tests/test_cli_and_boundaries.py`
  - Update boundary assertions to include `report_composer` and `word2pdf` as agent-orchestrated skills.
  - Keep Python import/subprocess checks strict.

- Create `skills/report_generator/tests/test_artifacts.py`
  - Cover local input checks, output path planning, success payload, failure payload, and missing final artifacts.

---

### Task 1: Add artifact path planning and input checks

**Files:**
- Create: `skills/report_generator/scripts/artifacts.py`
- Test: `skills/report_generator/tests/test_artifacts.py`

- [ ] **Step 1: Write the failing tests**

Create `skills/report_generator/tests/test_artifacts.py` with this content:

```python
from __future__ import annotations

import json
from pathlib import Path

from skills.report_generator.scripts.artifacts import plan_local_artifacts


def test_plan_local_artifacts_requires_template_schema_and_elements(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})

    payload = plan_local_artifacts(run_dir)

    assert payload["results"] == {}
    assert payload["issues"] == [
        {
            "field": "elements.yaml",
            "problem": f"本地产物输入不存在: {run_dir / 'elements.yaml'}",
            "suggestion": "先完成 report_generator merge，并确认没有 issues。",
        }
    ]


def test_plan_local_artifacts_returns_expected_paths(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    payload = plan_local_artifacts(run_dir)

    assert payload == {
        "results": {
            "template_docx": str(run_dir / "template.docx"),
            "schema_yaml": str(run_dir / "schema.yaml"),
            "elements_yaml": str(run_dir / "elements.yaml"),
            "final_docx": str(run_dir / "final.docx"),
            "final_pdf": str(run_dir / "final.pdf"),
        },
        "issues": [],
    }
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
uv run pytest skills/report_generator/tests/test_artifacts.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'skills.report_generator.scripts.artifacts'`.

- [ ] **Step 3: Add minimal implementation**

Create `skills/report_generator/scripts/artifacts.py` with this content:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from skills.report_generator.scripts.issues import new_payload


REQUIRED_LOCAL_INPUTS = (
    ("template.docx", "template.docx", "先通过 neolyst 获取运行时模板。"),
    ("schema.yaml", "schema.yaml", "先通过 neolyst 获取运行时 schema。"),
    ("elements.yaml", "elements.yaml", "先完成 report_generator merge，并确认没有 issues。"),
)


def _missing_input_issue(field: str, path: Path, suggestion: str) -> dict[str, str]:
    return {
        "field": field,
        "problem": f"本地产物输入不存在: {path}",
        "suggestion": suggestion,
    }


def plan_local_artifacts(run_dir: str | Path) -> dict[str, Any]:
    root = Path(run_dir)
    payload = new_payload()
    issues = []
    for field, filename, suggestion in REQUIRED_LOCAL_INPUTS:
        path = root / filename
        if not path.exists():
            issues.append(_missing_input_issue(field, path, suggestion))

    if issues:
        payload["issues"] = issues
        return payload

    payload["results"] = {
        "template_docx": str(root / "template.docx"),
        "schema_yaml": str(root / "schema.yaml"),
        "elements_yaml": str(root / "elements.yaml"),
        "final_docx": str(root / "final.docx"),
        "final_pdf": str(root / "final.pdf"),
    }
    return payload
```

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
uv run pytest skills/report_generator/tests/test_artifacts.py -q
```

Expected: `2 passed`.

- [ ] **Step 5: Commit**

Do not commit unless the user explicitly asked for commits in this session. If commits are requested later, stage only:

```bash
git add skills/report_generator/scripts/artifacts.py skills/report_generator/tests/test_artifacts.py
```

---

### Task 2: Add artifact CLI subcommands

**Files:**
- Modify: `skills/report_generator/scripts/cli.py`
- Modify: `skills/report_generator/scripts/artifacts.py`
- Test: `skills/report_generator/tests/test_artifacts.py`

- [ ] **Step 1: Write the failing CLI tests**

Append these tests to `skills/report_generator/tests/test_artifacts.py`:

```python
from skills.report_generator.scripts.cli import main


def test_cli_artifacts_plan_writes_paths(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})
    output = tmp_path / "artifacts_plan.json"

    code = main(["artifacts-plan", "--run-dir", str(run_dir), "--output-json", str(output)])

    assert code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["results"]["final_docx"] == str(run_dir / "final.docx")
    assert payload["results"]["final_pdf"] == str(run_dir / "final.pdf")
    assert payload["issues"] == []


def test_cli_artifacts_plan_returns_one_when_inputs_missing(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    output = tmp_path / "artifacts_plan.json"

    code = main(["artifacts-plan", "--run-dir", str(run_dir), "--output-json", str(output)])

    assert code == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert [issue["field"] for issue in payload["issues"]] == ["template.docx", "schema.yaml", "elements.yaml"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
uv run pytest skills/report_generator/tests/test_artifacts.py::test_cli_artifacts_plan_writes_paths skills/report_generator/tests/test_artifacts.py::test_cli_artifacts_plan_returns_one_when_inputs_missing -q
```

Expected: FAIL with argparse invalid choice for `artifacts-plan`.

- [ ] **Step 3: Add CLI implementation**

In `skills/report_generator/scripts/cli.py`, add this import near the existing imports:

```python
from skills.report_generator.scripts.artifacts import plan_local_artifacts
```

Add this function after `_merge`:

```python
def _artifacts_plan(args: argparse.Namespace) -> int:
    payload = plan_local_artifacts(args.run_dir)
    _write_output(args.output_json, payload)
    return 1 if payload["issues"] else 0
```

Add this parser block in `build_parser()` after the `merge` parser:

```python
    artifacts_plan = subparsers.add_parser("artifacts-plan")
    artifacts_plan.add_argument("--run-dir", required=True)
    artifacts_plan.add_argument("--output-json", required=True)
    artifacts_plan.set_defaults(func=_artifacts_plan)
```

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
uv run pytest skills/report_generator/tests/test_artifacts.py -q
```

Expected: `4 passed`.

- [ ] **Step 5: Commit**

Do not commit unless the user explicitly asked for commits in this session. If commits are requested later, stage only:

```bash
git add skills/report_generator/scripts/cli.py skills/report_generator/scripts/artifacts.py skills/report_generator/tests/test_artifacts.py
```

---

### Task 3: Record success and failure payloads for local artifacts

**Files:**
- Modify: `skills/report_generator/scripts/artifacts.py`
- Modify: `skills/report_generator/scripts/cli.py`
- Test: `skills/report_generator/tests/test_artifacts.py`

- [ ] **Step 1: Write failing tests for success and failure payloads**

Append these tests to `skills/report_generator/tests/test_artifacts.py`:

```python
def test_cli_artifacts_success_requires_final_word_and_pdf(tmp_path, write_yaml):
    run_dir = tmp_path / "run"
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})
    output = tmp_path / "local_artifacts_result.json"

    code = main(
        [
            "artifacts-success",
            "--elements-yaml",
            str(run_dir / "elements.yaml"),
            "--final-docx",
            str(run_dir / "final.docx"),
            "--final-pdf",
            str(run_dir / "final.pdf"),
            "--output-json",
            str(output),
        ]
    )

    assert code == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["results"] == {
        "elements_yaml": str(run_dir / "elements.yaml"),
    }
    assert payload["issues"] == [
        {
            "field": "final_docx",
            "problem": f"最终 Word 不存在: {run_dir / 'final.docx'}",
            "suggestion": "检查 report_composer 是否成功写出 output_docx_path。",
        },
        {
            "field": "final_pdf",
            "problem": f"最终 PDF 不存在: {run_dir / 'final.pdf'}",
            "suggestion": "检查 word2pdf 是否成功写出 output_pdf_path。",
        },
    ]


def test_cli_artifacts_success_writes_final_paths(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    elements = write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})
    final_docx = write_docx(run_dir / "final.docx")
    final_pdf = run_dir / "final.pdf"
    final_pdf.write_bytes(b"%PDF-1.4\n")
    output = tmp_path / "local_artifacts_result.json"

    code = main(
        [
            "artifacts-success",
            "--elements-yaml",
            str(elements),
            "--final-docx",
            str(final_docx),
            "--final-pdf",
            str(final_pdf),
            "--output-json",
            str(output),
        ]
    )

    assert code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload == {
        "results": {
            "elements_yaml": str(elements),
            "final_docx": str(final_docx),
            "final_pdf": str(final_pdf),
        },
        "issues": [],
    }


def test_cli_artifacts_failure_records_partial_artifacts(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    elements = write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})
    final_docx = write_docx(run_dir / "final.docx")
    output = tmp_path / "local_artifacts_result.json"

    code = main(
        [
            "artifacts-failure",
            "--failed-step",
            "word2pdf",
            "--reason",
            "HTTP 500",
            "--suggestion",
            "检查 Word 转 PDF 服务。",
            "--elements-yaml",
            str(elements),
            "--final-docx",
            str(final_docx),
            "--output-json",
            str(output),
        ]
    )

    assert code == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload == {
        "results": {
            "elements_yaml": str(elements),
            "final_docx": str(final_docx),
        },
        "issues": [
            {
                "field": "word2pdf",
                "problem": "HTTP 500",
                "suggestion": "检查 Word 转 PDF 服务。",
            }
        ],
    }
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
uv run pytest skills/report_generator/tests/test_artifacts.py::test_cli_artifacts_success_requires_final_word_and_pdf skills/report_generator/tests/test_artifacts.py::test_cli_artifacts_success_writes_final_paths skills/report_generator/tests/test_artifacts.py::test_cli_artifacts_failure_records_partial_artifacts -q
```

Expected: FAIL with argparse invalid choice for `artifacts-success` and `artifacts-failure`.

- [ ] **Step 3: Add artifact result functions**

Append this code to `skills/report_generator/scripts/artifacts.py`:

```python
def _existing_result(name: str, path: str | Path) -> tuple[str, str] | None:
    artifact = Path(path)
    if artifact.exists():
        return name, str(artifact)
    return None


def _missing_final_issue(field: str, path: Path, suggestion: str) -> dict[str, str]:
    return {
        "field": field,
        "problem": f"{field.replace('_', ' ').replace('docx', 'Word').replace('pdf', 'PDF')} 不存在: {path}",
        "suggestion": suggestion,
    }


def local_artifacts_success(elements_yaml: str | Path, final_docx: str | Path, final_pdf: str | Path) -> dict[str, Any]:
    payload = new_payload()
    results: dict[str, str] = {}
    elements_result = _existing_result("elements_yaml", elements_yaml)
    if elements_result:
        results[elements_result[0]] = elements_result[1]

    docx_path = Path(final_docx)
    pdf_path = Path(final_pdf)
    issues = []
    if docx_path.exists():
        results["final_docx"] = str(docx_path)
    else:
        issues.append(
            {
                "field": "final_docx",
                "problem": f"最终 Word 不存在: {docx_path}",
                "suggestion": "检查 report_composer 是否成功写出 output_docx_path。",
            }
        )
    if pdf_path.exists():
        results["final_pdf"] = str(pdf_path)
    else:
        issues.append(
            {
                "field": "final_pdf",
                "problem": f"最终 PDF 不存在: {pdf_path}",
                "suggestion": "检查 word2pdf 是否成功写出 output_pdf_path。",
            }
        )

    payload["results"] = results
    payload["issues"] = issues
    return payload


def local_artifacts_failure(
    failed_step: str,
    reason: str,
    suggestion: str,
    elements_yaml: str | Path | None = None,
    final_docx: str | Path | None = None,
    final_pdf: str | Path | None = None,
) -> dict[str, Any]:
    payload = new_payload()
    for name, path in (
        ("elements_yaml", elements_yaml),
        ("final_docx", final_docx),
        ("final_pdf", final_pdf),
    ):
        if path is None:
            continue
        result = _existing_result(name, path)
        if result:
            payload["results"][result[0]] = result[1]
    payload["issues"] = [{"field": failed_step, "problem": reason, "suggestion": suggestion}]
    return payload
```

- [ ] **Step 4: Add CLI subcommands**

In `skills/report_generator/scripts/cli.py`, replace the artifacts import with:

```python
from skills.report_generator.scripts.artifacts import local_artifacts_failure, local_artifacts_success, plan_local_artifacts
```

Add these functions after `_artifacts_plan`:

```python
def _artifacts_success(args: argparse.Namespace) -> int:
    payload = local_artifacts_success(args.elements_yaml, args.final_docx, args.final_pdf)
    _write_output(args.output_json, payload)
    return 1 if payload["issues"] else 0


def _artifacts_failure(args: argparse.Namespace) -> int:
    payload = local_artifacts_failure(
        args.failed_step,
        args.reason,
        args.suggestion,
        elements_yaml=args.elements_yaml,
        final_docx=args.final_docx,
        final_pdf=args.final_pdf,
    )
    _write_output(args.output_json, payload)
    return 1
```

Add these parser blocks in `build_parser()` after `artifacts-plan`:

```python
    artifacts_success = subparsers.add_parser("artifacts-success")
    artifacts_success.add_argument("--elements-yaml", required=True)
    artifacts_success.add_argument("--final-docx", required=True)
    artifacts_success.add_argument("--final-pdf", required=True)
    artifacts_success.add_argument("--output-json", required=True)
    artifacts_success.set_defaults(func=_artifacts_success)

    artifacts_failure = subparsers.add_parser("artifacts-failure")
    artifacts_failure.add_argument("--failed-step", required=True)
    artifacts_failure.add_argument("--reason", required=True)
    artifacts_failure.add_argument("--suggestion", required=True)
    artifacts_failure.add_argument("--elements-yaml")
    artifacts_failure.add_argument("--final-docx")
    artifacts_failure.add_argument("--final-pdf")
    artifacts_failure.add_argument("--output-json", required=True)
    artifacts_failure.set_defaults(func=_artifacts_failure)
```

- [ ] **Step 5: Run tests to verify they pass**

Run:

```bash
uv run pytest skills/report_generator/tests/test_artifacts.py -q
```

Expected: `7 passed`.

- [ ] **Step 6: Commit**

Do not commit unless the user explicitly asked for commits in this session. If commits are requested later, stage only:

```bash
git add skills/report_generator/scripts/artifacts.py skills/report_generator/scripts/cli.py skills/report_generator/tests/test_artifacts.py
```

---

### Task 4: Update report_generator workflow for Word and PDF generation

**Files:**
- Modify: `skills/report_generator/SKILL.md`
- Modify: `skills/report_generator/tests/test_cli_and_boundaries.py`

- [ ] **Step 1: Write failing boundary test updates**

In `skills/report_generator/tests/test_cli_and_boundaries.py`, update `FORBIDDEN_IMPORTS` to include `skills.word2pdf`:

```python
FORBIDDEN_IMPORTS = (
    "skills.report_extractor",
    "skills.market_refresh",
    "skills.report_composer",
    "skills.neolyst",
    "skills.word2pdf",
)
```

Replace `test_skill_md_describes_agent_orchestration_and_boundaries` with:

```python
def test_skill_md_describes_agent_orchestration_and_boundaries():
    text = Path("skills/report_generator/SKILL.md").read_text(encoding="utf-8")

    assert "name: report_generator" in text
    assert "source: report" in text
    assert "source: market_data" in text
    assert "report_extractor" in text
    assert "market_refresh" in text
    assert "neolyst" in text
    assert "report_composer" in text
    assert "word2pdf" in text
    assert "有 issues 时停止" in text
    assert "生成最终 Word" in text
    assert "生成最终 PDF" in text
    assert "Python 代码不得 import 或 subprocess 其他 skill" in text
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py::test_skill_md_describes_agent_orchestration_and_boundaries -q
```

Expected: FAIL because current `SKILL.md` still says `不调用 report_composer` and `不生成 PDF`.

- [ ] **Step 3: Update SKILL.md responsibilities and workflow**

In `skills/report_generator/SKILL.md`, make these content changes:

1. Replace the first responsibility sentence with:

```markdown
`report_generator` 负责从原始 `.docx` 和 `report_type` 生成正式 `elements.yaml`，再通过下游 skill 生成最终 Word 和 PDF；发现 `issues` 时立即停止。
```

2. In “负责”, add after `无 issues 时写正式 elements.yaml`:

```markdown
- 协调 `report_composer` 基于 `template.docx`、`schema.yaml` 和 `elements.yaml` 生成最终 Word。
- 协调 `word2pdf` 把最终 Word 转成最终 PDF。
- 返回 `elements.yaml`、最终 Word 和最终 PDF 的本地路径。
```

3. In “不负责”, replace the old Word/PDF exclusions with:

```markdown
- 不在 Python 代码中调用 report_composer 或 word2pdf。
- 不保存、上传或提交 Neolyst 报告。
- 不处理人工补值或重试闭环。
```

4. In “跨 skill 协作只能由 agent 按本 workflow 调用”, add:

```markdown
- `report_composer`
- `word2pdf`
```

5. Replace the end of step 7 with:

```markdown
如果无 issues：

- 正式 `elements.yaml` 位于 `<run_dir>/elements.yaml`。
- 继续生成最终 Word 和 PDF。
```

6. Add these new workflow sections after step 7:

```markdown
### 8. 规划本地产物路径

运行：

```bash
uv run python skills/report_generator/scripts/cli.py artifacts-plan --run-dir <run_dir> --output-json <run_dir>/local_artifacts_plan.json
```

成功后读取 `local_artifacts_plan.json`：

- `template_docx`
- `schema_yaml`
- `elements_yaml`
- `final_docx`
- `final_pdf`

如果返回码为 `1` 或有 issues，停止，并向用户返回已有产物和 issues。

### 9. 调用 report_composer 生成最终 Word

使用 `report_composer` skill，传入：

- `template_docx`
- `schema_yaml`
- `elements_yaml`
- `output_docx_path`: `final_docx`

`report_generator` 不在 Python 中 import 或 subprocess `report_composer`。如果 composer 失败，运行：

```bash
uv run python skills/report_generator/scripts/cli.py artifacts-failure --failed-step report_composer --reason "<composer 错误摘要>" --suggestion "检查失败字段、模板占位符和 elements.yaml。" --elements-yaml <elements_yaml> --output-json <run_dir>/local_artifacts_result.json
```

然后停止。

### 10. 调用 word2pdf 生成最终 PDF

使用 `word2pdf` skill，传入：

- 输入 Word：`final_docx`
- 输出 PDF：`final_pdf`

命令形式：

```bash
uv run python skills/word2pdf/scripts/cli.py convert --input-docx <final_docx> --output-pdf <final_pdf>
```

`report_generator` 不在 Python 中 import 或 subprocess `word2pdf`。如果 PDF 转换失败，运行：

```bash
uv run python skills/report_generator/scripts/cli.py artifacts-failure --failed-step word2pdf --reason "<word2pdf 错误摘要>" --suggestion "检查 Word 转 PDF 服务和最终 Word 文件。" --elements-yaml <elements_yaml> --final-docx <final_docx> --output-json <run_dir>/local_artifacts_result.json
```

然后停止。

### 11. 记录本地产物结果

Word 和 PDF 都生成后，运行：

```bash
uv run python skills/report_generator/scripts/cli.py artifacts-success --elements-yaml <elements_yaml> --final-docx <final_docx> --final-pdf <final_pdf> --output-json <run_dir>/local_artifacts_result.json
```

如果返回码为 `1` 或有 issues，停止。成功时向用户返回：

- `elements_yaml`
- `final_docx`
- `final_pdf`
```

7. Update “完成检查” to include:

```markdown
- [ ] 无 issues 时存在最终 Word。
- [ ] 无 issues 时存在最终 PDF。
- [ ] `local_artifacts_result.json` 返回 `elements_yaml`、`final_docx` 和 `final_pdf`。
- [ ] Python 代码没有 import 或 subprocess 其他 skill。
```

Remove the old checks:

```markdown
- [ ] 没有调用 report_composer。
```

- [ ] **Step 4: Run test to verify it passes**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py::test_skill_md_describes_agent_orchestration_and_boundaries -q
```

Expected: `1 passed`.

- [ ] **Step 5: Commit**

Do not commit unless the user explicitly asked for commits in this session. If commits are requested later, stage only:

```bash
git add skills/report_generator/SKILL.md skills/report_generator/tests/test_cli_and_boundaries.py
```

---

### Task 5: Verify boundary, targeted tests, and full relevant suite

**Files:**
- Verify only.

- [ ] **Step 1: Verify report_generator Python still does not reference other skill imports**

Run:

```bash
uv run pytest skills/report_generator/tests/test_cli_and_boundaries.py::test_report_generator_python_does_not_import_or_subprocess_other_skills -q
```

Expected: `1 passed`.

- [ ] **Step 2: Run all report_generator tests**

Run:

```bash
uv run pytest skills/report_generator/tests -q
```

Expected: all tests pass.

- [ ] **Step 3: Run word2pdf tests because the workflow now depends on that skill**

Run:

```bash
uv run pytest skills/word2pdf/tests -q
```

Expected: all tests pass.

- [ ] **Step 4: Check for accidental cross-skill Python calls by text search**

Run:

```bash
python - <<'PY'
from pathlib import Path
text = '\n'.join(p.read_text(encoding='utf-8') for p in Path('skills/report_generator/scripts').glob('*.py'))
for forbidden in ['skills.report_composer', 'skills.word2pdf', 'subprocess']:
    if forbidden in text:
        raise SystemExit(f'forbidden reference found: {forbidden}')
print('boundary ok')
PY
```

Expected:

```text
boundary ok
```

- [ ] **Step 5: Review git diff**

Run:

```bash
git diff -- skills/report_generator
```

Expected:

- Changes are limited to `skills/report_generator/`.
- No changes in `skills/report_composer/`, `skills/word2pdf/`, `skills/neolyst/`, or Supabase migrations.
- `report_generator` Python only handles deterministic local artifact records and does not call other skills.

---

## Self-Review

- Spec coverage: Covered composer success/failure, PDF success/failure, successful result paths, failure partial paths, missing local inputs, and no cross-skill Python import.
- Placeholder scan: No placeholders remain. Commands and expected outputs are concrete.
- Type consistency: Function names and CLI subcommands are consistent across tasks: `plan_local_artifacts`, `local_artifacts_success`, `local_artifacts_failure`, `artifacts-plan`, `artifacts-success`, and `artifacts-failure`.
