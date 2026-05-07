"""Shared test fixtures.

All yfinance interactions are mocked. Network access is not required.
"""
from __future__ import annotations

import math
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

SKILL_ROOT = Path(__file__).resolve().parent.parent
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def market_schema_path() -> Path:
    return FIXTURES / "market_schema.yaml"


@pytest.fixture
def history_us_path() -> Path:
    return FIXTURES / "history_us.json"


@pytest.fixture
def history_hk_path() -> Path:
    return FIXTURES / "history_hk.json"


@pytest.fixture
def history_empty_path() -> Path:
    return FIXTURES / "history_empty.json"


def _make_history_df(days: int = 250, start_close: float = 100.0) -> pd.DataFrame:
    """Build a deterministic fake yfinance history DataFrame."""
    end = datetime(2026, 4, 28)
    dates = pd.date_range(end=end, periods=days, freq="B")  # business days
    close = []
    v = start_close
    for i in range(days):
        v += math.sin(i / 10) * 1.0 + 0.05
        close.append(max(1.0, v))
    df = pd.DataFrame(
        {"Close": close, "Volume": [1_000_000 + i * 1000 for i in range(days)]},
        index=dates,
    )
    return df


_INFO_MAP = {
    "BE": {
        "currentPrice": 150.0,
        "regularMarketTime": int(datetime(2026, 4, 28).timestamp()),
        "marketCap": 22_110_000_000,
        "sharesOutstanding": 365_990_000,
        "fiftyTwoWeekHigh": 220.0,
        "fiftyTwoWeekLow": 80.0,
        "longName": "Bloom Energy Corporation",
    },
    "3393.HK": {
        "currentPrice": 30.0,
        "regularMarketTime": int(datetime(2026, 4, 28).timestamp()),
        "marketCap": 5_000_000_000,
        "sharesOutstanding": 1_000_000_000,
        "fiftyTwoWeekHigh": 35.0,
        "fiftyTwoWeekLow": 10.0,
        "longName": "Wasion Holdings",
    },
    "2507.HK": {
        "currentPrice": 38.0,
        "regularMarketTime": int(datetime(2026, 4, 29).timestamp()),
        "marketCap": 12_000_000_000,
        "sharesOutstanding": 315_000_000,
        "fiftyTwoWeekHigh": 45.0,
        "fiftyTwoWeekLow": 18.0,
        "longName": "Cirrus Aircraft",
    },
    "600519.SS": {
        "currentPrice": 1500.0,
        "regularMarketTime": int(datetime(2026, 4, 28).timestamp()),
        "marketCap": 1_900_000_000_000,
        "sharesOutstanding": 1_256_000_000,
        "fiftyTwoWeekHigh": 1800.0,
        "fiftyTwoWeekLow": 1200.0,
        "longName": "Kweichow Moutai",
    },
}

_BENCHMARK_INFO = {
    "currentPrice": 4500.0,
    "regularMarketTime": int(datetime(2026, 4, 28).timestamp()),
    "marketCap": None,
    "sharesOutstanding": None,
    "fiftyTwoWeekHigh": None,
    "fiftyTwoWeekLow": None,
    "longName": None,
}


class _FakeTicker:
    def __init__(self, ticker: str):
        self.ticker_str = ticker
        self.info = _INFO_MAP.get(ticker, _BENCHMARK_INFO)

    def history(self, start=None, end=None):
        if start is None or end is None:
            days = 30
        else:
            days = max(20, (end - start).days)
        if self.ticker_str.startswith("^") or self.ticker_str.startswith("000001"):
            return _make_history_df(days=days, start_close=4500.0)
        return _make_history_df(days=days, start_close=100.0)


@pytest.fixture
def mock_yfinance(monkeypatch):
    """Replace yfinance.Ticker inside scripts.market_data with a deterministic fake."""
    import scripts.market_data as md

    md._reset_caches()
    fake_module = type("FakeYF", (), {"Ticker": _FakeTicker})
    monkeypatch.setattr(md, "yf", fake_module)
    return _FakeTicker


@pytest.fixture
def fail_yfinance(monkeypatch):
    """Make every yfinance.Ticker(...).info raise."""
    import scripts.market_data as md

    md._reset_caches()

    class _Fail:
        def __init__(self, *_a, **_k):
            raise RuntimeError("network unavailable")

    fake_module = type("FailYF", (), {"Ticker": _Fail})
    monkeypatch.setattr(md, "yf", fake_module)
    return _Fail
