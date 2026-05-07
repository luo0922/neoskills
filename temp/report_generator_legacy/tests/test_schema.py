from __future__ import annotations

import pytest

from scripts.schema import load_schema, group_by_source, write_schema_subset


def test_load_schema_rejects_duplicate_fields(tmp_path):
    schema_path = tmp_path / "schema.yaml"
    schema_path.write_text(
        "ticker:\n  type: string\n  source: report\nticker:\n  type: string\n  source: market_data\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="字段 'ticker' 重复"):
        load_schema(schema_path)


def test_load_schema_requires_type_and_source(tmp_path, write_yaml):
    schema_path = write_yaml(
        tmp_path / "schema.yaml",
        {
            "ticker": {"type": "string", "source": "report"},
            "title": {"source": "report"},
            "price": {"type": "string"},
        },
    )

    payload = load_schema(schema_path)

    assert payload["results"] == {
        "schema": {
            "ticker": {"type": "string", "source": "report"},
            "title": {"source": "report"},
            "price": {"type": "string"},
        }
    }
    assert payload["issues"] == [
        {"field": "title", "problem": "schema 字段缺少 type", "suggestion": "请在 schema.yaml 中为该字段补充 type"},
        {"field": "price", "problem": "schema 字段缺少 source", "suggestion": "请在 schema.yaml 中为该字段补充 source"},
    ]


def test_group_by_source_rejects_unsupported_source():
    schema = {
        "ticker": {"type": "string", "source": "report"},
        "price": {"type": "string", "source": "market_data"},
        "foo": {"type": "string", "source": "manual"},
    }

    payload = group_by_source(schema)

    assert payload["results"] == {
        "groups": {
            "report": {"ticker": {"type": "string", "source": "report"}},
            "market_data": {"price": {"type": "string", "source": "market_data"}},
        }
    }
    assert payload["issues"] == [
        {"field": "foo", "problem": "不支持的 source：manual", "suggestion": "请改为 report 或 market_data，或另开 spec 支持新 source"}
    ]


def test_write_schema_subset_preserves_fragment_mode(tmp_path):
    schema = {
        "abstract": {"type": "fragment", "source": "report", "fragment_mode": "block"},
        "body": {"type": "fragment", "source": "report", "fragment_mode": "page"},
    }

    output = write_schema_subset(schema, tmp_path / "report_schema.yaml")

    assert output.read_text(encoding="utf-8") == (
        "abstract:\n"
        "  type: fragment\n"
        "  source: report\n"
        "  fragment_mode: block\n"
        "body:\n"
        "  type: fragment\n"
        "  source: report\n"
        "  fragment_mode: page\n"
    )
