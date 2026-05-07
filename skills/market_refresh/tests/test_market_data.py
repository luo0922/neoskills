"""market_data tests."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import pytest

from scripts.market_data import MarketDataError, _reset_caches, fetch_history, fetch_snapshot


def test_fetch_snapshot_returns_standard_fields(mock_yfinance):
    snap = fetch_snapshot("BE")
    assert snap.current_price == 150.0
    assert snap.current_price_date == date(2026, 4, 28)
    assert snap.market_cap == 22_110_000_000
    assert snap.shares_outstanding == 365_990_000
    assert snap.fifty_two_week_high == 220.0
    assert snap.fifty_two_week_low == 80.0
    assert snap.long_name == "Bloom Energy Corporation"


def test_fetch_history_returns_close_and_volume(mock_yfinance):
    df = fetch_history("BE", 365)
    assert "Close" in df.columns
    assert "Volume" in df.columns
    assert df.index.tz is None
    assert len(df) > 0


def test_fetch_snapshot_propagates_failure(fail_yfinance):
    with pytest.raises(MarketDataError):
        fetch_snapshot("BE")


def test_fetch_history_reuses_cached_frame(monkeypatch):
    import scripts.market_data as md

    _reset_caches()
    calls = {"ticker": 0, "history": 0}

    class _CountingTicker:
        info = {"currentPrice": 1.0, "regularMarketTime": int(datetime(2026, 4, 28).timestamp())}

        def history(self, start=None, end=None):
            calls["history"] += 1
            return pd.DataFrame(
                {"Close": [1.0, 2.0], "Volume": [10, 20]},
                index=pd.to_datetime(["2026-04-27", "2026-04-28"]),
            )

    class _CountingYF:
        @staticmethod
        def Ticker(_ticker: str):
            calls["ticker"] += 1
            return _CountingTicker()

    monkeypatch.setattr(md, "yf", _CountingYF)

    first = fetch_history("BE", 365)
    second = fetch_history("BE", 365)

    assert first.equals(second)
    assert calls == {"ticker": 1, "history": 1}
