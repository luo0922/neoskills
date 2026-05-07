"""report_maker 与 neolyst 集成的命名和工作流测试。"""

import importlib
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def test_scripts_exports_report_semantic_helpers():
    """scripts 包应导出 report 语义的 helper 名称。"""
    scripts = importlib.import_module("skills.report_maker.scripts")

    assert hasattr(scripts, "save_report")
    assert hasattr(scripts, "validate_report")
    assert hasattr(scripts, "submit_report")
    assert hasattr(scripts, "upload_report_files")

    assert not hasattr(scripts, "save_draft")
    assert not hasattr(scripts, "validate_draft")
    assert not hasattr(scripts, "submit_draft")
    assert not hasattr(scripts, "upload_draft_files")


def test_submit_report_workflow_uploads_before_validate_and_submit(monkeypatch):
    """提交工作流必须先上传文件，再校验，再提交。"""
    workflow = importlib.import_module("skills.report_maker.scripts.workflow")

    calls = []

    def fake_upload_report_files(report_id, report_file, pdf_file, client=None):
        calls.append(("upload_report_files", report_id, report_file, pdf_file, client))
        return {"report_id": report_id, "word_path": "word.docx", "pdf_path": "report.pdf"}

    def fake_validate_report(report_id, client=None):
        calls.append(("validate_report", report_id, client))

    def fake_submit_report(report_id, client=None):
        calls.append(("submit_report", report_id, client))
        return {"report_id": report_id, "status": "submitted"}

    monkeypatch.setattr(workflow, "upload_report_files", fake_upload_report_files)
    monkeypatch.setattr(workflow, "validate_report", fake_validate_report)
    monkeypatch.setattr(workflow, "submit_report", fake_submit_report)

    result = workflow.submit_report_workflow(
        report_id="report-123",
        report_file="report.docx",
        pdf_file="report.pdf",
        contact_person="alice@example.com",
        analysts=[{"analyst_email": "alice@example.com", "author_order": 1}],
        client="client-1",
    )

    assert result == {"report_id": "report-123", "status": "submitted"}
    assert [call[0] for call in calls] == [
        "upload_report_files",
        "validate_report",
        "submit_report",
    ]
