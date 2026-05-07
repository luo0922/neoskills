"""benchmark tests."""
from __future__ import annotations

import pytest

from scripts.benchmark import for_market


def test_us_benchmark():
    assert for_market("us") == ("^GSPC", "S&P 500")


def test_hk_benchmark():
    assert for_market("hk") == ("^HSI", "Hang Seng Index")


def test_cn_benchmark():
    assert for_market("cn") == ("000001.SS", "SSE Composite")


def test_unknown_market_raises():
    with pytest.raises(KeyError):
        for_market("uk")
