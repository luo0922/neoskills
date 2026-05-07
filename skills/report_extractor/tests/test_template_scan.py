"""template_scan 单测：找占位符位置 + 守卫信息附加。"""
from __future__ import annotations

import pytest

from scripts.template_scan import find_placeholder, scan_all


class TestFindPlaceholder:
    def test_body_field(self, zh_template):
        ps = find_placeholder(zh_template, "body")
        assert len(ps) == 1
        p = ps[0]
        assert p.body_index is not None
        assert p.cell_path is None

    def test_cell_field_abstract(self, zh_template):
        ps = find_placeholder(zh_template, "abstract")
        # 模板的 abstract 占位符可能在多个合并单元格副本里——只要至少有一个就行
        assert len(ps) >= 1
        p = ps[0]
        assert p.body_index is None
        assert p.cell_path is not None
        # cell_path 第一段是 (top_table_seq, row, col)
        top_seq, row, col = tuple(p.cell_path[0])
        assert top_seq == 0  # cover table
        assert row == 8 and col == 1  # schema.prompt 描述的位置

    def test_neighbor_before_for_english_summary(self, zh_template):
        ps = find_placeholder(zh_template, "english_summary")
        assert len(ps) == 1
        p = ps[0]
        # english_summary 上一段非空段是 "Summary"
        assert p.neighbor_before == "Summary"

    def test_field_with_guard(self, zh_template):
        ps = find_placeholder(zh_template, "a1_en")
        # a1_en 至少一个位置
        assert len(ps) >= 1
        # 任意位置的守卫都应该是 a1_cn
        for p in ps:
            assert p.guarded_by == "a1_cn"
            assert "a1_cn" in p.co_guarded

    def test_missing_field(self, zh_template):
        ps = find_placeholder(zh_template, "field_that_does_not_exist_xyz")
        assert ps == []


class TestScanAll:
    def test_returns_all_fields(self, zh_template):
        out = scan_all(zh_template)
        # 必填字段必须都在
        for k in ("ticker", "company_cn", "title", "body", "abstract",
                  "english_summary", "a1_cn", "a1_email"):
            assert k in out, f"{k} missing"

    def test_each_required_has_at_least_one_placeholder(self, zh_template):
        out = scan_all(zh_template)
        for k in ("body", "abstract", "english_summary"):
            assert len(out[k]) >= 1


class TestCellPathFormat:
    def test_top_level_table_uses_seq_zero(self, zh_template):
        ps = find_placeholder(zh_template, "abstract")
        # cover table 是 body 的第 0 个顶层表 → top_seq = 0
        assert tuple(ps[0].cell_path[0])[0] == 0

    def test_nested_table_path_has_two_segments(self, zh_template):
        # a1_cn 在 cover table 的 author 嵌套表里——cell_path 应该有 2 段
        ps = find_placeholder(zh_template, "a1_cn")
        nested_paths = [p.cell_path for p in ps if len(p.cell_path) >= 2]
        assert len(nested_paths) >= 1, "a1_cn 至少有一个嵌套 cell_path"
