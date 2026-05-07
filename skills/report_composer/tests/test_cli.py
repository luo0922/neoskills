from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import write_docx, write_yaml
from scripts.cli import build_parser, main

_SKILL_ROOT = Path(__file__).resolve().parent.parent


def _run_main(argv: list[str]) -> tuple[int, dict]:
    import io
    old_stdout = sys.stdout
    sys.stdout = buf = io.StringIO()
    try:
        code = main(argv)
    finally:
        sys.stdout = old_stdout
    return code, json.loads(buf.getvalue())


def test_help():
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["--help"])
    assert exc.value.code == 0


def test_missing_subcommand():
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args([])
    assert exc.value.code != 0


def test_compose_requires_four_args():
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["compose"])
    assert exc.value.code != 0


def test_compose_success(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Title", "{{ ticker }}"])
    schema = write_yaml(tmp_path / "schema.yaml", {"ticker": {"type": "string"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"ticker": "2507 HK"})
    output = tmp_path / "output.docx"

    code, payload = _run_main([
        "compose",
        "--template", str(template),
        "--schema", str(schema),
        "--elements", str(elements),
        "--output", str(output),
    ])

    assert code == 0
    assert payload["ok"] is True
    assert payload["results"]["output_docx"] == str(output)
    assert output.exists()


def test_compose_missing_template(tmp_path):
    schema = write_yaml(tmp_path / "schema.yaml", {"ticker": {"type": "string"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"ticker": "2507 HK"})

    code, payload = _run_main([
        "compose",
        "--template", str(tmp_path / "nonexistent.docx"),
        "--schema", str(schema),
        "--elements", str(elements),
        "--output", str(tmp_path / "output.docx"),
    ])

    assert code == 1
    assert payload["ok"] is False
    assert "template.docx 不存在" in payload["error"]


def test_cli_subprocess_help():
    result = subprocess.run(
        [sys.executable, "scripts/cli.py", "--help"],
        cwd=str(_SKILL_ROOT),
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
    assert "compose" in result.stdout
    assert "validate-output" in result.stdout
