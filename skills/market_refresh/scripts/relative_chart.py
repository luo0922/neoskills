"""相对收益图：上面板归一化对比，下面板成交量。"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

STOCK_COLOR = "#23558C"
BENCH_COLOR = "#808080"
VOLUME_BAR = "#B8D4E8"
VOLUME_BAR_LAST = "#23558C"
PANEL_BG = "#fafafa"
GRID_COLOR = "lightgray"
DPI = 150


def render(
    stock_history: pd.DataFrame,
    benchmark_history: pd.DataFrame,
    benchmark_label: str,
    output_path: Path,
) -> None:
    """生成双面板相对收益图并保存为 PNG。

    `stock_history` 必须包含 `Close` 和 `Volume` 列，索引为 tz-naive 日期。
    `benchmark_history` 必须包含 `Close` 列。两个 DataFrame 不要求长度相同。
    """
    if stock_history.empty or benchmark_history.empty:
        raise ValueError("histories cannot be empty")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    stock_dates = stock_history.index
    stock_close = stock_history["Close"].to_numpy(dtype=float)
    volumes = stock_history["Volume"].to_numpy(dtype=float)

    bench_dates = benchmark_history.index
    bench_close = benchmark_history["Close"].to_numpy(dtype=float)

    stock_norm = stock_close / stock_close[0] * 100.0
    bench_aligned = np.interp(
        mdates.date2num(stock_dates),
        mdates.date2num(bench_dates),
        bench_close / bench_close[0] * 100.0,
    )

    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(12, 8),
        dpi=100,
        gridspec_kw={"height_ratios": [3, 1]},
        sharex=True,
    )
    fig.patch.set_facecolor("white")
    ax1.set_facecolor(PANEL_BG)
    ax2.set_facecolor(PANEL_BG)

    ax1.plot(stock_dates, stock_norm, color=STOCK_COLOR, linewidth=2, label="Price Return")
    ax1.plot(stock_dates, bench_aligned, color=BENCH_COLOR, linewidth=2, label=benchmark_label)

    data_min = float(min(stock_norm.min(), bench_aligned.min()))
    data_max = float(max(stock_norm.max(), bench_aligned.max()))
    margin = (data_max - data_min) * 0.1
    ax1.set_ylim(max(0, data_min - margin), data_max + margin)

    ax1.yaxis.grid(True, linestyle="--", alpha=0.6, color=GRID_COLOR)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=2,
        fontsize=10,
        framealpha=0.9,
    )

    bar_colors = [VOLUME_BAR] * len(volumes)
    if bar_colors:
        bar_colors[-1] = VOLUME_BAR_LAST
    ax2.bar(stock_dates, volumes, width=0.8, color=bar_colors, align="center")
    if volumes.size > 0 and volumes.max() > 0:
        ax2.set_ylim(0, float(volumes.max()) * 1.2)
    ax2.yaxis.grid(True, linestyle="--", alpha=0.6, color=GRID_COLOR)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.set_ylabel("Volume", fontsize=11)
    ax2.set_yticklabels([])

    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b-%y"))
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax2.set_xlim(stock_dates[0], stock_dates[-1])

    plt.tight_layout()
    plt.savefig(output_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
