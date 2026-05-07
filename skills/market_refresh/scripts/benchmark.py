"""按市场选基准指数。"""
from __future__ import annotations

BENCHMARKS: dict[str, tuple[str, str]] = {
    "us": ("^GSPC", "S&P 500"),
    "hk": ("^HSI", "Hang Seng Index"),
    "cn": ("000001.SS", "SSE Composite"),
}


def for_market(market: str) -> tuple[str, str]:
    """返回 (yfinance ticker, 图例 label)。"""
    if market not in BENCHMARKS:
        raise KeyError(f"unknown market: {market}")
    return BENCHMARKS[market]
