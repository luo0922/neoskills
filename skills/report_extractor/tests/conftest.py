"""共享 fixtures。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parent.parent
if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))

FIX = _SKILL_ROOT / "tests" / "fixtures"


# ── 模板 / schema ────────────────────────────────────────────────────────


@pytest.fixture
def zh_template():
    return FIX / "zh_template.docx"


@pytest.fixture
def zh_schema():
    return FIX / "zh_schema.yaml"


@pytest.fixture
def en_template():
    return FIX / "en_template.docx"


@pytest.fixture
def en_schema():
    return FIX / "en_schema.yaml"


# ── 真实报告样本 ────────────────────────────────────────────────────────


@pytest.fixture
def zh_1_weisheng():
    return FIX / "zh_1_weisheng.docx"


@pytest.fixture
def zh_2_cirrus():
    return FIX / "zh_2_cirrus.docx"


@pytest.fixture
def en_1_vistra():
    return FIX / "en_1_vistra.docx"


@pytest.fixture
def en_2_bloom():
    return FIX / "en_2_bloom.docx"
