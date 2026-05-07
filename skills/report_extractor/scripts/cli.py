"""
report_extractor 的 CLI 入口。

输出格式：
    成功 → {"ok": true, "results": {...}}
    失败 → {"ok": false, "error": "...", "diagnosis": {...}}（diagnosis 仅 slice 命令含）
退出码：成功 0，失败 1。

首次使用：在 skill 根目录 `uv sync`。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# 把 skill 根目录插入 sys.path 让 scripts.xxx 导入工作
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _ok(results: dict) -> int:
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False))
    return 0


def _fail(error: str, diagnosis: dict | None = None) -> int:
    payload: dict = {"ok": False, "error": error}
    if diagnosis is not None:
        payload["diagnosis"] = diagnosis
    print(json.dumps(payload, ensure_ascii=False))
    return 1


# ── inspect-docx ─────────────────────────────────────────────────────────────


def cmd_inspect_docx(args: argparse.Namespace) -> int:
    from scripts.docx_inspect import inspect_docx
    try:
        return _ok(inspect_docx(args.path, max_chars=args.max_chars))
    except FileNotFoundError as exc:
        return _fail(str(exc))


# ── scan-template ────────────────────────────────────────────────────────────


def cmd_scan_template(args: argparse.Namespace) -> int:
    from scripts.template_scan import scan_all
    try:
        scanned = scan_all(args.template)
    except FileNotFoundError as exc:
        return _fail(str(exc))

    fields_out: dict[str, dict] = {}
    for name, placeholders in scanned.items():
        # 一字段可能多位置（合并单元格、模板出错）；返回所有位置
        gi = placeholders[0] if placeholders else None
        fields_out[name] = {
            "guarded_by": gi.guarded_by if gi else None,
            "co_guarded": gi.co_guarded if gi else [],
            "placeholders": [
                {
                    "body_index": p.body_index,
                    "cell_path": p.cell_path,
                    "neighbor_before": p.neighbor_before,
                    "neighbor_after": p.neighbor_after,
                }
                for p in placeholders
            ],
        }
    return _ok({"fields": fields_out})


# ── read-cell ─────────────────────────────────────────────────────────────


def cmd_read_cell(args: argparse.Namespace) -> int:
    from scripts.cell_reader import read_cell
    from scripts.slicer import CellPathNotFoundError
    try:
        cell_path = json.loads(Path(args.cell_path_json).read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError) as exc:
        return _fail(str(exc))
    except json.JSONDecodeError as exc:
        return _fail(f"cell_path JSON 解析失败：{exc}")

    try:
        return _ok(read_cell(args.docx, cell_path))
    except FileNotFoundError as exc:
        return _fail(str(exc))
    except CellPathNotFoundError as exc:
        return _fail(str(exc), diagnosis=exc.diagnosis())


# ── slice ─────────────────────────────────────────────────────────────────


def cmd_slice(args: argparse.Namespace) -> int:
    from scripts.slicer import slice_fragment, SliceError

    cell_path = None
    if args.cell_path_json:
        try:
            cell_path = json.loads(Path(args.cell_path_json).read_text(encoding="utf-8"))
        except (FileNotFoundError, OSError) as exc:
            return _fail(str(exc))
        except json.JSONDecodeError as exc:
            return _fail(f"cell_path JSON 解析失败：{exc}")

    try:
        outcome = slice_fragment(
            args.report,
            args.out,
            cell_path=cell_path,
            outer_before=args.outer_before,
            outer_after=args.outer_after,
            inner_before=args.inner_before,
            inner_after=args.inner_after,
        )
    except FileNotFoundError as exc:
        return _fail(str(exc))
    except SliceError as exc:
        return _fail(str(exc), diagnosis=exc.diagnosis())

    return _ok({
        "out_path": outcome.out_path,
        "anchors_used": outcome.anchors_used,
        "warnings": outcome.warnings,
    })


# ── validate-fragment ────────────────────────────────────────────────────


def cmd_validate_fragment(args: argparse.Namespace) -> int:
    from docx import Document
    from docx.oxml.ns import qn
    from scripts.anchor import paragraph_text

    path = Path(args.fragment)
    if not path.exists():
        return _fail(f"fragment 文件不存在：{path}")

    doc = Document(str(path))
    body = doc.element.body
    children = list(body)

    issues: list[str] = []

    # 1) 中间不应有 sectPr 段（v2 都剥离过了，这是个回归测试）
    body_no_trailing = children
    if children and children[-1].tag == qn("w:sectPr"):
        body_no_trailing = children[:-1]
    sectpr_paras = [
        i for i, c in enumerate(body_no_trailing)
        if c.tag == qn("w:p") and c.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None
    ]
    if sectpr_paras:
        issues.append(f"中间有 sectPr 段：indices={sectpr_paras}")

    # 2) 内容非空
    has_content = any(
        c.tag == qn("w:tbl") or
        (c.tag == qn("w:p") and paragraph_text(c) != "")
        for c in body_no_trailing
    )
    if not has_content:
        issues.append("fragment 没有可见内容")

    if issues:
        return _fail("; ".join(issues))

    n_p = sum(1 for c in body_no_trailing if c.tag == qn("w:p"))
    n_tbl = sum(1 for c in body_no_trailing if c.tag == qn("w:tbl"))
    return _ok({"valid": True, "paragraph_count": n_p, "table_count": n_tbl})


# ── write-result ─────────────────────────────────────────────────────────


def cmd_write_result(args: argparse.Namespace) -> int:
    from scripts.contract import ExtractionResult, Issue
    from scripts.write_result import write_result

    raw = sys.stdin.read()
    if not raw.strip():
        return _fail("write-result 需要从 stdin 读 JSON")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return _fail(f"stdin JSON 解析失败：{exc}")

    issues = [Issue(**i) for i in data.get("issues", [])]
    result = ExtractionResult(results=data.get("results", {}), issues=issues)
    path = write_result(result, args.output)
    return _ok({"path": path})


# ── validate-result ─────────────────────────────────────────────────────────


def cmd_validate_result(args: argparse.Namespace) -> int:
    from scripts.write_result import read_result
    from scripts.validate_result import validate_result

    try:
        result = read_result(args.result_json)
    except FileNotFoundError as exc:
        return _fail(str(exc))

    new_issues = validate_result(result.to_dict(), args.schema, args.template)
    return _ok({
        "valid": len(new_issues) == 0,
        "issues": [i.to_dict() for i in new_issues],
    })


# ── parser ───────────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cli", description="report_extractor CLI")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("inspect-docx", help="dump body 结构 JSON")
    s.add_argument("path")
    s.add_argument("--max-chars", type=int, default=400)
    s.set_defaults(func=cmd_inspect_docx)

    s = sub.add_parser("scan-template", help="列模板字段 + 守卫 + 物理位置")
    s.add_argument("template")
    s.set_defaults(func=cmd_scan_template)

    s = sub.add_parser("read-cell", help="按 cell_path 读 cell 文本")
    s.add_argument("docx")
    s.add_argument("--cell-path-json", required=True,
                   help="JSON 文件路径，内含 cell_path 数组，如 [[0,8,1]]")
    s.set_defaults(func=cmd_read_cell)

    s = sub.add_parser("slice", help="减法切片，输出 fragment.docx")
    s.add_argument("report")
    s.add_argument("--out", required=True)
    s.add_argument("--cell-path-json",
                   help="JSON 文件路径；给定则按 cell 容器切，否则按节容器切")
    s.add_argument("--outer-before")
    s.add_argument("--outer-after")
    s.add_argument("--inner-before", nargs="+",
                   help="多个锚点紧贴容器开头按顺序匹配，匹配上的全部丢弃")
    s.add_argument("--inner-after", nargs="+",
                   help="多个锚点紧贴容器末尾按倒序匹配，匹配上的全部丢弃")
    s.set_defaults(func=cmd_slice)

    s = sub.add_parser("validate-fragment", help="校验 fragment 产物形态")
    s.add_argument("fragment")
    s.set_defaults(func=cmd_validate_fragment)

    s = sub.add_parser("write-result", help="把 stdin JSON 写到 result 文件")
    s.add_argument("--output", required=True)
    s.set_defaults(func=cmd_write_result)

    s = sub.add_parser("validate-result",
                       help="校验 result.json：必填字段 + 守卫一致性")
    s.add_argument("--result-json", required=True)
    s.add_argument("--schema", required=True)
    s.add_argument("--template", required=True)
    s.set_defaults(func=cmd_validate_result)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
