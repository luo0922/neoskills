"""anchor 模块单测：归一化 + body 元素代表性文本 + 锚点查找。"""
from __future__ import annotations

import pytest
from docx import Document
from docx.oxml.ns import qn

from scripts.anchor import (
    body_elem_rep_text,
    find_anchor_indices,
    normalize,
    paragraph_text,
    table_rep_text,
)


# ── normalize ────────────────────────────────────────────────────────────


class TestNormalize:
    def test_strips_outer_whitespace(self):
        assert normalize("  hello  ") == "hello"

    def test_replaces_nbsp(self):
        assert normalize("a\xa0b") == "a b"

    def test_collapses_consecutive_spaces(self):
        assert normalize("a   b") == "a b"

    def test_collapses_tabs_newlines(self):
        assert normalize("a\tb\nc") == "a b c"

    def test_empty(self):
        assert normalize("") == ""

    def test_only_whitespace(self):
        assert normalize("\xa0 \t\n") == ""

    def test_already_normalized(self):
        assert normalize("hello world") == "hello world"


# ── paragraph_text / body_elem_rep_text ──────────────────────────────────


class TestParagraphText:
    def test_simple_paragraph(self, tmp_path):
        doc = Document()
        doc.add_paragraph("hello")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        p = list(d.element.body)[0]
        assert paragraph_text(p) == "hello"

    def test_multi_run_paragraph(self, tmp_path):
        # 模拟 Word 把 {{ x }} 拆到多个 run
        doc = Document()
        para = doc.add_paragraph()
        para.add_run("hello ")
        para.add_run("world")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        p = list(d.element.body)[0]
        assert paragraph_text(p) == "hello world"


class TestBodyElemRepText:
    def test_paragraph(self, tmp_path):
        doc = Document()
        doc.add_paragraph("para text")
        path = tmp_path / "x.docx"
        doc.save(str(path))
        d = Document(str(path))
        assert body_elem_rep_text(list(d.element.body)[0]) == "para text"

    def test_table_rep_is_first_cell_first_para(self, tmp_path):
        doc = Document()
        t = doc.add_table(rows=2, cols=2)
        t.cell(0, 0).text = "[Table_X]"
        t.cell(0, 1).text = "other"
        t.cell(1, 0).text = "row2"
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        tbl = next(c for c in d.element.body if c.tag == qn("w:tbl"))
        assert table_rep_text(tbl) == "[Table_X]"
        assert body_elem_rep_text(tbl) == "[Table_X]"


# ── find_anchor_indices ──────────────────────────────────────────────────


class TestFindAnchorIndices:
    def test_finds_unique_match(self, tmp_path):
        doc = Document()
        doc.add_paragraph("alpha")
        doc.add_paragraph("beta")
        doc.add_paragraph("gamma")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        children = list(d.element.body)
        assert find_anchor_indices(children, "beta") == [1]

    def test_substring_does_not_match(self, tmp_path):
        """精确匹配——'alp' 不是 'alpha'"""
        doc = Document()
        doc.add_paragraph("alpha")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        children = list(d.element.body)
        assert find_anchor_indices(children, "alp") == []

    def test_ambiguous_returns_multiple(self, tmp_path):
        doc = Document()
        doc.add_paragraph("dup")
        doc.add_paragraph("other")
        doc.add_paragraph("dup")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        children = list(d.element.body)
        assert find_anchor_indices(children, "dup") == [0, 2]

    def test_not_found_returns_empty(self, tmp_path):
        doc = Document()
        doc.add_paragraph("alpha")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        children = list(d.element.body)
        assert find_anchor_indices(children, "missing") == []

    def test_empty_anchor_returns_empty(self, tmp_path):
        doc = Document()
        doc.add_paragraph("alpha")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        children = list(d.element.body)
        assert find_anchor_indices(children, "") == []
        assert find_anchor_indices(children, "  \xa0  ") == []

    def test_anchor_with_nbsp_matches_normalized(self, tmp_path):
        doc = Document()
        doc.add_paragraph("hello world")
        path = tmp_path / "x.docx"
        doc.save(str(path))

        d = Document(str(path))
        children = list(d.element.body)
        # NBSP 在 anchor 里也能匹配
        assert find_anchor_indices(children, "hello\xa0world") == [0]

    def test_table_matches_by_first_cell_first_para(self, zh_template):
        """zh template 的第 0 个顶层 tbl 第一个 cell 第一段是 '0；【】跑不过【M[Table_Main]'"""
        d = Document(str(zh_template))
        children = list(d.element.body)
        # 模板的标识不一定 stable——但样本报告的标识更稳定。这里只验证 table 能参与
        # 找到第 0 个 tbl 的代表性文本
        from scripts.anchor import body_elem_rep_text
        tbl_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:tbl"))
        rep = body_elem_rep_text(children[tbl_idx])
        assert rep != ""
        # 用代表性文本作锚点能找回这个 tbl
        assert tbl_idx in find_anchor_indices(children, rep)
