"""End-to-end tests for compose_report using real templates and fragments."""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
import yaml
from docx import Document

from scripts.compose import compose_report
from conftest import write_docx, write_png, write_yaml


def _walk_paragraphs(parent) -> list[str]:
    out: list[str] = []
    for p in parent.paragraphs:
        if p.text.strip():
            out.append(p.text)
    if hasattr(parent, "tables"):
        for t in parent.tables:
            for row in t.rows:
                for cell in row.cells:
                    out.extend(_walk_paragraphs(cell))
    return out


def _all_text(path: Path) -> str:
    return " ".join(_walk_paragraphs(Document(str(path))))


def _chart_count(path: Path) -> int:
    with zipfile.ZipFile(path) as zf:
        return sum(1 for n in zf.namelist() if n.startswith("word/charts/chart") and n.endswith(".xml"))


def _image_count(path: Path) -> int:
    with zipfile.ZipFile(path) as zf:
        return sum(1 for n in zf.namelist() if n.startswith("word/media/"))


# ── string field rendering ───────────────────────────────────────────────────

def test_renders_string_placeholder(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Hello {{ name }}!"])
    schema = write_yaml(tmp_path / "schema.yaml", {"name": {"type": "string"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"name": "World"})

    out = tmp_path / "out.docx"
    compose_report(template, schema, elements, out)

    assert "Hello World!" in _all_text(out)


def test_renders_multiple_strings_in_real_template(zh_template, zh_schema, zh_elements_minimal, tmp_path):
    out = tmp_path / "out.docx"
    compose_report(zh_template, zh_schema, zh_elements_minimal, out)
    text = _all_text(out)
    assert "3393.HK" in text
    assert "威胜控股" in text
    assert "Wasion Holdings" in text
    assert "OUTPERFORM" in text
    assert "40.94" in text


# ── image field rendering ────────────────────────────────────────────────────

def test_inserts_image_at_placeholder(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ logo }}"])
    image = write_png(tmp_path / "logo.png")
    schema = write_yaml(tmp_path / "schema.yaml", {"logo": {"type": "image"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"logo": str(image)})

    out = tmp_path / "out.docx"
    compose_report(template, schema, elements, out)

    assert _image_count(out) >= 1


# ── fragment field rendering ─────────────────────────────────────────────────

def test_embeds_simple_fragment(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["Title", "{{ body }}", "Tail"])
    fragment = write_docx(tmp_path / "body.docx", ["First paragraph", "Second paragraph"])
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"body": str(fragment)})

    out = tmp_path / "out.docx"
    compose_report(template, schema, elements, out)

    text = _all_text(out)
    assert "First paragraph" in text
    assert "Second paragraph" in text
    assert "Title" in text
    assert "Tail" in text


def test_embeds_fragment_with_table(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ body }}"])
    fragment_path = tmp_path / "body.docx"
    frag = Document()
    frag.add_table(rows=1, cols=1).cell(0, 0).text = "Cell text"
    frag.save(str(fragment_path))
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment"}})
    elements = write_yaml(tmp_path / "elements.yaml", {"body": str(fragment_path)})

    out = tmp_path / "out.docx"
    compose_report(template, schema, elements, out)

    assert "Cell text" in _all_text(out)


def test_embeds_fragment_with_charts(en_template, en_schema, en_elements_with_charts, tmp_path):
    """The body_with_charts.docx fixture contains 4 charts. They must all be carried into the output."""
    out = tmp_path / "out.docx"
    compose_report(en_template, en_schema, en_elements_with_charts, out)
    assert _chart_count(out) >= 4


# ── Jinja2 guard rendering ───────────────────────────────────────────────────

def test_absent_optional_field_drops_guarded_block(tmp_path):
    template = write_docx(
        tmp_path / "template.docx",
        ["Always shown", "{%if optional%}Hidden when empty{%endif%}", "Tail"],
    )
    schema = write_yaml(
        tmp_path / "schema.yaml",
        {"optional": {"type": "string", "required": False}},
    )
    elements = write_yaml(tmp_path / "elements.yaml", {})

    out = tmp_path / "out.docx"
    compose_report(template, schema, elements, out)

    text = _all_text(out)
    assert "Always shown" in text
    assert "Hidden when empty" not in text


def test_absent_analyst_drops_guarded_cell_in_real_template(
    zh_template, zh_schema, zh_elements_minimal, tmp_path
):
    """Only a1 and a2 are filled in zh_elements_minimal; a3-a8 must not appear."""
    out = tmp_path / "out.docx"
    compose_report(zh_template, zh_schema, zh_elements_minimal, out)
    text = _all_text(out)
    # Filled analysts should appear
    assert "BSQ313" in text  # a1_sfc
    assert "ABC123" in text  # a2_sfc
    # Unrendered guard markers must not be present
    assert "{%if" not in text
    assert "{{a" not in text


# ── error paths ──────────────────────────────────────────────────────────────

def test_missing_template_raises(tmp_path):
    schema = write_yaml(tmp_path / "schema.yaml", {})
    elements = write_yaml(tmp_path / "elements.yaml", {})
    with pytest.raises(FileNotFoundError, match="template"):
        compose_report(tmp_path / "nope.docx", schema, elements, tmp_path / "out.docx")


def test_missing_fragment_raises(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ body }}"])
    schema = write_yaml(tmp_path / "schema.yaml", {"body": {"type": "fragment"}})
    elements = write_yaml(
        tmp_path / "elements.yaml", {"body": str(tmp_path / "missing.docx")}
    )
    with pytest.raises(FileNotFoundError, match="body.*fragment"):
        compose_report(template, schema, elements, tmp_path / "out.docx")


def test_missing_image_raises(tmp_path):
    template = write_docx(tmp_path / "template.docx", ["{{ logo }}"])
    schema = write_yaml(tmp_path / "schema.yaml", {"logo": {"type": "image"}})
    elements = write_yaml(
        tmp_path / "elements.yaml", {"logo": str(tmp_path / "missing.png")}
    )
    with pytest.raises(FileNotFoundError, match="logo.*image"):
        compose_report(template, schema, elements, tmp_path / "out.docx")
