"""
减法切片：从原始报告里切出 fragment.docx。

切片语义：
    fragment = 容器内容 − 模板里已经写好的固定部分

容器有两种：
- cell 容器：cell_path 直接定位某个表格单元格
- 节容器：outer_before / outer_after 锚定 body 顶层一段连续区间

inner_before / inner_after 列表是容器内的"边缘剥离"：
- inner_before: 紧贴容器开头的一组段，按顺序匹配上则丢弃
- inner_after:  紧贴容器末尾的一组段，按倒序匹配上则丢弃

物理实现：
1. shutil.copyfile 整包复制（OPC parts 全继承）
2. 算保留窗口
3. 删窗口外元素
4. 剥离段落上的 <w:sectPr> 子元素
5. strip 首尾空段
6. 保 docx 文件合法性（末尾游离 sectPr）
"""
from __future__ import annotations

import shutil
from copy import deepcopy
from dataclasses import dataclass, field as dataclass_field
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

from scripts.anchor import (
    body_elem_rep_text,
    find_anchor_indices,
    normalize,
    paragraph_text,
)

W_P = qn("w:p")
W_PPR = qn("w:pPr")
W_SECTPR = qn("w:sectPr")
W_TBL = qn("w:tbl")
W_TR = qn("w:tr")
W_TC = qn("w:tc")
W_DRAWING = qn("w:drawing")
W_PICT = qn("w:pict")
W_OBJECT = qn("w:object")


# ── 异常 ─────────────────────────────────────────────────────────────────────


class SliceError(Exception):
    """切片失败的根类。子类带详细的失败阶段信息。"""

    def __init__(self, message: str, phase: str, anchor_text: str | None = None,
                 match_count: int | None = None):
        super().__init__(message)
        self.phase = phase
        self.anchor_text = anchor_text
        self.match_count = match_count

    def diagnosis(self) -> dict:
        return {
            "phase": self.phase,
            "anchor_text": self.anchor_text,
            "match_count": self.match_count,
        }


class AnchorNotFoundError(SliceError):
    pass


class AnchorAmbiguousError(SliceError):
    pass


class CellPathNotFoundError(SliceError):
    pass


class EmptyFragmentError(SliceError):
    pass


# ── 切片结果 ────────────────────────────────────────────────────────────────


@dataclass
class SliceOutcome:
    out_path: str
    anchors_used: dict
    warnings: list[str] = dataclass_field(default_factory=list)


# ── 工具：识别空段、识别 sectPr 段 ───────────────────────────────────────────


def _is_empty_paragraph(p_elem) -> bool:
    """段是否纯空：合并文本为空、且没有图片/图形/对象。"""
    if paragraph_text(p_elem) != "":
        return False
    for media_tag in (W_DRAWING, W_PICT, W_OBJECT):
        if p_elem.find(f".//{media_tag}", namespaces=None) is not None:
            return False
        # find 用 lxml 的 ElementPath 语法时，namespace 已在 tag 里编码，所以无需 namespaces
    return True


def _strip_paragraph_sectpr(p_elem) -> bool:
    """如果段落带 <w:sectPr>，剥离掉，返回是否真的剥离了。"""
    pPr = p_elem.find(W_PPR)
    if pPr is None:
        return False
    sectpr = pPr.find(W_SECTPR)
    if sectpr is None:
        return False
    pPr.remove(sectpr)
    return True


# ── 容器解析 ────────────────────────────────────────────────────────────────


def _resolve_section_window(
    body_children: list,
    outer_before: str | None,
    outer_after: str | None,
) -> tuple[int, int]:
    """节容器：根据 outer 锚点算 [start, end) 半开区间（body 顶层索引）。

    outer_before 命中索引 i → start = i + 1
    outer_after  命中索引 j → end = j
    None → 退到 body 边界（0 或 len）
    """
    start = 0
    end = len(body_children)

    if outer_before is not None:
        hits = find_anchor_indices(body_children, outer_before)
        if not hits:
            raise AnchorNotFoundError(
                f"outer_before 锚点 {outer_before!r} 在原报告里没找到",
                phase="outer_before", anchor_text=outer_before, match_count=0,
            )
        if len(hits) > 1:
            raise AnchorAmbiguousError(
                f"outer_before 锚点 {outer_before!r} 在原报告里命中 {len(hits)} 处",
                phase="outer_before", anchor_text=outer_before, match_count=len(hits),
            )
        start = hits[0] + 1

    if outer_after is not None:
        hits = find_anchor_indices(body_children, outer_after)
        if not hits:
            raise AnchorNotFoundError(
                f"outer_after 锚点 {outer_after!r} 在原报告里没找到",
                phase="outer_after", anchor_text=outer_after, match_count=0,
            )
        if len(hits) > 1:
            raise AnchorAmbiguousError(
                f"outer_after 锚点 {outer_after!r} 在原报告里命中 {len(hits)} 处",
                phase="outer_after", anchor_text=outer_after, match_count=len(hits),
            )
        end = hits[0]

    if start >= end:
        raise SliceError(
            f"容器窗口空：start={start} end={end}（outer_before 在 outer_after 之后？）",
            phase="window_empty",
        )
    return start, end


def _find_cell_tc(body_children: list, cell_path: list[tuple[int, int, int]]):
    """按 cell_path 在 body 里找具体 <w:tc> 元素。

    cell_path[0] 的第一个数字是顶层表的 0 起序号——只数 body 里的 <w:tbl>。
    """
    if not cell_path:
        raise CellPathNotFoundError("cell_path 为空", phase="cell_path", anchor_text=str(cell_path))

    # 找顶层第 N 个 tbl
    top_seq, row, col = cell_path[0]
    top_tables = [c for c in body_children if c.tag == W_TBL]
    if top_seq < 0 or top_seq >= len(top_tables):
        raise CellPathNotFoundError(
            f"顶层表索引 {top_seq} 越界（共 {len(top_tables)} 张顶层表）",
            phase="cell_path", anchor_text=str(cell_path), match_count=len(top_tables),
        )
    tbl = top_tables[top_seq]
    tc = _drill_to_tc(tbl, row, col, cell_path)
    # 嵌套表
    for nested_seq, row, col in cell_path[1:]:
        nested = tc.findall(W_TBL)
        if nested_seq < 0 or nested_seq >= len(nested):
            raise CellPathNotFoundError(
                f"嵌套表索引 {nested_seq} 越界（cell 里有 {len(nested)} 张嵌套表）",
                phase="cell_path", anchor_text=str(cell_path),
            )
        tc = _drill_to_tc(nested[nested_seq], row, col, cell_path)
    return tc


def _drill_to_tc(tbl, row: int, col: int, cell_path):
    rows = tbl.findall(W_TR)
    if row < 0 or row >= len(rows):
        raise CellPathNotFoundError(
            f"行索引 {row} 越界（表有 {len(rows)} 行）",
            phase="cell_path", anchor_text=str(cell_path),
        )
    cells = rows[row].findall(W_TC)
    if col < 0 or col >= len(cells):
        raise CellPathNotFoundError(
            f"列索引 {col} 越界（行有 {len(cells)} 列）",
            phase="cell_path", anchor_text=str(cell_path),
        )
    return cells[col]


# ── inner 锚点剥离 ──────────────────────────────────────────────────────────


def _resolve_inner_window(
    elements: list,
    inner_before: list[str] | None,
    inner_after: list[str] | None,
) -> tuple[int, int]:
    """在容器元素列表里，根据 inner 锚点算保留区间 [a, b)。

    inner_before 列表按顺序紧贴开头匹配：第 i 个锚点必须等于 elements[i] 的代表文本。
    匹配成功的前缀全部丢弃。第一个不匹配的位置就是 a。

    inner_after 类似：从尾部按倒序紧贴末尾匹配；匹配成功的后缀丢弃。
    """
    a, b = 0, len(elements)

    if inner_before:
        i = 0
        for anchor in inner_before:
            # 跳过空元素直到找到下一个有代表文本的元素
            while i < b and body_elem_rep_text(elements[i]) == "":
                i += 1
            if i >= b:
                raise AnchorNotFoundError(
                    f"inner_before 锚点 {anchor!r} 找不到（容器里没有更多有文本的元素）",
                    phase="inner_before", anchor_text=anchor, match_count=0,
                )
            rep = body_elem_rep_text(elements[i])
            if rep != normalize(anchor):
                raise AnchorNotFoundError(
                    f"inner_before 锚点 {anchor!r} 与容器第 {i} 个有文本元素 {rep!r} 不匹配",
                    phase="inner_before", anchor_text=anchor, match_count=0,
                )
            i += 1
        a = i

    if inner_after:
        j = b - 1
        for anchor in reversed(inner_after):
            while j >= a and body_elem_rep_text(elements[j]) == "":
                j -= 1
            if j < a:
                raise AnchorNotFoundError(
                    f"inner_after 锚点 {anchor!r} 找不到（容器里没有更多有文本的元素）",
                    phase="inner_after", anchor_text=anchor, match_count=0,
                )
            rep = body_elem_rep_text(elements[j])
            if rep != normalize(anchor):
                raise AnchorNotFoundError(
                    f"inner_after 锚点 {anchor!r} 与容器倒数第 {b-j} 个有文本元素 {rep!r} 不匹配",
                    phase="inner_after", anchor_text=anchor, match_count=0,
                )
            j -= 1
        b = j + 1

    return a, b


# ── 后处理：清空段、保留游离 sectPr ───────────────────────────────────────


def _strip_sectpr_from_paragraphs(elements) -> int:
    """对元素列表里的所有段落剥离 sectPr 子元素，返回剥离了几个。"""
    n = 0
    for e in elements:
        if e.tag != W_P:
            continue
        if _strip_paragraph_sectpr(e):
            n += 1
    return n


def _strip_leading_trailing_empty_paragraphs(body) -> None:
    """删 body 首尾的纯空段（中间空段保留——它们是视觉间距）。

    末尾游离 <w:sectPr> 不动，它在 body 末尾且不是 <w:p>。
    """
    children = list(body)
    # 末尾游离 sectPr 不参与
    if children and children[-1].tag == W_SECTPR:
        children = children[:-1]

    # 头部
    while children and children[0].tag == W_P and _is_empty_paragraph(children[0]):
        body.remove(children.pop(0))

    # 尾部
    while children and children[-1].tag == W_P and _is_empty_paragraph(children[-1]):
        body.remove(children.pop())


def _ensure_trailing_sectpr(body) -> None:
    """body 末尾必须有游离 <w:sectPr>，否则 docx 不合法。

    如果原 body 末尾没有游离 sectPr（罕见——shutil.copyfile 几乎都带），
    取最后一个被剥离的段落级 sectPr 添回末尾。
    """
    children = list(body)
    if children and children[-1].tag == W_SECTPR:
        return
    # 没有游离 sectPr——补一个最简的
    new_sect = etree.SubElement(body, W_SECTPR)
    # 不加任何子元素，docx 容忍最简 sectPr


# ── 主入口 ─────────────────────────────────────────────────────────────────


def slice_fragment(
    report_path: str | Path,
    out_path: str | Path,
    *,
    cell_path: list[tuple[int, int, int]] | None = None,
    outer_before: str | None = None,
    outer_after: str | None = None,
    inner_before: list[str] | None = None,
    inner_after: list[str] | None = None,
) -> SliceOutcome:
    """切 fragment。cell_path 给定 → cell 容器；否则按 outer_before/outer_after 切节。"""
    rpath = Path(report_path)
    opath = Path(out_path)
    if not rpath.exists():
        raise FileNotFoundError(f"报告文件不存在：{rpath}")

    opath.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(rpath, opath)

    doc = Document(str(opath))
    body = doc.element.body

    if cell_path is not None:
        _slice_into_cell_fragment(body, cell_path, inner_before, inner_after)
    else:
        _slice_into_section_fragment(
            body, outer_before, outer_after, inner_before, inner_after,
        )

    # 公共后处理
    n_stripped = _strip_sectpr_from_paragraphs(list(body))
    _strip_leading_trailing_empty_paragraphs(body)
    _ensure_trailing_sectpr(body)

    # 验空：除游离 sectPr 外，body 必须还有内容
    remaining = [c for c in body if c.tag != W_SECTPR]
    if not remaining:
        raise EmptyFragmentError(
            "切完后 fragment 内容为空（窗口或锚点选错？）",
            phase="empty_fragment",
        )

    doc.save(str(opath))

    warnings: list[str] = []
    if n_stripped > 0:
        warnings.append(f"剥离了 {n_stripped} 个段落上的 sectPr 子元素")

    return SliceOutcome(
        out_path=str(opath),
        anchors_used={
            "cell_path": cell_path,
            "outer_before": outer_before,
            "outer_after": outer_after,
            "inner_before": inner_before,
            "inner_after": inner_after,
        },
        warnings=warnings,
    )


def _slice_into_section_fragment(
    body,
    outer_before: str | None,
    outer_after: str | None,
    inner_before: list[str] | None,
    inner_after: list[str] | None,
) -> None:
    """节容器切片：在 body 顶层做减法。"""
    children = list(body)
    start, end = _resolve_section_window(children, outer_before, outer_after)
    container = children[start:end]
    a, b = _resolve_inner_window(container, inner_before, inner_after)
    keep = set(range(start + a, start + b))

    # 删窗口外（保留末尾游离 sectPr，它在 children[-1] 时不会在 keep 里）
    for i, child in enumerate(children):
        if i in keep:
            continue
        if child.tag == W_SECTPR:
            # 游离 sectPr 永远保留，无论在哪
            continue
        body.remove(child)


def _slice_into_cell_fragment(
    body,
    cell_path: list[tuple[int, int, int]],
    inner_before: list[str] | None,
    inner_after: list[str] | None,
) -> None:
    """cell 容器切片：把整个 body 替换成 cell 内的（剥离 inner 锚点后的）段。"""
    body_children = list(body)
    tc = _find_cell_tc(body_children, cell_path)

    # cell 直属的 <w:p> 段（不含嵌套表）——为简化，cell 内嵌套表不当 fragment 内容
    # 实际上 schema 写的 cell-fragment 字段都是纯文本段，这个简化够用
    cell_paragraphs = tc.findall(W_P)
    a, b = _resolve_inner_window(cell_paragraphs, inner_before, inner_after)
    keep_paragraphs = cell_paragraphs[a:b]

    # 找游离 sectPr 留作 body 末尾
    trailing_sectpr = None
    if body_children and body_children[-1].tag == W_SECTPR:
        trailing_sectpr = body_children[-1]

    # 清空 body
    for child in body_children:
        if child is not trailing_sectpr:
            body.remove(child)

    # 把 keep 段复制到 body（深拷贝，跟 cell 解耦）
    for p in keep_paragraphs:
        # 插到 trailing_sectpr 之前
        if trailing_sectpr is not None:
            trailing_sectpr.addprevious(deepcopy(p))
        else:
            body.append(deepcopy(p))
