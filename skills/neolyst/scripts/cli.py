from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SKILL_ROOT = str(Path(__file__).resolve().parent.parent)
if _SKILL_ROOT not in sys.path:
    sys.path.insert(0, _SKILL_ROOT)

from scripts.connection import get_client, NeedsLoginError
from scripts.report import (
    save_report,
    validate_report,
    submit_report,
    retract_report,
    publish_report,
    reject_report,
    deactivate_report,
)
from scripts.coverage import resolve_coverage, create_coverage, list_coverage_history
from scripts.analyst import (
    resolve_analyst_by_email,
    search_analyst_by_name,
    upsert_analyst,
    set_analyst_active,
)
from scripts.template import resolve_template, upsert_template, reuse_template
from scripts.upload_files import upload_report_files, upload_model_file


def _ok(results: dict[str, Any]) -> str:
    return json.dumps({"ok": True, "results": results}, ensure_ascii=False, default=str)


def _fail(message: str) -> str:
    return json.dumps({"ok": False, "error": message}, ensure_ascii=False)


def _run(handler, args: argparse.Namespace) -> int:
    try:
        client = get_client()
        result = handler(client, args)
        print(_ok(result))
        return 0
    except NeedsLoginError as e:
        print(_fail(str(e)), file=sys.stderr)
        return 1
    except ValueError as e:
        print(_fail(str(e)), file=sys.stderr)
        return 1
    except Exception as e:
        print(_fail(f"{type(e).__name__}: {e}"), file=sys.stderr)
        return 1


def _read_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ── report ────────────────────────────────────────────────────────────────

def _report_save(client, args: argparse.Namespace) -> dict:
    draft = _read_json(args.draft_json)
    return save_report(client, draft)


def _report_validate(client, args: argparse.Namespace) -> dict:
    validate_report(client, args.report_id)
    return {"report_id": args.report_id, "valid": True}


def _report_submit(client, args: argparse.Namespace) -> dict:
    return submit_report(client, args.report_id)


def _report_retract(client, args: argparse.Namespace) -> dict:
    return retract_report(client, args.report_id)


def _report_publish(client, args: argparse.Namespace) -> dict:
    return publish_report(client, args.report_id)


def _report_reject(client, args: argparse.Namespace) -> dict:
    return reject_report(client, args.report_id, args.reason)


def _report_deactivate(client, args: argparse.Namespace) -> dict:
    return deactivate_report(client, args.report_id)


# ── coverage ──────────────────────────────────────────────────────────────

def _coverage_resolve(client, args: argparse.Namespace) -> dict:
    coverage_id = resolve_coverage(client, args.ticker, args.first_analyst_email)
    return {"coverage_id": coverage_id}


def _coverage_create(client, args: argparse.Namespace) -> dict:
    input_data = _read_json(args.input_json)
    coverage_id = create_coverage(client, **input_data)
    return {"coverage_id": coverage_id}


def _coverage_list_history(client, args: argparse.Namespace) -> dict:
    rows = list_coverage_history(client, args.ticker, args.first_analyst_email)
    return {"reports": rows}


# ── analyst ───────────────────────────────────────────────────────────────

def _analyst_resolve_by_email(client, args: argparse.Namespace) -> dict:
    return resolve_analyst_by_email(client, args.email)


def _analyst_search_by_name(client, args: argparse.Namespace) -> dict:
    rows = search_analyst_by_name(client, args.name)
    return {"analysts": rows}


def _analyst_upsert(client, args: argparse.Namespace) -> dict:
    input_data = _read_json(args.input_json)
    return upsert_analyst(client, **input_data)


def _analyst_set_active(client, args: argparse.Namespace) -> dict:
    return set_analyst_active(client, args.email, args.is_active == "true")


# ── template ──────────────────────────────────────────────────────────────

def _template_resolve(client, args: argparse.Namespace) -> dict:
    return resolve_template(client, args.report_type, args.language, args.dest_dir)


def _template_upsert(client, args: argparse.Namespace) -> dict:
    upsert_template(client, args.report_type, args.language, args.template_path, args.schema_path)
    return {"report_type": args.report_type, "language": args.language}


def _template_reuse(client, args: argparse.Namespace) -> dict:
    reuse_template(client, args.report_type, args.language, args.same_as)
    return {"report_type": args.report_type, "language": args.language, "same_as": args.same_as}


# ── exec ──────────────────────────────────────────────────────────────────

def _exec(client, args: argparse.Namespace) -> dict:
    scope: dict[str, Any] = {"client": client}
    exec(args.expr, scope, scope)
    result = scope.get("result")
    if result is None:
        return {}
    if hasattr(result, "data"):
        return {"rows": result.data}
    if isinstance(result, dict):
        return result
    if isinstance(result, list):
        return {"rows": result}
    return {"result": result}


# ── file ──────────────────────────────────────────────────────────────────

def _file_download(client, args: argparse.Namespace) -> dict:
    from scripts.storage import download
    download(client, args.storage_path, args.local_path)
    return {"storage_path": args.storage_path, "local_path": args.local_path}


def _file_upload(client, args: argparse.Namespace) -> dict:
    from scripts.storage import upload
    upload(client, args.storage_path, args.local_path)
    return {"storage_path": args.storage_path, "local_path": args.local_path}


# ── upload ────────────────────────────────────────────────────────────────

def _upload_report_files(client, args: argparse.Namespace) -> dict:
    return upload_report_files(client, args.report_id, args.report_file, args.pdf_file)


def _upload_model_file(client, args: argparse.Namespace) -> dict:
    return upload_model_file(client, args.report_id, args.model_file)


# ── parser ────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Neolyst 数据库 CLI 入口")
    sub = parser.add_subparsers(dest="command", required=True)

    # --- report ---
    report_save = sub.add_parser("report-save")
    report_save.add_argument("--draft-json", required=True)
    report_save.set_defaults(func=_report_save)

    report_validate = sub.add_parser("report-validate")
    report_validate.add_argument("--report-id", required=True)
    report_validate.set_defaults(func=_report_validate)

    report_submit = sub.add_parser("report-submit")
    report_submit.add_argument("--report-id", required=True)
    report_submit.set_defaults(func=_report_submit)

    report_retract = sub.add_parser("report-retract")
    report_retract.add_argument("--report-id", required=True)
    report_retract.set_defaults(func=_report_retract)

    report_publish = sub.add_parser("report-publish")
    report_publish.add_argument("--report-id", required=True)
    report_publish.set_defaults(func=_report_publish)

    report_reject = sub.add_parser("report-reject")
    report_reject.add_argument("--report-id", required=True)
    report_reject.add_argument("--reason", required=True)
    report_reject.set_defaults(func=_report_reject)

    report_deactivate = sub.add_parser("report-deactivate")
    report_deactivate.add_argument("--report-id", required=True)
    report_deactivate.set_defaults(func=_report_deactivate)

    # --- coverage ---
    coverage_resolve = sub.add_parser("coverage-resolve")
    coverage_resolve.add_argument("--ticker", required=True)
    coverage_resolve.add_argument("--first-analyst-email", required=True)
    coverage_resolve.set_defaults(func=_coverage_resolve)

    coverage_create = sub.add_parser("coverage-create")
    coverage_create.add_argument("--input-json", required=True)
    coverage_create.set_defaults(func=_coverage_create)

    coverage_history = sub.add_parser("coverage-list-history")
    coverage_history.add_argument("--ticker", required=True)
    coverage_history.add_argument("--first-analyst-email", required=True)
    coverage_history.set_defaults(func=_coverage_list_history)

    # --- analyst ---
    analyst_email = sub.add_parser("analyst-resolve-by-email")
    analyst_email.add_argument("--email", required=True)
    analyst_email.set_defaults(func=_analyst_resolve_by_email)

    analyst_name = sub.add_parser("analyst-search-by-name")
    analyst_name.add_argument("--name", required=True)
    analyst_name.set_defaults(func=_analyst_search_by_name)

    analyst_upsert = sub.add_parser("analyst-upsert")
    analyst_upsert.add_argument("--input-json", required=True)
    analyst_upsert.set_defaults(func=_analyst_upsert)

    analyst_active = sub.add_parser("analyst-set-active")
    analyst_active.add_argument("--email", required=True)
    analyst_active.add_argument("--is-active", required=True, choices=["true", "false"])
    analyst_active.set_defaults(func=_analyst_set_active)

    # --- template ---
    template_resolve = sub.add_parser("template-resolve")
    template_resolve.add_argument("--report-type", required=True)
    template_resolve.add_argument("--language", required=True)
    template_resolve.add_argument("--dest-dir", default=".")
    template_resolve.set_defaults(func=_template_resolve)

    template_upsert = sub.add_parser("template-upsert")
    template_upsert.add_argument("--report-type", required=True)
    template_upsert.add_argument("--language", required=True)
    template_upsert.add_argument("--template-path", required=True)
    template_upsert.add_argument("--schema-path", default=None)
    template_upsert.set_defaults(func=_template_upsert)

    template_reuse = sub.add_parser("template-reuse")
    template_reuse.add_argument("--report-type", required=True)
    template_reuse.add_argument("--language", required=True)
    template_reuse.add_argument("--same-as", required=True)
    template_reuse.set_defaults(func=_template_reuse)

    # --- exec ---
    exec_cmd = sub.add_parser("exec")
    exec_cmd.add_argument("expr", help="Python expression with 'client' in scope")
    exec_cmd.set_defaults(func=_exec)

    # --- file ---
    file_dl = sub.add_parser("file-download")
    file_dl.add_argument("--storage-path", required=True)
    file_dl.add_argument("--local-path", required=True)
    file_dl.set_defaults(func=_file_download)

    file_ul = sub.add_parser("file-upload")
    file_ul.add_argument("--storage-path", required=True)
    file_ul.add_argument("--local-path", required=True)
    file_ul.set_defaults(func=_file_upload)

    # --- upload ---
    upload_rf = sub.add_parser("upload-report-files")
    upload_rf.add_argument("--report-id", required=True)
    upload_rf.add_argument("--report-file", required=True)
    upload_rf.add_argument("--pdf-file", required=True)
    upload_rf.set_defaults(func=_upload_report_files)

    upload_mf = sub.add_parser("upload-model-file")
    upload_mf.add_argument("--report-id", required=True)
    upload_mf.add_argument("--model-file", required=True)
    upload_mf.set_defaults(func=_upload_model_file)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return _run(args.func, args)


if __name__ == "__main__":
    raise SystemExit(main())
