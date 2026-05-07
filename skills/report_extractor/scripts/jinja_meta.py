"""
解析模板里的 Jinja2 标签，拿到字段名集合和守卫关系。

守卫意思是：模板里 `{% if X %}...{{ Y }}...{% endif %}`，Y 字段被 X 守卫——
X 没值时 Y 整块不渲染；多个字段在同一个 if 里就互相绑定。

实现用 jinja2 自己的 AST 解析，不用正则碰巧硬扫文本。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from docxtpl import DocxTemplate
from jinja2 import Environment, nodes


@dataclass
class GuardInfo:
    """单个字段的守卫信息。"""

    # 最近一层 `{% if X %}` 的条件字段名；不被任何 if 包则为 None
    guarded_by: str | None = None

    # 与本字段在同一个或相同的 `{% if %}` 块里出现的所有字段名（含本字段）
    co_guarded: list[str] = field(default_factory=list)


def _collect_names(node) -> list[str]:
    """递归收集 AST 子树里所有 `nodes.Name` 的 name 值。"""
    out: list[str] = []
    if isinstance(node, nodes.Name):
        out.append(node.name)
    for child in node.iter_child_nodes():
        out.extend(_collect_names(child))
    return out


def _walk(stmts, current_guard: str | None, result: dict[str, GuardInfo]) -> None:
    """遍历 AST 语句列表，给每个 Name 打上守卫信息。

    顺序很重要：先递归到内层（最里层守卫先生效），再处理外层。
    `setdefault + guarded_by is None` 配合自下而上保证 guarded_by = innermost。
    """
    for stmt in stmts:
        if isinstance(stmt, nodes.If):
            test_name = stmt.test.name if isinstance(stmt.test, nodes.Name) else None
            inner_guard = test_name if test_name else current_guard

            # 1. 先处理 if 的 test 字段本身（它被 current_guard 守，不被自己守）
            if test_name is not None:
                gi = result.setdefault(test_name, GuardInfo())
                if gi.guarded_by is None and current_guard is not None:
                    gi.guarded_by = current_guard

            # 2. 先递归到 body / elif / else（让内层先 set 各自 Name 的 guarded_by）
            _walk(stmt.body, inner_guard, result)
            if stmt.elif_:
                _walk(stmt.elif_, current_guard, result)
            _walk(stmt.else_, current_guard, result)

            # 3. 本块结束后收集所有 Name 算 co_guarded（互相绑定，含嵌套）
            names_in_block = _collect_names(stmt)
            for n in names_in_block:
                gi = result.setdefault(n, GuardInfo())
                for m in names_in_block:
                    if m not in gi.co_guarded:
                        gi.co_guarded.append(m)
        elif isinstance(stmt, nodes.Name):
            gi = result.setdefault(stmt.name, GuardInfo())
            if gi.guarded_by is None and current_guard is not None:
                gi.guarded_by = current_guard
        elif hasattr(stmt, "iter_child_nodes"):
            for child in stmt.iter_child_nodes():
                _walk([child], current_guard, result)


def extract_fields_with_guards(template_path: str | Path) -> dict[str, GuardInfo]:
    """读 docx 模板，返回 `{字段名: GuardInfo}`。

    流程：
    1. 用 DocxTemplate.patch_xml 修复 Word 把 `{{}}` 拆到多个 run 的情况
    2. 用 jinja2 parse 出 AST
    3. 走一遍 AST 收集字段名和守卫关系
    """
    tpl = DocxTemplate(str(template_path))
    body_xml = tpl.get_docx().element.body.xml
    src = tpl.patch_xml(body_xml)

    ast = Environment().parse(src)

    result: dict[str, GuardInfo] = {}
    _walk(ast.body, None, result)
    return result
