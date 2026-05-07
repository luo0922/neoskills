"""
CLI entry point for report_composer.

First-time setup: run `uv sync` in the skill root.

All commands output JSON to stdout. Exit code 0 = success, 1 = failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make the skill root importable so `scripts.xxx` imports work.
_SKILL_ROOT = str(Path(__file__).resolve().parent.parent)
if _SKILL_ROOT not in sys.path:
    sys.path.insert(0, _SKILL_ROOT)


def _ok(results: dict) -> int:
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False))
    return 0


def _fail(msg: str) -> int:
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    return 1


def cmd_compose(args: argparse.Namespace) -> int:
    from scripts.compose import compose_report
    try:
        output = compose_report(args.template, args.schema, args.elements, args.output)
    except (FileNotFoundError, ValueError) as exc:
        return _fail(str(exc))
    return _ok({"output_docx": str(output)})


def cmd_validate_output(args: argparse.Namespace) -> int:
    """
    Sanity-check a rendered docx:
      - opens without errors
      - has no leftover {{ field }} placeholders
      - has no broken relationships (chart/image rIds all resolve)
    """
    import re
    import zipfile
    from xml.etree import ElementTree

    path = Path(args.output_docx)
    if not path.exists():
        return _fail(f"File not found: {path}")

    issues: list[str] = []

    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
            doc_xml = zf.read("word/document.xml").decode("utf-8")
            stripped = re.sub(r"<[^>]+>", "", doc_xml)
            leftover = re.findall(r"\{\{[^}]+\}\}|\{%[^%]+%\}", stripped)
            if leftover:
                issues.append(f"未渲染的占位符: {leftover[:5]}")

            REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
            import posixpath
            for rel_path in [n for n in names if n.endswith(".rels")]:
                root = ElementTree.fromstring(zf.read(rel_path))
                for rel in root.findall(f"{REL_NS}Relationship"):
                    if rel.attrib.get("TargetMode") == "External":
                        continue
                    target = rel.attrib.get("Target", "")
                    if rel_path == "_rels/.rels":
                        source_dir = ""
                    else:
                        source_dir = posixpath.dirname(rel_path).rsplit("/_rels", 1)[0]
                    if target.startswith("/"):
                        resolved = target.lstrip("/")
                    else:
                        resolved = posixpath.normpath(posixpath.join(source_dir, target))
                    if resolved not in names:
                        issues.append(f"关系目标不存在: {rel_path} → {target}")
    except zipfile.BadZipFile:
        return _fail("不是合法 docx (zip 损坏)")

    if issues:
        return _fail("; ".join(issues))
    return _ok({"valid": True})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli", description="report_composer CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("compose", help="Render template + elements → final docx")
    p.add_argument("--template", required=True, help="template.docx path")
    p.add_argument("--schema", required=True, help="schema.yaml path")
    p.add_argument("--elements", required=True, help="elements.yaml path")
    p.add_argument("--output", required=True, help="Output docx path")
    p.set_defaults(func=cmd_compose)

    p = sub.add_parser("validate-output", help="Check the final docx is well-formed")
    p.add_argument("output_docx", help="Path to the rendered docx")
    p.set_defaults(func=cmd_validate_output)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
