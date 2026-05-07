from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from scripts.artifacts import plan_local_artifacts
from scripts.cli import main


def _run_main(argv: list[str]) -> tuple[int, dict]:
    old_stdout = sys.stdout
    sys.stdout = buf = io.StringIO()
    try:
        code = main(argv)
    finally:
        sys.stdout = old_stdout
    return code, json.loads(buf.getvalue())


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
            "suggestion": "先完成 report_maker merge，并确认没有 issues。",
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


def test_cli_artifacts_plan_writes_paths(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    code, payload = _run_main(["artifacts-plan", "--run-dir", str(run_dir)])

    assert code == 0
    assert payload["issues"] == []
    assert payload["results"]["final_docx"] == str(run_dir / "final.docx")
    assert payload["results"]["final_pdf"] == str(run_dir / "final.pdf")


def test_cli_artifacts_plan_returns_one_when_inputs_missing(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    code, payload = _run_main(["artifacts-plan", "--run-dir", str(run_dir)])

    assert code == 1
    assert len(payload["issues"]) > 0
    assert [issue["field"] for issue in payload["issues"]] == ["template.docx", "schema.yaml", "elements.yaml"]


def test_cli_artifacts_success_requires_final_word_and_pdf(tmp_path, write_yaml):
    run_dir = tmp_path / "run"
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    code, payload = _run_main(
        [
            "artifacts-success",
            "--elements-yaml", str(run_dir / "elements.yaml"),
            "--final-docx", str(run_dir / "final.docx"),
            "--final-pdf", str(run_dir / "final.pdf"),
        ]
    )

    assert code == 1
    assert len(payload["issues"]) > 0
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

    code, payload = _run_main(
        [
            "artifacts-success",
            "--elements-yaml", str(elements),
            "--final-docx", str(final_docx),
            "--final-pdf", str(final_pdf),
        ]
    )

    assert code == 0
    assert payload["issues"] == []
    assert payload["results"] == {
        "elements_yaml": str(elements),
        "final_docx": str(final_docx),
        "final_pdf": str(final_pdf),
    }


def test_cli_artifacts_failure_records_partial_artifacts(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    elements = write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})
    final_docx = write_docx(run_dir / "final.docx")

    code, payload = _run_main(
        [
            "artifacts-failure",
            "--failed-step", "word2pdf",
            "--reason", "HTTP 500",
            "--suggestion", "检查 Word 转 PDF 服务。",
            "--elements-yaml", str(elements),
            "--final-docx", str(final_docx),
        ]
    )

    assert code == 1
    assert len(payload["issues"]) > 0
    assert payload["results"] == {
        "elements_yaml": str(elements),
        "final_docx": str(final_docx),
    }
    assert payload["issues"] == [
        {
            "field": "word2pdf",
            "problem": "HTTP 500",
            "suggestion": "检查 Word 转 PDF 服务。",
        }
    ]


def test_sanitize_filename_replaces_special_chars():
    from scripts.artifacts import sanitize_filename

    assert sanitize_filename("A/B:C*D?E\"F<G>H|I") == "A_B_C_D_E_F_G_H_I"


def test_sanitize_filename_normalizes_whitespace():
    from scripts.artifacts import sanitize_filename

    assert sanitize_filename("  hello   world  ") == "hello world"


def test_sanitize_filename_truncates_long_title():
    from scripts.artifacts import sanitize_filename

    long_title = "A" * 150
    result = sanitize_filename(long_title)
    assert len(result) == 120
    assert result == "A" * 120


def test_sanitize_filename_truncation_preserves_word_boundary():
    from scripts.artifacts import sanitize_filename

    title = "A" * 119 + " B"
    result = sanitize_filename(title)
    assert len(result) < 121
    assert not result.endswith("B")
    assert result.rstrip() == result


def test_sanitize_filename_preserves_chinese():
    from scripts.artifacts import sanitize_filename

    assert sanitize_filename(" Vertiv：AI 需求驱动盈利增长 ") == "Vertiv：AI 需求驱动盈利增长"


def test_plan_local_artifacts_with_title_uses_sanitized_filename(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    payload = plan_local_artifacts(run_dir, title="Vertiv: AI Demand/Drive")

    assert payload["results"]["title_source"] == "elements"
    assert payload["results"]["final_docx"] == str(run_dir / "Vertiv_ AI Demand_Drive.docx")
    assert payload["results"]["final_pdf"] == str(run_dir / "Vertiv_ AI Demand_Drive.pdf")
    assert payload["issues"] == []


def test_plan_local_artifacts_without_title_uses_default_names(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    payload = plan_local_artifacts(run_dir)

    assert "title_source" not in payload["results"]
    assert payload["results"]["final_docx"] == str(run_dir / "final.docx")
    assert payload["results"]["final_pdf"] == str(run_dir / "final.pdf")
    assert payload["issues"] == []


def test_plan_local_artifacts_with_empty_title_uses_default_names(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    payload = plan_local_artifacts(run_dir, title="")

    assert "title_source" not in payload["results"]
    assert payload["results"]["final_docx"] == str(run_dir / "final.docx")
    assert payload["issues"] == []
