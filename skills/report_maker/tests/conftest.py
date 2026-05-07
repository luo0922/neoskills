from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml
from docx import Document


_SKILL_ROOT = Path(__file__).resolve().parent.parent
# 仅从本 skill 目录内运行时注入，避免多 skill conftest path 冲突
if str(_SKILL_ROOT) not in sys.path and str(Path.cwd().resolve()).startswith(str(_SKILL_ROOT.resolve())):
    sys.path.insert(0, str(_SKILL_ROOT))


@pytest.fixture
def write_yaml() -> callable:
    def _write_yaml(path: Path, data: dict) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return path

    return _write_yaml


@pytest.fixture
def write_json() -> callable:
    def _write_json(path: Path, data: dict) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    return _write_json


@pytest.fixture
def write_docx() -> callable:
    def _write_docx(path: Path, paragraphs: list[str] | None = None) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        doc = Document()
        for text in paragraphs or ["report"]:
            doc.add_paragraph(text)
        doc.save(path)
        return path

    return _write_docx


@pytest.fixture
def write_png() -> callable:
    def _write_png(path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(
            bytes.fromhex(
                "89504E470D0A1A0A0000000D4948445200000001000000010802000000907753DE"
                "0000000C49444154789C6360F8CF000003010101C9FE92EF0000000049454E44AE426082"
            )
        )
        return path

    return _write_png
