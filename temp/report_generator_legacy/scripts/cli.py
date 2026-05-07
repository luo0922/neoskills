from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SKILL_ROOT = str(Path(__file__).resolve().parent.parent)
if _SKILL_ROOT not in sys.path:
    sys.path.insert(0, _SKILL_ROOT)

from scripts.artifacts import local_artifacts_failure, local_artifacts_success, plan_local_artifacts
from scripts.elements import finalize_elements, write_stop_files
from scripts.issues import new_payload
from scripts.results import merge_child_payloads, validate_required_results
from scripts.runtime import create_run_dir, process_files
from scripts.schema import group_by_source, load_schema, write_schema_subset



def _read_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))



def _resolve_result_paths(payload: dict[str, Any], schema: dict[str, dict[str, Any]], base_dir: Path) -> dict[str, Any]:
    resolved = {"results": dict(payload.get("results", {})), "issues": list(payload.get("issues", []))}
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
    issues = payload.get("issues", [])
    envelope: dict[str, Any] = {"ok": not issues, "results": payload.get("results", {})}
    if issues:
        envelope["issues"] = issues
    print(json.dumps(envelope, ensure_ascii=False, default=str))



def _create_run_dir(args: argparse.Namespace) -> int:
    payload = create_run_dir(args.report_docx)
    _emit(payload)
    return 1 if payload["issues"] else 0



def _process_files(args: argparse.Namespace) -> int:
    payload = process_files(args.report_docx, model_file=args.model_file)
    _emit(payload)
    return 1 if payload["issues"] else 0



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
    payload["results"] = {
        "run_dir": str(run_dir),
        "report_schema": str(write_schema_subset(groups["report"], run_dir / "report_schema.yaml")),
        "market_schema": str(write_schema_subset(groups["market_data"], run_dir / "market_schema.yaml")),
        "fragments_dir": str(run_dir / "fragments"),
        "charts_dir": str(run_dir / "charts"),
    }
    Path(payload["results"]["fragments_dir"]).mkdir(parents=True, exist_ok=True)
    Path(payload["results"]["charts_dir"]).mkdir(parents=True, exist_ok=True)
    _emit(payload)
    return 0



def _merge(args: argparse.Namespace) -> int:
    schema_payload = load_schema(args.schema)
    schema = schema_payload["results"].get("schema", {})
    report_payload = _resolve_result_paths(_read_json(args.report_result), schema, Path(args.report_result).parent)
    market_payload = _resolve_result_paths(_read_json(args.market_result), schema, Path(args.market_result).parent)
    merged = merge_child_payloads(schema, report_payload, market_payload)
    issues: list[dict[str, Any]] = [*schema_payload["issues"], *merged["issues"]]
    if not issues:
        required = validate_required_results(schema, merged["results"])
        issues.extend(required["issues"])

    if issues:
        write_stop_files(args.run_dir, report_payload, market_payload, issues)
        _emit({"results": {}, "issues": issues})
        return 1

    payload = finalize_elements(schema, merged["results"], [], args.run_dir)
    _emit(payload)
    return 0



def _artifacts_plan(args: argparse.Namespace) -> int:
    payload = plan_local_artifacts(args.run_dir, title=args.title)
    _emit(payload)
    return 1 if payload["issues"] else 0



def _artifacts_success(args: argparse.Namespace) -> int:
    payload = local_artifacts_success(args.elements_yaml, args.final_docx, args.final_pdf)
    _emit(payload)
    return 1 if payload["issues"] else 0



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



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare and finalize report_generator deterministic artifacts.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_run_dir_parser = subparsers.add_parser("create-run-dir")
    create_run_dir_parser.add_argument("--report-docx", required=True)
    create_run_dir_parser.set_defaults(func=_create_run_dir)

    process_files_parser = subparsers.add_parser("process-files")
    process_files_parser.add_argument("--report-docx", required=True)
    process_files_parser.add_argument("--model-file", default=None)
    process_files_parser.set_defaults(func=_process_files)

    prepare_schema = subparsers.add_parser("prepare-schema")
    prepare_schema.add_argument("--schema", required=True)
    prepare_schema.add_argument("--run-dir", required=True)
    prepare_schema.set_defaults(func=_prepare_schema)

    merge = subparsers.add_parser("merge")
    merge.add_argument("--schema", required=True)
    merge.add_argument("--run-dir", required=True)
    merge.add_argument("--report-result", required=True)
    merge.add_argument("--market-result", required=True)
    merge.set_defaults(func=_merge)

    artifacts_plan = subparsers.add_parser("artifacts-plan")
    artifacts_plan.add_argument("--run-dir", required=True)
    artifacts_plan.add_argument("--title", default=None)
    artifacts_plan.set_defaults(func=_artifacts_plan)

    artifacts_success = subparsers.add_parser("artifacts-success")
    artifacts_success.add_argument("--elements-yaml", required=True)
    artifacts_success.add_argument("--final-docx", required=True)
    artifacts_success.add_argument("--final-pdf", required=True)
    artifacts_success.set_defaults(func=_artifacts_success)

    artifacts_failure = subparsers.add_parser("artifacts-failure")
    artifacts_failure.add_argument("--failed-step", required=True)
    artifacts_failure.add_argument("--reason", required=True)
    artifacts_failure.add_argument("--suggestion", required=True)
    artifacts_failure.add_argument("--elements-yaml")
    artifacts_failure.add_argument("--final-docx")
    artifacts_failure.add_argument("--final-pdf")
    artifacts_failure.set_defaults(func=_artifacts_failure)
    return parser



def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
