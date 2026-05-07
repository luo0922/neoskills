from __future__ import annotations

from scripts.results import merge_child_payloads, validate_required_results


def test_merge_child_payloads_accepts_valid_results(tmp_path, write_docx, write_png):
    fragment = write_docx(tmp_path / "body.docx")
    image = write_png(tmp_path / "chart.png")
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "body": {"type": "fragment", "source": "report"},
        "relative_chart": {"type": "image", "source": "market_data"},
    }

    payload = merge_child_payloads(
        schema,
        {"results": {"ticker": "2507 HK", "body": str(fragment)}, "issues": []},
        {"results": {"relative_chart": str(image)}, "issues": []},
    )

    assert payload == {
        "results": {"ticker": "2507 HK", "body": str(fragment), "relative_chart": str(image)},
        "issues": [],
    }


def test_merge_child_payloads_stops_on_child_issue():
    schema = {"ticker": {"type": "string", "source": "report"}}

    payload = merge_child_payloads(
        schema,
        {"results": {}, "issues": [{"field": "ticker", "problem": "无法定位", "suggestion": "请检查草稿"}]},
        {"results": {}, "issues": []},
    )

    assert payload == {
        "results": {},
        "issues": [{"field": "ticker", "problem": "无法定位", "suggestion": "请检查草稿"}],
    }


def test_merge_child_payloads_rejects_unknown_result_key():
    schema = {"ticker": {"type": "string", "source": "report"}}

    payload = merge_child_payloads(schema, {"results": {"extra": "x"}, "issues": []})

    assert payload["results"] == {}
    assert payload["issues"] == [
        {"field": "extra", "problem": "result key 不在完整 schema 中", "suggestion": "请修正子 skill 输出，只返回 schema 中声明的字段"}
    ]


def test_merge_child_payloads_rejects_conflicting_duplicate_values():
    schema = {"ticker": {"type": "string", "source": "report"}}

    payload = merge_child_payloads(
        schema,
        {"results": {"ticker": "2507 HK"}, "issues": []},
        {"results": {"ticker": "2507.HK"}, "issues": []},
    )

    assert payload["results"] == {"ticker": "2507 HK"}
    assert payload["issues"] == [
        {"field": "ticker", "problem": "result key 被重复写入不同值", "suggestion": "请检查子 skill 分组，确保同一字段只由一个 source 负责"}
    ]


def test_merge_child_payloads_rejects_missing_fragment_or_image_path(tmp_path):
    schema = {
        "body": {"type": "fragment", "source": "report"},
        "relative_chart": {"type": "image", "source": "market_data"},
    }

    payload = merge_child_payloads(
        schema,
        {"results": {"body": str(tmp_path / "missing.docx")}, "issues": []},
        {"results": {"relative_chart": str(tmp_path / "missing.png")}, "issues": []},
    )

    assert payload["results"] == {}
    assert payload["issues"] == [
        {"field": "body", "problem": "fragment 路径不存在", "suggestion": "请确认子 skill 已生成该片段文件"},
        {"field": "relative_chart", "problem": "image 路径不存在", "suggestion": "请确认子 skill 已生成该图片文件"},
    ]


def test_validate_required_results_adds_issue_for_missing_required_field():
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "company_en": {"type": "string", "source": "report", "required": False},
    }

    payload = validate_required_results(schema, {"company_en": "Cirrus"})

    assert payload == {
        "results": {"company_en": "Cirrus"},
        "issues": [{"field": "ticker", "problem": "required 字段缺少稳定值", "suggestion": "请补齐该字段后再生成正式 elements.yaml"}],
    }
