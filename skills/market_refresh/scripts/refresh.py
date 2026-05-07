"""market_refresh 主流程：编排数据拉取、格式化和图表生成。"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from scripts import (
    benchmark,
    market_data,
    recommendation_chart,
    relative_chart,
    ticker_utils,
)
from scripts.formatting import format_date_by_example, format_number_by_example
from scripts.market_data import MarketDataError, Snapshot

DATA_SOURCE_LABEL = "Yahoo Finance"
HISTORY_1Y_DAYS = 365
HISTORY_3Y_DAYS = 365 * 3 + 7


class _FieldError(Exception):
    """字段级生成失败，会被收集为 issue。"""

    def __init__(self, problem: str, suggestion: str):
        super().__init__(problem)
        self.suggestion = suggestion


def refresh_market_data(
    market_schema: dict[str, dict],
    ticker: str,
    history: list[dict],
    output_dir: Path,
    report_date: date | None = None,
) -> dict:
    """生成 source: market_data 字段的 results 和 issues。"""
    results: dict[str, Any] = {}
    issues: list[dict] = []

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    norm_ticker = ticker_utils.normalize(ticker)
    market = ticker_utils.detect_market(norm_ticker)
    bench_ticker, bench_label = benchmark.for_market(market)
    needs_relative_chart = "relative_chart" in market_schema
    needs_recommendation_chart = "recommendation_chart" in market_schema

    snapshot: Snapshot | None = None
    try:
        snapshot = market_data.fetch_snapshot(norm_ticker)
    except MarketDataError as exc:
        issues.append({
            "problem": f"无法获取 {norm_ticker} 的市场快照：{exc}",
            "suggestion": "请检查 ticker 是否正确，或稍后重试",
        })
        return {"results": results, "issues": issues}

    stock_1y = None
    bench_1y = None
    stock_3y = None
    if needs_relative_chart:
        stock_1y = _try_fetch_history(norm_ticker, HISTORY_1Y_DAYS, "relative_chart", issues)
        bench_1y = _try_fetch_history(bench_ticker, HISTORY_1Y_DAYS, "relative_chart", issues, label=bench_label)
    if needs_recommendation_chart:
        stock_3y = _try_fetch_history(norm_ticker, HISTORY_3Y_DAYS, "recommendation_chart", issues)

    recs = _normalize_recommendations(history, issues)

    if report_date is None:
        report_date = snapshot.current_price_date

    chart_title = _build_title(snapshot.long_name, ticker_utils.display_form(norm_ticker))

    for field_name, spec in market_schema.items():
        try:
            value = _make_field_value(
                field_name=field_name,
                spec=spec,
                snapshot=snapshot,
                stock_1y=stock_1y,
                bench_1y=bench_1y,
                bench_label=bench_label,
                stock_3y=stock_3y,
                recs=recs,
                chart_title=chart_title,
                output_dir=output_dir,
                report_date=report_date,
            )
            if value is not None:
                results[field_name] = value
        except _FieldError as exc:
            issues.append({
                "field": field_name,
                "problem": str(exc),
                "suggestion": exc.suggestion,
            })

    return {"results": results, "issues": issues}


def _try_fetch_history(
    ticker: str,
    days: int,
    associated_field: str,
    issues: list[dict],
    label: str | None = None,
):
    try:
        return market_data.fetch_history(ticker, days)
    except MarketDataError as exc:
        what = label or ticker
        issues.append({
            "field": associated_field,
            "problem": f"无法获取 {what} 的历史行情：{exc}",
            "suggestion": "请稍后重试或确认 ticker 与时间范围",
        })
        return None


def _normalize_recommendations(history: list[dict], issues: list[dict]) -> list[dict]:
    """把外部历史推荐数据转为图表用的标准结构。"""
    recs: list[dict] = []
    if not history:
        return recs
    for i, raw in enumerate(history):
        try:
            rec_date = _parse_date(raw["date"])
            recs.append({
                "seq": i + 1,
                "date": datetime(rec_date.year, rec_date.month, rec_date.day),
                "rating": str(raw["rating"]),
                "price": float(raw["price"]),
                "target": float(raw["target"]),
            })
        except (KeyError, TypeError, ValueError) as exc:
            issues.append({
                "field": "recommendation_chart",
                "problem": f"历史推荐第 {i + 1} 条记录无效：{exc}",
                "suggestion": "请确认 history 每条包含 date / rating / price / target 字段",
            })
    return recs


def _parse_date(value: str | date) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def _build_title(long_name: str | None, display: str) -> str:
    if long_name:
        return f"{long_name} - {display}"
    return display


def _make_field_value(
    field_name: str,
    spec: dict,
    snapshot: Snapshot,
    stock_1y,
    bench_1y,
    bench_label: str,
    stock_3y,
    recs: list[dict],
    chart_title: str,
    output_dir: Path,
    report_date: date,
) -> str | None:
    example = spec.get("example")

    if field_name == "report_date":
        return format_date_by_example(report_date, example)
    if field_name == "current_price":
        return format_number_by_example(snapshot.current_price, example)
    if field_name == "current_price_date":
        return format_date_by_example(snapshot.current_price_date, example)
    if field_name == "market_cap":
        return _required_number(snapshot.market_cap, example, "市值")
    if field_name == "shares_in_issue":
        return _required_number(snapshot.shares_outstanding, example, "发行股数")
    if field_name == "one_year_high":
        return _required_number(snapshot.fifty_two_week_high, example, "52 周最高价")
    if field_name == "one_year_low":
        return _required_number(snapshot.fifty_two_week_low, example, "52 周最低价")
    if field_name == "data_source":
        return DATA_SOURCE_LABEL
    if field_name == "relative_chart":
        if stock_1y is None or bench_1y is None:
            return None
        path = output_dir / "relative_chart.png"
        try:
            relative_chart.render(stock_1y, bench_1y, bench_label, path)
        except Exception as exc:
            raise _FieldError(
                problem=f"生成相对收益图失败：{exc}",
                suggestion="请检查输出目录权限，或确认行情数据足够",
            )
        return str(path)
    if field_name == "recommendation_chart":
        if stock_3y is None:
            return None
        path = output_dir / "recommendation_chart.png"
        try:
            recommendation_chart.render(stock_3y, recs, chart_title, path)
        except Exception as exc:
            raise _FieldError(
                problem=f"生成推荐图失败：{exc}",
                suggestion="请检查输出目录权限，或确认历史行情数据足够",
            )
        return str(path)

    raise _FieldError(
        problem=f"未知字段 {field_name}，不属于 source: market_data 范围",
        suggestion="请检查传入的 market schema 子集是否正确",
    )


def _required_number(value: float | None, example: str | None, label: str) -> str:
    if value is None:
        raise _FieldError(
            problem=f"{label} 数据缺失",
            suggestion="请确认行情数据提供方是否返回了该字段，或稍后重试",
        )
    return format_number_by_example(value, example)
