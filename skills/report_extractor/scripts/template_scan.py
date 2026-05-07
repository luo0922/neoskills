"""
扫模板，找每个字段的占位符在哪：是 body 顶层段，还是某个 cell 里。

输出供 SKILL.md 工作流使用：
- 每个字段返回它的物理位置（body_index 或 cell_path）
- 同时附带从 jinja_meta 推导的守卫关系
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from scripts.anchor import paragraph_text
from scripts.jinja_meta import GuardInfo, extract_fields_with_guards

W_P = qn("w:p")
W_TBL = qn("w:tbl")
W_TR = qn("w:tr")
W_TC = qn("w:tc")


@dataclass
class Placeholder:
    """单个字段的物理位置 + 守卫信息。

    body_index 和 cell_path 互斥——字段要么在 body 顶层段里，要么在某个 cell 里。
    """

    field: str
    body_index: int | None = None
    # cell_path 形如 [(0, 8, 1)] 表示第 0 个顶层表的 (row=8, col=1) 格子
    # 嵌套表的话拼上 (nested_table_seq, row, col)
    cell_path: list[tuple[int, int, int]] | None = None
    # 上下文：相邻段的文本（none 表示空段或越界）
    neighbor_before: str | None = None
    neighbor_after: str | None = None
    guarded_by: str | None = None
    co_guarded: list[str] = dataclass_field(default_factory=list)


def _field_in_text(text: str, field_name: str) -> bool:
    """检查文本里是否含该字段的 Jinja2 引用。

    覆盖：
    - `{{ field }}` 或 `{{field}}`（带或不带空格）
    - `{% if field %}` 或 `{%if field%}` 等守卫标签
    """
    name = re.escape(field_name)
    # {{ field }}
    if re.search(r"\{\{\s*" + name + r"\s*\}\}", text):
        return True
    # {% if field %} / {%if field%} / {%-if field-%}
    if re.search(r"\{%-?\s*if\s+" + name + r"\s*-?%\}", text):
        return True
    return False


def _scan_table(
    tbl_elem,
    field_name: str,
    table_seq: int,
    parent_path: list[tuple[int, int, int]],
) -> list[list[tuple[int, int, int]]]:
    """递归扫表格，找每个含字段引用的 cell 的 cell_path。

    返回 cell_path 列表（一个字段可能出现在多个 cell——合并单元格情况下）。
    """
    paths: list[list[tuple[int, int, int]]] = []
    for ri, tr in enumerate(tbl_elem.findall(W_TR)):
        for ci, tc in enumerate(tr.findall(W_TC)):
            # 只看本 cell 直属的段（不递归到嵌套表的段）
            cell_text = " ".join(paragraph_text(p) for p in tc.findall(W_P))
            this_path = parent_path + [(table_seq, ri, ci)]
            if _field_in_text(cell_text, field_name):
                paths.append(this_path)
            # 递归到嵌套表
            for nested_seq, nested in enumerate(tc.findall(W_TBL)):
                paths.extend(_scan_table(nested, field_name, nested_seq, this_path))
    return paths


def _scan_body_paragraphs(
    body_children: list,
    field_name: str,
) -> list[Placeholder]:
    """扫 body 顶层段（不进表格），找含字段的段的 body_index。"""
    out: list[Placeholder] = []
    for i, child in enumerate(body_children):
        if child.tag != W_P:
            continue
        text = paragraph_text(child)
        if not _field_in_text(text, field_name):
            continue

        # 邻居：前一个/后一个非空段的文本
        before = None
        for j in range(i - 1, -1, -1):
            if body_children[j].tag == W_P:
                t = paragraph_text(body_children[j])
                if t:
                    before = t
                    break
        after = None
        for j in range(i + 1, len(body_children)):
            if body_children[j].tag == W_P:
                t = paragraph_text(body_children[j])
                if t:
                    after = t
                    break

        out.append(Placeholder(
            field=field_name,
            body_index=i,
            neighbor_before=before,
            neighbor_after=after,
        ))
    return out


def find_placeholder(
    template_path: str | Path,
    field_name: str,
    guards: dict[str, GuardInfo] | None = None,
) -> list[Placeholder]:
    """找一个字段在模板里的所有占位符位置（含守卫信息）。

    通常返回 1 个；返回 0 个意味着模板没用这个字段；返回多个意味着合并单元格
    或字段在多处（罕见但允许）。
    """
    tpath = Path(template_path)
    doc = Document(str(tpath))
    body = doc.element.body
    children = list(body)

    if guards is None:
        guards = extract_fields_with_guards(tpath)
    gi = guards.get(field_name, GuardInfo())

    # 1) body 顶层段
    placeholders = _scan_body_paragraphs(children, field_name)

    # 2) 顶层表里的 cells（含嵌套表）
    table_seq = 0
    for child in children:
        if child.tag != W_TBL:
            continue
        for path in _scan_table(child, field_name, table_seq, []):
            placeholders.append(Placeholder(field=field_name, cell_path=path))
        table_seq += 1

    # 附加守卫信息
    for p in placeholders:
        p.guarded_by = gi.guarded_by
        p.co_guarded = list(gi.co_guarded)

    return placeholders


def scan_all(template_path: str | Path) -> dict[str, list[Placeholder]]:
    """一次扫整张模板，返回 `{字段名: [位置 ...]}`。

    比反复调 find_placeholder 高效——只解析一次模板，jinja_meta 也只跑一次。
    """
    tpath = Path(template_path)
    guards = extract_fields_with_guards(tpath)
    return {name: find_placeholder(tpath, name, guards) for name in guards}
