"""market_refresh CLI 入口。

输出格式：
- 成功且无 issues：{"ok": true, "results": {...}, "issues": []}，exit 0
- 有 issues：     {"ok": false, "results": {...}, "issues": [...]}，exit 1
- 异常：          {"ok": false, "error": "..."}，exit 1

首次使用：在 skill 根目录运行 `uv sync`。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml  # noqa: E402

from scripts.refresh import refresh_market_data  # noqa: E402


def _read_schema(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        if path.suffix.lower() in {".yaml", ".yml"}:
            data = yaml.safe_load(f)
        else:
            data = json.load(f)
    return data or {}


def _read_history(path: Path | None) -> list[dict]:
    if path is None:
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return data or []


def cmd_refresh(args: argparse.Namespace) -> int:
    try:
        schema = _read_schema(Path(args.schema))
        history = _read_history(Path(args.history_json) if args.history_json else None)
        report_date = (
            datetime.strptime(args.report_date, "%Y-%m-%d").date()
            if args.report_date
            else None
        )
        payload = refresh_market_data(
            schema,
            args.ticker,
            history,
            Path(args.output_dir),
            report_date=report_date,
        )
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1

    issues = payload.get("issues", [])
    print(json.dumps(
        {
            "ok": not issues,
            "results": payload.get("results", {}),
            "issues": issues,
        },
        ensure_ascii=False,
    ))
    return 0 if not issues else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Refresh source: market_data fields.")
    sub = parser.add_subparsers(dest="command", required=True)

    refresh = sub.add_parser("refresh", help="Generate market_data results for a ticker.")
    refresh.add_argument("--schema", required=True, help="market_data schema 子集（yaml 或 json）")
    refresh.add_argument("--ticker", required=True, help="股票 ticker（标准化前的形式）")
    refresh.add_argument("--output-dir", required=True, help="图片输出目录")
    refresh.add_argument("--history-json", help="历史推荐数据 JSON 文件路径，可选")
    refresh.add_argument("--report-date", help="报告日期 YYYY-MM-DD，未传则使用快照日期")
    refresh.set_defaults(func=cmd_refresh)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
