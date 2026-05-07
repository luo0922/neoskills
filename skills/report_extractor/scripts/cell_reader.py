"""
按 cell_path 取 cell 的纯文本，给 string 字段的 L1 提取用。

输出按段分行返回。上层工作流的 LLM 拿到段列表后按 schema.prompt 拆字段。
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from scripts.anchor import paragraph_text
from scripts.slicer import _find_cell_tc

W_P = qn("w:p")


def read_cell(
    docx_path: str | Path,
    cell_path: list[tuple[int, int, int]],
) -> dict:
    """读 cell 内容，返回段列表 + 拼接字符串。

    返回：
        {
          "paragraphs": ["第一段", "第二段", ...],   # 已归一化、空段过滤后
          "joined": "第一段\\n第二段\\n...",
        }
    """
    dpath = Path(docx_path)
    if not dpath.exists():
        raise FileNotFoundError(f"docx 文件不存在：{dpath}")

    doc = Document(str(dpath))
    body_children = list(doc.element.body)
    tc = _find_cell_tc(body_children, [tuple(t) for t in cell_path])

    paragraphs = []
    for p in tc.findall(W_P):
        text = paragraph_text(p)
        if text:
            paragraphs.append(text)

    return {
        "paragraphs": paragraphs,
        "joined": "\n".join(paragraphs),
    }
