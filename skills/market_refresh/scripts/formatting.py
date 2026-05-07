"""按 schema example 格式化数值和日期字符串。

不写死单位规则。所有格式特征从 example 推断：小数位、单位后缀（bn/mn）、
中英文日期形态。
"""
from __future__ import annotations

import re
from datetime import date

_NUM_PATTERN = re.compile(r"(\d+)(?:\.(\d+))?\s*([a-zA-Z]+)?")
_UNIT_SCALE = {"bn": 1e9, "mn": 1e6, "k": 1e3}


def format_number_by_example(value: float, example: str | None) -> str:
    """按 example 决定小数位和单位。

    例：
    - `format_number_by_example(60.4, "60.40")` → `"60.40"`
    - `format_number_by_example(22_110_000_000, "22.11bn")` → `"22.11bn"`
    - `format_number_by_example(365_990_000, "365.99mn")` → `"365.99mn"`
    """
    if example is None or example == "":
        return f"{value:.2f}"
    m = _NUM_PATTERN.search(example.strip())
    if not m:
        return f"{value:.2f}"
    decimals = len(m.group(2) or "")
    unit = (m.group(3) or "").lower()
    scale = _UNIT_SCALE.get(unit, 1.0)
    scaled = value / scale
    body = f"{scaled:.{decimals}f}"
    return f"{body}{unit}" if unit else body


def format_date_by_example(value: date, example: str | None) -> str:
    """按 example 决定日期格式。

    例：
    - `format_date_by_example(date(2025,10,21), "21 Oct 2025")` → `"21 Oct 2025"`
    - `format_date_by_example(date(2026,1,15), "2026 年 01 月 15 日")` → `"2026 年 01 月 15 日"`
    """
    if example and "年" in example and "月" in example and "日" in example:
        return f"{value.year} 年 {value.month:02d} 月 {value.day:02d} 日"
    return value.strftime("%d %b %Y")
