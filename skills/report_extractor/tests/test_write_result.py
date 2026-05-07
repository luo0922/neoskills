"""write_result 单测：写读 result.json 往返。"""
from __future__ import annotations

import json

from scripts.contract import ExtractionResult, Issue
from scripts.write_result import read_result, write_result


def test_write_then_read_roundtrip(tmp_path):
    res = ExtractionResult(
        results={"ticker": "BSQ313", "body": "/path/to/body.docx"},
        issues=[Issue(field="abstract", problem="not found", suggestion="check cell")],
    )
    out = tmp_path / "result.json"
    write_result(res, out)

    loaded = read_result(out)
    assert loaded.results == res.results
    assert len(loaded.issues) == 1
    assert loaded.issues[0].field == "abstract"


def test_write_creates_parent_dirs(tmp_path):
    res = ExtractionResult(results={"a": 1})
    nested = tmp_path / "a" / "b" / "c" / "result.json"
    write_result(res, nested)
    assert nested.exists()


def test_writes_utf8_chinese(tmp_path):
    res = ExtractionResult(results={"company_cn": "威胜控股"})
    out = tmp_path / "result.json"
    write_result(res, out)
    raw = out.read_text(encoding="utf-8")
    # ensure_ascii=False 应保留汉字
    assert "威胜控股" in raw


def test_issue_without_field(tmp_path):
    res = ExtractionResult(
        issues=[Issue(problem="general", suggestion="retry")],
    )
    out = tmp_path / "result.json"
    write_result(res, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["issues"][0] == {"problem": "general", "suggestion": "retry"}
    # 没有 field 键
    assert "field" not in data["issues"][0]


def test_empty_extraction_result(tmp_path):
    res = ExtractionResult()
    out = tmp_path / "result.json"
    write_result(res, out)
    loaded = read_result(out)
    assert loaded.results == {}
    assert loaded.issues == []
