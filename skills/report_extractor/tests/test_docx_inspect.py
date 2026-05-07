"""docx_inspect 单测：确保给 LLM 的 dump 足够详细。"""
from __future__ import annotations

from scripts.docx_inspect import inspect_docx


def test_inspect_returns_body_and_tables(zh_1_weisheng):
    info = inspect_docx(zh_1_weisheng, max_chars=80)
    assert "body" in info
    assert "tables" in info
    assert len(info["body"]) > 100
    assert len(info["tables"]) > 0


def test_body_records_have_kind_and_index(zh_1_weisheng):
    info = inspect_docx(zh_1_weisheng, max_chars=50)
    for rec in info["body"]:
        assert "kind" in rec
        assert "body_index" in rec


def test_paragraph_with_text_includes_text(zh_1_weisheng):
    info = inspect_docx(zh_1_weisheng, max_chars=80)
    has_text_para = any(
        rec["kind"] == "p" and rec.get("text") for rec in info["body"]
    )
    assert has_text_para


def test_text_truncation_marker(zh_1_weisheng):
    info = inspect_docx(zh_1_weisheng, max_chars=20)
    assert any(rec.get("text_truncated") for rec in info["body"])


def test_tables_have_rows_and_rep_text(zh_1_weisheng):
    info = inspect_docx(zh_1_weisheng, max_chars=80)
    for t in info["tables"]:
        assert "table_seq" in t
        assert "rep_text" in t
        assert "rows" in t


def test_sectpr_paragraphs_marked(zh_1_weisheng):
    info = inspect_docx(zh_1_weisheng, max_chars=50)
    has_sectpr = any(rec.get("has_sectpr") for rec in info["body"])
    assert has_sectpr  # 真实样本里至少有一个 sectPr 段


def test_file_not_exist_raises():
    import pytest
    with pytest.raises(FileNotFoundError):
        inspect_docx("/nonexistent.docx")
