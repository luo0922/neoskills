from __future__ import annotations

import json

import yaml

from scripts.elements import finalize_elements, write_stop_files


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
