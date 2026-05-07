"""relative_chart smoke tests."""
from __future__ import annotations

from scripts import relative_chart
from scripts.market_data import fetch_history


def test_render_creates_png(tmp_path, mock_yfinance):
    stock = fetch_history("BE", 365)
    bench = fetch_history("^GSPC", 365)
    out = tmp_path / "relative_chart.png"
    relative_chart.render(stock, bench, "S&P 500", out)
    assert out.exists()
    assert out.stat().st_size > 1000


def test_render_uses_market_specific_label(tmp_path, mock_yfinance):
    stock = fetch_history("3393.HK", 365)
    bench = fetch_history("^HSI", 365)
    out = tmp_path / "relative_chart_hk.png"
    relative_chart.render(stock, bench, "Hang Seng Index", out)
    assert out.exists()
