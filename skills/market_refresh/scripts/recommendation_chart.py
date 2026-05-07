"""推荐图：3 年股价 + 推荐标记 + 下方文字摘要。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TypedDict

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import pandas as pd

PRICE_COLOR = "#23558C"
MARK_COLOR = "#808080"
SEQ_COLOR = "#23558C"
TEXT_COLOR = "#212121"
DPI = 150
MAX_TEXT_LINES = 3
CM_TO_INCH = 0.3937


class Recommendation(TypedDict):
    """推荐图所需的单条推荐输入。"""

    seq: int
    date: datetime
    rating: str
    price: float
    target: float


def render(
    stock_history: pd.DataFrame,
    recommendations: list[Recommendation],
    title: str,
    output_path: Path,
) -> None:
    """生成推荐图并保存为 PNG。

    `stock_history` 必须包含 `Close` 列，索引为 tz-naive 日期。
    `recommendations` 可为空，此时只画价格曲线。
    """
    if stock_history.empty:
        raise ValueError("stock history cannot be empty")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    stock_dates = stock_history.index
    stock_prices = stock_history["Close"].to_numpy(dtype=float)

    fig = plt.figure(figsize=(18 * CM_TO_INCH, 11 * CM_TO_INCH))
    fig.patch.set_facecolor("white")

    ax1 = fig.add_axes([0.08, 0.28, 0.88, 0.65])
    ax1.set_facecolor("white")
    ax1.plot(stock_dates, stock_prices, color=PRICE_COLOR, linewidth=2)

    for i, rec in enumerate(recommendations):
        rec_idx = _locate_index(stock_dates, rec["date"])
        if rec_idx is None:
            continue
        end_x = (
            recommendations[i + 1]["date"]
            if i + 1 < len(recommendations)
            else stock_dates[-1]
        )
        ax1.hlines(
            y=rec["target"],
            xmin=stock_dates[rec_idx],
            xmax=end_x,
            color=MARK_COLOR,
            linewidth=3,
            alpha=0.9,
        )
        ax1.axvline(
            x=stock_dates[rec_idx],
            color=MARK_COLOR,
            linewidth=2,
            alpha=0.7,
        )
        ax1.text(
            stock_dates[rec_idx],
            ax1.get_ylim()[1] * 0.98,
            str(rec["seq"]),
            fontsize=12,
            fontweight="bold",
            color=SEQ_COLOR,
            ha="center",
            va="top",
        )

    all_prices = list(stock_prices)
    for rec in recommendations:
        all_prices.extend([rec["price"], rec["target"]])
    if all_prices:
        ax1.set_ylim(min(all_prices) * 0.9, max(all_prices) * 1.1)

    ax1.yaxis.grid(True, linestyle="--", alpha=0.5, color="lightgray")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.set_title(title, fontsize=20, fontweight="bold", pad=20)

    tick_interval = max(1, len(stock_dates) // (6 * 30))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b-%Y"))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=tick_interval))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=0, ha="center", fontsize=9)
    ax1.set_xlim(stock_dates[0], stock_dates[-1])

    ax2 = fig.add_axes([0.08, 0.05, 0.88, 0.18])
    ax2.axis("off")
    calibri = fm.FontProperties(family="Calibri")
    line_y = [0.75, 0.45, 0.15]
    for i, rec in enumerate(recommendations[:MAX_TEXT_LINES]):
        date_str = rec["date"].strftime("%d %b %Y")
        text = (
            f"{rec['seq']}. {date_str} {rec['rating']} "
            f"{rec['price']:.2f} target {rec['target']:.2f}"
        )
        ax2.text(
            0.01,
            line_y[i],
            text,
            fontproperties=calibri,
            fontsize=10,
            color=TEXT_COLOR,
            va="center",
            ha="left",
        )

    plt.savefig(output_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _locate_index(stock_dates: pd.DatetimeIndex, rec_date: datetime) -> int | None:
    """找到不早于 rec_date 的第一个 stock 日期索引。"""
    target = pd.Timestamp(rec_date).tz_localize(None) if rec_date.tzinfo else pd.Timestamp(rec_date)
    for j, d in enumerate(stock_dates):
        d_naive = d.tz_localize(None) if getattr(d, "tzinfo", None) else d
        if d_naive >= target:
            return j
    return None
