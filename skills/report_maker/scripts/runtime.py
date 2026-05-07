from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from scripts.issues import add_issue, new_payload


def create_run_dir(report_docx: str | Path) -> dict[str, Any]:
    payload = new_payload()
    run_dir = Path(report_docx).with_suffix("")
    try:
        # 每次重建目录，清理上一次失败运行遗留的中间文件。
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=False, exist_ok=False)
    except OSError as exc:
        add_issue(payload, f"运行目录不可写：{run_dir}，{exc}", "请检查原始 docx 同级目录权限")
        return payload
    payload["results"]["run_dir"] = str(run_dir)
    return payload


def process_files(
    report_docx: str | Path,
    model_file: str | Path | None = None,
) -> dict[str, Any]:
    payload = new_payload()
    payload["results"]["model_file"] = None

    report_path = Path(report_docx)
    if not report_path.exists():
        add_issue(payload, f"原始 docx 不存在：{report_path}", "请提供存在的 .docx 文件路径")
        return payload
    if report_path.suffix.lower() != ".docx":
        add_issue(payload, f"输入文件不是 .docx：{report_path}", "请提供原始研究报告 .docx 文件")
        return payload

    if model_file is None:
        return payload

    model_path = Path(model_file)
    if not model_path.exists():
        add_issue(
            payload,
            f"模型文件不存在：{model_path}",
            "请提供存在的 .xlsx/.xls 文件路径，或不传 --model-file",
            field="model_file",
        )
        return payload
    if model_path.suffix.lower() not in (".xlsx", ".xls"):
        add_issue(
            payload,
            f"模型文件后缀不正确：{model_path.suffix}",
            "模型文件必须是 .xlsx 或 .xls 格式",
            field="model_file",
        )
        return payload

    payload["results"]["model_file"] = str(model_path)
    return payload
