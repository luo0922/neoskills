"""report_maker 本地确定性步骤的 CLI 入口。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SKILL_ROOT = str(Path(__file__).resolve().parent.parent)
if _SKILL_ROOT not in sys.path:
    sys.path.insert(0, _SKILL_ROOT)

from scripts.artifacts import (
    local_artifacts_failure,
    local_artifacts_success,
    plan_local_artifacts,
)
from scripts.elements import finalize_elements, write_stop_files
from scripts.issues import new_payload
from scripts.results import merge_child_payloads, validate_required_results
from scripts.runtime import create_run_dir, process_files
from scripts.schema import group_by_source, load_schema, write_schema_subset


def _read_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _resolve_result_paths(
    payload: dict[str, Any],
    schema: dict[str, dict[str, Any]],
    base_dir: Path,
) -> dict[str, Any]:
    """fragment / image 字段值是相对路径时，按子 skill 输出 JSON 所在目录解析为绝对路径。"""
    resolved = {
        "results": dict(payload.get("results", {})),
        "issues": list(payload.get("issues", [])),
    }
    for field, value in resolved["results"].items():
        if schema.get(field, {}).get("type") not in {"fragment", "image"}:
            continue
        if not isinstance(value, str):
            continue
        path = Path(value)
        if not path.is_absolute():
            resolved["results"][field] = str(base_dir / path)
    return resolved


def _emit(payload: dict[str, Any]) -> None:
    """按 skill_overview.md 的 results/issues 契约输出。"""
    out = {
        "results": payload.get("results", {}),
        "issues": payload.get("issues", []),
    }
    print(json.dumps(out, ensure_ascii=False, default=str))


def _exit_code(payload: dict[str, Any]) -> int:
    return 1 if payload.get("issues") else 0


# ── 子命令 handler ────────────────────────────────────────────────────────


def _create_run_dir(args: argparse.Namespace) -> int:
    payload = create_run_dir(args.report_docx)
    _emit(payload)
    return _exit_code(payload)


def _process_files(args: argparse.Namespace) -> int:
    payload = process_files(args.report_docx, model_file=args.model_file)
    _emit(payload)
    return _exit_code(payload)


def _prepare_schema(args: argparse.Namespace) -> int:
    schema_payload = load_schema(args.schema)
    if schema_payload["issues"]:
        _emit(schema_payload)
        return 1

    grouped_payload = group_by_source(schema_payload["results"]["schema"])
    if grouped_payload["issues"]:
        _emit(grouped_payload)
        return 1

    run_dir = Path(args.run_dir)
    groups = grouped_payload["results"]["groups"]
    payload = new_payload()
    fragments_dir = run_dir / "fragments"
    charts_dir = run_dir / "charts"
    fragments_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)
    payload["results"] = {
        "run_dir": str(run_dir),
        "report_schema": str(write_schema_subset(groups["report"], run_dir / "report_schema.yaml")),
        "market_schema": str(write_schema_subset(groups["market_data"], run_dir / "market_schema.yaml")),
        "fragments_dir": str(fragments_dir),
        "charts_dir": str(charts_dir),
    }
    _emit(payload)
    return 0


def _merge(args: argparse.Namespace) -> int:
    schema_payload = load_schema(args.schema)
    if schema_payload["issues"]:
        _emit(schema_payload)
        return 1
    schema = schema_payload["results"]["schema"]
    report_payload = _resolve_result_paths(
        _read_json(args.report_result), schema, Path(args.report_result).parent
    )
    market_payload = _resolve_result_paths(
        _read_json(args.market_result), schema, Path(args.market_result).parent
    )
    merged = merge_child_payloads(schema, report_payload, market_payload)
    issues = list(merged["issues"])
    if not issues:
        issues.extend(validate_required_results(schema, merged["results"])["issues"])

    if issues:
        write_stop_files(args.run_dir, report_payload, market_payload, issues)
        _emit({"results": {}, "issues": issues})
        return 1

    payload = finalize_elements(schema, merged["results"], [], args.run_dir)
    _emit(payload)
    return _exit_code(payload)


def _artifacts_plan(args: argparse.Namespace) -> int:
    payload = plan_local_artifacts(args.run_dir, title=args.title)
    _emit(payload)
    return _exit_code(payload)


def _artifacts_success(args: argparse.Namespace) -> int:
    payload = local_artifacts_success(args.elements_yaml, args.final_docx, args.final_pdf)
    _emit(payload)
    return _exit_code(payload)


def _artifacts_failure(args: argparse.Namespace) -> int:
    payload = local_artifacts_failure(
        args.failed_step,
        args.reason,
        args.suggestion,
        elements_yaml=args.elements_yaml,
        final_docx=args.final_docx,
        final_pdf=args.final_pdf,
    )
    _emit(payload)
    return 1


# ── argparse ───────────────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli",
        description="report_maker 本地确定性步骤的命令入口。",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p = subparsers.add_parser("create-run-dir", help="按原始 docx 路径创建独立运行目录")
    p.add_argument("--report-docx", required=True)
    p.set_defaults(func=_create_run_dir)

    p = subparsers.add_parser("process-files", help="校验原始 docx 与可选模型文件")
    p.add_argument("--report-docx", required=True)
    p.add_argument("--model-file", default=None)
    p.set_defaults(func=_process_files)

    p = subparsers.add_parser("prepare-schema", help="拆 schema 为 report 子集 + market 子集")
    p.add_argument("--schema", required=True)
    p.add_argument("--run-dir", required=True)
    p.set_defaults(func=_prepare_schema)

    p = subparsers.add_parser("merge", help="合并子 skill 输出，校验必填，写 elements.yaml")
    p.add_argument("--schema", required=True)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--report-result", required=True,
                   help="report_extractor result.json 路径")
    p.add_argument("--market-result", required=True,
                   help="market_refresh result.json 路径")
    p.set_defaults(func=_merge)

    p = subparsers.add_parser("artifacts-plan", help="规划本地最终产物路径（final.docx / final.pdf）")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--title", default=None,
                   help="报告标题（来自 elements.yaml 的 title）；提供则用作文件名")
    p.set_defaults(func=_artifacts_plan)

    p = subparsers.add_parser("artifacts-success", help="记录本地产物全部生成成功")
    p.add_argument("--elements-yaml", required=True)
    p.add_argument("--final-docx", required=True)
    p.add_argument("--final-pdf", required=True)
    p.set_defaults(func=_artifacts_success)

    p = subparsers.add_parser("artifacts-failure", help="记录某一步失败 + 已有产物路径")
    p.add_argument("--failed-step", required=True,
                   help="失败步骤名，例如 report_composer / word2pdf / artifacts-plan")
    p.add_argument("--reason", required=True)
    p.add_argument("--suggestion", required=True)
    p.add_argument("--elements-yaml")
    p.add_argument("--final-docx")
    p.add_argument("--final-pdf")
    p.set_defaults(func=_artifacts_failure)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
