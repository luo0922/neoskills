from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scripts.issues import add_issue, new_payload

_MAX_FILENAME_LENGTH = 120

# (filename, suggestion) — filename doubles as the issue field key.
_REQUIRED_INPUTS = (
    ("template.docx", "先通过 neolyst 获取运行时模板。"),
    ("schema.yaml",   "先通过 neolyst 获取运行时 schema。"),
    ("elements.yaml", "先完成 report_maker merge，并确认没有 issues。"),
)


def sanitize_filename(title: str) -> str:
    name = re.sub(r'[/\\:*?"<>|]', '_', title)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > _MAX_FILENAME_LENGTH:
        name = name[:_MAX_FILENAME_LENGTH].rstrip()
    return name


def _existing_path(path: str | Path) -> str | None:
    """如果 path 指向的文件存在，返回其绝对路径字符串；否则返回 None。"""
    p = Path(path)
    return str(p) if p.exists() else None


def _collect_artifacts(
    payload: dict[str, Any],
    elements_yaml: str | Path | None,
    final_docx: str | Path | None,
    final_pdf: str | Path | None,
) -> None:
    """将已存在的产物路径写入 payload["results"]，缺失的静默跳过。"""
    for name, path in (
        ("elements_yaml", elements_yaml),
        ("final_docx",    final_docx),
        ("final_pdf",     final_pdf),
    ):
        if path is None:
            continue
        existing = _existing_path(path)
        if existing:
            payload["results"][name] = existing


def plan_local_artifacts(run_dir: str | Path, title: str | None = None) -> dict[str, Any]:
    root = Path(run_dir)
    payload = new_payload()

    issues = [
        {"field": filename, "problem": f"本地产物输入不存在: {root / filename}", "suggestion": suggestion}
        for filename, suggestion in _REQUIRED_INPUTS
        if not (root / filename).exists()
    ]
    if issues:
        payload["issues"] = issues
        return payload

    if title and title.strip():
        safe = sanitize_filename(title.strip())
        final_docx_name = f"{safe}.docx"
        final_pdf_name  = f"{safe}.pdf"
        title_source    = "elements"
    else:
        final_docx_name = "final.docx"
        final_pdf_name  = "final.pdf"
        title_source    = None

    payload["results"] = {
        "template_docx": str(root / "template.docx"),
        "schema_yaml":   str(root / "schema.yaml"),
        "elements_yaml": str(root / "elements.yaml"),
        "final_docx":    str(root / final_docx_name),
        "final_pdf":     str(root / final_pdf_name),
    }
    if title_source:
        payload["results"]["title_source"] = title_source
    return payload


def local_artifacts_success(
    elements_yaml: str | Path,
    final_docx: str | Path,
    final_pdf: str | Path,
) -> dict[str, Any]:
    payload = new_payload()
    _collect_artifacts(payload, elements_yaml, final_docx, final_pdf)
    for name, problem, suggestion in (
        (
            "final_docx",
            f"最终 Word 不存在: {final_docx}",
            "检查 report_composer 是否成功写出 output_docx_path。",
        ),
        (
            "final_pdf",
            f"最终 PDF 不存在: {final_pdf}",
            "检查 word2pdf 是否成功写出 output_pdf_path。",
        ),
    ):
        if name not in payload["results"]:
            add_issue(payload, problem, suggestion, field=name)
    return payload


def local_artifacts_failure(
    failed_step: str,
    reason: str,
    suggestion: str,
    elements_yaml: str | Path | None = None,
    final_docx: str | Path | None = None,
    final_pdf: str | Path | None = None,
) -> dict[str, Any]:
    payload = new_payload()
    _collect_artifacts(payload, elements_yaml, final_docx, final_pdf)
    payload["issues"] = [{"field": failed_step, "problem": reason, "suggestion": suggestion}]
    return payload
