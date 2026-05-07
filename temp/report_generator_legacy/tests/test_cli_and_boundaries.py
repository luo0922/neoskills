from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

from scripts.cli import main

_SKILL_ROOT = Path(__file__).resolve().parent.parent


FORBIDDEN_IMPORTS = (
    "skills.report_extractor",
    "skills.market_refresh",
    "skills.report_composer",
    "skills.neolyst",
    "skills.word2pdf",
)



def _run_main(argv: list[str]) -> tuple[int, dict]:
    old_stdout = sys.stdout
    sys.stdout = buf = io.StringIO()
    try:
        code = main(argv)
    finally:
        sys.stdout = old_stdout
    return code, json.loads(buf.getvalue())



def test_cli_create_run_dir_creates_run_dir(tmp_path, write_docx):
    report = write_docx(tmp_path / "draft.docx")

    code, payload = _run_main(["create-run-dir", "--report-docx", str(report)])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["run_dir"] == str(tmp_path / "draft")
    assert (tmp_path / "draft").is_dir()



def test_cli_create_run_dir_recreates_existing_directory(tmp_path, write_docx):
    report = write_docx(tmp_path / "draft.docx")
    run_dir = tmp_path / "draft"
    run_dir.mkdir()
    (run_dir / "stale.txt").write_text("stale", encoding="utf-8")

    code, payload = _run_main(["create-run-dir", "--report-docx", str(report)])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["run_dir"] == str(run_dir)
    assert not (run_dir / "stale.txt").exists()



def test_cli_process_files_with_valid_model_file(tmp_path, write_docx):
    report = write_docx(tmp_path / "draft.docx")
    model = tmp_path / "model.xlsx"
    model.write_bytes(b"fake excel")

    code, payload = _run_main([
        "process-files",
        "--report-docx", str(report),
        "--model-file", str(model),
    ])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["model_file"] == str(model)



def test_cli_process_files_model_file_invalid_suffix(tmp_path, write_docx):
    report = write_docx(tmp_path / "draft.docx")
    model = tmp_path / "model.txt"
    model.write_text("not excel", encoding="utf-8")

    code, payload = _run_main([
        "process-files",
        "--report-docx", str(report),
        "--model-file", str(model),
    ])

    assert code == 1
    assert payload["ok"] is False
    assert any("model_file" in str(i) for i in payload["issues"])



def test_cli_process_files_without_model_file_returns_null(tmp_path, write_docx):
    report = write_docx(tmp_path / "draft.docx")

    code, payload = _run_main(["process-files", "--report-docx", str(report)])

    assert code == 0
    assert payload["results"]["model_file"] is None



def test_cli_prepare_schema_creates_schema_subsets(tmp_path, write_yaml):
    schema = write_yaml(
        tmp_path / "schema.yaml",
        {
            "ticker": {"type": "string", "source": "report"},
            "current_price": {"type": "string", "source": "market_data"},
        },
    )
    run_dir = tmp_path / "draft"
    run_dir.mkdir()

    code, payload = _run_main(["prepare-schema", "--schema", str(schema), "--run-dir", str(run_dir)])

    assert code == 0
    assert payload["ok"] is True
    results = payload["results"]
    assert Path(results["report_schema"]).read_text(encoding="utf-8") == "ticker:\n  type: string\n  source: report\n"
    assert Path(results["market_schema"]).read_text(encoding="utf-8") == "current_price:\n  type: string\n  source: market_data\n"
    assert results["fragments_dir"] == str(run_dir / "fragments")
    assert results["charts_dir"] == str(run_dir / "charts")



def test_cli_merge_writes_elements_when_no_issues(tmp_path, write_yaml, write_json):
    schema = write_yaml(tmp_path / "schema.yaml", {"ticker": {"type": "string", "source": "report"}})
    report_payload = write_json(tmp_path / "report.json", {"results": {"ticker": "2507 HK"}, "issues": []})
    market_payload = write_json(tmp_path / "market.json", {"results": {}, "issues": []})

    code, payload = _run_main(
        [
            "merge",
            "--schema", str(schema),
            "--run-dir", str(tmp_path),
            "--report-result", str(report_payload),
            "--market-result", str(market_payload),
        ]
    )

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["elements_yaml"] == str(tmp_path / "elements.yaml")
    assert (tmp_path / "elements.yaml").exists()



def test_cli_merge_writes_stop_files_when_issues_exist(tmp_path, write_yaml, write_json):
    schema = write_yaml(tmp_path / "schema.yaml", {"ticker": {"type": "string", "source": "report"}})
    report_payload = write_json(tmp_path / "report.json", {"results": {}, "issues": [{"field": "ticker", "problem": "缺失", "suggestion": "补齐"}]})
    market_payload = write_json(tmp_path / "market.json", {"results": {}, "issues": []})

    code, payload = _run_main(
        [
            "merge",
            "--schema", str(schema),
            "--run-dir", str(tmp_path),
            "--report-result", str(report_payload),
            "--market-result", str(market_payload),
        ]
    )

    assert code == 1
    assert payload["ok"] is False
    assert payload["results"] == {}
    assert {"field": "ticker", "problem": "缺失", "suggestion": "补齐"} in payload["issues"]
    assert (tmp_path / "report_extractor_result.json").exists()
    assert (tmp_path / "market_refresh_result.json").exists()
    assert (tmp_path / "issues.json").exists()
    assert not (tmp_path / "elements.yaml").exists()



def test_cli_merge_resolves_fragment_paths_relative_to_child_result(tmp_path, write_yaml, write_json, write_docx):
    schema = write_yaml(
        tmp_path / "schema.yaml",
        {
            "ticker": {"type": "string", "source": "report"},
            "body": {"type": "fragment", "source": "report"},
        },
    )
    write_docx(tmp_path / "fragments" / "body.docx")
    report_payload = write_json(
        tmp_path / "report_extractor_result.json",
        {"results": {"ticker": "3393.HK", "body": "fragments/body.docx"}, "issues": []},
    )
    market_payload = write_json(tmp_path / "market_refresh_result.json", {"results": {}, "issues": []})

    code, payload = _run_main(
        [
            "merge",
            "--schema", str(schema),
            "--run-dir", str(tmp_path),
            "--report-result", str(report_payload),
            "--market-result", str(market_payload),
        ]
    )

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["elements_yaml"] == str(tmp_path / "elements.yaml")



def test_report_generator_python_does_not_import_or_subprocess_other_skills():
    scripts = _SKILL_ROOT / "scripts"
    text = "\n".join(path.read_text(encoding="utf-8") for path in scripts.glob("*.py"))

    for forbidden in FORBIDDEN_IMPORTS:
        assert forbidden not in text



def test_cli_script_path_execution_can_import_scripts_package():
    result = subprocess.run(
        [sys.executable, "scripts/cli.py", "--help"],
        cwd=str(_SKILL_ROOT),
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "Prepare and finalize report_generator deterministic artifacts" in result.stdout



def test_skill_md_describes_agent_orchestration_and_boundaries():
    text = (_SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "name: report_generator" in text
    assert "create-run-dir" in text
    assert "process-files" in text
    assert "prepare-schema" in text
    assert "source: report" in text
    assert "source: market_data" in text
    assert "report_extractor" in text
    assert "market_refresh" in text
    assert "neolyst" in text
    assert "report_composer" in text
    assert "template_docx" in text
    assert "schema_yaml" in text
    assert "elements_yaml" in text
    assert "output_docx_path" in text
    assert "word2pdf" in text
    assert "artifacts-failure --failed-step artifacts-plan" in text
    assert "artifacts-failure --failed-step report_composer" in text
    assert "artifacts-failure --failed-step word2pdf" in text
    assert "artifacts-success --elements-yaml <elements_yaml> --final-docx <final_docx> --final-pdf <final_pdf>" in text
    assert "如果返回中有 issues，停止" in text
    assert "生成最终 Word" in text
    assert "生成最终 PDF" in text
    assert "Python 代码没有 import 或 subprocess 其他 skill" in text
    assert "draft.json" in text
    assert "submit_result.json" in text
    assert "analyst-resolve-by-email" in text
    assert "`ticker` 非空时" in text
    assert "### 8. 查询 coverage" in text
    assert "### 9. 按 coverage 取历史评级" in text
    assert "### 10. 调用 market_refresh" in text
    assert "仅公司类报告" not in text
    assert "upload-model-file" in text
    assert "report-submit" in text
    assert "contact_person" in text
    assert "sanitize" in text
    assert "--model-file" in text
    assert "--title" in text
    assert "coverage_id" in text



def test_skill_md_exec_examples_match_neolyst_contract():
    report_generator_text = (_SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    neolyst_skill = _SKILL_ROOT.parent / "neolyst" / "SKILL.md"
    direct_exec = _SKILL_ROOT.parent / "neolyst" / "references" / "direct-exec.md"

    neolyst_text = neolyst_skill.read_text(encoding="utf-8")
    direct_exec_text = direct_exec.read_text(encoding="utf-8")

    assert "exec 'result = client.table(\"report_type\")" in report_generator_text
    assert "result = result =" not in direct_exec_text
    assert "查所有" not in neolyst_text.splitlines()[2]
    assert "列出" not in neolyst_text.splitlines()[2]
    assert "下载文件" not in neolyst_text.splitlines()[2]
    assert "上传文件" not in neolyst_text.splitlines()[2]



def test_cli_artifacts_plan_with_title(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    code, payload = _run_main(["artifacts-plan", "--run-dir", str(run_dir), "--title", "Test: Report/Name"])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["title_source"] == "elements"
    assert "Test_ Report_Name.docx" in payload["results"]["final_docx"]
    assert "Test_ Report_Name.pdf" in payload["results"]["final_pdf"]



def test_cli_artifacts_plan_without_title_uses_defaults(tmp_path, write_docx, write_yaml):
    run_dir = tmp_path / "run"
    write_docx(run_dir / "template.docx")
    write_yaml(run_dir / "schema.yaml", {"company": {"type": "string", "source": "report"}})
    write_yaml(run_dir / "elements.yaml", {"company": "测试公司"})

    code, payload = _run_main(["artifacts-plan", "--run-dir", str(run_dir)])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["final_docx"].endswith("final.docx")
    assert payload["results"]["final_pdf"].endswith("final.pdf")



def test_cli_artifacts_failure_without_outputs(tmp_path):
    code, payload = _run_main([
        "artifacts-failure",
        "--failed-step", "report_composer",
        "--reason", "模板缺字段",
        "--suggestion", "检查 elements.yaml",
    ])

    assert code == 1
    assert payload["ok"] is False
    assert payload["results"] == {}
    assert payload["issues"][0]["field"] == "report_composer"



def test_cli_artifacts_success_returns_paths(tmp_path, write_yaml, write_docx):
    elements = write_yaml(tmp_path / "elements.yaml", {"title": "test"})
    final_docx = write_docx(tmp_path / "final.docx")
    final_pdf = tmp_path / "final.pdf"
    final_pdf.write_bytes(b"%PDF-1.4\n")

    code, payload = _run_main([
        "artifacts-success",
        "--elements-yaml", str(elements),
        "--final-docx", str(final_docx),
        "--final-pdf", str(final_pdf),
    ])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["elements_yaml"] == str(elements)
    assert payload["results"]["final_docx"] == str(final_docx)
    assert payload["results"]["final_pdf"] == str(final_pdf)
