"""CLI 入口测试 — 覆盖 help、解析、错误路径和正常调用路径。"""

import json
import os
import sys
from io import StringIO
from pathlib import Path
from unittest import mock

import pytest

skill_root = Path(__file__).parent.parent
if str(skill_root) not in sys.path and str(Path.cwd().resolve()).startswith(str(skill_root.resolve())):
    sys.path.insert(0, str(skill_root))

from scripts.cli import build_parser, main


# 覆盖 conftest 中的 autouse fixture，CLI 测试不需要 Supabase 连接
@pytest.fixture(scope="session", autouse=True)
def ensure_buckets():
    pass


# ── help / 解析 ───────────────────────────────────────────────────────────

def test_help_main():
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["--help"])
    assert exc.value.code == 0


@pytest.mark.parametrize("cmd", [
    "report-save", "report-validate", "report-submit", "report-retract",
    "report-publish", "report-reject", "report-deactivate",
    "coverage-resolve", "coverage-create", "coverage-list-history",
    "analyst-resolve-by-email", "analyst-search-by-name",
    "analyst-upsert", "analyst-set-active",
    "template-resolve", "template-upsert", "template-reuse",
    "upload-report-files", "upload-model-file",
    "exec", "file-download", "file-upload",
])
def test_subcommand_help(cmd: str):
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args([cmd, "--help"])
    assert exc.value.code == 0


def test_all_subcommands_registered():
    parser = build_parser()
    # argparse 的 _subparsers._group_actions[0].choices 包含所有子命令
    subparsers_action = next(a for a in parser._actions if a.dest == "command")
    choices = list(subparsers_action.choices.keys())
    assert "report-save" in choices
    assert "coverage-resolve" in choices
    assert "analyst-resolve-by-email" in choices
    assert "template-resolve" in choices
    assert "upload-report-files" in choices
    assert len(choices) == 22


# ── 缺少参数 ──────────────────────────────────────────────────────────────

def test_missing_required_arg():
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["report-save"])
    assert exc.value.code != 0


def test_is_active_invalid():
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args([
            "analyst-set-active", "--email", "a@b.com", "--is-active", "maybe",
        ])
    assert exc.value.code != 0


def test_is_active_valid():
    args = build_parser().parse_args([
        "analyst-set-active", "--email", "a@b.com", "--is-active", "true",
    ])
    assert args.is_active == "true"


# ── 输出格式 ──────────────────────────────────────────────────────────────

def test_no_credentials_returns_error():
    """无凭据时 main() 返回 1，stderr 含 JSON 错误。"""
    old_stderr = sys.stderr
    sys.stderr = StringIO()
    try:
        # 清除可能由 conftest 设置的环境变量
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEOLYST_URL", None)
            os.environ.pop("NEOLYST_ANON_KEY", None)
            exit_code = main(["report-save", "--draft-json", "/nonexistent/nope.json"])
    finally:
        sys.stderr = old_stderr

    assert exit_code == 1


def test_nonexistent_json_file_returns_error():
    """--draft-json 指向不存在的文件时返回错误。"""
    old_stderr = sys.stderr
    sys.stderr = StringIO()
    try:
        exit_code = main(["report-save", "--draft-json", "/tmp/_neolyst_cli_nonexistent.json"])
    finally:
        sys.stderr = old_stderr

    assert exit_code == 1


# ── import ────────────────────────────────────────────────────────────────

def test_cli_importable():
    parser = build_parser()
    assert parser is not None
    assert parser.description is not None


# ── exec ────────────────────────────────────────────────────────────────────

def _mock_get_client(return_value=None):
    """构建 mock client，用于 exec 测试。"""
    mock_client = mock.MagicMock()
    if return_value is not None:
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = return_value
    return mock_client


def test_exec_single_line_expr():
    """exec 单行赋值 result，返回 .data。"""
    mock_client = _mock_get_client()
    mock_resp = mock.MagicMock()
    mock_resp.data = [{"report_type": "company", "name": "个股"}]
    mock_client.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = mock_resp

    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=mock_client):
            exit_code = main(["exec", 'result = client.table("report_type").select("*").eq("is_active", True).order("sort").execute()'])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"]["rows"] == [{"report_type": "company", "name": "个股"}]


def test_exec_multiline():
    """exec 多行代码，通过 result 返回 dict。"""
    mock_client = _mock_get_client()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=mock_client):
            exit_code = main(["exec", 'x = 1\nresult = {"value": x + 1}'])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"] == {"value": 2}


def test_exec_multiline_function_scope():
    """exec 多行代码中函数可读取同一作用域变量。"""
    mock_client = _mock_get_client()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=mock_client):
            exit_code = main(["exec", 'x = 1\ndef add_one():\n    return x + 1\nresult = {"value": add_one()}'])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"] == {"value": 2}


def test_exec_no_result_returns_empty():
    """exec 不设置 result 时返回空 dict。"""
    mock_client = _mock_get_client()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=mock_client):
            exit_code = main(["exec", 'x = 42'])
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"] == {}


def test_exec_syntax_error():
    """exec 语法错误时返回 1。"""
    old_stderr = sys.stderr
    sys.stderr = StringIO()
    try:
        exit_code = main(["exec", 'result = ???'])
    finally:
        sys.stderr = old_stderr

    assert exit_code == 1


# ── file-download / file-upload ─────────────────────────────────────────────

def test_file_download_calls_storage():
    """file-download 调用 storage.download。"""
    mock_client = mock.MagicMock()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=mock_client):
            with mock.patch("scripts.storage.download") as mock_dl:
                exit_code = main(["file-download", "--storage-path", "reports/abc/report.docx", "--local-path", "./out.docx"])
                mock_dl.assert_called_once_with(mock_client, "reports/abc/report.docx", "./out.docx")
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"]["storage_path"] == "reports/abc/report.docx"


def test_file_upload_calls_storage():
    """file-upload 调用 storage.upload。"""
    mock_client = mock.MagicMock()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        with mock.patch("scripts.cli.get_client", return_value=mock_client):
            with mock.patch("scripts.storage.upload") as mock_ul:
                exit_code = main(["file-upload", "--storage-path", "reports/abc/report.docx", "--local-path", "./in.docx"])
                mock_ul.assert_called_once_with(mock_client, "reports/abc/report.docx", "./in.docx")
    finally:
        output = sys.stdout.getvalue()
        sys.stdout = old_stdout

    assert exit_code == 0
    data = json.loads(output)
    assert data["ok"] is True
    assert data["results"]["storage_path"] == "reports/abc/report.docx"


def test_file_download_missing_arg():
    """file-download 缺少参数时返回错误。"""
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["file-download"])
    assert exc.value.code != 0
