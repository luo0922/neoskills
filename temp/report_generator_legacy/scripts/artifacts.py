from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scripts.issues import new_payload

_MAX_FILENAME_LENGTH = 120


def sanitize_filename(title: str) -> str:
    name = re.sub(r'[/\\:*?"<>|]', '_', title)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > _MAX_FILENAME_LENGTH:
        name = name[:_MAX_FILENAME_LENGTH].rstrip()
    return name


REQUIRED_LOCAL_INPUTS = (
    ("template.docx", "template.docx", "先通过 neolyst 获取运行时模板。"),
    ("schema.yaml", "schema.yaml", "先通过 neolyst 获取运行时 schema。"),
    ("elements.yaml", "elements.yaml", "先完成 report_generator merge，并确认没有 issues。"),
)


def _missing_input_issue(field: str, path: Path, suggestion: str) -> dict[str, str]:
    return {
        "field": field,
        "problem": f"本地产物输入不存在: {path}",
        "suggestion": suggestion,
    }


def plan_local_artifacts(run_dir: str | Path, title: str | None = None) -> dict[str, Any]:
    root = Path(run_dir)
    payload = new_payload()
    issues = []
    for field, filename, suggestion in REQUIRED_LOCAL_INPUTS:
        path = root / filename
        if not path.exists():
            issues.append(_missing_input_issue(field, path, suggestion))

    if issues:
        payload["issues"] = issues
        return payload

    if title and title.strip():
        safe_title = sanitize_filename(title.strip())
        final_docx_name = f"{safe_title}.docx"
        final_pdf_name = f"{safe_title}.pdf"
        title_source = "elements"
    else:
        final_docx_name = "final.docx"
        final_pdf_name = "final.pdf"
        title_source = None

    payload["results"] = {
        "template_docx": str(root / "template.docx"),
        "schema_yaml": str(root / "schema.yaml"),
        "elements_yaml": str(root / "elements.yaml"),
        "final_docx": str(root / final_docx_name),
        "final_pdf": str(root / final_pdf_name),
    }
    if title_source:
        payload["results"]["title_source"] = title_source
    return payload


def _existing_result(name: str, path: str | Path) -> tuple[str, str] | None:
    artifact = Path(path)
    if artifact.exists():
        return name, str(artifact)
    return None


def local_artifacts_success(elements_yaml: str | Path, final_docx: str | Path, final_pdf: str | Path) -> dict[str, Any]:
    payload = new_payload()
    results: dict[str, str] = {}
    elements_result = _existing_result("elements_yaml", elements_yaml)
    if elements_result:
        results[elements_result[0]] = elements_result[1]

    docx_path = Path(final_docx)
    pdf_path = Path(final_pdf)
    issues = []
    if docx_path.exists():
        results["final_docx"] = str(docx_path)
    else:
        issues.append(
            {
                "field": "final_docx",
                "problem": f"最终 Word 不存在: {docx_path}",
                "suggestion": "检查 report_composer 是否成功写出 output_docx_path。",
            }
        )
    if pdf_path.exists():
        results["final_pdf"] = str(pdf_path)
    else:
        issues.append(
            {
                "field": "final_pdf",
                "problem": f"最终 PDF 不存在: {pdf_path}",
                "suggestion": "检查 word2pdf 是否成功写出 output_pdf_path。",
            }
        )

    payload["results"] = results
    payload["issues"] = issues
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
    for name, path in (
        ("elements_yaml", elements_yaml),
        ("final_docx", final_docx),
        ("final_pdf", final_pdf),
    ):
        if path is None:
            continue
        result = _existing_result(name, path)
        if result:
            payload["results"][result[0]] = result[1]
    payload["issues"] = [{"field": failed_step, "problem": reason, "suggestion": suggestion}]
    return payload
