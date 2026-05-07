"""
Render the final docx by feeding the composition contract into docxtpl.

docxtpl handles all the hard parts:
  - Jinja2 syntax: {{ field }}, {% if %}, {% for %}, filters
  - Cross-run tag splitting (Word breaks {{a}} into multiple <w:r> when fonts differ)
  - Subdoc embedding: copies all OPC parts (chart, image, embeddings) by reference
  - InlineImage: inserts an image at a placeholder

For fragment fields, the placeholder text in the template is rewritten from
`{{ field }}` to `{{p field}}` so docxtpl strips the surrounding <w:p> wrapper
when it inserts the subdoc body — otherwise the subdoc XML ends up nested
inside <w:t> (invalid) and Word can't display it as separate paragraphs.
"""
from __future__ import annotations

import re
from pathlib import Path

from docxtpl import DocxTemplate, InlineImage
from docx.shared import Cm

from scripts.contract import load_composition_inputs

DEFAULT_IMAGE_WIDTH_CM = 15.0


class _FragmentAwareDocxTemplate(DocxTemplate):
    """
    DocxTemplate that knows which fields are subdocs and rewrites their
    placeholder syntax from `{{ field }}` to `{{p field}}` so docxtpl
    strips the surrounding <w:p> wrapper at insertion time.
    """

    def __init__(self, template_path, fragment_fields: set[str]):
        super().__init__(template_path)
        self._fragment_fields = fragment_fields

    def patch_xml(self, src_xml):
        # Let docxtpl merge cross-run splits and run its other transformations.
        src_xml = super().patch_xml(src_xml)
        # Add the `p` prefix to fragment placeholders.
        for field in self._fragment_fields:
            src_xml = re.sub(
                r"\{\{\s*" + re.escape(field) + r"\s*\}\}",
                "{{p " + field + "}}",
                src_xml,
            )
        # Re-run the `{{p ...}}` → strip-<w:p>-wrapper rule on our newly added markers
        # (this is the same regex docxtpl applies in its own patch_xml).
        pat = r"<w:p[ >](?:(?!<w:p[ >]).)*({%|{{)p ([^}%]*(?:%}|}})).*?</w:p>"
        src_xml = re.sub(pat, r"\1 \2", src_xml, flags=re.DOTALL)
        return src_xml


def compose_report(
    template_path: str | Path,
    schema_path: str | Path,
    elements_path: str | Path,
    output_docx_path: str | Path,
) -> Path:
    """
    Render template_path with values from elements_path, write to output_docx_path.
    Returns the output path on success.
    """
    template = Path(template_path)
    output = Path(output_docx_path)
    if not template.exists():
        raise FileNotFoundError(f"template.docx 不存在：{template}。请传入可读取模板。")

    contract = load_composition_inputs(schema_path, elements_path)
    fragment_fields = {
        name for name, ftype in contract.field_types.items() if ftype == "fragment"
    }
    doc = _FragmentAwareDocxTemplate(str(template), fragment_fields)

    context: dict = {}
    for field_name, field_type in contract.field_types.items():
        value = contract.values[field_name]
        if value is None:
            # Empty optional fields: pass None so any {% if field %} guard renders the empty branch
            context[field_name] = None
            continue
        if field_type == "string":
            context[field_name] = str(value)
        elif field_type == "fragment":
            frag_path = Path(value)
            if not frag_path.exists():
                raise FileNotFoundError(f"{field_name} 的 fragment 文件不存在：{frag_path}。请检查 elements.yaml。")
            context[field_name] = doc.new_subdoc(str(frag_path))
        elif field_type == "image":
            img_path = Path(value)
            if not img_path.exists():
                raise FileNotFoundError(f"{field_name} 的 image 文件不存在：{img_path}。请检查 elements.yaml。")
            context[field_name] = InlineImage(doc, str(img_path), width=Cm(DEFAULT_IMAGE_WIDTH_CM))

    doc.render(context)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output))

    replacements = _collect_header_replacements(schema_path, contract)
    if replacements:
        from docx import Document as _Document
        final_doc = _Document(str(output))
        _render_header_fields(final_doc, replacements)
        final_doc.save(str(output))

    return output


def _collect_header_replacements(
    schema_path: str | Path, contract,
) -> dict[tuple[int, int], str]:
    """Return {(row, col): display_text} for header table cells."""
    values = contract.values
    replacements: dict[tuple[int, int]] = {}

    # (1, 1) — rating change: "中文\n英文" 双行
    rc = values.get("rating_change")
    rc_en = values.get("rating_change_en")
    if rc and rc_en:
        replacements[(1, 1)] = f"{rc}\n{rc_en}"
    elif rc:
        replacements[(1, 1)] = str(rc)
    elif rc_en:
        replacements[(1, 1)] = str(rc_en)

    # (1, 0) — company name: "公司名 (ticker)"
    company = values.get("company_cn") or values.get("company_en") or ""
    ticker = values.get("ticker") or ""
    if company and ticker:
        replacements[(1, 0)] = f"{company} ({ticker})"
    elif company:
        replacements[(1, 0)] = str(company)

    return replacements


def _render_header_fields(document, replacements: dict[tuple[int, int], str]) -> None:
    """Replace placeholder text in header tables using the [Table_header] markers."""
    for section in document.sections:
        header = section.header
        if header is None:
            continue
        for table in header.tables:
            first_cell = table.rows[0].cells[0].text if table.rows else ""
            if "[Table_header" not in first_cell:
                continue
            for (row_idx, col_idx), value in replacements.items():
                if row_idx < len(table.rows) and col_idx < len(table.rows[row_idx].cells):
                    _replace_cell_text(table.rows[row_idx].cells[col_idx], value)


def _replace_cell_text(cell, new_text: str) -> None:
    """Replace cell text, preserving the first run's formatting.

    Supports multi-line: lines split by ``\\n`` are rendered as separate
    runs joined by ``<w:br/>`` line breaks within the same paragraph.
    """
    from docx.oxml.ns import qn

    lines = new_text.split("\n")
    for paragraph in cell.paragraphs:
        if paragraph.runs:
            paragraph.runs[0].text = lines[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            for extra_line in lines[1:]:
                br = paragraph.runs[0]._element.makeelement(qn("w:br"), {})
                paragraph.runs[0]._element.append(br)
                new_run = paragraph.add_run(extra_line)
                fmt = paragraph.runs[0].font
                new_run.font.size = fmt.size
                new_run.font.name = fmt.name
                new_run.font.bold = fmt.bold
            return
    if cell.paragraphs:
        cell.paragraphs[0].text = new_text
