"""
把 docx body 结构 dump 成 JSON，主要给 L3 的 LLM 看。

输出按 body 元素顺序，每个元素：
- 类型（paragraph / table / sectPr / sdt / 其他）
- body_index：在 body children 里的 raw 索引（含所有元素，不过滤）
- text 或 rep_text 的预览
- 对表，展开 cells 的文本（用于 inspect cover table 等）
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from scripts.anchor import (
    body_elem_rep_text,
    paragraph_text,
)

W_P = qn("w:p")
W_TBL = qn("w:tbl")
W_TR = qn("w:tr")
W_TC = qn("w:tc")
W_SECTPR = qn("w:sectPr")


def _dump_table(tbl_elem, max_chars: int) -> dict:
    """把表展开成 rows[][col] 的文本结构。"""
    rows = []
    for tr in tbl_elem.findall(W_TR):
        cells = []
        for tc in tr.findall(W_TC):
            # 直属段文本
            paras = [paragraph_text(p) for p in tc.findall(W_P)]
            paras = [p for p in paras if p]
            text = " ⏎ ".join(paras)
            entry: dict = {}
            if text:
                entry["text"] = text[:max_chars]
                if len(text) > max_chars:
                    entry["text_truncated"] = True
            # 嵌套表
            nested = tc.findall(W_TBL)
            if nested:
                entry["nested_tables"] = [
                    _dump_table(nt, max_chars) for nt in nested
                ]
            cells.append(entry)
        rows.append(cells)
    return {"rows": rows, "row_count": len(rows)}


def inspect_docx(path: str | Path, max_chars: int = 400) -> dict:
    """返回 docx body 的结构概览。

    body 字段：按 body 顶层元素顺序，每个元素一条记录
    tables 字段：所有顶层表的详细展开（含嵌套表）
    """
    dpath = Path(path)
    if not dpath.exists():
        raise FileNotFoundError(f"docx 文件不存在：{dpath}")

    doc = Document(str(dpath))
    body = doc.element.body

    body_records: list[dict] = []
    table_records: list[dict] = []
    table_seq = 0

    for i, child in enumerate(body):
        tag = child.tag.rsplit("}", 1)[-1]
        rec: dict = {"body_index": i, "kind": tag}
        if tag == "p":
            text = paragraph_text(child)
            if text:
                rec["text"] = text[:max_chars]
                if len(text) > max_chars:
                    rec["text_truncated"] = True
            # sectPr 段标记
            pPr = child.find(qn("w:pPr"))
            if pPr is not None and pPr.find(W_SECTPR) is not None:
                rec["has_sectpr"] = True
        elif tag == "tbl":
            rec["table_seq"] = table_seq
            rec["rep_text"] = body_elem_rep_text(child)[:max_chars]
            rec["row_count"] = len(child.findall(W_TR))
            table_records.append({
                "table_seq": table_seq,
                "rep_text": body_elem_rep_text(child)[:max_chars],
                **_dump_table(child, max_chars),
            })
            table_seq += 1
        # sectPr / sdt / bookmarkEnd 等只记 kind 和 body_index
        body_records.append(rec)

    return {
        "path": str(dpath),
        "body": body_records,
        "tables": table_records,
    }
