"""jinja_meta 单测：字段名提取 + 守卫推导 + 跨 run 修复。"""
from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from scripts.jinja_meta import GuardInfo, extract_fields_with_guards


def _make_template(tmp_path: Path, paragraphs: list[str]) -> Path:
    """生成只含给定段落的最小模板。"""
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    p = tmp_path / "tpl.docx"
    doc.save(str(p))
    return p


class TestSimpleFields:
    def test_single_field(self, tmp_path):
        path = _make_template(tmp_path, ["{{ name }}"])
        info = extract_fields_with_guards(path)
        assert "name" in info
        assert info["name"].guarded_by is None
        assert info["name"].co_guarded == []

    def test_multiple_unguarded_fields(self, tmp_path):
        path = _make_template(tmp_path, ["{{ a }} {{ b }}", "{{ c }}"])
        info = extract_fields_with_guards(path)
        assert {"a", "b", "c"} <= set(info)
        for k in ("a", "b", "c"):
            assert info[k].guarded_by is None


class TestGuards:
    def test_simple_if_guard(self, tmp_path):
        path = _make_template(tmp_path,
                              ["{%if a_cn%}{{a_cn}} {{a_en}}{%endif%}"])
        info = extract_fields_with_guards(path)
        assert info["a_en"].guarded_by == "a_cn"
        assert "a_cn" in info["a_en"].co_guarded
        assert "a_en" in info["a_en"].co_guarded

    def test_field_outside_if_not_in_co_guarded(self, tmp_path):
        path = _make_template(tmp_path,
                              ["{{ x }}", "{%if a%}{{ a }} {{ b }}{%endif%}"])
        info = extract_fields_with_guards(path)
        assert info["x"].guarded_by is None
        # x 不在 a/b 的 co_guarded 里
        assert "x" not in info["a"].co_guarded
        assert "x" not in info["b"].co_guarded

    def test_two_separate_ifs_share_field(self, tmp_path):
        """同一个字段在多个 {%if X%} 里出现——co_guarded 应合并所有同伴"""
        path = _make_template(tmp_path, [
            "{%if a%}{{ a }} {{ b }}{%endif%}",
            "{%if a%}{{ a }} {{ c }}{%endif%}",
        ])
        info = extract_fields_with_guards(path)
        # a 应同时和 b、c 共守卫
        assert "b" in info["a"].co_guarded
        assert "c" in info["a"].co_guarded

    def test_nested_if_uses_innermost_guard(self, tmp_path):
        path = _make_template(tmp_path,
                              ["{%if x%}{%if y%}{{ z }}{%endif%}{%endif%}"])
        info = extract_fields_with_guards(path)
        # z 的最近层 if 是 y
        assert info["z"].guarded_by == "y"

    def test_real_zh_template_analyst_guards(self, zh_template):
        info = extract_fields_with_guards(zh_template)
        # a1_en/a1_sfc/a1_email 都被 a1_cn 守卫
        assert info["a1_en"].guarded_by == "a1_cn"
        assert info["a1_sfc"].guarded_by == "a1_cn"
        assert info["a1_email"].guarded_by == "a1_cn"
        # 它们在同一个槽位组里
        for f in ("a1_en", "a1_sfc"):
            assert f in info["a1_cn"].co_guarded

    def test_real_zh_template_field_count(self, zh_template):
        info = extract_fields_with_guards(zh_template)
        # zh schema 有 51 字段（含 source: market_data 和 image），模板里都有占位符
        # 至少必填的那批都得在
        for required in ("ticker", "company_cn", "title", "rating",
                         "a1_cn", "a1_email", "body", "abstract"):
            assert required in info, f"{required} 应在模板字段集里"


class TestCrossRunSplit:
    def test_cross_run_split_handled_by_patch_xml(self, tmp_path):
        # 手工伪造 Word 把 {{ x }} 拆到多个 run 的情形
        doc = Document()
        para = doc.add_paragraph()
        para.add_run("{{")
        para.add_run(" name ")
        para.add_run("}}")
        path = tmp_path / "tpl.docx"
        doc.save(str(path))

        info = extract_fields_with_guards(path)
        # docxtpl.patch_xml 应该把跨 run 拆分修复，name 字段被识别
        assert "name" in info
