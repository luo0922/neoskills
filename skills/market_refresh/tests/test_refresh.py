"""refresh main flow tests."""
from __future__ import annotations

import json
from datetime import date

import yaml

from scripts.market_data import Snapshot
from scripts.refresh import refresh_market_data


def _load_schema(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _load_history(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_full_pipeline_us(tmp_path, mock_yfinance, market_schema_path, history_us_path):
    schema = _load_schema(market_schema_path)
    history = _load_history(history_us_path)
    out = refresh_market_data(schema, "BE", history, tmp_path)

    assert out["issues"] == []
    results = out["results"]
    assert results["data_source"] == "Yahoo Finance"
    assert results["current_price"] == "150.00"
    assert results["market_cap"] == "22.11bn"
    assert results["shares_in_issue"] == "365.99mn"
    assert results["one_year_high"] == "220.00"
    assert results["one_year_low"] == "80.00"
    assert results["current_price_date"] == "28 Apr 2026"
    assert results["report_date"] == "28 Apr 2026"
    assert (tmp_path / "relative_chart.png").exists()
    assert (tmp_path / "recommendation_chart.png").exists()
    assert results["relative_chart"].endswith("relative_chart.png")
    assert results["recommendation_chart"].endswith("recommendation_chart.png")


def test_full_pipeline_hk(tmp_path, mock_yfinance, market_schema_path, history_hk_path):
    schema = _load_schema(market_schema_path)
    history = _load_history(history_hk_path)
    out = refresh_market_data(schema, "3393.HK", history, tmp_path)

    assert out["issues"] == []
    results = out["results"]
    assert (tmp_path / "relative_chart.png").exists()
    assert (tmp_path / "recommendation_chart.png").exists()
    assert results["data_source"] == "Yahoo Finance"


def test_full_pipeline_hk_space_ticker(tmp_path, mock_yfinance, market_schema_path, history_hk_path):
    schema = _load_schema(market_schema_path)
    history = _load_history(history_hk_path)
    out = refresh_market_data(schema, "2507 HK", history, tmp_path)

    assert out["issues"] == []
    results = out["results"]
    assert results["current_price"] == "38.00"
    assert results["current_price_date"] == "29 Apr 2026"
    assert results["data_source"] == "Yahoo Finance"


def test_empty_history_no_issue(tmp_path, mock_yfinance, market_schema_path, history_empty_path):
    schema = _load_schema(market_schema_path)
    history = _load_history(history_empty_path)
    out = refresh_market_data(schema, "BE", history, tmp_path)

    assert out["issues"] == []
    assert (tmp_path / "recommendation_chart.png").exists()


def test_snapshot_failure_returns_top_level_issue(tmp_path, fail_yfinance, market_schema_path):
    schema = _load_schema(market_schema_path)
    out = refresh_market_data(schema, "BE", [], tmp_path)
    assert out["results"] == {}
    assert len(out["issues"]) >= 1
    issue = out["issues"][0]
    assert "problem" in issue and "suggestion" in issue
    assert "field" not in issue


def test_partial_schema_subset(tmp_path, mock_yfinance):
    schema = {
        "current_price": {"type": "string", "source": "market_data", "example": "60.40"},
        "data_source": {"type": "string", "source": "market_data"},
    }
    out = refresh_market_data(schema, "BE", [], tmp_path)
    assert out["issues"] == []
    assert set(out["results"].keys()) == {"current_price", "data_source"}


def test_partial_schema_subset_skips_history_fetch(tmp_path, monkeypatch):
    import scripts.refresh as refresh_mod

    history_calls: list[tuple[str, int]] = []

    monkeypatch.setattr(
        refresh_mod.market_data,
        "fetch_snapshot",
        lambda _ticker: Snapshot(
            current_price=150.0,
            current_price_date=date(2026, 4, 28),
            market_cap=22_110_000_000,
            shares_outstanding=365_990_000,
            fifty_two_week_high=220.0,
            fifty_two_week_low=80.0,
            long_name="Bloom Energy Corporation",
        ),
    )

    def _record_history(ticker: str, period_days: int):
        history_calls.append((ticker, period_days))
        raise AssertionError("history should not be fetched for text-only schema")

    monkeypatch.setattr(refresh_mod.market_data, "fetch_history", _record_history)

    schema = {
        "current_price": {"type": "string", "source": "market_data", "example": "60.40"},
        "data_source": {"type": "string", "source": "market_data"},
    }
    out = refresh_market_data(schema, "BE", [], tmp_path)

    assert out["issues"] == []
    assert out["results"]["current_price"] == "150.00"
    assert history_calls == []


def test_invalid_history_record_writes_issue(tmp_path, mock_yfinance, market_schema_path):
    schema = _load_schema(market_schema_path)
    history = [{"date": "2025-07-25", "rating": "OUTPERFORM"}]  # missing price/target
    out = refresh_market_data(schema, "BE", history, tmp_path)
    assert any(
        i.get("field") == "recommendation_chart" and "history" in i["problem"].lower() or
        i.get("field") == "recommendation_chart" and "推荐" in i["problem"]
        for i in out["issues"]
    )
