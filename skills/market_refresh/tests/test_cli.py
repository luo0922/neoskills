"""CLI tests. Invoke cli.main() in-process so the yfinance mock applies."""
from __future__ import annotations

import json

from scripts.cli import main


def test_cli_refresh_success(mock_yfinance, tmp_path, capsys, market_schema_path, history_us_path):
    code = main([
        "refresh",
        "--schema", str(market_schema_path),
        "--ticker", "BE",
        "--output-dir", str(tmp_path),
        "--history-json", str(history_us_path),
    ])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == 0
    assert payload["ok"] is True
    assert payload["issues"] == []
    results = payload["results"]
    assert results["data_source"] == "Yahoo Finance"
    assert (tmp_path / "relative_chart.png").exists()
    assert (tmp_path / "recommendation_chart.png").exists()


def test_cli_refresh_with_explicit_report_date(
    mock_yfinance, tmp_path, capsys, market_schema_path, history_empty_path
):
    code = main([
        "refresh",
        "--schema", str(market_schema_path),
        "--ticker", "BE",
        "--output-dir", str(tmp_path),
        "--history-json", str(history_empty_path),
        "--report-date", "2025-10-21",
    ])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == 0
    assert payload["results"]["report_date"] == "21 Oct 2025"


def test_cli_failure_returns_exit_1(fail_yfinance, tmp_path, capsys, market_schema_path):
    code = main([
        "refresh",
        "--schema", str(market_schema_path),
        "--ticker", "BE",
        "--output-dir", str(tmp_path),
    ])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == 1
    assert payload["ok"] is False
    assert payload["issues"]
