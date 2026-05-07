"""
锚点匹配：把段落或表格的可见文本提出来，按归一化规则严格相等比对。

锚点是纯文本字符串，用来在 docx body 顶层元素里精确定位某个段或表。
匹配只支持归一化后 `==`，不支持子串、不支持模糊。
"""
from __future__ import annotations

from docx.oxml.ns import qn

W_T = qn("w:t")
W_P = qn("w:p")
W_TBL = qn("w:tbl")
W_TR = qn("w:tr")
W_TC = qn("w:tc")


def normalize(text: str) -> str:
    """把锚点文本归一化：NBSP→空格，折叠所有空白，去首尾空白。"""
    return " ".join(text.replace("\xa0", " ").split()).strip()


def paragraph_text(p_elem) -> str:
    """合并段落里所有 <w:t> 的可见文本（已归一化）。"""
    parts = [t.text or "" for t in p_elem.iter(W_T)]
    return normalize("".join(parts))


def table_rep_text(tbl_elem) -> str:
    """表的代表性文本：第一行第一格的第一段（已归一化）。

    选这个粒度是因为：合并整张表会拿到大量字段值和占位符，锚点不稳定。
    第一段通常是表的标识符（如 "[Table_Main]"），稳定且足够区分。
    """
    tr = tbl_elem.find(W_TR)
    if tr is None:
        return ""
    tc = tr.find(W_TC)
    if tc is None:
        return ""
    p = tc.find(W_P)
    if p is None:
        return ""
    return paragraph_text(p)


def body_elem_rep_text(elem) -> str:
    """body 顶层元素的代表性文本。

    sdt / bookmarkEnd / sectPr 等其他元素返回空字符串（不参与锚点匹配）。
    """
    if elem.tag == W_P:
        return paragraph_text(elem)
    if elem.tag == W_TBL:
        return table_rep_text(elem)
    return ""


def find_anchor_indices(body_children: list, anchor: str) -> list[int]:
    """在 body 顶层元素列表里找所有匹配锚点的位置，返回 0-起索引列表。

    返回 []  → 没找到
    返回 [i] → 唯一定位（理想情况）
    返回 [i, j, ...] → 歧义，调用方需要选哪个或降级
    """
    needle = normalize(anchor)
    if not needle:
        return []
    return [i for i, e in enumerate(body_children) if body_elem_rep_text(e) == needle]
