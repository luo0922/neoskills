from __future__ import annotations

import pytest
import yaml

from scripts.contract import load_composition_inputs


def write_yaml(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_loads_schema_and_elements_by_field_type(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}, "body": {"type": "fragment", "required": False}})
    write_yaml(elements, {"company": "Acme"})

    contract = load_composition_inputs(schema, elements)

    assert contract.required_values == {"company": "Acme"}
    assert contract.optional_values == {"body": None}
    assert contract.field_types == {"company": "string", "body": "fragment"}


def test_required_field_missing_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}})
    write_yaml(elements, {})

    with pytest.raises(ValueError, match="company.*缺失.*required"):
        load_composition_inputs(schema, elements)


def test_required_empty_field_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}})
    write_yaml(elements, {"company": "  "})

    with pytest.raises(ValueError, match="company.*为空"):
        load_composition_inputs(schema, elements)


def test_required_allow_empty_missing_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"subtitle": {"type": "string", "allow_empty": True}})
    write_yaml(elements, {})

    with pytest.raises(ValueError, match="subtitle.*缺失"):
        load_composition_inputs(schema, elements)


def test_required_allow_empty_accepts_empty_value(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"subtitle": {"type": "string", "allow_empty": True}})
    write_yaml(elements, {"subtitle": ""})

    contract = load_composition_inputs(schema, elements)

    assert contract.required_values == {"subtitle": ""}
    assert contract.optional_values == {}


def test_optional_empty_field_is_none(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"subtitle": {"type": "string", "required": False}})
    write_yaml(elements, {"subtitle": ""})

    contract = load_composition_inputs(schema, elements)

    assert contract.optional_values == {"subtitle": None}


def test_schema_extra_element_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "string"}})
    write_yaml(elements, {"company": "Acme", "ticker": "ACME"})

    with pytest.raises(ValueError, match="ticker.*schema 外"):
        load_composition_inputs(schema, elements)


def test_unknown_field_type_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    write_yaml(schema, {"company": {"type": "number"}})
    write_yaml(elements, {"company": "Acme"})

    with pytest.raises(ValueError, match="company.*type.*fragment.*image.*string"):
        load_composition_inputs(schema, elements)


def test_duplicate_schema_key_fails(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    schema.write_text(
        "company:\n"
        "  type: string\n"
        "company:\n"
        "  type: fragment\n",
        encoding="utf-8",
    )
    write_yaml(elements, {"company": "Acme"})

    with pytest.raises(ValueError, match="schema.yaml.*company"):
        load_composition_inputs(schema, elements)


def test_schema_merge_key_works(tmp_path):
    schema = tmp_path / "schema.yaml"
    elements = tmp_path / "elements.yaml"
    schema.write_text(
        "common: &common\n"
        "  type: string\n"
        "  required: false\n"
        "company:\n"
        "  <<: *common\n",
        encoding="utf-8",
    )
    write_yaml(elements, {"company": "Acme"})

    contract = load_composition_inputs(schema, elements)

    assert contract.field_types == {"common": "string", "company": "string"}
    assert contract.required_values == {}
    assert contract.optional_values == {"common": None, "company": "Acme"}
