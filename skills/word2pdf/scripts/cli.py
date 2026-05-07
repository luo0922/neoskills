import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

_SKILL_ROOT = str(Path(__file__).resolve().parent.parent)
if _SKILL_ROOT not in sys.path:
    sys.path.insert(0, _SKILL_ROOT)

from scripts.client import DEFAULT_HOST, Word2PdfError, convert_word_to_pdf


def _ok(results: dict) -> str:
    return json.dumps({"ok": True, "results": results}, ensure_ascii=False)


def _fail(error: str) -> str:
    return json.dumps({"ok": False, "error": error}, ensure_ascii=False)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="通过 HTTP 服务把 Word 文件转成 PDF")
    subparsers = parser.add_subparsers(dest="command")

    convert = subparsers.add_parser("convert", help="转换 Word 文件为 PDF")
    convert.add_argument("--input-docx", required=True, help="输入 .doc 或 .docx 文件")
    output_group = convert.add_mutually_exclusive_group(required=True)
    output_group.add_argument("--output-pdf", help="输出 PDF 文件路径")
    output_group.add_argument("-o", "--output", help="输出 PDF 文件路径或输出目录")
    convert.add_argument("--host", default=DEFAULT_HOST, help=f"转换服务地址，默认: {DEFAULT_HOST}")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "convert":
        parser.print_help(sys.stderr)
        return 1

    output = args.output_pdf or args.output
    try:
        pdf_path = convert_word_to_pdf(args.input_docx, output, host=args.host)
    except Word2PdfError as exc:
        print(_fail(str(exc)))
        return 1

    print(_ok({"pdf_path": str(pdf_path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
