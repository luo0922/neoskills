"""formatting tests."""
from __future__ import annotations

from datetime import date

import pytest

from scripts.formatting import format_date_by_example, format_number_by_example


@pytest.mark.parametrize(
    "value, example, expected",
    [
        (60.4, "60.40", "60.40"),
        (60.4, "60", "60"),
        (22_110_000_000, "22.11bn", "22.11bn"),
        (365_990_000, "365.99mn", "365.99mn"),
        (2500, "1.0k", "2.5k"),
        (60.4, None, "60.40"),
        (60.4, "", "60.40"),
    ],
)
def test_format_number_by_example(value, example, expected):
    assert format_number_by_example(value, example) == expected


def test_format_date_english():
    assert format_date_by_example(date(2025, 10, 21), "21 Oct 2025") == "21 Oct 2025"


def test_format_date_chinese():
    assert (
        format_date_by_example(date(2026, 1, 15), "2026 年 01 月 15 日")
        == "2026 年 01 月 15 日"
    )


def test_format_date_default_english():
    assert format_date_by_example(date(2025, 10, 21), None) == "21 Oct 2025"
