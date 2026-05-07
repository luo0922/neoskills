"""recommendation_chart smoke tests."""
from __future__ import annotations

from datetime import datetime

from scripts import recommendation_chart
from scripts.market_data import fetch_history


def _recs():
    return [
        {
            "seq": 1,
            "date": datetime(2025, 7, 25),
            "rating": "OUTPERFORM",
            "price": 9.49,
            "target": 10.00,
        },
        {
            "seq": 2,
            "date": datetime(2025, 10, 25),
            "rating": "NEUTRAL",
            "price": 12.86,
            "target": 15.00,
        },
    ]


def test_render_with_recs(tmp_path, mock_yfinance):
    stock = fetch_history("3393.HK", 365 * 3 + 7)
    out = tmp_path / "rec_chart.png"
    recommendation_chart.render(stock, _recs(), "Wasion Holdings - 3393 HK", out)
    assert out.exists()
    assert out.stat().st_size > 1000


def test_render_without_recs(tmp_path, mock_yfinance):
    stock = fetch_history("BE", 365 * 3 + 7)
    out = tmp_path / "rec_chart_empty.png"
    recommendation_chart.render(stock, [], "Bloom Energy Corporation - BE US", out)
    assert out.exists()
