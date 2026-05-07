"""cell_reader 单测：读 cell 文本。"""
from __future__ import annotations

import pytest

from scripts.cell_reader import read_cell
from scripts.slicer import CellPathNotFoundError


class TestReadCell:
    def test_reads_abstract_cell(self, zh_1_weisheng):
        # 摘要 cell = (0, 8, 1)
        out = read_cell(zh_1_weisheng, [(0, 8, 1)])
        assert "paragraphs" in out
        assert "joined" in out
        assert len(out["paragraphs"]) >= 3
        assert "威胜控股" in out["joined"]

    def test_paragraphs_are_normalized(self, zh_1_weisheng):
        out = read_cell(zh_1_weisheng, [(0, 8, 1)])
        # 段不应含 NBSP 或多余空白
        for p in out["paragraphs"]:
            assert "\xa0" not in p
            assert "  " not in p  # 没有连续空格

    def test_joined_uses_newlines(self, zh_1_weisheng):
        out = read_cell(zh_1_weisheng, [(0, 8, 1)])
        if len(out["paragraphs"]) >= 2:
            assert "\n" in out["joined"]
            assert out["joined"] == "\n".join(out["paragraphs"])

    def test_invalid_cell_path_raises(self, zh_1_weisheng):
        with pytest.raises(CellPathNotFoundError):
            read_cell(zh_1_weisheng, [(99, 0, 0)])

    def test_file_not_exist_raises(self):
        with pytest.raises(FileNotFoundError):
            read_cell("/nonexistent/x.docx", [(0, 0, 0)])

    def test_cell_path_accepts_list_of_lists(self, zh_1_weisheng):
        """JSON 反序列化得到 list of list，不是 list of tuple——也要支持"""
        out = read_cell(zh_1_weisheng, [[0, 8, 1]])
        assert "威胜控股" in out["joined"]
