"""
test_upload_files.py — upload_report_files / upload_model_file 集成测试。
"""
import re
import time
from pathlib import Path

from .conftest import _base_report_payload


def test_storage_filename_strips_non_ascii_and_preserves_extension():
    from scripts.upload_files import _storage_filename

    result = _storage_filename(r"C:\tmp\2025年年报点评：全年收入强劲增长 Strong Revenue Growth.docx")

    assert result.endswith(".docx")
    assert all(ord(ch) < 128 for ch in result)
    assert "Strong_Revenue_Growth" in result


def test_join_prefix_uses_sanitized_storage_filename():
    from scripts.upload_files import _join_prefix

    result = _join_prefix("reports/abc/report/20260429_220000/", r"C:\tmp\西锐模型20260325更新.xlsx")

    assert result == "reports/abc/report/20260429_220000/20260325.xlsx"


def _make_three_files(directory: Path, prefix: str = "report") -> tuple[str, str, str]:
    """创建 docx、pdf、xlsx 三个测试文件。"""
    directory.mkdir(parents=True, exist_ok=True)
    word = directory / f"{prefix}.docx"
    pdf = directory / f"{prefix}.pdf"
    model = directory / f"{prefix}.xlsx"
    word.write_bytes(b"fake docx")
    pdf.write_bytes(b"fake pdf")
    model.write_bytes(b"fake xlsx")
    return str(word), str(pdf), str(model)


def _create_report(client, analyst_email):
    from scripts.report import save_report

    return save_report(client, _base_report_payload(
        analyst_email,
        title="Upload Files Test",
        ticker="UPLD001",
        investment_thesis="upload test thesis",
    ))["report_id"]


def _strip_bucket(storage_path: str) -> str:
    return storage_path.split("/", 1)[1]


def test_upload_report_files_updates_report_and_storage(neolyst_client, test_analyst_email, tmp_path):
    from scripts import upload_files

    report_id = _create_report(neolyst_client, test_analyst_email)
    word, pdf, _ = _make_three_files(tmp_path / "docs")
    try:
        result = upload_files.upload_report_files(neolyst_client, report_id, word, pdf)
        assert re.match(rf"^reports/{report_id}/report/\d{{8}}_\d{{6}}/report\.docx$", result["word_path"])
        assert re.match(rf"^reports/{report_id}/report/\d{{8}}_\d{{6}}/report\.pdf$", result["pdf_path"])
        assert result["word_path"].rsplit("/", 1)[0] == result["pdf_path"].rsplit("/", 1)[0]

        row = (
            neolyst_client.table("report")
            .select("word_path, pdf_path")
            .eq("id", report_id)
            .execute()
            .data[0]
        )
        assert row["word_path"] == result["word_path"]
        assert row["pdf_path"] == result["pdf_path"]

        prefix = _strip_bucket(result["word_path"]).rsplit("/", 1)[0]
        names = [item["name"] for item in neolyst_client.storage.from_("reports").list(prefix)]
        assert "report.docx" in names
        assert "report.pdf" in names
    finally:
        neolyst_client.table("report").delete().eq("id", report_id).execute()


def test_upload_model_file_updates_only_model_path(neolyst_client, test_analyst_email, tmp_path):
    from scripts import upload_files

    report_id = _create_report(neolyst_client, test_analyst_email)
    word, pdf, model = _make_three_files(tmp_path / "model")
    try:
        docs = upload_files.upload_report_files(neolyst_client, report_id, word, pdf)
        uploaded_model = upload_files.upload_model_file(neolyst_client, report_id, model)

        row = (
            neolyst_client.table("report")
            .select("word_path, pdf_path, model_path")
            .eq("id", report_id)
            .execute()
            .data[0]
        )
        assert row["word_path"] == docs["word_path"]
        assert row["pdf_path"] == docs["pdf_path"]
        assert row["model_path"] == uploaded_model["model_path"]
        assert re.match(rf"^reports/{report_id}/model/\d{{8}}_\d{{6}}/report\.xlsx$", uploaded_model["model_path"])
    finally:
        neolyst_client.table("report").delete().eq("id", report_id).execute()


def test_reupload_keeps_old_storage_objects(neolyst_client, test_analyst_email, tmp_path):
    from scripts import upload_files

    report_id = _create_report(neolyst_client, test_analyst_email)
    first_word, first_pdf, _ = _make_three_files(tmp_path / "first", "first_report")
    second_word, second_pdf, _ = _make_three_files(tmp_path / "second", "second_report")
    try:
        first = upload_files.upload_report_files(neolyst_client, report_id, first_word, first_pdf)
        time.sleep(1.1)
        second = upload_files.upload_report_files(neolyst_client, report_id, second_word, second_pdf)

        assert first["word_path"] != second["word_path"]
        assert first["pdf_path"] != second["pdf_path"]

        first_prefix = _strip_bucket(first["word_path"]).rsplit("/", 1)[0]
        second_prefix = _strip_bucket(second["word_path"]).rsplit("/", 1)[0]
        first_names = [item["name"] for item in neolyst_client.storage.from_("reports").list(first_prefix)]
        second_names = [item["name"] for item in neolyst_client.storage.from_("reports").list(second_prefix)]
        assert "first_report.docx" in first_names
        assert "second_report.docx" in second_names
    finally:
        neolyst_client.table("report").delete().eq("id", report_id).execute()
