from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml
from docx import Document


_SKILL_ROOT = Path(__file__).resolve().parent.parent
if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))

FIXTURES = _SKILL_ROOT / "tests" / "fixtures"


# ── helpers used by test_contract.py ──────────────────────────────────────────

def write_yaml(path: Path, data: dict) -> Path:
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def write_docx(path: Path, paragraphs: list[str]) -> Path:
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(path)
    return path


def write_png(path: Path) -> Path:
    path.write_bytes(
        bytes.fromhex(
            "89504E470D0A1A0A0000000D4948445200000001000000010802000000907753DE"
            "0000000C49444154789C6360F8CF000003010101C9FE92EF0000000049454E44AE426082"
        )
    )
    return path


# ── fixtures used by test_compose.py ──────────────────────────────────────────

@pytest.fixture
def zh_template():
    return FIXTURES / "zh_template.docx"


@pytest.fixture
def zh_schema():
    return FIXTURES / "zh_schema.yaml"


@pytest.fixture
def en_template():
    return FIXTURES / "en_template.docx"


@pytest.fixture
def en_schema():
    return FIXTURES / "en_schema.yaml"


@pytest.fixture
def zh_elements_minimal():
    return FIXTURES / "zh_elements_minimal.yaml"


@pytest.fixture
def en_elements_with_charts():
    return FIXTURES / "en_elements_with_charts.yaml"


@pytest.fixture
def fragment_abstract():
    return FIXTURES / "fragments" / "abstract.docx"


@pytest.fixture
def fragment_body():
    return FIXTURES / "fragments" / "body.docx"


@pytest.fixture
def fragment_body_with_charts():
    return FIXTURES / "fragments" / "body_with_charts.docx"


@pytest.fixture
def test_image():
    return FIXTURES / "test_chart.png"
