"""Ticker 标准化、市场识别、显示形式。"""
from __future__ import annotations

import re
from typing import Literal

Market = Literal["us", "hk", "cn"]
_HK_SPACE_TICKER_PATTERN = re.compile(r"^(?P<code>\d{4})\s+HK$", re.IGNORECASE)


def normalize(ticker: str) -> str:
    """标准化 ticker 为 yfinance 可识别形式。

    - 去前后空格、大写
    - 4 位纯数字 → `<ticker>.HK`
    - `<code> US` 或 `<code>.US` → `<code>`
    - 其他保留
    """
    t = ticker.strip().upper()
    hk_match = _HK_SPACE_TICKER_PATTERN.fullmatch(t)
    if hk_match is not None:
        return f"{hk_match.group('code')}.HK"
    if t.endswith(" US"):
        t = t[:-3].strip()
    elif t.endswith(".US"):
        t = t[:-3].strip()
    if t.isdigit() and len(t) == 4:
        t = f"{t}.HK"
    return t


def detect_market(ticker: str) -> Market:
    """识别 ticker 所属市场。输入应已经过 normalize。"""
    t = ticker.upper()
    if t.endswith(".HK"):
        return "hk"
    if t.endswith(".SS") or t.endswith(".SZ"):
        return "cn"
    return "us"


def display_form(ticker: str) -> str:
    """图表标题用的 ticker 展示形式。

    `3393.HK` → `3393 HK`
    `BE` → `BE US`
    `600519.SS` → `600519 SS`
    `0700.HK` → `0700 HK`
    """
    t = ticker.upper()
    if t.endswith(".HK"):
        return f"{t[:-3]} HK"
    if t.endswith(".SS"):
        return f"{t[:-3]} SS"
    if t.endswith(".SZ"):
        return f"{t[:-3]} SZ"
    return f"{t} US"
