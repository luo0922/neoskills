"""slicer 单测：节切片 + cell 切片 + 错误路径 + 后处理。"""
from __future__ import annotations

import pytest
from docx import Document
from docx.oxml.ns import qn

from scripts.anchor import paragraph_text
from scripts.slicer import (
    AnchorAmbiguousError,
    AnchorNotFoundError,
    CellPathNotFoundError,
    EmptyFragmentError,
    SliceError,
    slice_fragment,
)


def _read_paragraphs(path) -> list[str]:
    doc = Document(str(path))
    out = []
    for p in doc.paragraphs:
        text = paragraph_text(p._p)
        if text:
            out.append(text)
    return out


def _has_mid_sectpr(path) -> bool:
    doc = Document(str(path))
    children = list(doc.element.body)
    if children and children[-1].tag == qn("w:sectPr"):
        children = children[:-1]
    for c in children:
        if c.tag != qn("w:p"):
            continue
        pPr = c.find(qn("w:pPr"))
        if pPr is not None and pPr.find(qn("w:sectPr")) is not None:
            return True
    return False


# ── 节容器切片 ───────────────────────────────────────────────────────────


class TestSectionSlice:
    def test_zh_body_slice_works(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "body.docx"
        result = slice_fragment(
            zh_1_weisheng, out,
            outer_before="[Table_Main]",
            outer_after="APPENDIX 1",
        )
        assert result.out_path == str(out)
        # 第一段应该是正文起头，不是封面表
        paras = _read_paragraphs(out)
        assert len(paras) > 100
        assert paras[0] == "1 威胜控股：能源计量与能效管理专家"

    def test_no_mid_sectpr_after_slice(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "body.docx"
        slice_fragment(
            zh_1_weisheng, out,
            outer_before="[Table_Main]",
            outer_after="APPENDIX 1",
        )
        # 后处理必须把所有中间 sectPr 段清掉（v2 设计：剥离 sectPr 子元素）
        assert not _has_mid_sectpr(out)

    def test_trailing_sectpr_present(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "body.docx"
        slice_fragment(
            zh_1_weisheng, out,
            outer_before="[Table_Main]",
            outer_after="APPENDIX 1",
        )
        doc = Document(str(out))
        children = list(doc.element.body)
        # body 末尾必须是游离 sectPr（docx 合法性）
        assert children[-1].tag == qn("w:sectPr")

    def test_inner_before_strips_anchors(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "eng.docx"
        slice_fragment(
            zh_1_weisheng, out,
            outer_before="国家电网及南方电网集采招标量价不及预期；海外市场业务增长速度慢于预期；海外生产成本上升",
            outer_after="Landscape",
            inner_before=["APPENDIX 1", "Summary"],
        )
        paras = _read_paragraphs(out)
        # APPENDIX 1 / Summary 应该被剥离
        assert "APPENDIX 1" not in paras
        assert "Summary" not in paras
        # 第一段应该是英文标题
        assert paras[0].startswith("Initial Coverage")

    def test_strips_leading_trailing_empty_paragraphs(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "body.docx"
        slice_fragment(
            zh_1_weisheng, out,
            outer_before="[Table_Main]",
            outer_after="APPENDIX 1",
        )
        doc = Document(str(out))
        children = list(doc.element.body)
        # 头尾段（除游离 sectPr）必须不是空段
        body_no_trailing = children[:-1] if children[-1].tag == qn("w:sectPr") else children
        if body_no_trailing:
            first = body_no_trailing[0]
            last = body_no_trailing[-1]
            if first.tag == qn("w:p"):
                assert paragraph_text(first) != ""
            if last.tag == qn("w:p"):
                assert paragraph_text(last) != ""


# ── cell 容器切片 ────────────────────────────────────────────────────────


class TestCellSlice:
    def test_abstract_slice_keeps_paragraphs(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "abs.docx"
        slice_fragment(
            zh_1_weisheng, out,
            cell_path=[(0, 8, 1)],
            inner_before=["(Please see APPENDIX 1 for English summary)"],
        )
        paras = _read_paragraphs(out)
        # inner_before 锚点段应被剥离
        assert "(Please see APPENDIX 1 for English summary)" not in paras
        # 应该有摘要内容
        assert len(paras) > 3
        assert "威胜控股" in paras[0]

    def test_cell_path_out_of_range(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "x.docx"
        with pytest.raises(CellPathNotFoundError) as exc:
            slice_fragment(zh_1_weisheng, out, cell_path=[(99, 0, 0)])
        assert exc.value.phase == "cell_path"


# ── 错误路径 ────────────────────────────────────────────────────────────


class TestErrors:
    def test_outer_before_not_found(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "x.docx"
        with pytest.raises(AnchorNotFoundError) as exc:
            slice_fragment(zh_1_weisheng, out,
                           outer_before="this anchor does not exist xyz")
        assert exc.value.phase == "outer_before"
        assert exc.value.match_count == 0

    def test_outer_after_not_found(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "x.docx"
        with pytest.raises(AnchorNotFoundError) as exc:
            slice_fragment(zh_1_weisheng, out,
                           outer_before="[Table_Main]",
                           outer_after="ZZZ_NOT_THERE")
        assert exc.value.phase == "outer_after"

    def test_inner_before_mismatch(self, zh_1_weisheng, tmp_path):
        out = tmp_path / "x.docx"
        with pytest.raises(AnchorNotFoundError) as exc:
            slice_fragment(zh_1_weisheng, out,
                           outer_before="[Table_Main]",
                           outer_after="APPENDIX 1",
                           inner_before=["WRONG TEXT"])
        assert exc.value.phase == "inner_before"

    def test_report_file_not_exist(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            slice_fragment("/nonexistent/x.docx", tmp_path / "out.docx",
                           outer_before="x")

    def test_window_empty_when_outer_swapped(self, zh_1_weisheng, tmp_path):
        """outer_before 在 outer_after 之后 → 窗口为空"""
        out = tmp_path / "x.docx"
        with pytest.raises(SliceError) as exc:
            slice_fragment(
                zh_1_weisheng, out,
                outer_before="APPENDIX 1",
                outer_after="[Table_Main]",
            )
        assert exc.value.phase == "window_empty"


# ── 跨样本回归 ──────────────────────────────────────────────────────────


class TestRegression:
    def test_zh_2_cirrus_body(self, zh_2_cirrus, tmp_path):
        """西锐报告：cover table 留着模板原始占位符，没有 APPENDIX。"""
        # 真实 rep_text，先用 inspect 查再喂 slicer——模拟 LLM 工作流
        from scripts.docx_inspect import inspect_docx
        info = inspect_docx(zh_2_cirrus, max_chars=80)
        cover_rep = info["tables"][0]["rep_text"]

        out = tmp_path / "body.docx"
        result = slice_fragment(
            zh_2_cirrus, out,
            outer_before=cover_rep,
            # 西锐没有 APPENDIX 1 段，切到 body 末尾
        )
        assert result.out_path == str(out)
        paras = _read_paragraphs(out)
        assert len(paras) > 50
        assert paras[0].startswith("1 西锐飞机")

    def test_en_2_bloom_body(self, en_2_bloom, tmp_path):
        """Bloom 英文报告：disclaimer 表的代表性文本是 [Table_APPENDIX]。"""
        out = tmp_path / "body.docx"
        result = slice_fragment(
            en_2_bloom, out,
            outer_before="[Table_Main]",
            outer_after="[Table_APPENDIX]",
        )
        assert result.out_path == str(out)
        paras = _read_paragraphs(out)
        assert len(paras) >= 30
