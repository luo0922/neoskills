import json
import subprocess
import sys
from pathlib import Path

from scripts.cli import build_parser, main

_SKILL_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = _SKILL_ROOT / "tests" / "fixtures"


def test_cli_uses_convert_pdf_host_by_default():
    parser = build_parser()

    args = parser.parse_args([
        "convert",
        "--input-docx",
        "input.docx",
        "--output-pdf",
        "output.pdf",
    ])

    assert args.host == "http://convert-pdf.opendeip.ai"


def test_cli_missing_input_returns_nonzero_and_visible_error(capsys):
    missing = FIXTURES / "missing.docx"

    exit_code = main(["convert", "--input-docx", str(missing), "--output-pdf", "out.pdf"])

    captured = capsys.readouterr()
    assert exit_code == 1
    payload = json.loads(captured.out)
    assert payload["ok"] is False
    assert "输入文件不存在" in payload["error"]
    assert str(missing) in payload["error"]


def test_cli_invalid_extension_returns_nonzero_and_visible_error(capsys, tmp_path):
    invalid = FIXTURES / "not-word.txt"

    exit_code = main(["convert", "--input-docx", str(invalid), "--output-pdf", str(tmp_path / "out.pdf")])

    captured = capsys.readouterr()
    assert exit_code == 1
    payload = json.loads(captured.out)
    assert payload["ok"] is False
    assert "输入文件扩展名错误" in payload["error"]
    assert ".txt" in payload["error"]


def test_cli_subprocess_stderr_is_utf8_decodable(tmp_path):
    missing = FIXTURES / "missing.docx"

    result = subprocess.run(
        [
            sys.executable,
            "scripts/cli.py",
            "convert",
            "--input-docx",
            str(missing),
            "--output-pdf",
            str(tmp_path / "missing.pdf"),
        ],
        cwd=str(_SKILL_ROOT),
        capture_output=True,
        check=False,
    )

    stdout = result.stdout.decode("utf-8")
    assert result.returncode == 1
    payload = json.loads(stdout)
    assert payload["ok"] is False
    assert "输入文件不存在" in payload["error"]
