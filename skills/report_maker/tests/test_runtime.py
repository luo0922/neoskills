from __future__ import annotations

from scripts.runtime import create_run_dir, process_files


def test_create_run_dir_next_to_docx(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")

    result = create_run_dir(report)

    assert result["results"] == {"run_dir": str(tmp_path / "draft")}
    assert result["issues"] == []
    assert (tmp_path / "draft").is_dir()


def test_create_run_dir_recreates_existing_directory(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")
    run_dir = tmp_path / "draft"
    run_dir.mkdir()
    stale_file = run_dir / "stale.txt"
    stale_file.write_text("stale", encoding="utf-8")

    result = create_run_dir(report)

    assert result["results"] == {"run_dir": str(run_dir)}
    assert result["issues"] == []
    assert run_dir.is_dir()
    assert not stale_file.exists()


def test_process_files_returns_issue_when_docx_missing(tmp_path):
    result = process_files(tmp_path / "missing.docx")

    assert result["results"] == {"model_file": None}
    assert result["issues"] == [
        {
            "problem": f"原始 docx 不存在：{tmp_path / 'missing.docx'}",
            "suggestion": "请提供存在的 .docx 文件路径",
        }
    ]


def test_process_files_returns_issue_when_input_is_not_docx(tmp_path):
    report = tmp_path / "draft.txt"
    report.write_text("not docx", encoding="utf-8")

    result = process_files(report)

    assert result["results"] == {"model_file": None}
    assert result["issues"] == [
        {
            "problem": f"输入文件不是 .docx：{report}",
            "suggestion": "请提供原始研究报告 .docx 文件",
        }
    ]


def test_process_files_with_valid_model_file(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")
    model = tmp_path / "model.xlsx"
    model.write_bytes(b"fake excel")

    result = process_files(report, model_file=str(model))

    assert result["issues"] == []
    assert result["results"]["model_file"] == str(model)


def test_process_files_with_xls_model_file(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")
    model = tmp_path / "model.xls"
    model.write_bytes(b"fake excel")

    result = process_files(report, model_file=str(model))

    assert result["issues"] == []
    assert result["results"]["model_file"] == str(model)


def test_process_files_with_invalid_model_file_suffix(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")
    model = tmp_path / "model.txt"
    model.write_text("not excel", encoding="utf-8")

    result = process_files(report, model_file=str(model))

    assert len(result["issues"]) == 1
    assert result["issues"][0]["field"] == "model_file"
    assert ".xlsx" in result["issues"][0]["suggestion"]
    assert result["results"]["model_file"] is None


def test_process_files_with_missing_model_file(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")

    result = process_files(report, model_file=str(tmp_path / "missing.xlsx"))

    assert len(result["issues"]) == 1
    assert result["issues"][0]["field"] == "model_file"
    assert "不存在" in result["issues"][0]["problem"]
    assert result["results"]["model_file"] is None


def test_process_files_without_model_file(tmp_path):
    report = tmp_path / "draft.docx"
    report.write_bytes(b"placeholder")

    result = process_files(report)

    assert result["issues"] == []
    assert result["results"]["model_file"] is None
