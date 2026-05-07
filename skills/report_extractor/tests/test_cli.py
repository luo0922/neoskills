"""CLI 集成测试：每个子命令的 happy path + 失败路径。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL_ROOT = Path(__file__).resolve().parent.parent
CLI = [sys.executable, str(SKILL_ROOT / "scripts" / "cli.py")]


def _run(*args, stdin: str | None = None) -> dict:
    """跑 CLI 命令并返回解析后的 JSON 输出。"""
    result = subprocess.run(
        CLI + list(args),
        input=stdin,
        capture_output=True,
        text=True,
    )
    if not result.stdout.strip():
        raise AssertionError(f"CLI 没有输出。stderr: {result.stderr}")
    return json.loads(result.stdout)


# ── inspect-docx ──


def test_cli_inspect_docx(zh_1_weisheng):
    out = _run("inspect-docx", str(zh_1_weisheng), "--max-chars", "50")
    assert out["ok"] is True
    assert len(out["results"]["body"]) > 0


# ── scan-template ──


def test_cli_scan_template(zh_template):
    out = _run("scan-template", str(zh_template))
    assert out["ok"] is True
    fields = out["results"]["fields"]
    assert "body" in fields
    assert fields["body"]["placeholders"][0]["body_index"] is not None


def test_cli_scan_template_includes_guards(zh_template):
    out = _run("scan-template", str(zh_template))
    fields = out["results"]["fields"]
    assert fields["a1_en"]["guarded_by"] == "a1_cn"


# ── slice ──


def test_cli_slice_section(zh_1_weisheng, tmp_path):
    out_file = tmp_path / "body.docx"
    out = _run(
        "slice", str(zh_1_weisheng),
        "--out", str(out_file),
        "--outer-before", "[Table_Main]",
        "--outer-after", "APPENDIX 1",
    )
    assert out["ok"] is True
    assert out_file.exists()


def test_cli_slice_cell(zh_1_weisheng, tmp_path):
    out_file = tmp_path / "abs.docx"
    cp = tmp_path / "cp.json"
    cp.write_text(json.dumps([[0, 8, 1]]))
    out = _run(
        "slice", str(zh_1_weisheng),
        "--out", str(out_file),
        "--cell-path-json", str(cp),
        "--inner-before", "(Please see APPENDIX 1 for English summary)",
    )
    assert out["ok"] is True
    assert out_file.exists()


def test_cli_slice_failure_returns_diagnosis(zh_1_weisheng, tmp_path):
    out_file = tmp_path / "x.docx"
    out = _run(
        "slice", str(zh_1_weisheng),
        "--out", str(out_file),
        "--outer-before", "this anchor does not exist",
    )
    assert out["ok"] is False
    assert out["diagnosis"]["phase"] == "outer_before"
    assert out["diagnosis"]["match_count"] == 0


# ── read-cell ──


def test_cli_read_cell(zh_1_weisheng, tmp_path):
    cp = tmp_path / "cp.json"
    cp.write_text(json.dumps([[0, 8, 1]]))
    out = _run("read-cell", str(zh_1_weisheng), "--cell-path-json", str(cp))
    assert out["ok"] is True
    assert "威胜控股" in out["results"]["joined"]


def test_cli_read_cell_invalid_path(zh_1_weisheng, tmp_path):
    cp = tmp_path / "cp.json"
    cp.write_text(json.dumps([[99, 0, 0]]))
    out = _run("read-cell", str(zh_1_weisheng), "--cell-path-json", str(cp))
    assert out["ok"] is False
    assert out["diagnosis"]["phase"] == "cell_path"


# ── validate-fragment ──


def test_cli_validate_fragment(zh_1_weisheng, tmp_path):
    # 先 slice 再 validate-fragment
    out_file = tmp_path / "body.docx"
    _run(
        "slice", str(zh_1_weisheng),
        "--out", str(out_file),
        "--outer-before", "[Table_Main]",
        "--outer-after", "APPENDIX 1",
    )
    out = _run("validate-fragment", str(out_file))
    assert out["ok"] is True
    assert out["results"]["valid"] is True
    assert out["results"]["paragraph_count"] > 0


# ── write-result + validate-result 往返 ──


def test_cli_write_result_then_validate(zh_template, zh_schema, zh_1_weisheng, tmp_path):
    import yaml
    schema = yaml.safe_load(Path(zh_schema).read_text(encoding="utf-8"))
    results = {}
    for name, spec in schema.items():
        if not isinstance(spec, dict):
            continue
        if spec.get("type") == "fragment":
            results[name] = str(zh_1_weisheng)
        else:
            results[name] = "stub"

    payload = json.dumps({"results": results, "issues": []}, ensure_ascii=False)
    rj = tmp_path / "result.json"

    out = _run("write-result", "--output", str(rj), stdin=payload)
    assert out["ok"] is True
    assert Path(out["results"]["path"]).exists()

    out2 = _run(
        "validate-result",
        "--result-json", str(rj),
        "--schema", str(zh_schema),
        "--template", str(zh_template),
    )
    assert out2["ok"] is True
    # results 全部有值——issues 应该为空（除非 schema 里有些字段没在模板里）
    assert isinstance(out2["results"]["issues"], list)
