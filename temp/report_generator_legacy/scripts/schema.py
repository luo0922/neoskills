from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from scripts.issues import add_issue, new_payload

SUPPORTED_SOURCES = {"report", "market_data"}


class DuplicateKeyLoader(yaml.SafeLoader):
    pass


def _construct_mapping_without_duplicates(loader: DuplicateKeyLoader, node: yaml.nodes.MappingNode) -> dict[Any, Any]:
    keys: set[Any] = set()
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if key in keys:
            raise ValueError(f"字段 {key!r} 重复")
        keys.add(key)
        mapping[key] = loader.construct_object(value_node)
    return mapping


DuplicateKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping_without_duplicates,
)


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=DuplicateKeyLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"schema.yaml 无法解析：{path}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("schema.yaml 必须是字段映射")
    for field in data:
        if not isinstance(field, str) or not field.strip():
            raise ValueError(f"schema 字段名必须是非空字符串：{field!r}")
    return data


def load_schema(schema_path: str | Path) -> dict[str, Any]:
    path = Path(schema_path)
    schema = _read_yaml(path)
    payload = new_payload()
    payload["results"]["schema"] = schema
    for field, definition in schema.items():
        if not isinstance(definition, dict):
            add_issue(payload, "schema 字段定义必须是映射", "请把该字段改成包含 type 和 source 的映射", field=field)
            continue
        if "type" not in definition:
            add_issue(payload, "schema 字段缺少 type", "请在 schema.yaml 中为该字段补充 type", field=field)
        if "source" not in definition:
            add_issue(payload, "schema 字段缺少 source", "请在 schema.yaml 中为该字段补充 source", field=field)
    return payload


def group_by_source(schema: dict[str, dict[str, Any]]) -> dict[str, Any]:
    payload = new_payload()
    groups: dict[str, dict[str, dict[str, Any]]] = {src: {} for src in SUPPORTED_SOURCES}
    for field, definition in schema.items():
        source = definition.get("source")
        if source not in SUPPORTED_SOURCES:
            add_issue(payload, f"不支持的 source：{source}", "请改为 report 或 market_data，或另开 spec 支持新 source", field=field)
            continue
        groups[source][field] = dict(definition)
    payload["results"]["groups"] = groups
    return payload


def write_schema_subset(schema: dict[str, dict[str, Any]], output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(schema, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path
