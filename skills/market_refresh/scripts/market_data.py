"""yfinance 抽象层。返回标准化的快照和历史 DataFrame。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pandas as pd
import yfinance as yf

_TICKER_CACHE: dict[tuple[int, str], object] = {}
_HISTORY_CACHE: dict[tuple[int, str, int, date], pd.DataFrame] = {}


class MarketDataError(Exception):
    """市场数据拉取失败。"""


@dataclass
class Snapshot:
    current_price: float
    current_price_date: date
    market_cap: float | None
    shares_outstanding: float | None
    fifty_two_week_high: float | None
    fifty_two_week_low: float | None
    long_name: str | None


def fetch_snapshot(ticker: str) -> Snapshot:
    """拉取当前市场快照。

    `current_price_date` 优先使用 `regularMarketTime`，否则用 `info` 中
    `regularMarketTime` 转换日期，再否则取最近一天历史的日期。
    """
    try:
        info = _get_ticker(ticker).info
    except Exception as exc:  # pragma: no cover - 网络/解析失败统一收口
        raise MarketDataError(f"failed to fetch info for {ticker}: {exc}") from exc

    if not info or info.get("regularMarketPrice") is None and info.get("currentPrice") is None:
        raise MarketDataError(f"no market data for {ticker}")

    price = info.get("currentPrice")
    if price is None:
        price = info.get("regularMarketPrice")
    if price is None:
        raise MarketDataError(f"missing current price for {ticker}")

    ts = info.get("regularMarketTime")
    if isinstance(ts, (int, float)) and ts > 0:
        snap_date = datetime.fromtimestamp(ts).date()
    else:
        snap_date = date.today()

    return Snapshot(
        current_price=float(price),
        current_price_date=snap_date,
        market_cap=_optional_float(info.get("marketCap")),
        shares_outstanding=_optional_float(info.get("sharesOutstanding")),
        fifty_two_week_high=_optional_float(info.get("fiftyTwoWeekHigh")),
        fifty_two_week_low=_optional_float(info.get("fiftyTwoWeekLow")),
        long_name=info.get("longName") or info.get("shortName"),
    )


def fetch_history(ticker: str, period_days: int) -> pd.DataFrame:
    """拉取历史日线，返回带 `Date / Close / Volume` 列、tz-naive 索引的 DataFrame。"""
    cache_key = (id(yf), ticker, period_days, date.today())
    cached = _HISTORY_CACHE.get(cache_key)
    if cached is not None:
        return cached

    end = datetime.now()
    start = end - timedelta(days=period_days)
    try:
        df = _get_ticker(ticker).history(start=start, end=end)
    except Exception as exc:  # pragma: no cover
        raise MarketDataError(f"failed to fetch history for {ticker}: {exc}") from exc

    if df is None or df.empty:
        raise MarketDataError(f"empty history for {ticker}")

    if df.index.tz is not None:
        df = df.copy()
        df.index = df.index.tz_localize(None)

    cols = [c for c in ("Close", "Volume") if c in df.columns]
    if "Close" not in cols:
        raise MarketDataError(f"history missing Close column for {ticker}")
    result = df[cols]
    _HISTORY_CACHE[cache_key] = result
    return result


def _get_ticker(ticker: str):
    cache_key = (id(yf), ticker)
    cached = _TICKER_CACHE.get(cache_key)
    if cached is not None:
        return cached
    stock = yf.Ticker(ticker)
    _TICKER_CACHE[cache_key] = stock
    return stock


def _reset_caches() -> None:
    _TICKER_CACHE.clear()
    _HISTORY_CACHE.clear()


def _optional_float(v) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
