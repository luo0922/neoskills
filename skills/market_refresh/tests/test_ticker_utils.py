"""ticker_utils tests."""
from __future__ import annotations

import pytest

from scripts.ticker_utils import detect_market, display_form, normalize


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("3393", "3393.HK"),
        ("2507 HK", "2507.HK"),
        ("2507 hk", "2507.HK"),
        ("3393.hk", "3393.HK"),
        (" 3393.HK ", "3393.HK"),
        ("BE US", "BE"),
        ("BE.US", "BE"),
        ("BE", "BE"),
        ("600519.SS", "600519.SS"),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize(
    "ticker, market",
    [
        ("3393.HK", "hk"),
        ("0700.HK", "hk"),
        ("BE", "us"),
        ("AAPL", "us"),
        ("600519.SS", "cn"),
        ("000001.SZ", "cn"),
    ],
)
def test_detect_market(ticker, market):
    assert detect_market(ticker) == market


@pytest.mark.parametrize(
    "ticker, expected",
    [
        ("3393.HK", "3393 HK"),
        ("BE", "BE US"),
        ("600519.SS", "600519 SS"),
        ("000001.SZ", "000001 SZ"),
    ],
)
def test_display_form(ticker, expected):
    assert display_form(ticker) == expected
