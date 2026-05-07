# market_refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a new `skills/market_refresh/` skill that converts `source: market_data` schema fields into final `results/issues` values.

**Architecture:** Keep the skill self-contained. Put deterministic formatting and contract code in small modules, keep `yfinance` behind a provider class, and keep chart functions free of network access.

**Tech Stack:** Python 3.12, `uv`, `pytest`, `matplotlib`, `pandas`, `yfinance`, `pyyaml`.

---

## File Structure

- Create `skills/market_refresh/SKILL.md`: skill trigger and operator workflow.
- Create `skills/market_refresh/scripts/__init__.py`: package marker.
- Create `skills/market_refresh/scripts/contract.py`: payload helpers and dataclasses.
- Create `skills/market_refresh/scripts/formatting.py`: ticker, number, unit, and date formatting.
- Create `skills/market_refresh/scripts/charts.py`: pure chart rendering from prepared data.
- Create `skills/market_refresh/scripts/market_data.py`: `yfinance` provider.
- Create `skills/market_refresh/scripts/refresh.py`: orchestration from schema fields to `results/issues`.
- Create `skills/market_refresh/scripts/cli.py`: command-line entry point.
- Create `skills/market_refresh/tests/conftest.py`: path setup and fake provider fixtures.
- Create `skills/market_refresh/tests/test_contract.py`: payload and schema-filter tests.
- Create `skills/market_refresh/tests/test_formatting.py`: ticker and display-format tests.
- Create `skills/market_refresh/tests/test_charts.py`: chart output and missing-data tests.
- Create `skills/market_refresh/tests/test_refresh.py`: orchestration tests.
- Create `skills/market_refresh/tests/test_cli.py`: black-box CLI JSON test.

## Task 1: Contract And Formatting

**Files:**
- Create: `skills/market_refresh/scripts/__init__.py`
- Create: `skills/market_refresh/scripts/contract.py`
- Create: `skills/market_refresh/scripts/formatting.py`
- Create: `skills/market_refresh/tests/conftest.py`
- Create: `skills/market_refresh/tests/test_contract.py`
- Create: `skills/market_refresh/tests/test_formatting.py`

- [ ] **Step 1: Write failing contract tests**

```python
# skills/market_refresh/tests/test_contract.py
from skills.market_refresh.scripts.contract import (
    add_issue,
    filter_market_schema,
    new_payload,
)


def test_new_payload_uses_results_and_issues_shape() -> None:
    payload = new_payload()
    assert payload == {"results": {}, "issues": []}


def test_add_issue_requires_problem_and_suggestion() -> None:
    payload = new_payload()
    add_issue(payload, "ticker 无效", "请检查 ticker", field="current_price")
    assert payload["issues"] == [
        {
            "field": "current_price",
            "problem": "ticker 无效",
            "suggestion": "请检查 ticker",
        }
    ]


def test_filter_market_schema_keeps_only_market_data_fields() -> None:
    schema = {
        "current_price": {"source": "market_data", "type": "string"},
        "body": {"source": "report", "type": "fragment"},
        "ignored": {"type": "string"},
    }
    assert filter_market_schema(schema) == {
        "current_price": {"source": "market_data", "type": "string"}
    }
```

- [ ] **Step 2: Write failing formatting tests**

```python
# skills/market_refresh/tests/test_formatting.py
from datetime import date

from skills.market_refresh.scripts.formatting import (
    format_billions,
    format_date_by_example,
    format_millions,
    format_price,
    normalize_ticker,
)


def test_normalize_ticker_handles_hk_us_and_index_codes() -> None:
    assert normalize_ticker("3393") == "3393.HK"
    assert normalize_ticker("VRT US") == "VRT"
    assert normalize_ticker("2507.HK") == "2507.HK"
    assert normalize_ticker("^HSI") == "^HSI"


def test_format_numbers_match_schema_examples() -> None:
    assert format_price(60.4) == "60.40"
    assert format_billions(22_110_000_000) == "22.11bn"
    assert format_millions(365_990_000) == "365.99mn"


def test_format_date_by_schema_example() -> None:
    value = date(2026, 1, 15)
    assert format_date_by_example(value, "21 Oct 2025") == "15 Jan 2026"
    assert format_date_by_example(value, "2026 年 01 月 15 日") == "2026 年 01 月 15 日"
```

- [ ] **Step 3: Run tests and verify red**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_contract.py skills/market_refresh/tests/test_formatting.py -q
```

Expected: collection fails with `ModuleNotFoundError` for `skills.market_refresh`.

- [ ] **Step 4: Implement minimal contract and formatting code**

```python
# skills/market_refresh/scripts/contract.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class MarketSnapshot:
    price: float | None
    price_date: date | None
    market_cap: float | None
    shares_in_issue: float | None
    one_year_high: float | None
    one_year_low: float | None


@dataclass(frozen=True)
class PriceSeries:
    dates: tuple[date, ...]
    closes: tuple[float, ...]
    volumes: tuple[float, ...] = ()


@dataclass(frozen=True)
class RecommendationPoint:
    date: date
    rating: str
    price: float
    target: float


def new_payload() -> dict[str, Any]:
    return {"results": {}, "issues": []}


def add_issue(
    payload: dict[str, Any],
    problem: str,
    suggestion: str,
    *,
    field: str | None = None,
) -> None:
    issue = {"problem": problem, "suggestion": suggestion}
    if field:
        issue["field"] = field
    payload["issues"].append(issue)


def filter_market_schema(schema_fields: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        name: dict(definition)
        for name, definition in schema_fields.items()
        if definition.get("source") == "market_data"
    }
```

```python
# skills/market_refresh/scripts/formatting.py
from __future__ import annotations

from datetime import date


def normalize_ticker(ticker: str) -> str:
    value = ticker.strip()
    if "." in value or value.startswith("^"):
        return value
    if value.isdigit() and len(value) == 4:
        return f"{value}.HK"
    if value.upper().endswith(" US"):
        return value[:-3].strip()
    return value


def format_price(value: float) -> str:
    return f"{value:.2f}"


def format_billions(value: float) -> str:
    return f"{value / 1_000_000_000:.2f}bn"


def format_millions(value: float) -> str:
    return f"{value / 1_000_000:.2f}mn"


def format_date_by_example(value: date, example: str | None) -> str:
    if example and "年" in example:
        return f"{value:%Y} 年 {value:%m} 月 {value:%d} 日"
    return value.strftime("%d %b %Y")
```

```python
# skills/market_refresh/scripts/__init__.py
```

```python
# skills/market_refresh/tests/conftest.py
from __future__ import annotations

from pathlib import Path
import sys


REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
```

- [ ] **Step 5: Run tests and verify green**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_contract.py skills/market_refresh/tests/test_formatting.py -q
```

Expected: `6 passed`.

- [ ] **Step 6: Commit**

```powershell
git add skills/market_refresh
git commit -m "test(market_refresh): add contract and formatting"
```

## Task 2: Chart Rendering

**Files:**
- Create: `skills/market_refresh/scripts/charts.py`
- Create: `skills/market_refresh/tests/test_charts.py`

- [ ] **Step 1: Write failing chart tests**

```python
# skills/market_refresh/tests/test_charts.py
from datetime import date

from skills.market_refresh.scripts.charts import (
    generate_recommendation_chart,
    generate_relative_chart,
)
from skills.market_refresh.scripts.contract import PriceSeries, RecommendationPoint


def test_generate_relative_chart_writes_png(tmp_path) -> None:
    stock = PriceSeries(
        dates=(date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)),
        closes=(10.0, 12.0, 11.0),
        volumes=(1000, 1200, 900),
    )
    index = PriceSeries(
        dates=(date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)),
        closes=(20.0, 21.0, 22.0),
    )
    out_path = tmp_path / "relative_chart.png"

    ok, problem = generate_relative_chart(stock, index, out_path, "3393.HK")

    assert ok is True
    assert problem is None
    assert out_path.exists()
    assert out_path.stat().st_size > 0


def test_generate_recommendation_chart_requires_history(tmp_path) -> None:
    prices = PriceSeries(
        dates=(date(2026, 1, 1), date(2026, 1, 2)),
        closes=(10.0, 11.0),
    )
    ok, problem = generate_recommendation_chart(prices, (), 11.0, tmp_path / "rec.png", "3393.HK")

    assert ok is False
    assert problem == "历史推荐数据缺失，无法生成推荐走势图"


def test_generate_recommendation_chart_writes_png(tmp_path) -> None:
    prices = PriceSeries(
        dates=(date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1)),
        closes=(10.0, 12.0, 11.0),
    )
    recommendations = (
        RecommendationPoint(date(2026, 1, 1), "BUY", 10.0, 15.0),
        RecommendationPoint(date(2026, 2, 1), "HOLD", 12.0, 13.0),
    )
    out_path = tmp_path / "recommendation_chart.png"

    ok, problem = generate_recommendation_chart(prices, recommendations, 11.0, out_path, "3393.HK")

    assert ok is True
    assert problem is None
    assert out_path.exists()
    assert out_path.stat().st_size > 0
```

- [ ] **Step 2: Run tests and verify red**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_charts.py -q
```

Expected: collection fails with `ModuleNotFoundError` for `skills.market_refresh.scripts.charts`.

- [ ] **Step 3: Implement pure chart functions**

```python
# skills/market_refresh/scripts/charts.py
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from skills.market_refresh.scripts.contract import PriceSeries, RecommendationPoint


def _valid_series(series: PriceSeries) -> bool:
    return bool(series.dates) and len(series.dates) == len(series.closes)


def _normalise(values: Iterable[float]) -> list[float]:
    items = list(values)
    if not items or items[0] == 0:
        return []
    return [(value / items[0]) * 100 for value in items]


def generate_relative_chart(
    stock: PriceSeries,
    index: PriceSeries,
    output_path: Path,
    ticker: str,
) -> tuple[bool, str | None]:
    if not _valid_series(stock) or not _valid_series(index):
        return False, "历史行情数据不足，无法生成相对收益图"

    stock_values = _normalise(stock.closes)
    index_values = _normalise(index.closes)
    if not stock_values or not index_values:
        return False, "历史行情数据不足，无法生成相对收益图"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    ax.plot(stock.dates, stock_values, label=ticker, color="#23558C", linewidth=2)
    ax.plot(index.dates, index_values, label="HSI", color="#6B7280", linewidth=2)
    ax.axhline(100, color="#D1D5DB", linewidth=1)
    ax.grid(True, axis="y", linestyle="--", alpha=0.45)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b-%y"))
    ax.legend(loc="best", frameon=False)
    fig.tight_layout()
    fig.savefig(output_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return True, None


def generate_recommendation_chart(
    prices: PriceSeries,
    recommendations: tuple[RecommendationPoint, ...],
    current_price: float | None,
    output_path: Path,
    ticker: str,
) -> tuple[bool, str | None]:
    if not recommendations:
        return False, "历史推荐数据缺失，无法生成推荐走势图"
    if not _valid_series(prices):
        return False, "历史行情数据不足，无法生成推荐走势图"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    ax.plot(prices.dates, prices.closes, label="Current price", color="#23558C", linewidth=2)
    for point in recommendations:
        ax.scatter([point.date], [point.price], color="#23558C", s=24)
        ax.scatter([point.date], [point.target], color="#6B7280", marker="x", s=32)
        ax.annotate(point.rating, (point.date, point.target), textcoords="offset points", xytext=(4, 4), fontsize=7)
    if current_price is not None:
        ax.axhline(current_price, color="#9CA3AF", linestyle="--", linewidth=1, label="Latest")
    ax.set_title(ticker)
    ax.grid(True, axis="y", linestyle="--", alpha=0.45)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b-%y"))
    ax.legend(loc="best", frameon=False)
    fig.tight_layout()
    fig.savefig(output_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return True, None
```

- [ ] **Step 4: Run chart tests and verify green**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_charts.py -q
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```powershell
git add skills/market_refresh
git commit -m "feat(market_refresh): add chart rendering"
```

## Task 3: Refresh Orchestration

**Files:**
- Create: `skills/market_refresh/scripts/refresh.py`
- Modify: `skills/market_refresh/tests/conftest.py`
- Create: `skills/market_refresh/tests/test_refresh.py`

- [ ] **Step 1: Write fake provider fixture**

```python
# append to skills/market_refresh/tests/conftest.py
from datetime import date

import pytest

from skills.market_refresh.scripts.contract import MarketSnapshot, PriceSeries


class FakeProvider:
    def __init__(self, *, snapshot=None, stock_history=None, index_history=None, recommendation_history=None, error=None):
        self.snapshot = snapshot
        self.stock_history = stock_history
        self.index_history = index_history
        self.recommendation_history = recommendation_history
        self.error = error
        self.tickers = []

    def get_snapshot(self, ticker: str) -> MarketSnapshot:
        self.tickers.append(ticker)
        if self.error:
            raise self.error
        return self.snapshot

    def get_price_history(self, ticker: str, *, years: int) -> PriceSeries:
        if years == 1:
            return self.stock_history
        return self.recommendation_history

    def get_index_history(self, symbol: str, *, years: int) -> PriceSeries:
        return self.index_history


@pytest.fixture
def market_schema() -> dict:
    return {
        "report_date": {"source": "market_data", "type": "string", "example": "21 Oct 2025"},
        "current_price": {"source": "market_data", "type": "string", "example": "60.40"},
        "current_price_date": {"source": "market_data", "type": "string", "example": "2026 年 01 月 15 日"},
        "market_cap": {"source": "market_data", "type": "string", "example": "22.11bn"},
        "shares_in_issue": {"source": "market_data", "type": "string", "example": "365.99mn"},
        "one_year_high": {"source": "market_data", "type": "string", "example": "73.40"},
        "one_year_low": {"source": "market_data", "type": "string", "example": "20.50"},
        "relative_chart": {"source": "market_data", "type": "image"},
        "recommendation_chart": {"source": "market_data", "type": "image"},
    }


@pytest.fixture
def fake_provider() -> FakeProvider:
    stock = PriceSeries(
        dates=(date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)),
        closes=(10.0, 12.0, 11.0),
        volumes=(1000, 1200, 900),
    )
    index = PriceSeries(
        dates=(date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)),
        closes=(20.0, 21.0, 22.0),
    )
    return FakeProvider(
        snapshot=MarketSnapshot(
            price=60.4,
            price_date=date(2026, 1, 15),
            market_cap=22_110_000_000,
            shares_in_issue=365_990_000,
            one_year_high=73.4,
            one_year_low=20.5,
        ),
        stock_history=stock,
        index_history=index,
        recommendation_history=stock,
    )
```

- [ ] **Step 2: Write failing refresh tests**

```python
# skills/market_refresh/tests/test_refresh.py
from datetime import date

from skills.market_refresh.scripts.contract import RecommendationPoint
from skills.market_refresh.scripts.refresh import refresh_market_data


def test_refresh_generates_text_fields_and_images(market_schema, fake_provider, tmp_path) -> None:
    recommendations = [
        {"date": "2026-01-01", "rating": "BUY", "price": 10.0, "target": 15.0},
        {"date": date(2026, 1, 2), "rating": "HOLD", "price": 12.0, "target": 13.0},
    ]

    payload = refresh_market_data(market_schema, "3393", recommendations, tmp_path, provider=fake_provider)

    assert payload["issues"] == []
    assert payload["results"]["report_date"] == "15 Jan 2026"
    assert payload["results"]["current_price"] == "60.40"
    assert payload["results"]["current_price_date"] == "2026 年 01 月 15 日"
    assert payload["results"]["market_cap"] == "22.11bn"
    assert payload["results"]["shares_in_issue"] == "365.99mn"
    assert payload["results"]["one_year_high"] == "73.40"
    assert payload["results"]["one_year_low"] == "20.50"
    assert fake_provider.tickers == ["3393.HK"]
    assert (tmp_path / "relative_chart.png").exists()
    assert (tmp_path / "recommendation_chart.png").exists()


def test_refresh_writes_issue_for_missing_snapshot_field(market_schema, fake_provider, tmp_path) -> None:
    fake_provider.snapshot = fake_provider.snapshot.__class__(
        price=None,
        price_date=fake_provider.snapshot.price_date,
        market_cap=fake_provider.snapshot.market_cap,
        shares_in_issue=fake_provider.snapshot.shares_in_issue,
        one_year_high=fake_provider.snapshot.one_year_high,
        one_year_low=fake_provider.snapshot.one_year_low,
    )

    payload = refresh_market_data(market_schema, "3393", [], tmp_path, provider=fake_provider)

    assert "current_price" not in payload["results"]
    assert any(issue.get("field") == "current_price" for issue in payload["issues"])


def test_refresh_rejects_empty_ticker(market_schema, fake_provider, tmp_path) -> None:
    payload = refresh_market_data(market_schema, "   ", [], tmp_path, provider=fake_provider)

    assert payload["results"] == {}
    assert payload["issues"] == [
        {
            "problem": "ticker 为空，无法获取市场数据",
            "suggestion": "请提供有效 ticker",
        }
    ]


def test_refresh_unknown_market_field_becomes_issue(fake_provider, tmp_path) -> None:
    schema = {"unknown": {"source": "market_data", "type": "string"}}

    payload = refresh_market_data(schema, "3393", [], tmp_path, provider=fake_provider)

    assert payload["results"] == {}
    assert payload["issues"][0]["field"] == "unknown"
```

- [ ] **Step 3: Run tests and verify red**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_refresh.py -q
```

Expected: collection fails with `ModuleNotFoundError` for `skills.market_refresh.scripts.refresh`.

- [ ] **Step 4: Implement refresh orchestration**

Create `skills/market_refresh/scripts/refresh.py` with:

```python
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from skills.market_refresh.scripts.charts import generate_recommendation_chart, generate_relative_chart
from skills.market_refresh.scripts.contract import (
    MarketSnapshot,
    PriceSeries,
    RecommendationPoint,
    add_issue,
    filter_market_schema,
    new_payload,
)
from skills.market_refresh.scripts.formatting import (
    format_billions,
    format_date_by_example,
    format_millions,
    format_price,
    normalize_ticker,
)


TEXT_FIELD_ACCESSORS = {
    "report_date": lambda snapshot: snapshot.price_date,
    "current_price": lambda snapshot: snapshot.price,
    "current_price_date": lambda snapshot: snapshot.price_date,
    "market_cap": lambda snapshot: snapshot.market_cap,
    "shares_in_issue": lambda snapshot: snapshot.shares_in_issue,
    "one_year_high": lambda snapshot: snapshot.one_year_high,
    "one_year_low": lambda snapshot: snapshot.one_year_low,
}


def _format_text_field(field: str, value: Any, example: str | None) -> str:
    if field in {"report_date", "current_price_date"}:
        return format_date_by_example(value, example)
    if field == "market_cap":
        return format_billions(value)
    if field == "shares_in_issue":
        return format_millions(value)
    return format_price(value)


def _parse_recommendations(items: list[dict[str, Any]]) -> tuple[RecommendationPoint, ...]:
    parsed: list[RecommendationPoint] = []
    for item in items:
        raw_date = item.get("date")
        if isinstance(raw_date, date):
            rec_date = raw_date
        elif isinstance(raw_date, str):
            rec_date = datetime.fromisoformat(raw_date).date()
        else:
            continue
        rating = str(item.get("rating") or "").strip()
        price = item.get("price")
        target = item.get("target")
        if not rating or price is None or target is None:
            continue
        parsed.append(RecommendationPoint(rec_date, rating, float(price), float(target)))
    return tuple(parsed)


def refresh_market_data(
    schema_fields: dict[str, dict[str, Any]],
    ticker: str,
    history_recommendations: list[dict[str, Any]],
    output_dir: str | Path,
    *,
    provider: Any,
) -> dict[str, Any]:
    payload = new_payload()
    normalized_ticker = normalize_ticker(ticker)
    if not normalized_ticker:
        add_issue(payload, "ticker 为空，无法获取市场数据", "请提供有效 ticker")
        return payload

    market_schema = filter_market_schema(schema_fields)
    out_dir = Path(output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        add_issue(payload, f"输出目录不可写：{exc}", "请更换输出目录，或检查当前目录权限")
        return payload

    try:
        snapshot = provider.get_snapshot(normalized_ticker)
    except Exception as exc:
        add_issue(payload, f"市场数据拉取失败：{exc}", "请确认 ticker 和网络后重试")
        return payload

    for field, definition in market_schema.items():
        field_type = definition.get("type")
        if field_type == "string":
            accessor = TEXT_FIELD_ACCESSORS.get(field)
            if accessor is None:
                add_issue(payload, "未知市场文本字段，无法生成稳定值", "请补充字段规则或从 schema 移除此字段", field=field)
                continue
            value = accessor(snapshot)
            if value is None:
                add_issue(payload, f"{field} 缺少市场快照数据", "请确认行情源返回该字段后重试", field=field)
                continue
            payload["results"][field] = _format_text_field(field, value, definition.get("example"))
        elif field_type == "image" and field == "relative_chart":
            stock = provider.get_price_history(normalized_ticker, years=1)
            index = provider.get_index_history("^HSI", years=1)
            ok, problem = generate_relative_chart(stock, index, out_dir / "relative_chart.png", normalized_ticker)
            if ok:
                payload["results"][field] = str(out_dir / "relative_chart.png")
            else:
                add_issue(payload, problem or "无法生成相对收益图", "请确认 ticker 和行情时间范围", field=field)
        elif field_type == "image" and field == "recommendation_chart":
            recommendations = _parse_recommendations(history_recommendations)
            prices = provider.get_price_history(normalized_ticker, years=5)
            ok, problem = generate_recommendation_chart(
                prices,
                recommendations,
                snapshot.price,
                out_dir / "recommendation_chart.png",
                normalized_ticker,
            )
            if ok:
                payload["results"][field] = str(out_dir / "recommendation_chart.png")
            else:
                add_issue(payload, problem or "无法生成推荐走势图", "请确认历史推荐数据和行情时间范围", field=field)
        else:
            add_issue(payload, "未知市场字段类型或图片字段，无法生成稳定值", "请补充字段规则或从 schema 移除此字段", field=field)
    return payload
```

- [ ] **Step 5: Run refresh tests and verify green**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_refresh.py -q
```

Expected: `4 passed`.

- [ ] **Step 6: Commit**

```powershell
git add skills/market_refresh
git commit -m "feat(market_refresh): generate market payload"
```

## Task 4: YFinance Provider And CLI

**Files:**
- Create: `skills/market_refresh/scripts/market_data.py`
- Create: `skills/market_refresh/scripts/cli.py`
- Create: `skills/market_refresh/tests/test_cli.py`
- Modify: `skills/market_refresh/scripts/refresh.py`

- [ ] **Step 1: Write failing provider and CLI tests**

```python
# skills/market_refresh/tests/test_cli.py
import json
import subprocess
import sys

import yaml


def test_cli_outputs_json_for_empty_ticker(tmp_path) -> None:
    schema_path = tmp_path / "schema.yaml"
    schema_path.write_text(yaml.safe_dump({"current_price": {"source": "market_data", "type": "string"}}), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            "skills/market_refresh/scripts/cli.py",
            "--schema",
            str(schema_path),
            "--ticker",
            " ",
            "--output-dir",
            str(tmp_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    payload = json.loads(result.stdout)
    assert payload["results"] == {}
    assert payload["issues"][0]["problem"] == "ticker 为空，无法获取市场数据"
```

- [ ] **Step 2: Run CLI test and verify red**

Run:

```powershell
uv run pytest skills/market_refresh/tests/test_cli.py -q
```

Expected: fails because `skills/market_refresh/scripts/cli.py` does not exist.

- [ ] **Step 3: Implement provider and default provider path**

Create `skills/market_refresh/scripts/market_data.py`:

```python
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from skills.market_refresh.scripts.contract import MarketSnapshot, PriceSeries


class YFinanceProvider:
    def __init__(self) -> None:
        import yfinance as yf

        self._yf = yf

    def get_snapshot(self, ticker: str) -> MarketSnapshot:
        stock = self._yf.Ticker(ticker)
        end = datetime.now()
        start = end - timedelta(days=370)
        history = stock.history(start=start, end=end)
        if history.empty:
            raise ValueError("行情历史为空")
        last_row = history.dropna(subset=["Close"]).iloc[-1]
        price_date = last_row.name.date()
        high = float(history["High"].max()) if "High" in history else None
        low = float(history["Low"].min()) if "Low" in history else None
        market_cap = _read_number(getattr(stock, "fast_info", {}), "market_cap")
        info = getattr(stock, "info", {}) or {}
        if market_cap is None:
            market_cap = _read_number(info, "marketCap")
        shares = _read_number(info, "sharesOutstanding")
        if market_cap is None and shares is not None:
            market_cap = shares * float(last_row["Close"])
        return MarketSnapshot(
            price=float(last_row["Close"]),
            price_date=price_date,
            market_cap=market_cap,
            shares_in_issue=shares,
            one_year_high=high,
            one_year_low=low,
        )

    def get_price_history(self, ticker: str, *, years: int) -> PriceSeries:
        end = datetime.now()
        start = end - timedelta(days=365 * years + 7)
        stock = self._yf.Ticker(ticker)
        history = stock.history(start=start, end=end)
        return _frame_to_series(history)

    def get_index_history(self, symbol: str, *, years: int) -> PriceSeries:
        return self.get_price_history(symbol, years=years)


def _read_number(mapping: Any, key: str) -> float | None:
    try:
        value = mapping.get(key)
    except AttributeError:
        value = None
    if value is None:
        return None
    return float(value)


def _frame_to_series(frame: Any) -> PriceSeries:
    if frame.empty:
        return PriceSeries((), (), ())
    dates: list[date] = []
    closes: list[float] = []
    volumes: list[float] = []
    for index, row in frame.dropna(subset=["Close"]).iterrows():
        dates.append(index.date())
        closes.append(float(row["Close"]))
        if "Volume" in row:
            volumes.append(float(row["Volume"]))
    return PriceSeries(tuple(dates), tuple(closes), tuple(volumes))
```

Modify `refresh_market_data` so `provider` defaults to `None` and creates `YFinanceProvider` only after ticker and output directory validation:

```python
def refresh_market_data(..., provider: Any | None = None) -> dict[str, Any]:
    ...
    if provider is None:
        try:
            from skills.market_refresh.scripts.market_data import YFinanceProvider

            provider = YFinanceProvider()
        except Exception as exc:
            add_issue(payload, f"默认行情 provider 初始化失败：{exc}", "请检查 yfinance 安装和运行环境")
            return payload
```

- [ ] **Step 4: Implement CLI**

```python
# skills/market_refresh/scripts/cli.py
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import yaml

if __package__ is None or __package__ == "":
    repo = Path(__file__).resolve().parents[3]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

from skills.market_refresh.scripts.refresh import refresh_market_data


def _read_schema(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        if path.suffix.lower() in {".yaml", ".yml"}:
            data = yaml.safe_load(f)
        else:
            data = json.load(f)
    return data or {}


def _read_history(path: Path | None) -> list[dict]:
    if path is None:
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return data or []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh source: market_data fields.")
    parser.add_argument("--schema", required=True)
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--history-json")
    parser.add_argument("--output-json")
    args = parser.parse_args(argv)

    payload = refresh_market_data(
        _read_schema(Path(args.schema)),
        args.ticker,
        _read_history(Path(args.history_json) if args.history_json else None),
        Path(args.output_dir),
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output_json:
        Path(args.output_json).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run CLI test and full skill tests**

Run:

```powershell
uv run pytest skills/market_refresh/tests -q
```

Expected: all `market_refresh` tests pass.

- [ ] **Step 6: Commit**

```powershell
git add skills/market_refresh
git commit -m "feat(market_refresh): add yfinance provider and cli"
```

## Task 5: SKILL.md And Validation

**Files:**
- Create: `skills/market_refresh/SKILL.md`

- [ ] **Step 1: Write SKILL.md**

Use `skill-creator` rules. Keep frontmatter to `name` and `description`. Use project-required directory/name `market_refresh`; mention `market-refresh` as an alias in `description`.

```markdown
---
name: market_refresh
description: |
  Use when Codex needs to generate source: market_data fields for research report templates.
  Handles market_refresh / market-refresh workflows: current price, price date, market cap,
  shares in issue, one-year high/low, relative return chart, and recommendation chart.
  Use when report_generator passes a source: market_data schema subset, ticker, historical
  recommendation data, and an output directory.
---

# market_refresh

## Scope

Process only `source: market_data` fields.

Do not read the full schema. Do not render templates. Do not generate Word or PDF files. Do not call `neolyst`. Do not import Python code from other skills.

## Inputs

- `source: market_data` schema subset
- `ticker`
- historical recommendation data
- output directory

## Output

Return one JSON object:

```json
{"results": {}, "issues": []}
```

Write finished values to `results`. Write unstable or missing fields to `issues`.

## Workflow

1. Read only fields whose `source` is `market_data`.
2. Normalize the ticker.
3. Fetch market snapshot and historical prices with the default `yfinance` provider unless the caller passes a provider.
4. Generate string fields as final display values.
5. Generate image fields as PNG files in the output directory.
6. Return `results/issues`.

## CLI

Run from the repository root:

```powershell
uv run python skills/market_refresh/scripts/cli.py --schema <schema.yaml> --ticker <ticker> --output-dir <output-dir> --history-json <history.json>
```

`--history-json` is optional. The CLI prints JSON unless `--output-json` is passed.

## Checks

Before treating a run as successful:

- Confirm top-level JSON contains only `results` and `issues`.
- Confirm every `results` key comes from the input market schema.
- Confirm image result paths exist.
- Confirm every issue has `problem` and `suggestion`.
```

- [ ] **Step 2: Run skill tests**

Run:

```powershell
uv run pytest skills/market_refresh/tests -q
```

Expected: all `market_refresh` tests pass.

- [ ] **Step 3: Run skill structure validation**

Run the local skill validator:

```powershell
python C:/Users/user/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/market_refresh
```

Expected: pass. If the validator rejects underscore naming, record the exact failure and run a project-local structural check instead:

```powershell
uv run python -c "from pathlib import Path; import yaml; p=Path('skills/market_refresh/SKILL.md'); text=p.read_text(encoding='utf-8'); front=text.split('---',2)[1]; data=yaml.safe_load(front); assert data['name']=='market_refresh'; assert data['description']; assert (p.parent/'scripts').is_dir(); assert (p.parent/'tests').is_dir(); print('market_refresh skill structure ok')"
```

Expected: `market_refresh skill structure ok`.

- [ ] **Step 4: Run full repository test command**

Run:

```powershell
uv run pytest -q
```

Expected for current baseline: collection may fail with `ImportPathMismatchError` between existing `skills/report_maker/tests/conftest.py` and `skills/template_maker/tests/conftest.py`. If it fails that way, record it as pre-existing and unrelated.

- [ ] **Step 5: Commit**

```powershell
git add skills/market_refresh
git commit -m "docs(market_refresh): add skill instructions"
```

## Task 6: Final Verification

**Files:**
- No new files.

- [ ] **Step 1: Run targeted skill tests fresh**

Run:

```powershell
uv run pytest skills/market_refresh/tests -q
```

Expected: all `market_refresh` tests pass.

- [ ] **Step 2: Run structure validation fresh**

Run:

```powershell
python C:/Users/user/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/market_refresh
```

Expected: pass, or record underscore-name rejection and run the project-local structural check from Task 5.

- [ ] **Step 3: Inspect git status**

Run:

```powershell
git status --short
```

Expected: no unstaged or untracked files except intentional repository-local files created by tools.

- [ ] **Step 4: Commit remaining tracked changes**

If `git status --short` shows planned tracked changes, commit them:

```powershell
git add <planned-files>
git commit -m "test(market_refresh): verify implementation"
```

If there are no planned tracked changes, skip this step.
