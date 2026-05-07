"""validate_result 单测：必填字段 + fragment 文件 + 守卫一致性。"""
from __future__ import annotations

from pathlib import Path

import pytest

from scripts.validate_result import validate_result


def _all_required(zh_template, zh_schema, fragment_path):
    """构造一个全字段都齐全的 result.json，作为 baseline。"""
    import yaml
    schema = yaml.safe_load(Path(zh_schema).read_text(encoding="utf-8"))
    results = {}
    for name, spec in schema.items():
        if not isinstance(spec, dict):
            continue
        ftype = spec.get("type", "string")
        if ftype == "fragment":
            results[name] = str(fragment_path)
        else:
            results[name] = "stub"
    return {"results": results, "issues": []}


class TestRequiredFields:
    def test_all_required_present_no_issues(self, zh_template, zh_schema, zh_1_weisheng, tmp_path):
        # 用真 docx 当 fragment 路径占位符，文件存在即可
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert all("缺失" not in i.problem for i in issues), [i.problem for i in issues]

    def test_missing_required_field_reported(self, zh_template, zh_schema, zh_1_weisheng):
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        # 移除 ticker（required）
        result_dict["results"].pop("ticker", None)
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert any(i.field == "ticker" for i in issues)

    def test_optional_field_missing_not_reported(self, zh_template, zh_schema, zh_1_weisheng):
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        # 移除 a4_cn（schema 里 required: false）
        result_dict["results"].pop("a4_cn", None)
        # 同时移除 a4_en/a4_email/a4_sfc（保持守卫一致缺失）
        for f in ("a4_en", "a4_email", "a4_sfc"):
            result_dict["results"].pop(f, None)
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert not any(i.field == "a4_cn" for i in issues)


class TestFragmentValidation:
    def test_fragment_path_must_exist(self, zh_template, zh_schema, zh_1_weisheng):
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        result_dict["results"]["body"] = "/nonexistent/file.docx"
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert any(i.field == "body" and "不是有效文件路径" in i.problem for i in issues)

    def test_existing_fragment_passes(self, zh_template, zh_schema, zh_1_weisheng):
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        result_dict["results"]["body"] = str(zh_1_weisheng)
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert not any(i.field == "body" and "不是有效文件路径" in i.problem for i in issues)


class TestGuardConsistency:
    def test_slot_incomplete_reported(self, zh_template, zh_schema, zh_1_weisheng):
        """同槽位部分有值、部分没值 → slot_incomplete"""
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        # a1_cn 有值，a1_en 没值（同守卫块）
        result_dict["results"]["a1_cn"] = "张三"
        result_dict["results"].pop("a1_en", None)
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert any(i.field == "a1_en" and "slot_incomplete" in i.problem for i in issues)

    def test_consistent_absence_no_issue(self, zh_template, zh_schema, zh_1_weisheng):
        """整个 a4_* 槽位都缺 → 不报"""
        result_dict = _all_required(zh_template, zh_schema, zh_1_weisheng)
        for f in ("a4_cn", "a4_en", "a4_email", "a4_sfc"):
            result_dict["results"].pop(f, None)
        issues = validate_result(result_dict, zh_schema, zh_template)
        assert not any(i.field in ("a4_cn", "a4_en") and "slot_incomplete" in i.problem
                       for i in issues)
